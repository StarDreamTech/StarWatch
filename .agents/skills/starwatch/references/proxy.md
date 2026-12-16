# 代理

已核实。任务的 `proxy.provider` 仍是 `direct`、`static`、`rotating`、`pool_api`。`pool_api` 仍是未实现槽位。

`static` 接受 `url`，或 `scheme`/`type`、`server`/`host`、`port`，可选 `username`、`password`。非空 `url` 优先。协议为 `http`、`https`、`socks5`、`socks5h`；`socks` 按 `socks5`。实现在 `backend/core/src/starwatch_core/proxies.py`。请求器把解析出的 URL 交给 httpx，见 `backend/core/src/starwatch_core/requesters.py`。

运行记录上的 `proxy_label` 会藏起账号。任务参数里仍保存密码，供下次抓取使用。

任务表单的「请求器与代理」由 `frontend/src/components/common/RequestTransport.vue` 渲染，支持分项填写或改填 URL。插件选项和草稿转换在 `frontend/src/lib/taskDraft.ts`。 `[2026-12-15 | Codex | GPT-6]`

说明文字只写上述协议名。`README.md` 首段和代理参数表已按这个口径写。

验证：`uv run pytest` 44 项通过。本地页面新建内容监控，选 `static` 和 `socks5h`，保存后编辑页回显协议、服务器、端口和用户名。未知协议的接口返回 422。未对真实上游地址走通一次带代理的抓取。

[2026-11-28 | OpenBot | Grok 4.7]
