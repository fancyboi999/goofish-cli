"""对外接口：MCP 工具面与错误协议、命令行输出、内置 Skills 安装。"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from mcp import Client, MCPError
from mcp_types import INVALID_PARAMS

from goofish_cli import mcp_server
from goofish_cli.commands.skills.install import install
from goofish_cli.core import browser_host, output
from goofish_cli.core.errors import PartialResultError
from goofish_cli.core.output import Format, render
from goofish_cli.core.registry import Command

WRITES = {
    "item_delete", "item_polish", "item_publish", "item_update", "media_upload", "message_send",
}
ADMIN = {"auth_login", "auth_reset_guard", "skills_install"}


@pytest.fixture
def server(monkeypatch):
    fresh = mcp_server.GoofishMCPServer("goofish-test")
    monkeypatch.setattr(mcp_server, "mcp", fresh)
    return fresh


@pytest.fixture
def tools(server, monkeypatch):
    async def listed(**env):
        for name, value in env.items():
            monkeypatch.setenv(f"GOOFISH_MCP_{name}", value)
        mcp_server._register_all()
        async with Client(server) as client:
            return {tool.name: tool for tool in (await client.list_tools()).tools}

    return listed


async def test_agents_see_business_tools_but_not_admin_or_streaming_ones(tools):
    names = set(await tools())
    assert WRITES | {"item_get", "search_items", "message_list_chats", "auth_status"} <= names
    assert not names & (ADMIN | {"message_watch"})


async def test_read_only_agents_get_no_write_tools(tools):
    names = set(await tools(READ_ONLY="1"))
    assert "item_get" in names
    assert not names & (WRITES | ADMIN)


async def test_allow_and_exclude_lists_cannot_expose_the_streaming_tool(tools):
    names = set(await tools(INCLUDE_ADMIN="1", ALLOW_TOOLS="message_watch, auth_login, item_get, item_view", EXCLUDE_TOOLS="item_view"))
    assert names == {"auth_login", "item_get"}


async def test_every_tool_that_changes_something_says_so(tools):
    listed = await tools(INCLUDE_ADMIN="1")
    assert {name for name, tool in listed.items() if not tool.annotations.read_only_hint} == WRITES | ADMIN
    schema = listed["item_update"].input_schema
    assert schema["required"] == ["item_id"]
    assert {"type": "array", "items": {"type": "string"}} in schema["properties"]["attr"]["anyOf"]


@pytest.mark.parametrize("mode", ["auto", "legacy"])
async def test_results_and_failures_follow_the_protocol(account, gateway, server, mode):
    mcp_server._register_all()
    gateway.on("mtop.taobao.idle.pc.detail", {"itemDO": {"itemId": "123", "title": "键盘"}}, "RGV587_ERROR::SM")
    async with Client(server, mode=mode) as client:
        found = await client.call_tool("item_get", {"item_id": "123"})
        failed = await client.call_tool("item_get", {"item_id": "123"})
        with pytest.raises(MCPError) as unknown:
            await client.call_tool("nope", {})
    assert (found.is_error, found.structured_content["data"]["title"]) == (False, "键盘")
    assert (failed.is_error, failed.structured_content["error_type"]) == (True, "RiskControlError")
    assert json.loads(failed.content[0].text) == failed.structured_content
    assert unknown.value.error.code == INVALID_PARAMS


async def test_partial_failure_keeps_the_data_already_fetched(server):
    def partial():
        raise PartialResultError("第 2 页失败", {"items": [1]}, {"error_type": "blocked"})

    mcp_server._register_one(Command(namespace="fake", name="tool", description="d", func=partial))
    async with Client(server) as client:
        result = await client.call_tool("fake_tool", {})
    assert result.is_error
    assert result.structured_content == {
        "ok": False, "data": {"items": [1]}, "error": {"error_type": "blocked"}, "message": "第 2 页失败",
    }


@pytest.mark.parametrize("sandbox", ["0", "1"])
def test_server_shares_a_browser_only_outside_the_sandbox(server, monkeypatch, sandbox):
    monkeypatch.setenv("GOOFISH_DESKTOP_SANDBOX", sandbox)
    monkeypatch.setattr(mcp_server.sys, "stdin", SimpleNamespace(isatty=lambda: False))
    shared = []
    monkeypatch.setattr(server, "run", lambda: shared.append(browser_host._host is not None))
    mcp_server.main()
    assert shared == [sandbox == "0"]
    assert browser_host._host is None


def test_server_started_in_a_terminal_explains_itself(monkeypatch, capsys):
    monkeypatch.setattr(mcp_server.sys, "stdin", SimpleNamespace(isatty=lambda: True))
    with pytest.raises(SystemExit) as stopped:
        mcp_server.main()
    assert stopped.value.code == 2
    assert "goofish --help" in capsys.readouterr().err


# ── 输出 ──────────────────────────────────────────────────


@pytest.fixture
def printed(capsys, monkeypatch):
    # 测试里的 stdout 不是终端，默认会把表格降级成 JSON。
    monkeypatch.setattr(output, "effective_format", lambda fmt: fmt)

    def run(data, fmt, columns=None):
        render(data, fmt, columns)
        return capsys.readouterr().out

    return run


@pytest.mark.parametrize("text", ["[nikon] 50mm", "尼康[/b]镜头", "快门 :key: 正常"])
def test_table_prints_seller_text_literally(printed, text):
    assert printed([{text: text}], Format.TABLE).count(text) == 2


def test_markdown_cells_survive_pipes_and_line_breaks(printed):
    assert printed([{"款式|颜色": "镜头 | 近新\r\n可试机\r带盒\n无票"}, {"款式|颜色": r"A\|B"}], Format.MD).splitlines() == [
        r"| 款式\|颜色 |", "| --- |", r"| 镜头 \| 近新<br>可试机<br>带盒<br>无票 |", r"| A\\\|B |",
    ]


@pytest.mark.parametrize(("data", "columns", "rows"), [
    ({"items": [{"id": "a"}, {"id": "b"}], "total": 2}, ["id"], ["a", "b"]),
    ({"orders": [{"id": "a"}], "id_count": 1}, ["id"], ["a"]),
    ({"sessions": [{"id": "a"}], "has_more": False}, None, ["a"]),
    ([{"id": "a"}, {"id": "b"}], None, ["a", "b"]),
    ({"id": "a", "all": [{"id": "x"}, {"id": "y"}]}, ["id"], ["a"]),
])
def test_lists_print_one_row_per_record(printed, data, columns, rows):
    assert printed(data, Format.CSV, columns).split() == ["id", *rows]


def test_dry_run_preview_is_never_cut_down_to_a_table(printed):
    preview = {"dry_run": True, "would_overwrite": {"title": "新标题"}}
    assert json.loads(printed(preview, Format.TABLE, ["item_id"])) == preview


def test_piped_output_is_json(capsys):
    render({"items": [], "total": 0}, Format.TABLE, ["id"])
    assert json.loads(capsys.readouterr().out) == {"items": [], "total": 0}


# ── Skills 安装 ───────────────────────────────────────────


def test_skills_install_never_discards_user_edits_unless_forced(home):
    target = Path.home() / ".claude" / "skills"
    available = install(list=True)
    assert available
    assert not target.exists()

    installed = install()
    assert [row["skill"] for row in installed] == [row["skill"] for row in available]
    assert all((Path(row["path"]) / "SKILL.md").is_file() for row in installed)

    edited, replaced = (Path(row["path"]) for row in installed[:2])
    (edited / "SKILL.md").write_text("我的修改")
    assert {row["status"] for row in install()} == {"skipped (exists)"}
    assert (edited / "SKILL.md").read_text() == "我的修改"

    replaced.rename(replaced.with_name("moved"))
    replaced.write_text("同名文件")
    assert {row["status"] for row in install(force=True)} == {"installed"}
    assert (edited / "SKILL.md").read_text() != "我的修改"
    assert replaced.is_dir()
