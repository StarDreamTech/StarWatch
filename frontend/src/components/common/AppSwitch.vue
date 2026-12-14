<script setup lang="ts">
import { SwitchRoot, SwitchThumb } from 'reka-ui'
const checked = defineModel<boolean>({ required: true })
</script>
<template>
  <SwitchRoot v-model="checked" type="button" class="switch">
    <SwitchThumb class="thumb" />
  </SwitchRoot>
</template>
<style scoped>
.switch {
  padding: 3px;
  background: var(--sw-faint);
  width: 36px;
  border-radius: 100px;
  transition: background 0.15s;
}
.switch[data-state='checked'] {
  background: var(--sw-cyan-hover);
}
.thumb {
  display: block;
  width: 15px;
  height: 15px;
  background: white;
  border-radius: 50%;
  box-shadow: 0 1px 4px #0002;
  transition: transform 0.2s;
}
.switch[data-state='checked'] .thumb {
  transform: translateX(15px);
}

.switch:disabled {
  opacity: 0.5;
  cursor: wait;
}
</style>
