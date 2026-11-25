<script setup lang="ts">
import { computed, ref } from 'vue'
import { Search, Download } from 'lucide-vue-next'
import { activityLogs } from '@/data/mock'

const level = ref('all')
const q = ref('')
const logs = computed(() => activityLogs.filter((l) => (level.value === 'all' || l.level === level.value) && (l.message + l.source + l.actor).toLowerCase().includes(q.value.toLowerCase())))
</script>

<template>
  <section class="setting-section">
    <p class="desc">An append-only audit trail of everything Nexora and your account did.</p>
    <div class="tools">
      <div class="input-wrap" style="width: 220px"><Search /><input v-model="q" class="input" placeholder="Filter logs" /></div>
      <button v-for="l in ['all', 'info', 'warn', 'error', 'debug']" :key="l" class="chip" :class="{ active: level === l }" @click="level = l">{{ l === 'all' ? 'All levels' : l }}</button>
      <span class="spacer" />
      <button class="btn btn-ghost btn-sm"><Download />Export</button>
    </div>
    <div class="logs">
      <div v-for="l in logs" :key="l.id" class="log" :class="l.level">
        <span class="time tabular">{{ l.time }}</span>
        <span class="lvl">{{ l.level }}</span>
        <span class="src">{{ l.source }}</span>
        <span class="msg">{{ l.message }}</span>
        <span class="actor">{{ l.actor }}</span>
      </div>
      <div v-if="!logs.length" class="empty faint">No log entries match.</div>
    </div>
  </section>
</template>

<style scoped>
.tools {
  display: flex;
  gap: 6px;
  align-items: center;
  margin-bottom: 12px;
  flex-wrap: wrap;
}
.logs {
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  background: var(--bg-inset);
  font-family: var(--font-mono);
  font-size: 12px;
  overflow-x: auto;
}
.log {
  display: grid;
  grid-template-columns: 130px 52px 76px minmax(260px, 1fr) 70px;
  gap: 12px;
  align-items: center;
  min-height: 32px;
  padding: 4px 14px;
  border-bottom: 1px solid var(--border-subtle);
}
.log:last-child {
  border-bottom: 0;
}
.log:hover {
  background: var(--bg-hover);
}
.time,
.actor {
  color: var(--text-faint);
}
.src {
  color: var(--accent-text);
}
.msg {
  color: var(--text-secondary);
}
.lvl {
  text-transform: uppercase;
  font-size: 10.5px;
  font-weight: 600;
  color: var(--text-muted);
}
.warn .lvl { color: var(--warning); }
.error .lvl { color: var(--danger); }
.error .msg { color: var(--text); }
.info .lvl { color: var(--info); }
.empty {
  padding: 20px;
  text-align: center;
  font-family: var(--font-sans);
}
</style>
