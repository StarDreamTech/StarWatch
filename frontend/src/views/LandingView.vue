<script setup lang="ts">
import {
  ArrowRight,
  Blocks,
  Bot,
  Check,
  ChevronDown,
  Code2,
  Crown,
  ExternalLink,
  FileCode2,
  HelpCircle,
  Lock,
  LogIn,
  Radar,
  Server,
  Sparkles,
  Star,
  Zap,
} from '@lucide/vue'
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import OrbitalHero from '@/components/landing/OrbitalHero.vue'
import SandboxAndPipeline from '@/components/landing/SandboxAndPipeline.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

const billingCycle = ref<'monthly' | 'yearly'>('yearly')
const openFaq = ref<number>(0)

const canEnterConsole = computed(() => !auth.authEnabled || auth.isAuthenticated)

function handlePrimaryAction() {
  if (canEnterConsole.value) {
    void router.push('/')
    return
  }
  auth.login('/')
}

function scrollToId(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' })
}

function onCardPointerMove(event: MouseEvent) {
  const target = event.currentTarget as HTMLElement | null
  if (!target) return
  const rect = target.getBoundingClientRect()
  target.style.setProperty('--mx', `${event.clientX - rect.left}px`)
  target.style.setProperty('--my', `${event.clientY - rect.top}px`)
}

const bentoFeatures = [
  {
    icon: Zap,
    tag: 'SCHEDULING',
    title: '五段 Cron 与自然语义双模调度',
    desc: '既能写标准 5 段 Cron，也能直接写 every 30s、every 1 minute、每 2 分钟。按配置时区精准推进，内置失效锁自动回收。',
  },
  {
    icon: Code2,
    tag: 'REQUEST LAB',
    title: '零落库请求调试台 & 代码生成',
    desc: '粘贴 URL 或浏览器 cURL 即刻解析，一次并发试跑 requests / httpx / curl_cffi，一键导出可运行 Python 脚本或转为正式监控。',
  },
  {
    icon: FileCode2,
    tag: 'MARKDOWN & DIFF',
    title: 'HTML 智能转 Markdown 与版本时光机',
    desc: '保留标题、列表、图片与超链接结构，自动根据最终跳转地址补全相对 URL；任意挑选两次历史提取进行逐行红绿黄对比。',
  },
  {
    icon: Lock,
    tag: 'ZERO-TRUST SECURITY',
    title: 'SSRF 边界防御 & 敏感凭据脱敏',
    desc: '抓取器与 Webhook 默认拦截私网及云元数据 IP；代理密码、Authorization 与 Cookie 对外一律脱敏为 ********，编辑留空自动保原值。',
  },
  {
    icon: Blocks,
    tag: 'PLUGIN SLOTS',
    title: 'Python Entry-Points 插件化扩展',
    desc: '请求器、代理池、提取器、通知通道与任务处理器五大槽位全部协议化，安装自定义 Python 包即可无侵入热挂载自有代理池或清洗器。',
  },
  {
    icon: Bot,
    tag: 'AGENT READY',
    title: '原生 AI Agent 调用面 (/api/tools)',
    desc: '内置 GET /api/tools 自描述接口清单，方便外部 AI Agent、自动化脚本或工作流编排器直接创建巡检、触发试跑与读取快照。',
  },
]

const comparisonRows = [
  { label: '部署与维护方式', community: '自有服务器 Docker Compose', starter: '星梦云免运维即开即用', pro: '星梦云高优集群 + 专属配额' },
  { label: '账号与权限隔离', community: '本地免登或自行配置 OAuth', starter: '星梦启航 OAuth 2.0 多租户隔离', pro: '星梦账号 + Pro/Max VIP 权益互通' },
  { label: '活跃监控任务上限', community: '不限（取决于自有硬件）', starter: '最多 20 个活跃任务', pro: '最多 200 个活跃任务' },
  { label: '最短巡检时间粒度', community: '5 秒（环境变量可控）', starter: '1 分钟', pro: '15 秒高频秒级巡检' },
  { label: '三引擎请求调试台 (/debug)', community: '完整支持', starter: '完整支持', pro: '完整支持 + 更高并发槽位' },
  { label: '提取管道 (CSS/XPath/JSONPath/MD)', community: '全量内置稳定提取器', starter: '全量内置稳定提取器', pro: '全量内置 + 可选 AI 语义清洗' },
  { label: '短时饱和微压测 (Load Test)', community: '支持（受本机带宽限制）', starter: '基础探活与小批量验证', pro: '最高 50 并发 / 100 QPS 压测' },
  { label: '历史快照与运行记录保留', community: '默认 30 天 TTL（可自定义）', starter: '30 天自动归档与版本对比', pro: '90 天长周期版本时光机' },
]

