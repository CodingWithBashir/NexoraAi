<script setup lang="ts">
withDefaults(defineProps<{ value: number; tone?: 'accent' | 'success' | 'warning' | 'danger' | 'gradient'; height?: number }>(), { tone: 'accent', height: 4 })
</script>

<template>
  <div class="nx-progress" :style="{ height: height + 'px' }" role="progressbar" :aria-valuenow="Math.round(value)" aria-valuemin="0" aria-valuemax="100">
    <div class="bar" :class="tone" :style="{ width: Math.min(100, Math.max(0, value)) + '%' }" />
  </div>
</template>

<style scoped>
.nx-progress {
  width: 100%;
  background: var(--bg-active);
  border-radius: 999px;
  overflow: hidden;
}
.bar {
  height: 100%;
  border-radius: inherit;
  transition: width var(--dur-slow) var(--ease);
}
.accent { background: var(--accent); }
.success { background: var(--success); }
.warning { background: var(--warning); }
.danger { background: var(--danger); }
.gradient { background: var(--nx-gradient); }
</style>
