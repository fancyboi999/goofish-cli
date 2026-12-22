# MCP 接入指南

## OpenClaw / ClawHub

要求：OpenClaw `2026.6.1` 及以上，且 PATH 中可以执行 `uvx`。从 ClawHub 安装需要
OpenClaw `2026.7.1` 及以上；`2026.6.x` 请升级，或使用下面的本地安装。

从 ClawHub 安装：

<!-- x-release-please-start-version -->
```bash
openclaw plugins install clawhub:@fancyboi999/openclaw-goofish
uvx --from goofish-cli==0.12.5 goofish auth login --qr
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

启动后 Claude 获得以下 tool；skills 中使用 Claude 的
`mcp__goofish__<逻辑名>` 前缀：

| Tool 名 | 说明 |
|---|---|
| `auth_login` | 导入 cookie（默认隐藏） |
| `auth_status` | 检查登录态 |
| `auth_reset_guard` | 解除风控熔断（默认隐藏） |
| `item_get` | 查询商品（只读） |
| `item_view` | 浏览器商品详情 |
| `item_list` | 查询自己的商品 |
| `item_publish` | 发布商品（写） |
| `item_delete` | 下架商品（写） |
| `media_upload` | 上传图片 |
| `category_recommend` | AI 类目识别 |
| `location_default` | 获取默认地址 |
| `search_items` | 搜索商品 |
| `message_history` | 消息历史 |
| `message_list_chats` | 会话列表 |
| `message_send` | 发送消息（写） |
| `skills_install` | 安装内置 Skills（默认隐藏） |

`message_watch` 不通过 MCP 暴露：它持续向 stdout 写 JSONL，会破坏 stdio 协议帧；需要监听时在终端执行 `goofish message watch`。

### 工具过滤

stdio server 默认隐藏 `auth_login`、`auth_reset_guard`、`skills_install` 三个交互或管理命令。在 MCP 客户端配置的 `env` 中可调整：

| 环境变量 | 作用 |
|---|---|
| `GOOFISH_MCP_INCLUDE_ADMIN=1` | 恢复上述三个管理命令 |
| `GOOFISH_MCP_READ_ONLY=1` | 隐藏全部写操作（发布、下架、改价、发消息、上传等），适合只读的辅助 Agent |
| `GOOFISH_MCP_ALLOW_TOOLS=a,b` | 只暴露列出的工具 |
| `GOOFISH_MCP_EXCLUDE_TOOLS=a,b` | 额外隐藏列出的工具 |

`goofish sandbox mcp` 会把这四个变量按名称转发进沙箱容器，过滤在容器内的 server 生效。

### 浏览器复用

`search_items`、`item_view` 需要打开浏览器。一次性 CLI 每次调用都启动并关闭一个独立的 Chrome；MCP server 是常驻进程，会在进程内复用同一个 Chrome，每次调用开一个新标签页，用完关闭标签页。连续调用不再反复弹出和关闭窗口，并发调用各用各的标签页。

- 没有调用在使用浏览器，且空闲超过 `GOOFISH_MCP_BROWSER_IDLE_SECS` 秒（默认 300）时自动关闭；下次调用重新启动。设为 `0` 恢复每次独立启动。
- 登录账号变化、窗口被手动关闭时，下次调用自动重新启动。
- 扫码登录和登录态刷新仍使用独立浏览器，不读写共享浏览器的登录态。
- 不开启远程调试端口，其他本机进程无法连接这个浏览器。沙箱模式本身已使用常驻浏览器，不受此设置影响。

### 协议版本

server 基于 MCP Python SDK v2：支持 2026-07-28 协议的客户端直接使用新协议，旧客户端通过 initialize 握手协商 2024-11-05 至 2025-11-25 的版本，无需配置。

工具结果遵循规范的错误约定：

- 业务失败（登录失效、风控、限流、参数不合法、搜索未完成等）返回 `isError: true`，`structuredContent` 仍是 `{"ok": false, ...}`，搜索和发布未完成时保留部分 `data`。
- 未知或被过滤的工具返回 JSON-RPC 错误 `-32602`，不是工具结果。
- 只读工具带 `readOnlyHint: true`，写操作和管理命令为 `false`，客户端可据此决定是否需要确认。

## 首次使用

1. 从 Chrome DevTools 导出 goofish.com cookie（JSON 数组）到本地文件
2. 跑一次 CLI 导入：`goofish auth login ~/Downloads/goofish-cookies.json`
3. Claude 会话里问："帮我查一下 itemId 1046118265141 的商品信息"
4. Claude 会自动调用 `item_get` tool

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

浏览器自动化需要隔离到 Docker 虚拟桌面时，先在终端完成：

```sh
goofish sandbox --help
goofish sandbox start
goofish sandbox login
goofish sandbox run auth status --format json
```

需要运行中的本机 Docker，以及包含沙箱命令的 CLI 版本。终端会输出观察链接，默认 `http://127.0.0.1:16080/vnc.html?autoconnect=1&resize=scale`，由用户手动打开、扫码确认。不要把观察链接填成 MCP URL；MCP 使用 stdio。缺少命令时，见[源码安装及升级](sandbox.md#安装与版本检查)。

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

桌面客户端找不到 `goofish` 时，将 `command` 改为终端中 `command -v goofish` 输出的绝对路径；同时确保客户端 PATH 中能找到 `docker`。源码安装尚未发布时，使用该源码环境内的 `goofish` 路径。