const faqs = [
  {
    q: '为什么星哨坚持「字段级提取对比」，而不是整页 HTML 哈希？',
    a: '现代网页几乎都带有动态 CSRF Token、广告推荐流、相对时间戳或随机脚本参数。整页哈希会引发海量无效告警；星哨让您用 CSS、XPath、JSONPath、正则或 Markdown 锁定真正关心的价格、库存、公告或接口字段，并内置预设标签一键生成规则，信噪比提升一个数量级。',
  },
  {
    q: '目标网站返回 403、429 或 Cloudflare 验证码时，会把我的历史快照覆盖掉吗？',
    a: '绝不会。星哨将 403、429、主流验证码特征（Turnstile / reCAPTCHA / hCaptcha）、空响应体、空提取结果与超时全部作为独立结果（blocked / empty / timeout），既不会谎称「没有变化」，也绝不会污染上一份干净快照。您可以单独订阅「拦截 / 失败」告警及时切换 curl_cffi 或代理。',
  },
  {
    q: '请求调试台（/debug）导入 cURL 安全吗？会不会在后台执行 Shell？',
    a: '完全不执行任何 Shell，也不读取 @本地文件。星哨在核心库中实现了严格的纯文本词法解析器，遇到未知危险参数会直接返回 422 提示；调试过程零数据库写入，试跑满意后可一键生成 Python 代码或带入监控表单。',
  },
  {
    q: '云托管版如何登录？需要单独注册星哨账号吗？',
    a: '无需单独注册！星哨已原生接入「星梦启航 OAuth 2.0（PKCE S256）」统一身份认证，直接用您的星梦账号一键授权即可登录，所有任务、运行记录与站内通知均按账号严格隔离。如果您倾向完全私有化，也可以基于 MIT 协议用 Docker Compose 自托管部署。',
  },
  {
    q: '历史运行正文会不会把服务器磁盘撑满？',
    a: '不会。星哨对单次保存正文实施有界截断保护，并在 MongoDB 层自动维护可配置的 TTL 过期清理索引（默认保留 30 天），在 4C4G 轻量云主机上也能长期稳定运行。',
  },
]
</script>

