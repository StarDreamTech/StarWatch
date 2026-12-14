<script setup lang="ts">
import { computed, ref } from 'vue'
import { jsonFields } from '@/lib/monitor'
import type { RuleDraft } from '@/lib/taskDraft'

const props = defineProps<{
  body: string
  preview: { value?: string; error?: string }[]
  busy: boolean
}>()
const rules = defineModel<RuleDraft[]>({ required: true })
defineEmits<{ preview: [] }>()
const filter = ref('')
const fields = computed(() => {
  if (!props.body) return []
  try {
    return jsonFields(props.body)
  } catch {
    return null
  }
})
const matching = computed(() =>
  fields.value?.filter((f) =>
    (f.expression + f.name).toLowerCase().includes(filter.value.toLowerCase()),
  ),
)
function toggle(field: RuleDraft) {
  const idx = rules.value.findIndex((r) => r.expression === field.expression)
  if (idx >= 0) {
    rules.value.splice(idx, 1)
    return
  }
  if (rules.value.length === 1 && rules.value[0].expression === '$') rules.value.splice(0, 1)
  const name = rules.value.some((r) => r.name === field.name)
    ? field.expression.slice(2)
    : field.name
  rules.value.push({
    name,
    kind: 'jsonpath',
    expression: field.expression,
    attribute: '',
    value_type: field.value_type,
  })
}
</script>
<template>
  <div class="json-fields">
    <div v-if="body" class="picker">
      <div class="toolbar">
        <h2>响应字段</h2>
        <span class="hint">点击选择，可多选</span>
      </div>
      <p v-if="!fields" class="banner banner-danger">响应不是完整 JSON，请检查试跑结果。</p>
      <template v-else>
        <input
          v-model="filter"
          class="control"
          placeholder="搜索字段或路径"
          aria-label="搜索响应字段"
        />
        <div class="field-list">
          <button
            v-for="field in matching"
            :key="field.expression"
            type="button"
            :aria-pressed="rules.some((r) => r.expression === field.expression)"
            @click="toggle(field)"
          >
            <span>{{ rules.some((r) => r.expression === field.expression) ? '✓' : '＋' }}</span>
            <code>{{ field.expression }}</code
            ><b>{{ field.sample }}</b>
          </button>
        </div>
        <span v-if="!matching?.length" class="hint">没有匹配字段，可手动填写 JSONPath。</span>
        <span v-if="fields.length >= 300" class="hint">仅展示前 300 项，其余可手动填写路径。</span>
      </template>
    </div>
    <div class="picker">
      <div class="toolbar">
        <h2>监控字段 · {{ rules.length }}</h2>
        <span class="hint">选「整数」后自动绘制趋势</span>
      </div>
      <p v-if="!rules.length" class="hint">从响应中选择要记录的值，或手动添加字段。</p>
      <div v-for="(rule, i) in rules" :key="i" class="rule">
        <div class="toolbar">
          <input v-model="rule.name" class="control" placeholder="字段名" aria-label="字段名" />
          <select v-model="rule.value_type" class="control" aria-label="字段类型">
            <option value="text">文本</option>
            <option value="integer">整数</option>
          </select>
          <button type="button" class="btn-ghost" @click="rules.splice(i, 1)">移除</button>
        </div>
        <input
          v-model="rule.expression"
          class="control mono"
          placeholder="JSONPath，例如 $.data.follower"
          aria-label="JSONPath"
        />
        <div v-if="preview[i]" :class="preview[i].error ? 'banner banner-danger' : 'value'">
          {{ preview[i].error || '提取结果 ' + preview[i].value }}
        </div>
      </div>
      <div class="toolbar">
        <button
          type="button"
          class="btn-ghost"
          @click="
            rules.push({
              name: '',
              expression: '',
              kind: 'jsonpath',
              attribute: '',
              value_type: 'text',
            })
          "
        >
          ＋ 添加字段
        </button>
        <button
          v-if="body"
          type="button"
          class="btn-ghost"
          :disabled="busy || !rules.length"
          @click="$emit('preview')"
        >
          {{ busy ? '提取中…' : '验证提取' }}
        </button>
      </div>
      <p class="hint">JSONPath 用 $ 表示整个响应。验证使用当前样本，不会再次请求目标网站。</p>
    </div>
  </div>
</template>
<style scoped>
.json-fields {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(335px, 100%), 1fr));
  gap: 18px;
  align-items: start;
}
.picker,
.rule {
  display: grid;
  gap: 10px;
  min-width: 0;
  grid-template-columns: minmax(0, 1fr);
}
.rule {
  padding: 12px;
  background: var(--sw-panel-elevated);
  border: 1px solid var(--sw-border);
  border-radius: 10px;
}
.rule .toolbar input {
  flex: 1;
  min-width: 90px;
}
.rule select {
  width: auto;
}
.field-list {
  max-height: 365px;
  overflow: auto;
}
.field-list button {
  display: grid;
  grid-template-columns: 16px minmax(0, 1fr) minmax(45px, 28%);
  gap: 8px;
  width: 100%;
  border-radius: 6px;
  padding: 10px 8px;
  text-align: left;
  font-size: 13px;
  color: var(--sw-muted);
  align-items: center;
}
.field-list button:hover {
  background: var(--sw-canvas);
}
.field-list button[aria-pressed='true'] {
  background: color-mix(in srgb, var(--sw-cyan) 12%, transparent);
  color: var(--sw-ink);
  box-shadow: inset 3px 0 var(--sw-cyan);
}
.field-list code,
.value {
  overflow-wrap: anywhere;
}
.field-list b {
  text-align: right;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.value {
  font-size: 13px;
  font-weight: 600;
  color: var(--sw-cyan-hover);
}
</style>
