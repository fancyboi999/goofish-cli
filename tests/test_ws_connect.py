"""与真实 WebSocket 服务的收发和关闭。"""

import json
import threading
import time
from types import SimpleNamespace

from websockets.sync.server import serve

from goofish_cli.core import ws


def reply_with_backlog(connection):
    """回包后紧跟 20 条推送，合成一次 TCP 写入，与线上积压消息一起到达时相同。"""
    connection.recv()
    with connection.protocol_mutex:
        for i in range(21):
            connection.protocol.send_text(json.dumps({"n": i}).encode())
        connection.socket.sendall(b"".join(connection.protocol.data_to_send()))
    for _ in connection:
        pass


async def test_closing_does_not_wait_for_unread_pushes(monkeypatch):
    monkeypatch.setattr(ws, "_handshake_headers", lambda _session: {})
    with serve(reply_with_backlog, "127.0.0.1", 0) as server:
        monkeypatch.setattr(ws, "WS_URL", f"ws://127.0.0.1:{server.socket.getsockname()[1]}")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        async with ws.connect(SimpleNamespace()) as connection:
            await connection.send("{}")
            assert json.loads(await connection.recv()) == {"n": 0}
            started = time.monotonic()
        assert time.monotonic() - started < 2
