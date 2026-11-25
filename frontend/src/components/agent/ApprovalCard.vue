<script setup lang="ts">
import { ref } from 'vue'
import { TriangleAlert, Check, X, Pencil, ShieldCheck } from 'lucide-vue-next'
import type { ApprovalRequest } from '@/types'

defineProps<{ approval: ApprovalRequest }>()
const emit = defineEmits<{ approve: []; deny: [] }>()
const remember = ref(false)
</script>

<template>
  <section class="approval" role="alertdialog" aria-labelledby="ap-title">
    <header class="row">
      <span class="ap-ico"><TriangleAlert /></span>
      <div class="grow">
        <div id="ap-title" class="ap-title">Approval required — {{ approval.title }}</div>
        <div class="muted ap-desc">{{ approval.description }}</div>
      </div>
    </header>
    <div class="ap-meta row">
      <span class="tag mono">{{ approval.tool }}</span>
      <span class="pill" :class="approval.risk === 'high' ? 'pill-danger' : approval.risk === 'medium' ? 'pill-warning' : 'pill-success'">{{ approval.risk }} risk</span>
    </div>
    <pre class="payload">{{ approval.payload }}</pre>
    <label class="checkbox muted remember"><input v-model="remember" type="checkbox" />Always allow this tool for this task</label>
    <div class="row ap-actions">
      <button class="btn btn-primary" @click="emit('approve')"><Check />Approve</button>
      <button class="btn btn-secondary"><Pencil />Edit</button>
      <span class="spacer" />
      <button class="btn btn-danger" @click="emit('deny')"><X />Deny</button>
    </div>
    <div class="faint foot row"><ShieldCheck />Policy: actions that contact more than 5 people need your approval.</div>
  </section>
</template>

<style scoped>
.approval {
  border: 1px solid color-mix(in srgb, var(--warning) 45%, transparent);
  background: color-mix(in srgb, var(--warning) 7%, var(--bg-elevated));
  border-radius: var(--r-lg);
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
header {
  align-items: flex-start !important;
  gap: 12px !important;
}
.ap-ico {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: var(--warning-soft);
  color: var(--warning);
  flex: none;
}
.ap-ico svg {
  width: 16px;
  height: 16px;
}
.ap-title {
  font-weight: 600;
}
.ap-desc {
  margin-top: 2px;
}
.payload {
  margin: 0;
  padding: 10px 12px;
  background: var(--bg-inset);
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.6;
  overflow-x: auto;
  color: var(--text-secondary);
}
.remember {
  font-size: var(--text-xs);
}
.foot {
  font-size: var(--text-xs);
}
.foot svg {
  width: 13px;
  height: 13px;
}
</style>
