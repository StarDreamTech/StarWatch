<script setup lang="ts">
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  FlaskConical,
  LogIn,
  Radar,
  ShieldAlert,
  Sparkles,
} from '@lucide/vue'
import { onMounted, onUnmounted, ref } from 'vue'

const props = defineProps<{
  canEnterConsole: boolean
  oauthConfigured: boolean
  errorMessage?: string
}>()

const emit = defineEmits<{
  primaryAction: []
  scrollSandbox: []
}>()

const canvasRef = ref<HTMLCanvasElement | null>(null)
const activeLogIndex = ref(0)

interface StarDot {
  x: number
  y: number
  r: number
  vx: number
  vy: number
  alpha: number
  twinkle: number
}

const liveProbes = [
  {
    id: 'p1',
    target: 'store.example.com/gpu-rtx',
    engine: 'curl_cffi · Chrome TLS',
    badge: '内容变化',
    tone: 'emerald',
    detail: '字段 [价格] ¥ 7,999 → ¥ 7,299 · [库存] 有货',
    latency: '42 ms',
  },
  {
    id: 'p2',
    target: 'ticket.portal.io/api/drop',
    engine: 'httpx · socks5h 轮询',
    badge: '拦截保护',
    tone: 'amber',
    detail: '识别 cf-turnstile 验证码，拒绝覆盖 v18 干净快照',
    latency: '68 ms',
  },
  {
    id: 'p3',
    target: 'api.stardreamfly.com/healthz',
    engine: 'httpx · 直连',
    badge: '断言通过',
    tone: 'cyan',
    detail: 'HTTP 200 · JSONPath $.status == "ok" · P95 < 80ms',
    latency: '19 ms',
  },
  {
    id: 'p4',
    target: 'docs.framework.dev/changelog',
    engine: 'requests · Markdown',
    badge: '版本建档',
    tone: 'blue',
    detail: '提取 article 转 Markdown，自动补全 14 处相对链接',
    latency: '55 ms',
  },
]

let rafId = 0
let logTimer = 0
let resizeHandler: (() => void) | null = null

onMounted(() => {
  logTimer = window.setInterval(() => {
    activeLogIndex.value = (activeLogIndex.value + 1) % liveProbes.length
  }, 2800)

  const canvas = canvasRef.value
  if (!canvas) return
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  let width = 0
  let height = 0
  const stars: StarDot[] = []

  const resize = () => {
    const rect = canvas.parentElement?.getBoundingClientRect()
    width = rect ? rect.width : window.innerWidth
    height = rect ? rect.height : 680
    const dpr = Math.min(window.devicePixelRatio || 1, 2)
    canvas.width = Math.floor(width * dpr)
    canvas.height = Math.floor(height * dpr)
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  }

  resize()
  for (let i = 0; i < 72; i += 1) {
    stars.push({
      x: Math.random() * width,
      y: Math.random() * height,
      r: Math.random() * 1.6 + 0.5,
      vx: (Math.random() - 0.5) * 0.22,
      vy: (Math.random() - 0.5) * 0.22,
      alpha: Math.random() * 0.65 + 0.25,
      twinkle: Math.random() * Math.PI * 2,
    })
  }

  const render = () => {
    ctx.clearRect(0, 0, width, height)
    for (let i = 0; i < stars.length; i += 1) {
      const s = stars[i]!
      s.x += s.vx
      s.y += s.vy
      s.twinkle += 0.025
      if (s.x < 0) s.x = width
      if (s.x > width) s.x = 0
      if (s.y < 0) s.y = height
      if (s.y > height) s.y = 0

      const a = s.alpha * (0.65 + 0.35 * Math.sin(s.twinkle))
      ctx.beginPath()
      ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2)
      ctx.fillStyle = `rgba(103, 232, 249, ${a.toFixed(3)})`
      ctx.fill()

      for (let j = i + 1; j < stars.length; j += 1) {
        const o = stars[j]!
        const dx = s.x - o.x
        const dy = s.y - o.y
        const dist = Math.hypot(dx, dy)
        if (dist < 110) {
          ctx.beginPath()
          ctx.moveTo(s.x, s.y)
          ctx.lineTo(o.x, o.y)
          ctx.strokeStyle = `rgba(56, 189, 248, ${((1 - dist / 110) * 0.14).toFixed(3)})`
          ctx.lineWidth = 0.7
          ctx.stroke()
        }
      }
    }
    rafId = window.requestAnimationFrame(render)
  }

  rafId = window.requestAnimationFrame(render)
  resizeHandler = resize
  window.addEventListener('resize', resize)
})

