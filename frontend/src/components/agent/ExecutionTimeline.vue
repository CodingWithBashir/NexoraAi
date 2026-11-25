<script setup lang="ts">
import { computed } from 'vue'
import type { PlanStep, TaskEvent } from '@/types'
import ToolIcon from '@/components/ui/ToolIcon.vue'

const props = defineProps<{ events: TaskEvent[]; steps: PlanStep[]; selected?: string }>()
const emit = defineEmits<{ select: [id: string] }>()

const groups = computed(() => {
  const g: { step?: PlanStep; events: TaskEvent[] }[] = []
  for (const e of props.events) {
    const last = g[g.length - 1]
    if (last && last.step?.id === e.stepId) last.events.push(e)
    else g.push({ step: props.steps.find((s) => s.id === e.stepId), events: [e] })
  }
  return g
})
</script>

<template>
  <div class="timeline">
    <div v-for="(g, gi) in groups" :key="gi" class="tl-group">
      <div v-if="g.step" class="tl-step">
        <span class="node" :class="g.step.status" />
        <span class="step-title">{{ g.step.title }}</span>
      </div>
      <div v-for="e in g.events" :key="e.id" class="tl-event" :class="[e.status, { sel: selected === e.id }]" @click="emit('select', e.id)">
        <span class="rail" />
        <button class="ev-chip" :aria-pressed="selected === e.id">
          <ToolIcon :kind="e.kind" class="ev-ico" />
          <span class="ev-label">{{ e.label }}</span>
          <code v-if="e.detail" class="ev-detail truncate">{{ e.detail }}</code>
          <span v-if="e.status === 'active'" class="live-dot" />
        </button>
        <span class="time faint tabular">{{ e.time }}</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.timeline {
  display: flex;
  flex-direction: column;
}
.tl-step {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 0 6px;
  font-weight: 500;
}
.node {
  width: 11px;
  height: 11px;
  border-radius: 50%;
  border: 2px solid var(--text-faint);
  flex: none;
  margin-left: 2px;
}
.node.done {
  background: var(--success);
  border-color: var(--success);
}
.node.active {
  border-color: var(--accent);
  box-shadow: 0 0 0 4px var(--accent-soft);
}
.node.failed {
  background: var(--danger);
  border-color: var(--danger);
}
.tl-event {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 34px;
  position: relative;
}
.rail {
  width: 15px;
  align-self: stretch;
  flex: none;
  position: relative;
}
.rail::before {
  content: '';
  position: absolute;
  left: 7px;
  top: 0;
  bottom: 0;
  width: 1px;
  background: var(--border-strong);
}
.ev-chip {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  max-width: calc(100% - 100px);
  height: 28px;
  padding: 0 10px;
  border-radius: var(--r-md);
  background: var(--bg-hover);
  border: 1px solid var(--border-subtle);
  font-size: var(--text-xs);
  color: var(--text-secondary);
  transition: border-color var(--dur-fast), background var(--dur-fast);
}
.ev-chip:hover {
  border-color: var(--border-strong);
}
.sel .ev-chip {
  border-color: var(--accent);
  background: var(--accent-soft);
}
.ev-ico {
  width: 13px;
  height: 13px;
  color: var(--text-muted);
  flex: none;
}
.ev-label {
  font-weight: 500;
  white-space: nowrap;
}
.ev-detail {
  color: var(--text-muted);
  font-size: 11.5px;
}
.failed .ev-chip {
  border-color: color-mix(in srgb, var(--danger) 40%, transparent);
  background: var(--danger-soft);
}
.failed .ev-ico,
.failed .ev-label {
  color: var(--danger);
}
.active .ev-chip {
  color: var(--text);
}
.live-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent);
  animation: nx-pulse 1.2s infinite;
  flex: none;
}
.time {
  margin-left: auto;
  font-size: 11.5px;
  white-space: nowrap;
}
</style>
