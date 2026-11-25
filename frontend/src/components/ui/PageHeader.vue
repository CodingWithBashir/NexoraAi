<script setup lang="ts">
defineProps<{ title: string; subtitle?: string; icon?: unknown }>()
</script>

<template>
  <header class="page-header">
    <div class="ph-main">
      <div class="ph-title">
        <span v-if="icon" class="ph-icon"><component :is="icon" /></span>
        <h1>{{ title }}</h1>
        <slot name="badge" />
      </div>
      <p v-if="subtitle" class="muted ph-sub">{{ subtitle }}</p>
    </div>
    <div class="ph-actions"><slot name="actions" /></div>
  </header>
  <div v-if="$slots.tabs" class="ph-tabs"><slot name="tabs" /></div>
</template>

<style scoped>
.page-header {
  display: flex;
  align-items: flex-end;
  gap: var(--sp-4);
  padding: var(--sp-6) var(--sp-8) var(--sp-4);
  flex-wrap: wrap;
}
.ph-main {
  flex: 1;
  min-width: 220px;
}
.ph-title {
  display: flex;
  align-items: center;
  gap: 10px;
}
.ph-icon {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: var(--bg-raised);
  border: 1px solid var(--border);
  color: var(--text-secondary);
}
.ph-icon svg {
  width: 15px;
  height: 15px;
}
h1 {
  font-size: var(--text-xl);
}
.ph-sub {
  margin-top: 4px;
}
.ph-actions {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}
.ph-tabs {
  padding: 0 var(--sp-8);
}
@media (max-width: 768px) {
  .page-header {
    padding: var(--sp-4) var(--sp-4) var(--sp-3);
  }
  .ph-tabs {
    padding: 0 var(--sp-4);
  }
}
</style>
