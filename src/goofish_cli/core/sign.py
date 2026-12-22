"""MTOP 签名、设备号、IM 消息号与旧协议推送解码，全部在进程内完成。

行为与网页端 JS 一致。此前经 pyexecjs 每次调用启动一个 Node 进程（约 0.2 秒），
会话列表一次要解码上百条推送，耗时几乎全在进程启动上。
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import math
import random
import re
import struct
import threading
import time
from typing import Any

_APP_KEY = "34839810"
_ms_lock = threading.Lock()
_last_ms = 0
_NON_BASE64 = re.compile(r"[^A-Za-z0-9+/]")


def generate_sign(t: str, token: str, data: str) -> str:
    raw = f"{token}&{t}&{_APP_KEY}&{data}"
    return hashlib.md5(raw.encode("utf-8"), usedforsecurity=False).hexdigest()


def generate_device_id(user_id: str) -> str:
    """大写 UUIDv4 形状，后缀为用户 ID。"""
    chars = [random.choice("0123456789ABCDEF") for _ in range(36)]
    for i in (8, 13, 18, 23):
        chars[i] = "-"
    chars[14] = "4"
    chars[19] = random.choice("89AB")
    return f"{''.join(chars)}-{user_id}"


def _unique_ms() -> int:
    """进程内严格递增的毫秒时间戳：同一毫秒内连续生成时不能撞号，否则回包会配错请求。"""
    global _last_ms
    with _ms_lock:
        _last_ms = max(time.time_ns() // 1_000_000, _last_ms + 1)
        return _last_ms


def generate_mid() -> str:
    return f"{random.randrange(1000)}{_unique_ms()} 0"


def generate_uuid() -> str:
    return f"-{_unique_ms()}1"


# token → struct 格式。64 位整数单独处理：网页端把它们转成字符串，避免 JS 精度丢失。
_NUMBERS = {
    0xCA: ">f", 0xCB: ">d", 0xCC: ">B", 0xCD: ">H", 0xCE: ">I",
    0xD0: ">b", 0xD1: ">h", 0xD2: ">i",
}
_INT64 = {0xCF: ">Q", 0xD3: ">q"}
_STRINGS = {0xD9: ">B", 0xDA: ">H", 0xDB: ">I"}
_ARRAYS = {0xDC: ">H", 0xDD: ">I"}
_MAPS = {0xDE: ">H", 0xDF: ">I"}
_CONSTANTS = {0xC0: None, 0xC2: False, 0xC3: True}


class _Reader:
    """MessagePack 读取器，输出与旧 JS 的 JSON 结果一致的 Python 值。"""

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.pos = 0

    def take(self, size: int) -> bytes:
        end = self.pos + size
        if end > len(self.data):
            raise ValueError("推送数据不完整")
        chunk = self.data[self.pos:end]
        self.pos = end
        return chunk

    def number(self, fmt: str) -> Any:
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))[0]

    def string(self, size: int) -> str:
        return self.take(size).decode("utf-8", errors="replace")

    def array(self, size: int) -> list[Any]:
        return [self.value() for _ in range(size)]

    def map(self, size: int) -> dict[str, Any]:
        result = {}
        for _ in range(size):
            key = self.value()
            if isinstance(key, (dict, list)):
                raise ValueError("推送数据的键类型无效")
            # JSON 对象的键只能是字符串；布尔和空值沿用 JS 的写法。
            result[key if isinstance(key, str) else _js_key(key)] = self.value()
        return result

    def value(self) -> Any:
        token = self.take(1)[0]
        if token < 0x80:
            return token
        if token < 0x90:
            return self.map(token & 0x0F)
        if token < 0xA0:
            return self.array(token & 0x0F)
        if token < 0xC0:
            return self.string(token & 0x1F)
        if token >= 0xE0:
            return token - 256
        if token in _CONSTANTS:
            return _CONSTANTS[token]
        if fmt := _INT64.get(token):
            return str(self.number(fmt))
        if fmt := _NUMBERS.get(token):
            return _js_number(self.number(fmt))
        if fmt := _STRINGS.get(token):
            return self.string(self.number(fmt))
        if fmt := _ARRAYS.get(token):
            return self.array(self.number(fmt))
        if fmt := _MAPS.get(token):
            return self.map(self.number(fmt))
        raise ValueError(f"不支持的推送数据类型 0x{token:02x}")


def _js_number(value: int | float) -> int | float | None:
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        if value.is_integer():
            return int(value)
    return value


def _js_key(value: int | float | bool | None) -> str:
    if value is None:
        return "null"
    return str(value).lower() if isinstance(value, bool) else str(value)


def decode_push(data: str) -> Any:
    """解码旧协议推送：base64(MessagePack)。数据无效时抛 ValueError。"""
    text = _NON_BASE64.sub("", data)
    try:
        raw = base64.b64decode(text + "=" * (-len(text) % 4))
    except binascii.Error as exc:
        raise ValueError("推送数据不是有效的 base64") from exc
    reader = _Reader(raw)
    value = reader.value()
    if reader.pos != len(raw):
        raise ValueError("推送数据末尾有多余内容")
    return value