onUnmounted(() => {
  window.cancelAnimationFrame(rafId)
  window.clearInterval(logTimer)
  if (resizeHandler) window.removeEventListener('resize', resizeHandler)
})
</script>

<template>
  <section class="lp-hero">
    <canvas ref="canvasRef" class="lp-star-canvas" aria-hidden="true" />
    <div class="lp-cyber-grid" aria-hidden="true" />

    <div class="lp-container lp-hero-grid">
      <div class="lp-hero-copy">
        <div class="lp-pill">
          <span class="lp-ping-dot" />
          <Sparkles :size="14" />
          <span>STARWATCH ORBITAL SENTINEL · 轨道级数字哨兵</span>
        </div>

        <h1 class="lp-title">
          盯住每一个<span class="lp-gradient-text">关键字段</span><br />
          拒绝把拦截与空页伪装成无变化
        </h1>

        <p class="lp-subtitle">
          星哨（StarWatch）是专为开发者、增长团队与数据工程师打造的可自托管定时监控与请求调试平台。
          用自然语义或 Cron 驱动无状态多指纹抓取集群，精准提取页面/接口结构化差异，让每一次告警都真实可信。
        </p>

        <p v-if="props.errorMessage" class="lp-alert">{{ props.errorMessage }}</p>

        <div class="lp-cta-row">
          <button
            class="lp-btn-glow"
            type="button"
            :disabled="!props.canEnterConsole && !props.oauthConfigured"
            @click="emit('primaryAction')"
          >
            <LogIn v-if="!props.canEnterConsole" :size="17" />
            <Radar v-else :size="17" />
            <span>{{
              props.canEnterConsole
                ? '进入星哨控制台'
                : props.oauthConfigured
                  ? '使用星梦启航账号登录'
                  : '尚未配置星梦 OAuth'
            }}</span>
            <ArrowRight :size="16" />
          </button>

          <button class="lp-btn-outline" type="button" @click="emit('scrollSandbox')">
            <FlaskConical :size="16" />
            <span>体验实时探测沙盘</span>
          </button>
        </div>

        <div class="lp-metrics">
          <div class="lp-metric-item">
            <strong>5 秒</strong>
            <span>最短高频巡检粒度</span>
          </div>
          <div class="lp-metric-item">
            <strong>3 引擎</strong>
            <span>requests / httpx / Chrome TLS</span>
          </div>
          <div class="lp-metric-item">
            <strong>8 管道</strong>
            <span>CSS / XPath / JSONPath / MD</span>
          </div>
          <div class="lp-metric-item">
            <strong>0 污染</strong>
            <span>403 / 验证码绝不覆盖快照</span>
          </div>
        </div>
      </div>

      <div class="lp-hero-hud">
        <div class="lp-hud-card">
          <div class="lp-hud-header">
            <div class="lp-hud-dots">
              <i /><i /><i />
              <span>ORBITAL TELEMETRY · LIVE FEED</span>
            </div>
            <span class="lp-hud-live"><Activity :size="13" /> SCANNING</span>
          </div>

          <div class="lp-radar-stage">
            <div class="lp-radar-circle">
              <div class="lp-radar-ring r1" />
              <div class="lp-radar-ring r2" />
              <div class="lp-radar-ring r3" />
              <div class="lp-radar-crosshair h" />
              <div class="lp-radar-crosshair v" />
              <div class="lp-radar-sweep" />
              <span class="lp-blip b1" title="价格变化" />
              <span class="lp-blip b2 warn" title="验证码拦截保护" />
              <span class="lp-blip b3" title="接口健康" />
              <div class="lp-radar-core">
                <Radar :size="22" />
              </div>
            </div>
          </div>

          <div class="lp-feed-list">
            <article
              v-for="(item, idx) in liveProbes"
              :key="item.id"
              class="lp-feed-item"
              :class="{ active: idx === activeLogIndex }"
              :data-tone="item.tone"
            >
              <div class="lp-feed-top">
                <span class="lp-feed-target">{{ item.target }}</span>
                <span class="lp-feed-badge" :data-tone="item.tone">
                  <ShieldAlert v-if="item.tone === 'amber'" :size="12" />
                  <CheckCircle2 v-else :size="12" />
                  {{ item.badge }}
                </span>
              </div>
              <p class="lp-feed-detail">{{ item.detail }}</p>
              <div class="lp-feed-meta">
                <span>{{ item.engine }}</span>
                <span>{{ item.latency }}</span>
              </div>
            </article>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.lp-hero {
  position: relative;
  overflow: hidden;
  padding: 76px 0 68px;
}

