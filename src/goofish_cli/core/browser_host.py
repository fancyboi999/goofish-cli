"""MCP 进程内复用同一个本机 Chrome。

一次性 CLI 每次调用都启动、关闭独立浏览器（见 `browser.goofish_page`）。MCP server
是常驻进程，连续调用时反复开关窗口既慢又打扰用户，所以这里在进程里保留一个浏览器：

- Playwright 对象只能在创建它的事件循环里使用，而 MCP 每次调用都在工作线程里跑同步
  命令。因此本模块持有一个专用线程上的常驻事件循环，命令用 `run_async()` 把协程交给
  它执行，浏览器对象始终只在这个循环里被访问。
- 每次调用在同一个浏览器上下文里开新标签页，结束时关闭标签页。并发调用各用各的标签页。
- 没有标签页在用、且空闲超过 `GOOFISH_MCP_BROWSER_IDLE_SECS`（默认 300 秒）时关闭
  浏览器；设为 0 关闭复用，恢复每次独立启动。
- 登录账号（`unb`）变化、浏览器被用户关掉或无窗口设置变化时，下次调用重新启动。
- 不开调试端口：外部进程连不上这个浏览器，安全边界与独立启动一致。
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import threading
from collections.abc import AsyncIterator, Coroutine
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Any, TypeVar

from loguru import logger

T = TypeVar("T")

IDLE_ENV = "GOOFISH_MCP_BROWSER_IDLE_SECS"
DEFAULT_IDLE_SECONDS = 300.0
_STOP_TIMEOUT = 15.0


def idle_seconds_from_env() -> float:
    raw = os.environ.get(IDLE_ENV, "").strip()
    if not raw:
        return DEFAULT_IDLE_SECONDS
    try:
        value = float(raw)
    except ValueError:
        logger.warning(f"{IDLE_ENV}={raw!r} 不是数字，使用默认值 {DEFAULT_IDLE_SECONDS:g}")
        return DEFAULT_IDLE_SECONDS
    return max(value, 0.0)


class BrowserHost:
    """常驻事件循环 + 按需启动、空闲关闭的共享浏览器上下文。"""

    def __init__(self, idle_seconds: float) -> None:
        self.idle_seconds = idle_seconds
        self.loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self.loop.run_forever, name="goofish-browser-host", daemon=True
        )
        self._thread.start()
        # 以下状态只在 self.loop 上读写。
        self._lock = asyncio.Lock()
        self._stack: AsyncExitStack | None = None
        self._context: Any = None
        self._closed = False
        self._key: tuple[Any, ...] | None = None
        self._active = 0
        self._idle_timer: asyncio.TimerHandle | None = None

    # ── 跨线程入口 ────────────────────────────────────────────────

    def run(self, coro: Coroutine[Any, Any, T]) -> T:
        """在常驻循环上执行协程，阻塞当前（工作）线程直到完成。"""
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result()

    def owns_running_loop(self) -> bool:
        try:
            return asyncio.get_running_loop() is self.loop
        except RuntimeError:
            return False

    def stop(self) -> None:
        """关闭浏览器并结束常驻循环。可重复调用。"""
        if not self.loop.is_running():
            return
        future = asyncio.run_coroutine_threadsafe(self._shutdown(), self.loop)
        try:
            future.result(timeout=_STOP_TIMEOUT)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"关闭共享浏览器失败：{exc}")
        self.loop.call_soon_threadsafe(self.loop.stop)
        self._thread.join(timeout=_STOP_TIMEOUT)

    # ── 只在常驻循环上运行 ─────────────────────────────────────────

    @asynccontextmanager
    async def page(self, *, headless: bool, viewport: tuple[int, int]) -> AsyncIterator[Any]:
        context = await self._acquire(headless=headless, viewport=viewport)
        if context is None:
            # 共享浏览器正在为另一个账号或无窗口设置服务：本次改用独立浏览器，不打断进行中的调用。
            from .browser import local_context

            async with local_context(headless=headless, viewport=viewport, cookies=None) as own:
                yield own.pages[0] if own.pages else await own.new_page()
            return
        try:
            page = await context.new_page()
            try:
                if page.viewport_size != {"width": viewport[0], "height": viewport[1]}:
                    await page.set_viewport_size({"width": viewport[0], "height": viewport[1]})
                yield page
            finally:
                with contextlib.suppress(Exception):
                    await page.close()
        finally:
            self._release()

    async def _acquire(self, *, headless: bool, viewport: tuple[int, int]) -> Any | None:
        from .browser import _load_cookies_from_session, local_context
        from .session import _records_to_flat

        async with self._lock:
            # 读取登录态可能访问磁盘或本机浏览器，放到线程里，避免卡住其他标签页。
            cookies = await asyncio.to_thread(_load_cookies_from_session)
            key = (_records_to_flat(cookies).get("unb"), headless)
            if self._context is not None and (self._closed or key != self._key):
                if self._active and not self._closed:
                    return None
                await self._close_context()
            if self._context is None:
                stack = AsyncExitStack()
                try:
                    context = await stack.enter_async_context(
                        local_context(headless=headless, viewport=viewport, cookies=cookies)
                    )
                except BaseException:
                    await stack.aclose()
                    raise
                self._stack, self._context, self._key, self._closed = stack, context, key, False
                context.on("close", self._on_context_closed)
                logger.debug("[browser-host] 已启动共享浏览器")
            self._active += 1
            if self._idle_timer is not None:
                self._idle_timer.cancel()
                self._idle_timer = None
            return self._context

    def _release(self) -> None:
        self._active -= 1
        if self._active == 0 and self._context is not None:
            self._idle_timer = self.loop.call_later(
                self.idle_seconds, lambda: self.loop.create_task(self._close_if_idle())
            )

    def _on_context_closed(self, *_: Any) -> None:
        # 用户手动关掉窗口或浏览器崩溃：下一次调用重新启动。
        self._closed = True

    async def _close_if_idle(self) -> None:
        async with self._lock:
            if self._active == 0:
                await self._close_context()

    async def _close_context(self) -> None:
        stack, self._stack, self._context, self._key = self._stack, None, None, None
        if self._idle_timer is not None:
            self._idle_timer.cancel()
            self._idle_timer = None
        if stack is not None:
            try:
                await stack.aclose()
            except Exception as exc:  # noqa: BLE001
                logger.debug(f"[browser-host] 关闭浏览器时出错（忽略）：{exc}")
            logger.debug("[browser-host] 已关闭共享浏览器")

    async def _shutdown(self) -> None:
        async with self._lock:
            await self._close_context()


_host: BrowserHost | None = None


def start(idle_seconds: float | None = None) -> BrowserHost | None:
    """启动进程级共享浏览器宿主；空闲时长为 0 时不启用复用。"""
    global _host
    if _host is not None:
        return _host
    seconds = idle_seconds_from_env() if idle_seconds is None else idle_seconds
    if seconds <= 0:
        return None
    _host = BrowserHost(seconds)
    return _host


def stop() -> None:
    global _host
    host, _host = _host, None
    if host is not None:
        host.stop()


def run_async(coro: Coroutine[Any, Any, T]) -> T:
    """同步命令驱动浏览器协程的入口：有共享宿主时交给它的循环，否则 `asyncio.run`。"""
    host = _host
    if host is None:
        return asyncio.run(coro)
    return host.run(coro)


@asynccontextmanager
async def shared_page(*, headless: bool, viewport: tuple[int, int]) -> AsyncIterator[Any]:
    """在共享浏览器里开标签页；当前不在宿主循环上时 yield None，由调用方自行启动浏览器。"""
    host = _host
    if host is None or not host.owns_running_loop():
        yield None
        return
    async with host.page(headless=headless, viewport=viewport) as page:
        yield page
