<script setup lang="ts">
import { VCheckboxBtn } from 'vuetify/components/VCheckbox'
import { VBtn } from 'vuetify/components/VBtn'
import { VTextField } from 'vuetify/components/VTextField'
import AppSelect from '@/components/common/AppSelect.vue'
import { CheckCircle2, ChartSpline, ListChecks, Plus, Search, Trash2, Braces } from '@lucide/vue'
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
const picked = computed(() => new Set(rules.value.map((r) => r.expression)))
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
        <h2><Braces :size="17" />响应字段</h2>
        <span class="hint">点击选择，可多选</span>
      </div>
      <p v-if="!fields" class="banner banner-danger">响应不是完整 JSON，请检查试跑结果。</p>
      <template v-else>
        <VTextField
          v-model="filter"
          :prepend-inner-icon="Search"
          class="search-field"
          placeholder="搜索字段或路径"
          aria-label="搜索响应字段"
        />
        <div class="field-list flex max-h-96 min-w-0 flex-col gap-1 overflow-auto">
          <VCheckboxBtn
            v-for="field in matching"
            :key="field.expression"
            :label="field.expression"
            class="min-w-0 shrink-0 rounded-lg px-1 hover:bg-canvas"
            :model-value="picked.has(field.expression)"
            @update:model-value="toggle(field)"
          >
            <template #label>
              <code class="min-w-0 wrap-anywhere whitespace-normal">{{ field.expression }}</code>
              <b class="truncate text-right text-ink">{{ field.sample }}</b>
            </template>
          </VCheckboxBtn>
        </div>
        <span v-if="!matching?.length" class="hint">没有匹配字段，可手动填写 JSONPath。</span>
        <span v-if="fields.length >= 300" class="hint">仅展示前 300 项，其余可手动填写路径。</span>
      </template>
    </div>
    <div class="picker">
      <div class="toolbar">
        <h2>
          <ListChecks :size="18" />监控字段 <small>{{ rules.length }}</small>
        </h2>
        <span class="hint"><ChartSpline :size="14" /> 整数自动绘制趋势</span>
      </div>
      <p v-if="!rules.length" class="hint">从响应中选择要记录的值，或手动添加字段。</p>
      <div v-for="(rule, i) in rules" :key="i" class="rule">
        <div class="rule-head">
          <VTextField v-model="rule.name" placeholder="字段名" aria-label="字段名" />
          <AppSelect
            v-model="rule.value_type"
            aria-label="字段类型"
            :options="[
              { value: 'text', label: '文本' },
              { value: 'integer', label: '整数' },
            ]"
          />
          <VBtn
            type="button"
            icon
            variant="text"
            size="small"
            :aria-label="'移除 ' + rule.name"
            title="移除字段"
            @click="rules.splice(i, 1)"
          >
            <Trash2 :size="15" />
          </VBtn>
        </div>
        <VTextField
          v-model="rule.expression"
          class="mono"
          placeholder="JSONPath，例如 $.data.follower"
          aria-label="JSONPath"
        />
        <div v-if="preview[i]" :class="preview[i].error ? 'banner banner-danger' : 'value'">
          <template v-if="preview[i].error">{{ preview[i].error }}</template
          ><template v-else
            ><CheckCircle2 :size="14" />提取结果 <strong>{{ preview[i].value }}</strong></template
          >
        </div>
      </div>
      <div class="toolbar">
        <VBtn
          type="button"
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
          <Plus :size="14" /> 添加字段
        </VBtn>
        <VBtn v-if="body" type="button" :disabled="busy || !rules.length" @click="$emit('preview')">
          <ListChecks :size="15" />{{ busy ? '提取中…' : '验证提取' }}
        </VBtn>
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
.rule-head {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 90px auto;
  gap: 8px;
  align-items: center;
}
.rule .mono {
  font-size: 13px;
  min-width: 0;
  color: var(--sw-muted);
}
h2,
.toolbar .hint,
.value {
  display: flex;
  align-items: center;
  gap: 7px;
}
h2 svg,
.toolbar .hint svg {
  color: var(--sw-accent-text);
}
h2 small {
  background: var(--sw-canvas);
  font-size: 12px;
  border-radius: 6px;
  padding: 1px 6px;
}
.field-list :deep(.v-label) {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(45px, 28%);
  gap: 8px;
  flex: 1;
  min-width: 0;
  padding: 10px 8px 10px 0;
}
.field-list :deep(.v-selection-control--dirty) {
  background: color-mix(in srgb, var(--sw-cyan) 10%, transparent);
}
.value {
  overflow-wrap: anywhere;
  font-size: 13px;
  color: var(--sw-accent-text);
}
</style>
