"""验 message list-chats 的 session 结构解析。"""

from __future__ import annotations

from goofish_cli.commands.message.list_chats import _parse_session, _watch_record


def test_parse_session_full():
    raw = {
        "memberFlags": 0,
        "message": {
            "summary": {
                "sortIndex": 20260421220018,
                "summary": "在吗？这个还在卖吗",
                "ts": 1776780018537,
                "unread": 2,
                "version": 10363,
            }
        },
        "session": {
            "ownerInfo": {"userId": "test-owner", "nick": "x***2"},
            "sessionId": "test-cid",
            "sessionType": 1,
            "targetId": "1300",
            "userInfo": {
                "fishNick": "小号昵称",
                "logo": "https://x.png",
                "nick": "test-peer",
                "type": 0,
                "userId": "test-user",
            },
        },
    }
    out = _parse_session(raw)
    assert out["session_id"] == "test-cid"
    assert out["peer_nick"] == "test-peer"
    assert out["peer_user_id"] == "test-user"
    assert out["unread"] == 2
    assert out["last_msg"] == "在吗？这个还在卖吗"
    assert out["ts"] == 1776780018537
    assert out["session_type"] == 1
    assert out["source"] == "baseline"
    assert out["item_id"] == ""


def test_parse_session_falls_back_to_fish_nick():
    raw = {
        "session": {
            "sessionId": 123,
            "userInfo": {"fishNick": "鱼小铺", "userId": "9"},
        },
        "message": {"summary": {"summary": "通知"}},
    }
    out = _parse_session(raw)
    assert out["peer_nick"] == "鱼小铺"
    assert out["peer_user_id"] == "9"


def test_parse_session_missing_fields_defaults():
    out = _parse_session({})
    assert out["ts"] is None
    assert out["peer_user_id"] == ""


def test_parse_session_null_summary():
    raw = {
        "session": {"sessionId": 42, "userInfo": {"nick": "x", "userId": "1"}},
        "message": {"summary": None},
    }
    out = _parse_session(raw)
    assert out["session_id"] == "42"
    assert out["last_msg"] == ""
    assert out["unread"] == 0


def test_watch_record_shape():
    out = _watch_record(
        {
            "cid": "test-cid",
            "session_type": 1,
            "peer_user_id": "test-user",
            "item_id": "900123",
            "last_msg_id": "msg-x",
            "last_msg_ts": "1776780018537",
        }
    )
    assert out["session_id"] == "test-cid"
    assert out["peer_user_id"] == "test-user"
    assert out["item_id"] == "900123"
    assert out["session_type"] == 1
    assert out["ts"] == 1776780018537
    assert out["source"] == "watch"
    assert out["peer_nick"] == ""
    assert out["last_msg"] == ""


def test_watch_record_missing_activity_time_is_unknown():
    out = _watch_record({"cid": "123"})
    assert out["ts"] is None
    assert out["source"] == "watch"


def test_http_item_and_distinct_users():
    row = _parse_session({"session": {"itemId": "77", "sessionType": "1",
        "extensions": {"ownerUserId": "11@goofish", "extUserId": "22@goofish", "itemId": "88"}}}, "11")
    assert (row["item_id"], row["owner_user_id"], row["ext_user_id"], row["role"]) == ("88", "11", "22", "unknown")


def test_fast_filter_offline(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, Mock

    from goofish_cli.commands.message import list_chats as mod
    monkeypatch.setattr(mod.Session, "load", lambda: SimpleNamespace(unb="11"))
    monkeypatch.setattr(mod, "call", lambda *a, **k: {"data": {"sessions": [
        {"session": {"sessionId": str(i), "sessionType": kind}}
        for i, kind in enumerate([0, 1, 2, "unknown"])
    ]}})
    history = Mock(side_effect=AssertionError("history fetch"))
    monkeypatch.setattr(mod, "recent_messages", history)
    monkeypatch.setattr(mod, "collect_session_cids", AsyncMock(return_value=[
        {"cid": "0", "session_type": "2"},
        {"cid": "1", "session_type": 2, "item_id": "88", "owner_user_id": "11", "ext_user_id": "22", "participant_user_ids": ["11", "22"]}]))
    result = mod.list_chats(fast=True)
    assert result["total"] == 4
    row = next(r for r in result["sessions"] if r["session_id"] == "1")
    assert (row["item_id"], row["owner_user_id"], row["ext_user_id"]) == ("88", "11", "22")
    result = mod.list_chats(fast=True, exclude_system=True)
    assert {row["session_id"] for row in result["sessions"]} == {"1", "3"}
    assert result["total"] == 2
    assert result["excluded_system_count"] == 2
    assert not result["metadata_complete"]
    history.assert_not_called()


async def test_ws_metadata(monkeypatch):
    import json
    from contextlib import asynccontextmanager
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from goofish_cli.core import ws as mod
    event = {"sessionId": "chat", "operation": {"sessionInfo": {"sessionType": 1,
        "extensions": {"itemId": "88", "ownerUserId": "11@goofish", "extUserId": "22@goofish"}}}}
    fake = SimpleNamespace(send=AsyncMock(), recv=AsyncMock(side_effect=[
        json.dumps({"body": {"syncPushPackage": {"data": []}}}), TimeoutError()]))
    @asynccontextmanager
    async def connect(_):
        yield fake
    monkeypatch.setattr(mod, "connect", connect)
    monkeypatch.setattr(mod, "get_access_token", lambda _: "synthetic")
    monkeypatch.setattr(mod, "extract_push_messages", lambda _: [
        event, {"sessionId": "other", "operation": {"sessionInfo": {"sessionType": "unknown"}}}
    ])
    monkeypatch.setattr(mod, "heartbeat_loop", AsyncMock())
    rows = await mod.collect_session_cids(SimpleNamespace(device_id="fake"), duration=1)
    assert [row["session_type"] for row in rows] == [1, 0]
    assert rows[0]["item_id"] == "88"
    assert rows[0]["owner_user_id"] == "11"
    assert rows[0]["ext_user_id"] == "22"
    assert rows[0]["participant_user_ids"] == ["11", "22"]
    assert rows[0]["role"] == "unknown"
