# 请求调试台与分步监控

前端采用 Vue 3、TypeScript、Pinia、Vue Router、Tailwind CSS 4、Reka UI 和 Vite，后端使用 FastAPI 与 MongoDB。 `[2026-12-15 | Codex | GPT-6]`

## 已实现

- `/debug` 前端页面支持 URL/cURL（POSIX）导入、方法/查询参数/Headers/Cookies/JSON/表单/原文编辑、多库试跑、响应切换、链接 TXT 导出、Python 代码复制与下载。重复查询与表单字段保留；未修改时保留原编码。源码：`frontend/src/views/DebugView.vue`。
- `requests` 与 `curl_cffi` 已接通真实网络请求，同步库使用线程；httpx 继续使用异步客户端。每次使用独立会话，明确直连，不使用环境代理；URL 上已有查询与模型 query 合并。源码：`backend/core/src/starwatch_core/requesters.py`。
- 导入不运行 shell、不读取文件；未支持选项返回 422，不静默忽略。代码从编辑后的 RequestSpec 生成；curl_cffi 使用 Chrome TLS 指纹。源码：`backend/core/src/starwatch_core/debugging.py`。
- 调度器新增 `/api/debug/import`、`/run`、`/code`，试跑沿用已有 FetchClient→抓取器链路，不创建任务或运行记录。最多三个不同库，各一次；调试并发槽位为 3；单请求配置超时最多 30 秒，正文预览最多 200000 字符、链接最多 1000 条。HTTP 成功仍需要用户核对内容。源码：`backend/scheduler/src/starwatch_scheduler/routers/debug.py`。
- 试跑时按用户、请求和所选库在 MongoDB 的 `saved_requests` 去重。仅保存过滤过常见凭据的配置。历史可分页恢复、删除，恢复不会自动发送。`backend/scheduler/src/starwatch_scheduler/saved_requests.py`、`routers/debug.py` 和 `frontend/src/components/common/SavedRequests.vue` 负责这条流程。 `[2026-12-14 | Codex | GPT-6]`
- `frontend/src/views/TaskFormView.vue` 将内容监控拆分为确认请求、提取字段、设置计划。`lib/debugTransfer.ts` 在内存传递请求与试跑样本。调试台转入默认停用调度。`lib/monitor.ts` 统一解析 Params 和请求体。`JsonFields.vue` 配合 `POST /api/debug/preview` 预览 JSONPath，和采集共用整数校验。 `[2026-12-14 | Codex | GPT-6]`
- `ExtractRule.value_type` 默认 text。integer 要求单个 JavaScript 安全整数。成功采集的整数和采集时间独立写入无 TTL 的 `metric_samples`，包含未变化样本。`mongo_store.py` 在升级时按运行 ID 幂等补入现存 `Run.metrics`，完成后记录 `schema_migrations.metric_samples_v1`。曲线保留全部样本。`MetricCharts.vue` 和 `lib/metricSeries.ts` 按本地日历计算近 1 个月、近 3 个月、近 1 年或全部，调用 `GET /api/tasks/{task_id}/metrics`，用带时区的 `since`、`until` 限定时间，按 `limit` 和 `offset` 分页读取。 `[2026-12-14 | Codex | GPT-6]`
- `/pages/templates`（`TemplatesView.vue`、`SavedRequests.vue`）区分内置与个人分享模板。调试台和内容监控均有入口。`/pages/new?template=bilibili` 接收 UID，预置粉丝数和关注数两个整数，新任务默认每天北京时间 09:00。`ShareTemplate.vue` 只分享公开 HTTPS GET 端点、一个输入参数名、显示名、请求库和 JSONPath 规则。所有者可撤销链接。 `[2026-12-15 | Codex | GPT-6]`
- `AppSelect.vue` 统一下拉框，Reka UI 弹层通过 Portal 渲染，外层样式使用带 sw 前缀的全局类。`AppSwitch.vue` 复用开关。`TaskListView.vue` 采用响应式卡片和当前页排序，支持查看日志、趋势、编辑、运行及删除确认。 `[2026-12-15 | Codex | GPT-6]`

## 运行计划

- `ScheduleEditor.vue` 和 `lib/schedule.ts` 支持固定间隔、每小时、每日、每周多选、每月和手写五段 Cron。复杂表达式通过 cronstrue 显示中文说明。`POST /api/tasks/schedule-preview` 仅计算三次运行时间。编辑已有任务时传 task_id，后端校验所有权并沿用保存任务的起算逻辑。 `[2026-12-15 | Codex | GPT-6]`
- `starwatch_core/schemas.py` 和 `cron.py` 使用 `schedule_timezone` 入参，持久化为 `schedule.timezone`。支持 UTC 和 UTC+08:00，旧数据缺省 UTC。新建网页端任务默认北京时间，固定间隔只改变显示时区。调度和预览按选定时区解析 Cron，存储返回 UTC 时间。`task_service.py` 在旧客户端更新未传时区时保留已有时区。 `[2026-12-15 | Codex | GPT-6]`

## 日志留存与删除

- `SchedulePanel.vue` 绑定任务 `log_retention`，默认 `forever`。`executor.py` 为 `30d` 的正常运行设置到期时间，`errors_only` 跳过正常运行日志写入。异常和部分失败的压测保留。曲线样本与最后一次成功对比快照独立写入。修改设置只影响新运行。 `[2026-12-15 | Codex | GPT-6]`
- `RunListView.vue` 支持任务名、结果和本地日期区间，时间范围为左闭右开。`POST /api/runs/delete` 要求非空 ID 列表和显式确认，数据库按所有者和 ID 删除。通知在读取时检查相应运行是否仍在。EgoLite 已验证筛选、取消和确认删除两条临时日志。 `[2026-12-15 | Codex | GPT-6]`

## 验证与边界

- 后端 76 项测试通过，含旧计划、跨日历边界、时区切换、无效日期与间隔预览。EgoLite 在本机验证 B 站模板试跑、JSON 字段类型切换、键盘选择、自定义 Cron、月份跳过和 390px 卡片布局。 `[2026-12-15 | Codex | GPT-6]`

- 后端 73 项测试、Ruff、mypy、前端 lint、类型检查与构建通过。EgoLite 验证 cURL 导入、历史去重与恢复、模板、三次手动采集和两条独立曲线。390px 视口无页面横向溢出。调度器重启后历史、模板及数值样本仍可用。独立 MongoDB 测试库中移除模拟运行日志并重启后，全部 2151 个样本仍能按时间分页读取。 `[2026-12-15 | Codex | GPT-6]`
- 本机代理可能把 B 站域名映射到保留地址，抓取器会拒绝。本次本地测试仅在抓取进程内使用公开 DNS 解析该域名，保留 TLS 和地址校验，仓库未写入该配置。 `[2026-12-14 | Codex | GPT-6]`
- 外网 HTTPS 示例请求中，requests、httpx 返回 200；curl_cffi 返回本机证书链校验失败。保留 TLS 校验，未绕过；本地 HTTP 三库均通过。这不代表任意网站可采集。
- multipart 文件上传、重复 Header、浏览器渲染尚未接通。JSON/表单/原文与常用浏览器 cURL 可用；未知 cURL 选项明确报错。
- 现有 FastAPI TestClient 依赖发出 httpx 弃用提示。

[2026-12-06 | OpenBot / Codex | GPT-6]
