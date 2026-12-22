import json
from types import SimpleNamespace

import pytest
from mcp import Client, MCPError
from mcp_types import INVALID_PARAMS

from goofish_cli import mcp_server
from goofish_cli.core.errors import PartialResultError, RiskControlError
from goofish_cli.core.registry import Command


def test_main_rejects_interactive_terminal(monkeypatch, capsys):
    monkeypatch.setattr(mcp_server.sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr(mcp_server, "_register_all", lambda: pytest.fail("registered tools"))
    monkeypatch.setattr(mcp_server.mcp, "run", lambda: pytest.fail("started MCP server"))

    with pytest.raises(SystemExit) as exc_info:
        mcp_server.main()

    assert exc_info.value.code == 2
    stderr = capsys.readouterr().err
    assert "MCP stdio server" in stderr
    assert "goofish --help" in stderr


def test_main_starts_mcp_server_for_piped_stdin(monkeypatch):
    calls = []
    monkeypatch.setattr(mcp_server.sys, "stdin", SimpleNamespace(isatty=lambda: False))
    monkeypatch.setattr(mcp_server, "_register_all", lambda: calls.append("register"))
    monkeypatch.setattr(mcp_server.mcp, "run", lambda: calls.append("run"))

    mcp_server.main()

    assert calls == ["register", "run"]


def test_all_commands_register_as_mcp_tools():
    mcp_server._register_all()


async def test_new_optional_schemas():
    mcp_server._register_all()
    tools = {t.name: t for t in await mcp_server.mcp.list_tools()}
    for name, params in {
        "item_publish": ["attr", "dry_run"],
        "item_update": ["attr", "clear_attrs", "attributes_json"],
        "message_list_chats": ["fast", "exclude_system"],
    }.items():
        schema = tools[name].input_schema
        assert set(params) <= schema["properties"].keys()
        assert not set(params) & set(schema.get("required", []))
        for param in params:
            field = schema["properties"][param]
            if param == "attr":
                assert {"type": "array", "items": {"type": "string"}} in field["anyOf"]
            elif param == "attributes_json":
                assert field["type"] == "string" and field["default"] == ""
            else:
                assert field["type"] == "boolean" and field["default"] is False


@pytest.fixture
def inline_tools(monkeypatch):
    async def inline(func, **kwargs):
        return func(**kwargs)
    monkeypatch.setattr(mcp_server.asyncio, "to_thread", inline)


async def test_legacy_update_dry_run(inline_tools):
    mcp_server._register_all()
    call = await mcp_server.mcp.call_tool(
        "item_update", {"item_id": "123", "price": 1, "dry_run": True}
    )
    result = call.structured_content
    assert result["ok"]
    assert result["data"]["would_overwrite"] == {"itemPriceDTO": {"priceInCent": "100"}}


def _fake_command(monkeypatch, func):
    """用一条假命令替换业务命令，经真实 SDK 客户端走完整的协议编解码。"""
    server = mcp_server.GoofishMCPServer("goofish-test")
    monkeypatch.setattr(mcp_server, "mcp", server)
    mcp_server._register_one(
        Command(namespace="fake", name="tool", description="d", func=func)
    )
    return server


@pytest.mark.parametrize("mode", ["auto", "legacy"])
async def test_business_failure_sets_is_error_and_keeps_payload(monkeypatch, mode):
    def fail():
        raise RiskControlError("需要人工验证")

    async with Client(_fake_command(monkeypatch, fail), mode=mode) as client:
        result = await client.call_tool("fake_tool", {})

    expected = {"ok": False, "error_type": "RiskControlError", "message": "需要人工验证"}
    assert result.is_error is True
    assert result.structured_content == expected
    assert json.loads(result.content[0].text) == expected


async def test_partial_failure_sets_is_error_and_keeps_partial_data(monkeypatch):
    def partial():
        raise PartialResultError("第 2 页失败", {"items": [1]}, {"type": "timeout"})

    async with Client(_fake_command(monkeypatch, partial)) as client:
        result = await client.call_tool("fake_tool", {})

    assert result.is_error is True
    assert result.structured_content["ok"] is False
    assert result.structured_content["data"] == {"items": [1]}
    assert result.structured_content["error"] == {"type": "timeout"}


async def test_success_is_not_error(monkeypatch):
    async with Client(_fake_command(monkeypatch, lambda: {"x": 1})) as client:
        result = await client.call_tool("fake_tool", {})
    assert result.is_error is False
    assert result.structured_content == {"ok": True, "data": {"x": 1}}


@pytest.mark.parametrize("mode", ["auto", "legacy"])
async def test_unknown_tool_is_protocol_error(monkeypatch, mode):
    async with Client(_fake_command(monkeypatch, lambda: {}), mode=mode) as client:
        with pytest.raises(MCPError) as exc_info:
            await client.call_tool("nope", {})
    assert exc_info.value.error.code == INVALID_PARAMS


async def test_read_only_hint_matches_side_effects(monkeypatch):
    monkeypatch.setenv("GOOFISH_MCP_INCLUDE_ADMIN", "1")
    monkeypatch.setattr(mcp_server, "mcp", mcp_server.GoofishMCPServer("goofish-test"))
    mcp_server._register_all()
    tools = await mcp_server.mcp.list_tools()
    writable = {t.name for t in tools if not t.annotations.read_only_hint}
    assert writable == {
        "auth_login", "auth_reset_guard", "skills_install", "media_upload",
        "item_delete", "item_polish", "item_publish", "item_update", "message_send",
    }
