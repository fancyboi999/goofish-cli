"""统一 mtop 调用模板。抽出 headers/params/sign 流程。

要点：
- `t` 取真实毫秒：`int(time.time() * 1000)`，而不是 `int(time.time()) * 1000`（后者末三位恒为 0）
- 自动识别风控关键字抛 RiskControlError
- 自动识别令牌过期抛 AuthRequiredError
"""
from __future__ import annotations

import json
import re
import time
from typing import Any

from loguru import logger

from goofish_cli.core.errors import (
    AuthRequiredError,
    EditCooldownError,
    GoofishError,
    NotFoundError,
    RiskControlError,
    SignError,
)
from goofish_cli.core.session import USER_AGENT, Session
from goofish_cli.core.sign import generate_sign

APP_KEY = "34839810"
MTOP_HOST = "https://h5api.m.goofish.com"

_RISK_KEYWORDS = (
    "RGV587_ERROR",
    "FAIL_SYS_USER_VALIDATE",
    "哎哟喂",
    "/punish",
)
_AUTH_KEYWORDS = (
    "FAIL_SYS_SESSION_EXPIRED",
    "FAIL_SYS_TOKEN_EXOIRED",
    "FAIL_SYS_TOKEN_EMPTY",
    "令牌过期",
    "FAIL_SYS_ILLEGAL_ACCESS",
)


def default_headers() -> dict[str, str]:
    return {
        "accept": "application/json",
        "accept-language": "en,zh-CN;q=0.9,zh;q=0.8,zh-TW;q=0.7,ja;q=0.6",
        "cache-control": "no-cache",
        "content-type": "application/x-www-form-urlencoded",
        "origin": "https://www.goofish.com",
        "pragma": "no-cache",
        "priority": "u=1, i",
        "referer": "https://www.goofish.com/",
        "sec-ch-ua": '"Chromium";v="146", "Not-A.Brand";v="24", "Google Chrome";v="146"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"macOS"',
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-site",
        "user-agent": USER_AGENT,
    }


def call(
    session: Session,
    api: str,
    data: dict[str, Any] | list[Any] | str,
    *,
    version: str = "1.0",
    spm_cnt: str = "a21ybx.home.0.0",
    extra_params: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
    _auto_refresh: bool = True,
) -> dict[str, Any]:
    """调用 mtop 接口。返回原始 JSON。失败抛 GoofishError 子类。

    `_auto_refresh=True`：遇到 token 层（`FAIL_SYS_TOKEN_EXOIRED`）或 session 层
    （`FAIL_SYS_SESSION_EXPIRED`）失效时，自动用 Playwright 访问闲鱼首页 + 点
    passport 弹窗的"快速进入"免密登录刷新 cookie 后重试一次。递归调用时置 False
    避免死循环。
    """
    url = f"{MTOP_HOST}/h5/{api}/{version}/"
    t_ms = str(int(time.time() * 1000))
    data_val = data if isinstance(data, str) else json.dumps(data, separators=(",", ":"))

    token = session.h5_token
    if not token:
        raise AuthRequiredError("_m_h5_tk 缺失，请重新登录并导出 cookie")
    sign = generate_sign(t_ms, token, data_val)

    params = {
        "jsv": "2.7.2",
        "appKey": APP_KEY,
        "t": t_ms,
        "sign": sign,
        "v": version,
        "type": "originaljson",
        "accountSite": "xianyu",
        "dataType": "json",
        "timeout": "20000",
        "api": api,
        "sessionOption": "AutoLoginOnly",
        "spm_cnt": spm_cnt,
    }
    if extra_params:
        params.update(extra_params)

    resp = session.http.post(
        url,
        params=params,
        headers=headers or default_headers(),
        data={"data": data_val},
        timeout=30,
    )
    try:
        raw = resp.json()
    except ValueError:
        raw = None
    # 非 200 但带 ret 的网关响应（风控、令牌过期）仍按业务码分类，保留退出码和自动刷新。
    has_ret = isinstance(raw, dict) and isinstance(raw.get("ret"), list) and bool(raw["ret"])
    if resp.status_code != 200 and not has_ret:
        raise GoofishError(f"[{api}] 网关返回 HTTP {resp.status_code}")
    if not isinstance(raw, dict):
        raise GoofishError(f"[{api}] 响应不是有效的 JSON 对象")
    try:
        _classify_error(raw, api, str(data.get("itemId")) if isinstance(data, dict) and data.get("itemId") else None)
        if resp.status_code != 200:
            raise GoofishError(f"[{api}] 网关返回 HTTP {resp.status_code}", raw=raw)
    except AuthRequiredError as e:
        # token 层（_m_h5_tk 过期）和 session 层（cookie2/sgcookie 失效）都可以通过
        # Playwright goto 闲鱼首页 → 点 passport 弹窗的"快速进入"免密记忆登录恢复。
        # v0.2.3 起统一由 refresh_cookies_via_browser 处理；`ILLEGAL_ACCESS` 是风控
        # 层面问题，刷 cookie 也救不了，不在可恢复列表内。
        if not (_auto_refresh and _is_recoverable_auth_error(e)):
            raise
        from goofish_cli.core.refresh import is_enabled, refresh_cookies_via_browser
        if not is_enabled():
            raise
        logger.info(f"[{api}] 检测到登录态失效，尝试 Playwright 免密登录刷新 cookie…")
        if not refresh_cookies_via_browser(session):
            raise
        # 刷新成功：重试一次，禁用递归自动刷新
        return call(
            session, api, data,
            version=version, spm_cnt=spm_cnt,
            extra_params=extra_params, headers=headers,
            _auto_refresh=False,
        )
    return raw


