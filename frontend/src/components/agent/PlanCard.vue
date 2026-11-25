<script setup lang="ts">
import { computed, ref } from 'vue'
import { CircleCheck, Circle, LoaderCircle, CircleX, CircleSlash, ChevronDown, ListChecks } from 'lucide-vue-next'
import type { PlanStep } from '@/types'
import NxProgress from '@/components/ui/NxProgress.vue'

const props = defineProps<{ steps: PlanStep[]; planning?: boolean }>()
const open = ref(true)
const done = computed(() => props.steps.filter((s) => s.status === 'done').length)
const icon = { done: CircleCheck, active: LoaderCircle, pending: Circle, failed: CircleX, skipped: CircleSlash }
</script>

<template>
  <section class="plan card">
    <button class="plan-head" :aria-expanded="open" @click="open = !open">
      <ListChecks class="pi" />
      <span class="card-title">Plan</span>
      <span v-if="!planning" class="faint tabular">{{ done }}/{{ steps.length }}</span>
      <span class="spacer" />
      <div v-if="!planning" class="pbar"><NxProgress :value="(done / Math.max(1, steps.length)) * 100" tone="gradient" /></div>
      <ChevronDown class="chev" :class="{ closed: !open }" />
    </button>
    <div v-if="open" class="plan-body">
      <template v-if="planning">
        <div v-for="i in 4" :key="i" class="step">
          <span class="skeleton" style="width: 15px; height: 15px; border-radius: 50%" />
          <span class="skeleton" :style="{ width: 40 + i * 9 + '%', height: '12px' }" />
        </div>
      </template>
      <ol v-else>
        <li v-for="(s, i) in steps" :key="s.id" class="step" :class="s.status">
          <component :is="icon[s.status]" class="si" :class="{ spin: s.status === 'active' }" />
          <span class="num faint tabular">{{ i + 1 }}</span>
          <span class="grow">{{ s.title }}</span>
          <span v-if="s.status === 'active'" class="pill pill-accent">In progress</span>
          <span v-else-if="s.status === 'failed'" class="pill pill-danger">Failed</span>
          <span v-else-if="s.status === 'skipped'" class="faint" style="font-size: 12px">Skipped</span>
        </li>
      </ol>
    </div>
  </section>
</template>

<style scoped>
.plan-head {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 12px 14px;
}
.pi {
  width: 15px;
  height: 15px;
  color: var(--accent-text);
}
.pbar {
  width: 90px;
}
.chev {
  width: 15px;
  height: 15px;
  color: var(--text-faint);
  transition: transform var(--dur-fast);
}
.chev.closed {
  transform: rotate(-90deg);
}
.plan-body {
  padding: 0 8px 8px;
}
ol {
  list-style: none;
  margin: 0;
  padding: 0;
}
.step {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 34px;
  padding: 0 8px;
  border-radius: var(--r-md);
  color: var(--text-secondary);
}
.step.active {
  background: var(--bg-hover);
  color: var(--text);
}
.step.done {
  color: var(--text-secondary);
}
.step.pending,
.step.skipped {
  color: var(--text-muted);
}
.si {
  width: 15px;
  height: 15px;
  flex: none;
}
.done .si { color: var(--success); }
.active .si { color: var(--accent); }
.pending .si, .skipped .si { color: var(--text-faint); }
.failed .si { color: var(--danger); }
.failed { color: var(--text); }
.num {
  width: 12px;
  font-size: var(--text-xs);
}
</style>
