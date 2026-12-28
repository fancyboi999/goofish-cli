# MCP 接入指南

## OpenClaw / ClawHub

要求：OpenClaw `2026.6.1` 及以上，且 PATH 中可以执行 `uvx`。从 ClawHub 安装需要
OpenClaw `2026.7.1` 及以上；`2026.6.x` 请升级，或使用下面的本地安装。

从 ClawHub 安装：

<!-- x-release-please-start-version -->
```bash
openclaw plugins install clawhub:@fancyboi999/openclaw-goofish
uvx --from goofish-cli==0.12.10 goofish auth login --qr
openclaw plugins inspect goofish --json
openclaw gateway restart
```
<!-- x-release-please-end -->

包名必须带 `@fancyboi999/` 前缀。ClawHub 把不带前缀的名字留给官方插件，
`clawhub:openclaw-goofish` 会报 `Package not found on ClawHub`。以前用不带前缀的名字安装过的，
用上面的命令加 `--force` 重装一次，之后 `openclaw plugins update goofish` 即可正常更新。

本地开发使用 link 安装：

```bash
openclaw plugins install -l /path/to/goofish-cli
openclaw plugins inspect goofish --json
```

`inspect` 应显示 `Format: bundle`、Codex subtype，以及 skills 和 MCP server 能力。
Gateway 重启后新会话中，工具名为 `goofish__<逻辑名>`，例如
`goofish__auth_status` 和 `goofish__item_get`。

bundle 默认过滤以下工具：

| 工具 | 原因 |
|---|---|
| `auth_login` | 会覆盖磁盘登录态，应由用户在终端执行 |
| `auth_reset_guard` | 恢复动作需要用户判断，且不能解除服务端风控 |
| `message_watch` | 常驻阻塞式连接，不适合作为单次 Agent tool |
| `skills_install` | bundle 已直接提供 skills，无需 Agent 再安装 |

OpenClaw `2026.7.1` 的 `openclaw mcp doctor` 只读取 `openclaw.json` 中的
`mcp.servers`，不会读取 bundle 的 `.mcp.json`；因此插件验收应使用 `plugins inspect`
和 embedded agent 新会话的 trajectory 工具目录，不要重复配置同一个 server
只为运行 doctor。验收时应看到 15 个 Goofish 业务工具，且不应看到上表的
4 个过滤工具。OpenClaw 还会为 MCP prompts/resources 生成
`goofish__prompts_*` 和 `goofish__resources_*` 4 个桥接工具，因此按
`goofish__*` 前缀统计的总数是 19，不代表 `toolFilter` 失效。

## Claude Code

