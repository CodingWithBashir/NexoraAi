<script setup lang="ts">
import { Trash2, Download, Archive } from 'lucide-vue-next'
import NxProgress from '@/components/ui/NxProgress.vue'
import { useUi } from '@/stores/ui'

const ui = useUi()
const parts = [
  { label: 'Files', size: 2.1, color: 'var(--accent)' },
  { label: 'Sandbox snapshots', size: 0.9, color: 'var(--nx-aqua)' },
  { label: 'Browser recordings', size: 0.6, color: 'var(--warning)' },
  { label: 'Knowledge embeddings', size: 0.4, color: 'var(--success)' },
  { label: 'Chat history', size: 0.2, color: 'var(--info)' },
]
const total = 20
const used = parts.reduce((a, p) => a + p.size, 0)
</script>

<template>
  <section class="setting-section">
    <h2>Usage</h2>
    <p class="desc">{{ used.toFixed(1) }} GB of {{ total }} GB used on the Pro plan.</p>
    <div class="card usage">
      <div class="stack">
        <span v-for="p in parts" :key="p.label" :style="{ width: (p.size / total) * 100 + '%', background: p.color }" :title="`${p.label}: ${p.size} GB`" />
      </div>
      <div class="legend">
        <div v-for="p in parts" :key="p.label" class="lg">
          <span class="sw" :style="{ background: p.color }" />
          <span class="grow">{{ p.label }}</span>
          <span class="tabular muted">{{ p.size.toFixed(1) }} GB</span>
        </div>
      </div>
    </div>
  </section>

  <section class="setting-section">
    <h2>Retention</h2>
    <p class="desc">Automatically clean up large artifacts.</p>
    <div class="setting-group">
      <div class="setting-row"><div class="meta"><div class="title">Browser recordings</div><div class="help">Replays of agent browser sessions.</div></div><div class="control"><select class="select"><option>Keep 30 days</option><option>Keep 7 days</option><option>Keep forever</option></select></div></div>
      <div class="setting-row"><div class="meta"><div class="title">Sandbox snapshots</div><div class="help">Filesystem state of finished tasks.</div></div><div class="control"><select class="select"><option>Keep 14 days</option><option>Keep 3 days</option><option>Keep forever</option></select></div></div>
      <div class="setting-row"><div class="meta"><div class="title">Chat history</div></div><div class="control"><select class="select"><option>Keep forever</option><option>Keep 90 days</option></select></div></div>
    </div>
  </section>

  <section class="setting-section">
    <h2>Maintenance</h2>
    <div class="setting-group">
      <div class="setting-row"><Archive class="mi" /><div class="meta"><div class="title">Clear cache</div><div class="help">Frees 312 MB of temporary files.</div></div><div class="control"><button class="btn btn-secondary btn-sm" @click="ui.toast('Cache cleared · 312 MB freed', 'success')">Clear</button></div></div>
      <div class="setting-row"><Download class="mi" /><div class="meta"><div class="title">Export all data</div><div class="help">ZIP of files, chats, tasks and memory (JSON).</div></div><div class="control"><button class="btn btn-secondary btn-sm">Request export</button></div></div>
      <div class="setting-row"><Trash2 class="mi" /><div class="meta"><div class="title">Delete old recordings</div><div class="help">Removes recordings older than 30 days (0.4 GB).</div></div><div class="control"><button class="btn btn-danger btn-sm">Delete</button></div></div>
    </div>
    <div style="margin-top: 14px"><NxProgress :value="(used / total) * 100" tone="gradient" :height="6" /></div>
  </section>
</template>

<style scoped>
.usage {
  padding: 16px;
}
.stack {
  display: flex;
  height: 12px;
  border-radius: 999px;
  overflow: hidden;
  background: var(--bg-active);
  gap: 2px;
}
.legend {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px 24px;
  margin-top: 16px;
}
.lg {
  display: flex;
  align-items: center;
  gap: 8px;
}
.sw {
  width: 9px;
  height: 9px;
  border-radius: 3px;
}
.mi {
  width: 16px;
  height: 16px;
  color: var(--text-muted);
}
@media (max-width: 560px) {
  .legend {
    grid-template-columns: 1fr;
  }
}
</style>
