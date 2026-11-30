from unittest.mock import MagicMock

import pytest

from goofish_cli.commands.item import polish as mod


def test_risk_error_stops_without_retry(monkeypatch, tmp_path):
    from goofish_cli.core.errors import RiskControlError

    monkeypatch.setenv("GOOFISH_LIMITER_PATH", str(tmp_path / "limiter"))
    monkeypatch.setenv("GOOFISH_GUARD_PATH", str(tmp_path / "guard"))
    monkeypatch.setattr(mod.Session, "load", lambda: MagicMock(unb="test"))
    call = MagicMock(side_effect=[{"data": {"itemStatus": "0"}}, RiskControlError("RGV587_ERROR")])
    monkeypatch.setattr(mod, "call", call)
    with pytest.raises(RiskControlError):
        mod.polish("123")
    assert call.call_count == 2
