"""会话摘要的有限并发读取：配对、失败隔离与断线。"""

import asyncio
import json
from contextlib import asynccontextmanager

import pytest

from goofish_cli.core import message_history as mod
from goofish_cli.core import ws as ws_mod


class FakeWS:
    """攒够一批请求后乱序应答，记录同时在途的最大请求数。"""

    def __init__(self, *, reject=(), drop_after=None, limit=None, trailing=0):
        self.limit = limit or {}
        self.trailing = trailing
        self.frames: asyncio.Queue = asyncio.Queue()
        self.inflight, self.peak, self.sent = [], 0, 0
        self.reject, self.drop_after = reject, drop_after

    async def send(self, raw):
        frame = json.loads(raw)
        if "lwp" not in frame:
            return
        self.sent += 1
        if self.drop_after and self.sent >= self.drop_after:
            self.frames.put_nowait(OSError("closed"))
            return
        self.inflight.append((frame["headers"]["mid"], frame["body"][0].removesuffix("@goofish")))
        self.peak = max(self.peak, len(self.inflight))
        asyncio.get_running_loop().call_later(0.01, self.flush)

    def flush(self):
        batch, self.inflight = self.inflight, []
        self.frames.put_nowait({"lwp": "/s/other", "headers": {"mid": "push"}})
        for mid, cid in reversed(batch):
            if self.limit.get(cid, 0) > 1:
                self.limit[cid] -= 1
                self.frames.put_nowait({"code": 400, "headers": {"mid": mid}})
                continue
            message = {"message": {"messageId": f"m-{cid}", "createAt": 1}}
            self.frames.put_nowait({"code": 500, "headers": {"mid": mid}} if cid in self.reject else {
                "code": 200, "headers": {"mid": mid}, "body": {"userMessageModels": [message]},
            })
        for _ in range(self.trailing):
            self.frames.put_nowait({"lwp": "/s/other", "headers": {"mid": "push"}})

    async def recv(self):
        frame = await self.frames.get()
        if isinstance(frame, Exception):
            raise frame
        return json.dumps(frame)


def use(monkeypatch, fake):
    @asynccontextmanager
    async def connection(_session):
        yield fake
    monkeypatch.setattr(mod, "history_connection", connection)


async def test_out_of_order_replies_reach_the_right_chat(monkeypatch):
    fake = FakeWS(reject={"c3"})
    use(monkeypatch, fake)
    cids = [f"c{i}" for i in range(30)]

    histories, errors = await mod.recent_messages(None, cids)

    assert {cid: rows[0]["message_id"] for cid, rows in histories.items()} == {
        cid: f"m-{cid}" for cid in cids if cid != "c3"
    }
    assert list(errors) == ["c3"]
    assert 1 < fake.peak <= mod._RECENT_CONCURRENCY


@pytest.mark.parametrize(("limited", "recovers"), [(2, True), (99, False)])
async def test_rate_limited_chats_retry_once_then_stop(monkeypatch, limited, recovers):
    monkeypatch.setattr(mod, "_REJECT_BACKOFF", 0)
    fake = FakeWS(limit={"c1": limited, "c2": limited})
    use(monkeypatch, fake)

    histories, errors = await mod.recent_messages(None, ["c0", "c1", "c2"])

    assert "c0" in histories
    # 首轮 3 次；恢复时两个都重试，仍被限流时只试一次就停手。
    assert fake.sent == (5 if recovers else 4)
    assert set(errors) == (set() if recovers else {"c1", "c2"})


async def test_disconnect_fails_fast_and_keeps_finished_chats(monkeypatch):
    fake = FakeWS(drop_after=20)
    use(monkeypatch, fake)
    cids = [f"c{i}" for i in range(30)]

    async with asyncio.timeout(3):
        histories, errors = await mod.recent_messages(None, cids)

    assert histories
    assert set(histories) | set(errors) == set(cids)
    assert not set(histories) & set(errors)
    assert len(asyncio.all_tasks()) == 1


async def test_pushes_during_shutdown_do_not_delay_the_result(monkeypatch):
    # Python 3.11 的 wait_for 会在取消与下行帧同时到达时吞掉取消（python/cpython#86296）。
    use(monkeypatch, FakeWS(trailing=20))

    async with asyncio.timeout(3):
        histories, errors = await mod.recent_messages(None, ["c0"])

    assert list(histories) == ["c0"]
    assert not errors
    assert len(asyncio.all_tasks()) == 1


def use_discovery(monkeypatch):
    """接管会话发现的连接，返回可继续投递下行帧的队列。"""
    frames: asyncio.Queue = asyncio.Queue()

    class Socket:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return False

        async def send(self, raw):
            frame = json.loads(raw)
            if frame.get("lwp") == "/reg":
                frames.put_nowait({"lwp": "/s/vulcan", "headers": {}, "body": {}})
            elif frame.get("lwp") == "/r/Conversation/listNewest":
                frames.put_nowait({"code": 200, "headers": frame["headers"], "body": []})

        async def recv(self):
            return json.dumps(await frames.get())

    class Session:
        device_id = "d"

    monkeypatch.setattr(ws_mod, "get_access_token", lambda _s: "t")
    monkeypatch.setattr(ws_mod, "connect", lambda _s: Socket())
    return Session(), frames


async def test_discovery_stops_when_cancelled_as_a_frame_arrives(monkeypatch):
    session, frames = use_discovery(monkeypatch)
    task = asyncio.create_task(ws_mod.collect_session_cids(session, duration=5))
    await asyncio.sleep(0.1)
    frames.put_nowait({"lwp": "/s/other", "headers": {}})
    await asyncio.sleep(0)  # 帧已取出，但收帧循环尚未被唤醒

    task.cancel()
    await asyncio.wait({task}, timeout=1)

    assert task.cancelled()


@pytest.mark.parametrize(("settle", "early"), [(0.05, True), (None, False)])
async def test_discovery_ends_early_only_when_settle_requested(monkeypatch, settle, early):
    session, _ = use_discovery(monkeypatch)
    start = asyncio.get_running_loop().time()
    await ws_mod.collect_session_cids(session, duration=0.6, newest_limit=5, settle_secs=settle)
    assert (asyncio.get_running_loop().time() - start < 0.4) is early
