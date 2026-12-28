# Changelog

All notable changes to this project will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [0.12.10](https://github.com/fancyboi999/goofish-cli/compare/v0.12.9...v0.12.10) (2026-12-28)


### Documentation

* 移除已结束合作的 IPWO 推广 ([#106](https://github.com/fancyboi999/goofish-cli/issues/106)) ([a5f2303](https://github.com/fancyboi999/goofish-cli/commit/a5f230310cc68f61c25c8886ecbb9048eecb6bd1))

## [0.12.9](https://github.com/fancyboi999/goofish-cli/compare/v0.12.8...v0.12.9) (2026-12-23)


### Bug Fixes

* **message:** 读完消息后不再因未读推送多等 10 秒 ([#100](https://github.com/fancyboi999/goofish-cli/issues/100)) ([258d3b9](https://github.com/fancyboi999/goofish-cli/commit/258d3b9aca96c5f9a59bf56721c4967aeeeb6c50))

## [0.12.8](https://github.com/fancyboi999/goofish-cli/compare/v0.12.7...v0.12.8) (2026-12-23)


### Bug Fixes

* **message:** Python 3.11 上 list-chats 读完后不再卡满超时 ([#97](https://github.com/fancyboi999/goofish-cli/issues/97)) ([47dc263](https://github.com/fancyboi999/goofish-cli/commit/47dc263185a5f1a02eb7c3647ac330e3f98e55d4))

## [0.12.7](https://github.com/fancyboi999/goofish-cli/compare/v0.12.6...v0.12.7) (2026-12-23)


### Bug Fixes

* **skills:** 修正 skill 里会调用失败的工具参数，整理文档并移除 Roadmap ([#95](https://github.com/fancyboi999/goofish-cli/issues/95)) ([481cc90](https://github.com/fancyboi999/goofish-cli/commit/481cc90b9722a7b6faef156a7fa391e06280c54f))

## [0.12.6](https://github.com/fancyboi999/goofish-cli/compare/v0.12.5...v0.12.6) (2026-12-23)


### Bug Fixes

* **output:** 表格和 Markdown 按原文输出标题与消息，不再丢字或错位 ([#93](https://github.com/fancyboi999/goofish-cli/issues/93)) ([ecd3c85](https://github.com/fancyboi999/goofish-cli/commit/ecd3c8533c1e033a64b89d4057c1a1defabcd52e))

## [0.12.5](https://github.com/fancyboi999/goofish-cli/compare/v0.12.4...v0.12.5) (2026-12-22)


### Bug Fixes

* install from ClawHub with the publisher-qualified name ([#91](https://github.com/fancyboi999/goofish-cli/issues/91)) ([590f2ba](https://github.com/fancyboi999/goofish-cli/commit/590f2bad8b9407c5592f22987759bebc50d73eaa))

## [0.12.4](https://github.com/fancyboi999/goofish-cli/compare/v0.12.3...v0.12.4) (2026-12-22)


### Performance Improvements

* drop the Node runtime and speed up chat listing by an order of magnitude ([#89](https://github.com/fancyboi999/goofish-cli/issues/89)) ([8c1b66e](https://github.com/fancyboi999/goofish-cli/commit/8c1b66ec9b4ad9eb0e6659a17d31580be9aa4638))

## [0.12.3](https://github.com/fancyboi999/goofish-cli/compare/v0.12.2...v0.12.3) (2026-12-22)


### Bug Fixes

* align MCP errors with 2026-07-28, restore `auth login <path>`, stop sandbox tab buildup ([#87](https://github.com/fancyboi999/goofish-cli/issues/87)) ([01f7fc5](https://github.com/fancyboi999/goofish-cli/commit/01f7fc52c6f745e3a3f9c5e607c7cf8337d2bdf9))

## [0.12.2](https://github.com/fancyboi999/goofish-cli/compare/v0.12.1...v0.12.2) (2026-12-21)


### Documentation

* update OpenClaw acceptance tool counts to 15 business tools ([#84](https://github.com/fancyboi999/goofish-cli/issues/84)) ([86be6f1](https://github.com/fancyboi999/goofish-cli/commit/86be6f145683ca17f50d0c5f35080e6ef43bd6e9))

## [0.12.1](https://github.com/fancyboi999/goofish-cli/compare/v0.12.0...v0.12.1) (2026-12-21)


### Bug Fixes

* **release:** pass MCP client timeout as seconds for SDK v2 ([#82](https://github.com/fancyboi999/goofish-cli/issues/82)) ([6b02553](https://github.com/fancyboi999/goofish-cli/commit/6b02553db92ee78389555bd94bd1909ef8801cde))

## [0.12.0](https://github.com/fancyboi999/goofish-cli/compare/v0.11.0...v0.12.0) (2026-12-21)


### Features

* **browser:** support environments without system Chrome ([#77](https://github.com/fancyboi999/goofish-cli/issues/77)) ([#78](https://github.com/fancyboi999/goofish-cli/issues/78)) ([6815828](https://github.com/fancyboi999/goofish-cli/commit/6815828e36f26b7b748d10f5344e99bb8acd4e8c))

## [0.11.0](https://github.com/fancyboi999/goofish-cli/compare/v0.10.0...v0.11.0) (2026-12-21)


### Features

* **mcp:** reuse one browser per MCP process and upgrade to MCP SDK v2 ([#79](https://github.com/fancyboi999/goofish-cli/issues/79)) ([6482e25](https://github.com/fancyboi999/goofish-cli/commit/6482e251e697b9d4516a7bd3093885ad8c9c1710))

## [0.10.0](https://github.com/fancyboi999/goofish-cli/compare/v0.9.1...v0.10.0) (2026-12-14)


### Features

* CPV attributes, title/EXIF checks, headless Xvfb refresh, faster list-chats ([#73](https://github.com/fancyboi999/goofish-cli/issues/73)) ([bc6286e](https://github.com/fancyboi999/goofish-cli/commit/bc6286e02bc041bac251306d3e827f1f3bc6d44c))

## [0.9.1](https://github.com/fancyboi999/goofish-cli/compare/v0.9.0...v0.9.1) (2026-12-14)


### Bug Fixes

* harden MCP tool surface, MTOP status checks, and multi-process state locking ([#71](https://github.com/fancyboi999/goofish-cli/issues/71)) ([28bee04](https://github.com/fancyboi999/goofish-cli/commit/28bee044d2117721fb471d5d902cdb2c0f1f52dd))

## [0.9.0](https://github.com/fancyboi999/goofish-cli/compare/v0.8.0...v0.9.0) (2026-12-14)


### Features

* add listNewest chat discovery, buyer item metadata, and readable message summaries ([#72](https://github.com/fancyboi999/goofish-cli/issues/72)) ([22949c6](https://github.com/fancyboi999/goofish-cli/commit/22949c6d08cd59948c48f432f0ff969c7e5555e3))

## [0.8.0](https://github.com/fancyboi999/goofish-cli/compare/v0.7.0...v0.8.0) (2026-12-01)


### Features

* **item:** add guarded polish command ([#68](https://github.com/fancyboi999/goofish-cli/issues/68)) ([f47bf20](https://github.com/fancyboi999/goofish-cli/commit/f47bf20c2ad63f0740df779620092d22c5f09a35))

## [0.7.0](https://github.com/fancyboi999/goofish-cli/compare/v0.6.6...v0.7.0) (2026-11-26)


### Features

* **item:** item update 支持改标题/描述/图片（编辑商品全能力） ([#66](https://github.com/fancyboi999/goofish-cli/issues/66)) ([8fdf84c](https://github.com/fancyboi999/goofish-cli/commit/8fdf84c6abd77d446616e82f56fa6c971b98973f))

## [0.6.6](https://github.com/fancyboi999/goofish-cli/compare/v0.6.5...v0.6.6) (2026-11-18)


### Bug Fixes

* **message:** use created conversation cid when sending to a new chat ([#61](https://github.com/fancyboi999/goofish-cli/issues/61)) ([399f0b0](https://github.com/fancyboi999/goofish-cli/commit/399f0b046acb2b5ef3316a9bc4c294291d36c8ac))

## [0.6.5](https://github.com/fancyboi999/goofish-cli/compare/v0.6.4...v0.6.5) (2026-11-18)


### Bug Fixes

* **category:** allow virtual categories without a Taobao category id ([#62](https://github.com/fancyboi999/goofish-cli/issues/62)) ([7e6a155](https://github.com/fancyboi999/goofish-cli/commit/7e6a1552759d2d0441426c7c72741cc36efcb1d8))

## [0.6.4](https://github.com/fancyboi999/goofish-cli/compare/v0.6.3...v0.6.4) (2026-11-14)


### Bug Fixes

* allow slower QR login page loading ([#57](https://github.com/fancyboi999/goofish-cli/issues/57)) ([f653453](https://github.com/fancyboi999/goofish-cli/commit/f6534538e4826d58295e2ec94a4a75f9f21227b0))

## [0.6.3](https://github.com/fancyboi999/goofish-cli/compare/v0.6.2...v0.6.3) (2026-10-26)


### Bug Fixes

* **ci:** modernize action runtimes and avoid redundant release PR runs ([#53](https://github.com/fancyboi999/goofish-cli/issues/53)) ([c9017d2](https://github.com/fancyboi999/goofish-cli/commit/c9017d28d554ae8142178961bd36de8816dbceab))

## [0.6.2](https://github.com/fancyboi999/goofish-cli/compare/v0.6.1...v0.6.2) (2026-10-26)


### Bug Fixes

* **item:** read detail responses across page navigation ([#51](https://github.com/fancyboi999/goofish-cli/issues/51)) ([19830e0](https://github.com/fancyboi999/goofish-cli/commit/19830e030594ccd7aee4a2f1665e07d1af936cd7))

## [0.6.1](https://github.com/fancyboi999/goofish-cli/compare/v0.6.0...v0.6.1) (2026-10-26)


### Bug Fixes

* **item:** retry evaluate when the detail page navigates mid-read ([#48](https://github.com/fancyboi999/goofish-cli/issues/48)) ([f0299f8](https://github.com/fancyboi999/goofish-cli/commit/f0299f8533a253c661c5b21d9a3f061adf6f85e0))

## [0.6.0](https://github.com/fancyboi999/goofish-cli/compare/v0.5.3...v0.6.0) (2026-10-19)


### Features

* 支持 Docker 独立桌面沙箱模式 ([#45](https://github.com/fancyboi999/goofish-cli/issues/45)) ([cce6d69](https://github.com/fancyboi999/goofish-cli/commit/cce6d696fedf535a9e6239f340fa1dc033303d25))

## [0.5.3](https://github.com/fancyboi999/goofish-cli/compare/v0.5.2...v0.5.3) (2026-10-12)


### Documentation

* **readme:** embed native GitHub video player with sound ([101211b](https://github.com/fancyboi999/goofish-cli/commit/101211b6889455307ce9dc7e1e5f3c1db7c67508))
* **readme:** embed native GitHub video player with sound ([a7bdfbd](https://github.com/fancyboi999/goofish-cli/commit/a7bdfbd0dfd8637f95e25e81edbf72e1c0762451))

## [0.5.2](https://github.com/fancyboi999/goofish-cli/compare/v0.5.1...v0.5.2) (2026-10-10)


### Bug Fixes

* **ci:** verify PyPI releases through the install index ([#40](https://github.com/fancyboi999/goofish-cli/issues/40)) ([d9dfc78](https://github.com/fancyboi999/goofish-cli/commit/d9dfc78b630175eb031cdbfc7612689e10ff4611))

## [0.5.1](https://github.com/fancyboi999/goofish-cli/compare/v0.5.0...v0.5.1) (2026-10-10)


### Bug Fixes

* **ci:** automate verified PyPI releases; keep ClawHub manual ([#38](https://github.com/fancyboi999/goofish-cli/issues/38)) ([4349e5e](https://github.com/fancyboi999/goofish-cli/commit/4349e5ef5bbe7693f4eaa1d5bf858936c93aa951))

## [Unreleased]

## [0.5.0] - 2026-10-10

### Changed
- 会话列表默认启用 5 秒 WS 发现，补齐最近消息并按活动时间倒序；
  缺失时间和未知未读数返回 null，列表完整性与最近消息上下文状态分别说明。
- 历史消息保留 CID、消息 ID 和创建时间；支持 limit 限定最近条数及 timeout，
  按服务端消息 ID 去重，缺少 ID 的记录不按正文或时间推断为重复。

### Fixed
- 多图发布仅最终提交计一次商品预算，媒体上传独立计数；已上传收据、已确认类目和地址可复用，失败保留准备信息与提交状态。
- 本机限流和熔断按账号持久化，跨进程事务加锁、原子保存，损坏状态拒绝写入；风控保存失败保留原始错误。
- 搜索从真实页面响应读取语义字段，保留未知标签，区分昵称、地域与原价；无命中时排除推荐卡片，分页响应绑定查询与页码，部分失败在 CLI/MCP 明确报告。
- 商品详情从 itemDO/sellerDO 提取，保留价格和状态 0；类目分数对应选中分类，发布地址使用 selectedPoi。
- 单聊结合 userInfo 与 ownerInfo 及当前账号确认对端，避免买卖家角色对换时
  选到自己；WS 会话的角色信息与消息参加者共同用于身份确认。
- MCP 输出 schema 与统一的 ok/data 或错误对象一致，避免历史工具返回 list
  的声明与适配器实际对象冲突。
- 消息读取在超时、连接失败或分页游标不推进时明确报告失败；列表保留已有
  结果并标注未完成的摘要，取消时清理连接和心跳。

## [0.4.0] - 2026-09-07

### Added
- 搜索支持 `goofish search items --pages N`，跨页按商品 ID 去重；默认仍读取一页，
  `--limit` 控制所有页面的结果总数。返回 `pages_fetched`、`pages_total` 和
  `stopped_reason`，说明实际翻页数量与停止原因。翻页过程中发生错误或遇到登录阻拦时，
  保留已经取得的结果。

### Fixed
- 浏览器导入、JSON 导入、扫码登录和 Cookie 刷新保留 Cookie 的 domain/path，
  防止同名 Cookie 覆盖或注入到错误域名、路径；兼容旧版扁平 Cookie 数据。
- 修复 Cookie 刷新在 `persist=False` 时的异常，并保持内存与持久化记录一致。
- 恢复搜索成功时的结构化返回；仅在首屏没有结果且明确要求登录时重试一次。

## [0.3.0] - 2026-08-19

### Added
- **Claude Skills 套件**（5 个 skill，打包进 wheel）：把 goofish-cli 从"给 Agent 用的
  工具"升级成"给 Agent 的完整经验体"。Agent 在 Claude Code / Cursor 里识别到闲鱼任务
  即加载对应 skill 走 reference 知识库，不再 zero-shot 试错。
  - `goofish-overview`：总入口。介绍定位、账号模型、15 个 MCP 工具速查、风控硬红线，
    dispatch 到其他 4 个专项 skill。
  - `goofish-risk-guard`：知识库型 skill。内置违禁词表、外联词正则、发布红线清单、
    RGV587/x5sec 恢复指引。被 publish-item / reply-buyer 频繁引用。
  - `goofish-publish-item`：发布闭环。类目识别 → 标题 5 段式生成 → 风控扫描 →
    批量传图 → 用户确认 → `item_publish`。强约束"不跳过用户确认"。
  - `goofish-reply-buyer`：消息闭环。`message_watch/list_chats/history/send` 四件套
    + 议价小刀/大刀/屠龙刀三档策略 + 意图 5 分类。不托管发送权。
  - `goofish-shop-diagnosis`：限流诊断。`search_items` 买家视角搜 + `item_view`
    历史对比 → 归因清单给嫌疑排序 + 修复建议。纯读不写。
- **`goofish skills install` 命令**（`commands/skills/install.py`）：把内置 skill
  复制到 `~/.claude/skills/`（或 `--dest` 指定路径）。`--list` 仅列举，`--force`
  覆盖已存在。支持 `uvx --from goofish-cli goofish skills install` 一行装机。
- **`.claude-plugin/marketplace.json`**：Claude Code Plugin Marketplace 分发清单，
  5 个 skill 均登记在 `plugins` 数组，`install.cli` 指向 `goofish skills install`。
- **wheel 打包 skills**：hatch `force-include` 把项目根 `skills/` 装进
  `goofish_cli/_bundled_skills/`，运行时用 `goofish_cli.__file__` 拿包路径定位
  （不依赖 namespace package 的 importlib.resources 行为，避免 py 版本差异坑）。
- **OpenClaw / ClawHub compatible bundle**：用 `.codex-plugin/plugin.json`、`.mcp.json`
  和 5 个内置 skills 组成 Codex-compatible bundle；OpenClaw 2026.6.1+ 可一次安装 MCP
  server 与 skills。默认公开 13 个业务 tools，并排除登录、重置风控、长时间 watch 和
  skills 安装等 4 个需要操作者控制的 tools。
- **`goofish item list`**：通过 `mtop.idle.web.xyh.item.list` 分页列出当前账号的在售和
  已下架商品，提取价格、状态、图片和文本标签；后续修复了图片图标 key 泄漏、重复商品、
  空页继续翻页和异常 `nextPage` 导致的无限循环风险。
- **OpenClaw 包验证**：检查四处版本对齐、MCP tool filter、archive 文件白名单、敏感内容，
  并通过 embedded-agent trajectory 验证实际 bundle 工具目录。

### Changed
- `pyproject.toml` 新增 `[tool.hatch.build.targets.wheel.force-include]` 和
  `[tool.hatch.build.targets.sdist]` 段。wheel 只 force-include `skills/`（运行时
  `goofish skills install` 唯一需要的资源）；sdist 额外带 `.claude-plugin/` 和
  `README / CHANGELOG / LICENSE`，便于从源码分发时拿到完整元数据。
- skills 同时记录 OpenClaw (`goofish__*`) 和 Claude (`mcp__goofish__*`) 的 MCP tool 名。
- MCP Python SDK 约束为 `mcp>=1.2,<2`；2.0 已移除当前 server 使用的
  `mcp.server.fastmcp`，未迁移前禁止 clean install 静默跨主版本。
- `goofish-cli` 在交互终端启动时明确提示它是 MCP stdio server；Typer positional metadata
  只进入 CLI wrapper，pyexecjs 的编码 workaround 也不再全局替换 `subprocess.Popen`。

### Fixed
- 修复闲鱼登录页改版后 `auth login --qr` 必然超时：入口改为 `/login`，按 passport frame
  URL 重新定位跨文档导航后的 iframe，并兼容 QR 从 `<canvas>` 改为 `<img>` 的 DOM。

### Security
- Cookie 文件改为 Fernet 加密存储，使用机器与用户信息派生本地密钥；旧版明文 cookie
  首次读取时自动迁移为密文。
- 新增全仓库敏感标识扫描，阻止真实格式的账号、会话、发送者和消息标识进入提交与
  OpenClaw/ClawHub 发布产物。

## [0.2.4] - 2026-04-22

### Added
- **`auth login --qr` 扫码登录兜底**（`core/qr_login.py`）：v0.2.3 的"快速进入"
  免密登录依赖浏览器免密记忆，换机 / 长期不登 / 清 cookie 后记忆失效就没法用。
  v0.2.4 补上扫码路径——Playwright 开干净 tmp profile goto 首页触发 passport
  iframe（`styleType=vertical` 布局里 QR canvas 首屏就在 DOM 里，无需切 tab），
  用户用手机闲鱼 App 扫码 + 手机确认后，轮询 `context.cookies()` 直到见到完整
  session cookie（`_m_h5_tk / unb / cookie2`）即判成功，抓快照写回
  `~/.goofish-cli/cookies.json`。
  - `--qr-timeout N`（默认 120s）/ `GOOFISH_QR_TIMEOUT=N` 可调；超时抛
    `AuthRequiredError`，提示延长超时重试。
  - 传 `goofish_page(cookies={})` 是关键——不传空 dict 会走 `Session.load` 把
    已有 cookie 灌进去，passport 就优先走"快速进入"跳过 QR，用户看不到扫码界面。
  - 和 v0.2.3 refresh 自动路径分工：refresh=无感续命（SESSION_EXPIRED 时自动
    点"快速进入"），qr_login=显式扫码（需用户拿手机）。不混用，不塞进 refresh
    自动 retry（扫码时间不可控，会违反"无感"语义）。

### Changed
- `auth login` 新增 `--qr` / `--qr-timeout` flag；`--qr` 与 `<source>` /
  `--raw` / `--browser` 互斥，组合使用会直接报错（QR 走独立 Playwright 浏览器，
  同时传其它来源会让用户困惑）。

## [0.2.3] - 2026-04-22

### Added
- **自动点击 passport 弹窗"快速进入"免密登录**（`core/refresh.py::_try_quick_enter`）：
  v0.2.2 的 Playwright goto 首页在系统 Chrome 里抓出的 cookie 指纹不匹配时会弹
  `#alibaba-login-box` 登录框，服务端拒发完整 session cookie 导致后续 mtop 报
  `FAIL_SYS_SESSION_EXPIRED`。v0.2.3 起自动识别弹窗并点"快速进入"走浏览器免密
  记忆登录，无需用户交互完成 session 恢复。刷新后追加访问 `/bought` 触发强鉴权页
  下发完整 `cookie2 / sgcookie / _tb_token_`。
- `goofish_page()` 已经支持的 `cookies=` 注入点被 refresh 复用，调用方 session
  和浏览器上下文的登录态保持一致（承接 v0.2.2 Copilot review 的改造）。

### Changed
- mtop auto-refresh 错误码匹配从"仅 token 层"扩展到**也处理 session 层失效**
  （`FAIL_SYS_SESSION_EXPIRED`）。`_is_token_expired_error` 重命名为
  `_is_recoverable_auth_error`，语义更清晰。`FAIL_SYS_ILLEGAL_ACCESS` 仍不在
  可恢复列表（风控层问题，刷 cookie 救不了）。

## [0.2.2] - 2026-04-22

### Added
- **`_m_h5_tk` 自动刷新机制**（`core/refresh.py`）：mtop 调用遇
  `FAIL_SYS_TOKEN_EXOIRED` / `FAIL_SYS_TOKEN_EMPTY` / `令牌过期` 时，自动用
  Playwright `goto` 一次 `https://www.goofish.com` 触发服务端 `Set-Cookie` 续 token，
  合并回 session 后重试一次原请求。开关：`GOOFISH_AUTO_REFRESH_TOKEN=0` 关闭（CI 或
  想自定义刷新策略时）。
  - **只处理 token 层失效**：`FAIL_SYS_SESSION_EXPIRED` / `FAIL_SYS_ILLEGAL_ACCESS` 不触发
    自动刷新（意味着 `unb` / `cookie2` 也失效了，刷 `_m_h5_tk` 救不了，仍按原 AuthRequiredError 抛）。
  - **避免跨 domain 同名 cookie 并存**：Playwright 写回的新 cookie 和 `browser_cookie3`
    导入的旧 cookie 有不同 domain，`requests.CookieJar` 允许两者并存，但后续
    `cookies.get(name)` 会抛 `CookieConflictError`。刷新时先 `clear(domain, path, name)`
    掉所有同名旧条目再 `update(fresh)`。
  - 刷新成功后自动写回 `~/.goofish-cli/cookies.json`，下次启动不用再刷。

### Changed
- mtop `call()` 新增 `_auto_refresh` 参数（默认 True），递归重试时置 False 避免死循环。

## [0.2.1] - 2026-04-22

### Changed
- MCP script entry 新增 `goofish-cli`（与 package 名一致），`uvx goofish-cli` 即可直接拉起
  MCP server。Claude Code 等 AI Agent 的 MCP 配置应使用这个入口。`goofish-mcp` 作为
  次级入口保留，但只在本包已装到某 env 时可用（`pip install goofish-cli` /
  `uv tool install goofish-cli` / `uvx --from goofish-cli goofish-mcp`）——单写
  `uvx goofish-mcp` 仍会因 PyPI 无同名包解析失败。
- `goofish_cli.__version__` 改为从 `importlib.metadata` 动态读取 package 版本，避免和
  `pyproject.toml` 的 `version` 字段 drift（之前硬编码在 `__init__.py` 里，0.2.0 忘了同步）。

## [0.2.0] - 2026-04-22

### Added
- **浏览器自动化子系统**（`core/browser.py`）：基于 Playwright + 系统 Chrome（`channel="chrome"`）
  每次调用独立 tmp profile（`~/.goofish-cli/profiles/chrome-<tmp>/`），退出清理——
  避开 Chrome `SingletonLock` 并发冲突。自动从 `Session.load()` 注入登录态。
  默认 **headful**（headless 会被闲鱼识别为"非法访问"），CI 可 `GOOFISH_HEADLESS=1` 切回。
- `goofish search items <query>` [`--limit N`]：浏览器路径搜索商品。对标 OpenCLI
  `xianyu/search.js`，打开搜索页 → 自动滚动触发懒加载 → 从 DOM 提卡片。返回
  `rank / item_id / title / price / condition / brand / location / badge / url`。
- `goofish item view <item_id>`：浏览器视角看商品详情。在商品页上下文里调
  `window.lib.mtop.request('mtop.taobao.idle.pc.detail')`，从 `itemDO/sellerDO/itemLabelExtList`
  抽 20+ 字段（description / want_count / browse_count / 成色 / 品牌 / seller_score /
  reply_ratio_24h / image_urls 等）。和现有 `item get`（CLI 直签，字段浅）并存。
- `goofish message list-chats`：拉取会话列表（对应网页左栏），返回 `session_id`、对方昵称、
  未读数、最后一条消息摘要、`sessionType`（1=真人 / 3=系统 / 6=互动 / 23=官方通知）。
  AI Agent 可基于 `sessionType=1 and unread>0` 一键过滤"待回复真人会话"。
- 接口：`mtop.taobao.idlemessage.pc.session.sync` v3.0，入参 `fetchNum`。
- `list-chats --watch-secs N`：在 baseline 之上连 WS 收 N 秒 `ackDiff(pts=0)` 的历史推送，
  补 h5 `session.sync` 漏掉的 cid（网页左栏 50 条也靠 ACCS 累积，单次 HTTP 拿不到）。每条
  record 带 `source` 字段（`baseline` / `watch`）。watch 记录只有 cid / session_type /
  item_id / ts，要正文要自己调 `message history <cid>`。

### Changed
- MCP handler 用 `asyncio.to_thread` 包装同步命令调用，避免 `asyncio.run()` 在已有事件
  循环里抛 `RuntimeError` —— `search items` / `item view` / `list-chats --watch-secs` 现在
  可以通过 MCP 正常调用。

## [0.1.0] - 2026-04-21

### Added
- 初始发布。12 个命令覆盖闲鱼核心运营链路：
  - `auth`：login / status / reset-guard
  - `item`：get / publish / delete
  - `media upload`、`category recommend`、`location default`
  - `message`：watch / history / send（WebSocket IM）
- `message watch` 三类事件分类输出（JSONL）：
  - `event=message`：收到消息正文
  - `event=read`：对方已读回执（带 msg_ids）
  - `event=new_msg`：轻量新消息通知（无正文，需 history 拉取）
- WebSocket 自动重连 + 指数退避
- 全局速率限制（令牌桶 1 写/分钟）+ RGV587 熔断器
- MCP server：`goofish-mcp` 同一命令集自动暴露给 Claude Code / Cursor / Codex
- 统一输出契约 `--format json/yaml/table/md/csv`
- 29 个单测

### Notes
- 本版本需要用户手动从浏览器导入 cookie（含 `unb` / `_m_h5_tk` / `x5sec`）
- 遇到 `RGV587_ERROR` 风控时，需在浏览器完成滑块验证并**重新导出**带 `x5sec` 的 cookie

[Unreleased]: https://github.com/fancyboi999/goofish-cli/compare/v0.5.0...HEAD
[0.5.0]: https://github.com/fancyboi999/goofish-cli/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/fancyboi999/goofish-cli/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/fancyboi999/goofish-cli/compare/v0.2.4...v0.3.0
[0.2.4]: https://github.com/fancyboi999/goofish-cli/compare/v0.2.3...v0.2.4
[0.2.3]: https://github.com/fancyboi999/goofish-cli/compare/v0.2.2...v0.2.3
[0.2.2]: https://github.com/fancyboi999/goofish-cli/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/fancyboi999/goofish-cli/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/fancyboi999/goofish-cli/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/fancyboi999/goofish-cli/releases/tag/v0.1.0
