"""MCP 进程内共享浏览器：启动次数、标签页生命周期、空闲关闭与重新启动条件。"""

from __future__ import annotations

import asyncio
import threading
import time
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest

from goofish_cli import mcp_server
from goofish_cli.core import browser, browser_host


class FakePage:
    def __init__(self) -> None:
        self.closed = False
        self.viewport_size = {"width": 1440, "height": 900}

    async def close(self) -> None:
        self.closed = True

    async def set_viewport_size(self, size) -> None:
        self.viewport_size = size


class FakeContext:
    def __init__(self, cookies) -> None:
        self.cookies = cookies
        self.pages: list[FakePage] = [FakePage()]
        self.opened: list[FakePage] = []
        self.handlers: dict[str, list] = {}
        self.open = True

    async def new_page(self) -> FakePage:
        page = FakePage()
        self.opened.append(page)
        return page

    def on(self, event, handler) -> None:
        self.handlers.setdefault(event, []).append(handler)

    def user_closed_window(self) -> None:
        for handler in self.handlers.get("close", []):
            handler(self)


@pytest.fixture
def fake_browser(monkeypatch):
    state = SimpleNamespace(contexts=[], closed=[], unb="1001")

    @asynccontextmanager
    async def fake_local_context(*, headless, viewport, cookies):
        if cookies is None:
            cookies = browser._load_cookies_from_session()
        context = FakeContext(cookies)
        state.contexts.append(context)
        try:
            yield context
        finally:
            context.open = False
            state.closed.append(context)

    monkeypatch.delenv("GOOFISH_DESKTOP_SANDBOX", raising=False)
    monkeypatch.setenv("GOOFISH_HEADLESS", "0")
    monkeypatch.setattr(browser, "local_context", fake_local_context)
    monkeypatch.setattr(
        browser,
        "_load_cookies_from_session",
        lambda: [{"name": "unb", "value": state.unb, "domain": ".goofish.com"}],
    )
    yield state
    browser_host.stop()


async def _visit(hold: asyncio.Event | None = None, entered: threading.Event | None = None):
    async with browser.goofish_page() as page:
        if entered is not None:
            entered.set()
        if hold is not None:
            await hold.wait()
        return page


def test_sequential_calls_reuse_one_browser_and_close_each_tab(fake_browser):
    browser_host.start(idle_seconds=60)

    first = browser_host.run_async(_visit())
    second = browser_host.run_async(_visit())

    assert len(fake_browser.contexts) == 1
    context = fake_browser.contexts[0]
    assert context.opened == [first, second]
    assert first is not second and first.closed and second.closed
    assert context.open and fake_browser.closed == []


def test_concurrent_calls_share_browser_with_separate_tabs(fake_browser):
    host = browser_host.start(idle_seconds=60)
    hold = asyncio.Event()
    entered = [threading.Event(), threading.Event()]
    results: list[FakePage] = []

    def call(index: int) -> None:
        results.append(browser_host.run_async(_visit(hold, entered[index])))

    threads = [threading.Thread(target=call, args=(i,)) for i in range(2)]
    for thread in threads:
        thread.start()
    assert all(event.wait(5) for event in entered)
    host.loop.call_soon_threadsafe(hold.set)
    for thread in threads:
        thread.join(5)

    assert len(fake_browser.contexts) == 1
    assert len(results) == 2 and results[0] is not results[1]
    assert all(page.closed for page in results)


def test_idle_browser_closes_then_relaunches_on_next_call(fake_browser):
    browser_host.start(idle_seconds=0.05)

    browser_host.run_async(_visit())
    deadline = time.monotonic() + 2
    while not fake_browser.closed and time.monotonic() < deadline:
        time.sleep(0.01)
    assert fake_browser.closed == fake_browser.contexts

    browser_host.run_async(_visit())
    assert len(fake_browser.contexts) == 2