在项目根目录 `.mcp.json` 配置（[Claude Code 官方 MCP 配置说明](https://code.claude.com/docs/en/mcp#project-scope)）：

```json
{
  "mcpServers": {
    "goofish": {
      "command": "uvx",
      "args": ["goofish-cli"]
    }
  }
}
```

或本地开发版：

```json
{
  "mcpServers": {
    "goofish": {
      "command": "/Users/you/Desktop/goofish-cli/.venv/bin/goofish-cli"
    }
  }
}
```

## Cursor

`~/.cursor/mcp.json`：同上格式。

## 可用工具

工具名是命令路径换成下划线：`goofish item get` → `item_get`，各宿主再加自己的前缀
（Claude Code / Cursor 为 `mcp__goofish__`，OpenClaw 为 `goofish__`）。命令含义见
[README 命令表](../README.md#-命令详略与真实输出)，参数以客户端读到的 tool schema 为准。

`message_watch` 不通过 MCP 暴露：它持续向 stdout 写 JSONL，会破坏 stdio 协议帧；需要监听时在终端执行 `goofish message watch`。

### 工具过滤

stdio server 默认隐藏 `auth_login`、`auth_reset_guard`、`skills_install` 三个交互或管理命令。在 MCP 客户端配置的 `env` 中可调整：

| 环境变量 | 作用 |
|---|---|
| `GOOFISH_MCP_INCLUDE_ADMIN=1` | 恢复上述三个管理命令 |
| `GOOFISH_MCP_READ_ONLY=1` | 隐藏全部写操作（发布、修改、擦亮、下架、发消息、上传），适合只读的辅助 Agent |
| `GOOFISH_MCP_ALLOW_TOOLS=a,b` | 只暴露列出的工具 |
| `GOOFISH_MCP_EXCLUDE_TOOLS=a,b` | 额外隐藏列出的工具 |

`goofish sandbox mcp` 会把这四个变量按名称转发进沙箱容器，过滤在容器内的 server 生效。

### 浏览器复用

`search_items`、`item_view` 需要打开浏览器。一次性 CLI 每次调用都启动并关闭一个独立的 Chrome；MCP server 是常驻进程，会在进程内复用同一个 Chrome，每次调用开一个新标签页，用完关闭标签页。连续调用不再反复弹出和关闭窗口，并发调用各用各的标签页。

- 没有调用在使用浏览器，且空闲超过 `GOOFISH_MCP_BROWSER_IDLE_SECS` 秒（默认 300）时自动关闭；下次调用重新启动。设为 `0` 恢复每次独立启动。
- 登录账号变化、窗口被手动关闭时，下次调用自动重新启动。
- 扫码登录和登录态刷新仍使用独立浏览器，不读写共享浏览器的登录态。
- 不开启远程调试端口，其他本机进程无法连接这个浏览器。沙箱模式本身已使用常驻浏览器，不受此设置影响。

本机浏览器默认使用系统 Chrome，登录态刷新和 CLI 也遵循以下规则：

- 没有系统 Chrome 时，设置 `GOOFISH_CHROME_CHANNEL=chromium` 使用 Playwright 自带 Chromium（需 `playwright install chromium`），或用 `GOOFISH_CHROME_PATH=/path/to/chrome` 指定可执行文件（优先级更高）。自带 Chromium 的指纹更易触发风控。
- Linux 没有显示器时，自动通过 Xvfb 分配虚拟显示器，用完即清理。缺少 Xvfb 时安装 xvfb，或设置 `GOOFISH_HEADLESS=1`（可能触发平台风控）。

### 协议版本

server 基于 MCP Python SDK v2：支持 2026-07-28 协议的客户端直接使用新协议，旧客户端通过 initialize 握手协商 2024-11-05 至 2025-11-25 的版本，无需配置。

工具结果遵循规范的错误约定：

- 业务失败（登录失效、风控、限流、参数不合法、搜索未完成等）返回 `isError: true`，`structuredContent` 仍是 `{"ok": false, ...}`，搜索和发布未完成时保留部分 `data`。
- 未知或被过滤的工具返回 JSON-RPC 错误 `-32602`，不是工具结果。
- 只读工具带 `readOnlyHint: true`，写操作和管理命令为 `false`，客户端可据此决定是否需要确认。

## 首次使用

1. 在终端执行 `goofish auth login` 读取本机浏览器的登录态；没有登录态时用 `goofish auth login --qr` 扫码
2. Claude 会话里问："帮我查一下 itemId 1046118265141 的商品信息"
3. Claude 会自动调用 `item_get` tool

## 调试

列出所有注册的 tool：

```bash
python -c "
from goofish_cli.mcp_server import mcp, _register_all
import asyncio
_register_all()
for t in asyncio.run(mcp.list_tools()):
    print(t.name)
"
```

## 独立桌面模式

先按[沙箱指南](sandbox.md#启动和登录)启动沙箱并完成登录。观察链接只用于人工操作，不要填成 MCP URL；MCP 使用 stdio。

随后替换已有的 `goofish` server，保留这个名称以兼容 Skills。不要另留一个本机 Goofish server 让 Agent 选择。普通 `uvx goofish-cli` 不会进入沙箱。

### Claude Code / Cursor

Claude Code 项目根目录 `.mcp.json`、Cursor 的 MCP JSON 配置中使用：

```json
{
  "mcpServers": {
    "goofish": {
      "command": "goofish",
      "args": ["sandbox", "mcp"]
    }
  }
}
```

Claude Code 也可在目标项目内执行 `claude mcp add --transport stdio --scope project goofish -- goofish sandbox mcp`。已有同名 server 时修改原条目，并检查其他作用域是否仍有旧定义。项目/用户作用域以[官方说明](https://code.claude.com/docs/en/mcp#scope-hierarchy-and-precedence)为准。

### Codex

在 `~/.codex/config.toml` 的现有条目中配置（[OpenAI 官方 MCP 说明](https://learn.chatgpt.com/docs/extend/mcp#configure-with-configtoml)）：

```toml
[mcp_servers.goofish]
command = "goofish"
args = ["sandbox", "mcp"]
```

也可使用 `codex mcp add goofish -- goofish sandbox mcp`，已有条目时直接修改原配置。配置按 stdio 连接容器，不需要浏览器调试端口、HTTP MCP 地址或登录 token。

### 连接验证与恢复

桌面客户端找不到 `goofish` 时，将 `command` 改为终端中 `command -v goofish` 输出的绝对路径；同时确保客户端 PATH 中能找到 `docker`。

更新配置后重新连接 MCP 或新建客户端会话。先调用 `auth_status`，应返回 `ok=true` 且 `valid=true`；然后调用 `search_items` 和 `item_get`/`item_view`。`sandbox mcp` 不负责构建或启动容器，容器停止时会明确失败，不会改用本机浏览器。

平台验证、升级和常见问题见[沙箱指南](sandbox.md)。

OpenClaw bundle 的默认 `.mcp.json` 是本机模式，没有沙箱开关；安装 bundle 不等于启用沙箱。
