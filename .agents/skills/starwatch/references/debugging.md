# 请求调试台与页面密度

沿用 Vue 3/TypeScript＋FastAPI＋MongoDB，Go/PostgreSQL 迁移暂缓。
本轮实现不更换数据库、不改旧任务字段。

## 已实现

- `/debug` 前端页面支持 URL/cURL（POSIX）导入、方法/查询参数/Headers/Cookies/JSON/表单/原文编辑、多库试跑、响应切换、链接 TXT 导出、Python 代码复制与下载。重复查询与表单字段保留；未修改时保留原编码。源码：`frontend/src/views/DebugView.vue`。
- `requests` 与 `curl_cffi` 已接通真实网络请求，同步库使用线程；httpx 继续使用异步客户端。每次使用独立会话，明确直连，不使用环境代理；URL 上已有查询与模型 query 合并。源码：`backend/core/src/starwatch_core/requesters.py`。
- 导入不运行 shell、不读取文件；未支持选项返回 422，不静默忽略。代码从编辑后的 RequestSpec 生成；curl_cffi 使用 Chrome TLS 指纹。源码：`backend/core/src/starwatch_core/debugging.py`。
- 调度器新增 `/api/debug/import`、`/run`、`/code`，试跑沿用已有 FetchClient→抓取器链路，不创建任务或运行记录。最多三个不同库，各一次；调试并发槽位为 3；单请求配置超时最多 30 秒，正文预览最多 200000 字符、链接最多 1000 条。HTTP 成功仍需要用户核对内容。源码：`backend/scheduler/src/starwatch_scheduler/routers/debug.py`。
- 「转为监控」通过内存带入现有任务表单，默认不启用调度；用户填写并保存前不写任务。源码：`frontend/src/lib/debugTransfer.ts`、`frontend/src/views/TaskFormView.vue`。
- 公共样式收紧内外边距、卡片圆角、表格行和控件；152px 导航文字常显，单子项模块隐藏二级栏；调试台桌面双栏、小屏单栏。源码：`frontend/src/styles/theme.css`、`components/shell/SubMenu.vue`。

## 验证与边界

- `uv run pytest` 59 项通过；新增 12 项使用真实本地 HTTP 回显服务，覆盖三个库真实发送和导出代码执行、重复 query/form、重定向、超时、403、200 验证码、链接去重、API 与零任务写入。
- 后端 Ruff、mypy，前端 lint 和生产构建通过。
- Ego Lite 实测：导入 cURL→编辑头/表单→三库返回 200→生成代码；原始 `%20` 编码保留；链接绝对化、去重；转为监控表单正确回填；390px 手机宽度无页面横向溢出。
- 外网 HTTPS 示例请求中，requests、httpx 返回 200；curl_cffi 返回本机证书链校验失败。保留 TLS 校验，未绕过；本地 HTTP 三库均通过。这不代表任意网站可采集。
- multipart 文件上传、重复 Header、浏览器渲染尚未接通。JSON/表单/原文与常用浏览器 cURL 可用；未知 cURL 选项明确报错。
- 现有 FastAPI TestClient 依赖发出 httpx 弃用提示，不影响本次 59 项测试结果。

[2026-12-06 | OpenBot / Codex | GPT-6]
