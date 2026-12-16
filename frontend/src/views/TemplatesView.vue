<script setup lang="ts">
import { VBtn } from 'vuetify/components/VBtn'
import { ArrowRight, LayoutTemplate, Plus, ChartSpline, TvMinimalPlay, Clock3 } from '@lucide/vue'
import ModulePageShell from '@/components/common/ModulePageShell.vue'
import SavedRequests from '@/components/common/SavedRequests.vue'
import { displayLabel } from '@/lib/timezone'
import { bilibili } from '@/lib/monitor'
</script>
<template>
  <ModulePageShell
    :title="$route.meta.title"
    :description="$route.meta.description"
    :icon="LayoutTemplate"
    accent="blue"
  >
    <template #actions
      ><VBtn to="/pages/new"><Plus :size="15" />从头创建监控</VBtn></template
    >
    <h2>内置模板</h2>
    <article class="card featured">
      <div class="logo"><TvMinimalPlay :size="29" /></div>
      <div class="intro">
        <h3>{{ bilibili.name }}</h3>
        <p>输入 UP 主的 UID，持续跟踪粉丝数和关注数的变化。</p>
        <div class="traits">
          <span v-for="rule in bilibili.rules" :key="rule.name"
            ><ChartSpline :size="14" />{{ rule.name }}</span
          >
          <span><Clock3 :size="14" />每天 09:00 · {{ displayLabel }}</span>
        </div>
      </div>
      <VBtn class="max-sm:w-full" to="/pages/new?template=bilibili" color="primary" variant="flat"
        >使用模板<ArrowRight :size="15"
      /></VBtn>
    </article>
    <h2>我的模板</h2>
    <SavedRequests collection="templates" />
  </ModulePageShell>
</template>
<style scoped>
h2 {
  font-size: 16px;
  font-weight: 650;
  margin-top: 10px;
}
h3 {
  font-size: 18px;
  font-weight: 650;
}
.featured {
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 24px;
  flex-wrap: wrap;
  background: linear-gradient(110deg, #fb729910, transparent 65%, #38bdf811), var(--sw-panel);
}
.logo {
  display: grid;
  place-items: center;
  border-radius: 16px;
  width: 56px;
  height: 56px;
  background: #fb72991c;
  color: #ec5286;
  align-self: flex-start;
}
.intro {
  flex: 1 1 260px;
  min-width: 0;
}
.intro p {
  margin: 5px 0 14px;
  color: var(--sw-muted);
}
.traits,
.traits span {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.traits span {
  padding: 4px 9px;
  border-radius: 7px;
  background: var(--sw-panel-elevated);
  border: 1px solid var(--sw-border);
  font-size: 12px;
  color: var(--sw-muted);
}
.traits svg {
  color: var(--sw-accent-text);
}
@media (max-width: 640px) {
  .featured {
    padding: 18px;
    gap: 12px;
  }
}
</style>
