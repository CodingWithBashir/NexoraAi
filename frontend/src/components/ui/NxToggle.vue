<script setup lang="ts">
const model = defineModel<boolean>({ default: false })
defineProps<{ label?: string; disabled?: boolean; size?: 'sm' | 'md' }>()
</script>

<template>
  <button
    type="button"
    role="switch"
    class="nx-toggle"
    :class="[{ on: model }, size === 'sm' && 'sm']"
    :aria-checked="model"
    :aria-label="label"
    :disabled="disabled"
    @click="model = !model"
  >
    <span class="knob" />
  </button>
</template>

<style scoped>
.nx-toggle {
  --w: 32px;
  --h: 18px;
  position: relative;
  width: var(--w);
  height: var(--h);
  flex: none;
  border-radius: 999px;
  background: var(--border-strong);
  transition: background var(--dur) var(--ease);
}
.nx-toggle.sm {
  --w: 26px;
  --h: 15px;
}
.nx-toggle.on {
  background: var(--accent);
}
.knob {
  position: absolute;
  top: 2px;
  left: 2px;
  width: calc(var(--h) - 4px);
  height: calc(var(--h) - 4px);
  border-radius: 50%;
  background: #fff;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.3);
  transition: transform var(--dur) var(--ease);
}
.on .knob {
  transform: translateX(calc(var(--w) - var(--h)));
}
.nx-toggle:disabled {
  opacity: 0.4;
}
</style>