<template>
  <div class="lp-root">
    <!-- Floating Section Anchor Bar (below unified .sdt-bar) -->
    <div class="lp-subbar">
      <div class="lp-subbar-inner">
        <div class="lp-brand">
          <span class="lp-brand-mark"><Star :size="15" /></span>
          <span class="lp-brand-text">
            <strong>星哨 StarWatch</strong>
            <small>ORBITAL MONITOR</small>
          </span>
        </div>

        <nav class="lp-nav-links" aria-label="介绍章节导航">
          <a href="#principle" @click.prevent="scrollToId('principle')">架构原理</a>
          <a href="#sandbox" @click.prevent="scrollToId('sandbox')">实时沙盘</a>
          <a href="#features" @click.prevent="scrollToId('features')">核心能力</a>
          <a href="#pricing" @click.prevent="scrollToId('pricing')">定价方案</a>
          <a href="#faq" @click.prevent="scrollToId('faq')">常见问题</a>
          <a
            href="https://github.com/StarDreamTech/StarWatch"
            target="_blank"
            rel="noopener noreferrer"
          >
            GitHub <ExternalLink :size="12" />
          </a>
        </nav>

        <button
          v-if="!canEnterConsole"
          class="lp-nav-cta"
          type="button"
          :disabled="!auth.oauthConfigured"
          @click="handlePrimaryAction"
        >
          <LogIn :size="14" />
          <span>立即开启监控</span>
        </button>
        <button v-else class="lp-nav-cta" type="button" @click="handlePrimaryAction">
          <Radar :size="14" />
          <span>工作台总览</span>
        </button>
      </div>
    </div>

    <main id="top">
      <!-- Section 1: Hero + Canvas Starfield + Orbital Radar -->
      <OrbitalHero
        :can-enter-console="canEnterConsole"
        :oauth-configured="auth.oauthConfigured"
        :error-message="auth.error"
        @primary-action="handlePrimaryAction"
        @scroll-sandbox="scrollToId('sandbox')"
      />

      <!-- Section 2 & 3: 5-Stage Architecture Pipeline & Interactive Sandbox -->
      <SandboxAndPipeline />

      <!-- Section 4: 6-Card Bento Grid with Mouse Spotlight -->
      <section id="features" class="lp-section">
        <div class="lp-container">
          <div class="lp-sec-head">
            <span class="lp-eyebrow"><Sparkles :size="14" /> CAPABILITY MATRIX</span>
            <h2>专为实战监控打磨的六大工程细节</h2>
            <p>不堆砌华而不实的噱头，每一项特性都直击爬虫工程师与运维团队的日常高频痛点。</p>
          </div>

          <div class="lp-bento-grid">
            <article
              v-for="item in bentoFeatures"
              :key="item.title"
              class="lp-bento-card"
              @mousemove="onCardPointerMove"
            >
              <div class="lp-bento-top">
                <span class="lp-bento-icon"><component :is="item.icon" :size="20" /></span>
                <span class="lp-bento-tag">{{ item.tag }}</span>
              </div>
              <h3>{{ item.title }}</h3>
              <p>{{ item.desc }}</p>
            </article>
          </div>
        </div>
      </section>

      <!-- Section 5: Pricing & Self-Hosted Comparison -->
      <section id="pricing" class="lp-section lp-pricing-sec">
        <div class="lp-container">
          <div class="lp-sec-head">
            <span class="lp-eyebrow"><Crown :size="14" /> PRICING & EDITIONS</span>
            <h2>开源自托管永久免费，星梦云托管即开即用</h2>
            <p>代码基于 MIT 协议完全开源；不想折腾服务器与数据库？直接用星梦启航账号一键登录云托管实例。</p>

            <div class="lp-billing-toggle" role="group" aria-label="计费周期">
              <button
                type="button"
                :class="{ active: billingCycle === 'monthly' }"
                @click="billingCycle = 'monthly'"
              >
                按月计费
              </button>
              <button
                type="button"
                :class="{ active: billingCycle === 'yearly' }"
                @click="billingCycle = 'yearly'"
              >
                按年计费 <em>省 20%</em>
              </button>
            </div>
          </div>

          <div class="lp-price-grid">
            <!-- Tier 1: Self-hosted -->
            <article class="lp-price-card">
              <div class="lp-price-head">
                <span class="lp-tier-tag"><Server :size="13" /> COMMUNITY 开源版</span>
                <h3>私有自托管</h3>
                <p>适合拥有自有服务器或内网环境、追求极致可控的技术团队。</p>
              </div>
              <div class="lp-price-num">
                <strong>¥0</strong>
                <span>/ 永久开源 · MIT 许可</span>
              </div>
              <ul class="lp-price-features">
                <li><Check :size="15" /> Docker Compose 四容器一键拉起</li>
                <li><Check :size="15" /> 活跃监控任务数与频率无软件限制</li>
                <li><Check :size="15" /> 完整 CSS / XPath / JSONPath / Markdown 提取</li>
                <li><Check :size="15" /> requests / httpx / curl_cffi 三引擎调试台</li>
                <li><Check :size="15" /> Python entry-points 插件槽位自由扩展</li>
                <li><Check :size="15" /> 支持内网私有接口监控（可配置开关）</li>
              </ul>
              <a
                class="lp-tier-btn ghost"
                href="https://github.com/StarDreamTech/StarWatch"
                target="_blank"
                rel="noopener noreferrer"
              >
                <span>获取开源源码与部署文档</span>
                <ExternalLink :size="15" />
              </a>
            </article>

            <!-- Tier 2: Cloud Starter (Featured) -->
            <article class="lp-price-card featured">
              <div class="lp-beam-badge">当前开放 · 推荐首选</div>
              <div class="lp-price-head">
                <span class="lp-tier-tag cyan"><Star :size="13" /> STARDREAM CLOUD</span>
                <h3>星梦云 · 启航版</h3>
                <p>免服务器运维，使用星梦启航统一账号免注册直接开启定时巡检。</p>
              </div>
              <div class="lp-price-num">
                <strong>¥0</strong>
                <span>/ 星梦账号直登即用</span>
              </div>
              <ul class="lp-price-features">
                <li><Check :size="15" /> 星梦 OAuth 2.0 (PKCE) 独立账号数据隔离</li>
                <li><Check :size="15" /> 最多 <strong>20 个</strong> 活跃定时监控任务</li>
                <li><Check :size="15" /> 最短 <strong>1 分钟</strong> 巡检调度周期</li>
                <li><Check :size="15" /> 在线请求调试台 + cURL 一键转监控 / Python</li>
                <li><Check :size="15" /> 30 天历史提取留档与任意两版逐行 Diff</li>
                <li><Check :size="15" /> 站内消息中心 + 自定义 HTTP Webhook 推送</li>
              </ul>
              <button class="lp-tier-btn primary" type="button" @click="handlePrimaryAction">
                <span>{{ canEnterConsole ? '立即进入控制台' : '使用星梦账号免费开启' }}</span>
                <ArrowRight :size="15" />
              </button>
            </article>

            <!-- Tier 3: Cloud Pro -->
            <article class="lp-price-card">
              <div class="lp-price-head">
                <span class="lp-tier-tag violet"><Crown :size="13" /> PRO SENTINEL</span>
                <h3>星梦云 · 领航版 Pro</h3>
                <p>面向高频秒级盯盘、大规模竞品情报追踪与接口压测的进阶方案。</p>
              </div>
              <div class="lp-price-num">
                <strong>¥{{ billingCycle === 'yearly' ? 23 : 29 }}</strong>
                <span>/ 月 {{ billingCycle === 'yearly' ? '（年付 ¥276 · 星梦 VIP 互通）' : '（星梦 Pro/Max VIP 互通）' }}</span>
              </div>
              <ul class="lp-price-features">
                <li><Check :size="15" /> 包含启航版全部能力与多租户安全保护</li>
                <li><Check :size="15" /> 扩容至 <strong>200 个</strong> 活跃监控任务</li>
                <li><Check :size="15" /> 解锁最短 <strong>15 秒</strong> 秒级高频巡检</li>
                <li><Check :size="15" /> 解锁 50 并发 / 100 QPS 短时饱和微压测</li>
                <li><Check :size="15" /> 可选接入 AI 智能语义清洗与动态渲染槽位</li>
                <li><Check :size="15" /> 90 天长周期快照时光机与高优调度通道</li>
              </ul>
              <button class="lp-tier-btn ghost" type="button" @click="handlePrimaryAction">
                <span>{{ canEnterConsole ? '在控制台查看权益' : '登录绑定星梦 VIP 权益' }}</span>
                <ArrowRight :size="15" />
              </button>
            </article>
          </div>

          <!-- Comparison Matrix -->
          <div class="lp-matrix-wrap">
            <table class="lp-matrix">
              <thead>
                <tr>
                  <th>核心指标与能力对比</th>
                  <th>Community 开源自托管</th>
                  <th class="hi">星梦云 · 启航版</th>
                  <th>星梦云 · 领航版 Pro</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in comparisonRows" :key="row.label">
                  <td>{{ row.label }}</td>
                  <td>{{ row.community }}</td>
                  <td class="hi">{{ row.starter }}</td>
                  <td>{{ row.pro }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- Section 6: FAQ -->
      <section id="faq" class="lp-section">
        <div class="lp-container lp-faq-container">
          <div class="lp-sec-head">
            <span class="lp-eyebrow"><HelpCircle :size="14" /> FAQ</span>
            <h2>常见问题解答</h2>
          </div>

          <div class="lp-faq-list">
            <article
              v-for="(item, idx) in faqs"
              :key="item.q"
              class="lp-faq-item"
              :class="{ open: openFaq === idx }"
            >
              <button
                type="button"
                class="lp-faq-q"
                :aria-expanded="openFaq === idx"
                @click="openFaq = openFaq === idx ? -1 : idx"
              >
                <span>{{ item.q }}</span>
                <ChevronDown :size="18" class="lp-faq-chevron" />
              </button>
              <p v-show="openFaq === idx" class="lp-faq-a">{{ item.a }}</p>
            </article>
          </div>
        </div>
      </section>

      <!-- Bottom Orbital Banner -->
      <section class="lp-final-cta">
        <div class="lp-container">
          <div class="lp-final-box">
            <h2>准备好把数字哨兵部署到你的关键业务上了吗？</h2>
            <p>无论是竞品价格异动、官网公告首发、API SLA 探活还是多指纹抓包调试，星哨 30 秒即可就位。</p>
            <div class="lp-final-btns">
              <button class="lp-btn-glow" type="button" @click="handlePrimaryAction">
                <Radar :size="17" />
                <span>{{ canEnterConsole ? '进入星哨控制台' : '使用星梦启航账号立即开始' }}</span>
                <ArrowRight :size="16" />
              </button>
              <a
                class="lp-btn-outline"
                href="https://stardreamfly.com"
                target="_blank"
                rel="noopener noreferrer"
              >
                <span>前往星梦启航主站</span>
                <ExternalLink :size="15" />
              </a>
            </div>
          </div>
        </div>
      </section>
    </main>

    <footer class="lp-footer">
      <div class="lp-container lp-footer-inner">
        <div class="lp-footer-brand">
          <span class="lp-brand-mark"><Star :size="15" /></span>
          <span><strong>星哨 StarWatch</strong> · 星梦科技 StarDreamTech 星空系列产品</span>
        </div>
        <div class="lp-footer-links">
          <a href="https://stardreamfly.com" target="_blank" rel="noopener noreferrer">星梦启航</a>
          <a href="https://tech.stardreamfly.com" target="_blank" rel="noopener noreferrer"
            >技术官网</a
          >
          <a
            href="https://learnspider.stardreamfly.com"
            target="_blank"
            rel="noopener noreferrer"
            >爬虫百战成神</a
          >
          <a
            href="https://github.com/StarDreamTech/StarWatch"
            target="_blank"
            rel="noopener noreferrer"
            >GitHub (MIT)</a
          >
        </div>
      </div>
    </footer>
  </div>
</template>

<style scoped>
.lp-root {
  --lp-bg: #040814;
  --lp-card: rgb(11 19 37 / 88%);
  --lp-card-featured: linear-gradient(165deg, rgb(12 29 56 / 95%), rgb(9 16 34 / 96%));
  --lp-surface: rgb(15 23 42 / 78%);
  --lp-surface-deep: rgb(2 6 23 / 62%);
  --lp-ink: #f8fafc;
  --lp-ink-2: #cbd5e1;
  --lp-muted: #94a3b8;
  --lp-border: rgb(148 163 184 / 16%);
  min-height: 100%;
  border-radius: 14px;
  background:
    radial-gradient(ellipse 75% 42% at 50% -8%, rgb(6 182 212 / 18%), transparent 68%),
    radial-gradient(ellipse 50% 35% at 88% 18%, rgb(99 102 241 / 14%), transparent 65%),
    var(--lp-bg);
  color: var(--lp-ink-2);
  overflow-x: hidden;
  transition: background-color 280ms ease, color 280ms ease;
}

:global([data-theme='light']) .lp-root {
  --lp-bg: #f4f7fc;
  --lp-card: rgb(255 255 255 / 92%);
  --lp-card-featured: linear-gradient(165deg, #ffffff, #eff8ff);
  --lp-surface: rgb(241 245 249 / 92%);
  --lp-surface-deep: rgb(241 245 249 / 90%);
  --lp-ink: #0f172a;
  --lp-ink-2: #334155;
  --lp-muted: #64748b;
  --lp-border: rgb(15 23 42 / 10%);
}

/* Subbar */
.lp-subbar {
  border-bottom: 1px solid var(--lp-border);
  background: color-mix(in srgb, var(--lp-bg) 78%, transparent);
  backdrop-filter: blur(14px);
}

.lp-subbar-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  max-width: 1220px;
  height: 52px;
  margin: 0 auto;
  padding: 0 24px;
}

.lp-brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  color: var(--lp-ink);
  text-decoration: none;
}

