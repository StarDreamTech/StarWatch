<script setup lang="ts">
import { computed, ref, useId } from 'vue'
import { Pencil } from '@lucide/vue'
import { VBtn } from 'vuetify/components/VBtn'
import { VCard } from 'vuetify/components/VCard'
import { VDialog } from 'vuetify/components/VDialog'
import { VTextField } from 'vuetify/components/VTextField'
import { ApiError, renameTask } from '@/lib/client'
import { taskNameError } from '@/lib/taskName'
import { useUiStore } from '@/stores/ui'
import type { Task } from '@/types/api'

const props = defineProps<{ task: Task }>()
const emit = defineEmits<{ saved: [task: Task] }>()
const ui = useUiStore()
const titleId = useId()
const open = ref(false)
const input = ref<InstanceType<typeof VTextField>>()
const name = ref('')
const error = ref('')
const saving = ref(false)
const validation = computed(() => taskNameError(name.value))
const canSave = computed(
  () => !validation.value && !saving.value && name.value.trim() !== props.task.name,
)

function toggle(next: boolean) {
  if (saving.value) return
  if (next) {
    name.value = props.task.name
    error.value = ''
  }
  open.value = next
}

function selectName() {
  input.value?.focus()
  input.value?.select()
}

async function submit() {
  if (!canSave.value) return
  saving.value = true
  error.value = ''
  try {
    const saved = await renameTask(props.task.id, name.value)
    open.value = false
    emit('saved', saved)
    ui.flash('任务名称已保存')
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : '名称保存失败，请重试'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <VDialog
    :model-value="open"
    :aria-labelledby="titleId"
    :persistent="saving"
    max-width="420"
    @update:model-value="toggle"
    @after-enter="selectName"
  >
    <template #activator="{ props: activator }">
      <VBtn
        v-bind="activator"
        icon
        variant="text"
        size="x-small"
        class="shrink-0 text-muted"
        title="重命名"
        :aria-label="'重命名任务 ' + task.name"
        ><Pencil :size="15"
      /></VBtn>
    </template>
    <VCard rounded="xl" class="p-5 sm:p-6">
      <h2 :id="titleId" class="mb-4 text-lg font-semibold">重命名任务</h2>
      <VTextField
        ref="input"
        v-model="name"
        aria-label="任务名称"
        placeholder="输入任务名称"
        autocomplete="off"
        :readonly="saving"
        :error-messages="validation || error"
        @update:model-value="error = ''"
        @keydown.enter="!$event.isComposing && submit()"
      />
      <div class="mt-5 flex justify-end gap-2">
        <VBtn variant="text" :disabled="saving" @click="toggle(false)">取消</VBtn>
        <VBtn color="primary" variant="flat" :disabled="!canSave" :loading="saving" @click="submit">
          保存名称
        </VBtn>
      </div>
    </VCard>
  </VDialog>
</template>
