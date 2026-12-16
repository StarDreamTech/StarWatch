<script setup lang="ts">
import { VTextField } from 'vuetify/components/VTextField'
import { VBtn } from 'vuetify/components/VBtn'
import { computed, reactive, ref, watch } from 'vue'
import { CalendarClock, Clock3, CodeXml } from '@lucide/vue'
import { useRoute } from 'vue-router'
import { api, ApiError, withQuery } from '@/lib/client'
import { displayZone, displayLabel, ianaZone, zoneLabel, scheduleTime } from '@/lib/timezone'
import type { Schedule } from '@/types/api'
import {
  describeSchedule,
  readPlan,
  writePlan,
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
const zoneOptions = computed(() => {
  const values = [displayZone.value, 'Asia/Shanghai', 'UTC', ianaZone(zone.value)]
  return [...new Set(values)].map((value) => ({
    value: value === ianaZone(zone.value) ? zone.value : value,
    label: zoneLabel(value) + (value === displayZone.value ? ' · 主站偏好' : ''),
  }))
})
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
  <section class="grid min-w-0 gap-4 py-1">
    <div class="plan-head flex flex-wrap items-center justify-between gap-3">
      <h2 class="flex items-center gap-2 font-semibold"><CalendarClock :size="18" />运行计划</h2>
      <span v-if="plan.mode === 'interval'" class="hint">{{ displayLabel }}</span>
      <AppSelect v-else v-model="zone" aria-label="运行时区" :options="zoneOptions" />
    </div>
    <div
      class="modes grid grid-cols-3 gap-1 rounded-xl bg-canvas p-1 lg:grid-cols-6"
      role="group"
      aria-label="运行频率"
    >
      <VBtn
        v-for="(label, mode) in modes"
        :key="mode"
        type="button"
        :aria-pressed="plan.mode === mode"
        :color="plan.mode === mode ? 'primary' : undefined"
        :variant="plan.mode === mode ? 'flat' : 'text'"
        @click="switchMode(mode)"
      >
        <CodeXml v-if="mode === 'cron'" :size="15" />{{ label }}
      </VBtn>
    </div>
    <div v-if="plan.mode === 'interval'" class="line flex flex-wrap items-center gap-2.5">
      每
      <VTextField
        v-model="plan.amount"
        inputmode="numeric"
        class="amount"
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
    <div v-else-if="plan.mode === 'cron'" class="grid min-w-0 gap-2.5">
      <label class="field"
        >Cron 表达式<VTextField
          v-model="plan.custom"
          class="mono"
          maxlength="120"
          placeholder="0 9 * * 1-5"
          spellcheck="false"
      /></label>
      <span class="hint">分 / 时 / 日 / 月 / 周 · 周日为 0 或 7</span>
      <div class="flex flex-wrap gap-2">
        <VBtn size="small" type="button" @click="plan.custom = '*/15 * * * *'">每 15 分钟</VBtn>
        <VBtn size="small" type="button" @click="plan.custom = '0 9 * * 1-5'"
          >周一至周五 09:00</VBtn
        >
        <VBtn size="small" type="button" @click="plan.custom = '0 9,18 * * *'"
          >每天 09:00 和 18:00</VBtn
        >
      </div>
    </div>
    <template v-else>
      <div
        v-if="plan.mode === 'weekly'"
        class="week flex flex-wrap gap-2"
        role="group"
        aria-label="选择星期"
      >
        <VBtn
          v-for="d in order"
          :key="d"
          type="button"
          :aria-pressed="plan.week.includes(d)"
          size="small"
          :variant="plan.week.includes(d) ? 'tonal' : 'outlined'"
          :color="plan.week.includes(d) ? 'primary' : undefined"
          @click="toggleDay(d)"
        >
          {{ days[d] }}
        </VBtn>
        <VBtn
          color="primary"
          variant="text"
          size="small"
          type="button"
          @click="plan.week = [1, 2, 3, 4, 5]"
          >周一至周五</VBtn
        >
      </div>
      <div class="line flex flex-wrap items-center gap-2.5">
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
    <div class="preview min-w-0 rounded-xl border px-4 py-3" aria-live="polite">
      <p v-if="error" class="text-sm text-rose" role="alert">{{ error }}</p>
      <span v-else-if="!upcoming.length" class="hint">正在计算运行时间…</span>
      <template v-else>
        <div class="flex flex-wrap items-center gap-2">
          <Clock3 :size="16" /><strong>{{ describeSchedule(expression) }}</strong>
          <VBtn
            v-if="plan.mode !== 'cron' && plan.mode !== 'interval'"
            type="button"
            title="编辑 Cron 表达式"
            class="ml-auto"
            variant="text"
            color="primary"
            size="small"
            @click="switchMode('cron')"
          >
            Cron <code>{{ expression }}</code>
          </VBtn>
        </div>
        <div
          class="dates mt-2 flex flex-wrap items-center gap-x-5 gap-y-2 text-[13px] text-muted tabular-nums"
        >
          <span v-if="plan.mode !== 'interval' && ianaZone(zone) !== displayZone"
            >按 {{ displayLabel }} 显示</span
          >
          <span
            >{{ enabled ? '' : '启用后 · '
            }}{{
              readPlan(expression).mode === 'interval' && !route.params.id
                ? '从现在起推算'
                : '接下来 3 次定时运行'
            }}</span
          >
          <time v-for="time in upcoming" :key="time" :datetime="time">{{
            scheduleTime(time, readPlan(expression).mode === 'interval')
          }}</time>
        </div>
      </template>
    </div>
  </section>
</template>

<style scoped>
.plan-head :deep(.sw-select) {
  flex: 0 1 246px;
  max-width: 100%;
}
.plan-head svg,
.preview strong,
.preview svg {
  color: var(--sw-accent-text);
}
.modes .v-btn {
  min-width: 0;
  padding-inline: 6px;
}
.line :deep(.sw-select) {
  flex: 0 0 85px;
  font-variant-numeric: tabular-nums;
}
.line .amount {
  flex: 0 0 100px;
}
.line :deep(input) {
  text-align: center;
}
.preview {
  background: color-mix(in srgb, var(--sw-cyan) 5%, var(--sw-panel));
  border-color: color-mix(in srgb, var(--sw-cyan) 22%, var(--sw-border));
}
.dates time {
  white-space: nowrap;
}
.preview :deep(code) {
  max-width: min(300px, 42vw);
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
@media (max-width: 640px) {
  .dates {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(144px, 1fr));
  }
  .dates span {
    grid-column: 1/-1;
  }
  .plan-head :deep(.sw-select) {
    flex-grow: 1;
  }
}
</style>
