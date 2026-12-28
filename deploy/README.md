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
3. 在前端 .env.production.local 中配置 `VITE_AMAP_KEY=高德 Web Key` 及 `VITE_AMAP_SERVICE_HOST=/_AMapService`，在高德控制台将 Web Key 绑定实际访问域名。高德安全密钥在服务端 Nginx 配置中使用。然后在 frontend 目录运行 `npm ci` 和 `npm run build`。从旧版升级时请同时更新 Nginx 配置并重新构建前端。
4. 在项目根目录执行以下命令，再换用手机蜂窝网络和电脑外部网络验收。

~~~sh
docker compose -f compose.yaml -f compose.https.yaml config --quiet
docker compose -f compose.yaml -f compose.https.yaml up -d --build
docker compose -f compose.yaml -f compose.https.yaml ps -a
docker compose -f compose.yaml -f compose.https.yaml exec nginx nginx -t
~~~

HTTP 请求重定向到配置的 HTTPS 域名，Nginx 转发 `/api/` 和 `/_AMapService/`，并为 Vue 页面刷新提供路由回退。旧代理路径 `/amap/_AMapService/` 在 Nginx 内部转发到一级路径。高德样式请求走 `webapi.amap.com`，Web 服务请求走 `restapi.amap.com`。外网只暴露 Nginx 的入口端口。MySQL、Redis、MinIO API 与控制台使用项目内部容器网络。证书续签后执行 Nginx 测试并重载。

~~~sh
docker compose -f compose.yaml -f compose.https.yaml exec nginx nginx -t
docker compose -f compose.yaml -f compose.https.yaml exec nginx nginx -s reload
~~~

导入人工确认的门店时，将确认 CSV 放在项目目录，并用 `docker compose cp` 复制到运行中的 `backend:/tmp/`。再按数据导入说明运行 `docker compose exec backend python -m scripts.import_shops`，显式传入容器内 CSV 路径和核实后的正门坐标。公网部署时给 Compose 命令加相同的 `-f` 参数。

采用 Certbot webroot 续签时，将 `ACME_WEBROOT` 设为签发时 `-w` 所用目录。HTTP 和 HTTPS 直接提供 `/.well-known/acme-challenge/`，其余 HTTP 路径跳转到 HTTPS。续签钩子将证书链和私钥安装到 `TLS_DIR`，再校验并重载 Nginx。使用 `certbot renew --dry-run` 核对验证路径。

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

独立缓存首次测量的列表 P95 超过 3 秒，紧接的复测通过。香港服务器实测记录如下。

同日，本地隔离的 MySQL 8.0.44、Redis 和 MinIO 环境通过 7 项后端集成测试。另行发布带 PNG 的点评后重启 MySQL 与 MinIO，再次读取同一家店铺、同一条点评及原图片，三个接口均返回 200，店铺和点评 ID 以及图片 SHA-256 与重启前一致。

### 部署配置校验

Docker Compose 2.39.4 的 `config --quiet` 已通过本地 HTTP 和公网 HTTPS 两套配置。Nginx 1.28.3 已使用测试证书校验两套模板语法。

### 香港服务器实测

2026 年 12 月 27 日，香港 Ubuntu 24.04.1 服务器使用 Docker Engine 29.10.2 和 Docker Compose 5.8.1 部署于 `/opt/campus-food-review`。服务器直连镜像仓库多次超时。MySQL 8.4、Redis 7.4 Alpine 与 Nginx 1.28 Alpine 通过 Google 官方 Docker Hub 缓存下载 Linux amd64 归档，逐项核对 SHA-256 后上传，并在服务器用 `docker load` 导入。FastAPI 与 MinIO 镜像已在服务器构建。切换前导出 MySQL 逻辑备份，导入后核对迁移版本、六个分类、管理员账号及业务表行数，并保留原备份。五个运行服务均由 Compose 管理，初始化容器正常退出。

| 项目 | 实测结果 |
| --- | --- |
| HTTPS | `janzenn.win` 源站及一个 Cloudflare 公网节点的首页、登录页、健康检查和分类接口返回 200。客户端访问另一个节点时出现超时。 |
| 证书 | Let’s Encrypt 源站证书有效至 2027 年 3 月 27 日。Nginx 证书重载及 ACME 验证路径已核对，续期演练因服务器未能解析 ACME 测试端点失败。 |
| 业务流程 | 隔离库验证 Secure 和 HttpOnly Cookie、普通账号后台拒绝、图文发布、重复提交拒绝、公开图读取、违规下架后图片 404 及禁止重发。点评下架前后统计从 4.0 分、2 条变为 3.0 分、1 条。 |
| 演示数据 | 正式库待导入人工确认门店。性能及功能测试使用独立数据库和独立图片桶。 |

香港服务器的 Docker 内网 HTTP 压测使用 100 家门店、1,000 条合成点评。每接口 100 次、10 并发。公网通过 Cloudflare 的同规模测试受客户端链路超时影响。独立压测入口已撤除。

| 接口 | Docker 内网 P95 | Docker 内网失败数 | Cloudflare 公网失败数 |
| --- | ---: | ---: | ---: |
| 列表 | 919.694 ms | 0 | 98 |
| 关键词搜索 | 202.905 ms | 0 | 100 |
| 店铺详情 | 331.940 ms | 0 | 100 |

公网性能验收待复测。云端容器重启后的持久化、高德真实地图加载和手机端走查待联合验收。

## 参考配置

- [Docker Compose · 控制启动顺序](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Compose · 合并配置文件](https://docs.docker.com/reference/compose-file/merge/)
- [高德 JavaScript API 2.0 · 安全密钥使用](https://lbs.amap.com/api/javascript-api-v2/guide/abc/jscode)
- [MinIO · RELEASE.2025-10-15T17-29-55Z](https://github.com/minio/minio/releases/tag/RELEASE.2025-10-15T17-29-55Z)
