<script setup lang="ts">
import {
  Check,
  Clock,
  Code2,
  Cpu,
  Filter,
  FlaskConical,
  Gauge,
  GitCompareArrows,
  Globe,
  Play,
  ShieldCheck,
  X,
} from '@lucide/vue'
import { computed, ref } from 'vue'

const activeStage = ref(0)
const activeTab = ref<'diff' | 'anti-bot' | 'debug' | 'load'>('diff')
const scanning = ref(false)

const stages = [
  {
    step: '01',
    name: '有状态调度器 Scheduler',
    tag: 'Cron + 自然语义 + 原子抢锁',
    icon: Clock,
    summary:
      '支持标准五段 Cron 以及 every 30s、每 2 分钟等自然间隔。基于 MongoDB findOneAndUpdate 原子抢占与非阻塞后台协程池，单个慢任务绝不阻塞高频巡检。',
    spec: 'SCHEDULE: "every 30s" | LOCK: atomic CAS | POOL: non-blocking Semaphore(8)',
  },
  {
    step: '02',
    name: '无状态抓取器 Fetcher',
    tag: '计算存储隔离 + SSRF 防火墙',
    icon: ShieldCheck,
    summary:
      '抓取节点不直连数据库，可独立水平扩展或置于隔离网络。内置 DNS/IP 级 SSRF 防护墙，默认拦截回环、RFC1918 私网与 169.254.169.254 云元数据探测（含 302 重定向二次校验）。',
    spec: 'POST /fetch -> Stateless Worker | SSRF_GUARD: block loopback/private/link-local',
  },
  {
    step: '03',
    name: '多指纹引擎 & 代理路由',
    tag: 'requests / httpx / curl_cffi',
    icon: Globe,
    summary:
      '内置三大真实请求引擎，curl_cffi 原生模拟 Chrome TLS 指纹（JA3/JA4 & HTTP/2）。按任务配置直连、HTTP/HTTPS/SOCKS5/SOCKS5h 静态代理或轮询代理池，密码与敏感头全程脱敏。',
    spec: 'ENGINE: curl_cffi (Chrome TLS) | PROXY: socks5h://***@edge-pool:1080',
  },
  {
    step: '04',
    name: '确定性提取与清洗管道',
    tag: 'CSS / XPath / JSONPath / Markdown',
    icon: Filter,
    summary:
      '精准锚定目标字段而非整页哈希。支持 CSS、XPath、JSONPath、正则、安全内置函数（trim / digits / collapse_space）以及 HTML 区域转 Markdown 并自动补全相对图片与链接。',
    spec: 'PIPELINE: css(".price") | trim | digits -> ["7299"] | markdown("article")',
  },
  {
    step: '05',
    name: '诚实状态机 & 版本对比',
    tag: '零误报 + 任意历史快照 Diff',
    icon: GitCompareArrows,
    summary:
      '将 403、429、验证码、空正文、空提取、超时全部建模为一等公民结果，绝不悄悄记为「无变化」，更不会污染上一份干净基线。每次成功提取均永久留档，支持任意两版逐行对比与 Webhook 推送。',
    spec: 'OUTCOME: baseline | changed | unchanged | blocked | empty | timeout | failure',
  },
]

const currentStage = computed(() => stages[activeStage.value] ?? stages[0]!)

function triggerScan(tab?: 'diff' | 'anti-bot' | 'debug' | 'load') {
  if (tab) activeTab.value = tab
  scanning.value = true
  window.setTimeout(() => {
    scanning.value = false
  }, 620)
}
</script>

