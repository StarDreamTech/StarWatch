<script setup lang="ts">
import { toRef } from 'vue'
import AppSwitch from './AppSwitch.vue'
import ScheduleEditor from './ScheduleEditor.vue'
import type { TaskDraft } from '@/lib/taskDraft'

const props = defineProps<{ draft: TaskDraft; monitor: boolean }>()
const draft = toRef(props, 'draft')
</script>
<template>
  <section id="schedule" class="card form-card workflow-step">
    <label class="field">任务名称<input v-model="draft.name" maxlength="80" required /></label>
    <ScheduleEditor
      v-model="draft.schedule"
      v-model:zone="draft.scheduleTimezone"
      :enabled="draft.enabled"
    />
    <label class="auto-run">
      <AppSwitch v-model="draft.enabled" aria-label="保存后按计划自动运行" />
      {{ draft.enabled ? '保存后按计划自动运行' : '仅保存配置，暂不自动运行' }}
    </label>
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
.auto-run {
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: 550;
  cursor: pointer;
  font-size: 13px;
}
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
