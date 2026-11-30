"""擦亮在售商品；写请求不自动重试。"""

from typing import Any

from goofish_cli.core import Session, Strategy, command
from goofish_cli.core.errors import GoofishError
from goofish_cli.core.mtop import call
from goofish_cli.core.write_operation import write_operation

_API = "mtop.taobao.idle.item.polish"
_VERSION = "2.0"


@command(
    namespace="item",
    name="polish",
    description="擦亮在售商品（消耗当日擦亮额度）",
    strategy=Strategy.COOKIE,
    columns=["item_id", "changed", "ok", "message"],
    write=True,
    arguments=["item_id"],
)
def polish(item_id: str, *, dry_run: bool = False) -> dict[str, Any]:
    if not isinstance(item_id, str) or not item_id.isascii() or not item_id.isdigit():
        raise GoofishError("商品 ID 必须为非空 ASCII 数字")
    payload = {"itemId": item_id}
    if dry_run:
        return {
            "item_id": item_id,
            "dry_run": True,
            "request": {"api": _API, "version": _VERSION, "data": payload},
            "changed": {},
            "ok": None,
            "message": "dry-run：未发送任何请求；真实执行时检查在售状态",
        }
    session = Session.load()
    detail_raw = call(session, api="mtop.idle.pc.idleitem.editDetail", data=payload,
                      version="1.0", spm_cnt="a21ybx.item.0.0")
    detail = detail_raw.get("data")
    if not isinstance(detail, dict) or str(detail.get("itemStatus", "")).strip() != "0":
        raise GoofishError("商品不是在售状态，拒绝擦亮")
    with write_operation(session, "item.write"):
        raw = call(session, api=_API, data=payload, version=_VERSION, _auto_refresh=False)
    ret = raw.get("ret") or []
    message = " | ".join(ret) if isinstance(ret, list) else str(ret)
    return {
        "item_id": item_id,
        "changed": {"polished_at": {"old": None, "new": None}},
        "change_note": "平台未提供可核实的商品擦亮时间，old/new 不可用",
        "ok": "SUCCESS" in message,
        "message": message,
    }
