# 静态站点发布与回退

[开发指南](../CONTRIBUTING.md) · [使用说明](../README.md) · [Compose](../compose.yaml) · [Nginx](../nginx.conf) · [部署验收脚本](../tests/deployment.mjs)

镜像只提供已生成的网页。服务端没有数据库、用户账户或模型生成接口。布局文件、STL、3MF 和 ZIP 均由浏览器生成。任何能访问页面的人都能获得内嵌的打印网格。

| 请求路径 | 使用的文件 | 验收时应看到 |
|---|---|---|
| `/` | `index.html` | 空工位，打印数为 0 |
| `/studio/` | `焕新工位.html` | 双屏收纳方案，当前清单为 27 件 |
| `/paper/` | `抽纸盒定制.html` | 定制窗口，示例成品 162 × 99 × 85.2 mm，可下载 STL |
| `/healthz` | Nginx 直接响应 | HTTP 200，正文为 `ok` |

## 板挂模型更新验收

在同版目录运行 `node tests/deployment.mjs 站点URL`，核对三份网页和单件下载，包括 `/#fit` 的双面直孔试板和 `/#clips` 的横竖理线夹。再运行 `node tests/peg-downloads.mjs 站点URL`。脚本在首页、双屏示例页中分别导入固定布局，下载 STL 和 3MF 包。对整板逐件核对摘要、数量、三角面、配色和 60 整孔及 12 半孔在四个深度的截面。核验 Ø8 圆背柱、Ø3 柱心通孔和两道拼缝各自的防滑连接片，对比筋顶间距、型号和分色网格。另查 15 款配件的夹口及分色。下载文件、孔口放大截图和报告存入 `tests/out/live-peg-*/`。不传 URL 时只做本地验收。

## 自动发布

推送到 `main` 后，[Actions 工作流](../.github/workflows/site.yml) 运行规则测试、发布回退测试、网页构建和浏览器下载测试。只有通过的版本会写入 `site` 分支。该分支只存三份网页、源提交号 `REVISION` 和校验清单。短时间连续推送会合并到最新版本。网页源文件会自动构建，修改 CAD 时仍需提交更新的 STL、manifest 和缩略图。

使用 [compose.auto.yaml](../compose.auto.yaml) 启用自动发布。部署主机需能访问 GitHub API 和 codeload。保留本机 `.env` 的端口、地址和已经构建的 `RELEASE` 镜像。将自动配置、`nginx.conf`、`deploy/site_sync.py` 保存在同一项目下，保留相对路径。两个服务默认用 `1000:1000` 运行，该用户要能读配置并写入 `.site-pages`。目录属主不同时在 `.env` 指定 `SITE_UID` 和 `SITE_GID`。飞牛面板中备份原文件，把自动配置保存为项目的 `compose.yaml`，在同一个项目选择「停止」再选「构建」。单纯重启容器不会应用新的挂载。

以下命令适用于命令行新装，从普通配置先构建一次保底镜像。

```sh
docker compose build web
mkdir -p .site-pages
docker compose -f compose.auto.yaml up -d --wait
docker compose -f compose.auto.yaml logs --tail 20 site-sync
```

[更新容器](../deploy/site_sync.py) 每 120 秒检查一次，只下载新版本。它不挂载 Docker 套接字，不监听外部端口，不需要 GitHub 密钥。它只读取三个指定页面，核对 SHA-256 后生成 gzip 副本，再通过共享卷的 `current` 链接一次切换。Nginx 只读挂载此卷。更新后逐页比较实际响应，失败时恢复之前的链接，下轮重试。首次同步成功前使用原镜像。修改部署脚本、Compose 和 Nginx 时需另行审核并更新 NAS 本地配置。

访问 `/REVISION` 核对当前源提交，使用下文直连和域名检查验收。需要暂停时在部署目录创建空文件 `deploy/paused`，移除后恢复。若已上线内容有误，回退源提交并推到 `main`。需要立即使用保底镜像时停用自动配置，按备份恢复单容器的 `compose.yaml`，用 `docker compose up -d --no-build --remove-orphans` 切回，保留 `.site-pages`。只在这个独立项目内执行。

## 手动发布前

