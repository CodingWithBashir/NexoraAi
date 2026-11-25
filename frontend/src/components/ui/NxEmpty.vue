<script setup lang="ts">
defineProps<{ icon?: unknown; title: string; body?: string }>()
</script>

<template>
  <div class="nx-empty">
    <div v-if="icon" class="ico"><component :is="icon" /></div>
    <h3>{{ title }}</h3>
    <p v-if="body" class="muted">{{ body }}</p>
    <div class="actions"><slot /></div>
  </div>
</template>

<style scoped>
.nx-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 8px;
  padding: 48px 24px;
}
.ico {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: var(--bg-raised);
  border: 1px solid var(--border);
  color: var(--text-muted);
  margin-bottom: 6px;
}
.ico svg {
  width: 20px;
  height: 20px;
}
h3 {
  font-size: var(--text-md);
}
p {
  max-width: 360px;
}
.actions {
  margin-top: 8px;
  display: flex;
  gap: 8px;
}
</style>
