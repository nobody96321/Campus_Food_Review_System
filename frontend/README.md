# 山城食笺前端

校园周边美食与店铺点评系统的成员 A 前端。Vue 3、Vue Router 与 Vite，适配电脑和手机浏览器。项目范围与验收标准见上一级的《校园周边美食与店铺点评系统-项目文档》。

## 本地演示

需要 Node.js 20.19+（20 系列）或 22.12+，以及 npm。以下命令在 frontend 目录运行。

```shell
npm ci
npm run demo
```

浏览器打开终端显示的地址，默认 http://localhost:5173。演示服务有 14 家虚构门店，所有页面均显示模拟数据标识。新增账号、门店和点评保存在本次进程中，重启恢复初始数据。

| 角色 | 用户名 | 密码 |
| --- | --- | --- |
| 普通用户 | demo | Demo1234 |
| 管理员 | admin | Admin1234 |

普通用户可在「山雾小面」发布图文点评。店铺初始有 5 星、3 星两条演示点评。用管理员下架 5 星点评后，在详情刷新可核对评分 3.0、1 条点评及对应图片隐藏。

## 对接成员 B 的服务

1. 复制 [.env.example](.env.example) 为 .env.local，将 API_PROXY_TARGET 指向后端入口。成员 B 的本地 Nginx 默认使用 http://localhost:8080。
2. 运行 npm run dev。前端向同源 /api/v1 发请求，开发服务器转发 /api。接口约定和待确认项见 [接口交接](docs/api-contract.md)。
3. 如需加载高德底图，在 .env.local 配置 VITE_AMAP_KEY 和 VITE_AMAP_SERVICE_HOST。高德 Web Key 绑定实际访问域名，安全密钥由服务端代理持有。开发环境可用 AMAP_PROXY_TARGET 将安全代理路径转发到 B 提供的服务。配置变化后重启 Vite，生产配置变化后重新构建。
4. 同一公网域名提供 HTTPS 和 Cookie 会话。使用 npm run build 生成 dist，Nginx 将页面路径回退到 index.html，并分别转发 /api/ 与高德代理。构建不会包含本地模拟服务。

供 B 配置的 Nginx 行为示例。上游名称和证书等参数由部署配置确定。

```nginx
location /api/ {
    client_max_body_size 16m;
    proxy_pass http://backend:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
}

location / {
    try_files $uri $uri/ /index.html;
}
```

高德代理单独按 [高德安全密钥配置](https://lbs.amap.com/api/javascript-api-v2/guide/abc/prepare) 设置，使用一级路径 `/_AMapService`。地图加载失败时，用户可继续使用列表、地址与点评。

查店页默认打开 3D 地图，初始缩放为 18 级，地图中心依据当前店铺分布确定。滚轮每次调整 0.2 级。标记上方显示去掉括号后缀的店名，点击标记或店名可进入详情。可在 `.env.local` 中通过 `VITE_AMAP_3D_PITCH` 和 `VITE_AMAP_3D_ROTATION` 设置初始倾角和朝向，默认值为 50 度和 63 度。开发预览的地图右下角显示当前缩放和角度。
查店页默认使用 GeoHUB 发布的「山城食笺查店地图」，保留校园地标并隐藏底图的餐饮标注。可用 `VITE_AMAP_3D_STYLE_ID` 更换样式。修改配置后重启 Vite。

## 代码入口

| 任务 | 主要文件 |
| --- | --- |
| A1 工程、导航与会话 | [路由](src/router.js)、[请求层](src/api.js)、[会话](src/auth.js)、[页面框架](src/App.vue) |
| A2 搜索、分类、分页与地图 | [查店页](src/views/ShopBrowseView.vue)、[高德地图组件](src/components/CampusMap.vue) |
| A3 店铺详情与公开点评 | [店铺详情页](src/views/ShopDetailView.vue) |
| A4 注册、登录与写点评 | [账号表单](src/components/AuthForm.vue)、[点评表单](src/components/ReviewComposer.vue) |
| A5 管理后台 | [店铺和点评管理](src/views/admin/ShopAdminView.vue) |
| A6 验收与截图 | [前端验收记录](docs/qa.md)、[真实门店线索](docs/shop-candidates.md) |

首页代表性配图为重庆红房子火锅，和门店数据独立。摄影 [Kandukuru Nagarjun](https://commons.wikimedia.org/wiki/File:Red_House_hot_pot_Chongqing.jpg)，按 [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) 使用，已裁剪并转换为 WebP。演示点评中的餐食小图为本项目插图。