.lp-brand-mark {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 10px;
  background: linear-gradient(135deg, #06b6d4 0%, #3b82f6 60%, #8b5cf6 100%);
  color: #fff;
  box-shadow: 0 0 22px rgb(6 182 212 / 48%);
}

.lp-brand-text strong {
  display: block;
  font-size: 16px;
  line-height: 1.15;
}

.lp-brand-text small {
  display: block;
  color: #38bdf8;
  font-size: 10px;
  letter-spacing: 0.14em;
}

.lp-nav-links {
  display: flex;
  align-items: center;
  gap: 24px;
}

.lp-nav-links a {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: #94a3b8;
  font-size: 13.5px;
  font-weight: 550;
  text-decoration: none;
  transition: color 180ms ease;
}

.lp-nav-links a:hover {
  color: #67e8f9;
}

.lp-nav-cta {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 38px;
  padding: 0 16px;
  border-radius: 10px;
  border: 1px solid rgb(103 232 249 / 36%);
  background: linear-gradient(135deg, #06b6d4 0%, #2563eb 100%);
  color: #fff;
  font-size: 13.5px;
  font-weight: 700;
  box-shadow: 0 0 20px rgb(6 182 212 / 35%);
  transition: transform 180ms ease, box-shadow 180ms ease;
}

.lp-nav-cta:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 0 28px rgb(34 211 238 / 55%);
}

/* Shared Section Layout */
.lp-section {
  padding: 78px 0;
}

.lp-container {
  max-width: 1220px;
  margin: 0 auto;
  padding: 0 24px;
}

.lp-sec-head {
  max-width: 720px;
  margin: 0 auto 46px;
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
  color: var(--lp-ink);
  letter-spacing: -0.02em;
}

.lp-sec-head p {
  margin: 0;
  color: var(--lp-muted);
  font-size: 15px;
  line-height: 1.7;
}

/* Bento Grid with Mouse Spotlight */
.lp-bento-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
}

