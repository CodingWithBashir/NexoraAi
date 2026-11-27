<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { X } from 'lucide-vue-next'

/** Small modal dialog: overlay, Esc / backdrop to close, focus moves into the dialog on open. */
const props = withDefaults(defineProps<{ open: boolean; title: string; width?: number }>(), { width: 460 })
const emit = defineEmits<{ close: [] }>()
const box = ref<HTMLElement>()

function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape') {
    e.stopPropagation()
    emit('close')
  }
}
watch(
  () => props.open,
  async (o) => {
    if (o) {
      window.addEventListener('keydown', onKey, true)
      await nextTick()
      box.value?.querySelector<HTMLElement>('input, textarea, select, button:not(.x)')?.focus()
    } else window.removeEventListener('keydown', onKey, true)
  },
  { immediate: true },
)
onBeforeUnmount(() => window.removeEventListener('keydown', onKey, true))
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="nx-dlg-overlay" @mousedown.self="emit('close')">
      <section ref="box" class="nx-dlg" role="dialog" aria-modal="true" :aria-label="title" :style="{ width: `min(${width}px, calc(100vw - 24px))` }">
        <header class="nx-dlg-head">
          <h2>{{ title }}</h2>
          <button class="icon-btn icon-btn-sm x" aria-label="Close" @click="emit('close')"><X /></button>
        </header>
        <div class="nx-dlg-body"><slot /></div>
        <footer v-if="$slots.footer" class="nx-dlg-foot"><slot name="footer" /></footer>
      </section>
    </div>
  </Teleport>
</template>

<style scoped>
.nx-dlg-overlay {
  position: fixed;
  inset: 0;
  z-index: var(--z-modal);
  background: color-mix(in srgb, #000 45%, transparent);
  display: grid;
  place-items: start center;
  padding-top: 12vh;
  animation: fade var(--dur) var(--ease);
}
.nx-dlg {
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: var(--r-xl);
  box-shadow: var(--shadow-lg);
  display: flex;
  flex-direction: column;
  max-height: 80vh;
  animation: pop var(--dur) var(--ease);
}
.nx-dlg-head {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 14px 16px 6px;
}
.nx-dlg-head h2 {
  flex: 1;
  margin: 0;
  font-size: var(--text-lg);
  font-weight: 600;
}
.nx-dlg-body {
  padding: 8px 16px 16px;
  overflow: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.nx-dlg-body :deep(label) {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: var(--text-sm);
  font-weight: 500;
}
.nx-dlg-foot {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  padding: 12px 16px;
  border-top: 1px solid var(--border-subtle);
}
@keyframes fade {
  from {
    opacity: 0;
  }
}
@keyframes pop {
  from {
    opacity: 0;
    transform: translateY(6px) scale(0.98);
  }
}
</style>