def test_account_change_relaunches_idle_browser(fake_browser):
    browser_host.start(idle_seconds=60)

    browser_host.run_async(_visit())
    fake_browser.unb = "2002"
    browser_host.run_async(_visit())

    assert len(fake_browser.contexts) == 2
    assert fake_browser.closed == fake_browser.contexts[:1]
    assert fake_browser.contexts[1].cookies[0]["value"] == "2002"


def test_account_change_during_active_call_uses_separate_browser(fake_browser):
    host = browser_host.start(idle_seconds=60)
    hold = asyncio.Event()
    entered = threading.Event()
    worker = threading.Thread(target=lambda: browser_host.run_async(_visit(hold, entered)))
    worker.start()
    assert entered.wait(5)

    fake_browser.unb = "2002"
    browser_host.run_async(_visit())

    # 进行中的调用不被打断；新账号的调用用完即关的独立浏览器。
    assert len(fake_browser.contexts) == 2
    assert fake_browser.closed == [fake_browser.contexts[1]]
    host.loop.call_soon_threadsafe(hold.set)
    worker.join(5)
    assert fake_browser.contexts[0].open


def test_window_closed_by_user_relaunches(fake_browser):
    host = browser_host.start(idle_seconds=60)

    browser_host.run_async(_visit())
    host.loop.call_soon_threadsafe(fake_browser.contexts[0].user_closed_window)
    browser_host.run_async(_visit())

    assert len(fake_browser.contexts) == 2


def test_explicit_cookies_never_use_shared_browser(fake_browser):
    browser_host.start(idle_seconds=60)

    async def isolated():
        async with browser.goofish_page(cookies={}) as page:
            return page

    browser_host.run_async(isolated())

    assert len(fake_browser.contexts) == 1
    assert fake_browser.contexts[0].cookies == {}
    assert fake_browser.closed == fake_browser.contexts


def test_stop_closes_shared_browser(fake_browser):
    browser_host.start(idle_seconds=60)
    browser_host.run_async(_visit())

    browser_host.stop()

    assert fake_browser.closed == fake_browser.contexts


def test_zero_idle_disables_reuse(fake_browser, monkeypatch):
    monkeypatch.setenv(browser_host.IDLE_ENV, "0")

    assert browser_host.start() is None
    browser_host.run_async(_visit())
    browser_host.run_async(_visit())

    assert len(fake_browser.contexts) == 2
    assert fake_browser.closed == fake_browser.contexts


@pytest.mark.parametrize(("raw", "expected"), [("", 300.0), ("12.5", 12.5), ("-3", 0.0), ("x", 300.0)])
def test_idle_seconds_from_env(monkeypatch, raw, expected):
    monkeypatch.setenv(browser_host.IDLE_ENV, raw)
    assert browser_host.idle_seconds_from_env() == expected


@pytest.mark.parametrize(("sandbox", "started"), [(None, True), ("1", False)])
def test_mcp_main_owns_browser_host_lifecycle(monkeypatch, sandbox, started):
    calls = []
    if sandbox is None:
        monkeypatch.delenv("GOOFISH_DESKTOP_SANDBOX", raising=False)
    else:
        monkeypatch.setenv("GOOFISH_DESKTOP_SANDBOX", sandbox)
    monkeypatch.setattr(mcp_server.sys, "stdin", SimpleNamespace(isatty=lambda: False))
    monkeypatch.setattr(mcp_server, "_register_all", lambda: None)
    monkeypatch.setattr(mcp_server.browser_host, "start", lambda: calls.append("start"))
    monkeypatch.setattr(mcp_server.browser_host, "stop", lambda: calls.append("stop"))

    def crash():
        calls.append("run")
        raise RuntimeError("client gone")

    monkeypatch.setattr(mcp_server.mcp, "run", crash)

    with pytest.raises(RuntimeError):
        mcp_server.main()

    assert calls == (["start"] if started else []) + ["run", "stop"]
