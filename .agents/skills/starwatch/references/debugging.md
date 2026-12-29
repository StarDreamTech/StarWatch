# 请求调试台与分步监控

前端采用 Vue 3、TypeScript、Pinia、Vue Router、Vuetify 4、Tailwind CSS 4 和 Vite，后端使用 FastAPI 与 MongoDB。 `[2026-12-15 | Codex | GPT-6]`

## 已实现

- `/debug` 前端页面支持 URL/cURL（POSIX）导入、方法/查询参数/Headers/Cookies/JSON/表单/原文编辑、多库试跑、响应切换、链接 TXT 导出、Python 代码复制与下载。重复查询与表单字段保留；未修改时保留原编码。源码：`frontend/src/views/DebugView.vue`。
- `requests` 与 `curl_cffi` 已接通真实网络请求，同步库使用线程；httpx 继续使用异步客户端。每次使用独立会话，明确直连，不使用环境代理；URL 上已有查询与模型 query 合并。源码：`backend/core/src/starwatch_core/requesters.py`。
- 导入不运行 shell、不读取文件；未支持选项返回 422，不静默忽略。代码从编辑后的 RequestSpec 生成；curl_cffi 使用 Chrome TLS 指纹。源码：`backend/core/src/starwatch_core/debugging.py`。
- 调度器新增 `/api/debug/import`、`/run`、`/code`，试跑沿用已有 FetchClient→抓取器链路，不创建任务或运行记录。最多三个不同库，各一次；调试并发槽位为 3；单请求配置超时最多 30 秒，正文预览最多 200000 字符、链接最多 1000 条。HTTP 成功仍需要用户核对内容。源码：`backend/scheduler/src/starwatch_scheduler/routers/debug.py`。
- 试跑时按用户、请求和所选库在 MongoDB 的 `saved_requests` 去重。仅保存过滤过常见凭据的配置。历史可分页恢复、删除，恢复不会自动发送。`backend/scheduler/src/starwatch_scheduler/saved_requests.py`、`routers/debug.py` 和 `frontend/src/components/common/SavedRequests.vue` 负责这条流程。 `[2026-12-14 | Codex | GPT-6]`
- `frontend/src/views/TaskFormView.vue` 将内容监控拆分为确认请求、提取字段、设置计划。`lib/debugTransfer.ts` 在内存传递请求与试跑样本。调试台转入默认停用调度。`lib/monitor.ts` 统一解析 Params 和请求体。`JsonFields.vue` 配合 `POST /api/debug/preview` 预览 JSONPath，和采集共用整数校验。 `[2026-12-14 | Codex | GPT-6]`
- `ExtractRule.value_type` 默认 text。integer 要求单个 JavaScript 安全整数。成功采集的整数和采集时间独立写入无 TTL 的 `metric_samples`，包含未变化样本。`mongo_store.py` 在升级时按运行 ID 幂等补入现存 `Run.metrics`，完成后记录 `schema_migrations.metric_samples_v1`。曲线保留全部样本。`MetricCharts.vue` 和 `lib/metricSeries.ts` 按账号时区的日历计算近 1 个月、近 3 个月、近 1 年或全部，调用 `GET /api/tasks/{task_id}/metrics`，用带时区的 `since`、`until` 限定时间，按 `limit` 和 `offset` 分页读取。 `[2026-12-15 | Codex | GPT-6]`
- `/pages/templates`（`TemplatesView.vue`、`SavedRequests.vue`）区分内置与个人分享模板。调试台和内容监控均有入口。`/pages/new?template=bilibili` 接收 UID，预置粉丝数和关注数两个整数，新任务默认按主站账号时区每天 09:00 运行，缺省为北京时间。`ShareTemplate.vue` 只分享公开 HTTPS GET 端点、一个输入参数名、显示名、请求库和 JSONPath 规则。所有者可撤销链接。 `[2026-12-15 | Codex | GPT-6]`
- `frontend/src/main.ts` 安装 Vuetify 并跟随 Pinia 主题。中文、图标、明暗配色和控件默认值在 `lib/vuetify.ts`。全局样式入口 `styles/theme.css` 只引入 `vuetify/styles/core`，按层排列 Vuetify、`styles/controls.css` 和 Tailwind 工具类。下拉弹层用全局 `.sw-options` 设置样式。 `[2026-12-15 | Codex | GPT-6]`
- `AppSelect.vue` 基于 VSelect，保留空字符串筛选、禁用选项与 change 事件。任务开关使用 VSwitch，`ConfirmDialog.vue` 使用 VDialog。`SchedulePanel.vue` 的 VRadio 放在网格中要重置 `grid-area: auto`，否则会重叠。`TaskListView.vue` 采用响应式卡片和当前页排序，支持查看日志、趋势、编辑、运行及删除确认。 `[2026-12-15 | Codex | GPT-6]`

