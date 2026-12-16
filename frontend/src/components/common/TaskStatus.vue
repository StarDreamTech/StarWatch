<script setup lang="ts">
import { computed } from 'vue'
import { resultGroup } from '@/lib/activity'
import { OUTCOME_LABEL } from '@/lib/constants'
import type { Task } from '@/types/api'

const props = defineProps<{ task: Pick<Task, 'enabled' | 'running' | 'last_outcome'> }>()
const status = computed(() => {
  const { running, enabled, last_outcome: outcome } = props.task
  if (running) return { kind: 'running', label: '运行中' }
  if (!enabled) return { kind: 'idle', label: '已暂停' }
  if (!outcome) return { kind: 'idle', label: '待运行' }
  const kind = resultGroup(outcome)
  return { kind, label: kind === 'normal' ? '正常' : OUTCOME_LABEL[outcome] }
})
</script>
<template>
  <span
    class="task-status"
    :data-state="status.kind"
    :title="task.last_outcome ? '上次结果 · ' + OUTCOME_LABEL[task.last_outcome] : undefined"
    >{{ status.label }}</span
  >
</template>
<style scoped>
.task-status {
  --status: var(--sw-muted);
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 9px;
  color: var(--status);
  background: color-mix(in srgb, var(--status) 10%, transparent);
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.35;
}
.task-status::before {
  content: '';
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}
[data-state='normal'] {
  --status: var(--sw-good-text);
}
[data-state='changed'] {
  --status: var(--sw-change-text);
}
[data-state='running'] {
  --status: var(--sw-accent-text);
}
[data-state='problem'] {
  --status: var(--sw-bad-text);
}
</style>