.lp-bento-card {
  --mx: 50%;
  --my: 50%;
  position: relative;
  overflow: hidden;
  padding: 24px;
  border-radius: 18px;
  border: 1px solid var(--lp-border);
  background:
    radial-gradient(
      320px circle at var(--mx) var(--my),
      rgb(34 211 238 / 13%),
      transparent 70%
    ),
    var(--lp-card);
  box-shadow: 0 8px 28px rgb(15 23 42 / 6%);
  transition:
    transform 240ms cubic-bezier(0.22, 1, 0.36, 1),
    border-color 240ms ease,
    box-shadow 240ms ease;
}

.lp-bento-card:hover {
  transform: translateY(-4px);
  border-color: rgb(34 211 238 / 45%);
  box-shadow: 0 18px 42px rgb(6 182 212 / 14%);
}

.lp-bento-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.lp-bento-icon {
  display: grid;
  place-items: center;
  width: 42px;
  height: 42px;
  border-radius: 12px;
  border: 1px solid rgb(34 211 238 / 28%);
  background: rgb(6 182 212 / 14%);
  color: #22d3ee;
}

.lp-bento-tag {
  color: #475569;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.06em;
}

.lp-bento-card h3 {
  margin: 0 0 10px;
  font-size: 17px;
  color: var(--lp-ink);
}

