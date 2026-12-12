from types import SimpleNamespace

import pytest

from goofish_cli import mcp_server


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
        schema = tools[name].inputSchema
        assert set(params) <= schema["properties"].keys()
        assert not set(params) & set(schema.get("required", []))


async def test_structured_cooldown_envelope(monkeypatch):
    from goofish_cli.core.errors import EditCooldownError
    async def inline(func, **kwargs):
        return func(**kwargs)
    monkeypatch.setattr(mcp_server.asyncio, "to_thread", inline)
    handlers = {}
    def register(**kwargs):
        def wrap(fn):
            handlers[kwargs["name"]] = fn
            return fn
        return wrap
    monkeypatch.setattr(mcp_server.mcp, "tool", register)
    def fail():
        raise EditCooldownError("wait", raw={}, item_id="123")
    mcp_server._register_one(SimpleNamespace(namespace="test", name="cooldown", description="", func=fail))
    result = await handlers["test_cooldown"]()
    assert result["error"]["retry_after_seconds"] == 60
    assert result["error"]["item_id"] == "123"
    assert result["ok"] is False
