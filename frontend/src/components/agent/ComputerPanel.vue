<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Globe, SquareTerminal, FilePen, FolderOpen, ArrowLeft, ArrowRight, RotateCw, Lock, SkipBack, SkipForward, Play, Pause, Maximize2, Hand, X } from 'lucide-vue-next'
import type { Task } from '@/types'
import MockWebPage from './MockWebPage.vue'
import FileIcon from '@/components/ui/FileIcon.vue'
import { highlight } from '@/composables/markdown'

const props = defineProps<{ task: Task; selectedEvent?: string }>()
const emit = defineEmits<{ close: [] }>()

type Tab = 'browser' | 'terminal' | 'editor' | 'files'
const tab = ref<Tab>('browser')
const playing = ref(true)

const evIndex = computed(() => {
  const i = props.task.events.findIndex((e) => e.id === props.selectedEvent)
  return i < 0 ? props.task.events.length - 1 : i
})
const ev = computed(() => props.task.events[evIndex.value])
const isLive = computed(() => props.task.live && evIndex.value === props.task.events.length - 1 && props.task.status === 'running')

const kindToTab: Record<string, Tab> = { browser: 'browser', search: 'browser', terminal: 'terminal', python: 'terminal', editor: 'editor', file: 'files', email: 'editor', think: 'editor', http: 'terminal' }
watch(ev, (e) => {
  if (!e) return
  // Live (backend) file writes carry the file content — show it in the editor rather than the file list.
  if (e.kind === 'file' && e.output !== undefined && e.label !== 'Listing files') tab.value = 'editor'
  else tab.value = kindToTab[e.kind] ?? 'browser'
}, { immediate: true })

const tabs = [
  { id: 'browser' as Tab, label: 'Browser', icon: Globe },
  { id: 'terminal' as Tab, label: 'Terminal', icon: SquareTerminal },
  { id: 'editor' as Tab, label: 'Editor', icon: FilePen },
  { id: 'files' as Tab, label: 'Files', icon: FolderOpen },
]
const status = computed(() => (ev.value ? `Nexora is using ${tabs.find((t) => t.id === tab.value)?.label}` : 'Idle'))
const url = computed(() => (ev.value?.detail?.startsWith('http') ? ev.value.detail : 'https://deskly.io/pricing'))
const site = computed(() => (ev.value?.kind === 'search' ? 'search' : 'pricing'))

const code = `import json
import pandas as pd

def normalize(raw: dict) -> pd.DataFrame:
    rows = []
    for vendor, plans in raw.items():
        for p in plans:
            rows.append({
                "vendor": vendor,
                "plan": p["name"].title(),
                "usd_month": float(p["price"]),
                "seats": p.get("seats", 1),
            })
    return pd.DataFrame(rows)

if __name__ == "__main__":
    raw = json.load(open("data/raw_pricing.json"))
    df = normalize(raw)
    df.to_csv("data/pricing.csv", index=False)
    print(df.groupby("vendor").usd_month.median())`