.lp-star-canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 0;
}

.lp-cyber-grid {
  position: absolute;
  inset: auto -20% -35% -20%;
  height: 420px;
  background-image:
    linear-gradient(to right, rgb(6 182 212 / 14%) 1px, transparent 1px),
    linear-gradient(to bottom, rgb(59 130 246 / 14%) 1px, transparent 1px);
  background-size: 48px 48px;
  transform: perspective(650px) rotateX(62deg);
  mask-image: radial-gradient(ellipse 65% 60% at 50% 40%, #000 20%, transparent 78%);
  pointer-events: none;
  z-index: 0;
  animation: grid-drift 14s linear infinite;
}

@keyframes grid-drift {
  from {
    background-position: 0 0;
  }
  to {
    background-position: 0 48px;
  }
}

.lp-container {
  position: relative;
  z-index: 1;
  max-width: 1220px;
  margin: 0 auto;
  padding: 0 24px;
}

.lp-hero-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.95fr);
  gap: 44px;
  align-items: center;
}

.lp-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px;
  border-radius: 999px;
  border: 1px solid rgb(34 211 238 / 32%);
  background: rgb(6 182 212 / 10%);
  color: #67e8f9;
  font-size: 12px;
  font-weight: 650;
  letter-spacing: 0.06em;
  box-shadow: 0 0 24px rgb(6 182 212 / 18%);
}

.lp-ping-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #10b981;
  box-shadow: 0 0 0 0 rgb(16 185 129 / 70%);
  animation: ping-pulse 2s infinite;
}

@keyframes ping-pulse {
  70% {
    box-shadow: 0 0 0 9px rgb(16 185 129 / 0%);
  }
  100% {
    box-shadow: 0 0 0 0 rgb(16 185 129 / 0%);
  }
}

