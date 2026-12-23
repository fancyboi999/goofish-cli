"""共用边界：临时家目录、闲鱼 HTTP 网关、IM 长连接、浏览器标签页。

测试从命令入口进、从网络边界出，中间全部跑真实实现；只有这几处是替身。
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import tempfile
import threading
from collections import defaultdict
from contextlib import asynccontextmanager
from urllib.parse import urlencode

# 默认路径在导入时求值，必须先换掉家目录，测试才碰不到本机真实登录态。
os.environ["HOME"] = tempfile.mkdtemp(prefix="goofish-test-")

import pytest
import requests
from websockets.sync.server import serve

from goofish_cli.commands.auth import login as login_command
from goofish_cli.core import guard, limiter, session, token, ws

COOKIES = {"unb": "u1", "_m_h5_tk": "tk_1", "cookie2": "c2", "tracknick": "nick"}


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """每个用例独立的本机状态；不连外网，不读浏览器。"""
    for name in [n for n in os.environ if n.startswith("GOOFISH_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GOOFISH_NO_CHROME_BOOTSTRAP", "1")
    monkeypatch.setenv("GOOFISH_AUTO_REFRESH_TOKEN", "0")
    state = tmp_path / ".goofish-cli"
    for module, name, file in (
        (session, "DEFAULT_COOKIE_PATH", "cookies.json"),
        (login_command, "DEFAULT_COOKIE_PATH", "cookies.json"),
        (session, "DEVICE_CACHE_PATH", "device.json"),
        (token, "TOKEN_CACHE", "im_token.json"),
        (limiter, "STATE_PATH", "limiter.json"),
        (guard, "STATE_PATH", "circuit.json"),
    ):
        monkeypatch.setattr(module, name, state / file)

    def offline(*_args, **_kwargs):
        raise AssertionError("测试不得访问外网")

    monkeypatch.setattr(requests.Session, "send", offline)
    return state


@pytest.fixture
def account(home):
    """已登录账号。"""
    session.write_cookies_json(home / "cookies.json", COOKIES)
    return session.Session.load()


class Gateway:
    """按接口名应答的闲鱼网关。最后一个应答会一直重复。

    应答写法：dict 是成功数据，str 是失败业务码，(状态码, 正文) 是原始响应，异常表示断网。
    """

    def __init__(self):
        self.replies = defaultdict(list)
        self.calls: list[tuple[str, object]] = []

    def on(self, api, *replies):
        self.replies[api] = list(replies)

    def sent(self, api):
        return [data for name, data in self.calls if name == api]

    @property
    def apis(self):
        return [name for name, _ in self.calls]

    def post(self, http, url, *, params, data=None, files=None, **_):
        if files:
            api, body = "upload", files["file"][1].read()
        else:
            api, body = params["api"], json.loads(data["data"])
            # 独立于产品代码的签名公式：服务端按它验签，拼错任何一段都会被拒。
            h5 = http.cookies.get("_m_h5_tk").split("_")[0]
            expected = hashlib.md5(f"{h5}&{params['t']}&34839810&{data['data']}".encode()).hexdigest()
            assert params["sign"] == expected
        self.calls.append((api, body))
        queue = self.replies[api]
        assert queue, f"没有为 {api} 准备应答"
        reply = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(reply, Exception):
            raise reply
        if isinstance(reply, dict):
            reply = 200, {"ret": ["SUCCESS::调用成功"], "data": reply}
        elif isinstance(reply, str):
            reply = 200, {"ret": [reply]}
        response = requests.Response()
        response.status_code = reply[0]
        response._content = json.dumps(reply[1]).encode()
        return response


@pytest.fixture
def gateway(monkeypatch):
    fake = Gateway()
    monkeypatch.setattr(requests.Session, "post", lambda http, url, **kw: fake.post(http, url, **kw))
    return fake


class ImServer:
    """真实的本地 WebSocket 服务，默认按线上顺序完成握手。

    `on(lwp, fn)`：fn(frame) 返回要下发的帧列表；返回 None 表示直接断开连接。
    """

    def __init__(self):
        self.frames: list[dict] = []
        self.handlers = {
            "/reg": lambda f: [ok(f), {"lwp": "/s/vulcan", "headers": {"mid": "ready", "sid": "s"}}],
            # 线上对这个请求恒回 400，且不影响后续收发。
            "/r/SyncStatus/ackDiff": lambda f: [ok(f, code=400)],
        }

    def on(self, lwp, handler):
        self.handlers[lwp] = handler

    def sent(self, lwp):
        return [f for f in self.frames if f.get("lwp") == lwp]

    @property
    def acked(self):
        """客户端对下行推送的确认。"""
        return {f["headers"]["mid"] for f in self.frames if "lwp" not in f}

    def serve(self, connection):
        for raw in connection:
            frame = json.loads(raw)
            self.frames.append(frame)
            replies = self.handlers.get(frame.get("lwp"), lambda _: [])(frame)
            if replies is None:
                return
            # 合成一次 TCP 写入：线上积压的推送会和回包一起到达，逐帧发送测不出客户端的背压问题。
            with connection.protocol_mutex:
                for reply in replies:
                    connection.protocol.send_text(json.dumps(reply).encode())
                connection.socket.sendall(b"".join(connection.protocol.data_to_send()))


def ok(frame, body=None, code=200):
    """对某个请求的回包。"""
    return {"code": code, "headers": {"mid": frame["headers"]["mid"]}, "body": body}


@pytest.fixture
def im(account, monkeypatch):
    fake = ImServer()
    monkeypatch.setenv("GOOFISH_IM_TOKEN", "im-token")
    with serve(fake.serve, "127.0.0.1", 0) as server:
        monkeypatch.setattr(ws, "WS_URL", f"ws://127.0.0.1:{server.socket.getsockname()[1]}")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        yield fake


class Request:
    def __init__(self, api, data, host="h5api.m.goofish.com"):
        self.url = f"https://{host}/h5/{api}/1.0/"
        self.post_data = urlencode({"data": json.dumps(data)})


class Response:
    def __init__(self, request, body, status=200):
        self.request, self.body, self.status = request, body, status
        self.url = request.url

    async def text(self):
        if isinstance(self.body, Exception):
            raise self.body
        return self.body if isinstance(self.body, str) else json.dumps(self.body)

    async def json(self):
        return json.loads(await self.text())


class Tab:
    """一个标签页。打开网址时，页面自己发出 `traffic` 里的请求和响应。"""

    def __init__(self, *traffic, context=None):
        self.traffic, self.context = traffic, context
        self.listeners: dict[str, list] = {}
        self.viewport_size, self.url, self.frames = None, "about:blank", []

    def on(self, event, handler):
        self.listeners.setdefault(event, []).append(handler)

    def remove_listener(self, event, handler):
        self.listeners[event].remove(handler)

    def emit(self, event, *args):
        for handler in list(self.listeners.get(event, [])):
            handler(*args)

    def respond(self, *responses):
        for response in responses:
            self.emit("request", response.request)
            self.emit("response", response)

    async def goto(self, url, **_):
        self.url = url
        self.respond(*self.traffic)

    async def wait_for_timeout(self, _):
        await asyncio.sleep(0)

    async def set_viewport_size(self, size):
        self.viewport_size = size

    async def close(self):
        self.context.pages.remove(self)


def showing(tab):
    @asynccontextmanager
    async def opened(**_):
        yield tab

    return opened


@pytest.fixture
def instant(monkeypatch):
    """去掉人为等待，保留让出执行权。"""
    real = asyncio.sleep
    monkeypatch.setattr(asyncio, "sleep", lambda _seconds, *_: real(0))
