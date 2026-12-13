# 星梦 OAuth 2.0、多用户隔离、管理后台与线上加固

已核实并实现（分支 `feat/oauth-admin-hardening`）。

## 认证与多用户隔离

- 接入星梦启航标准 OAuth 2.0 Authorization Code + PKCE (`S256`)，不自建独立注册/密码系统。配置项见 `backend/scheduler/src/starwatch_scheduler/config.py` 与 `.env.example`（`AUTH_ENABLED`、`OAUTH_ISSUER`、`OAUTH_CLIENT_ID`、`OAUTH_CLIENT_SECRET`、`OAUTH_REDIRECT_URI`、`SESSION_SECRET`、`ADMIN_SUBS`）。
- 认证路由位于 `backend/scheduler/src/starwatch_scheduler/routers/auth.py`（`/api/auth/config`、`login`、`callback`、`me`、`logout`），签名会话逻辑在 `backend/scheduler/src/starwatch_scheduler/auth.py`（HMAC-SHA256 `HttpOnly` Cookie `sw_session`，HTTPS/代理下自动启用 `Secure`）。
- 用户以 `issuer|sub` 为唯一主键存入 `users` 集合；默认通过 `ADMIN_SUBS` 白名单赋予管理员权限（`OAUTH_TRUST_UPSTREAM_ADMIN_ROLE` 默认 `false`）。
- `Task`、`Run`、`Notification` 增加 `owner_id` 字段；`AUTH_ENABLED=true` 时，普通用户与管理员在常规工作台接口仅读写自身数据，管理员通过 `/api/admin/*`（`routers/admin.py`）和前端 `/admin`（`frontend/src/views/AdminView.vue`）查看全站统计、所有用户信息、各用户任务/运行记录以及调整管理员/禁用状态。

## P0/P1 安全与稳定性加固

- **SSRF 防护**：`backend/core/src/starwatch_core/netsec.py` 校验出站 URL 协议与 DNS/IP，默认拦截回环、私网、云元数据地址（`ALLOW_PRIVATE_NETWORKS=false`），同时覆盖抓取器请求/重定向与 Webhook 通知。
- **凭据脱敏**：`backend/core/src/starwatch_core/redaction.py` 对任务 API 返回的代理密码、带账号代理 URL、`Authorization`/`Cookie`/`X-Api-Key` 请求头与 Cookie 值统一脱敏为 `********`，编辑提交占位符时自动保留原值。
- **调度与存储治理**：`backend/scheduler/src/starwatch_scheduler/loop.py` 改为非阻塞后台任务集合（`Semaphore` 控并发），单慢任务不再阻塞轮询；`mongo_store.py` 为 `runs` 和 `notifications` 自动维护 TTL 索引（默认 30 天）；`ratelimit.py` 定期清理过期键；`load.py` 支持轮询代理逐请求切换并按 `deadline` 约束单次超时；`docker-compose.yml` 收敛 `mongo`/`fetcher`/`scheduler` 宿主机绑定至 `127.0.0.1` 并添加 4C4G 内存限额。

## 验证

- `uv run ruff check .`、`uv run ruff format --check .`、`uv run mypy`、`uv run pytest`（65 项全通过，含 OAuth PKCE/多用户隔离/管理后台/SSRF/凭据脱敏/非阻塞调度测试）。
- 前端 `npm run lint`、`npm run typecheck`、`npm run build` 全通过。
## 线上部署与验收（2026-12-13）

- **公网入口**：`https://watch.stardreamfly.com`（由 RackNerd `198.84.126.197` Caddy `/etc/caddy/sites/40-watch.caddy` 终止 `*.stardreamfly.com` HTTPS，经受限密钥反向 SSH 隧道 `starwatch-tunnel.service` 转发至腾讯云 4H4G `127.0.0.1:5173`）。
- **计算与存储**：腾讯云 4H4G（`43.142.87.248`）`/opt/starwatch`，4 容器运行（`mongo:9.0.4` 512M/0.25G WT、`fetcher` 512M、`scheduler` 512M、`frontend` 128M），宿主机仅绑定 `127.0.0.1`，不对外暴露明文端口；构建使用腾讯云内网 PyPI/npm 镜像（`Dockerfile.cn` + `docker-compose.override.yml`）。
- **OAuth 应用**：已在星梦 `stardream.oauth_clients` 注册 `sd_app_starwatch_official`（`id=5`、Confidential、回调 `https://watch.stardreamfly.com/api/auth/callback`），`ADMIN_SUBS=3,12`，本机私密凭据存 `ai-server-ops/.private/tencent-4h4g-20261102/starwatch-oauth.json`（`0600`）。
- **线上实测**：`/health` 200（`mongo: ok, edition: hosted`）、`/api/auth/config` 200（`auth_enabled: true, oauth_configured: true`）、匿名 `/api/tasks` 与 `/api/admin/overview` 均返回 401、`/api/auth/login` 返回 302 跳转 `api.stardreamfly.com/oauth2/authorize` 且 `sw_oauth_tx` 具备 `HttpOnly; SameSite=lax; Secure`。
- **产品介绍落地页与全局深空视觉升级**：新增 `/welcome`（`frontend/src/views/LandingView.vue`、`components/landing/OrbitalHero.vue`、`SandboxAndPipeline.vue`），未登录访问首页自动展示含 Canvas 星空粒子网、轨道雷达扫描 HUD、五阶架构流水线、四场景交互沙盘、聚光灯能力矩阵与三档定价对比表的产品页，已登录用户可通过顶栏「介绍与定价」随时访问；控制台默认深空暗色主题并保留浅色切换，已部署至 `https://watch.stardreamfly.com` 并经 EgoLite 截图核验零横向溢出。

[2026-12-13 | Antigravity | Gemini 4 Carbon | 127563a4]