1. 从要发布的提交检出工作树。若改了网页源文件或模型，按 [生成顺序](../CONTRIBUTING.md#哪份数据决定什么) 重建并提交三份 HTML。Docker 不会运行 Node 或 CAD。只改文档时无需重建线上容器。
2. 在装有 Chrome 和项目依赖的工作站执行 `node tests/deployment.mjs`。不传地址时，脚本用临时本机 HTTP 服务加载页面与 Nginx 的内容安全策略，只验证前端基线。
3. 记录当前提交、当前容器映像标签与本机配置。每次发布使用独立 `RELEASE` 标签，验收前保留上一版镜像。不要提交 `.env`、私有脚本、反代备份、密钥或原始视频。

## 启动或升级

在部署目录保留站点自己的 `.env`。`NS_BIND_IP` 默认 `127.0.0.1`，`NS_PORT` 默认 `18083`。反代在另一台设备时改为该设备可达的 NAS 局域网地址和空闲端口。容器内部固定监听 8080。`WEB_IMAGE` 默认为 `nginx:alpine`，如需替换，应核对非特权运行、gzip 和健康检查命令。

以下示例适用于 Linux 的 Compose v2。在部署目录操作，先检查工作树是否有本地改动。把 `main` 换成已核准的发布分支，或在指定提交的独立检出目录中直接运行构建步骤。

```sh
git status --short
docker compose images
git pull --ff-only origin main
git rev-parse HEAD
docker compose config --quiet
RELEASE="$(git rev-parse --short HEAD)" docker compose up -d --build --wait
docker compose ps
```

上面的 `RELEASE` 只作用于该次命令。长期运维时将核准的标签写在站点本地 `.env` 中，后续重建时确认使用的仍是目标标签。首次启动时可略过查看旧镜像的命令。

## Lucky 反向代理

- 先从代理设备访问上游的 `/healthz` 和 `/`。前者检查监听，后者还会实际读取 HTML。
- 备份现有规则并检查同名子域、通配规则、证书覆盖范围和已有访问策略。在现有 HTTPS 监听上添加独立主机规则，建议前缀 `ns-workstation-3d`。上游填写 `http://<NAS 局域网地址>:<NS_PORT>`。
- 三个网页入口和健康检查都保留原路径。检查 `/paper` 到 `/paper/`、`/studio` 到 `/studio/` 的跳转，避免回到内部端口。无需为此应用新增对外管理端口。
- 保存后复读配置，核对原规则未被覆盖。访问受限的站点在获准的网络中测试，保留现有访问策略。

## 分两次验收

从**与发布版本一致**的工作树执行。把示意地址替换为实际地址。直连测试在可以访问 NAS 的设备上运行，域名测试使用最终 HTTPS 入口。

```sh
node tests/deployment.mjs http://NAS-LAN-IP:18083
node tests/deployment.mjs https://ns-workstation-3d.example.org
```

脚本核对健康响应、三个入口解压后的 SHA-256、浏览器渲染、示例 STL 和私有路径隔离。仅在本地网络验证域名时，记录为内网验收。公网可达性应从独立外部网络再次测试。脚本假定根路径直接返回站点，有额外登录页的环境需另做已认证验证。

| 现象 | 优先排查 |
|---|---|
| 容器健康，首页却返回 403 | `/healthz` 由 Nginx 直接返回。检查容器内 UID 101 能否读取 `/srv/ns` 下的 HTML 和 gzip 文件，尤其注意 NAS 检出文件的权限 |
| 直连正常，域名返回 404 | 核对请求的主机名、HTTPS 监听端口、子规则、路径重写和通配匹配 |
| 域名返回 502 或超时 | 从代理设备检查上游 IP、宿主机映射端口、HTTP 协议和局域网可达性 |
| HTTP 200 但文件摘要不同 | 先确认测试工作树与发布版本，再检查漏构建、旧镜像、旧缓存或额外登录页 |
| 页面正常，定制导出失败 | 检查浏览器错误、WebGL 2、下载权限和代理追加的 CSP，再对比本地离线入口 |

## 回退

先区分故障层。只有反代配置出错时，按备份核对并恢复该应用的子规则，保留其他站点之后的改动。镜像有问题时，核对旧镜像仍在、Compose 配置与旧版本兼容，再切回之前记录的标签。

```sh
docker image ls ns-workstation-3d
# 将 PREVIOUS_TAG 替换为上一次验收通过的标签
RELEASE=PREVIOUS_TAG docker compose up -d --no-build --pull never --wait
docker compose ps
```

回退后同步本地 `.env` 的发布标签，并用旧版工作树重跑直连和域名验收。保留故障版本、验证结果和变更记录，方便后续定位。
