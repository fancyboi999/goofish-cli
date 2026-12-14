from unittest.mock import Mock

import pytest

from goofish_cli.core import browser, refresh
from goofish_cli.core.errors import AuthRequiredError, BrowserDisplayError


@pytest.mark.parametrize("platform,headless,display,wayland,needed", [
    ("linux", False, "", "", True), ("linux", True, "", "", False),
    ("linux", False, ":1", "", False), ("linux", False, "", "wayland-0", False),
    ("darwin", False, "", "", False), ("win32", False, "", "", False),
])
def test_display_decision(monkeypatch, platform, headless, display, wayland, needed):
    monkeypatch.setattr(browser.sys, "platform", platform)
    monkeypatch.setenv("DISPLAY", display)
    monkeypatch.setenv("WAYLAND_DISPLAY", wayland)
    monkeypatch.setattr(browser.shutil, "which", lambda name: "/usr/bin/Xvfb")
    assert browser._display_executable(headless) == ("/usr/bin/Xvfb" if needed else None)
    monkeypatch.setattr(browser.shutil, "which", lambda name: None)
    if needed:
        with pytest.raises(BrowserDisplayError, match="xvfb-run.*GOOFISH_HEADLESS"):
            browser._display_executable(headless)


@pytest.mark.parametrize("error", [RuntimeError, PermissionError])
def test_managed_display_cleanup(monkeypatch, error):
    monkeypatch.setattr(browser, "_display_executable", lambda headless: "/fake/Xvfb")
    monkeypatch.setenv("DISPLAY", "original")
    process = Mock()
    process.poll.return_value = None
    monkeypatch.setattr(browser.subprocess, "Popen", Mock(return_value=process))
    monkeypatch.setattr(browser.os, "pipe", lambda: (100, 101))
    closed = []
    monkeypatch.setattr(browser.os, "close", closed.append)
    monkeypatch.setattr(browser.os, "read", lambda *a: b"99\n")
    monkeypatch.setattr(browser.select, "select", lambda *a: ([100], [], []))
    with pytest.raises(error, match="browser failed"), browser.browser_display(False) as env:
        assert env["DISPLAY"] == ":99"
        assert browser.os.environ["DISPLAY"] == "original"
        raise error("browser failed")
    assert closed == [101, 100]
    process.terminate.assert_called_once()
    process.wait.assert_called_once()


def test_refresh_reports_display_error_as_auth_failure(monkeypatch):
    async def fail(_):
        raise BrowserDisplayError("install xvfb")
    monkeypatch.setattr(refresh, "_refresh_async", fail)
    session = Mock(cookie_records=[{"name": "synthetic", "value": "fake"}])
    with pytest.raises(AuthRequiredError, match="xvfb") as error:
        refresh.refresh_cookies_via_browser(session, persist=False)
    assert error.value.exit_code == 77
    assert isinstance(error.value.__cause__, BrowserDisplayError)


def test_xvfb_startup_timeout_cleans_up(monkeypatch):
    monkeypatch.setattr(browser, "_display_executable", lambda _: "/fake/Xvfb")
    monkeypatch.setattr(browser.os, "pipe", lambda: (100, 101))
    closed = []
    monkeypatch.setattr(browser.os, "close", closed.append)
    monkeypatch.setattr(browser.select, "select", lambda *a: ([], [], []))
    process = Mock()
    monkeypatch.setattr(browser.subprocess, "Popen", lambda *a, **k: process)
    with pytest.raises(BrowserDisplayError), browser.browser_display(False):
        pytest.fail("unready display yielded")
    assert closed == [101, 100]
    process.terminate.assert_called_once()
