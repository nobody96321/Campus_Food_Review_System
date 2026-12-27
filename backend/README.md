# 成员 B 后端交付

后端为 FastAPI，业务数据及图片引用保存在 MySQL，Redis 缓存热门店铺候选 ID，点评图片保存在 MinIO 私有桶。接口统一挂在 /api/v1。部署、HTTPS、高德代理和性能记录见 [部署说明](../deploy/README.md)，门店候选和导入流程见 [门店核对说明](data/README.md)。

| 任务 | 实现位置 |
| --- | --- |
| B1 数据库与初始化 | app/models、migrations、scripts/initialize.py、scripts/import_shops.py |
| B2 账号与权限 | app/api/auth.py、app/auth.py、app/security.py |
| B3 店铺查询和缓存 | app/api/shops.py、app/services/shops.py、app/services/cache.py |
| B4 点评与评分 | app/api/reviews.py、app/services/reviews.py |
| B5 图片和管理接口 | app/services/media.py、app/api/admin.py |
| B6 部署和测试 | 根目录 compose.yaml、compose.https.yaml、deploy/、backend/tests/ |

## 联调约定

所有路径相对于 /api/v1，浏览器以同源请求访问。登录写入 `campus_session` Cookie，生产环境使用 HttpOnly、Secure、SameSite=Lax。写操作须带与 PUBLIC_ORIGIN 完全一致的 Origin。查询店铺详情、点评列表和图片可以匿名访问。登录信息通过 GET /auth/me 恢复，过期或清除会话后该接口返回 401。公开注册的密码长度为 8～128 个字符。

| 方法与路径 | 调用及返回 |
| --- | --- |
| POST /auth/register | JSON 包含 username、password、password_confirmation。201 返回 id 和 username。 |
| POST /auth/login | JSON 包含 username、password。200 返回 id、username、role。 |
| GET /auth/me、POST /auth/logout | 会话返回 id、username、role。退出返回 204。 |
| GET /categories | 返回由 id、name 对象组成的数组。 |
| GET /shops | 支持 q、category_id、view。列表使用 page、page_size，返回 items、total、page、page_size。地图返回全部符合条件且有坐标的门店，total 是标记数，matched_total 包含无坐标的匹配门店。 |
| GET /shops/{id} | 返回店铺字段 id、name、category_id、category、address、business_hours、lng、lat、avg_rating 和 review_count。坐标使用 GCJ-02，无公开点评时 avg_rating 为 null。 |
| GET /shops/{id}/reviews | 分页返回公开点评。公开 author 含 username，发布及更新时间为 UTC。my_review 是当前用户的公开点评或 null，can_review 表示当前普通账户能否新发。 |
| POST /shops/{id}/reviews | multipart 提交 rating、content，重复 files 字段可上传多张。201 返回 review、avg_rating、review_count。 |
| PATCH /reviews/{id} | multipart 提交 version、rating、content，可重复传 retained_image_ids 及 files。省略 retained_image_ids 会移除全部原图。200 返回新版本和最新评分统计。 |
| DELETE /reviews/{id}?version=当前版本 | 204。主动删除后，同一账户可以重新发布。 |
| GET /review-images/{id} | 返回 JPG 或 PNG。店铺或点评下架后返回 404。公开图片禁止缓存。 |
| GET /admin/shops | 支持 q、category_id、status、page、page_size。返回分页及店铺 status。 |
| POST /admin/shops、PATCH /admin/shops/{id} | JSON 支持 name、category_id、address、business_hours、lng、lat、status。创建返回 201，修改返回 200。 |
| GET /admin/shops/{id}/reviews | 可按 status、page、page_size 查询。后台点评可读取状态、下架原因、处理人和时间。 |
| PATCH /admin/reviews/{id}/moderation | JSON 传 version、reason，返回 review、avg_rating、review_count。该作者此后无法在该店重新发评。 |

图片以实际解码格式为准，每条最多 3 张，每张最多 5 MiB、2,500 万像素。普通用户只能编辑或删除本人点评。错误结构为 `{"code":"VERSION_CONFLICT","message":"点评已发生变化，请重新读取后再操作。"}`，常见状态为 401 未登录、403 越权或来源校验失败、404 资源不可用、409 状态冲突、422 输入无效。

以下示例使用本地 Compose 默认入口，HTTP 模式需要 COOKIE_SECURE=false。真实凭证来自本地配置或临时输入。

~~~http
POST /api/v1/auth/login HTTP/1.1
Host: localhost:8080
Origin: http://localhost:8080
Content-Type: application/json

{"username":"普通账号","password":"该账号的登录密码"}
~~~

~~~sh
curl -b cookies.txt -H 'Origin: http://localhost:8080' \
  -F 'rating=5' -F 'content=午餐出餐快' -F 'files=@review.jpg' \
  http://localhost:8080/api/v1/shops/1/reviews
~~~

## 测试复现

从 backend 目录运行。首次运行前，按部署说明准备独立 MySQL 数据库、Redis 和 MinIO，把 DATABASE_URL 指向以 campus_test 开头的测试库，并将 MINIO_BUCKET 配为测试专用桶。设定 ADMIN_PASSWORD、JWT_SECRET、MINIO_ACCESS_KEY、MINIO_SECRET_KEY 等环境变量后执行：

~~~sh
python -m pip install -r requirements-dev.txt
python -m alembic upgrade head
python -m app.bootstrap
CAMPUS_RUN_INTEGRATION=1 CAMPUS_TEST_MINIO=1 python -m pytest -q tests/test_integration.py
~~~

验收覆盖注册与退出、筛选和地图、店铺上下架、点评归属、版本冲突、并发发布、主动删除后重发、私有图存取和更换、违规下架、评分回算、图片存储写入失败回滚及 Redis 不可达时回源。地图展示和浏览器兼容性由前后端在公网环境联合走查。
