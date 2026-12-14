"""/r/Conversation/listNewest 会话发现、买家画像 DTO 与聊天摘要回归测试。"""
from __future__ import annotations

import asyncio
import json

import requests

from goofish_cli.commands.message.list_chats import _preview
from goofish_cli.core import ws as ws_mod
from goofish_cli.core.item_data import normalize_item
from goofish_cli.core.message_history import parse_message, summarize_message
from goofish_cli.core.session import Session


def test_parse_newest_conversation_extracts_mobile_chat_and_skips_empty():
    raw_item = {
        "type": 1,
        "singleChatUserConversation": {
            "cid": "test-cid-mobile@goofish",
            "modifyTime": 1776780018537,
            "redPoint": 2,
            "lastMessage": {
                "message": {
                    "messageId": "msg-sample-1",
                    "createAt": 1776780018537,
                    "extension": {
                        "sessionType": "1",
                        "senderUserId": "test-peer-user",
                        "reminderUrl": "fleamarket://message_chat?itemId=100001&peerUserId=test-peer-user",
                    },
                }
            },
        },
    }
    parsed = ws_mod.parse_newest_conversation(raw_item)
    assert parsed is not None
    assert parsed["cid"] == "test-cid-mobile"
    assert parsed["item_id"] == "100001"
    assert parsed["unread"] == 2
    assert parsed["session_type"] == 1
    assert parsed["last_msg_ts"] == "1776780018537"
    assert "test-peer-user" in parsed["participant_user_ids"]

    assert ws_mod.parse_newest_conversation({"singleChatUserConversation": {"cid": ""}}) is None


async def test_collect_session_cids_queries_list_newest_on_same_ws(monkeypatch):
    sent_frames: list[dict] = []
    incoming: asyncio.Queue[str] = asyncio.Queue()

    class FakeWS:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def send(self, payload: str):
            frame = json.loads(payload)
            sent_frames.append(frame)
            lwp = frame.get("lwp")
            mid = (frame.get("headers") or {}).get("mid")
            if lwp == "/reg":
                await incoming.put(json.dumps({"code": 200, "headers": {"mid": mid}}))
                await incoming.put(
                    json.dumps({"lwp": "/s/vulcan", "headers": {"mid": "v1"}, "body": {}})
                )
            elif lwp == "/r/Conversation/listNewest":
                await incoming.put(
                    json.dumps(
                        {
                            "code": 200,
                            "headers": {"mid": mid},
                            "body": [
                                {
                                    "singleChatUserConversation": {
                                        "cid": "test-cid-mobile@goofish",
                                        "modifyTime": 1776780018537,
                                        "redPoint": 1,
                                        "lastMessage": {
                                            "message": {
                                                "messageId": "msg-sample-2",
                                                "extension": {
                                                    "sessionType": "1",
                                                    "reminderUrl": "fleamarket://message_chat?itemId=100001&peerUserId=test-peer-user",
                                                },
                                            }
                                        },
                                    }
                                }
                            ],
                        }
                    )
                )

        async def recv(self):
            return await incoming.get()

    monkeypatch.setattr(ws_mod, "get_access_token", lambda _s: "tok-1")
    monkeypatch.setattr(ws_mod, "connect", lambda _s: FakeWS())
    sess = Session(http=requests.Session(), unb="test-owner", tracknick="", device_id="dev-1")

    rows = await ws_mod.collect_session_cids(sess, duration=0.25, newest_limit=10)
    assert any(f.get("lwp") == "/r/Conversation/listNewest" for f in sent_frames)
    assert len(rows) == 1
    assert rows[0]["cid"] == "test-cid-mobile"
    assert rows[0]["item_id"] == "100001"
    assert rows[0]["unread"] == 1


async def test_collect_session_cids_degrades_gracefully_when_list_newest_rejected(monkeypatch):
    incoming: asyncio.Queue[str] = asyncio.Queue()

    class FakeWS:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def send(self, payload: str):
            frame = json.loads(payload)
            lwp = frame.get("lwp")
            mid = (frame.get("headers") or {}).get("mid")
            if lwp == "/reg":
                await incoming.put(json.dumps({"code": 200, "headers": {"mid": mid}}))
                await incoming.put(
                    json.dumps({"lwp": "/s/vulcan", "headers": {"mid": "v1"}, "body": {}})
                )
            elif lwp == "/r/Conversation/listNewest":
                await incoming.put(json.dumps({"code": 400, "headers": {"mid": mid}, "body": {}}))

        async def recv(self):
            return await incoming.get()

    monkeypatch.setattr(ws_mod, "get_access_token", lambda _s: "tok-1")
    monkeypatch.setattr(ws_mod, "connect", lambda _s: FakeWS())
    sess = Session(http=requests.Session(), unb="test-owner", tracknick="", device_id="dev-1")

    rows = await ws_mod.collect_session_cids(sess, duration=0.2, newest_limit=10)
    assert rows == []


