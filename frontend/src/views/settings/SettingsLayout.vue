<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { User, Cpu, Shield, Globe, HardDrive, Activity, ScrollText, Plug, BellRing, Search } from 'lucide-vue-next'

const route = useRoute()
const router = useRouter()
const groups = [
  { label: 'Account', items: [{ to: '/settings/general', label: 'General', icon: User }] },
  { label: 'Agent', items: [
    { to: '/settings/models', label: 'Models', icon: Cpu },
    { to: '/settings/search', label: 'Web search', icon: Search },
    { to: '/settings/connectors', label: 'Connectors', icon: Plug },
    { to: '/settings/notifications', label: 'Notifications', icon: BellRing },
  ] },
  { label: 'Security', items: [
    { to: '/settings/security', label: 'Security', icon: Shield },
    { to: '/settings/permissions', label: 'Browser permissions', icon: Globe },
  ] },
  { label: 'System', items: [
    { to: '/settings/storage', label: 'Storage', icon: HardDrive },
    { to: '/settings/diagnostics', label: 'Diagnostics', icon: Activity },
    { to: '/settings/activity', label: 'Activity logs', icon: ScrollText },
  ] },
]
const flat = groups.flatMap((g) => g.items)
const current = computed(() => flat.find((i) => i.to === route.path))
</script>

<template>
  <div class="settings">
    <aside class="s-nav" aria-label="Settings">
      <h1>Settings</h1>
      <template v-for="g in groups" :key="g.label">
        <div class="section-label s-group">{{ g.label }}</div>
        <RouterLink v-for="i in g.items" :key="i.to" :to="i.to" class="s-item" active-class="active"><component :is="i.icon" />{{ i.label }}</RouterLink>
      </template>
    </aside>
    <div class="s-mobile">
      <select class="select" :value="route.path" aria-label="Settings section" @change="router.push(($event.target as HTMLSelectElement).value)">
        <optgroup v-for="g in groups" :key="g.label" :label="g.label"><option v-for="i in g.items" :key="i.to" :value="i.to">{{ i.label }}</option></optgroup>
      </select>
    </div>
    <div class="s-content">
      <div class="s-inner">
        <h2 class="s-title">{{ current?.label }}</h2>
        <RouterView />
      </div>
    </div>
  </div>
</template>

<style scoped>
.settings {
  display: flex;
  height: 100%;
  min-height: 0;
}
.s-nav {
  width: 228px;
  flex: none;
  padding: 20px 10px;
  border-right: 1px solid var(--border);
  overflow-y: auto;
}
.s-nav h1 {
  font-size: var(--text-lg);
  padding: 0 8px 6px;
}
.s-group {
  padding: 16px 8px 6px;
}
.s-item {
  display: flex;
  align-items: center;
  gap: 9px;
  height: 30px;
  padding: 0 8px;
  border-radius: var(--r-sm);
  color: var(--text-secondary);
}
.s-item svg {
  width: 15px;
  height: 15px;
  color: var(--text-muted);
}
.s-item:hover {
  background: var(--bg-hover);
  color: var(--text);
}
.s-item.active {
  background: var(--bg-active);
  color: var(--text);
}
.s-item.active svg {
  color: var(--text);
}
.s-mobile {
  display: none;
}
.s-content {
  flex: 1;
  min-width: 0;
  overflow-y: auto;
}
.s-inner {
  max-width: 760px;
  margin: 0 auto;
  padding: 28px 32px 60px;
}
.s-title {
  font-size: var(--text-xl);
  margin-bottom: 22px;
}
@media (max-width: 768px) {
  .settings {
    flex-direction: column;
  }
  .s-nav {
    display: none;
  }
  .s-mobile {
    display: block;
    padding: 12px 16px;
    border-bottom: 1px solid var(--border);
  }
  .s-inner {
    padding: 18px 16px 40px;
  }
}
</style>
