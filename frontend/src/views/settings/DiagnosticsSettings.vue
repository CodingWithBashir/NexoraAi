<script setup lang="ts">
import { ref } from 'vue'
import { CircleCheck, TriangleAlert, RefreshCw, Copy } from 'lucide-vue-next'
import { useUi } from '@/stores/ui'

const ui = useUi()
const running = ref(false)
const services = ref([
  { name: 'API gateway', detail: 'api.nexora.dev', status: 'ok', latency: '42 ms' },
  { name: 'Model router', detail: '3 providers healthy', status: 'ok', latency: '118 ms' },
  { name: 'Sandbox pool', detail: '2 running · 1 queued · 5 max', status: 'ok', latency: '—' },
  { name: 'Browser service', detail: 'Chromium 131 · headful', status: 'ok', latency: '64 ms' },
  { name: 'Vector store', detail: '13.5k embeddings', status: 'ok', latency: '9 ms' },
  { name: 'Local models (Ollama)', detail: 'Not reachable at localhost:11434', status: 'warn', latency: '—' },
])
const spark = [40, 42, 38, 55, 47, 44, 60, 52, 48, 42, 39, 45, 41, 43, 46, 44, 42, 50, 47, 42]
function rerun() {
  running.value = true
  setTimeout(() => {
    running.value = false
    ui.toast('Diagnostics complete · 5 healthy, 1 warning', 'info')
  }, 1400)
}
const sysinfo = `Nexora 0.1.0 (web) · build 2026.11.25
Browser: ${navigator.userAgent.split(') ')[0]})
Viewport: ${window.innerWidth}×${window.innerHeight} · DPR ${window.devicePixelRatio}
Region: af-central · Sandbox image: nexora/python:3.11-2026.11`
</script>

<template>
  <section class="setting-section">
    <div class="row" style="margin-bottom: 12px">
      <div class="grow"><h2 style="font-size: var(--text-lg)">System health</h2><p class="muted">Checked 1 minute ago</p></div>
      <button class="btn btn-secondary btn-sm" :disabled="running" @click="rerun"><RefreshCw :class="{ spin: running }" />Run diagnostics</button>
    </div>
    <div class="setting-group">
      <div v-for="s in services" :key="s.name" class="setting-row">
        <CircleCheck v-if="s.status === 'ok'" class="si ok" /><TriangleAlert v-else class="si warn" />
        <div class="meta"><div class="title">{{ s.name }}</div><div class="help">{{ s.detail }}</div></div>
        <div class="control"><span class="faint tabular" style="font-size: 12px">{{ s.latency }}</span><span class="pill" :class="s.status === 'ok' ? 'pill-success' : 'pill-warning'">{{ s.status === 'ok' ? 'Healthy' : 'Degraded' }}</span></div>
      </div>
    </div>
  </section>

  <section class="setting-section">
    <h2>Latency · last 20 minutes</h2>
    <div class="card chart">
      <svg viewBox="0 0 400 80" preserveAspectRatio="none" role="img" aria-label="API latency sparkline">
        <defs><linearGradient id="lg" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#6e7bff" stop-opacity="0.35" /><stop offset="1" stop-color="#6e7bff" stop-opacity="0" /></linearGradient></defs>
        <path :d="'M0,80 ' + spark.map((v, i) => `L${(i / (spark.length - 1)) * 400},${80 - v}`).join(' ') + ' L400,80 Z'" fill="url(#lg)" />
        <path :d="spark.map((v, i) => `${i ? 'L' : 'M'}${(i / (spark.length - 1)) * 400},${80 - v}`).join(' ')" fill="none" stroke="var(--accent)" stroke-width="2" vector-effect="non-scaling-stroke" />
      </svg>
      <div class="row faint" style="font-size: 12px; margin-top: 8px"><span>p50 44 ms</span><span>p95 58 ms</span><span class="spacer" /><span>0 errors</span></div>
    </div>
  </section>

  <section class="setting-section">
    <h2>System information</h2>
    <div class="sysinfo"><pre>{{ sysinfo }}</pre><button class="icon-btn icon-btn-sm" aria-label="Copy" @click="ui.toast('Copied to clipboard', 'success')"><Copy /></button></div>
  </section>
</template>

<style scoped>
.si {
  width: 17px;
  height: 17px;
  flex: none;
}
.si.ok { color: var(--success); }
.si.warn { color: var(--warning); }
.chart {
  padding: 16px;
}
.chart svg {
  width: 100%;
  height: 90px;
  display: block;
}
.sysinfo {
  position: relative;
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  background: var(--bg-inset);
}
.sysinfo pre {
  margin: 0;
  padding: 12px 14px;
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.7;
  color: var(--text-secondary);
  white-space: pre-wrap;
}
.sysinfo .icon-btn {
  position: absolute;
  top: 8px;
  right: 8px;
}
</style>