.lp-bento-card p {
  margin: 0;
  color: var(--lp-muted);
  font-size: 13.5px;
  line-height: 1.7;
}

/* Pricing */
.lp-pricing-sec {
  background:
    radial-gradient(ellipse 65% 45% at 50% 25%, rgb(37 99 235 / 10%), transparent 70%);
}

.lp-billing-toggle {
  display: inline-flex;
  gap: 4px;
  margin-top: 24px;
  padding: 4px;
  border-radius: 999px;
  border: 1px solid var(--lp-border);
  background: var(--lp-surface);
}

.lp-billing-toggle button {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 16px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: var(--lp-muted);
  font-size: 13px;
  font-weight: 650;
  transition: all 180ms ease;
}

.lp-billing-toggle button.active {
  background: linear-gradient(135deg, #06b6d4, #2563eb);
  color: #fff;
  box-shadow: 0 0 18px rgb(6 182 212 / 36%);
}

.lp-billing-toggle em {
  padding: 1px 7px;
  border-radius: 999px;
  background: rgb(16 185 129 / 22%);
  color: #10b981;
  font-style: normal;
  font-size: 11px;
}

.lp-price-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 20px;
  align-items: stretch;
}

.lp-price-card {
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 28px 26px;
  border-radius: 22px;
  border: 1px solid var(--lp-border);
  background: var(--lp-card);
  box-shadow: 0 10px 30px rgb(15 23 42 / 6%);
  transition: transform 240ms ease, border-color 240ms ease;
}

