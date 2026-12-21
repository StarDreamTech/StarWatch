# 星梦 OAuth 2.0、多用户隔离、管理后台与线上加固

已核实并实现（分支 `feat/oauth-admin-hardening`）。

## 认证与多用户隔离

- 接入星梦启航标准 OAuth 2.0 Authorization Code + PKCE (`S256`)，不自建独立注册/密码系统。配置项见 `backend/scheduler/src/starwatch_scheduler/config.py` 与 `.env.example`（`AUTH_ENABLED`、`OAUTH_ISSUER`、`OAUTH_CLIENT_ID`、`OAUTH_CLIENT_SECRET`、`OAUTH_REDIRECT_URI`、`SESSION_SECRET`、`ADMIN_SUBS`）。
- 认证路由位于 `backend/scheduler/src/starwatch_scheduler/routers/auth.py`（`/api/auth/config`、`login`、`callback`、`me`、`logout`），签名会话逻辑在 `backend/scheduler/src/starwatch_scheduler/auth.py`（HMAC-SHA256 `HttpOnly` Cookie `sw_session`，HTTPS/代理下自动启用 `Secure`）。
- 用户以 `issuer|sub` 为唯一主键存入 `users` 集合；默认通过 `ADMIN_SUBS` 白名单赋予管理员权限（`OAUTH_TRUST_UPSTREAM_ADMIN_ROLE` 默认 `false`）。
- `Task`、`Run`、`Notification` 增加 `owner_id` 字段；`AUTH_ENABLED=true` 时，普通用户与管理员在常规工作台接口仅读写自身数据，管理员通过 `/api/admin/*`（`routers/admin.py`）和前端 `/admin`（`frontend/src/views/AdminView.vue`）查看全站统计、所有用户信息、各用户任务/运行记录以及调整管理员/禁用状态。

## P0/P1 安全与稳定性加固

- **SSRF 防护**：`backend/core/src/starwatch_core/netsec.py` 校验出站 URL 协议与 DNS/IP，默认拦截回环、私网、云元数据地址（`ALLOW_PRIVATE_NETWORKS=false`），同时覆盖抓取器请求/重定向与 Webhook 通知。重定向逐跳校验：抓取器在 `guard_redirects` 上下文中调用请求器，httpx 用请求事件钩子、requests 用 `_GuardedSession.rebuild_auth`、curl_cffi 改为手动跟随（`_curl_send`，换源时去掉凭证头和任务 Cookie），每一跳在发出前校验，被拦截时结果为 `ssrf_blocked`；第三方请求器仍只有最终地址的事后校验。测试：`tests/test_debugging.py` 中的三个 redirect 用例。 `[2026-12-22 | Claude (claude.ai) | Claude Opus 5.5]`
- **凭据脱敏**：`backend/core/src/starwatch_core/redaction.py` 对任务 API 返回的代理密码、带账号代理 URL、`Authorization`/`Cookie`/`X-Api-Key` 请求头与 Cookie 值统一脱敏为 `********`，编辑提交占位符时自动保留原值。
- **调度与存储治理**：`backend/scheduler/src/starwatch_scheduler/loop.py` 改为非阻塞后台任务集合（`Semaphore` 控并发），单慢任务不再阻塞轮询；每轮 `claim_due` 只领取空闲槽位数（两个闸门之和减在途数），避免已加锁任务在本地排队超过 `STALE_LOCK_SECONDS` 后被重复领取（`tests/test_hardening_and_auth.py::test_scheduler_loop_claims_only_free_slots`） `[2026-12-22 | Claude (claude.ai) | Claude Opus 5.5]`；`mongo_store.py` 启动时通过 `_remove_legacy_expiry` 移除 `runs` 和 `notifications` 的旧 `created_at_ttl` 过期索引。调度器和 Compose 已移除全局保留天数配置。所有运行记录均无 TTL。移除 `selected_run_expiry` 后，30 天模式的正常响应仅清除正文。详见 [debugging.md](debugging.md) `[2026-12-16 | Codex | GPT-6]`；`ratelimit.py` 定期清理过期键；`load.py` 支持轮询代理逐请求切换并按 `deadline` 约束单次超时；`docker-compose.yml` 收敛 `mongo`/`fetcher`/`scheduler` 宿主机绑定至 `127.0.0.1` 并添加 4C4G 内存限额。

## 验证

- `uv run ruff check .`、`uv run ruff format --check .`、`uv run mypy`、`uv run pytest`（66 项全通过，含 OAuth PKCE、`sdt_session` 根域 SSO 免登、多用户隔离、管理后台、SSRF、凭据脱敏、非阻塞调度测试）。
- 前端 `npm run lint`、`npm run typecheck`、`npm run build` 全通过。

## 线上部署与星梦生态融合

