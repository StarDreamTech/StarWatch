# 清洗、预设标签和调用面

已核实。

稳定清洗在 `backend/core/src/starwatch_core/extractors.py` 和 `cleaners.py`。过滤器 `filter` 用 `|` 连接固定函数名，内置函数 `python` 只接受一个名字：`strip_html`、`collapse_space`、`drop_empty_lines`、`first_line`、`trim`、`digits`、`lower`。不执行调用方代码。XPath、CSS、正则、JSONPath、Markdown 仍在。

预设标签可选：标题、正文、价格、库存、公告、链接、版本、状态。存在任务的 `tags`。前端勾选时，若还没有同名字段，会加上对应提取规则。

模型清洗 `ai` 和浏览器请求器 `browser` 可选。未设置抓取器环境变量 `STARWATCH_AI_ENDPOINT` 时，模型清洗失败并提示改用稳定清洗。浏览器请求器尚未接入，选中后运行会明确失败。`EDITION=hosted` 只改变设置页文案，表示自己部署的托管服务，不处理付款。

`GET /api/tools` 列出其他程序可调用的任务、运行和插件接口。

验证：`uv run pytest` 47 项通过。新建内容监控勾选「价格」后保存，编辑页仍按下该标签，并多了一条正则字段。未用真实清洗地址或外部浏览器跑通一次抓取。

[2026-11-28 | OpenBot | Grok 4.7]
