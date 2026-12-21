"""Playwright 浏览器上下文 —— 吸纳 OpenCLI 的浏览器自动化路线。

沙箱模式串行连接容器内的常驻 Chromium，保留同一页面和人工验证后的会话。
以下设计说明针对默认本机模式：
1. **用系统 Chrome**（`channel="chrome"`），不用 playwright 自带的 bundled chromium——
   bundled chromium 的 UA / CDP 指纹太"裸"，是风控高危目标；系统 Chrome 是真实用户
   每天在用的可执行，配上真实 cookies 后基本等同正常浏览。
   无系统 Chrome 的服务器可显式覆盖（默认行为不变）：
   - `GOOFISH_CHROME_PATH=/path/to/chrome`：用指定可执行（优先级最高）；
   - `GOOFISH_CHROME_CHANNEL=chromium`：用 Playwright 自带的完整 Chromium（headless
     时走 new headless，而非指纹更"裸"的 headless shell）；空串则完全交给 Playwright
     默认；也可填其他 channel，如 `msedge` / `chrome-beta`。
2. **每次调用独立 profile**（`~/.goofish-cli/profiles/chrome-<tmp>/`）：Chrome 一个
   `user_data_dir` 同时只能被一个进程打开（`SingletonLock`），固定路径会让并发调用
   （MCP 同时跑多个 tool / 用户手动并发）直接 ProfileInUse 起不来。所以每次 tmp 一个
   profile，退出清理——代价是首次启动多几百 ms，收益是天然支持并发。登录态不需要靠
   profile 持久化，我们每次用 `add_cookies` 从 `Session.load()` 灌。cookie 来源复用
   `Session.load()` 的三级兜底 —— `cookies.json` → `browser_cookie3` 自动从本机
   Chrome 抓 → `AuthRequiredError`，不在这里重复实现。
   例外：MCP server 是常驻进程，会在进程内复用同一个浏览器（见 `browser_host`），
   每次调用开新标签页，空闲一段时间后自动关闭。
3. **默认 headful**：实测 headless chrome 的指纹（即便 channel=chrome）仍会被闲鱼判
   「非法访问」，返回"请使用正常浏览器访问"。要通过就必须以窗口模式启动。CI / 无桌面
   场景可 `GOOFISH_HEADLESS=1` 切回 headless（代价是可能被风控）。

同步命令怎么用：用 `asyncio.run(...)` 驱动本模块的 async 上下文（参考 list_chats
`--watch-secs` 的 `asyncio.run(collect_session_cids(...))` 模式）。
"""
from __future__ import annotations

import os
import select
import shutil
import subprocess
import sys
import tempfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Any

from loguru import logger

from goofish_cli.core.cookie_types import CookieRecord
from goofish_cli.core.errors import BrowserDisplayError, BrowserNotFoundError
from goofish_cli.core.session import Session

PROFILES_PARENT = Path.home() / ".goofish-cli" / "profiles"

# 淘系签名链路 cookie（历史上跨 .taobao.com），其余默认落 .goofish.com。
# 仅用于 legacy flat dict 格式（无 domain 信息时）的窄映射兜底。
# 有 domain 的 records 直接用其 domain，不再广播。
_TAOBAO_COOKIE_NAMES = {"_m_h5_tk", "_m_h5_tk_enc", "x5sec", "sgcookie", "cookie2", "_tb_token_"}


_DISPLAY_HELP = (
    "Linux 无可用显示器：请安装 xvfb，或使用 xvfb-run 启动命令，"
    "或设置 GOOFISH_HEADLESS=1（headless 可能触发平台风控）。"
)


_DEFAULT_CHANNEL = "chrome"

_BROWSER_HELP = (
    "可选：安装 Google Chrome；或设置 GOOFISH_CHROME_PATH=<浏览器可执行路径>；"
    "或设置 GOOFISH_CHROME_CHANNEL=chromium 使用 Playwright 自带 Chromium"
    "（需先 `playwright install chromium`，指纹更易被风控）；"
    "或使用 `goofish sandbox start`。"
)


def browser_launch_options() -> dict[str, Any]:
    """按环境变量决定 launch 用 channel 还是 executable_path（二者互斥）。

    - `GOOFISH_CHROME_PATH` 非空 → `{"executable_path": ...}`，忽略 channel；
    - 否则 `GOOFISH_CHROME_CHANNEL`（未设置默认 `chrome`）原样作为 channel；
      `chromium` 即 Playwright 自带 Chromium；空串 → 不传 channel。
    """
    path = os.environ.get("GOOFISH_CHROME_PATH", "").strip()
    if path:
        resolved = Path(path).expanduser()
        if not resolved.is_file():
            raise BrowserNotFoundError(
                f"GOOFISH_CHROME_PATH 指向的浏览器不存在：{resolved}",
                hint=_BROWSER_HELP,
            )
        if "GOOFISH_CHROME_CHANNEL" in os.environ:
            logger.warning("同时设置了 GOOFISH_CHROME_PATH 与 GOOFISH_CHROME_CHANNEL，以 GOOFISH_CHROME_PATH 为准")
        return {"executable_path": str(resolved)}
    channel = os.environ.get("GOOFISH_CHROME_CHANNEL", _DEFAULT_CHANNEL).strip()
    return {"channel": channel} if channel else {}


