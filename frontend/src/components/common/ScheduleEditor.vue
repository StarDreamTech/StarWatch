<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { CalendarClock, Clock3, CodeXml } from '@lucide/vue'
import { useRoute } from 'vue-router'
import { api, ApiError, withQuery } from '@/lib/client'
import type { Schedule } from '@/types/api'
import {
  describeSchedule,
  readPlan,
  writePlan,
  scheduleTime,
  days,
  modes,
  units,
  pad,
  type Plan,
} from '@/lib/schedule'
import AppSelect from './AppSelect.vue'

defineProps<{ enabled: boolean }>()
const route = useRoute()
const expression = defineModel<string>({ required: true })
const zone = defineModel<Schedule['timezone']>('zone', { required: true })
const plan = reactive(readPlan(expression.value))
const hours = Array.from({ length: 24 }, (_, i) => pad(i))
const minutes = Array.from({ length: 60 }, (_, i) => pad(i))
const dates = Array.from({ length: 31 }, (_, i) => ({ value: String(i + 1), label: i + 1 + ' 日' }))
const order = [1, 2, 3, 4, 5, 6, 0]
const upcoming = ref<string[]>([])
const error = ref('')

function switchMode(mode: Plan['mode']) {
  if (mode === plan.mode) return
  if (mode === 'cron') plan.custom = plan.mode === 'interval' ? '0 9 * * *' : expression.value
  if (plan.mode === 'cron') {
    const parsed = readPlan(plan.custom)
    if (parsed.mode !== 'cron') Object.assign(plan, parsed)
  }
  plan.mode = mode
}
function toggleDay(day: number) {
  plan.week = order.filter((d) => (d === day ? !plan.week.includes(d) : plan.week.includes(d)))
}
// Keep existing interval spellings and advanced expressions intact until the user edits a control.
watch(plan, () => {
  expression.value = writePlan(plan)
})
watch(expression, (value) => {
  if (value !== writePlan(plan)) Object.assign(plan, readPlan(value))
})
watch(
  [expression, zone, () => route.params.id],
  ([schedule, schedule_timezone, id], _, cleanup) => {
    error.value = ''
    upcoming.value = []
    if (!schedule.trim()) {
      error.value =
        plan.mode === 'weekly'
          ? '请至少选择一天'
          : plan.mode === 'interval'
            ? '请输入正整数'
            : '请输入五段 Cron 表达式'
      return
    }
    let active = true
    const timer = window.setTimeout(async () => {
      try {
        const times = await api<string[]>(
          withQuery('/tasks/schedule-preview', {
            task_id: typeof id === 'string' ? id : undefined,
          }),
          {
            method: 'POST',
            body: JSON.stringify({ schedule, schedule_timezone }),
          },
        )
        if (active) upcoming.value = times
      } catch (e) {
        if (active) error.value = e instanceof ApiError ? e.message : '运行时间预览失败'
      }
    }, 240)
    cleanup(() => {
      active = false
      window.clearTimeout(timer)
    })
  },
  { immediate: true },
)
</script>
<template>
  <section class="schedule-editor">
    <div class="plan-head">
      <h2><CalendarClock :size="18" />运行计划</h2>
      <AppSelect
        v-model="zone"
        aria-label="运行时区"
        :options="[
          { value: 'UTC+08:00', label: '北京时间 (UTC+8)' },
          { value: 'UTC', label: '世界时 (UTC)' },
        ]"
      />
    </div>
    <div class="modes" role="group" aria-label="运行频率">
      <button
        v-for="(label, mode) in modes"
        :key="mode"
        type="button"
        :aria-pressed="plan.mode === mode"
        @click="switchMode(mode)"
      >
        <CodeXml v-if="mode === 'cron'" :size="15" />{{ label }}
      </button>
    </div>
    <div v-if="plan.mode === 'interval'" class="line">
      每
      <input
        v-model="plan.amount"
        inputmode="numeric"
        class="control"
        aria-label="间隔数值"
        maxlength="8"
      />
      <AppSelect
        v-model="plan.unit"
        aria-label="间隔单位"
        :options="Object.entries(units).map(([value, label]) => ({ value, label }))"
      />
      运行一次<span class="hint">最短 5 秒，最长 366 天</span>
    </div>
    <div v-else-if="plan.mode === 'cron'" class="custom">
      <label class="field"
        >Cron 表达式<input
          v-model="plan.custom"
          class="mono"
          maxlength="120"
          placeholder="0 9 * * 1-5"
          spellcheck="false"
      /></label>
      <span class="hint">分 / 时 / 日 / 月 / 周 · 周日为 0 或 7</span>
      <div class="examples">
        <button type="button" @click="plan.custom = '*/15 * * * *'">每 15 分钟</button>
        <button type="button" @click="plan.custom = '0 9 * * 1-5'">周一至周五 09:00</button>
        <button type="button" @click="plan.custom = '0 9,18 * * *'">每天 09:00 和 18:00</button>
      </div>
    </div>
    <template v-else>
      <div v-if="plan.mode === 'weekly'" class="week" role="group" aria-label="选择星期">
        <button
          v-for="d in order"
          :key="d"
          type="button"
          :aria-pressed="plan.week.includes(d)"
          @click="toggleDay(d)"
        >
          {{ days[d] }}
        </button>
        <button type="button" @click="plan.week = [1, 2, 3, 4, 5]">周一至周五</button>
      </div>
      <div class="line">
        <template v-if="plan.mode === 'monthly'"
          >每月<AppSelect v-model="plan.date" :options="dates" aria-label="每月日期"
        /></template>
        <template v-if="plan.mode === 'hourly'">每小时第</template>
        <template v-else
          >运行时间<AppSelect v-model="plan.hour" :options="hours" aria-label="小时" />:</template
        >
        <AppSelect v-model="plan.minute" :options="minutes" aria-label="分钟" />
        <span v-if="plan.mode === 'hourly'">分钟</span>
        <span v-if="plan.mode === 'monthly' && +plan.date > 28" class="hint"
          >没有这一天的月份会跳过</span
        >
      </div>
    </template>
    <div class="preview" aria-live="polite">
      <p v-if="error" class="problem" role="alert">{{ error }}</p>
      <span v-else-if="!upcoming.length" class="hint">正在计算运行时间…</span>
      <template v-else>
        <div class="summary">
          <Clock3 :size="16" /><strong>{{ describeSchedule(expression) }}</strong>
          <button
            v-if="plan.mode !== 'cron' && plan.mode !== 'interval'"
            type="button"
            title="编辑 Cron 表达式"
            @click="switchMode('cron')"
          >
            Cron <code>{{ expression }}</code>
          </button>
        </div>
        <div class="dates">
          <span
            >{{ enabled ? '' : '启用后 · '
            }}{{
              readPlan(expression).mode === 'interval' && !route.params.id
                ? '从现在起推算'
                : '接下来三次'
            }}</span
          >
          <time v-for="time in upcoming" :key="time" :datetime="time">{{
            scheduleTime(time, zone, readPlan(expression).mode === 'interval')
          }}</time>
        </div>
      </template>
    </div>
  </section>
