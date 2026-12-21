"""测 qr_login 模块。Playwright 走真浏览器不进单测，mock 掉 asyncio.run。"""
from __future__ import annotations

from unittest.mock import patch

import pytest

from goofish_cli.core import qr_login


def _fake_run(result):
    """模拟 asyncio.run：close 掉传入的 coroutine（避免 unawaited warning）后返回结果。"""
    def _inner(coro):
        coro.close()
        return result
    return _inner


def _fake_run_raises(exc):
    def _inner(coro):
        coro.close()
        raise exc
    return _inner


def test_login_via_qr_success_writes_disk(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOFISH_COOKIES_PATH", str(tmp_path / "cookies.json"))
    fake = [
        {"name": "_m_h5_tk", "value": "t", "domain": ".goofish.com", "path": "/"},
        {"name": "unb", "value": "u", "domain": ".goofish.com", "path": "/"},
        {"name": "cookie2", "value": "c", "domain": ".taobao.com", "path": "/"},
        {"name": "sgcookie", "value": "s", "domain": ".taobao.com", "path": "/"},
    ]
    with patch.object(qr_login, "asyncio") as mock_async:
        mock_async.run.side_effect = _fake_run(fake)
        out = qr_login.login_via_qr(timeout=10, persist=True)

    assert out == fake
    assert (tmp_path / "cookies.json").exists()


def test_login_via_qr_success_no_persist(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOFISH_COOKIES_PATH", str(tmp_path / "cookies.json"))
    fake = [
        {"name": "_m_h5_tk", "value": "t", "domain": ".goofish.com", "path": "/"},
        {"name": "unb", "value": "u", "domain": ".goofish.com", "path": "/"},
        {"name": "cookie2", "value": "c", "domain": ".taobao.com", "path": "/"},
    ]
    with patch.object(qr_login, "asyncio") as mock_async:
        mock_async.run.side_effect = _fake_run(fake)
        out = qr_login.login_via_qr(timeout=10, persist=False)

    assert out == fake
    assert not (tmp_path / "cookies.json").exists()


def test_login_via_qr_timeout_returns_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOFISH_COOKIES_PATH", str(tmp_path / "cookies.json"))
    with patch.object(qr_login, "asyncio") as mock_async:
        mock_async.run.side_effect = _fake_run([])  # 模拟超时没拿到 cookies
        out = qr_login.login_via_qr(timeout=5, persist=True)

    assert out == []
    # 空结果不应写盘
    assert not (tmp_path / "cookies.json").exists()


def test_login_via_qr_swallows_playwright_exception():
    with patch.object(qr_login, "asyncio") as mock_async:
        mock_async.run.side_effect = _fake_run_raises(RuntimeError("chrome not installed"))
        out = qr_login.login_via_qr(timeout=5, persist=False)
    assert out == []


def test_login_via_qr_respects_env_timeout(monkeypatch):
    """timeout=None 时读 GOOFISH_QR_TIMEOUT，传给 _login_via_qr_async。"""
    monkeypatch.setenv("GOOFISH_QR_TIMEOUT", "30")
    captured: list[int] = []

    async def _record(t):
        captured.append(t)
        return []

    monkeypatch.setattr(qr_login, "_login_via_qr_async", _record)
    out = qr_login.login_via_qr(persist=False)

    assert captured == [30]
    assert out == []


def test_login_via_qr_env_invalid_falls_back(monkeypatch):
    """Copilot review：env 非整数不能让命令崩，要 warn + 回退默认。"""
    monkeypatch.setenv("GOOFISH_QR_TIMEOUT", "not-a-number")
    captured: list[int] = []

    async def _record(t):
        captured.append(t)
        return []

    monkeypatch.setattr(qr_login, "_login_via_qr_async", _record)
    # 不应抛 ValueError
    out = qr_login.login_via_qr(persist=False)

    assert captured == [qr_login._DEFAULT_QR_TIMEOUT]
    assert out == []


def test_login_via_qr_explicit_timeout_wins_over_env(monkeypatch):
    """显式传 timeout 时不读 env。"""
    monkeypatch.setenv("GOOFISH_QR_TIMEOUT", "999")
    captured: list[int] = []

    async def _record(t):
        captured.append(t)
        return []

    monkeypatch.setattr(qr_login, "_login_via_qr_async", _record)
    qr_login.login_via_qr(timeout=42, persist=False)

    assert captured == [42]


@pytest.mark.parametrize(
    "cookies,expected",
    [
        ([{"name": "_m_h5_tk", "value": "a"},
          {"name": "unb", "value": "b"},
          {"name": "cookie2", "value": "c"}], True),
        ([{"name": "_m_h5_tk", "value": "a"},
          {"name": "unb", "value": "b"}], False),  # 缺 cookie2
        ([{"name": "_m_h5_tk", "value": "a"},
          {"name": "unb", "value": ""},  # unb 为空等于没有
          {"name": "cookie2", "value": "c"}], False),
        ([], False),
    ],
)
def test_has_all_login_cookies(cookies, expected):
    assert qr_login._has_all_login_cookies(cookies) is expected


class _FakeFrame:
    def __init__(self, url):
        self.url = url


class _FakePage:
    def __init__(self, frames):
        self.frames = frames


async def test_find_passport_frame_matches_by_url():
    page = _FakePage([
        _FakeFrame("https://www.goofish.com/login"),
        _FakeFrame("https://passport.goofish.com/mini_login.htm?appName=xianyu"),
    ])
    frame = await qr_login._find_passport_frame(page, timeout_ms=1000)
    assert frame is page.frames[1]


async def test_find_passport_frame_none_when_absent():
    page = _FakePage([_FakeFrame("https://www.goofish.com/login")])
    frame = await qr_login._find_passport_frame(page, timeout_ms=500)
    assert frame is None


@pytest.mark.parametrize("exc_type", ["BrowserNotFoundError", "BrowserDisplayError"])
def test_login_via_qr_surfaces_browser_setup_errors(exc_type):
    """找不到浏览器 / 无显示器要带提示抛出，不能被吞成后续的"cookie 缺失"。"""
    from goofish_cli.core import errors

    exc = getattr(errors, exc_type)("GOOFISH_CHROME_CHANNEL hint")
    with patch.object(qr_login, "asyncio") as mock_async:
        mock_async.run.side_effect = _fake_run_raises(exc)
        with pytest.raises(getattr(errors, exc_type), match="GOOFISH_CHROME_CHANNEL"):
            qr_login.login_via_qr(timeout=5, persist=False)
