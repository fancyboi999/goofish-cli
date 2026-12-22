"""MCP stdio 入口（mcp SDK v2 的 MCPServer）。扫描同一 registry → 每个 Command 注册为 @mcp.tool()。

协议：新客户端走 2026-07-28（无握手），旧客户端走 initialize 握手（2024-11-05 ~ 2025-11-25），
由 SDK 自动协商。

启动（推荐）：`uvx goofish-cli`  —— uvx 按 command 名找包，`goofish-cli` 匹配 PyPI
包名，一行搞定。Claude Code 配置:

  {
    "mcpServers": {
      "goofish": { "command": "uvx", "args": ["goofish-cli"] }
    }
  }

其他入口（仅在 `goofish-cli` 包已装到某 env 时可用）：
  - `python -m goofish_cli.mcp_server`
  - `goofish-mcp`（pip / uv tool install 后可用；或 `uvx --from goofish-cli goofish-mcp`）

注意：`uvx goofish-mcp` 单写会因 PyPI 无同名包而解析失败——不是别名能救的，这是 uvx
按 command 名查包的默认行为决定的。
"""

from __future__ import annotations

import asyncio
import inspect
import json
import os
import sys
from typing import Any

from mcp import MCPError
from mcp.server.mcpserver import MCPServer
from mcp_types import INVALID_PARAMS, CallToolResult, TextContent, ToolAnnotations

from goofish_cli import __version__
from goofish_cli.core import GoofishError, browser_host, iter_commands
from goofish_cli.core.errors import PartialResultError
from goofish_cli.core.registry import discover


class GoofishMCPServer(MCPServer):
    async def call_tool(self, name: str, arguments: dict[str, Any], context: Any = None) -> Any:
        # 规范要求未知工具走 JSON-RPC 协议错误；SDK 2.4 会把它包装成工具执行失败。
        if self._tool_manager.get_tool(name) is None:
            raise MCPError(INVALID_PARAMS, f"Unknown tool: {name}")
        return await super().call_tool(name, arguments, context)


mcp = GoofishMCPServer("goofish", version=__version__)

# 常驻流式命令会直接向 stdout 写入 JSONL，会破坏 MCP stdio JSON-RPC 帧协议，严禁暴露。
_MCP_ALWAYS_EXCLUDED = frozenset({"message_watch"})
# 与仓库 .mcp.json 对齐的默认隐藏管理命令（仅 CLI 使用，除非显式 GOOFISH_MCP_INCLUDE_ADMIN=1）。
_MCP_ADMIN_EXCLUDED = frozenset({"auth_login", "auth_reset_guard", "skills_install"})


def _parse_tool_set(env_name: str) -> set[str]:
    raw = os.environ.get(env_name, "")
    return {item.strip() for item in raw.split(",") if item.strip()}


def _tool_name(cmd: Any) -> str:
    return f"{cmd.namespace}_{cmd.name}".replace("-", "_")


def _selected_commands() -> list[Any]:
    """按环境变量过滤应暴露到 MCP stdio 的命令集合。

    - 始终排除 `message_watch`（写裸 stdout 破坏协议帧）。
    - 默认排除交互/管理命令（`auth_login` / `auth_reset_guard` / `skills_install`），
      设置 `GOOFISH_MCP_INCLUDE_ADMIN=1` 可恢复这三项。
    - 设置 `GOOFISH_MCP_READ_ONLY=1` 时自动排除所有 `write=True` 写操作（适合只读副 Agent）。
    - 支持 `GOOFISH_MCP_ALLOW_TOOLS` / `GOOFISH_MCP_EXCLUDE_TOOLS` 逗号分隔微调。
    """
    discover()
    read_only = os.environ.get("GOOFISH_MCP_READ_ONLY") == "1"
    include_admin = os.environ.get("GOOFISH_MCP_INCLUDE_ADMIN") == "1"
    allow = _parse_tool_set("GOOFISH_MCP_ALLOW_TOOLS")
    exclude = set(_MCP_ALWAYS_EXCLUDED) | _parse_tool_set("GOOFISH_MCP_EXCLUDE_TOOLS")
    if not include_admin:
        exclude |= _MCP_ADMIN_EXCLUDED

    selected: list[Any] = []
    for cmd in iter_commands():
        name = _tool_name(cmd)
        if name in _MCP_ALWAYS_EXCLUDED or name in exclude:
            continue
        if read_only and cmd.write:
            continue
        if allow and name not in allow:
            continue
        selected.append(cmd)
    return selected


def _register_all() -> None:
    for cmd in _selected_commands():
        _register_one(cmd)


def _failure(payload: dict[str, Any]) -> CallToolResult:
    """业务失败按规范标记 isError，同时保留 ok/error_type/data 供调用方读取。"""
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return CallToolResult(
        content=[TextContent(type="text", text=text)], structured_content=payload, is_error=True
    )


def _register_one(cmd) -> None:
    """把一条 registry Command 注册为 MCP tool，保留参数签名。

    handler 是 async（保持在 MCP 事件循环上做错误包裹），但 registry 里的 cmd.func 是同步函数——
    其中有些（`message list-chats --watch-secs` / `search items` / `item view`）
    内部用 `asyncio.run(...)` 驱动 async 逻辑。直接 `cmd.func(**kwargs)` 会在
    MCP 的事件循环里再起一个 event loop，触发 `RuntimeError: asyncio.run() cannot
    be called from a running event loop`。

    用 `asyncio.to_thread` 把同步调用扔线程池，即可绕开嵌套 loop 限制，同时
    对纯 HTTP 命令（没有 asyncio.run 的）也零成本兼容。
    """
    tool_name = _tool_name(cmd)
    doc = cmd.description
    sig = inspect.signature(cmd.func)

    async def handler(**kwargs: Any) -> dict[str, Any] | CallToolResult:
        try:
            result = await asyncio.to_thread(cmd.func, **kwargs)
            return {"ok": True, "data": result}
        except PartialResultError as e:
            return _failure({"ok": False, "data": e.data, "error": e.error, "message": str(e)})
        except GoofishError as e:
            return _failure({"ok": False, "error_type": type(e).__name__, "message": str(e)})

    handler.__name__ = tool_name
    handler.__doc__ = doc
    # 输入沿用业务签名，输出是适配器的统一包裹，不能声明成业务层的 list。
    handler.__signature__ = sig.replace(return_annotation=dict[str, Any])  # type: ignore[attr-defined]

    # 管理命令会改登录态、熔断状态或本机文件，但注册表没有把它们标成 write。
    read_only = not cmd.write and tool_name not in _MCP_ADMIN_EXCLUDED
    mcp.tool(
        name=tool_name, description=doc, annotations=ToolAnnotations(read_only_hint=read_only)
    )(handler)


def main() -> None:
    if sys.stdin.isatty():
        print(
            "goofish-cli is an MCP stdio server and cannot be used interactively.\n"
            "Use `goofish --help` for the command-line interface, or configure "
            "`uvx goofish-cli` in an MCP client.",
            file=sys.stderr,
        )
        raise SystemExit(2)

    _register_all()
    # 沙箱已有常驻浏览器，不再叠加进程内复用。
    if os.environ.get("GOOFISH_DESKTOP_SANDBOX") != "1":
        browser_host.start()
    try:
        mcp.run()
    finally:
        browser_host.stop()


if __name__ == "__main__":
    main()