</template>
<style scoped>
.schedule-editor {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 15px;
  padding: 6px 0;
}
.plan-head,
h2,
.line,
.week,
.summary,
.dates,
.examples {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 9px;
}
.plan-head {
  justify-content: space-between;
}
.plan-head svg,
.summary {
  color: var(--sw-accent-text);
}
.modes {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  background: var(--sw-canvas);
  border-radius: 11px;
  gap: 4px;
  padding: 4px;
}
.modes button,
.week button,
.examples button,
.summary button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-size: 13px;
  color: var(--sw-muted);
  border-radius: 8px;
  padding: 7px;
  font-weight: 550;
  border: 1px solid transparent;
}
.modes button:hover,
.week button:hover,
.examples button:hover,
.summary button:hover {
  color: var(--sw-accent-text);
  background: var(--sw-panel-elevated);
}
.modes button[aria-pressed='true'] {
  background: var(--sw-panel);
  color: var(--sw-accent-text);
  border-color: var(--sw-border);
  box-shadow: var(--sw-shadow);
}
.week button,
.examples button,
.summary button {
  padding: 5px 10px;
  border-color: var(--sw-border);
  background: var(--sw-panel);
}
.week button[aria-pressed='true'] {
  background: color-mix(in srgb, var(--sw-cyan) 10%, transparent);
  color: var(--sw-accent-text);
  border-color: var(--sw-cyan);
}
.line :deep(.sw-select) {
  min-width: 74px;
  font-variant-numeric: tabular-nums;
}
.line input {
  width: 92px;
  text-align: center;
}
.custom {
  display: grid;
  gap: 10px;
  grid-template-columns: minmax(0, 1fr);
}
.preview {
  border-radius: 10px;
  padding: 13px 15px;
  background: color-mix(in srgb, var(--sw-cyan) 6%, var(--sw-panel));
  border: 1px solid color-mix(in srgb, var(--sw-cyan) 22%, var(--sw-border));
}
.summary button {
  margin-left: auto;
  font-size: 12px;
  overflow-wrap: anywhere;
}
.dates {
  margin-top: 8px;
  color: var(--sw-muted);
  font-size: 13px;
  gap: 6px 16px;
  font-variant-numeric: tabular-nums;
}
.dates time {
  white-space: nowrap;
}
.problem {
  color: var(--sw-rose);
}
@media (max-width: 970px) {
  .modes {
    grid-template-columns: repeat(3, 1fr);
  }
  .dates {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(149px, 1fr));
  }
  .dates span {
    grid-column: 1/-1;
  }
}
</style>