const termLines = computed(() => {
  const base = [
    { t: 'cmd', s: 'pip install pandas openpyxl' },
    { t: 'muted', s: 'Successfully installed pandas-2.2.3 openpyxl-3.1.5' },
    { t: 'cmd', s: ev.value?.kind === 'terminal' || ev.value?.kind === 'python' ? ev.value.detail ?? 'python main.py' : 'python normalize.py' },
    { t: 'out', s: 'vendor' },
    { t: 'out', s: 'Deskly       49.0' },
    { t: 'out', s: 'HelpHub      39.0' },
    { t: 'out', s: 'Supportly    55.0' },
    { t: 'out', s: 'Ticketo      29.0' },
    { t: 'ok', s: '✓ wrote data/pricing.csv (23 rows)' },
  ]
  const e = ev.value
  if (e?.output !== undefined && (e.kind === 'terminal' || e.kind === 'python')) {
    const lines = e.output.split('\n')
    const cmd = lines[0]?.startsWith('$ ') ? lines.shift()!.slice(2) : (e.detail ?? '')
    return [{ t: 'cmd', s: cmd }, ...lines.map((s) => ({ t: e.status === 'failed' || /^(Traceback|Error|\[exit)/.test(s) ? 'err' : 'out', s }))]
  }
  if (props.task.error) return [{ t: 'cmd', s: 'npm run build' }, ...props.task.error.detail.split('\n').map((s) => ({ t: s.startsWith('✗') || s.startsWith('error') ? 'err' : 'out', s }))]
  return base
})
/** Tasks run by the backend carry real tool output; show that instead of the demo sandbox. */
const isBackend = computed(() => props.task.events.some((e) => e.output !== undefined))
const ext = (n: string) => n.split('.').pop()?.toLowerCase() ?? 'txt'
const editorFile = computed(() => {
  if (!isBackend.value) return null
  for (let i = evIndex.value; i >= 0; i--) {
    const e = props.task.events[i]
    if (e.kind === 'file' && e.output !== undefined && e.detail && /\.[a-z0-9]+$/i.test(e.detail)) return { name: e.detail, content: e.output }
  }
  return { name: 'untitled', content: '' }
})
const codeLang = computed(() => {
  const x = ext(editorFile.value?.name ?? '')
  return x === 'py' ? 'python' : x === 'js' || x === 'ts' || x === 'vue' ? 'js' : x === 'sh' ? 'bash' : null
})
const liveFiles = computed(() => {
  const names = new Set<string>()
  for (const a of props.task.result?.artifacts ?? []) names.add(a.name)
  for (const e of props.task.events.slice(0, evIndex.value + 1)) if (e.kind === 'file' && e.label === 'Creating file' && e.detail) names.add(e.detail)
  return [...names].sort().map((name) => ({ name, type: ext(name) }))
})
const sandboxFiles = [
  { name: 'data', type: 'folder' },
  { name: 'raw_pricing.json', type: 'json' },
  { name: 'normalize.py', type: 'py' },
  { name: 'pricing.csv', type: 'csv' },
  { name: 'todo.md', type: 'md' },
]
</script>

<template>
  <section class="computer">
    <header class="cp-head">
      <div class="grow">
        <div class="cp-title">Nexora Computer</div>
        <div class="cp-status muted"><span class="dot" :class="isLive ? 'dot-live' : ''" :style="!isLive ? 'color: var(--text-faint)' : ''" />{{ status }}<template v-if="ev?.detail"> · <code class="truncate">{{ ev.detail }}</code></template></div>
      </div>
      <button class="icon-btn" title="Take over control" aria-label="Take over"><Hand /></button>
      <button class="icon-btn" title="Expand" aria-label="Expand"><Maximize2 /></button>
      <button class="icon-btn close-btn" title="Close" aria-label="Close" @click="emit('close')"><X /></button>
    </header>

    <div class="cp-tabs">
      <button v-for="t in tabs" :key="t.id" class="cp-tab" :class="{ active: tab === t.id }" @click="tab = t.id"><component :is="t.icon" />{{ t.label }}</button>
    </div>

    <div class="cp-screen">
      <!-- Browser -->
      <div v-if="tab === 'browser'" class="b">
        <div class="b-bar">
          <ArrowLeft /><ArrowRight /><RotateCw />
          <div class="b-url"><Lock /><span class="truncate">{{ url }}</span></div>
        </div>
        <div class="b-view"><MockWebPage :site="site" /></div>
      </div>

      <!-- Terminal -->
      <div v-else-if="tab === 'terminal'" class="term">
        <div v-for="(l, i) in termLines" :key="i" :class="['tl', l.t]">
          <template v-if="l.t === 'cmd'"><span class="prompt">ubuntu@sandbox:~/task $</span> {{ l.s }}</template>
          <template v-else>{{ l.s }}</template>
        </div>
        <div v-if="isLive" class="tl"><span class="prompt">ubuntu@sandbox:~/task $</span> <span class="stream-caret" /></div>
      </div>

      <!-- Editor -->
      <div v-else-if="tab === 'editor'" class="ed">
        <div v-if="editorFile" class="ed-tab"><FileIcon :type="ext(editorFile.name)" :size="13" />{{ editorFile.name }}</div>
        <div v-else class="ed-tab"><FileIcon type="py" :size="13" />normalize.py<span class="faint">· modified</span></div>
        <pre v-if="editorFile" class="ed-code"><code><span v-for="(line, i) in editorFile.content.split('\n')" :key="i" class="ln"><span class="no">{{ i + 1 }}</span><span v-if="codeLang" v-html="highlight(line, codeLang) || ' '" /><span v-else>{{ line || ' ' }}</span></span></code></pre>
        <pre v-else class="ed-code"><code><span v-for="(line, i) in code.split('\n')" :key="i" class="ln"><span class="no">{{ i + 1 }}</span><span v-html="highlight(line, 'python') || ' '" /></span></code></pre>
      </div>

      <!-- Files -->
      <div v-else class="fl">
        <div class="section-label" style="padding: 12px 14px 6px">~/task</div>
        <div v-if="isBackend && !liveFiles.length" class="fl-row faint">No files yet</div>
        <div v-for="f in isBackend ? liveFiles : sandboxFiles" :key="f.name" class="fl-row"><FileIcon :type="f.type" :size="15" /><span>{{ f.name }}</span></div>
      </div>
    </div>

    <footer class="replay">
      <button class="icon-btn icon-btn-sm" aria-label="Previous step"><SkipBack /></button>
      <button class="icon-btn icon-btn-sm" :aria-label="playing ? 'Pause' : 'Play'" @click="playing = !playing"><Pause v-if="playing" /><Play v-else /></button>
      <button class="icon-btn icon-btn-sm" aria-label="Next step"><SkipForward /></button>
      <div class="track">
        <div class="fill" :style="{ width: ((evIndex + 1) / Math.max(1, task.events.length)) * 100 + '%' }" />
        <span v-for="(e, i) in task.events" :key="e.id" class="tick" :style="{ left: ((i + 1) / task.events.length) * 100 + '%' }" />
      </div>
      <span class="faint tabular step-count">{{ evIndex + 1 }}/{{ task.events.length }}</span>
      <span v-if="isLive" class="live"><span class="dot dot-live" />live</span>
      <span v-else class="faint" style="font-size: 12px">replay</span>
    </footer>
  </section>
</template>

<style scoped>
.computer {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  overflow: hidden;
}
.cp-head {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 12px 10px 10px 16px;
}
.cp-title {
  font-weight: 600;
  font-size: var(--text-md);
}
.cp-status {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: var(--text-xs);
  margin-top: 3px;
  min-width: 0;
}
.cp-status code {
  font-size: 11px;
  max-width: 240px;
}
.cp-tabs {
  display: flex;
  gap: 2px;
  padding: 0 10px;
  border-bottom: 1px solid var(--border);
}
.cp-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 10px;
  font-size: var(--text-xs);
  font-weight: 500;
  color: var(--text-muted);
  position: relative;
}
.cp-tab svg {
  width: 13px;
  height: 13px;
}
.cp-tab.active {
  color: var(--text);
}
.cp-tab.active::after {
  content: '';
  position: absolute;
  left: 6px;
  right: 6px;
  bottom: -1px;
  height: 2px;
  background: var(--accent);
  border-radius: 2px;
}
.cp-screen {
  flex: 1;
  min-height: 0;
  overflow: hidden;
  margin: 10px;
  border-radius: var(--r-md);
  border: 1px solid var(--border);
  background: var(--bg-inset);
}
.b {
  display: flex;
  flex-direction: column;
  height: 100%;
}
.b-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 7px 10px;
  border-bottom: 1px solid var(--border);
  background: var(--bg-raised);
  color: var(--text-muted);
}
.b-bar > svg {
  width: 14px;
  height: 14px;
}
.b-url {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 6px;
  height: 26px;
  padding: 0 10px;
  border-radius: var(--r-full);
  background: var(--bg-inset);
  font-size: var(--text-xs);
  color: var(--text-secondary);
  min-width: 0;
}
.b-url svg {
  width: 11px;
  height: 11px;
  color: var(--success);
  flex: none;
}
.b-view {
  flex: 1;
  overflow: auto;
}
.term {
  height: 100%;
  overflow: auto;
  padding: 12px 14px;
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.7;
  color: var(--text-secondary);
}
.tl.cmd {
  color: var(--text);
  margin-top: 6px;
}
.prompt {
  color: var(--success);
}
.tl.muted {
  color: var(--text-faint);
}
.tl.ok {
  color: var(--success);
}
.tl.err {
  color: var(--danger);
}
.ed {
  height: 100%;
  display: flex;
  flex-direction: column;
}
.ed-tab {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 7px 12px;
  border-bottom: 1px solid var(--border);
  font-size: var(--text-xs);
  background: var(--bg-raised);
}
.ed-code {
  flex: 1;
  margin: 0;
  overflow: auto;
  padding: 10px 0;
  font-size: 12px;
  line-height: 1.65;
}
.ln {
  display: block;
  padding-right: 12px;
}
.no {
  display: inline-block;
  width: 38px;
  padding-right: 12px;
  text-align: right;
  color: var(--text-faint);
  user-select: none;
}
.ed-code :deep(.tk-k) { color: var(--code-keyword); }
.ed-code :deep(.tk-s) { color: var(--code-string); }
.ed-code :deep(.tk-c) { color: var(--code-comment); }
.ed-code :deep(.tk-f) { color: var(--code-fn); }
.ed-code :deep(.tk-n) { color: var(--code-number); }
.fl-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px;
}
.fl-row:hover {
  background: var(--bg-hover);
}
.replay {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px 12px 12px;
}
.track {
  position: relative;
  flex: 1;
  height: 4px;
  margin: 0 10px;
  border-radius: 999px;
  background: var(--bg-active);
}
.fill {
  position: absolute;
  inset: 0 auto 0 0;
  border-radius: inherit;
  background: var(--nx-gradient);
  transition: width var(--dur-slow) var(--ease);
}
.tick {
  position: absolute;
  top: -2px;
  width: 2px;
  height: 8px;
  margin-left: -1px;
  background: var(--border-strong);
  border-radius: 1px;
}
.step-count {
  font-size: 12px;
  margin-right: 6px;
}
.live {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--success);
  font-weight: 500;
}
</style>
