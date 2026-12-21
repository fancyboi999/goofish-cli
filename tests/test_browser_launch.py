"""GOOFISH_CHROME_CHANNEL / GOOFISH_CHROME_PATH 的启动参数选择与缺浏览器报错（issue #77）。"""
from types import SimpleNamespace

import pytest

from goofish_cli.core import browser, refresh
from goofish_cli.core.errors import AuthRequiredError, BrowserNotFoundError


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for name in ("GOOFISH_CHROME_CHANNEL", "GOOFISH_CHROME_PATH", "GOOFISH_DESKTOP_SANDBOX"):
        monkeypatch.delenv(name, raising=False)


def test_default_is_system_chrome():
    assert browser.browser_launch_options() == {"channel": "chrome"}


@pytest.mark.parametrize("value,expected", [
    ("chromium", {"channel": "chromium"}),
    ("msedge", {"channel": "msedge"}),
    ("", {}),
    ("  ", {}),
])
def test_channel_override(monkeypatch, value, expected):
    monkeypatch.setenv("GOOFISH_CHROME_CHANNEL", value)
    assert browser.browser_launch_options() == expected


def test_path_wins_over_channel(monkeypatch, tmp_path):
    exe = tmp_path / "chrome"
    exe.write_text("")
    monkeypatch.setenv("GOOFISH_CHROME_PATH", str(exe))
    monkeypatch.setenv("GOOFISH_CHROME_CHANNEL", "chrome")
    assert browser.browser_launch_options() == {"executable_path": str(exe)}


def test_missing_path_is_actionable(monkeypatch, tmp_path):
    monkeypatch.setenv("GOOFISH_CHROME_PATH", str(tmp_path / "nope"))
    with pytest.raises(BrowserNotFoundError, match="GOOFISH_CHROME_PATH") as info:
        browser.browser_launch_options()
    assert "GOOFISH_CHROME_CHANNEL" in info.value.hint


class _FakeChromium:
    def __init__(self, error):
        self.error = error
        self.kwargs = None

    async def launch_persistent_context(self, **kwargs):
        self.kwargs = kwargs
        raise self.error


def _patch_playwright(monkeypatch, tmp_path, error):
    chromium = _FakeChromium(error)

    class _PW:
        async def __aenter__(self):
            return SimpleNamespace(chromium=chromium)

        async def __aexit__(self, *exc):
            return False

    import playwright.async_api as api

    monkeypatch.setattr(api, "async_playwright", lambda: _PW())
    monkeypatch.setattr(browser, "PROFILES_PARENT", tmp_path)
    return chromium


async def test_missing_chrome_raises_hint(monkeypatch, tmp_path):
    error = Exception(
        "BrowserType.launch_persistent_context: Chromium distribution 'chrome' is not found at "
        "/opt/google/chrome/chrome\nRun \"playwright install chrome\""
    )
    chromium = _patch_playwright(monkeypatch, tmp_path, error)
    with pytest.raises(BrowserNotFoundError) as info:
        async with browser.goofish_page(cookies={}, headless=True):
            pytest.fail("浏览器不存在时不应进入页面")
    assert chromium.kwargs["channel"] == "chrome"
    assert "GOOFISH_CHROME_PATH" in str(info.value)
    assert "GOOFISH_CHROME_CHANNEL=chromium" in str(info.value)
    assert list(tmp_path.iterdir()) == []  # 临时 profile 已清理


async def test_bundled_chromium_missing_suggests_install(monkeypatch, tmp_path):
    """已设 CHANNEL=chromium 但没下载时，提示下载，而不是再让用户设置 CHANNEL。"""
    monkeypatch.setenv("GOOFISH_CHROME_CHANNEL", "chromium")
    error = Exception(
        "BrowserType.launch_persistent_context: Executable doesn't exist at "
        "/root/.cache/ms-playwright/chromium-1208/chrome-linux/chrome\n"
        "Looks like Playwright was just installed or updated.\n"
        "Please run the following command to download new browsers:\n    playwright install"
    )
    _patch_playwright(monkeypatch, tmp_path, error)
    with pytest.raises(BrowserNotFoundError) as info:
        async with browser.goofish_page(cookies={}, headless=True):
            pytest.fail("浏览器不存在时不应进入页面")
    assert "playwright install chromium" in info.value.hint
    assert "GOOFISH_CHROME_CHANNEL=chromium" not in str(info.value)


async def test_missing_host_deps_is_not_browser_missing(monkeypatch, tmp_path):
    """Linux 缺系统库的报错含 `playwright install-deps`，不能被误判成找不到浏览器。"""
    error = Exception(
        "BrowserType.launch_persistent_context: Host system is missing dependencies to run browsers.\n"
        "Please install them with the following command:\n\n    sudo playwright install-deps\n"
    )
    _patch_playwright(monkeypatch, tmp_path, error)
    with pytest.raises(Exception, match="install-deps") as info:
        async with browser.goofish_page(cookies={}, headless=True):
            pytest.fail("缺系统库时不应进入页面")
    assert not isinstance(info.value, BrowserNotFoundError)


async def test_override_reaches_playwright(monkeypatch, tmp_path):
    monkeypatch.setenv("GOOFISH_CHROME_CHANNEL", "chromium")
    chromium = _patch_playwright(monkeypatch, tmp_path, RuntimeError("boom"))
    with pytest.raises(RuntimeError, match="boom"):  # 非“找不到浏览器”的错误原样抛出
        async with browser.goofish_page(cookies={}, headless=True):
            pass
    assert chromium.kwargs["channel"] == "chromium"
    assert "executable_path" not in chromium.kwargs


def test_refresh_keeps_auth_exit_code_with_browser_hint(monkeypatch):
    def fail(_inject):
        raise BrowserNotFoundError("找不到可用的浏览器")

    monkeypatch.setattr(refresh, "_run_refresh_async", fail)
    session = SimpleNamespace(
        cookie_digest="x", cookie_records=[{"name": "a", "value": "b", "domain": ".goofish.com"}],
        http=SimpleNamespace(cookies={}),
    )
    with pytest.raises(AuthRequiredError, match="找不到可用的浏览器"):
        refresh.refresh_cookies_via_browser(session, persist=False)
