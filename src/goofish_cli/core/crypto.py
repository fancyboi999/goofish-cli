"""Cookie 加密存储。Fernet (AES-128-CBC + HMAC-SHA256) + PBKDF2 机器密钥。

密钥从 hostname + username 派生，无需用户输入密码。
同一机器每次派生相同密钥，跨机器密钥不同（cookie 文件不可迁移）。
"""
from __future__ import annotations

import base64
import getpass
import hashlib
import json
import platform
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

_SALT = b"goofish-cli-cookie-enc-v1"
_ITERATIONS = 480_000


@lru_cache(maxsize=1)
def _derive_key(identity: str) -> bytes:
    """同一身份的密钥不变，一次命令多次读写登录态时只派生一次。"""
    dk = hashlib.pbkdf2_hmac("sha256", identity.encode(), _SALT, _ITERATIONS)
    return base64.urlsafe_b64encode(dk)


def _machine_key() -> bytes:
    return _derive_key(f"{platform.node()}:{getpass.getuser()}:goofish-cli")


def encrypt_cookies(data: dict | list) -> bytes:
    payload = json.dumps(data, ensure_ascii=False).encode()
    return Fernet(_machine_key()).encrypt(payload)


def decrypt_cookies(raw: bytes) -> dict | list:
    try:
        plain = Fernet(_machine_key()).decrypt(raw)
    except InvalidToken as e:
        raise ValueError("cookie 解密失败（可能在其他机器上加密的）") from e
    return json.loads(plain)