## 监控总览与运行动态

- 列表和趋势页的名称旁有铅笔按钮，使用 `components/common/TaskRename.vue` 选中原名。编辑页 `TaskFormView.vue` 在步骤上方显示名称，可按 Enter 或「保存名称」单独保存，Esc 撤销。模板试跑保留手填名称。`PATCH /api/tasks/{task_id}/name` 仅接受去除首尾空白后 1 至 80 字的名称，按任务与所有者原子更新名称及更新时间。既有日志保留运行时名称，未提交的请求、计划等草稿独立于该操作。 [2026-12-15 | Codex | GPT-6]
- `frontend/src/router/index.ts` 为内容监控、接口探活和压力测试区分 `/:id` 详情、`/:id/edit` 编辑、`/new` 新建。列表「趋势」、总览「完整曲线」和运行详情「查看数值趋势」使用 `lib/constants.ts` 的 `taskDetailPath`。详情页 `TaskDetailView.vue` 以整数指标分图展示，明细折叠、每页 50 条，无整数时显示运行动态。编辑配置单独进入 `TaskFormView.vue`。 `[2026-12-15 | Codex | GPT-6]`
- `frontend/src/views/OverviewView.vue` 支持按任务类型筛选，每页 6 项，窄屏用 Vuetify 选择器切换任务。打开日志或完整曲线后，浏览器返回时从当前历史条目恢复筛选、页码和任务。`TaskListView.vue` 用任务 ID 分别管理展开状态和初始指标，多个「运行动态」可并排核对。`components/common/TaskStatus.vue` 根据运行中、启停和最近结果展示当前状态。 `[2026-12-16 | Codex | GPT-6]`
- `TaskPreview.vue` 展示状态条和前两个整数小图，非整数任务展示耗时。列表请求用 `include_activity=true` 批量读取每个任务最近 36 条运行元数据和 36 个整数样本（`activity.py`、`mongo_store.py`），展开 `TaskActivity.vue` 直接复用，不额外请求。状态由旧到新，耗时缺失时跳过。 [2026-12-16 | Codex | GPT-6]
- 任务默认私有。列表和详情的 `TaskVisibility.vue` 使用 `PATCH /api/tasks/{task_id}/visibility`，仅登录所有者可变更。配置保存不覆盖可见性。`PublicTasksView.vue` 提供匿名 `/public` 目录与 `/public/:id` 详情，`routers/public.py` 仅读取已公开任务，用独立模型返回名称、类型、状态、近期时间、结果、HTTP 状态码、耗时和当前整数指标。撤销后详情和曲线均返回 404，响应使用 no-store。 [2026-12-16 | Codex | GPT-6]

## 运行计划

