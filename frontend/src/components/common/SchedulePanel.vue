<script setup lang="ts">
import { toRef } from 'vue'
import { VRadio } from 'vuetify/components/VRadio'
import { VRadioGroup } from 'vuetify/components/VRadioGroup'
import { VSwitch } from 'vuetify/components/VSwitch'
import { VTextarea } from 'vuetify/components/VTextarea'
import ScheduleEditor from './ScheduleEditor.vue'
import type { TaskDraft } from '@/lib/taskDraft'

const props = defineProps<{ draft: TaskDraft; monitor: boolean }>()
const draft = toRef(props, 'draft')
const retentionOptions = [
  { value: 'forever', label: '永久保留', hint: '保留每次运行的日志和正文' },
  { value: '30d', label: '保留 30 天', hint: '正常日志和正文到期自动删除' },
  { value: 'errors_only', label: '仅保留异常', hint: '正常日志和正文直接丢弃' },
]
</script>
<template>
  <section id="schedule" class="card form-card workflow-step">
    <ScheduleEditor
      v-model="draft.schedule"
      v-model:zone="draft.scheduleTimezone"
      :enabled="draft.enabled"
    />
    <div class="flex flex-wrap items-center gap-x-6 gap-y-1">
      <VSwitch
        v-model="draft.enabled"
        :label="draft.enabled ? '保存后按计划自动运行' : '仅保存配置，暂不自动运行'"
        aria-label="保存后按计划自动运行"
      />
      <slot v-if="draft.enabled" />
    </div>
    <div class="grid min-w-0 gap-2 border-t border-line pt-4">
      <h3 id="retention-label" class="font-semibold">运行日志与响应正文</h3>
      <VRadioGroup
        v-model="draft.logRetention"
        name="logRetention"
        aria-labelledby="retention-label"
        class="retention"
      >
        <VRadio
          v-for="option in retentionOptions"
          :key="option.value"
          :value="option.value"
          :label="option.label"
        >
          <template #label>
            <span class="grid gap-0.5">
              <strong class="font-semibold text-ink">{{ option.label }}</strong>
              <span class="text-xs text-muted">{{ option.hint }}</span>
            </span>
          </template>
        </VRadio>
      </VRadioGroup>
      <p class="hint">
        异常日志始终保留。仅影响之后的运行，已有日志沿用原期限。{{
          monitor ? '数值曲线和最新对比快照独立保留。' : ''
        }}
      </p>
    </div>
    <details :open="Boolean(draft.description)">
      <summary class="cursor-pointer text-sm text-muted">任务说明（可选）</summary>
      <VTextarea v-model="draft.description" class="mt-2" aria-label="任务说明" maxlength="500" />
    </details>
  </section>
</template>
<style scoped>
.retention :deep(.v-selection-control-group) {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(202px, 100%), 1fr));
  gap: 10px;
}
.retention :deep(.v-radio) {
  grid-area: auto;
  border: 1px solid var(--sw-border);
  border-radius: 12px;
  padding-inline: 8px;
}
.retention :deep(.v-label) {
  flex: 1;
  align-self: stretch;
  padding-block: 12px;
}
.retention :deep(.v-radio:has(:checked)) {
  border-color: rgb(var(--v-theme-primary));
  background: color-mix(in srgb, rgb(var(--v-theme-primary)) 6%, var(--sw-panel));
}
</style>
