<script setup lang="ts">
import { computed, toRef } from 'vue'
import type { TaskDraft } from '@/lib/taskDraft'

const props = defineProps<{ draft: TaskDraft; monitor: boolean }>()
const draft = toRef(props, 'draft')
const presets = [
  ['every 24 hours', '每天一次（每 24 小时）'],
  ['every 1 hour', '每小时一次'],
  ['every 168 hours', '每周一次'],
]
const custom = computed(
  () => !props.monitor || !presets.some(([value]) => value === draft.value.schedule),
)
</script>
<template>
  <section id="schedule" class="card form-card workflow-step">
    <h2>基本信息</h2>
    <div class="grid-2">
      <label class="field">名称<input v-model="draft.name" maxlength="80" required /></label>
      <label v-if="monitor" class="field"
        >采集频率
        <select
          :value="custom ? '' : draft.schedule"
          @change="draft.schedule = ($event.target as HTMLSelectElement).value"
        >
          <option v-for="[value, label] in presets" :key="value" :value="value">{{ label }}</option>
          <option value="">自定义</option>
        </select>
      </label>
      <label v-if="custom" class="field"
        >调度
        <input v-model="draft.schedule" placeholder="every 5 minutes 或 */5 * * * *" required />
      </label>
    </div>
    <p v-if="custom" class="hint">
      支持五段 cron（UTC）或间隔表达式，例如 every 30s、每 2 分钟。最短间隔 5 秒。
    </p>
    <label class="check"
      ><input v-model="draft.enabled" type="checkbox" />保存后按计划自动采集</label
    >
    <fieldset class="retention">
      <legend>运行日志与响应正文</legend>
      <div class="toolbar">
        <label
          v-for="option in [
            { value: 'forever', label: '永久保留' },
            { value: '30d', label: '保留 30 天' },
            { value: 'errors_only', label: '仅保留异常' },
          ]"
          :key="option.value"
          class="check"
        >
          <input
            v-model="draft.logRetention"
            type="radio"
            name="logRetention"
            :value="option.value"
          />
          {{ option.label }}
        </label>
      </div>
      <p class="hint">
        {{
          draft.logRetention === 'errors_only'
            ? '正常运行后直接丢弃日志和正文。'
            : draft.logRetention === '30d'
              ? '正常日志从运行结束起保留 30 天，到期自动删除。'
              : '正常日志不会自动删除。'
        }}异常日志始终保留，方便排查。
      </p>
      <p class="hint">
        仅影响之后的运行。已有日志沿用原期限。{{
          monitor ? '数值曲线和最新对比快照独立保留。' : ''
        }}
      </p>
    </fieldset>
    <details :open="Boolean(draft.description)">
      <summary class="hint" style="cursor: pointer">任务说明（可选）</summary>
      <label class="field">
        <textarea v-model="draft.description" aria-label="任务说明" maxlength="500" />
      </label>
    </details>
  </section>
</template>
<style scoped>
.retention {
  min-width: 0;
  display: grid;
  gap: 8px;
  border: 1px solid var(--sw-border);
  border-radius: 10px;
  padding: 12px;
}
legend {
  font-size: 13px;
  font-weight: 600;
  padding: 0 5px;
}
.retention .check {
  padding: 7px 12px;
  cursor: pointer;
  background: var(--sw-canvas);
  border: 1px solid transparent;
  border-radius: 7px;
}
.retention .check:has(:checked) {
  border-color: var(--sw-cyan);
  background: color-mix(in srgb, var(--sw-cyan) 8%, var(--sw-panel));
}
input[type='radio'] {
  accent-color: var(--sw-cyan);
  width: 15px;
  height: 15px;
}
</style>
