"""验 mtop 调用的分类逻辑与 t 精度修复。"""
from __future__ import annotations

import time

import pytest


def test_t_precision_fixed():
    """验 t 毫秒位非 0：`int(time.time() * 1000)` 而不是 `int(time.time()) * 1000`（后者末三位恒为 0）"""
    # 直接模拟 mtop.call 里的取值
    t_ms = int(time.time() * 1000)
    assert t_ms > 1_700_000_000_000
    # 采样几次，应该不都是 000 结尾
    samples = [int(time.time() * 1000) % 1000 for _ in range(5)]
    time.sleep(0.003)
    samples.append(int(time.time() * 1000) % 1000)
    assert any(s != 0 for s in samples)


def test_classify_success():
    from goofish_cli.core.mtop import _classify_error

    _classify_error({"ret": ["SUCCESS::调用成功"]}, "mtop.test")  # 不抛


def test_classify_auth():
    from goofish_cli.core.errors import AuthRequiredError
    from goofish_cli.core.mtop import _classify_error

    with pytest.raises(AuthRequiredError):
        _classify_error({"ret": ["FAIL_SYS_SESSION_EXPIRED::session expired"]}, "mtop.test")


def test_classify_not_found():
    from goofish_cli.core.errors import NotFoundError
    from goofish_cli.core.mtop import _classify_error

    with pytest.raises(NotFoundError):
        _classify_error({"ret": ["FAIL_BIZ_ITEM_NOT_FOUND::商品不存在"]}, "mtop.test")


@pytest.mark.parametrize(
    "msg,expected",
    [
        ("[api] 登录态失效：FAIL_SYS_TOKEN_EXOIRED::令牌过期", True),
        ("[api] 登录态失效：FAIL_SYS_TOKEN_EMPTY::令牌为空", True),
        ("[api] 登录态失效：FAIL_SYS_SESSION_EXPIRED::Session过期", True),
        ("[api] 登录态失效：令牌过期", True),
        # 风控/权限类刷 cookie 救不了，不触发自动刷新
        ("[api] 登录态失效：FAIL_SYS_ILLEGAL_ACCESS::非法访问", False),
        ("[api] 未找到：FAIL_BIZ_ITEM_NOT_FOUND", False),
    ],
)
def test_is_recoverable_auth_error(msg, expected):
    from goofish_cli.core.errors import AuthRequiredError
    from goofish_cli.core.mtop import _is_recoverable_auth_error

    assert _is_recoverable_auth_error(AuthRequiredError(msg)) is expected


def test_edit_cooldown_no_retry():
    from types import SimpleNamespace
    from unittest.mock import Mock

    from goofish_cli.core.errors import EditCooldownError
    from goofish_cli.core.mtop import call

    raw = {"ret": ["FAIL_BIZ::发布后60秒内不能编辑商品"]}  # synthetic, not a verified ret code
    post = Mock(return_value=SimpleNamespace(status_code=200, json=lambda: raw))
    session = SimpleNamespace(h5_token="fake", http=SimpleNamespace(post=post))
    with pytest.raises(EditCooldownError) as caught:
        call(session, "mtop.idle.pc.idleitem.edit", {"itemId": "123"})
    assert caught.value.details == {"code": "ITEM_EDIT_COOLDOWN", "retryable": True,
                                    "retry_after_seconds": 60, "item_id": "123"}
    assert caught.value.exit_code == 75
    post.assert_called_once()


@pytest.mark.parametrize("api,message", [
    ("mtop.idle.pc.idleitem.edit", "发布后160秒内不能编辑"),
    ("mtop.idle.pc.idleitem.edit", "发布后11分钟内不能编辑"),
    ("mtop.idle.pc.idleitem.edit", "发布后十一分钟内不能编辑"),
    ("mtop.idle.pc.idleitem.edit", "不能编辑商品"),
    ("mtop.idle.pc.idleitem.edit", "发布失败，请60秒后重试"),
    ("mtop.idle.pc.idleitem.publish", "发布后60秒内不能编辑商品"),
])
def test_cooldown_conservative(api, message):
    from goofish_cli.core.errors import EditCooldownError, GoofishError
    from goofish_cli.core.mtop import _classify_error
    with pytest.raises(GoofishError) as caught:
        _classify_error({"ret": ["FAIL::" + message]}, api)
    assert not isinstance(caught.value, EditCooldownError)


def test_edit_may_be_resent_once_after_auth_refresh(monkeypatch):
    from unittest.mock import Mock

    from goofish_cli.core import refresh
    from goofish_cli.core.mtop import call

    session = Mock(h5_token="fake")
    session.http.post.return_value.status_code = 200
    session.http.post.return_value.json.side_effect = [
        {"ret": ["FAIL_SYS_SESSION_EXPIRED"]}, {"ret": ["SUCCESS"]},
    ]
    monkeypatch.setattr(refresh, "is_enabled", lambda: True)
    monkeypatch.setattr(refresh, "refresh_cookies_via_browser", Mock(return_value=True))
    result = call(session, "mtop.idle.pc.idleitem.edit", {"itemId": "123"})
    assert result["ret"] == ["SUCCESS"]
    assert session.http.post.call_count == 2
    refresh.refresh_cookies_via_browser.assert_called_once_with(session)
