<script setup lang="ts">
import { computed, toRef } from 'vue'
import { VTextField } from 'vuetify/components/VTextField'
import { VTextarea } from 'vuetify/components/VTextarea'
import AppSelect from './AppSelect.vue'
import { pluginOptions, PROXY_SCHEMES, type TaskDraft } from '@/lib/taskDraft'
import type { PluginInfo } from '@/types/api'

const props = defineProps<{ draft: TaskDraft; plugins: PluginInfo[]; expanded: boolean }>()
const draft = toRef(props, 'draft')
const requesters = computed(() => props.plugins.filter((item) => item.slot === 'requester'))
const proxies = computed(() => props.plugins.filter((item) => item.slot === 'proxy'))
const requesterInfo = computed(() =>
  requesters.value.find((item) => item.name === draft.value.requester),
)
const proxyInfo = computed(() =>
  proxies.value.find((item) => item.name === draft.value.proxyProvider),
)
</script>
<template>
  <details :open="expanded" class="card form-card workflow-step">
    <summary>请求器与代理 · {{ draft.requester }} / {{ draft.proxyProvider }}</summary>
    <div class="grid-2">
      <label class="field">
        请求器
        <AppSelect
          v-model="draft.requester"
          aria-label="请求器"
          :options="pluginOptions(requesters)"
        />
      </label>
      <label class="field">
        代理
        <AppSelect
          v-model="draft.proxyProvider"
          aria-label="代理"
          :options="pluginOptions(proxies)"
        />
      </label>
    </div>
    <p v-if="requesterInfo" class="hint">{{ requesterInfo.description }}</p>
    <p v-if="proxyInfo" class="hint">{{ proxyInfo.description }}</p>
    <template v-if="draft.proxyProvider === 'static'">
      <label class="field">
        填写方式
        <AppSelect
          v-model="draft.proxyInputMode"
          aria-label="代理填写方式"
          :options="[
            { value: 'fields', label: '协议、服务器和端口' },
            { value: 'url', label: 'URL' },
          ]"
        />
      </label>
      <template v-if="draft.proxyInputMode === 'fields'">
        <div class="grid-2">
          <label class="field">
            协议
            <AppSelect v-model="draft.proxyScheme" aria-label="代理协议" :options="PROXY_SCHEMES" />
          </label>
          <label class="field">
            端口
            <VTextField v-model="draft.proxyPort" inputmode="numeric" placeholder="1080" />
          </label>
        </div>
        <label class="field">
          服务器
          <VTextField v-model="draft.proxyServer" placeholder="127.0.0.1" autocomplete="off" />
        </label>
        <div class="grid-2">
          <label class="field">
            用户名
            <VTextField v-model="draft.proxyUsername" autocomplete="off" />
          </label>
          <label class="field">
            密码
            <VTextField v-model="draft.proxyPassword" type="password" autocomplete="new-password" />
          </label>
        </div>
        <p class="hint">
          协议为 http、https、socks5 或 socks5h。socks5 在本机解析域名，socks5h
          由代理服务器解析。用户名和密码可以留空。
        </p>
      </template>
      <label v-else class="field">
        代理 URL
        <VTextField v-model="draft.proxyUrl" placeholder="socks5://127.0.0.1:1080" />
      </label>
    </template>
    <label v-else-if="draft.proxyProvider === 'rotating'" class="field">
      代理列表，每行一个
      <VTextarea v-model="draft.proxyUrls" placeholder="socks5://127.0.0.1:1080" />
      <span>每行一个 http、https、socks5 或 socks5h URL。</span>
    </label>
    <label v-else-if="draft.proxyProvider === 'pool_api'" class="field"
      >代理池地址<VTextField v-model="draft.proxyEndpoint" placeholder="http://pool.internal/lease"
    /></label>
  </details>
</template>
<style scoped>
summary {
  cursor: pointer;
  font-weight: 600;
  font-size: 13px;
}
details[open] > summary {
  margin-bottom: 10px;
}
</style>
