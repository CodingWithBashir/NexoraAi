<script setup lang="ts">
import { computed } from 'vue'
import { CircleCheck, CircleX, CircleDashed, LoaderCircle, TriangleAlert, Pause, Clock, ListChecks } from 'lucide-vue-next'

const props = withDefaults(defineProps<{ status: string; variant?: 'icon' | 'pill' }>(), { variant: 'icon' })

const map: Record<string, { label: string; tone: string; icon: unknown; spin?: boolean }> = {
  running: { label: 'Running', tone: 'accent', icon: LoaderCircle, spin: true },
  planning: { label: 'Planning', tone: 'accent', icon: ListChecks },
  awaiting_approval: { label: 'Needs approval', tone: 'warning', icon: TriangleAlert },
  completed: { label: 'Completed', tone: 'success', icon: CircleCheck },
  success: { label: 'Success', tone: 'success', icon: CircleCheck },
  failed: { label: 'Failed', tone: 'danger', icon: CircleX },
  error: { label: 'Error', tone: 'danger', icon: CircleX },
  denied: { label: 'Denied', tone: 'danger', icon: CircleX },
  queued: { label: 'Queued', tone: 'muted', icon: Clock },
  paused: { label: 'Paused', tone: 'muted', icon: Pause },
  idle: { label: 'Idle', tone: 'muted', icon: CircleDashed },
}
const s = computed(() => map[props.status] ?? { label: props.status, tone: 'muted', icon: CircleDashed })
</script>

<template>
  <span v-if="variant === 'pill'" class="pill" :class="s.tone !== 'muted' && `pill-${s.tone}`">
    <component :is="s.icon" :class="{ spin: s.spin }" />{{ s.label }}
  </span>
  <span v-else class="status-icon" :class="`tone-${s.tone}`" :title="s.label">
    <component :is="s.icon" :class="{ spin: s.spin }" />
  </span>
</template>

<style scoped>
.status-icon {
  display: inline-grid;
  place-items: center;
  flex: none;
}
.status-icon svg {
  width: 15px;
  height: 15px;
}
.tone-accent { color: var(--accent); }
.tone-warning { color: var(--warning); }
.tone-success { color: var(--success); }
.tone-danger { color: var(--danger); }
.tone-muted { color: var(--text-faint); }
</style>
