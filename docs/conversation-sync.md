# 会话同步契约

CLI 与 MCP 消费同一注册函数。MCP 适配器返回 `{ok, data}` 或 `{ok, error_type, message}`，输出 schema 声明该包裹对象，业务函数内部返回 list 时也遵守同一契约。`message list-chats` 以 HTTP 会话摘要作为基线，默认收集 5 秒 WS 会话发现，再用一个连接逐个读取真人和未分类会话的最近消息页。已分类系统频道保留其服务端摘要，不调用真人历史接口。

## 身份与活动

- `session_id` 和历史中的 `cid` 去除 `@goofish` 后缀，作为合并与去重标识。
- 最近活动取历史消息的 `createAt`，保留为毫秒时间 `created_at` / `ts`。会话创建时间不能替代最近消息时间；未知时间为 `null`，排在已知时间之后。
- HTTP 单聊同时检查 userInfo 与 ownerInfo，排除当前账号，只有一个候选时选为对端；不能假定 userInfo 永远是对方。
- WS 会话角色须包含当前账号，且只有一个非当前账号成员，才能据此确定对端。同时核对 HTTP 的对端字段；角色与 HTTP 候选冲突时不赋值。缺少两路身份时再使用消息发送者/接收者，仍有多个候选时不赋值。
- 商品的 `itemSellerId`、`squadName` 和消息正文不能当作可靠对端昵称。消息中的发送者标签只用于对应的发送者，不能把自己的昵称赋给对端。
- 同一 CID 合并 HTTP 与 WS 信息，最近消息 ID 和预览来自新读取的消息页，按最近活动倒序输出。

## 有界读取与结果状态

`message history <cid> --limit N` 只读取最近 N 条，按时间正序返回；`limit=0` 完整翻页。输出保留消息 ID、CID 和时间，跨页以消息 ID 去重。游标不推进、响应结构无效或服务端拒绝均报错，不作为空历史成功返回。

摘要读取复用一个已鉴权和就绪的 WS 连接，每次请求按 mid 匹配响应，只有一个接收者。最多 3 个请求同时在途：实测 8 个会触发服务端 `code=400` 限流。被 400 拒绝的会话退避 1 秒后逐个重试一次，再被拒绝就停止重试并保留失败状态。超时取消会关闭连接并等待心跳任务退出。历史整体 WS 阶段和列表摘要阶段各受 `--timeout` 约束；HTTP 请求另有基础客户端超时，WS 发现受 `watch_secs + 15` 秒约束。未指定 `watch_secs` 时最多监听 5 秒，listNewest 已应答且 1 秒内没有新帧就提前结束；显式指定时监听满时长。

列表保留成功的摘要，逐会话暴露读取失败：

| 字段 | 含义 |
|---|---|
| `metadata_status` | `current` 最近消息已读取；`partial` 身份、时间或正文未齐；`empty` 当前历史为空；`stale` 摘要读取失败；`http` / `system` 系统摘要 |
| `metadata_missing` | 未能确定的字段，不以默认零值伪装 |
| `metadata_errors` | 摘要或发现阶段的失败及对应会话 |
| `metadata_complete` | 本次真人和未分类会话的最近消息与对端上下文是否完整；不包含未读计数或历史枚举完整性 |
| `unknown_activity_count` | 没有可确认活动时间的条目数 |
| `has_more_scope` | `http`，has_more 仅对应 HTTP 分页 |
| `enumeration_complete` | false；HTTP 和短时 WS 发现不保证覆盖全部历史会话 |

`--watch-secs 0` 显式关闭 WS 发现，不保证 HTTP 未返回的会话能被列出。WS 新发现会话的 unread 仍可能为 null；即使最近消息与对端上下文完整，也不能据此推导未读数。模型调用方应依据字段状态决定是否继续，而非仅依据退出码判断上下文完整。

`message_list_chats(fast=true)` / `message list-chats --fast` 跳过逐会话历史查询，保留 HTTP 和短时 WS 发现；`watch_secs=0` 可进一步关闭 WS。`exclude_system=true` / `--exclude-system` 仅过滤已有分类规则识别的非 0/1 类型，未知类型保留，并返回排除数量。列表返回可用的 `item_id`、独立的 `owner_user_id` / `ext_user_id`；这些字段不能证明买卖角色，`role` 保持 `unknown`。

## 维护与验证

消息页读取与解析集中在 `core/message_history.py`；连接、握手、ACK 和会话发现由 `core/ws.py` 提供。列表层只承担会话合并、身份选择、摘要构建与排序，不实现另一套协议接收循环。

修改后按 CONTRIBUTING.md 运行现有检查，并使用同一真实会话验证 CLI 默认列表、最近/完整历史和 MCP stdio 调用。对照原始 createAt、消息 ID、正文及当前账号身份；同一会话不得重复，系统会话不能误当真人，缺失或超时须明确暴露。可在隔离副本禁用 WS、摘要补齐或排序，验证各步骤对真实结果的独立贡献。