<template>
  <section id="principle" class="lp-section">
    <div class="lp-container">
      <div class="lp-sec-head">
        <span class="lp-eyebrow"><Cpu :size="14" /> ARCHITECTURE & PRINCIPLE</span>
        <h2>解耦式五阶探测引擎，把「诚实」写进底层状态机</h2>
        <p>
          大多数网页监控工具只做整页 HTML 哈希：动态时间戳一变就乱报，遇到 403
          或验证码页面甚至会把报错页当成新内容覆盖基线。星哨从架构根源解决了这一痛点。
        </p>
      </div>

      <!-- Animated 5-stage pipeline -->
      <div class="lp-pipeline-track" aria-label="五阶架构流水线">
        <div class="lp-wire" aria-hidden="true">
          <span class="lp-packet p1" />
          <span class="lp-packet p2" />
        </div>
        <button
          v-for="(item, index) in stages"
          :key="item.step"
          type="button"
          class="lp-stage-node"
          :class="{ active: index === activeStage }"
          @click="activeStage = index"
        >
          <span class="lp-stage-num">{{ item.step }}</span>
          <span class="lp-stage-icon"><component :is="item.icon" :size="18" /></span>
          <strong>{{ item.name }}</strong>
          <small>{{ item.tag }}</small>
        </button>
      </div>

      <div class="lp-stage-detail">
        <div class="lp-stage-copy">
          <span class="lp-stage-chip">STAGE {{ currentStage.step }} · {{ currentStage.tag }}</span>
          <h3>{{ currentStage.name }}</h3>
          <p>{{ currentStage.summary }}</p>
        </div>
        <div class="lp-stage-code">
          <code>{{ currentStage.spec }}</code>
        </div>
      </div>
    </div>
  </section>

  <!-- Interactive Live Sandbox -->
  <section id="sandbox" class="lp-section lp-section-alt">
    <div class="lp-container">
      <div class="lp-sec-head">
        <span class="lp-eyebrow"><FlaskConical :size="14" /> INTERACTIVE SANDBOX</span>
        <h2>在线交互探测沙盘：点击切换四大实战场景</h2>
        <p>
          无需登录即可直观预览星哨在字段提取、反爬保护、多库请求调试与接口微压测下的真实工作流。
        </p>
      </div>

      <div class="lp-sandbox-card">
        <div class="lp-sandbox-bar">
          <div class="lp-sandbox-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              :aria-selected="activeTab === 'diff'"
              :class="{ active: activeTab === 'diff' }"
              @click="triggerScan('diff')"
            >
              <GitCompareArrows :size="15" /> 字段级版本 Diff
            </button>
            <button
              type="button"
              role="tab"
              :aria-selected="activeTab === 'anti-bot'"
              :class="{ active: activeTab === 'anti-bot' }"
              @click="triggerScan('anti-bot')"
            >
              <ShieldCheck :size="15" /> 验证码快照保护
            </button>
            <button
              type="button"
              role="tab"
              :aria-selected="activeTab === 'debug'"
              :class="{ active: activeTab === 'debug' }"
              @click="triggerScan('debug')"
            >
              <Code2 :size="15" /> 三引擎请求调试台
            </button>
            <button
              type="button"
              role="tab"
              :aria-selected="activeTab === 'load'"
              :class="{ active: activeTab === 'load' }"
              @click="triggerScan('load')"
            >
              <Gauge :size="15" /> 接口断言 & 微压测
            </button>
          </div>

          <button class="lp-scan-btn" type="button" @click="triggerScan()">
            <Play :size="13" />
            <span>{{ scanning ? '正在脉冲扫描…' : '重放脉冲扫描' }}</span>
          </button>
        </div>

        <div class="lp-sandbox-body" :class="{ scanning }">
          <div class="lp-scan-beam" aria-hidden="true" />

          <!-- Tab 1: Field Diff -->
          <div v-if="activeTab === 'diff'" class="lp-sim-grid">
            <div class="lp-sim-pane">
              <div class="lp-pane-title">
                <span>提取规则配置（忽略全页广告与动态时间戳）</span>
                <span class="lp-chip-cyan">TARGET: HTML</span>
              </div>
              <pre class="lp-code-block">
