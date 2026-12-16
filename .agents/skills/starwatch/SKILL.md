---
name: starwatch
description: StarWatch 项目知识库。处理本仓库的开发、配置、验证或运维任务前先读，并按维护规则同步已核实进展。
---

# StarWatch 项目知识库

## 项目概览

星哨 StarWatch — **[项目介绍 / Project site](https://stardreamtech.github.io/projects/starwatch/)** `[2026-11-26 | T3 Code / Antigravity | Gemini 4 Neon | 4ccf7163]`

## 关键约定

- 星哨前端使用 **Vue 3 + Vuetify 4 + Tailwind CSS 4**。交互组件从 `vuetify/components/组件名` 按需导入，主题和默认值集中在 `frontend/src/lib/vuetify.ts`。布局、间距和响应式使用 Tailwind，详见 `references/debugging.md`。 `[2026-12-15 | Codex | GPT-6]`
- 仅记录已核实事实与源码/配置路径；讨论中或未验证事项标「待定」。
- 细节按主题拆到同目录 `references/`，不在 `SKILL.md` 堆叠长文或复制大段代码。
- 每次新增或修订进展时，附带 Agent 留痕标记 `[YYYY-MM-DD | <Agent/宿主> | <模型> | <可选短会话ID>]`。
- 不写入密钥、Token、Cookie 或隐私信息；更新文档不代表授权提交、推送或部署。

## 资料索引

- 项目说明与入口：见仓库根目录 `README.md`。
- 代理协议与任务表单：见 [references/proxy.md](references/proxy.md)。 `[2026-11-28 | OpenBot | Grok 4.7]`
- 清洗、预设标签和调用面：见 [references/cleaning.md](references/cleaning.md)。 `[2026-11-28 | OpenBot | Grok 4.7]`
- 监控总览、列表预览、公开监控、正文留存、请求调试台、历史、分步监控、整数曲线、模板与可视化定时计划见 [references/debugging.md](references/debugging.md)。 `[2026-12-16 | Codex | GPT-6]`
- 星梦 OAuth 2.0、多用户隔离、管理后台与线上加固：见 [references/auth-review.md](references/auth-review.md)。 `[2026-12-13 | Antigravity | Gemini 4 Neon | 127563a4]`
