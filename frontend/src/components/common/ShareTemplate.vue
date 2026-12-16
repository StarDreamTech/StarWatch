<script setup lang="ts">
import { VBtn } from 'vuetify/components/VBtn'
import { VTextField } from 'vuetify/components/VTextField'
import AppSelect from '@/components/common/AppSelect.vue'
import { computed, ref, watch } from 'vue'
import { api } from '@/lib/client'
import { bilibili, type MonitorTemplate } from '@/lib/monitor'
import type { TaskDraft } from '@/lib/taskDraft'
import { useUiStore } from '@/stores/ui'

const props = defineProps<{ draft: TaskDraft }>()
const ui = useUiStore()
const isBili = computed(() => props.draft.url === bilibili.endpoint)
const name = ref(isBili.value ? bilibili.name : '')
const label = ref(isBili.value ? bilibili.label : '')
const parameter = ref(isBili.value ? 'vmid' : (props.draft.query[0]?.key ?? ''))
const busy = ref(false)
const link = ref('')
const error = ref('')
const share = computed(() => ({
  name: name.value.trim(),
  label: label.value.trim(),
  endpoint: props.draft.url,
  parameter: parameter.value,
  library: props.draft.requester,
  rules: props.draft.rules.map((r) => ({
    kind: r.kind,
    name: r.name.trim(),
    value_type: r.value_type ?? 'text',
    expression: r.expression.trim(),
  })),
}))
watch(share, () => {
  link.value = ''
  error.value = ''
})
async function save() {
  error.value = ''
  busy.value = true
  try {
    const result = await api<MonitorTemplate>('/debug/templates', {
      method: 'POST',
      body: JSON.stringify(share.value),
    })
    link.value = location.origin + '/pages/new?template=' + result.id
  } catch (e) {
    error.value = String(e)
  } finally {
    busy.value = false
  }
}
async function copy() {
  try {
    await navigator.clipboard.writeText(link.value)
    ui.flash('模板链接已复制')
  } catch {
    error.value = '请手动复制链接'
  }
}
</script>
<template>
  <details class="card form-card">
    <summary>保存为模板并分享</summary>
    <div class="stack" style="margin-top: 14px">
      <p class="hint">
        使用者只需填写一个查询参数。链接持有者可看到以下配置及字段规则，请确认接口路径和规则不含私密信息。
      </p>
      <div class="grid-2">
        <label class="field"
          >模板名<VTextField v-model="name" placeholder="例如 B 站粉丝与关注" maxlength="80"
        /></label>
        <label class="field"
          >让使用者填写<AppSelect
            v-model="parameter"
            aria-label="让使用者填写的参数"
            :options="[...new Set(draft.query.map((r) => r.key))]"
        /></label>
      </div>
      <label class="field"
        >参数显示名<VTextField v-model="label" placeholder="例如 B 站账号 UID" maxlength="50"
      /></label>
      <code style="overflow-wrap: anywhere"
        >GET {{ draft.url }}?{{ parameter }}=&#123;{{ label || '输入值' }}&#125;</code
      >
      <p class="hint">
        只分享上面的地址、请求库和 JSONPath
        规则。去掉全部原参数值、请求头、Cookie、正文、代理、通知和样本。默认每天一次。
      </p>
      <VBtn
        v-if="!link"
        type="button"
        :disabled="busy || !name.trim() || !label.trim() || !parameter"
        @click="save"
      >
        保存并生成分享链接
      </VBtn>
      <div v-else class="toolbar">
        <VTextField style="flex: 1" readonly aria-label="模板链接" :model-value="link" /><VBtn
          type="button"
          @click="copy"
          >复制链接</VBtn
        >
      </div>
      <p v-if="error" class="banner banner-danger">{{ error }}</p>
    </div>
  </details>
</template>
