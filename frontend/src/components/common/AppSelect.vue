<script setup lang="ts" generic="T extends string">
import { Check, ChevronDown } from '@lucide/vue'
import { computed } from 'vue'
import {
  SelectRoot,
  SelectTrigger,
  SelectContent,
  SelectViewport,
  SelectItem,
  SelectItemText,
  SelectPortal,
  SelectItemIndicator,
} from 'reka-ui'

defineOptions({ inheritAttrs: false })
const props = defineProps<{
  modelValue?: T
  options: readonly (string | { value: string; label: string; disabled?: boolean })[]
  disabled?: boolean
  placeholder?: string
}>()
const emit = defineEmits<{ 'update:modelValue': [value: T]; change: [value: T] }>()
const choices = computed(() =>
  props.options.map((item) =>
    typeof item === 'string' ? { value: item, label: item, disabled: false } : item,
  ),
)
const selected = computed(() => choices.value.find((item) => item.value === props.modelValue))
// Reka reserves the empty string for a cleared selection. Our filters use it for “全部”.
function choose(value: unknown) {
  const item = choices.value.find((option) => (option.value || -1) === value)
  if (!item || item.disabled || item.value === props.modelValue) return
  emit('update:modelValue', item.value as T)
  emit('change', item.value as T)
}
</script>
<template>
  <SelectRoot
    :model-value="modelValue === '' ? -1 : modelValue"
    :disabled="disabled"
    @update:model-value="choose"
  >
    <SelectTrigger v-bind="$attrs" class="sw-select" type="button">
      <span class="chosen">{{ selected?.label ?? (modelValue || placeholder || '请选择') }}</span>
      <ChevronDown :size="15" aria-hidden="true" />
    </SelectTrigger>
    <SelectPortal>
      <SelectContent
        class="sw-options"
        position="popper"
        :side-offset="5"
        :collision-padding="10"
        align="start"
      >
        <SelectViewport class="sw-options-scroll">
          <SelectItem
            v-for="option in choices"
            :key="option.value"
            :value="option.value || -1"
            class="sw-option"
            :disabled="option.disabled"
            :text-value="option.label"
          >
            <SelectItemText>{{ option.label }}</SelectItemText>
            <SelectItemIndicator><Check :size="15" /></SelectItemIndicator>
          </SelectItem>
        </SelectViewport>
      </SelectContent>
    </SelectPortal>
  </SelectRoot>
</template>
<style>
.sw-select,
.sw-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
  color: var(--sw-ink);
  font-size: 13px;
  text-align: left;
}
.sw-select {
  background: var(--sw-panel);
  border: 1px solid var(--sw-border-strong);
  border-radius: 9px;
  padding: 6px 10px;
  min-height: 36px;
  box-shadow: 0 1px 2px #0f172a07;
  transition:
    box-shadow 0.15s,
    border-color 0.15s;
}
.sw-select .chosen {
  white-space: nowrap;
  text-overflow: ellipsis;
  overflow: hidden;
  color: inherit;
  font-size: inherit;
}
.sw-select svg {
  flex: none;
  color: var(--sw-muted);
  transition: transform 0.18s;
}
.sw-select:disabled,
.sw-option[data-disabled] {
  opacity: 0.5;
  cursor: not-allowed;
}
.sw-select:hover:not(:disabled),
.sw-select[data-state='open'] {
  border-color: var(--sw-cyan);
}
.sw-select[data-state='open'] {
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--sw-cyan) 13%, transparent);
}
.sw-select[data-state='open'] svg {
  transform: rotate(180deg);
}
.sw-options {
  z-index: 200;
  min-width: var(--reka-select-trigger-width);
  max-width: min(92vw, 520px);
  overflow: hidden;
  border-radius: 12px;
  border: 1px solid var(--sw-border);
  background: var(--sw-panel);
  box-shadow:
    0 12px 36px #02061724,
    0 2px 6px #02061710;
}
.sw-options-scroll {
  padding: 5px;
  max-height: min(300px, var(--reka-select-content-available-height));
}
.sw-option {
  border-radius: 7px;
  cursor: pointer;
  user-select: none;
  padding: 8px 10px;
  outline: none;
  overflow-wrap: anywhere;
}
.sw-option[data-state='checked'] {
  color: var(--sw-accent-text);
  font-weight: 600;
  background: color-mix(in srgb, var(--sw-cyan) 10%, transparent);
}
.sw-option[data-highlighted] {
  background: color-mix(in srgb, var(--sw-blue) 13%, transparent);
}
</style>
