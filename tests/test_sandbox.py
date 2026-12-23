"""沙箱：只动自己的容器，不回退到本机桌面，登录态不丢不串。"""
from __future__ import annotations

import json
from contextlib import asynccontextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from goofish_cli.cli import app
from goofish_cli.commands.item.get import get
from goofish_cli.core import browser, qr_login, sandbox_browser
from goofish_cli.core.browser import goofish_page
from goofish_cli.core.errors import AuthRequiredError, GoofishError
from goofish_cli.core.session import Session, write_cookies_json
from goofish_cli.sandbox import cli, interactive, runtime

from .conftest import Request, Response, Tab, showing

runner = CliRunner()


class Docker:
    """按资源名应答 inspect，记录其余命令。"""

    def __init__(self):
        self.container = self.volume = None
        self.calls: list[list[str]] = []
        self.replies: list[tuple[int, str]] = []

    def running(self, host="127.0.0.1", port="16080", owned=True, up=True):
        self.container = {
            "Config": {"Labels": {cli.OWNER: "true"} if owned else {}},
            "State": {"Running": up},
            "HostConfig": {"PortBindings": {"6080/tcp": [{"HostIp": host, "HostPort": port}]}},
        }

    def run(self, argv, **_):
        assert argv[0] == "docker"
        argv = argv[1:]
        if argv[1] == "inspect":
            found = {"container": self.container, "volume": self.volume}.get(argv[0])
            return SimpleNamespace(returncode=not found, stdout=json.dumps([found]), stderr="No such object")
        self.calls.append(argv)
        if argv[0] == "run":
            host, port, _ = argv[argv.index("-p") + 1].split(":")
            self.running(host, port)
        code, stdout = self.replies.pop(0) if self.replies else (0, "")
        return SimpleNamespace(returncode=code, stdout=stdout, stderr="")


@pytest.fixture
def docker(monkeypatch):
    fake = Docker()
    monkeypatch.setattr(cli.subprocess, "run", fake.run)
    monkeypatch.setattr(cli, "_ready", lambda *_: None)
    return fake


def sandbox(*args):
    return runner.invoke(app, ["sandbox", *args])


def test_commands_run_inside_with_arguments_and_exit_code_intact(docker):
    docker.running()
    docker.replies = [(23, "")]
    query = "机械键盘; $(do-not-execute)"
    assert sandbox("run", "search", "items", query, "--help").exit_code == 23
    assert docker.calls == [["exec", "-i", cli.CONTAINER, "goofish", "search", "items", query, "--help"]]


def test_first_start_exposes_the_desktop_only_to_this_machine(docker):
    result = sandbox("start", "--port", "17000")
    assert result.exit_code == 0, result.output
    assert result.stdout.startswith("http://127.0.0.1:17000/")
    options = next(call for call in docker.calls if call[0] == "run")
    assert "127.0.0.1:17000:6080" in options
    assert any(cli.VOLUME in option for option in options)


@pytest.mark.parametrize(("state", "command", "message"), [
    ({}, ["run", "auth", "status"], "沙箱未运行"),
    ({"up": False}, ["mcp"], "沙箱未运行"),
    ({"owned": False}, ["stop"], "不属于 goofish"),
    ({"host": "0.0.0.0", "up": False}, ["start"], "127.0.0.1"),
])
def test_unsafe_or_missing_containers_are_left_alone(docker, state, command, message):
    if state:
        docker.running(**state)
    result = sandbox(*command)
    assert (result.exit_code, message in result.output, docker.calls) == (1, True, [])


def test_someone_elses_volume_is_never_reused(docker):
    docker.volume = {"Labels": {}}
    result = sandbox("start")
    assert (result.exit_code, "不属于 goofish" in result.output, docker.calls) == (1, True, [])


def test_missing_docker_is_reported_instead_of_falling_back(monkeypatch):
    def missing(*_, **__):
        raise FileNotFoundError

    monkeypatch.setattr(cli.subprocess, "run", missing)
    result = sandbox("start")
    assert (result.exit_code, "找不到 Docker" in result.output) == (1, True)


def test_mcp_bridge_keeps_stdout_clean_and_forwards_only_tool_filters(docker, monkeypatch):
    docker.running()
    monkeypatch.setenv("GOOFISH_MCP_READ_ONLY", "1")
    monkeypatch.setenv("GOOFISH_COOKIES_PATH", "/not/forwarded")
    assert sandbox("mcp").stdout == ""
    assert docker.calls == [["exec", "-i", "-e", "GOOFISH_MCP_READ_ONLY", cli.CONTAINER, "goofish-cli"]]


@pytest.mark.parametrize(("valid", "code"), [(True, 0), (False, 77)])
def test_login_is_confirmed_by_the_platform_and_never_printed(docker, valid, code):
    docker.running()
    docker.replies = [(0, '{"unb": "private-account"}'), (0, json.dumps({"valid": valid, "nick": "private-nick"}))]
    result = sandbox("login")
    assert result.exit_code == code
    assert "private" not in result.output


def test_restart_drops_old_tabs_but_keeps_the_login(monkeypatch):
    default = Path.home() / ".goofish-cli" / "desktop-profile" / "Default"
    (default / "Sessions").mkdir(parents=True)
    (default / "Cookies").write_bytes(b"login")
    chromium = SimpleNamespace(executable_path="/chrome")
    monkeypatch.setattr(runtime, "sync_playwright", lambda: nullcontext(SimpleNamespace(chromium=chromium)))
    launched = []
    monkeypatch.setattr(runtime.os, "execv", lambda path, args: launched.append(args))
    runtime.main()
    assert "--remote-debugging-address=127.0.0.1" in launched[0]
    assert [path.name for path in default.iterdir()] == ["Cookies"]


