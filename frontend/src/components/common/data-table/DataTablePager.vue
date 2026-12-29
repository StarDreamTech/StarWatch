<script setup lang="ts">
import { computed, ref } from 'vue'
import { VBtn } from 'vuetify/components/VBtn'
import AppSelect from '../AppSelect.vue'
import { pageNumbers, pageRange } from './pagination'
import './pager.css'

const props = withDefaults(
  defineProps<{
    page: number
    pageSize: number
    sizes?: number[]
    total?: number
    hasNext?: boolean
    loading?: boolean
  }>(),
  { sizes: () => [10, 20, 50], total: undefined },
)
const emit = defineEmits<{ change: [page: number, size: number] }>()
const jump = ref('')
const range = computed(() =>
  props.total === undefined ? null : pageRange(props.page, props.pageSize, props.total),
)
const options = computed(() => props.sizes.map((n) => ({ value: String(n), label: n + ' 条/页' })))
function go(n: number) {
  jump.value = ''
  if (
    Number.isSafeInteger(n) &&
    n > 0 &&
    n !== props.page &&
    (!range.value || n <= range.value.pages)
  )
    emit('change', n, props.pageSize)
}
</script>
<template>
  <nav
    v-if="total !== undefined ? total > sizes[0]! : page > 1 || hasNext || pageSize > sizes[0]!"
    class="sd-dt-pager"
    aria-label="分页"
  >
    <span v-if="range" class="sd-dt-count"
      >共 <b>{{ total }}</b> 条 ·
      {{
        range.offset + 1 === range.end
          ? '第 ' + range.end + ' 条'
          : range.offset + 1 + '–' + range.end
      }}</span
    >
    <span v-else class="sd-dt-count">第 {{ page }} 页</span>
    <span class="sd-dt-pages">
      <VBtn
        variant="text"
        :disabled="loading || page <= 1"
        aria-label="上一页"
        @click="go(page - 1)"
        >‹</VBtn
      >
      <template v-for="(n, i) in range ? pageNumbers(range.page, range.pages) : [page]" :key="i">
        <span v-if="n === '…'" class="sd-dt-gap">…</span>
        <VBtn
          v-else
          variant="text"
          :class="{ 'is-on': n === page }"
          :aria-current="n === page ? 'page' : undefined"
          :disabled="loading"
          @click="go(n)"
          >{{ n }}</VBtn
        >
      </template>
      <VBtn
        variant="text"
        :disabled="loading || (range ? page >= range.pages : !hasNext)"
        aria-label="下一页"
        @click="go(page + 1)"
        >›</VBtn
      >
    </span>
    <div class="sd-dt-tools">
      <AppSelect
        aria-label="每页条数"
        hide-details
        :disabled="loading"
        :model-value="String(pageSize)"
        :options="options"
        @change="emit('change', 1, Number($event))"
      />
      <form v-if="range && range.pages > 7" @submit.prevent="go(Number(jump))">
        跳至
        <input
          v-model="jump"
          aria-label="跳至页码"
          type="number"
          min="1"
          :max="range.pages"
          inputmode="numeric"
          :placeholder="String(page)"
          :disabled="loading"
        />
        页
      </form>
    </div>
  </nav>
</template>
<style scoped>
.sd-dt-pager {
  --dt-ink: var(--sw-ink);
  --dt-ink2: var(--sw-muted);
  --dt-line: var(--sw-border);
  --dt-accent: var(--sw-accent-text);
  --sd-fill: #036b91;
  --sd-on-fill: #fff;
  width: 100%;
  min-width: 0;
  grid-column: 1/-1;
}
.sd-dt-pages .v-btn {
  letter-spacing: normal;
  box-shadow: none;
}
.sd-dt-pages .is-on :deep(.v-btn__overlay) {
  opacity: 0;
}
.sd-dt-tools .sw-select {
  width: 106px;
  min-width: 0;
}
.sd-dt-tools :deep(.v-field) {
  --v-input-control-height: 32px;
  min-height: 32px;
  font-size: 12.5px;
  border-radius: 8px;
}
.sd-dt-tools :deep(.v-field__input) {
  min-height: 32px;
  padding-block: 0;
}
</style>