def test_normalize_item_buyer_radar_and_compact_flag():
    raw = {
        "ret": ["SUCCESS::调用成功"],
        "data": {
            "itemDO": {
                "itemId": "100001",
                "title": "示例路由器",
                "desc": "功能正常",
                "soldPrice": "56",
                "transportFee": "0.00",
                "wantCnt": 0,
                "browseCnt": 120,
                "imageInfos": [],
                "GMT_CREATE_DATE_KEY": "2026-04-01 12:00:00",
                "skuList": [
                    {
                        "priceInCent": 5900,
                        "quantity": 10,
                        "propertyList": [{"valueText": "配电源"}],
                    }
                ],
            },
            "sellerDO": {
                "sellerId": 100002,
                "nick": "test-seller",
                "city": "测试市",
                "itemCount": 55,
                "userRegDay": 1500,
                "zhimaLevelInfo": {"levelName": "信用极好"},
                "xianyuSummary": "百分百好评",
            },
        },
    }
    full = normalize_item(raw, "100001")
    assert "raw" in full
    assert full["seller_item_count"] == 55
    assert full["seller_reg_days"] == 1500
    assert full["seller_credit"] == "信用极好"
    assert full["seller_summary"] == "百分百好评"
    assert full["pic_count"] == 0
    assert full["want_count"] == 0
    assert full["freight"] == "0.00"
    assert full["sku_list"] == [{"label": "配电源", "price": "59", "quantity": 10}]

    compact = normalize_item(raw, "100001", compact=True)
    assert "raw" not in compact
    assert compact["seller_item_count"] == 55
    assert compact["sku_list"] == full["sku_list"]


def test_parse_message_adds_readable_time_card_and_image_summary():
    trade_model = {
        "message": {
            "cid": "test-cid@goofish",
            "messageId": "msg-card-1",
            "createAt": 1776780018537,
            "sender": {"uid": "test-buyer"},
            "receivers": [{"uid": "test-seller"}],
            "extension": {
                "sessionType": "1",
                "senderUserId": "test-buyer",
                "reminderTitle": "买家",
            },
            "content": {
                "contentType": 26,
                "dxCard": {
                    "item": {"main": {"exContent": {"title": "我已付款，等待你发货"}}}
                },
            },
        }
    }
    parsed_card = parse_message(trade_model, "test-cid")
    assert parsed_card["created_at"] == 1776780018537
    assert parsed_card["created_at_iso"] == "2026-04-21T22:00:18+08:00"
    assert parsed_card["msg_kind"] == "trade_card"
    assert parsed_card["summary"] == "我已付款，等待你发货"
    assert _preview(parsed_card["message"]) == "我已付款，等待你发货"

    img_payload = {
        "contentType": 2,
        "image": {
            "pics": [{"url": "https://img.example/a.jpg"}, {"url": "https://img.example/b.jpg"}]
        },
    }
    kind, summary, urls = summarize_message(img_payload)
    assert kind == "image"
    assert summary == "[图片×2]"
    assert urls == ["https://img.example/a.jpg", "https://img.example/b.jpg"]


async def test_collect_session_cids_ignores_frames_with_non_dict_body(monkeypatch):
    incoming: asyncio.Queue[str] = asyncio.Queue()

    class FakeWS:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def send(self, payload: str):
            frame = json.loads(payload)
            if frame.get("lwp") == "/reg":
                mid = frame["headers"]["mid"]
                await incoming.put(json.dumps({"code": 200, "headers": {"mid": mid}}))
                await incoming.put(json.dumps({"lwp": "/s/vulcan", "headers": {"mid": "v1"}, "body": [1, 2]}))
                await incoming.put(json.dumps({"headers": {"mid": "other"}, "body": "text-body"}))

        async def recv(self):
            return await incoming.get()

    monkeypatch.setattr(ws_mod, "get_access_token", lambda _s: "tok-1")
    monkeypatch.setattr(ws_mod, "connect", lambda _s: FakeWS())
    sess = Session(http=requests.Session(), unb="test-owner", tracknick="", device_id="dev-1")

    assert await ws_mod.collect_session_cids(sess, duration=0.25) == []


def test_summarize_message_reads_system_tip_without_markup():
    assert summarize_message({"contentType": 14, "tip": {"tip": "你已发货"}}) == ("tip", "你已发货", [])
    kind, summary, _ = summarize_message(
        {"contentType": 14, "tip": {"tip": '卖出获得能量 <a href="https://example.invalid">去看看</a>'}}
    )
    assert (kind, summary) == ("tip", "卖出获得能量 去看看")
    assert summarize_message({"contentType": 14, "tip": {"tip": "  "}}) == ("other", "[非文本消息]", [])
