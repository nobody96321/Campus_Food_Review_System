# A 前端接口交接

以下格式已对照当前 FastAPI 源码。运行环境与公网行为由联合验收确认。以下路径均在同源 /api/v1 下。

## 响应约定

| 资源 | 预期字段 |
| --- | --- |
| 分类 | GET /categories 直接返回 [{ id, name }]。 |
| 分页 | { items, total, page, page_size }。页码从 1 开始。 |
| 店铺 | { id, name, category_id, category: { id, name }, address, business_hours, lng, lat, avg_rating, review_count, status }。lng 与 lat 同时为空或同时有值，使用 GCJ-02。坐标和评分可返回数字或十进制字符串。无评分时 avg_rating 为 null。status 用于后台。 |
| 点评 | { id, author: { username }, rating, content, status, version, published_at, is_demo, images: [{ id }] }。时间为带时区的 ISO 8601，后台可额外返回 author.id 及 moderation_reason。 |
| 错误 | HTTP 状态码及 { code, message }。前端同时识别 FastAPI 的 detail 包装。 |

ID 在同一环境保持稳定。若业务 ID 超过 JavaScript 安全整数范围，由 API 输出十进制字符串。

## 请求与写入

| 用途 | 调用方式 |
| --- | --- |
| 账号 | POST /auth/register JSON 包含 username、password、password_confirmation。POST /auth/login 接收 username、password，设置会话 Cookie 并返回 { id, username, role }。POST /auth/logout 返回 204。 |
| 会话恢复 | 前端刷新时调用 GET /auth/me。已登录返回 { id, username, role }，访客或过期返回 401。此接口已在 FastAPI 路由中定义。 |
| 查店 | GET /shops 使用 q、category_id、view。view=list 带 page、page_size，view=map 返回所有有坐标的匹配店铺，total 为标记数量。GET /shops/{id} 获取详情。 |
| 查询点评 | GET /shops/{id}/reviews 带 page、page_size。除了分页字段，FastAPI 返回 my_review（当前用户在该店的公开点评或 null）及 can_review（普通账号此刻能否发布），以便在跨页及下架时正确呈现表单。 |
| 发布与编辑 | POST /shops/{id}/reviews、PATCH /reviews/{id} 均使用 multipart。rating、content 各一项，新增图片以同名 files 逐个附加。编辑额外发送 version，保留的图片以同名 retained_image_ids 逐个附加。未发送保留字段表示移除所有原图。 |
| 删除与公开图片 | DELETE /reviews/{id}?version=当前版本 返回 204。GET /review-images/{id} 返回图片内容，所属点评或店铺不公开时返回 404。 |
| 管理店铺 | GET /admin/shops 支持 q、category_id、status、page、page_size。POST /admin/shops 或 PATCH /admin/shops/{id} 用 JSON 写入 name、category_id、address、business_hours、lng、lat、status。status 为 draft、published 或 hidden。 |
| 管理点评 | GET /admin/shops/{id}/reviews 支持 status、page、page_size。PATCH /admin/reviews/{id}/moderation 用 JSON 传 version、reason。 |

正式 API 需要使用 HTTP 状态 401、403、404、409 区分会话失效、越权、资源不可用和业务冲突。建议沿用模拟接口中已约定的 REVIEW_BLOCKED（被下架后无法重评）、REVIEW_EXISTS（已存在）和 VERSION_CONFLICT（记录版本变更）。前端写操作成功后重新查询最新详情、点评与评分。

## 联调前确认

- 对照实际 FastAPI OpenAPI，确认会话恢复接口、分页与字段名称、编辑时保留图片数组的接收方式。
- 确认公开点评个性化字段不会混用不同用户的缓存，已下架图片不可继续从公共缓存读取。
- 确认代理允许一次上传 3 张 5 MB 图片并保留 Cookie 和可信来源的校验所需信息。
- 确认校门坐标、门店候选及正式访问域名，再用申请到的高德 Key 和服务端密钥代理验收。
