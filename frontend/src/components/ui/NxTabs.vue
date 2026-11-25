<script setup lang="ts">
defineProps<{ tabs: { id: string; label: string; count?: number; to?: string }[] }>()
const model = defineModel<string>()
</script>

<template>
  <div class="nx-tabs" role="tablist">
    <template v-for="t in tabs" :key="t.id">
      <RouterLink v-if="t.to" :to="t.to" class="tab" active-class="active" role="tab">
        {{ t.label }}<span v-if="t.count !== undefined" class="count">{{ t.count }}</span>
      </RouterLink>
      <button v-else class="tab" :class="{ active: model === t.id }" role="tab" :aria-selected="model === t.id" @click="model = t.id">
        {{ t.label }}<span v-if="t.count !== undefined" class="count">{{ t.count }}</span>
      </button>
    </template>
  </div>
</template>

<style scoped>
.nx-tabs {
  display: flex;
  gap: 2px;
  border-bottom: 1px solid var(--border);
  overflow-x: auto;
  scrollbar-width: none;
}
.tab {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 36px;
  padding: 0 10px;
  font-size: var(--text-sm);
  font-weight: 500;
  color: var(--text-muted);
  white-space: nowrap;
  transition: color var(--dur-fast);
}
.tab:hover {
  color: var(--text);
}
.tab.active {
  color: var(--text);
}
.tab.active::after {
  content: '';
  position: absolute;
  left: 8px;
  right: 8px;
  bottom: -1px;
  height: 2px;
  border-radius: 2px;
  background: var(--accent);
}
.count {
  font-size: var(--text-2xs);
  color: var(--text-faint);
  background: var(--bg-hover);
  padding: 1px 6px;
  border-radius: 999px;
}
</style>
