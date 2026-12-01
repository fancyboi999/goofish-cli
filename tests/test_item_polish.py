import json
from unittest.mock import MagicMock

import pytest
from typer.testing import CliRunner

from goofish_cli.cli import app
from goofish_cli.commands.item import polish as mod
from goofish_cli.core.errors import GoofishError


def test_dry_run_is_offline(monkeypatch):
    monkeypatch.setattr(mod.Session, "load", lambda: pytest.fail("session loaded"))
    result = CliRunner().invoke(app, ["item", "polish", "123", "--dry-run", "--format", "json"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["request"] == {"api": "mtop.taobao.idle.item.polish", "version": "2.0", "data": {"itemId": "123"}}
    assert data["changed"] == {}
    assert "change_note" not in data


def test_polish_writes_once(monkeypatch, tmp_path):
    monkeypatch.setenv("GOOFISH_LIMITER_PATH", str(tmp_path / "limiter"))
    monkeypatch.setenv("GOOFISH_GUARD_PATH", str(tmp_path / "guard"))
    monkeypatch.setattr(mod.Session, "load", lambda: MagicMock(unb="test"))
    calls = []
    def call(session, api, data, **kwargs):
        calls.append((api, data, kwargs))
        if api.endswith("editDetail"):
            return {"data": {"itemStatus": "0"}}
        return {"ret": ["SUCCESS::ok"], "data": {}}
    monkeypatch.setattr(mod, "call", call)
    result = mod.polish("123")
    assert result["ok"] is True
    assert result["message"] == "SUCCESS::ok"
    assert result["changed"] == {}
    assert "change_note" not in result
    assert len(calls) == 2
    assert calls[1] == ("mtop.taobao.idle.item.polish", {"itemId": "123"}, {"version": "2.0"})


@pytest.mark.parametrize("status", ["1", "-1", "-2", "", None])
def test_not_on_sale_rejected(monkeypatch, status):
    monkeypatch.setattr(mod.Session, "load", lambda: MagicMock(unb="test"))
    call = MagicMock(return_value={"data": {"itemStatus": status}})
    monkeypatch.setattr(mod, "call", call)
    with pytest.raises(GoofishError, match=f"itemStatus={status or '缺失'}"):
        mod.polish("123")
    assert call.call_count == 1


@pytest.mark.parametrize("item_id", ["", "abc", " 123", "-1", "１２３"])
def test_invalid_item_id_rejected(monkeypatch, item_id):
    monkeypatch.setattr(mod.Session, "load", lambda: pytest.fail("session loaded"))
    with pytest.raises(GoofishError):
        mod.polish(item_id, dry_run=True)