[规则 1] 字段: 价格    | CSS: .sku-price::text | 清洗: trim
[规则 2] 字段: 库存状态 | CSS: .stock-tag::text | 清洗: collapse_space
[规则 3] 字段: 更新说明 | Markdown: article.release-note (自动补全相对链接)</pre>
              <p class="lp-pane-note">
                页面底部的推荐流、随机 CSRF Token、访客计数器每秒都在变，但星哨只锁定您声明的 3
                个业务字段。
              </p>
            </div>

            <div class="lp-sim-pane">
              <div class="lp-pane-title">
                <span>历史版本对比（v14 基线 vs v15 当前）</span>
                <span class="lp-chip-emerald">OUTCOME: CHANGED</span>
              </div>
              <div class="lp-diff-box">
                <div class="lp-diff-line unchanged">
                  <span>1</span><span>产品：NVIDIA RTX 5090 开发者版</span>
                </div>
                <div class="lp-diff-line removed"><span>2</span><span>− 价格：¥ 16,999</span></div>
                <div class="lp-diff-line added">
                  <span>2</span><span>+ 价格：¥ 14,999（限时直降）</span>
                </div>
                <div class="lp-diff-line modified">
                  <span>3</span><span>~ 库存状态：现货充足 → 仅剩最后 4 件</span>
                </div>
              </div>
            </div>
          </div>

          <!-- Tab 2: Anti-bot snapshot protection -->
          <div v-else-if="activeTab === 'anti-bot'" class="lp-sim-grid">
            <div class="lp-sim-pane lp-pane-bad">
              <div class="lp-pane-title">
                <span>传统整页哈希监控工具</span>
                <span class="lp-chip-rose"><X :size="12" /> 致命误报 + 快照污染</span>
              </div>
              <ul class="lp-compare-list">
                <li>目标站点偶发返回 HTTP 200 + Cloudflare「Just a moment...」盾页</li>
                <li>传统工具计算整页 Hash 不一致，立刻误发「网页内容更新！」告警</li>
                <li>更糟糕的是把验证码 HTML 存为新基线；下一轮恢复正常时再次误报</li>
              </ul>
            </div>

            <div class="lp-sim-pane lp-pane-good">
              <div class="lp-pane-title">
                <span>星哨 StarWatch 诚实状态机</span>
                <span class="lp-chip-amber"><Check :size="12" /> BLOCKED · 基线完好</span>
              </div>
              <ul class="lp-compare-list">
                <li>特征扫描器即时识别 cf-turnstile / g-recaptcha / 403 / 429 与空提取</li>
                <li>本次运行诚实标记为 <code>blocked (captcha)</code>，可单独路由到风控告警</li>
                <li>
                  <strong>严格锁死上一份成功快照 v14</strong>，待站点解封或切换代理后无缝续接对比
                </li>
              </ul>
            </div>
          </div>

          <!-- Tab 3: Request Lab -->
          <div v-else-if="activeTab === 'debug'" class="lp-sim-grid">
            <div class="lp-sim-pane">
              <div class="lp-pane-title">
                <span>粘贴浏览器 cURL 一键解析（零任务写入）</span>
                <span class="lp-chip-cyan">REQUEST LAB /debug</span>
              </div>
              <pre class="lp-code-block">
