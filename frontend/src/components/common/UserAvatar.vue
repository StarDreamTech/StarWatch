<script setup lang="ts">
import { VAvatar } from 'vuetify/components/VAvatar'
import { ref } from 'vue'
import type { User } from '@/types/api'

defineProps<{ user: User }>()
const failed = ref<string | null>(null)
</script>

<template>
  <VAvatar class="user-avatar float-left mr-2 text-white" size="32" aria-hidden="true">
    <img
      v-if="user.avatar_url && user.avatar_url !== failed"
      :src="user.avatar_url"
      alt=""
      loading="lazy"
      referrerpolicy="no-referrer"
      @error="failed = user.avatar_url"
    />
    <template v-else>{{ Array.from(user.nickname || user.handle || '用户')[0] }}</template>
  </VAvatar>
</template>

<style scoped>
.user-avatar {
  background: var(--sw-brand-gradient);
}
.user-avatar img {
  height: 100%;
  width: 100%;
  object-fit: cover;
  border-radius: inherit;
}
</style>