.lp-price-card:hover {
  transform: translateY(-4px);
  border-color: rgb(56 189 248 / 45%);
}

.lp-price-card.featured {
  border: 1.5px solid #06b6d4;
  background: var(--lp-card-featured);
  box-shadow:
    0 20px 50px rgb(6 182 212 / 16%),
    0 0 36px rgb(6 182 212 / 16%);
}

.lp-beam-badge {
  position: absolute;
  top: -13px;
  left: 50%;
  transform: translateX(-50%);
  padding: 4px 14px;
  border-radius: 999px;
  background: linear-gradient(135deg, #06b6d4, #3b82f6);
  color: #fff;
  font-size: 11.5px;
  font-weight: 750;
  box-shadow: 0 4px 16px rgb(6 182 212 / 48%);
  white-space: nowrap;
}

.lp-tier-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: #94a3b8;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.06em;
}
.lp-tier-tag.cyan {
  color: #22d3ee;
}
.lp-tier-tag.violet {
  color: #a78bfa;
}

.lp-price-head h3 {
  margin: 8px 0 8px;
  font-size: 22px;
  color: var(--lp-ink);
}

.lp-price-head p {
  margin: 0;
  color: var(--lp-muted);
  font-size: 13.5px;
  line-height: 1.6;
  min-height: 42px;
}

.lp-price-num {
  margin: 22px 0;
  padding: 16px 0;
  border-top: 1px solid var(--lp-border);
  border-bottom: 1px solid var(--lp-border);
}

.lp-price-num strong {
  font-size: 38px;
  font-weight: 850;
  color: var(--lp-ink);
  font-variant-numeric: tabular-nums;
}

.lp-price-num span {
  margin-left: 6px;
  color: var(--lp-muted);
  font-size: 12.5px;
}

.lp-price-features {
  flex: 1;
  list-style: none;
  margin: 0 0 24px;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 11px;
  color: var(--lp-ink-2);
  font-size: 13.5px;
}

.lp-price-features li {
  display: flex;
  align-items: flex-start;
  gap: 9px;
}

.lp-price-features svg {
  flex: none;
  margin-top: 3px;
  color: #22d3ee;
}

.lp-tier-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 100%;
  height: 44px;
  border-radius: 12px;
  font-size: 14px;
  font-weight: 700;
  text-decoration: none;
  transition: all 200ms ease;
}