$ curl 'https://protected.shop.io/api/v2/quote?sku=8848' \
  -H 'Accept: application/json' \
  -H 'X-Client-Channel: web' --max-time 10</pre>
              <p class="lp-pane-note">
                纯文本 AST 解析（不调起 Shell、不读本机文件），保留原始 %20
                编码与重复参数，支持一键导出可运行 Python 代码或直接带入新建监控表单。
              </p>
            </div>

            <div class="lp-sim-pane">
              <div class="lp-pane-title">
                <span>三大请求库并发试跑比武</span>
                <span class="lp-chip-emerald">独立会话实测</span>
              </div>
              <div class="lp-engine-rows">
                <div class="lp-engine-row">
                  <code>requests</code>
                  <span class="lp-chip-rose">403 Forbidden · TLS 指纹被拒</span>
                  <span>89 ms</span>
                </div>
                <div class="lp-engine-row">
                  <code>httpx</code>
                  <span class="lp-chip-amber">200 Challenge · 返回验证码页</span>
                  <span>64 ms</span>
                </div>
                <div class="lp-engine-row highlight">
                  <code>curl_cffi</code>
                  <span class="lp-chip-emerald">200 OK · Chrome 指纹拿到真实 JSON</span>
                  <span>41 ms</span>
                </div>
              </div>
            </div>
          </div>

          <!-- Tab 4: API Check & Micro Load Test -->
          <div v-else class="lp-sim-grid">
            <div class="lp-sim-pane">
              <div class="lp-pane-title">
                <span>多维接口探活断言（API Check）</span>
                <span class="lp-chip-emerald">ALL 4 PASSED</span>
              </div>
              <div class="lp-assert-list">
                <div><Check :size="14" /> <code>status == 200</code> <span>实测 200</span></div>
                <div>
                  <Check :size="14" /> <code>latency_ms &lt;= 150</code> <span>实测 28.4 ms</span>
                </div>
                <div>
                  <Check :size="14" /> <code>jsonpath $.data.ready == true</code>
                  <span>匹配成功</span>
                </div>
                <div>
                  <Check :size="14" /> <code>header content-type 含 json</code>
                  <span>application/json</span>
                </div>
              </div>
            </div>

            <div class="lp-sim-pane">
              <div class="lp-pane-title">
                <span>有界饱和微压测（20 并发 · 200 请求）</span>
                <span class="lp-chip-cyan">P50 21ms / P95 54ms</span>
              </div>
              <div class="lp-bars">
                <div class="lp-bar-item">
                  <span>HTTP 200</span>
                  <div class="lp-bar-track"><i style="width: 98%" /></div>
                  <strong>196</strong>
                </div>
                <div class="lp-bar-item">
                  <span>HTTP 429</span>
                  <div class="lp-bar-track warn"><i style="width: 8%" /></div>
                  <strong>4</strong>
                </div>
                <div class="lp-bar-item">
                  <span>P50 延迟</span>
                  <div class="lp-bar-track"><i style="width: 26%" /></div>
                  <strong>21ms</strong>
                </div>
                <div class="lp-bar-item">
                  <span>P95 延迟</span>
                  <div class="lp-bar-track"><i style="width: 54%" /></div>
                  <strong>54ms</strong>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.lp-section {
  position: relative;
  padding: 78px 0;
}

