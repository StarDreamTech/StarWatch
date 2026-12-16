<script setup lang="ts" generic="T extends string">
import { computed } from 'vue'
import { VSelect } from 'vuetify/components/VSelect'

const props = defineProps<{
  modelValue?: T
  options: readonly (string | { value: string; label: string; disabled?: boolean })[]
}>()
const emit = defineEmits<{ 'update:modelValue': [value: T]; change: [value: T] }>()

// Preserve the public label/value API, including the empty-string “全部” option.
const items = computed(() =>
  props.options.map((option) =>
    typeof option === 'string'
      ? { title: option, value: option }
      : { title: option.label, value: option.value, props: { disabled: option.disabled } },
  ),
)
function choose(value: string | null) {
  if (value == null || value === props.modelValue) return
  emit('update:modelValue', value as T)
  emit('change', value as T)
}
</script>

<template>
  <VSelect
    class="sw-select"
    :model-value="modelValue"
    :items="items"
    @update:model-value="choose"
  />
</template>