更新配置后重新连接 MCP 或新建客户端会话。先调用 `auth_status`，应返回 `ok=true` 且 `valid=true`；然后调用 `search_items` 和 `item_get`/`item_view`。`sandbox mcp` 不负责构建或启动容器，容器停止时会明确失败，不会改用本机浏览器。

平台要求验证时，在终端执行 `goofish sandbox browse --item-id <商品ID>`，由用户在同一虚拟桌面完成验证。升级 CLI 后，执行 `goofish sandbox stop`、`goofish sandbox start --rebuild`，再重新连接客户端，原状态卷保留。完整的端口、状态保存、uvx 和常见问题见[沙箱指南](sandbox.md)。

OpenClaw bundle 的默认 `.mcp.json` 仍是本机模式，本次没有增加 bundle 沙箱开关；不要把安装 bundle 等同于启用沙箱。

### 商品属性、离线预览和快速会话列表

- `category_recommend` 保留原返回字段，并增加 `properties`（属性 ID/名称、候选值及可用时的 required）。推荐值不会自动选中。可将完整的 MCP 成功结果 `{"ok": true, "data": ...}` 或其中的 `data` 序列化为 JSON 字符串，传给发布的 `category_json` 或更新的 `attributes_json`。实际更新以在线 editDetail 类目为准，类目或频道 ID 不匹配时会在上传和提交前报错。
- `item_publish` / `item_update` 新增可选 `attr` 字符串数组，如 `["品牌=雅浚"]` 或 `["1:2"]`。CLI 使用重复的 `--attr '品牌=雅浚'` / `--attr '1:2'`。每个属性只选一个值；未知或歧义名称会报错。名称和数字 ID 都必须从候选目录或已有标签解析出属性名、值名；无法解析时直接报错，不发送只有 ID 的标签。
- 发布通过 `category_json` 的 `properties` 或原始推荐卡片解析名称。更新默认从 editDetail 标签的 `properties` 字符串解析已有值；新值无法解析时，请将 `goofish category recommend` 的输出作为 JSON 字符串传入 `attributes_json` / `--attributes-json`。更新按属性 ID 覆盖，保留其他标签及原有扩展字段；`clear_attrs=true` / `--clear-attrs` 清空旧属性后应用新选择，保留 `-10000` 分类标签。发布传入属性时会先加入分类标签；未传属性仍发送空数组。
- 两个命令支持 `dry_run=true` / `--dry-run`，不加载登录态、不发请求、不上传。发布显示拟提交标签；更新显示标签合并项，没有提供含 `itemLabelExtList` 的详情快照时 `labels_complete=false`，最终保留项在真实执行时读取。离线名称和 ID 解析都需要提供上述 JSON 数据；清空属性的预览若缺少详情快照，也不能显示最终保留的分类标签。
- 发布和更新的标题最多 30 个字符（中英文都按 1 个计），且不能含 emoji。实测平台会把超过 30 个字符的标题静默截断，含 emoji 的标题会被拒绝，因此本地提前报错。JPEG 上传在安装 Pillow 时自动纠正 EXIF 方向（`pip install "goofish-cli[images]"`）；未安装时原样上传，并记录 debug 日志。
- `message_list_chats(fast=true)` / `message list-chats --fast` 跳过逐会话历史查询，保留 HTTP 和短时 WS 发现；`watch_secs=0` 可进一步关闭 WS。`exclude_system=true` / `--exclude-system` 仅过滤已有分类规则识别的非 0/1 类型，未知类型保留，并返回排除数量。默认行为不变。返回可用的 `item_id`、独立的 `owner_user_id` / `ext_user_id`；这些字段不能证明买卖角色，`role` 保持 `unknown`。
- Linux 无 DISPLAY/WAYLAND_DISPLAY 时，默认有头浏览器通过 Xvfb 的 `-displayfd` 自动分配虚拟显示器，生命周期结束即清理，不修改全局 DISPLAY。缺少 Xvfb 时会提示安装 xvfb、使用 `xvfb-run`，或设置 `GOOFISH_HEADLESS=1`（可能触发平台风控）。登录态刷新也保留此提示。
- 本机浏览器默认使用系统 Chrome（`channel="chrome"`）。没有系统 Chrome 的服务器/容器可设置 `GOOFISH_CHROME_CHANNEL=chromium` 使用 Playwright 自带 Chromium（需 `playwright install chromium`），或 `GOOFISH_CHROME_PATH=/path/to/chrome` 指定可执行文件（优先级更高）。找不到浏览器时报错会提示这两个变量；自动刷新登录态时仍以退出码 77 报出该提示。自带 Chromium 指纹更易触发风控，建议保持默认有头模式（Linux 无显示器时自动用 Xvfb）。

CPV 的 `itemLabelExtList` 形状已由用户提供的真实 edit 成功及 editDetail 回读样本验证：包含 `channelCateId`、`isUserClick`、`labelType`、`from`、`text` 和 `properties="pid##属性名:vid##值名"`；更新原样保留未修改的标签，更换属性值时移除旧值的 `labelId`。已在真实账号上验证：带属性发布后，editDetail 回读到所选属性；更新属性后回读到新值。发布后立即编辑同样成功，没有观察到编辑冷却。