.lp-section-alt {
  background: linear-gradient(
    180deg,
    transparent 0%,
    color-mix(in srgb, var(--lp-surface, #0b1428) 65%, transparent) 50%,
    transparent 100%
  );
}

.lp-container {
  max-width: 1220px;
  margin: 0 auto;
  padding: 0 24px;
}

.lp-sec-head {
  max-width: 720px;
  margin: 0 auto 44px;
  text-align: center;
}

.lp-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 12px;
  border-radius: 999px;
  border: 1px solid rgb(56 189 248 / 28%);
  background: rgb(6 182 212 / 10%);
  color: #38bdf8;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.lp-sec-head h2 {
  margin: 14px 0 12px;
  font-size: clamp(24px, 3vw, 36px);
  font-weight: 800;
  color: var(--lp-ink, #f8fafc);
  letter-spacing: -0.02em;
}

.lp-sec-head p {
  margin: 0;
  color: var(--lp-muted, #94a3b8);
  font-size: 15px;
  line-height: 1.7;
}

/* Pipeline */
.lp-pipeline-track {
  position: relative;
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 20px;
}

.lp-wire {
  position: absolute;
  top: 48px;
  right: 8%;
  left: 8%;
  height: 2px;
  background: rgb(56 189 248 / 20%);
  overflow: hidden;
  z-index: 0;
}

.lp-packet {
  position: absolute;
  top: -1px;
  left: -18%;
  width: 90px;
  height: 4px;
  border-radius: 999px;
  background: linear-gradient(90deg, transparent, #22d3ee, #818cf8, transparent);
  animation: packet-flow 3.6s linear infinite;
}
.lp-packet.p2 {
  animation-delay: 1.8s;
}

@keyframes packet-flow {
  from {
    left: -18%;
  }
  to {
    left: 105%;
  }
}

.lp-stage-node {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
  padding: 16px;
  border-radius: 16px;
  border: 1px solid var(--lp-border, rgb(148 163 184 / 16%));
  background: var(--lp-card, rgb(11 19 36 / 88%));
  backdrop-filter: blur(12px);
  text-align: left;
  color: var(--lp-ink-2, #cbd5e1);
  transition:
    transform 220ms ease,
    border-color 220ms ease,
    box-shadow 220ms ease;
}

.lp-stage-node:hover {
  transform: translateY(-3px);
  border-color: rgb(56 189 248 / 45%);
}

.lp-stage-node.active {
  border-color: #06b6d4;
  background: linear-gradient(155deg, rgb(6 182 212 / 16%), var(--lp-card, rgb(15 23 42 / 92%)));
  box-shadow: 0 0 28px rgb(6 182 212 / 18%);
}

.lp-stage-num {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
  font-weight: 700;
  color: #38bdf8;
}

.lp-stage-icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 10px;
  background: rgb(6 182 212 / 14%);
  color: #22d3ee;
}

.lp-stage-node strong {
  font-size: 14px;
  color: var(--lp-ink, #f1f5f9);
}

.lp-stage-node small {
  color: var(--lp-muted, #64748b);
  font-size: 12px;
}

.lp-stage-detail {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  padding: 22px 24px;
  border-radius: 18px;
  border: 1px solid rgb(56 189 248 / 28%);
  background: var(--lp-card, rgb(13 24 46 / 92%));
  box-shadow: 0 12px 32px rgb(15 23 42 / 10%);
}

.lp-stage-copy {
  flex: 1;
  min-width: 280px;
}

.lp-stage-chip {
  color: #0891b2;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.06em;
}
:global([data-theme='dark']) .lp-stage-chip {
  color: #22d3ee;
}

.lp-stage-copy h3 {
  margin: 6px 0 8px;
  font-size: 19px;
  color: var(--lp-ink, #f8fafc);
}

.lp-stage-copy p {
  margin: 0;
  color: var(--lp-muted, #94a3b8);
  line-height: 1.68;
}

.lp-stage-code {
  padding: 14px 18px;
  border-radius: 12px;
  border: 1px solid rgb(56 189 248 / 24%);
  background: rgb(2 6 23 / 72%);
  color: #67e8f9;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12px;
}

/* Interactive Sandbox */
.lp-sandbox-card {
  border-radius: 20px;
  border: 1px solid rgb(56 189 248 / 28%);
  background: var(--lp-card);
  box-shadow:
    0 20px 50px rgb(15 23 42 / 12%),
    0 0 36px rgb(6 182 212 / 8%);
  overflow: hidden;
}

.lp-sandbox-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--lp-border);
  background: var(--lp-surface-deep);
}

.lp-sandbox-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.lp-sandbox-tabs button {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 36px;
  padding: 0 14px;
  border-radius: 10px;
  border: 1px solid transparent;
  background: transparent;
  color: #94a3b8;
  font-size: 13px;
  font-weight: 600;
  transition: all 180ms ease;
}

.lp-sandbox-tabs button:hover {
  color: #e2e8f0;
  background: rgb(148 163 184 / 10%);
}

.lp-sandbox-tabs button.active {
  border-color: rgb(34 211 238 / 45%);
  background: rgb(6 182 212 / 16%);
  color: #67e8f9;
  box-shadow: 0 0 18px rgb(6 182 212 / 20%);
}

.lp-scan-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid rgb(56 189 248 / 35%);
  background: rgb(6 182 212 / 12%);
  color: #67e8f9;
  font-size: 12px;
  font-weight: 650;
}

.lp-sandbox-body {
  position: relative;
  overflow: hidden;
  padding: 24px;
}

.lp-scan-beam {
  position: absolute;
  top: 0;
  bottom: 0;
  left: -30%;
  width: 28%;
  background: linear-gradient(90deg, transparent, rgb(34 211 238 / 18%), transparent);
  pointer-events: none;
  opacity: 0;
}

.lp-sandbox-body.scanning .lp-scan-beam {
  opacity: 1;
  animation: beam-sweep 600ms ease-out;
}

@keyframes beam-sweep {
  from {
    left: -30%;
  }
  to {
    left: 110%;
  }
}

.lp-sim-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.lp-sim-pane {
  padding: 18px;
  border-radius: 14px;
  border: 1px solid var(--lp-border);
  background: var(--lp-surface);
}

.lp-pane-bad {
  border-color: rgb(244 63 94 / 32%);
  background: linear-gradient(160deg, rgb(244 63 94 / 8%), var(--lp-surface));
}

.lp-pane-good {
  border-color: rgb(16 185 129 / 36%);
  background: linear-gradient(160deg, rgb(16 185 129 / 10%), var(--lp-surface));
}

.lp-pane-title {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 14px;
  font-size: 13px;
  font-weight: 700;
  color: var(--lp-ink);
}

.lp-chip-cyan,
.lp-chip-emerald,
.lp-chip-amber,
.lp-chip-rose {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 9px;
  border-radius: 999px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
  font-weight: 700;
}
.lp-chip-cyan {
  background: rgb(6 182 212 / 16%);
  color: #22d3ee;
}
.lp-chip-emerald {
  background: rgb(16 185 129 / 16%);
  color: #34d399;
}
.lp-chip-amber {
  background: rgb(245 158 11 / 16%);
  color: #fbbf24;
}
.lp-chip-rose {
  background: rgb(244 63 94 / 16%);
  color: #fb7185;
}

.lp-code-block {
  margin: 0;
  padding: 12px 14px;
  border-radius: 10px;
  border: 1px solid rgb(148 163 184 / 14%);
  background: rgb(2 6 23 / 78%);
  color: #a5f3fc;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12px;
  line-height: 1.65;
  overflow-x: auto;
}

.lp-pane-note {
  margin: 12px 0 0;
  color: #94a3b8;
  font-size: 12.5px;
  line-height: 1.6;
}

.lp-diff-box {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12.5px;
}

.lp-diff-line {
  display: grid;
  grid-template-columns: 24px 1fr;
  padding: 7px 10px;
  border-radius: 8px;
}
.lp-diff-line.unchanged {
  background: rgb(2 6 23 / 50%);
  color: #94a3b8;
}
.lp-diff-line.removed {
  background: rgb(244 63 94 / 16%);
  color: #fda4af;
}
.lp-diff-line.added {
  background: rgb(16 185 129 / 18%);
  color: #6ee7b7;
}
.lp-diff-line.modified {
  background: rgb(245 158 11 / 16%);
  color: #fcd34d;
}

.lp-compare-list {
  margin: 0;
  padding-left: 18px;
  color: var(--lp-ink-2);
  font-size: 13px;
  line-height: 1.75;
}
.lp-compare-list li + li {
  margin-top: 8px;
}

.lp-engine-rows {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.lp-engine-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid var(--lp-border);
  background: var(--lp-card);
  color: var(--lp-ink-2);
  font-size: 12.5px;
}
.lp-engine-row.highlight {
  border-color: rgb(16 185 129 / 45%);
  background: rgb(16 185 129 / 10%);
}

.lp-assert-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
}
.lp-assert-list > div {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 11px;
  border-radius: 9px;
  border: 1px solid var(--lp-border);
  background: var(--lp-card);
  color: #10b981;
  font-size: 12.5px;
}
.lp-assert-list code {
  color: var(--lp-ink);
}
.lp-assert-list span {
  margin-left: auto;
  color: var(--lp-muted);
  font-size: 12px;
}

.lp-bars {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.lp-bar-item {
  display: grid;
  grid-template-columns: 76px 1fr 48px;
  align-items: center;
  gap: 10px;
  font-size: 12.5px;
  color: var(--lp-ink-2);
}
.lp-bar-track {
  height: 8px;
  border-radius: 999px;
  background: rgb(148 163 184 / 18%);
  overflow: hidden;
}
.lp-bar-track i {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #06b6d4, #3b82f6);
}
.lp-bar-track.warn i {
  background: linear-gradient(90deg, #f59e0b, #f43f5e);
}
.lp-bar-item strong {
  text-align: right;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  color: var(--lp-ink);
}

@media (max-width: 980px) {
  .lp-pipeline-track {
    grid-template-columns: 1fr;
  }
  .lp-wire {
    display: none;
  }
  .lp-sim-grid {
    grid-template-columns: 1fr;
  }
}
</style>
