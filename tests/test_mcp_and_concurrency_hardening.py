"""MCP 工具面收敛、MTOP 严格状态校验与多进程状态并发锁回归测试。"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import pytest
import requests

from goofish_cli import mcp_server
from goofish_cli.core import mtop, refresh
from goofish_cli.core import session as session_mod
from goofish_cli.core import token as token_mod
from goofish_cli.core.errors import GoofishError, RiskControlError
from goofish_cli.core.session import Session, write_cookies_json


def test_mcp_default_excludes_watch_and_admin(monkeypatch):
    for var in (
        "GOOFISH_MCP_READ_ONLY",
        "GOOFISH_MCP_INCLUDE_ADMIN",
        "GOOFISH_MCP_ALLOW_TOOLS",
        "GOOFISH_MCP_EXCLUDE_TOOLS",
    ):
        monkeypatch.delenv(var, raising=False)
    names = {mcp_server._tool_name(cmd) for cmd in mcp_server._selected_commands()}
    assert "message_watch" not in names
    assert "auth_login" not in names
    assert "auth_reset_guard" not in names
    assert "skills_install" not in names
    assert {"item_get", "search_items", "message_list_chats", "message_send"} <= names


def test_mcp_read_only_hides_all_write_and_admin_tools(monkeypatch):
    monkeypatch.setenv("GOOFISH_MCP_READ_ONLY", "1")
    monkeypatch.delenv("GOOFISH_MCP_INCLUDE_ADMIN", raising=False)
    selected = mcp_server._selected_commands()
    names = {mcp_server._tool_name(cmd) for cmd in selected}
    assert all(not cmd.write for cmd in selected)
    assert "message_send" not in names
    assert "item_delete" not in names
    assert "item_publish" not in names
    assert "message_watch" not in names
    assert {"item_get", "item_view", "search_items", "message_list_chats", "auth_status"} <= names


def test_mcp_never_exposes_message_watch_even_with_allow_override(monkeypatch):
    monkeypatch.setenv("GOOFISH_MCP_INCLUDE_ADMIN", "1")
    monkeypatch.setenv("GOOFISH_MCP_ALLOW_TOOLS", "message_watch,auth_login,item_get")
    names = {mcp_server._tool_name(cmd) for cmd in mcp_server._selected_commands()}
    assert "message_watch" not in names
    assert {"auth_login", "item_get"} == names


@pytest.mark.parametrize(
    "raw",
    [
        {},
        {"ret": []},
        {"ret": None},
        {"ret": "SUCCESS::str-not-list"},
        {"ret": ["SUCCESSFUL::not-exact"]},
        {"ret": ["NOT_SUCCESS::nope"]},
        {"ret": [""]},
    ],
)
def test_mtop_classify_rejects_empty_or_ambiguous_success(raw):
    with pytest.raises(GoofishError):
        mtop._classify_error(raw, "mtop.test")


def _mtop_session(status_code, body):
    class FakeResp:
        def json(self):
            if isinstance(body, Exception):
                raise body
            return body

    resp = FakeResp()
    resp.status_code = status_code

    class FakeHttp:
        def __init__(self):
            self.cookies = requests.cookies.RequestsCookieJar()
            self.cookies.set("_m_h5_tk", "abc_123")

        def post(self, *args, **kwargs):
            return resp

    return Session(http=FakeHttp(), unb="test-user", tracknick="", device_id="dev-1")


@pytest.mark.parametrize(
    ("body", "error", "message"),
    [
        (ValueError("html"), GoofishError, "HTTP 502"),
        ({"unexpected": True}, GoofishError, "HTTP 502"),
        ({"ret": ["RGV587_ERROR::SM::哎哟喂"]}, RiskControlError, "风控"),
        ({"ret": ["SUCCESS::调用成功"]}, GoofishError, "HTTP 502"),
    ],
)
def test_mtop_call_classifies_ret_before_http_status(body, error, message):
    with pytest.raises(error, match=message):
        mtop.call(_mtop_session(502, body), "mtop.test", {}, _auto_refresh=False)


def test_mtop_call_wraps_non_json_body():
    class FakeResp:
        status_code = 200

        def json(self):
            raise ValueError("not json")

    class FakeHttp:
        def __init__(self):
            self.cookies = requests.cookies.RequestsCookieJar()
            self.cookies.set("_m_h5_tk", "abc_123")

        def post(self, *args, **kwargs):
            return FakeResp()

    sess = Session(http=FakeHttp(), unb="test-user", tracknick="", device_id="dev-1")
    with pytest.raises(GoofishError, match="有效的 JSON"):
        mtop.call(sess, "mtop.test", {})


def test_refresh_does_not_clobber_concurrent_login_and_reloads_winner(tmp_path, monkeypatch):
    cookie_file = tmp_path / "cookies.json"
    monkeypatch.setenv("GOOFISH_COOKIES_PATH", str(cookie_file))
    monkeypatch.setattr(session_mod, "DEVICE_CACHE_PATH", tmp_path / "device.json")

    write_cookies_json(
        cookie_file,
        [
            {"name": "unb", "value": "test-user", "domain": ".goofish.com", "path": "/"},
            {"name": "_m_h5_tk", "value": "old_1", "domain": ".goofish.com", "path": "/"},
            {"name": "cookie2", "value": "c_old", "domain": ".goofish.com", "path": "/"},
        ],
    )
    sess = Session.load(cookie_file)

    def fake_browser_run(coro):
        coro.close()
        write_cookies_json(
            cookie_file,
            [
                {"name": "unb", "value": "test-user", "domain": ".goofish.com", "path": "/"},
                {
                    "name": "_m_h5_tk",
                    "value": "winner_from_b_2",
                    "domain": ".goofish.com",
                    "path": "/",
                },
                {"name": "cookie2", "value": "c_winner", "domain": ".goofish.com", "path": "/"},
            ],
        )
        return [
            {"name": "unb", "value": "test-user", "domain": ".goofish.com", "path": "/"},
            {"name": "_m_h5_tk", "value": "stale_from_a_1", "domain": ".goofish.com", "path": "/"},
            {"name": "cookie2", "value": "c_stale", "domain": ".goofish.com", "path": "/"},
        ]

    with patch.object(refresh, "asyncio") as mock_async:
        mock_async.run.side_effect = fake_browser_run
        ok = refresh.refresh_cookies_via_browser(sess)

    assert ok is True
    reloaded = Session.load(cookie_file)
    assert reloaded.http.cookies.get("_m_h5_tk") == "winner_from_b_2"
    assert sess.http.cookies.get("_m_h5_tk") == "winner_from_b_2"


async def test_refresh_works_inside_running_event_loop(monkeypatch):
    http = requests.Session()
    http.cookies.update({"unb": "test-user", "_m_h5_tk": "old_1", "cookie2": "c1"})
    sess = Session(http=http, unb="test-user", tracknick="", device_id="dev-1")

    async def fake_refresh_async(_inject):
        return [
            {"name": "unb", "value": "test-user", "domain": ".goofish.com", "path": "/"},
            {"name": "_m_h5_tk", "value": "fresh_9", "domain": ".goofish.com", "path": "/"},
            {"name": "cookie2", "value": "c_fresh", "domain": ".goofish.com", "path": "/"},
        ]

    monkeypatch.setattr(refresh, "_refresh_async", fake_refresh_async)
    ok = refresh.refresh_cookies_via_browser(sess, persist=False)
    assert ok is True
    assert sess.http.cookies.get("_m_h5_tk") == "fresh_9"


def test_device_id_locked_concurrent_mint(tmp_path, monkeypatch):
    monkeypatch.setattr(session_mod, "DEVICE_CACHE_PATH", tmp_path / "device.json")
    mint_calls = 0

    def fake_gen(unb: str) -> str:
        nonlocal mint_calls
        mint_calls += 1
        return f"dev-{unb}-{mint_calls}"

    monkeypatch.setattr(session_mod, "generate_device_id", fake_gen)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(lambda _: session_mod._load_or_mint_device_id("test-user"), range(4))
        )

    assert len(set(results)) == 1
    assert mint_calls == 1


def test_im_token_cache_matches_device_id_and_dedupes_concurrent_fetch(tmp_path, monkeypatch):
    monkeypatch.setattr(token_mod, "TOKEN_CACHE", tmp_path / "im_token.json")
    monkeypatch.delenv("GOOFISH_IM_TOKEN", raising=False)
    calls: list[str] = []

    def fake_call(sess, *, api, data, **_kwargs):
        calls.append(data["deviceId"])
        return {"ret": ["SUCCESS::ok"], "data": {"accessToken": f"tok-{data['deviceId']}"}}

    monkeypatch.setattr(token_mod, "call", fake_call)
    s_a = Session(http=requests.Session(), unb="test-user", tracknick="", device_id="dev-A")
    s_b = Session(http=requests.Session(), unb="test-user", tracknick="", device_id="dev-B")

    with ThreadPoolExecutor(max_workers=4) as pool:
        res_a = list(pool.map(lambda _: token_mod.get_access_token(s_a), range(4)))
    assert res_a == ["tok-dev-A"] * 4
    assert calls == ["dev-A"]

    assert token_mod.get_access_token(s_b) == "tok-dev-B"
    assert calls == ["dev-A", "dev-B"]