# ── 容器内的浏览器 ────────────────────────────────────────


def login(user, *extra):
    names = ("unb", "_m_h5_tk", "cookie2", *extra)
    return [{"name": n, "value": f"{user}-{n}", "domain": ".goofish.com", "path": "/"} for n in names]


@pytest.fixture
def desktop(home, monkeypatch):
    """常驻浏览器里已登录账号 a，CLI 保存的也是 a。"""
    write_cookies_json(home / "cookies.json", login("a"))
    jar = login("a")

    async def cookies():
        return list(jar)

    async def add_cookies(new):
        jar.extend(new)

    async def bring_to_front():
        pass

    context = SimpleNamespace(cookies=cookies, add_cookies=add_cookies, pages=[SimpleNamespace(bring_to_front=bring_to_front)])

    async def connect(_):
        return SimpleNamespace(contexts=[context])

    @asynccontextmanager
    async def playwright():
        yield SimpleNamespace(chromium=SimpleNamespace(connect_over_cdp=connect))

    monkeypatch.setattr(sandbox_browser, "async_playwright", playwright)
    monkeypatch.setattr(sandbox_browser, "ROOT", home)
    monkeypatch.setattr(sandbox_browser, "STATE_PATH", home / "desktop-session.enc")
    monkeypatch.setattr(sandbox_browser, "_generation", lambda: "first-boot")
    return jar


@pytest.mark.parametrize("cookies", [None, login("a")])
async def test_login_saved_by_another_process_survives_the_browser_exit(desktop, home, cookies):
    async with sandbox_browser.sandbox_page(cookies=cookies):
        write_cookies_json(home / "cookies.json", login("b"))
    assert Session.load().unb == "b-unb"


async def test_tokens_refreshed_by_the_browser_are_saved(desktop):
    async with sandbox_browser.sandbox_page():
        desktop[1]["value"] = "rotated"
    assert Session.load().http.cookies.get("_m_h5_tk") == "rotated"


async def test_restart_restores_lost_cookies_without_rolling_back_newer_ones(desktop, monkeypatch):
    desktop += login("a", "session-only")[-1:]
    async with sandbox_browser.sandbox_page():
        pass
    desktop.pop()
    desktop[1]["value"] = "newer"
    monkeypatch.setattr(sandbox_browser, "_generation", lambda: "second-boot")
    async with sandbox_browser.sandbox_page():
        assert [(c["name"], c["value"]) for c in desktop] == [
            ("unb", "a-unb"), ("_m_h5_tk", "newer"), ("cookie2", "a-cookie2"), ("session-only", "a-session-only"),
        ]


async def test_sandbox_refuses_mismatched_accounts_and_concurrent_use(desktop):
    async with sandbox_browser.sandbox_page():
        with pytest.raises(GoofishError, match="另一个任务"):
            async with sandbox_browser.sandbox_page():
                pass
    desktop[:] = login("b")
    with pytest.raises(AuthRequiredError, match="账号"):
        async with sandbox_browser.sandbox_page():
            pass


async def test_broken_virtual_display_never_opens_a_local_browser(monkeypatch):
    monkeypatch.setenv("GOOFISH_DESKTOP_SANDBOX", "1")
    monkeypatch.setenv("DISPLAY", ":99")
    with pytest.raises(GoofishError, match="不会回退"):
        async with goofish_page(cookies={}):
            pass


@pytest.mark.parametrize("signal", ["新会话", "平台确认"])
async def test_sandbox_login_waits_for_proof_of_a_new_login(monkeypatch, instant, signal):
    """常驻浏览器里本来就有旧 cookie，齐全不等于这次扫码成功。"""
    jar, polls = login("a"), []

    async def cookies():
        polls.append(1)
        if len(polls) == 4 and signal == "新会话":
            jar[2]["value"] = "new"
        if len(polls) == 4 and signal == "平台确认":
            page.respond(Response(Request("mtop.taobao.idlemessage.pc.loginuser.get", {}), {"ret": ["SUCCESS::"]}))
        return [dict(cookie) for cookie in jar]

    page = Tab(context=SimpleNamespace(cookies=cookies))
    monkeypatch.setenv("GOOFISH_DESKTOP_SANDBOX", "1")
    monkeypatch.setattr(browser, "goofish_page", showing(page))
    records = await qr_login._login_via_qr_async(5)
    assert {r["name"] for r in records} == {"unb", "_m_h5_tk", "cookie2"}
    assert len(polls) >= 4


def test_item_details_come_from_the_sandbox_page(monkeypatch):
    request = Request("mtop.taobao.idle.pc.detail", {"itemId": "123"})
    body = {"ret": ["SUCCESS::"], "data": {"itemDO": {"itemId": "123", "title": "键盘"}}}
    monkeypatch.setenv("GOOFISH_DESKTOP_SANDBOX", "1")
    monkeypatch.setattr(browser, "goofish_page", showing(Tab(Response(request, body))))
    assert get("123", compact=True)["title"] == "键盘"


async def test_manual_verification_keeps_the_page_the_user_is_on(monkeypatch):
    request = Request("mtop.taobao.idle.pc.detail", {"itemId": "123"})
    page = Tab()
    page.url = "https://www.goofish.com/item?id=123"
    monkeypatch.setattr(interactive, "goofish_page", showing(page))
    # 用户通过验证后，页面自己收到成功响应。
    monkeypatch.setattr("builtins.print", lambda *_, **__: page.respond(
        Response(request, {"ret": ["SUCCESS::"], "data": {"itemDO": {"itemId": "123"}}})
    ) if page.listeners["response"] else None)
    await interactive.verify_item("123", 1)
    assert page.url == "https://www.goofish.com/item?id=123"
