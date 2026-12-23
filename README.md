<div align="center">

# goofish-cli

**闲鱼 CLI · 原生支持 MCP · 为 AI Agent 而生**

*Goofish (Xianyu) automation CLI · MCP-ready · Built for AI Agents*

[![CI](https://github.com/fancyboi999/goofish-cli/actions/workflows/release.yml/badge.svg)](https://github.com/fancyboi999/goofish-cli/actions/workflows/release.yml)
[![PyPI version](https://img.shields.io/pypi/v/goofish-cli.svg)](https://pypi.org/project/goofish-cli/)
[![Python](https://img.shields.io/pypi/pyversions/goofish-cli.svg)](https://pypi.org/project/goofish-cli/)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](./LICENSE)
[![MCP](https://img.shields.io/badge/MCP-ready-8A2BE2)](https://modelcontextprotocol.io)
[![GitHub stars](https://img.shields.io/github/stars/fancyboi999/goofish-cli?style=social)](https://github.com/fancyboi999/goofish-cli)

</div>

https://github.com/user-attachments/assets/ae20ae2f-ccdf-4d3e-a947-69182d4c4eff

<p align="center">
  <em>▶️ 播放不了？<a href="media/goofish-cli-promo.mp4">点这里下载高清 MP4（1:32）</a></em>
</p>

`goofish-cli` 把闲鱼（Xianyu/Goofish）的核心运营能力抽成一套结构化命令，
**同一份定义**同时输出给四种消费者：

- 👨‍💻 **人类**：`goofish item get 12345 --format table`
- 🤖 **AI Agent（Claude Code / Cursor / Codex）**：`uvx goofish-cli` → 自动注册成 MCP tool
- 🧩 **Claude Skills**：5 个内置 skill，`goofish skills install` 一行装到 `~/.claude/skills/`
- **OpenClaw**：ClawHub bundle 一次安装 MCP server + 5 个 skills

> 架构思想来自 [opencli](https://github.com/jackwener/opencli) 的 single-registry 设计。

---

## 特别鸣谢

<p align="center">
  <a href="https://www.ipwo.net/?ref=githubgoofishcli">
    <img src="media/ipwo-banner.png" alt="IPWO 住宅代理：稳定连接、全球节点、多协议支持" width="95%">
  </a>
</p>

<p align="center">
  <a href="https://www.ipwo.net/?ref=githubgoofishcli"><ins>IPWO</ins></a> 拥有 9000 万+ 活跃住宅 IP 资源，覆盖 195+ 个国家和地区。<br>
  提供动态住宅代理、静态住宅代理及不限量住宅代理。<br>
  适用于网页抓取、数据采集、浏览器自动化、跨境业务等场景。<br>
  我们订阅使用 Claude / Claude Code 时采用住宅 IP，长期使用稳定。<br>
  支持<a href="https://www.ipwo.net/?ref=githubgoofishcli"><ins>免费测试</ins></a>，<strong>9 折优惠码：</strong><code>0203</code>
</p>

---

## ✨ 核心特性

- 🔐 **覆盖卖家核心链路**：发布、编辑、擦亮、下架、搜索与查询、图片上传、AI 类目识别、IM 收发与会话列表
- 📡 **真·实时 IM**：WebSocket 长连 + 断线退避重连 + **三类事件分类输出**
  - `event=message`（收到消息）· `event=read`（已读回执）· `event=new_msg`（轻量通知）
- 🛡 **内置风控护栏**：账号与业务桶限流（经营 1 次/分钟、媒体 9 次/分钟）+ RGV587 自动熔断
- 🧠 **AI-first I/O**：`--format json/yaml/table/md/csv`，给 LLM 喂 JSON、给人看表格
- ⚡ **一次定义，三种入口**：CLI / MCP / Skill 共享同一 registry
- ✅ **真实端到端验证**：每个命令都跑过真实账号

---

## 🚀 60 秒上手

```bash
# 1. 安装
pip install goofish-cli    # 或 uv pip install goofish-cli

# 2. 导入登录态（默认读取本机浏览器里已登录的闲鱼）
goofish auth login
# 浏览器里没有登录态时扫码：goofish auth login --qr
# 或导入 cookie JSON 文件：goofish auth login ~/Downloads/goofish-cookies.json

# 3. 验证登录态
goofish auth status
# → {"unb":"<masked-unb>","tracknick":"<masked-tracknick>","nick":"...","valid":true}

# 4. 干活
goofish item get 1045171414271
goofish message watch                               # 实时接收消息
goofish message send <cid> <toid> --text "在的"    # 发消息
```

更新在售商品的多张图片（1–9 张，首张为封面；也支持重复 `--images`）：

```bash
goofish item update 12345 --images a.png b.jpg c.webp --dry-run
```

先预览差异；去掉 `--dry-run` 才会上传图片并提交修改。

### 不占用桌面的沙箱模式

需要运行中的本机 Docker。浏览器在容器的虚拟桌面里运行，不弹出宿主机窗口：

```sh
goofish sandbox start
goofish sandbox login  # 打开 start 输出的观察链接，在虚拟桌面里扫码

goofish sandbox run search items '机械键盘' --limit 3
```

登录恢复、平台验证、升级和限制见[沙箱指南](docs/sandbox.md)；让 AI 客户端也使用沙箱见
[MCP 接入指南](docs/mcp-setup.md#独立桌面模式)。

---

## 🧩 Claude Skills

内置 5 个 Claude Skill，装完之后 Claude Code / Cursor 里的 Agent 在识别到
闲鱼任务就会自动加载对应 skill 的知识库，**不再靠 zero-shot 试错**。

```bash
# 装到 ~/.claude/skills/（默认）
goofish skills install

# 或者只看有哪些 skill，不拷贝
goofish skills install --list

# 或者装到自定义目录 + 覆盖已有的
goofish skills install --dest ./skills --force
```

### 5 个 skill 分工

| Skill | 什么时候激活 | 核心能力 |
|---|---|---|
| `goofish-overview` | 用户首次提闲鱼 / 问这工具能干啥 | 总入口，dispatch 到其他 4 个 skill |
| `goofish-publish-item` | 发商品 / 上架 / 挂闲置 | 类目识别 → 标题 5 段式 → 风控扫描 → 图片检查 → 确认发布 |
| `goofish-reply-buyer` | 回消息 / 看未读 / 议价 | 拉未读 → 意图 5 分类 → 议价三档（小刀/大刀/屠龙刀）→ 用户确认发送 |
| `goofish-risk-guard` | 发布前 / 发送前 / 被限流了 | 违禁词表、外联词正则、发布红线、x5sec 恢复指引（被其他 skill 频繁引用） |
| `goofish-shop-diagnosis` | 店铺没流量 / 曝光掉了 | 买家视角搜索 + 历史对比 → 归因清单 + 修复建议（纯读不写） |

skill 的源文件在仓库的 `skills/` 目录下（每个 skill 一个子目录，含 `SKILL.md`
+ `references/*.md` 知识库）。也可以走 Claude Code Plugin Marketplace 安装：

```bash
claude plugin marketplace add fancyboi999/goofish-cli
```

---

## OpenClaw / ClawHub

OpenClaw `2026.6.1` 及以上可把本仓库作为 compatible bundle 加载。已发布到
[ClawHub](https://clawhub.ai/fancyboi999/plugins/goofish)，从 ClawHub 安装需要 OpenClaw `2026.7.1` 及以上：

<!-- x-release-please-start-version -->
```bash
openclaw plugins install clawhub:@fancyboi999/openclaw-goofish

# 登录态由用户在终端初始化，不交给 Agent 覆盖
uvx --from goofish-cli==0.12.8 goofish auth login --qr

openclaw plugins inspect goofish --json
openclaw gateway restart
```
<!-- x-release-please-end -->

重启后新会话会获得 5 个 skills 和 `goofish__item_get` 等 MCP tools。本地开发安装、默认过滤的工具和验收方法见
[MCP 接入指南](./docs/mcp-setup.md#openclaw--clawhub)。

---

## 📟 命令详略与真实输出

<details open>
<summary><b><code>goofish list-commands</code></b> — 注册表全景</summary>

```bash
$ goofish list-commands --format table
```

| 命令 | 说明 | 写操作 |
|---|---|:-:|
| `auth login` | 导入登录态（本机浏览器 / `--qr` 扫码 / cookie 文件） | ❌ |
| `auth status` | 检查登录态是否有效 | ❌ |
| `auth reset-guard` | 手动解除本机风控熔断 | ❌ |
| `search items` | 搜索闲鱼商品（浏览器路径，`--pages` 跨页） | ❌ |
| `item list` | 查看当前账号的在售商品 | ❌ |
| `item get` | 查询商品详情 | ❌ |
| `item view` | 浏览器视角看商品详情（含图片和卖家字段） | ❌ |
| `item publish` | 发布商品（自动识别类目 + 默认地址） | ✅ |
| `item update` | 修改在售商品的价格、标题、描述、图片、属性 | ✅ |
| `item polish` | 擦亮在售商品（消耗当日擦亮额度） | ✅ |
| `item delete` | 下架/删除商品 | ✅ |
| `media upload` | 上传图片到闲鱼 CDN | ✅ |
| `category recommend` | AI 识别商品类目和候选属性 | ❌ |
| `location default` | 获取默认发布地址 | ❌ |
| `message list-chats` | 会话列表，按最近活动倒序 | ❌ |
| `message history` | 拉取会话历史消息 | ❌ |
| `message send` | 发送文本/图片 | ✅ |
| `message watch` | 常驻 IM 长连（JSONL 输出，仅 CLI） | ❌ |
| `skills install` | 安装内置 Skills | ❌ |

</details>

会话读取使用真实消息时间，而非会话创建时间：

```bash
goofish message list-chats --format json
goofish message history <cid> --limit 20 --timeout 30 --format json
```

`list-chats` 默认最多监听 5 秒，积压推送到齐即提前结束，再补齐真人会话的最近消息页；
`--watch-secs N` 显式指定时监听满 N 秒，可捕捉期间出现的新会话。
`--watch-secs 0` 关闭 WS 会话发现，结果可能遗漏 HTTP 未返回的会话。
`--timeout` 限制摘要读取阶段。历史输出保留 `cid`、`message_id` 和毫秒时间 `created_at`，
`--limit 0` 保留完整翻页行为，其他正数只读最近 N 条。

`metadata_status` 标明摘要是当前、为空、不完整或读取失败；无法确定的时间为 `null`。
`has_more` 只代表 HTTP 分页，`enumeration_complete=false` 表明短时同步不能证明全部历史会话已覆盖。
接口契约与异常边界见 [会话同步](docs/conversation-sync.md)。

<details>
<summary><b><code>goofish auth status</code></b> — 登录态健康检查</summary>

```json
{
  "unb": "<masked-unb>",
  "tracknick": "<masked-tracknick>",
  "nick": "闲鱼用户昵称",
  "valid": true
}
```
</details>

<details>
<summary><b><code>goofish message watch</code></b> — 三类事件 JSONL 流</summary>

```bash
$ goofish message watch
```

实时输出（小号给主号发 3 条 + 主号读了所有消息）：

```jsonl
{"event":"message","cid":"<masked-cid>","send_user_id":"<masked-user-id>","send_user_name":"小号昵称","send_message":"测试消息1"}
{"event":"message","cid":"<masked-cid>","send_user_id":"<masked-user-id>","send_user_name":"小号昵称","send_message":"测试消息2"}
{"event":"message","cid":"<masked-cid>","send_user_id":"<masked-user-id>","send_user_name":"小号昵称","send_message":"测试消息3"}
{"event":"read","cid":"<masked-cid>","msg_ids":["<masked-msg-id-1>","<masked-msg-id-2>","<masked-msg-id-3>"],"status":1,"ts":"<masked-timestamp>"}
```

| 事件 | 字段 |
|---|---|
| `message` | cid · send_user_id · send_user_name · send_message · content_type |
| `read` | cid · msg_ids[] · status · ts |
| `new_msg` | cid · msg_id · ts（服务端只推指针，需 `message history` 拉正文） |

**自动跳过噪音**：`/s/para`（对方正在输入）、`contentType=8`（会话激活心跳）。
</details>

<details>
<summary><b><code>goofish message send</code></b> — 主动发消息</summary>

```bash
$ goofish message send <masked-cid> <masked-user-id> \
    --text "在的 claude 测试成功 ✅" --item-id 1045171414271
```

```json
{"ok": true, "mid": "<masked-message-id>", "cid": "<masked-cid>"}
```
</details>

<details>
<summary><b><code>goofish item publish</code></b> — 发布商品（含风控护栏）</summary>

```bash
goofish item publish "男士毛呢大衣 驼色长款" \
    "全新未拆封 原价 2999 现 999" ./a.png ./b.png 999 --format json
```

流程：上传图片 → 推荐类目 → 默认地址 → 提交。已有上传收据可通过
`--images-json '[{"url":"https://example.alicdn.com/image.png","width":1024,"height":1024}]'`
复用，省略本地图片参数；已确认类目和地址分别通过 `--category-json`、`--location-json`
传入对应工具返回的完整 DTO。商品属性（`--attr`）和离线预览（`--dry-run`）见
[商品属性与编辑](docs/item-editing.md)。

返回 `item_id`、`status="accepted"` 和 `requires_readback=true`；使用
`goofish item get <item_id>` 和自己的商品列表确认保存。失败也保留已上传图片和准备信息；
`submission_unknown` 必须先核对商品列表，不自动重复发布。

发布、修改、擦亮与下架共用账号的 `item.write` 预算，默认 1 次/分钟；媒体上传独立计数，默认
9 次/分钟。一个多图商品只消耗一次商品预算。
</details>

---

## 🔌 接入 Claude Code（MCP）

在项目根目录 `.mcp.json` 配置：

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

Claude 会把命令注册成 tool：`mcp__goofish__item_get` / `mcp__goofish__item_publish` / `mcp__goofish__message_send`...。你在对话里直接说"帮我看下 itemId=xxx 的详情"，Claude 就会调用。

工具过滤、只读模式、沙箱和其他客户端的配置见 [MCP 接入指南](docs/mcp-setup.md)。

---

## 🛠 开发

环境搭建、加命令和验证要求见 [CONTRIBUTING.md](./CONTRIBUTING.md)，分层设计见 [docs/architecture.md](./docs/architecture.md)。

---

## ⚠️ 合规声明

本工具**仅用于用户自有账号**的自动化运营。**严禁**：

- 欺诈 / 刷单 / 虚假交易
- 针对闲鱼平台的 SaaS 化转售
- 违反闲鱼、淘宝、阿里巴巴用户协议的行为

工具不提供：绕过滑块验证、批量设备 ID 伪造、自动化规避封号。遇到风控请人工处理（见 [docs/compliance.md](./docs/compliance.md)）。

---

## 📜 License

Apache-2.0 © 2026 fancy。详见 [LICENSE](./LICENSE) 和 [NOTICE](./NOTICE)。
