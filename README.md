# 星哨 StarWatch

**[项目介绍 / Project site](https://stardreamtech.github.io/projects/starwatch/)**

星哨是一个可以自己托管的定时监控平台。进入「内容监控 → 监控模板」后，选择 B 站模板，输入 UP 主的 UID，试跑确认粉丝数和关注数后即可设置计划。也可以从请求调试台导入 cURL 并选取 JSON 字段。

在「设置计划」中可以点选固定间隔、每小时、每天、每周或每月，也可以输入五段 Cron。界面会预览接下来三次运行时间。新建内容监控默认按主站账号时区每天 09:00 运行，未设置时使用北京时间（UTC+8）。

首次登录星梦启航主站时，账号会保存浏览器识别到的时区。可在顶栏头像的「偏好设置 → 显示时区」中手动修改。任务列表、运行预览、日志日期、数值曲线和今日统计使用该时区。修改显示时区后，已有 Cron 仍按创建时指定的运行时区执行，固定间隔仍按实际经过的时间计算。

直接调用 API 时，`schedule_timezone` 支持 IANA 时区名（如 `Asia/Shanghai`、`America/New_York`）、`UTC` 与旧写法 `UTC+08:00`。创建时省略表示 UTC，更新时省略会保留原运行时区。固定间隔支持 `every 30s` 和 `每 2 分钟` 等写法。

它盯住的是你指定的字段，不是整页哈希。页面变化、接口断言和短时压测是三种内置任务。抓取默认直连，也可以按任务指定代理，协议为 http、https、socks5 或 socks5h。页面清洗默认用 XPath、CSS、正则、JSONPath、Markdown、过滤器和内置函数，这些结果是稳定的。模型清洗和浏览器工具可选，没有配置时会明确失败。内容监控可以勾选常用预设标签。`GET /api/tools` 列出其他程序可以调用的接口。403、429、验证码、空正文、空提取和超时都是一等结果，不会被悄悄写成「没有变化」。

自托管默认是社区用法。把自己部署的服务设为 `EDITION=hosted` 时，设置页会标成托管服务，便于打开模型清洗和浏览器工具。本仓库不处理付款。模型清洗读取抓取器环境变量 `STARWATCH_AI_ENDPOINT`，请求体是 `{"instruction","text"}`，响应要是 `{"values":["..."]}`。可选的 `STARWATCH_AI_TOKEN` 只放在环境变量里。

## 架构

```mermaid
flowchart LR
  UI["前端 Vue"] --> Scheduler["调度器"]
  Scheduler --> Mongo[("MongoDB")]
  Scheduler -->|"POST /fetch"| Fetcher["抓取器"]
  Fetcher --> Target["目标页面或接口"]
  Scheduler --> Notify["Webhook / 站内通知"]
```

- **调度器**保存任务、按 cron 领取到期任务、调用抓取器，并把运行记录、快照和通知写入 MongoDB。它自己不抓页面。
- **抓取器**没有数据库。`POST /fetch` 按任务选择的请求器和代理发请求，返回状态、耗时、响应头、正文和错误类型。压测的那一批请求也在这里执行。
- **前端**负责任务、运行记录、差异、通知和插件目录。开发时把 `/api` 代理到调度器；容器里由 Nginx 反代。

调度器按单副本设计。领取任务使用原子更新，但请只运行一个调度器，避免重复触发。

抓取器会访问你填写的任意 `http`/`https` 地址。请把它放在单独的网络里，不要让它能碰到内网管理接口。

## 用 Docker Compose 启动

需要 Docker，以及能拉取 `mongo:9.0.4`、`python:3.15-slim`、`node:22-alpine` 和 `nginx:1.28-alpine`。

```bash
docker compose up --build
```

| 服务 | 地址 |
| --- | --- |
| 前端 | http://localhost:5173 |
| 调度器 | http://localhost:8080 |
| 抓取器 | http://localhost:8081 |
| MongoDB | localhost:27017 |

打开前端，新建内容监控，依次确认请求、提取字段、设置计划。启用定时运行后，GET 和 HEAD 默认勾选「创建后立即采集一次」，其他请求方法可手动勾选。点击「保存并立即采集」后，星哨会重新发起一次正式请求，原计划不变。例如每隔 24 小时运行的任务会在创建时采集一次，约 24 小时后再采集。

取消勾选后，首次采集会等到下次定时运行。「仅保存任务」和编辑已有配置不会触发首次采集。接口探活和压力测试沿用定时或手动运行。通过 API 创建并启用内容监控时，可用 `POST /api/tasks?run_on_create=true` 在创建后立即采集，省略该参数时只保存任务。

检测对象可选 HTML、JSON 或纯文本。HTML 可以用 `markdown` 提取器和 CSS 元素选择器（如 `body`、`article`）转成 Markdown，保留标题、列表、图片和链接，并根据最终页面地址补全相对 URL。JSON 可以用 JSONPath 的 `$` 监控整个响应，也可以只选择指定字段。

### 查看监控状态和趋势

任务列表直接展示最近 36 次运行的状态条和前两个整数指标的小图，未配置整数时显示响应耗时。点击小图展开对应指标，也可以同时展开多个任务的「运行动态」。在「总览」可以切换任务。

状态条从左到右由旧到新，绿色表示正常，蓝色表示内容变化，红色表示异常。展开后悬停可读时间、结果、HTTP 状态码和耗时，点击可进入日志。手机上先点色块，再点「查看详情」。

点击列表的「趋势」、总览的「完整曲线」或日志中的「查看数值趋势」进入任务详情。每个整数指标单独展示，只有一个样本时显示数值和采集时间。展开「采集明细」可按时间核对多个指标。没有整数指标的任务显示运行记录和响应耗时。要修改请求、提取规则或计划，请点「编辑配置」。

### 公开监控

任务默认私有。登录后，在任务列表或详情页点击「分享」，核对要公开的指标后点「确认公开」。任何人都可以通过「公开监控」目录（`/public`）或复制的链接查看任务名称、类型、状态、近期运行时间、结果、HTTP 状态码、耗时和当前整数指标的历史曲线。公开前请检查名称和数值是否适合公开。只有所有者可以编辑、运行、删除或取消公开。

公开页面不展示请求地址、参数、凭据、错误详情、原始响应和文本提取结果。点击「已公开」中的「取消公开」后，目录移除该任务，原链接无法再读取数据。

### 运行日志与响应正文

每次运行都保留时间、结果、HTTP 状态码、耗时和提取结果，未取得的字段显示为「—」。今日统计、运行记录和耗时曲线均可使用正常和异常记录。整数曲线从独立的样本中读取。

在任务的「基本信息」中设置「原始响应正文」。内容监控在「设置计划」这一步显示该选项。选项仅决定提取前的响应正文如何保存，更改只影响之后的运行。

| 选项 | 正常运行的正文 | 失败、超时、拦截、空内容等异常的正文 |
| --- | --- | --- |
| 永久保留（默认） | 长期保存 | 长期保存 |
| 保留 30 天 | 运行结束 30 天后由调度器清除正文 | 长期保存 |
| 仅保留异常正文 | 不保存正文 | 长期保存 |

在「运行记录」按任务名称、结果和日期筛选，逐条勾选或全选本页，点击「删除所选」并确认。手动删除会永久移除所选日志、正文和对应历史提取结果，包括明确选中的异常日志。数值曲线、最新对比快照及站内通知独立保留。

单次响应正文最多保存 20 万字符，超过时会标记截断。请定期检查磁盘容量并备份 MongoDB。

升级到此版本时，调度器启动后会移除旧版在 `runs` 和 `notifications` 上创建的 `created_at_ttl` 过期索引，同时移除会清除整条记录的 `selected_run_expiry` 索引。已设置的 30 天到期时间仅用于清除正文。旧的 `RUN_RETENTION_DAYS` 和 `NOTIFICATION_RETENTION_DAYS` 配置不再生效。升级前已过期删除的数据只能从已有备份恢复。

升级时调度器会从现有运行记录自动补入已采集的整数样本，不会重复记点。进入运行详情，可分别选择对比前、对比后的历史版本，并加载更早记录。逐行对比用绿色表示新增、红色表示删除、黄色表示修改。自动对比和通知可单独关闭。手动比较使用仍保留的提取结果。

配置都来自环境变量，示例见 [`.env.example`](.env.example)。Compose 文件里已经写好容器之间的地址。不要把密钥写进仓库。

## 本地开发

Python 3.15 和 [uv](https://docs.astral.sh/uv/)：

```bash
uv sync
uv run --package starwatch-fetcher starwatch-fetcher
```

另一个终端启动调度器。没有 MongoDB 时可以用内存存储做试验，重启后数据会消失：

```bash
REPOSITORY_BACKEND=memory uv run --package starwatch-scheduler starwatch-scheduler
```

正式数据请把 `REPOSITORY_BACKEND` 留为 `mongo`，并先启动 MongoDB 9。

前端使用 Vue 3、Vuetify 4 和 Tailwind CSS 4。页面按需导入 Vuetify 组件，中文、浅色与深色主题及控件默认值集中在 `frontend/src/lib/vuetify.ts`。布局与响应式适配使用 Tailwind，公共控件样式见 `frontend/src/styles/controls.css`。

使用 Node.js 22 在本地启动前端。

```bash
cd frontend
npm ci
npm run dev
```

开发服务器在 http://localhost:5173 ，并把 `/api` 转到 `STARWATCH_API_PROXY`（默认 `http://127.0.0.1:8080`）。

检查：

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
cd frontend && npm test && npm run lint && npm run typecheck && npm run build
```

## 怎么加一个请求器或代理

槽位是协议加注册表。内置实现先注册；安装包里的入口点如果名字已经存在，不会覆盖 `httpx`、`direct` 这些内置名字。

请求器实现 `execute(spec, proxy)`，并提供 `name`、`description`、`implemented`。代理还要实现 `validate(params)` 和 `resolve(params)`。`implemented = False` 可以先占住名字：任务能保存，运行时会明确失败，而不是假装成功。

在你自己的包里：

```python
from starwatch_core.classify import ProxyChoice, RawExchange
from starwatch_core.schemas import RequestSpec


class MineRequester:
    name = "mine"
    description = "我的请求器。"
    implemented = True

    async def execute(self, spec: RequestSpec, proxy: ProxyChoice) -> RawExchange: ...


def build_mine() -> MineRequester:
    return MineRequester()
```

然后在该包的 `pyproject.toml` 注册入口点：

```toml
[project.entry-points."starwatch.requesters"]
mine = "my_package.requester:build_mine"

[project.entry-points."starwatch.proxies"]
mine-pool = "my_package.proxy:build_mine_pool"
```

把包安装进调度器和抓取器的环境。两边启动时都会读取入口点。任务里把请求器或代理的名字选成 `mine` 即可。

代理参数约定：

| 提供者 | 参数 |
| --- | --- |
| `direct` | 无 |
| `static` | `url`，或 `scheme`、`server`、`port`，可选 `username`、`password`。`scheme` 为 `http`、`https`、`socks5`、`socks5h`。`socks` 按 `socks5` 处理 |
| `rotating` | `urls`，上述协议的 URL 数组，进程内轮询 |
| `pool_api` | 存根。约定 `GET {endpoint}` 返回 `{"proxy": "http://ip:port"}` |

外部代理池目前只保留这个槽位。接入你自己的池时实现 `ProxyProvider.resolve`，不要在未实现时退回直连。

提取器入口组是 `starwatch.extractors`，通知是 `starwatch.notifiers`，任务类型是 `starwatch.task_handlers`。

## 任务结果

| 结果 | 含义 |
| --- | --- |
| `baseline` | 网页监控第一次成功提取，只建立快照 |
| `changed` / `unchanged` | 和上一份成功快照相比 |
| `success` | 接口探活通过，或压测全部成功 |
| `failure` | 断言失败、服务端错误，或压测结果混合 |
| `blocked` | 403、429 或验证码 |
| `empty` | 正文为空，或提取结果为空。快照不会被替换 |
| `timeout` | 超时 |

站内通知在「变化 / 失败 / 拦截」时写入。Webhook 是否送达另记一笔，失败不会回滚这次运行。邮件通知仍是存根。

当前可用的请求器是 requests、httpx 和 curl_cffi；curl_cffi 使用 Chrome TLS 指纹。
Playwright、DrissionPage 和 browser 仍是明确失败的存根。

## 请求调试台

打开前端的「请求调试台」（`/debug`），无需创建定时任务：

1. 粘贴 URL 或 cURL（bash / POSIX），点击「导入请求」。
2. 编辑方法、查询参数、Headers、Cookies 和 JSON／表单／原文数据体。
3. 勾选 requests、httpx、curl_cffi，点击「分别试跑」。每个库独立会话、各发送一次。
4. 查看状态码、耗时、正文、响应头和错误；「链接」页将 HTML 链接转绝对地址并去重，可导出 TXT。
5. 「Python 代码」按当前编辑配置生成代码，可复制或下载；运行导出代码前安装对应库。
6. 点「转为监控」。成功的试跑样本会直接进入「提取字段」。返回「确认请求」可以编辑参数并重新试跑。切换到 JSON 后，点击响应字段即可生成 JSONPath，选择文本或整数，再点「验证提取」。
7. 在「设置计划」选择采集频率。由调试台转入的任务默认只保存，打开「保存后按计划自动运行」后可选择是否立即采集一次。

HTTP 成功不代表拿到了目标内容，需要检查正文；验证码和 403、429 会分类显示。
调试最多选择 3 个库，单库配置超时上限 30 秒；正文预览最多 200000 字符、链接最多 1000 条，截断时会提示。
cURL 只作文本解析，未知参数明确报错，不执行 shell、不读取 `@文件`，暂不支持 multipart 文件上传。
未编辑时保留 URL 与表单原有编码和重复键；编辑后重建编码。重复请求头暂需合并后再导入。
试跑会将请求配置按用户写入 MongoDB。同一配置和请求库组合只记一次，不保存调试响应。点「请求历史」可一键导入或删除。
自动保存会过滤 Cookie、认证头及常见敏感字段。自定义字段和原文可能仍有敏感信息，请在试跑前检查。恢复后按需补填已过滤的值。
TLS 校验默认开启，证书失败会返回错误；关闭校验会影响请求安全，应按目标环境配置可信证书。

### 示例 · 每天记录 B 站粉丝数和关注数

1. 在「请求调试台 → 监控模板」打开 B 站模板（`/pages/new?template=bilibili`），输入公开账号 UID 并点「试跑并提取」。
2. 核对 `$.data.follower` 和 `$.data.following` 的值。两个字段已设为整数，默认按账号时区每天 09:00 采集。确认计划后点「保存并立即采集」。试跑仅供预览，首次正式采集成功后，详情页会自动显示两项数值。若遇到超时，可打开「运行日志」检查原因，或点「立即采集」重试。
3. 每次成功采集都会产生数据点，包括数值不变的情况。曲线数值和采集时间单独存入 MongoDB 的 `metric_samples`，不设过期时间。可选择近 1 个月、近 3 个月、近 1 年或全部历史，切换范围只影响显示。
4. 复用其他公开 HTTPS GET 接口时，在「设置计划 → 保存为模板并分享」选一个查询参数并生成链接。模板只保留接口、请求库、参数名、显示名称和 JSONPath 规则。使用者需自行填写参数，其余参数和请求头都会移除。可从「监控模板」取消分享。

调试与模板接口在 `/api/debug` 下，数值样本从 `GET /api/tasks/{task_id}/metrics` 读取。接口模型见 `/docs`。

## 许可

MIT，见 [LICENSE](LICENSE)。
