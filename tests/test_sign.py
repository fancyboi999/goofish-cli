"""签名、设备号、消息号与推送解码。期望值取自原网页端 JS 的实际输出。"""
from __future__ import annotations

import base64
import json
import re

import pytest

from goofish_cli.core.sign import decode_push, generate_mid, generate_uuid


def test_generate_sign_deterministic():
    from goofish_cli.core.sign import generate_sign

    sign1 = generate_sign("1700000000000", "abcdef123456", '{"itemId":"1"}')
    sign2 = generate_sign("1700000000000", "abcdef123456", '{"itemId":"1"}')
    assert sign1 == sign2
    assert isinstance(sign1, str)
    assert len(sign1) == 32  # md5


def test_generate_sign_differs_on_input():
    from goofish_cli.core.sign import generate_sign

    s1 = generate_sign("1700000000000", "abcdef123456", '{"itemId":"1"}')
    s2 = generate_sign("1700000000001", "abcdef123456", '{"itemId":"1"}')
    assert s1 != s2


def test_generate_device_id():
    from goofish_cli.core.sign import generate_device_id

    d1 = generate_device_id("testunb")
    # UUID 形式，后缀为 user_id
    assert d1.endswith("-testunb")
    assert len(d1.split("-")) == 6  # UUID 5 段 + user_id


def test_device_id_is_uuid4_shaped():
    from goofish_cli.core.sign import generate_device_id

    pattern = r"[0-9A-F]{8}-[0-9A-F]{4}-4[0-9A-F]{3}-[89AB][0-9A-F]{3}-[0-9A-F]{12}-testunb"
    assert re.fullmatch(pattern, generate_device_id("testunb"))


def test_generate_sign_matches_web_client():
    from goofish_cli.core.sign import generate_sign

    assert generate_sign("1700000000000", "abcdef123456", '{"title":"你好😀"}') == "3c7a3faa79333fc72210be29f99c62d1"


def test_ids_stay_unique_within_one_millisecond():
    mids = [generate_mid() for _ in range(2000)]
    assert len({m[:-2][-13:] for m in mids}) == len(mids)
    assert all(re.fullmatch(r"\d{14,16} 0", m) for m in mids)
    assert len({generate_uuid() for _ in range(2000)}) == 2000


def _b64(hex_text: str) -> str:
    return base64.b64encode(bytes.fromhex(hex_text)).decode()


@pytest.mark.parametrize(("hex_text", "expected"), [
    # 64 位整数转字符串，较短的整数保持数字，整数值的浮点数变整数
    ("84a131cf0000019ba0000000a132ce00000005a133ffa134cb3ff0000000000000",
     {"1": "1767915913216", "2": 5, "3": -1, "4": 1}),
    ("8201c3029201c0", {"1": True, "2": [1, None]}),
    ("81a16bcb7ff8000000000000", {"k": None}),
    ("81a16bd3ffffffffffffffff", {"k": "-1"}),
    ("81a16bda0006e4bda0e5a5bd", {"k": "你好"}),
])
def test_decode_push_matches_web_client(hex_text, expected):
    assert json.dumps(decode_push(_b64(hex_text))) == json.dumps(expected)


def test_decode_push_reads_str8_and_array16():
    """原 JS 缺少这两类的读取函数，遇到会报错并丢弃整条推送。"""
    assert decode_push(_b64("81a16bd902" + "6869")) == {"k": "hi"}
    assert decode_push(_b64("dc00020102")) == [1, 2]


@pytest.mark.parametrize("hex_text", ["", "81a16b", "da00ff61", "0102", "c1", "d40100", "818001"])
def test_decode_push_rejects_invalid_data(hex_text):
    with pytest.raises(ValueError):
        decode_push(_b64(hex_text))