- 新建并启用的内容监控可勾选「创建后立即采集一次」。`TaskFormView.vue` 对 GET、HEAD 默认勾选，其他方法默认关闭。调试台转入默认停用调度。仅保存、编辑、启停、接口探活和压测不会触发首次采集。 `[2026-12-15 | Codex | GPT-6]`
- `POST /api/tasks?run_on_create=true` 由 `task_service.py` 在写入任务时加锁并保留原 `next_run_at`，`routers/tasks.py` 通过 FastAPI BackgroundTasks 调用 `executor.execute_task`，沿用正式采集、日志、快照与解锁流程。参数默认关闭。运行中的 `last_run_at` 代表加锁时刻，详情页在运行期间约每 1.2 秒检查状态，`MetricCharts.vue` 等任务结束后刷新样本。 `[2026-12-15 | Codex | GPT-6]`
- `ScheduleEditor.vue` 和 `lib/schedule.ts` 支持固定间隔、每小时、每日、每周多选、每月和手写五段 Cron。复杂表达式通过 cronstrue 显示中文说明。`POST /api/tasks/schedule-preview` 仅计算三次运行时间。编辑已有任务时传 task_id，后端校验所有权并沿用保存任务的起算逻辑。 `[2026-12-15 | Codex | GPT-6]`
- `starwatch_core/schemas.py` 和 `cron.py` 使用 `schedule_timezone` 入参，持久化为 `schedule.timezone`。支持 IANA 时区、UTC 和 UTC+08:00，旧数据缺省 UTC。Cron 按运行时区调度，保留夏令时规则，固定间隔按实际秒数推进，存储与返回使用 UTC。`task_service.py` 在旧客户端更新未传时区时保留已有时区。 `[2026-12-15 | Codex | GPT-6]`
- `FamilyBar.vue` 和 `lib/timezone.ts` 读取 `window.StarDreamAuth.timezone` 并监听 `sdt:timezone-changed`。主站首次登录时保存浏览器时区，星哨缺省使用 Asia/Shanghai。显示偏好控制新任务默认时区、下次运行、预览、日志日期、曲线与今日统计。编辑已有任务不会因账号偏好变动修改执行时区。`/api/stats` 和 `/api/admin/overview` 的可选 `timezone` 按当地自然日统计，缺省沿用服务配置。 `[2026-12-15 | Codex | GPT-6]`

## 日志留存与删除

- `SchedulePanel.vue` 绑定 `log_retention`，只控制原始响应正文。每次保留运行时间、结果、HTTP 码、耗时与提取结果。`executor.py` 默认 `forever`，`errors_only` 跳过正常正文，`30d` 只给正常正文设置 `expires_at`。异常和部分失败的压测保留正文。修改只影响后续运行。曲线和最近成功快照独立保留。 [2026-12-16 | Codex | GPT-6]
- `mongo_store.py` 启动时移除旧版 `selected_run_expiry` TTL，创建非 TTL 部分索引 `body_expiry`。`main.py` 每分钟执行 `expire_bodies`，只清到期正文、到期字段与截断标记，设置 `body_retained=false`。旧版丢弃的状态码和耗时不可从整数样本推算。历史补录用 `recovered=true` 并留空未知值，不从样本全局重建日志，以免恢复用户已删除的记录。 [2026-12-16 | Codex | GPT-6]
- `RunListView.vue` 使用 VDataTable 展示日志，支持任务名、结果和账号时区日期区间。VDateInput 的选择值由 Vuetify 的 `calendar.toISO` 保留日历日期，再交给 `dateBoundary` 计算账号时区内左闭右开的时间范围。日期边界按日历推进，夏令时切换日可为 23 或 25 小时。`POST /api/runs/delete` 要求非空 ID 列表和显式确认，数据库按所有者和 ID 删除。通知在读取时检查相应运行是否仍在。EgoLite 已验证筛选、取消和确认删除两条临时日志。 `[2026-12-15 | Codex | GPT-6]`

## 验证与边界

