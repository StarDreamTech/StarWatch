<script setup lang="ts">
import { ref } from 'vue'
import type { User } from '@/types/api'

defineProps<{ user: User }>()
const failed = ref<string | null>(null)
</script>

<template>
  <span class="avatar user-avatar" aria-hidden="true">
    <img
      v-if="user.avatar_url && user.avatar_url !== failed"
      :src="user.avatar_url"
      alt=""
      loading="lazy"
      referrerpolicy="no-referrer"
      @error="failed = user.avatar_url"
    />
    <template v-else>{{ Array.from(user.nickname || user.handle || '用户')[0] }}</template>
  </span>
</template>

<style scoped>
.user-avatar {
  float: left;
  height: 32px;
  width: 32px;
  margin-right: 8px;
}
.user-avatar img {
  height: 100%;
  width: 100%;
  object-fit: cover;
  border-radius: inherit;
}
</style>
