# 部署与 B6 验收

在项目根目录运行 Compose 命令。香港 Linux 服务器需要 Docker Engine 和 Docker Compose 2.24.4 或以上版本。HTTPS 配置使用 Compose 的端口覆盖语法。MinIO 从固定的社区源码发布版构建，首次构建需要访问 Docker 镜像仓库和 Go 模块源。

## 本地运行

1. 将根目录 .env.example 复制为 .env，按注释设置各项密码。MySQL 应用密码可用 `openssl rand -hex 24` 生成。初次初始化需要管理员密码。
2. 如需首页，在 frontend 目录运行 `npm ci` 和 `npm run build`。初次未构建前端时，可以从 Nginx 访问 API 文档。
3. 运行以下命令。初次启动将迁移数据库、初始化管理员和分类、创建私有图片桶。

~~~sh
docker compose config --quiet
docker compose up -d --build
docker compose ps -a
docker compose logs init
curl -fsS http://localhost:8080/api/v1/health
~~~

浏览器打开 `http://localhost:8080`，API 文档在 `http://localhost:8080/api/v1/docs`。实际访问地址须与 `PUBLIC_ORIGIN` 一致。向本地 Vite 联调时，根目录 .env 用 `PUBLIC_ORIGIN=http://localhost:5173`，前端 .env 或 .env.local 设 `API_PROXY_TARGET=http://localhost:8080`，后端仍由 Nginx 转发。切换回构建版页面时需恢复 `PUBLIC_ORIGIN=http://localhost:8080` 并重建后端服务容器。

## 香港 Linux 服务器

1. 准备项目目录、指向服务器的域名和有效 HTTPS 证书。将证书链和私钥分别放到 `TLS_DIR/fullchain.pem` 和 `TLS_DIR/privkey.pem`。证书目录只读挂载。
2. 设置根目录 .env 的 `PUBLIC_HOST=实际域名`、`PUBLIC_ORIGIN=https://实际域名`、`COOKIE_SECURE=true` 和 `AMAP_SECURITY_CODE=高德安全密钥`，使用独立的应用、MySQL、MinIO 与管理员凭证。服务器防火墙放行 80 和 443。
3. 在前端 .env.production.local 中配置 `VITE_AMAP_KEY=高德 Web Key` 及 `VITE_AMAP_SERVICE_HOST=/amap/_AMapService`，在高德控制台将 Web Key 绑定实际访问域名。高德安全密钥在服务端 Nginx 配置中使用。然后在 frontend 目录运行 `npm ci` 和 `npm run build`。
4. 在项目根目录执行以下命令，再换用手机蜂窝网络和电脑外部网络验收。

~~~sh
docker compose -f compose.yaml -f compose.https.yaml config --quiet
docker compose -f compose.yaml -f compose.https.yaml up -d --build
docker compose -f compose.yaml -f compose.https.yaml ps -a
docker compose -f compose.yaml -f compose.https.yaml exec nginx nginx -t
~~~

HTTP 请求重定向到配置的 HTTPS 域名，Nginx 转发 `/api/` 和 `/amap/_AMapService/`，并为 Vue 页面刷新提供路由回退。高德样式请求走 `webapi.amap.com`，Web 服务请求走 `restapi.amap.com`。外网只暴露 Nginx 的入口端口。MySQL、Redis、MinIO API 与控制台使用项目内部容器网络。证书续签后执行 Nginx 测试并重载。

~~~sh
docker compose -f compose.yaml -f compose.https.yaml exec nginx nginx -t
docker compose -f compose.yaml -f compose.https.yaml exec nginx nginx -s reload
~~~

导入人工确认的门店时，将确认 CSV 放在项目目录，并用 `docker compose cp` 复制到运行中的 `backend:/tmp/`。再按数据导入说明运行 `docker compose exec backend python -m scripts.import_shops`，显式传入容器内 CSV 路径和核实后的正门坐标。公网部署时给 Compose 命令加相同的 `-f` 参数。

## 后端验收和日志