- 后端 86 项、前端 11 项测试及构建样式检查通过，Ruff、mypy、ESLint、Prettier、Vue 类型检查通过。独立 MongoDB 9.0.4 验证 TTL 移除、20 万字符正文到期后仍保留运行与提取、批量返回每项 36 条及配置保存不覆盖公开状态。EgoLite 本机验证 320px 和 390px 操作栏、点击第二张小图选择对应指标、多项展开无额外趋势和日志请求、分享与撤销后原链接失效。跨账号写入被拒绝，移除或改为文本的指标不再公开，私有历史保持不变。 [2026-12-16 | Codex | GPT-6]
- 组件迁移后用 EgoLite 在桌面与 390px 视口验证了下拉键盘选择、顶栏任务搜索、cURL 导入、请求历史恢复、B 站模板整数提取、Cron 三次预览、日志日期筛选和取消删除。测试使用内存仓库与本地模拟响应。 `[2026-12-15 | Codex | GPT-6]`
- 后端 84 项和前端 10 项测试及构建样式检查通过。独立 MongoDB 9.0.4 实测运行中改名保留锁与计划、跨账号拒绝。EgoLite 在本地使用模拟任务验证三个改名入口、撤销、键盘保存、刷新、地址草稿隔离、320px 弹窗与 390px 编辑页。覆盖首次采集与失败解锁、间隔和 Cron 不变、仅保留异常时的基线与样本、查看与编辑路由、计划兼容、夏令时、非整点时区、跨日统计、间隔预览、日志分组、缺失耗时和地址展示。EgoLite 在本机验证 B 站模板试跑、JSON 字段类型切换、键盘选择、自定义 Cron、月份跳过和 390px 卡片布局。使用模拟账号和本地构建产物验证主站首次识别、手动保存、刷新恢复，以及星哨偏好变动时旧任务触发时刻不变。 `[2026-12-15 | Codex | GPT-6]`
- EgoLite 使用本地内存仓库及模拟响应验证了创建后自动出现首个数据点、未勾选、仅保存、编辑后样本数不变、采集超时永久日志、手动采集、历史入口、108 条样本分 3 页和 320px、390px 视口。 `[2026-12-15 | Codex | GPT-6]`
- EgoLite 用内存仓库和模拟任务验证了总览明暗主题、筛选翻页、单条与空记录、仅保留异常、列表展开、键盘打开日志及返回、390px 触屏点按预览、切换粉丝数与关注数、响应耗时和完整曲线的近 1 个月、近 3 个月及全部样本。 `[2026-12-15 | Codex | GPT-6]`

- 后端 73 项测试、Ruff、mypy、前端 lint、类型检查与构建通过。EgoLite 验证 cURL 导入、历史去重与恢复、模板、三次手动采集和两条独立曲线。390px 视口无页面横向溢出。调度器重启后历史、模板及数值样本仍可用。独立 MongoDB 测试库中移除模拟运行日志并重启后，全部 2151 个样本仍能按时间分页读取。 `[2026-12-15 | Codex | GPT-6]`
- 本机代理可能把 B 站域名映射到保留地址，抓取器会拒绝。本次本地测试仅在抓取进程内使用公开 DNS 解析该域名，保留 TLS 和地址校验，仓库未写入该配置。 `[2026-12-14 | Codex | GPT-6]`
- 外网 HTTPS 示例请求中，requests、httpx 返回 200；curl_cffi 返回本机证书链校验失败。保留 TLS 校验，未绕过；本地 HTTP 三库均通过。这不代表任意网站可采集。
- multipart 文件上传、重复 Header、浏览器渲染尚未接通。JSON/表单/原文与常用浏览器 cURL 可用；未知 cURL 选项明确报错。
- 现有 FastAPI TestClient 依赖发出 httpx 弃用提示。

[2026-12-06 | OpenBot / Codex | GPT-6]

## 星梦分页

`frontend/src/components/common/data-table/DataTablePager.vue` 通过 Vuetify 的 VBtn、AppSelect 连接公共页码算法与样式。任务、运行、公开监控、通知、用户管理和所选用户的任务及运行记录按 limit 和 offset 请求。请求历史和模板接口只返回数组，每次多取一条判断是否还有下一页，删除后重新请求当前页。表格接收当前页数据时关闭组件内部二次分页。 [2026-12-29 | Codex | GPT-6]

数值趋势的原始数据表也使用 DataTablePager。图表保留所选日期范围内的全量样本，表格按时间倒序切片，默认 50 条。 [2026-12-29 | Codex | GPT-6]
