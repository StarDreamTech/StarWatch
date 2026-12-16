<script setup lang="ts">
import { VTextField } from 'vuetify/components/VTextField'
import { VBtn } from 'vuetify/components/VBtn'
import { Plus, Trash2 } from '@lucide/vue'
import type { Pair } from '@/lib/taskDraft'

const props = defineProps<{
  modelValue: Pair[]
  keyPlaceholder: string
  valuePlaceholder: string
  addLabel: string
}>()

const emit = defineEmits<{ 'update:modelValue': [value: Pair[]] }>()

function update(index: number, field: keyof Pair, value: string) {
  emit(
    'update:modelValue',
    props.modelValue.map((item, itemIndex) =>
      itemIndex === index ? { ...item, [field]: value } : item,
    ),
  )
}

function add() {
  emit('update:modelValue', [...props.modelValue, { key: '', value: '' }])
}

function remove(index: number) {
  emit(
    'update:modelValue',
    props.modelValue.filter((_, itemIndex) => itemIndex !== index),
  )
}
</script>

<template>
  <div class="stack">
    <div v-for="(pair, index) in modelValue" :key="index" class="pair-row">
      <VTextField
        :model-value="pair.key"
        :placeholder="keyPlaceholder"
        :aria-label="keyPlaceholder"
        @update:model-value="update(index, 'key', $event ?? '')"
      />
      <VTextField
        :model-value="pair.value"
        :placeholder="valuePlaceholder"
        :aria-label="valuePlaceholder"
        @update:model-value="update(index, 'value', $event ?? '')"
      />
      <VBtn
        icon
        variant="text"
        size="small"
        type="button"
        aria-label="删除一行"
        @click="remove(index)"
      >
        <Trash2 :size="16" />
      </VBtn>
    </div>
    <VBtn class="self-start" type="button" @click="add">
      <Plus :size="16" />
      {{ addLabel }}
    </VBtn>
  </div>
</template>
