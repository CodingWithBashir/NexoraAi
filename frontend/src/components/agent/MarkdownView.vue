<script setup lang="ts">
import { computed } from 'vue'
import { renderMarkdown } from '@/composables/markdown'

const props = defineProps<{ source: string; streaming?: boolean; hotCite?: number | null }>()
const emit = defineEmits<{ cite: [id: number | null]; citeClick: [id: number] }>()
const html = computed(() => {
  let h = renderMarkdown(props.source, { streaming: props.streaming })
  if (props.hotCite) h = h.replace(new RegExp(`class="cite" data-cite="${props.hotCite}"`, 'g'), `class="cite hot" data-cite="${props.hotCite}"`)
  return h
})

function onOver(e: MouseEvent) {
  const el = (e.target as HTMLElement).closest('[data-cite]') as HTMLElement | null
  emit('cite', el ? Number(el.dataset.cite) : null)
}
function onClick(e: MouseEvent) {
  const t = e.target as HTMLElement
  const cite = t.closest('[data-cite]') as HTMLElement | null
  if (cite) emit('citeClick', Number(cite.dataset.cite))
  if (t.matches('[data-copy]')) {
    const code = t.closest('.code-block')?.querySelector('code')?.textContent ?? ''
    navigator.clipboard?.writeText(code)
    t.textContent = 'Copied'
    setTimeout(() => (t.textContent = 'Copy'), 1400)
  }
}
</script>

<template>
  <!-- eslint-disable-next-line vue/no-v-html — renderer escapes all input -->
  <div class="prose md" @mouseover="onOver" @click="onClick" v-html="html" />
</template>

<style scoped>
.md :deep(.code-block) {
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  background: var(--bg-inset);
  overflow: hidden;
}
.md :deep(.code-head) {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 6px 8px 6px 12px;
  font-size: var(--text-xs);
  color: var(--text-muted);
  border-bottom: 1px solid var(--border-subtle);
  font-family: var(--font-mono);
}
.md :deep(.code-copy) {
  font-family: var(--font-sans);
  font-size: var(--text-xs);
  color: var(--text-muted);
  padding: 2px 8px;
  border-radius: 4px;
}
.md :deep(.code-copy:hover) {
  background: var(--bg-hover);
  color: var(--text);
}
.md :deep(pre) {
  margin: 0;
  padding: 12px 14px;
  overflow-x: auto;
  font-size: 12.5px;
  line-height: 1.6;
}
.md :deep(.tk-k) { color: var(--code-keyword); }
.md :deep(.tk-s) { color: var(--code-string); }
.md :deep(.tk-c) { color: var(--code-comment); font-style: italic; }
.md :deep(.tk-f) { color: var(--code-fn); }
.md :deep(.tk-n) { color: var(--code-number); }
</style>
