# 商品属性与编辑

`item publish` / `item update` 及对应 MCP 工具的属性、预览和标题规则。

## 属性

- `category_recommend` 返回 `properties`（属性 ID/名称、候选值及可用时的 required）。推荐值不会自动选中。可将完整的 MCP 成功结果 `{"ok": true, "data": ...}` 或其中的 `data` 序列化为 JSON 字符串，传给发布的 `category_json` 或更新的 `attributes_json`。实际更新以在线 editDetail 类目为准，类目或频道 ID 不匹配时会在上传和提交前报错。
- `item_publish` / `item_update` 接受可选 `attr` 字符串数组，如 `["品牌=雅浚"]` 或 `["1:2"]`。CLI 使用重复的 `--attr '品牌=雅浚'` / `--attr '1:2'`。每个属性只选一个值；未知或歧义名称会报错。名称和数字 ID 都必须从候选目录或已有标签解析出属性名、值名；无法解析时直接报错，不发送只有 ID 的标签。
- 发布通过 `category_json` 的 `properties` 或原始推荐卡片解析名称。更新默认从 editDetail 标签的 `properties` 字符串解析已有值；新值无法解析时，请将 `goofish category recommend` 的输出作为 JSON 字符串传入 `attributes_json` / `--attributes-json`。更新按属性 ID 覆盖，保留其他标签及原有扩展字段；`clear_attrs=true` / `--clear-attrs` 清空旧属性后应用新选择，保留 `-10000` 分类标签。发布传入属性时会先加入分类标签；未传属性仍发送空数组。

## 离线预览

- 两个命令支持 `dry_run=true` / `--dry-run`，不加载登录态、不发请求、不上传。发布显示拟提交标签；更新显示标签合并项，没有提供含 `itemLabelExtList` 的详情快照时 `labels_complete=false`，最终保留项在真实执行时读取。离线名称和 ID 解析都需要提供上述 JSON 数据；清空属性的预览若缺少详情快照，也不能显示最终保留的分类标签。

## 标题与图片

- 发布和更新的标题最多 30 个字符（中英文都按 1 个计），且不能含 emoji。实测平台会把超过 30 个字符的标题静默截断，含 emoji 的标题会被拒绝，因此本地提前报错。JPEG 上传在安装 Pillow 时自动纠正 EXIF 方向（`pip install "goofish-cli[images]"`）；未安装时原样上传，并记录 debug 日志。

## 平台数据形状

提交的 `itemLabelExtList` 每项包含 `channelCateId`、`isUserClick`、`labelType`、`from`、`text` 和
`properties="pid##属性名:vid##值名"`。更新原样保留未修改的标签，更换属性值时移除旧值的 `labelId`。
