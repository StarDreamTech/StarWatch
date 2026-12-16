<script setup lang="ts">
import { VDialog } from 'vuetify/components/VDialog'
import { VBtn } from 'vuetify/components/VBtn'
import { VCard } from 'vuetify/components/VCard'
import { AlertTriangle, CircleHelp } from '@lucide/vue'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
</script>

<template>
  <VDialog
    :model-value="!!ui.pendingConfirm"
    max-width="430"
    aria-labelledby="confirm-title"
    aria-describedby="confirm-message"
    @update:model-value="!$event && ui.settleConfirm(false)"
  >
    <VCard v-if="ui.pendingConfirm" rounded="xl" class="p-6">
      <div class="flex items-center gap-3">
        <AlertTriangle v-if="ui.pendingConfirm.tone === 'danger'" class="text-rose" :size="22" />
        <CircleHelp v-else class="text-cyan" :size="22" />
        <h2 id="confirm-title" class="text-lg font-semibold">{{ ui.pendingConfirm.title }}</h2>
      </div>
      <p id="confirm-message" class="mt-3 wrap-anywhere leading-6 text-muted">
        {{ ui.pendingConfirm.message }}
      </p>
      <div class="mt-6 flex flex-wrap justify-end gap-2">
        <VBtn @click="ui.settleConfirm(false)">取消</VBtn>
        <VBtn
          variant="flat"
          :color="ui.pendingConfirm.tone === 'danger' ? 'error' : 'primary'"
          @click="ui.settleConfirm(true)"
        >
          {{ ui.pendingConfirm.confirmLabel }}
        </VBtn>
      </div>
    </VCard>
  </VDialog>
</template>
