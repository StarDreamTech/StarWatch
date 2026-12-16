<script setup lang="ts">
import { computed, ref, useId, watch } from 'vue'
import { Copy, ExternalLink, Globe2, LockKeyhole, Share2 } from '@lucide/vue'
import { VBtn } from 'vuetify/components/VBtn'
import { VCard } from 'vuetify/components/VCard'
import { VDialog } from 'vuetify/components/VDialog'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { api, ApiError } from '@/lib/client'
import { metricNames } from '@/lib/activity'
import type { Task } from '@/types/api'

const props = defineProps<{ task: Task }>()
const emit = defineEmits<{ saved: [task: Task] }>()
const ui = useUiStore()
const auth = useAuthStore()
const open = ref(false)
const busy = ref(false)
const error = ref('')
const copied = ref(false)
const title = useId()
const url = computed(() => location.origin + '/public/' + encodeURIComponent(props.task.id))
const fields = computed(() => metricNames(props.task))
watch(open, () => {
  error.value = ''
  copied.value = false
})
async function save(visible: boolean) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    const updated = await api<Task>('/tasks/' + encodeURIComponent(props.task.id) + '/visibility', {
      method: 'PATCH',
      body: JSON.stringify({ is_public: visible }),
    })
    emit('saved', updated)
    if (!visible) open.value = false
    ui.flash(visible ? '任务已公开，可复制只读链接' : '已取消公开，原链接已失效')
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : '设置失败，请重试'
  } finally {
    busy.value = false
  }
}
async function copy() {
  try {
    await navigator.clipboard.writeText(url.value)
    copied.value = true
  } catch {
    error.value = '请选中上方链接后手动复制'
  }
}
</script>

<template>
  <VDialog
    v-if="auth.isAuthenticated"
    v-model="open"
    max-width="450"
    :persistent="busy"
    :aria-labelledby="title"
  >
    <template #activator="{ props: button }">
      <VBtn
        v-bind="button"
        size="small"
        variant="text"
        class="share-task"
        :title="task.is_public ? '管理公开链接' : '公开分享'"
        :aria-label="task.is_public ? '管理公开链接' : '公开分享'"
        :color="task.is_public ? 'primary' : undefined"
      >
        <Globe2 v-if="task.is_public" :size="15" /><Share2 v-else :size="15" />
        <span class="share-text">{{ task.is_public ? '已公开' : '分享' }}</span>
      </VBtn>
    </template>
    <VCard rounded="xl" class="p-5 sm:p-6">
      <h2 :id="title" class="flex items-center gap-2 text-lg font-semibold">
        <Globe2 :size="19" class="text-cyan" />{{
          task.is_public ? '管理公开链接' : '公开分享任务'
        }}
      </h2>
      <p class="mt-4 font-semibold wrap-anywhere">{{ task.name }}</p>
      <p class="mt-2 text-sm leading-6 text-muted">
        公开后，任何人都能在公开监控列表查看任务名称、运行状态、时间、响应码、耗时和当前整数指标的历史曲线。只有你可以修改任务。
      </p>
      <div class="mt-2 flex flex-wrap gap-1">
        <span v-for="name in fields" :key="name" class="badge wrap-anywhere" data-tone="cyan">{{
          name
        }}</span>
      </div>
      <p class="mt-3 flex gap-2 text-xs leading-5 text-muted">
        <LockKeyhole
          :size="14"
          class="mt-0.5 shrink-0"
        />请求地址、配置、原始响应、错误详情和提取的文本不会公开。
      </p>
      <template v-if="task.is_public">
        <a
          :href="url"
          target="_blank"
          rel="noopener"
          class="mt-4 flex items-center gap-2 rounded-lg bg-canvas p-3 text-sm wrap-anywhere text-[var(--sw-accent-text)]"
          >{{ url }}<ExternalLink :size="15" class="shrink-0"
        /></a>
      </template>
      <p v-if="error" class="mt-2 text-sm text-rose" role="alert">{{ error }}</p>
      <div class="mt-5 flex flex-wrap justify-end gap-2">
        <VBtn
          v-if="task.is_public"
          class="mr-auto"
          variant="text"
          color="error"
          :loading="busy"
          @click="save(false)"
          >取消公开</VBtn
        >
        <VBtn variant="text" :disabled="busy" @click="open = false">{{
          task.is_public ? '关闭' : '取消'
        }}</VBtn>
        <VBtn
          v-if="task.is_public"
          class="max-[400px]:w-full"
          color="primary"
          variant="flat"
          :disabled="busy"
          @click="copy"
          ><Copy :size="15" />{{ copied ? '已复制' : '复制链接' }}</VBtn
        >
        <VBtn v-else color="primary" variant="flat" :loading="busy" @click="save(true)"
          >确认公开</VBtn
        >
      </div>
    </VCard>
  </VDialog>
</template>