- 星哨线上版本 `20261216-1838a1f28dc3` 由 `main` 的 `461aa38` 构建。发布目录 `/opt/starwatch-releases/20261216-1838a1f28dc3/` 保留 Git 版本、构建源文件、校验清单、源文件备份和镜像标识。基线 `776e330` 已逐文件校验。仅更新 scheduler 和 frontend，保留旧静态资源，MongoDB 和 fetcher 未重建。入口已刷新，公网健康检查、新旧脚本和公开页正常。 [2026-12-16 | Codex | GPT-6]
- 本版 `rollback.sh` 仅回退前端镜像。旧调度器会重建删除整条记录的 TTL，且不兼容新字段和缺少结束时间的补录记录。后端需要兼容新数据结构并保留非 TTL 的正文清理方式。 [2026-12-16 | Codex | GPT-6]
- 切换前后任务计划、启用状态、下次运行时间、样本及运行记录数量一致，已核验 `runs` 无 TTL。切换后按指定缺失样本进行一次性补录，仅增加运行摘要，样本及计划未变。EgoLite 在生产只读核对预览、多个任务同时展开、补录标识和未知字段占位。匿名任务列表返回 401，私有任务的公开详情和曲线返回 404。 [2026-12-16 | Codex | GPT-6]

- **计算与存储（100% 国内腾讯云上海 4H4G）**：全部 4 个容器（`mongo:9.0.4` 512M/0.25G WT、`fetcher` 512M、`scheduler` 512M、`frontend` 128M）均运行在国内腾讯云上海 `ap-shanghai-5`（`43.142.87.248:/opt/starwatch`），宿主机仅绑定 `127.0.0.1:5173`，海外 RackNerd **零**星哨容器与 **零**星哨 MongoDB 负载；构建走腾讯云内网 PyPI/npm 镜像（`Dockerfile.cn` + `docker-compose.override.yml`）。
- **公网 HTTPS 入口**：因 `stardreamfly.com` 未做国内 ICP 备案（腾讯云上海直开 80/443 域名会被机房备案阻断），仅在海外 RackNerd（`198.84.126.197`）用 4 行无状态 Caddy `/etc/caddy/sites/40-watch.caddy` 终止 `*.stardreamfly.com` TLS，经受限端口转发密钥反向 SSH 隧道 `starwatch-tunnel.service`（`127.0.0.1:8086`）转发至上海 `127.0.0.1:5173`。
- **星梦统一顶栏、真实头像与跨站无感 SSO**：
  - 统一账号样式和脚本要成对刷新缓存版本。旧版 `auth.css?v=16` 在已有缓存的浏览器里会把资料页星标和公开主页箭头撑大。在同一页改用主站 `css/auth.css?v=23` 后两者分别为 23px 和 14px，脚本同步到 `js/auth.js?v=36`。 [2026-12-21 | Codex | GPT-6]
  - `frontend/src/App.vue` 挂载 `components/shell/FamilyBar.vue` 统一顶栏，组件挂载后加载 `sdt-theme.js` 和 `auth.js`，沿用账号菜单、签到和站内信。`frontend/index.html` 保留样式、首屏主题和 Vite 入口。星哨管理后台用户列表与详情复用 `components/common/UserAvatar.vue`，头像不可用时显示首字。 `[2026-12-14 | Codex | GPT-6]`
  - `backend/scheduler/src/starwatch_scheduler/auth.py` 新增 `.stardreamfly.com` 根域 `sdt_session` Cookie 直验（请求 `{oauth_issuer}/v1/me` + 60s SHA-256 内存缓存并自动 upsert 本地用户），主站已登录用户访问 `watch.stardreamfly.com` 零点击自动登录；未登录保留标准 OAuth 2.0 PKCE（`sd_app_starwatch_official`，`ADMIN_SUBS=3,12`）与 `auth.js` 内联登录弹窗联动（`frontend/src/stores/auth.ts`）。
- **明暗主题跨站实时同步与排版修复**：
  - 顶栏复用星空昼夜切换按钮 `button.sky-toggle#theme-btn`，`frontend/src/stores/ui.ts` 通过 `.stardreamfly.com` 根域 Cookie `sdt-theme`、`localStorage`、`sdt:theme` 事件及窗口 `focus`/`visibilitychange` 与主站 `stardreamfly.com` 实时双向同步。
  - 修复 `frontend/src/styles/theme.css` 中 `.control` 规则覆盖 `.search input` 左内边距导致放大镜图标遮挡首字「搜」的问题（固定 `padding: 0 14px 0 36px`），并将 `.stat-grid` 改为 `repeat(auto-fit, minmax(205px, 1fr))` 消除窄屏右侧裁切；将 `--lp-*` 落地页明暗变量提升至全局 `theme.css`，使 `/welcome`（`LandingView.vue`「原理与方案」）与 `AppShell.vue` 启动态在浅色/深色模式下均完整适配。
- **品牌图标体系（轨道雷达哨兵动态/静态双版）**：网页端（`TopBar.vue`、`LandingView.vue` 首尾品牌标、`AppShell.vue` 启动态）统一接入动态矢量组件 `frontend/src/components/common/BrandLogo.vue`（6s 雷达扫描旋转同步触发右上象限翡翠绿信标脉冲，遵循 `prefers-reduced-motion`），并在 `frontend/public/` 提供独立动态 SVG `logo-animated.svg`、512×512 静态最佳帧 `logo.svg` 与紧凑视口静态 `favicon.svg`。

[2026-12-14 | Antigravity | Gemini 4 Carbon | 127563a4]