def _is_recoverable_auth_error(e: AuthRequiredError) -> bool:
    """可通过 Playwright 自动刷新恢复的登录态失效错误码。

    - TOKEN_EXOIRED / TOKEN_EMPTY / 令牌过期 → h5_tk 层，goto 首页即续
    - SESSION_EXPIRED → session 层，点'快速进入'免密记忆登录恢复
    - ILLEGAL_ACCESS → 风控层，不在此列（救不了）
    """
    msg = str(e)
    return any(kw in msg for kw in (
        "FAIL_SYS_TOKEN_EXOIRED",
        "FAIL_SYS_TOKEN_EMPTY",
        "FAIL_SYS_SESSION_EXPIRED",
        "令牌过期",
    ))


def _classify_error(raw: dict[str, Any], api: str, item_id: str | None = None) -> None:
    """根据 ret 字段分类抛异常。只有明确返回 SUCCESS 业务码才放行。"""
    if not isinstance(raw, dict):
        raise GoofishError(f"[{api}] 响应格式无效（非 JSON 对象）")
    ret = raw.get("ret")
    if not isinstance(ret, list) or not ret or not all(isinstance(v, str) and v for v in ret):
        raise GoofishError(f"[{api}] 响应缺少明确的业务状态（ret={ret!r}）", raw=raw)
    if all(v.partition("::")[0] == "SUCCESS" for v in ret):
        return
    ret_str = " | ".join(ret)

    for kw in _RISK_KEYWORDS:
        if kw in ret_str:
            raise RiskControlError(
                f"[{api}] 触发风控：{ret_str}",
                raw=raw,
            )
    for kw in _AUTH_KEYWORDS:
        if kw in ret_str:
            raise AuthRequiredError(f"[{api}] 登录态失效：{ret_str}", raw=raw)
    # No verified ret code fixture is available: require edit API + explicit
    # publish/time/edit wording, rather than treating arbitrary failures as retryable.
    compact = "".join(ret_str.split())
    minute = re.search(r"(?<![\d.零一二三四五六七八九十百千])(?:60秒|[1一]分钟)", compact)
    if api.lower().endswith("idleitem.edit") and "发布" in compact and minute and any(term in compact for term in ("不能编辑", "无法编辑", "不允许编辑", "不能修改", "不可编辑", "不可修改", "不支持编辑", "不允许修改", "无法修改")):
        raise EditCooldownError(f"[{api}] 发布后暂不可编辑；建议约 60 秒后手动重试：{ret_str}",
                                raw=raw, item_id=item_id)
    if "ILLEGAL_REQUEST" in ret_str or "sign" in ret_str.lower():
        raise SignError(f"[{api}] 签名错误：{ret_str}", raw=raw)
    if "NOT_FOUND" in ret_str or "不存在" in ret_str:
        raise NotFoundError(f"[{api}] 未找到：{ret_str}", raw=raw)
    raise GoofishError(f"[{api}] 调用失败：{ret_str}", raw=raw)