.lp-tier-btn.primary {
  border: 1px solid rgb(165 243 252 / 35%);
  background: linear-gradient(135deg, #06b6d4 0%, #2563eb 100%);
  color: #fff;
  box-shadow: 0 0 24px rgb(6 182 212 / 38%);
}

.lp-tier-btn.primary:hover {
  transform: translateY(-2px);
  box-shadow: 0 0 32px rgb(34 211 238 / 58%);
}

.lp-tier-btn.ghost {
  border: 1px solid var(--lp-border);
  background: var(--lp-surface);
  color: var(--lp-ink);
}

.lp-tier-btn.ghost:hover {
  border-color: rgb(56 189 248 / 50%);
  background: rgb(6 182 212 / 12%);
}

/* Comparison Matrix */
.lp-matrix-wrap {
  margin-top: 36px;
  overflow-x: auto;
  border-radius: 18px;
  border: 1px solid var(--lp-border);
  background: var(--lp-card);
}

.lp-matrix {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
}

.lp-matrix th,
.lp-matrix td {
  padding: 13px 16px;
  text-align: left;
  border-bottom: 1px solid var(--lp-border);
}

.lp-matrix th {
  color: var(--lp-ink);
  font-weight: 750;
  background: var(--lp-surface-deep);
}

.lp-matrix td:first-child {
  color: var(--lp-ink-2);
  font-weight: 600;
}

.lp-matrix td {
  color: var(--lp-muted);
}

.lp-matrix .hi {
  background: rgb(6 182 212 / 9%);
  color: #0891b2;
}
:global([data-theme='dark']) .lp-matrix .hi {
  color: #67e8f9;
}

/* FAQ */
.lp-faq-container {
  max-width: 860px;
}

.lp-faq-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.lp-faq-item {
  border-radius: 14px;
  border: 1px solid var(--lp-border);
  background: var(--lp-card);
  transition: border-color 200ms ease;
}

.lp-faq-item.open {
  border-color: rgb(34 211 238 / 45%);
}

.lp-faq-q {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  padding: 18px 20px;
  border: 0;
  background: transparent;
  color: var(--lp-ink);
  font-size: 15px;
  font-weight: 650;
  text-align: left;
}

.lp-faq-chevron {
  flex: none;
  color: #06b6d4;
  transition: transform 200ms ease;
}

.lp-faq-item.open .lp-faq-chevron {
  transform: rotate(180deg);
}

.lp-faq-a {
  margin: 0;
  padding: 0 20px 18px;
  color: var(--lp-muted);
  font-size: 14px;
  line-height: 1.75;
}

/* Final CTA & Footer */
.lp-final-cta {
  padding: 24px 0 76px;
}

.lp-final-box {
  padding: 46px 32px;
  border-radius: 24px;
  border: 1px solid rgb(56 189 248 / 32%);
  background:
    radial-gradient(circle at 50% 0%, rgb(6 182 212 / 18%), transparent 68%),
    var(--lp-card);
  text-align: center;
  box-shadow: 0 18px 46px rgb(15 23 42 / 12%);
}

.lp-final-box h2 {
  margin: 0 0 12px;
  font-size: clamp(22px, 2.8vw, 32px);
  color: var(--lp-ink);
}

.lp-final-box p {
  margin: 0 auto 26px;
  max-width: 620px;
  color: var(--lp-muted);
}

.lp-final-btns {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 14px;
}

.lp-btn-glow {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  height: 46px;
  padding: 0 24px;
  border-radius: 12px;
  border: 1px solid rgb(165 243 252 / 35%);
  background: linear-gradient(135deg, #06b6d4 0%, #2563eb 60%, #7c3aed 100%);
  color: #fff;
  font-size: 15px;
  font-weight: 700;
  box-shadow: 0 0 28px rgb(6 182 212 / 40%);
  transition: transform 200ms ease, box-shadow 200ms ease;
}

.lp-btn-glow:hover {
  transform: translateY(-2px);
  box-shadow: 0 0 38px rgb(34 211 238 / 60%);
}

.lp-btn-outline {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 46px;
  padding: 0 20px;
  border-radius: 12px;
  border: 1px solid var(--lp-border);
  background: var(--lp-surface);
  color: var(--lp-ink);
  font-size: 14.5px;
  font-weight: 600;
  text-decoration: none;
  transition: border-color 200ms ease, background 200ms ease;
}

.lp-btn-outline:hover {
  border-color: rgb(34 211 238 / 52%);
  background: rgb(6 182 212 / 12%);
}

.lp-footer {
  border-top: 1px solid var(--lp-border);
  padding: 24px 0 32px;
  background: var(--lp-surface-deep);
}

.lp-footer-inner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  color: var(--lp-muted);
  font-size: 13px;
}

.lp-footer-brand {
  display: flex;
  align-items: center;
  gap: 10px;
}

.lp-footer-brand strong {
  color: var(--lp-ink);
}

.lp-footer-links {
  display: flex;
  flex-wrap: wrap;
  gap: 20px;
}

.lp-footer-links a {
  color: #94a3b8;
  text-decoration: none;
}

.lp-footer-links a:hover {
  color: #67e8f9;
}

@media (max-width: 980px) {
  .lp-nav-links {
    display: none;
  }
  .lp-bento-grid,
  .lp-price-grid {
    grid-template-columns: 1fr;
  }
}
</style>