| 验收环节 | 操作及应记录的证据 |
| --- | --- |
| 接口、权限与一致性 | 记录访客发评、普通账号调用后台、修改他人点评的拒绝结果。记录两次并发提交、过期版本、主动删后重发和违规下架后重发的状态码及最终记录。 |
| 图片及评分 | 发布带图片的 5 星点评和另一用户的 3 星点评。管理员下架 5 星点评后，记录图片接口 404、点评数从 2 变 1 和评分从 4.0 变 3.0。 |
| Redis 降级 | `docker compose stop redis` 后查店、读点评并提交新点评，记录结果。验收结束后运行 `docker compose start redis`。公网部署时给 Compose 命令加相同的 `-f` 参数。 |
| 数据持久化 | 记录一条店铺、点评和图片的 ID 及访问结果。重启 MySQL 和 MinIO 后再次读取相同记录，可对比图片哈希。MySQL 和 MinIO 使用各自的数据卷。`docker compose down` 会保留卷，添加 `-v` 会删除卷。 |
| 故障排查 | 查看 `docker compose ps -a`、`docker compose logs init` 及 `docker compose logs --tail 100 backend nginx mysql minio`，结合健康检查定位失败服务。 |

保留 MySQL 逻辑备份和 MinIO 数据备份，恢复时使用同一时点的数据。证书、.env 和独立备份文件由服务器运维环境保管。

## 独立性能数据集及测量

在测试服务器或同一服务器的独立 Compose 项目中运行。复制一份独立配置，例如 `.env.loadtest`，将 `MYSQL_DATABASE` 改为以 `_loadtest` 结尾的名称，并设置不同的凭证。通过 SSH 转发本地回环端口测试时，将远端配置的 `HTTP_PORT` 和 `PUBLIC_ORIGIN` 分别设为 8081 和 `http://localhost:8081`，本地转发使用同一个端口。公网性能指标需使用独立测试域名和 HTTPS，记录实际客户端网络。

~~~sh
docker compose --env-file .env.loadtest -p campus-loadtest up -d --build
docker compose --env-file .env.loadtest -p campus-loadtest exec backend python -m scripts.seed_load_data
~~~

脚本要求空的店铺和点评表，生成 100 家合成门店、10 个账号和 1,000 条标为演示的点评，输出可用门店 ID 及搜索词。将命令中的 `--shop-id` 替换为输出值，在测试客户端执行。

~~~sh
python backend/tests/load_probe.py --base-url http://localhost:8081 \
  --shop-id 1 --network "填写客户端位置和网络" --requests 100 --concurrency 10
~~~

脚本分别对列表、关键词搜索和单店详情采样，用最近秩计算成功请求的 P95，并报告失败数及类型。每条接口均要求 P95 小于 3 秒且无请求失败。记录服务器配置、测试时间、环境、数据量，以及地图和图片的独立测量结果。

### 本地实测

2026 年 12 月 27 日，在 Windows 11（Core i7-13620H，约 32 GB 内存）通过本机回环 HTTP 直连单进程 Uvicorn，使用 Python 3.13.3、MySQL 8.0.44 和 Redis 8.12.2。MySQL 独立库中有 100 家测试店铺、1,000 条测试点评，每轮每个接口发出 100 次请求，最多 10 并发。

| 接口 | 11:27 UTC 初测 P95 | 11:29 UTC 独立缓存首次 P95 | 11:29 UTC 独立缓存复测 P95 | 每轮失败数 |
| --- | ---: | ---: | ---: | ---: |
| 列表 | 1,383.764 ms | 3,204.644 ms | 660.261 ms | 0 |
| 关键词搜索 | 395.865 ms | 762.449 ms | 332.007 ms | 0 |
| 店铺详情 | 398.688 ms | 346.660 ms | 372.861 ms | 0 |

独立缓存首次测量的列表 P95 超过 3 秒，紧接的复测通过。香港服务器经 Nginx 和 HTTPS 的外网性能、地图和图片加载、Docker 重启后持久化仍需在部署后实测。

同日，本地隔离的 MySQL 8.0.44、Redis 和 MinIO 环境通过 7 项后端集成测试。另行发布带 PNG 的点评后重启 MySQL 与 MinIO，再次读取同一家店铺、同一条点评及原图片，三个接口均返回 200，店铺和点评 ID 以及图片 SHA-256 与重启前一致。

### 部署配置校验

Docker Compose 2.39.4 的 `config --quiet` 已通过本地 HTTP 和公网 HTTPS 两套配置。Nginx 1.28.3 已使用测试证书校验两套模板语法。香港服务器上的容器启动、证书域名、高德配置和公网访问待现场验证。

## 参考配置

- [Docker Compose · 控制启动顺序](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Compose · 合并配置文件](https://docs.docker.com/reference/compose-file/merge/)
- [高德 JavaScript API 2.0 · 安全密钥使用](https://lbs.amap.com/api/javascript-api-v2/guide/abc/jscode)
- [MinIO · RELEASE.2025-10-15T17-29-55Z](https://github.com/minio/minio/releases/tag/RELEASE.2025-10-15T17-29-55Z)