.lp-title {
  margin: 20px 0 16px;
  font-size: clamp(32px, 4.2vw, 52px);
  font-weight: 850;
  line-height: 1.16;
  letter-spacing: -0.025em;
  color: var(--lp-ink, #f8fafc);
}

.lp-gradient-text {
  background: linear-gradient(120deg, #22d3ee 0%, #60a5fa 50%, #a78bfa 100%);
  background-size: 200% auto;
  background-clip: text;
  -webkit-background-clip: text;
  color: transparent;
  animation: text-shimmer 5s linear infinite;
}

@keyframes text-shimmer {
  to {
    background-position: 200% center;
  }
}

.lp-subtitle {
  margin: 0 0 26px;
  max-width: 590px;
  color: var(--lp-muted, #94a3b8);
  font-size: 16px;
  line-height: 1.72;
}

.lp-alert {
  margin: 0 0 18px;
  padding: 10px 14px;
  border-radius: 10px;
  border: 1px solid rgb(244 63 94 / 40%);
  background: rgb(244 63 94 / 14%);
  color: #fda4af;
  font-size: 13px;
}

.lp-cta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  margin-bottom: 36px;
}

.lp-btn-glow {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 10px;
  height: 48px;
  padding: 0 24px;
  border: 1px solid rgb(165 243 252 / 35%);
  border-radius: 12px;
  background: linear-gradient(135deg, #06b6d4 0%, #2563eb 60%, #7c3aed 100%);
  color: #ffffff;
  font-size: 15px;
  font-weight: 700;
  box-shadow:
    0 0 28px rgb(6 182 212 / 42%),
    inset 0 1px 0 rgb(255 255 255 / 28%);
  transition:
    transform 220ms cubic-bezier(0.22, 1, 0.36, 1),
    box-shadow 220ms cubic-bezier(0.22, 1, 0.36, 1);
}

.lp-btn-glow:hover:not(:disabled) {
  transform: translateY(-2px) scale(1.01);
  box-shadow:
    0 0 38px rgb(34 211 238 / 62%),
    0 10px 24px rgb(37 99 235 / 38%);
}

.lp-btn-glow:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.lp-btn-outline {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  height: 48px;
  padding: 0 20px;
  border-radius: 12px;
  border: 1px solid var(--lp-border, rgb(148 163 184 / 26%));
  background: var(--lp-surface, rgb(15 23 42 / 65%));
  backdrop-filter: blur(12px);
  color: var(--lp-ink, #e2e8f0);
  font-size: 15px;
  font-weight: 600;
  transition:
    border-color 200ms ease,
    background 200ms ease,
    transform 200ms ease;
}

.lp-btn-outline:hover {
  border-color: rgb(34 211 238 / 55%);
  background: rgb(6 182 212 / 12%);
  transform: translateY(-2px);
}

.lp-metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  padding-top: 22px;
  border-top: 1px solid var(--lp-border, rgb(148 163 184 / 14%));
}

.lp-metric-item strong {
  display: block;
  font-size: 22px;
  font-weight: 800;
  color: var(--lp-ink, #f1f5f9);
  font-variant-numeric: tabular-nums;
}

.lp-metric-item span {
  display: block;
  margin-top: 3px;
  color: #64748b;
  font-size: 12px;
}

/* Orbital Radar HUD */
.lp-hud-card {
  position: relative;
  border-radius: 20px;
  border: 1px solid rgb(56 189 248 / 26%);
  background: linear-gradient(165deg, rgb(13 23 44 / 88%), rgb(7 12 26 / 92%));
  backdrop-filter: blur(20px);
  box-shadow:
    0 24px 60px rgb(0 0 0 / 58%),
    0 0 40px rgb(6 182 212 / 14%),
    inset 0 1px 0 rgb(255 255 255 / 8%);
  overflow: hidden;
}

.lp-hud-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border-bottom: 1px solid rgb(148 163 184 / 14%);
  background: rgb(2 6 23 / 45%);
}

.lp-hud-dots {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #94a3b8;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
  letter-spacing: 0.06em;
}

.lp-hud-dots i {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #334155;
}
.lp-hud-dots i:nth-child(1) {
  background: #f43f5e;
}
.lp-hud-dots i:nth-child(2) {
  background: #f59e0b;
}
.lp-hud-dots i:nth-child(3) {
  background: #10b981;
}

.lp-hud-live {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 9px;
  border-radius: 999px;
  background: rgb(16 185 129 / 14%);
  color: #34d399;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
  font-weight: 700;
}

.lp-radar-stage {
  display: grid;
  place-items: center;
  padding: 22px 16px 14px;
  background: radial-gradient(circle at center, rgb(6 182 212 / 12%) 0%, transparent 68%);
}

.lp-radar-circle {
  position: relative;
  width: 196px;
  height: 196px;
  border-radius: 50%;
  border: 1px solid rgb(34 211 238 / 32%);
  box-shadow:
    0 0 32px rgb(6 182 212 / 16%),
    inset 0 0 28px rgb(6 182 212 / 12%);
}

.lp-radar-ring {
  position: absolute;
  border-radius: 50%;
  border: 1px dashed rgb(56 189 248 / 22%);
}
.lp-radar-ring.r1 {
  inset: 24px;
}
.lp-radar-ring.r2 {
  inset: 50px;
}
.lp-radar-ring.r3 {
  inset: 74px;
}

.lp-radar-crosshair.h {
  position: absolute;
  top: 50%;
  right: 0;
  left: 0;
  height: 1px;
  background: rgb(56 189 248 / 16%);
}
.lp-radar-crosshair.v {
  position: absolute;
  top: 0;
  bottom: 0;
  left: 50%;
  width: 1px;
  background: rgb(56 189 248 / 16%);
}

.lp-radar-sweep {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background: conic-gradient(
    from 0deg,
    transparent 0deg,
    rgb(6 182 212 / 3%) 250deg,
    rgb(34 211 238 / 42%) 358deg,
    transparent 360deg
  );
  animation: radar-spin 3.8s linear infinite;
}

@keyframes radar-spin {
  to {
    transform: rotate(360deg);
  }
}

.lp-radar-core {
  position: absolute;
  inset: 50% auto auto 50%;
  transform: translate(-50%, -50%);
  display: grid;
  place-items: center;
  width: 42px;
  height: 42px;
  border-radius: 50%;
  background: linear-gradient(135deg, #06b6d4, #3b82f6);
  color: #fff;
  box-shadow: 0 0 20px rgb(34 211 238 / 65%);
}

.lp-blip {
  position: absolute;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #34d399;
  box-shadow: 0 0 12px #34d399;
  animation: blip-blink 2.4s ease-in-out infinite;
}
.lp-blip.b1 {
  top: 26%;
  left: 68%;
}
.lp-blip.b2 {
  top: 66%;
  left: 24%;
  background: #fbbf24;
  box-shadow: 0 0 12px #fbbf24;
  animation-delay: 0.8s;
}
.lp-blip.b3 {
  top: 32%;
  left: 28%;
  background: #38bdf8;
  box-shadow: 0 0 12px #38bdf8;
  animation-delay: 1.5s;
}

@keyframes blip-blink {
  0%,
  100% {
    transform: scale(1);
    opacity: 0.95;
  }
  50% {
    transform: scale(1.45);
    opacity: 0.45;
  }
}

.lp-feed-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 14px 16px;
}

.lp-feed-item {
  padding: 10px 12px;
  border-radius: 12px;
  border: 1px solid rgb(148 163 184 / 12%);
  background: rgb(15 23 42 / 55%);
  transition:
    border-color 260ms ease,
    background 260ms ease,
    transform 260ms ease;
}

.lp-feed-item.active {
  border-color: rgb(34 211 238 / 52%);
  background: linear-gradient(135deg, rgb(6 182 212 / 14%), rgb(37 99 235 / 10%));
  transform: translateX(4px);
}

.lp-feed-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.lp-feed-target {
  color: #e2e8f0;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12px;
  font-weight: 600;
}

.lp-feed-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 700;
}
.lp-feed-badge[data-tone='emerald'] {
  background: rgb(16 185 129 / 16%);
  color: #34d399;
}
.lp-feed-badge[data-tone='amber'] {
  background: rgb(245 158 11 / 16%);
  color: #fbbf24;
}
.lp-feed-badge[data-tone='cyan'] {
  background: rgb(6 182 212 / 16%);
  color: #22d3ee;
}
.lp-feed-badge[data-tone='blue'] {
  background: rgb(59 130 246 / 16%);
  color: #60a5fa;
}

.lp-feed-detail {
  margin: 4px 0;
  color: #cbd5e1;
  font-size: 12px;
}

.lp-feed-meta {
  display: flex;
  justify-content: space-between;
  color: #64748b;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
}

@media (max-width: 980px) {
  .lp-hero {
    padding: 44px 0 48px;
  }
  .lp-hero-grid {
    grid-template-columns: 1fr;
    gap: 28px;
  }
  .lp-metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