_BUNDLED_MISSING_HELP = (
    "Playwright 自带 Chromium 未下载：先运行 `playwright install chromium`；"
    "或设置 GOOFISH_CHROME_PATH=<浏览器可执行路径>。"
)


def _browser_missing_hint(exc: Exception) -> str | None:
    """找不到浏览器时返回对应的修复提示，其他启动错误返回 None。

    只认 Playwright 的两类“浏览器不存在”报错。不匹配泛化的 "playwright install"：
    Linux 缺系统库时报错会提示 `playwright install-deps`，那不是缺浏览器，原样抛出。
    """
    msg = str(exc)
    if "Executable doesn't exist" in msg:  # 自带 Chromium 未下载，或版本与 Playwright 不符
        return _BUNDLED_MISSING_HELP
    if "is not found at" in msg:  # channel 对应的发行版未安装
        return _BROWSER_HELP
    return None


def _display_executable(headless: bool) -> str | None:
    if headless or sys.platform != "linux" or os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
        return None
    executable = shutil.which("Xvfb")
    if not executable:
        raise BrowserDisplayError(_DISPLAY_HELP)
    return executable


@contextmanager
def browser_display(headless: bool):
    """Xvfb allocates a free display via -displayfd; never mutate process-global env."""
    executable = _display_executable(headless)
    if executable is None:
        yield None
        return
    read_fd: int | None = None
    write_fd: int | None = None
    process = None
    try:
        try:
            read_fd, write_fd = os.pipe()
            process = subprocess.Popen(
                [executable, "-displayfd", str(write_fd), "-screen", "0", "1280x960x24", "-nolisten", "tcp"],
                pass_fds=(write_fd,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            os.close(write_fd)
            write_fd = None
            ready, _, _ = select.select([read_fd], [], [], 5)
            number = os.read(read_fd, 64).strip() if ready else b""
            if not number.isdigit() or process.poll() is not None:
                raise BrowserDisplayError(_DISPLAY_HELP)
        except OSError as exc:
            raise BrowserDisplayError(_DISPLAY_HELP) from exc
        yield {**os.environ, "DISPLAY": ":" + number.decode("ascii")}
    finally:
        if read_fd is not None:
            os.close(read_fd)
        if write_fd is not None:
            os.close(write_fd)
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def _legacy_domain(name: str) -> str:
    """按 cookie 名字反推归属域。仅用于 domain='' 的 legacy 记录。"""
    return ".taobao.com" if name in _TAOBAO_COOKIE_NAMES else ".goofish.com"


def _cookies_to_playwright(cookies) -> list[dict[str, Any]]:
    """把 flat dict 或 records list 转成 playwright add_cookies 需要的列表。

    有 domain 的 records 单域注入（无广播）。domain='' 的 legacy 记录
    走 _legacy_domain 窄映射分发到单域。记录中的 path 会被注入（不再硬编码 '/'）。
    """
    from .session import _coerce_records
    records = _coerce_records(cookies)
    now = int(__import__("time").time())
    expires = now + 7 * 24 * 3600
    out: list[dict[str, Any]] = []
    for r in records:
        if not r.get("value"):
            continue
        domain = r["domain"] or _legacy_domain(r["name"])
        out.append({
            "name": r["name"],
            "value": r["value"],
            "domain": domain,
            "path": r.get("path") or "/",   # ← 用记录的 path
            "expires": expires,
            "httpOnly": False,
            "secure": True,
            "sameSite": "None",
        })
    return out


def _load_cookies_from_session() -> list[CookieRecord]:
    """返回 session.cookie_records（已带 domain），fallback 展平 jar（生成 domain='' records）。"""
    session = Session.load()
    if session.cookie_records:
        return session.cookie_records
    # 边缘：手工构造 Session（无 cookie_records）时回退
    return [
        {"name": name, "value": value, "domain": ""}
        for name, value in session.http.cookies.items()
        if value
    ]


@asynccontextmanager
async def goofish_page(
    *,
    headless: bool | None = None,
    viewport: tuple[int, int] = (1440, 900),
    cookies: dict | list | None = None,
    persist_session: bool = True,
) -> AsyncIterator[Any]:
    """本机启动独立 profile（MCP 进程内复用常驻浏览器）；沙箱串行连接常驻浏览器，yield 出一个 `Page`。

    本机使用系统 Chrome；沙箱使用虚拟显示器上的 Chromium。

    `cookies` 可选：显式传入（flat dict 或带 domain 的 records list）时直接用；
    不传则走 `Session.load()` 三级兜底。自动刷 `_m_h5_tk` 的调用方需要用内存里
    当前 session 的 cookie records 而非磁盘快照（可能已被改）。

    用法：
        async with goofish_page() as page:
            await page.goto("https://www.goofish.com/search?q=foo")
            ...
    """
    sandbox = os.environ.get("GOOFISH_DESKTOP_SANDBOX") == "1"
    if sandbox:
        from goofish_cli.core.errors import GoofishError
        if not Path("/.dockerenv").exists() or os.environ.get("DISPLAY") != ":1":
            raise GoofishError("沙箱虚拟桌面不可用；不会回退到本机浏览器。")
        from .sandbox_browser import sandbox_page
        async with sandbox_page(cookies=cookies, persist_session=persist_session) as page:
            yield page
        return

    if headless is None:
        # 默认 headful。CI 用户显式 GOOFISH_HEADLESS=1 切回（可能触发风控）。
        headless = os.environ.get("GOOFISH_HEADLESS") == "1"

    from .browser_host import shared_page

    # MCP 进程内：默认登录态的调用复用常驻浏览器，每次开新标签页。
    # 显式传 cookies 的调用（扫码登录、刷新 token）要求隔离的登录态，仍走独立浏览器。
    if cookies is None:
        async with shared_page(headless=headless, viewport=viewport) as page:
            if page is not None:
                yield page
                return

    async with local_context(headless=headless, viewport=viewport, cookies=cookies) as context:
        yield context.pages[0] if context.pages else await context.new_page()


@asynccontextmanager
async def local_context(
    *,
    headless: bool,
    viewport: tuple[int, int],
    cookies: dict | list | None,
) -> AsyncIterator[Any]:
    """在独立临时 profile 里启动本机 Chrome，注入登录态，退出时关闭并删除 profile。"""
    from playwright.async_api import async_playwright

    with browser_display(headless) as display_env:
        profiles_parent = PROFILES_PARENT
        if cookies is None:
            cookies = _load_cookies_from_session()
        pw_cookies = _cookies_to_playwright(cookies)

        profiles_parent.mkdir(parents=True, exist_ok=True)
        # 登录态解析失败时不创建 profile；成功后每次调用独立目录，避开 SingletonLock。
        profile_dir = Path(tempfile.mkdtemp(prefix="chrome-", dir=str(profiles_parent)))
        try:
            launch_options = browser_launch_options()
            async with async_playwright() as pw:
                try:
                    context = await pw.chromium.launch_persistent_context(
                        user_data_dir=str(profile_dir),
                        **launch_options,
                        headless=headless,
                        **({"env": display_env} if display_env is not None else {}),
                        viewport={"width": viewport[0], "height": viewport[1]},
                        locale="zh-CN",
                        timezone_id="Asia/Shanghai",
                        args=[
                            "--disable-blink-features=AutomationControlled",
                            "--no-default-browser-check",
                            "--no-first-run",
                        ],
                    )
                except Exception as exc:
                    hint = _browser_missing_hint(exc)
                    if hint is None:
                        raise
                    first_line = str(exc).splitlines()[0] if str(exc) else type(exc).__name__
                    raise BrowserNotFoundError(
                        f"找不到可用的浏览器（{first_line}）。{hint}",
                        hint=hint,
                    ) from exc
                try:
                    try:
                        await context.add_cookies(pw_cookies)
                    except Exception as e:  # noqa: BLE001
                        logger.warning(f"注入 cookie 失败：{e}")
                    # 隐藏 webdriver 特征（CDP 检测 cookie 外的最后一道门）；
                    # 挂在 context 上，复用浏览器时新开的标签页同样生效。
                    await context.add_init_script(
                        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
                    )
                    yield context
                finally:
                    await context.close()
        finally:
            # 清理 tmp profile。忽略错误（进程被 kill 时残留目录由用户手动清 ~/.goofish-cli/profiles/）
            shutil.rmtree(profile_dir, ignore_errors=True)


async def auto_scroll(page: Any, times: int = 2, pause_ms: int = 800) -> None:
    """模拟 OpenCLI 的 `page.autoScroll({times})`：滚到底 N 次触发懒加载。"""
    for _ in range(times):
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await page.wait_for_timeout(pause_ms)
    await page.evaluate("window.scrollTo(0, 0)")
