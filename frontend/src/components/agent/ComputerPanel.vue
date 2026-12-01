<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Globe, SquareTerminal, FilePen, FolderOpen, ArrowLeft, ArrowRight, RotateCw, Lock, SkipBack, SkipForward, Play, Pause, Maximize2, Minimize2, Hand, X, ExternalLink } from 'lucide-vue-next'
import type { Task } from '@/types'
import MockWebPage from './MockWebPage.vue'
import FileIcon from '@/components/ui/FileIcon.vue'
import LiveFilePreview from './LiveFilePreview.vue'
import { highlight } from '@/composables/markdown'
import { taskFileUrl } from '@/api/client'

const props = defineProps<{ task: Task; selectedEvent?: string; fileUrl?: (path: string) => string; readonly?: boolean; hideClose?: boolean }>()
const router = useRouter()
const urlFor = (path: string) => (props.fileUrl ? props.fileUrl(path) : taskFileUrl(props.task.id, path))
const emit = defineEmits<{ close: []; select: [id: string | undefined] }>()

type Tab = 'browser' | 'terminal' | 'editor' | 'files'
const tab = ref<Tab>('browser')
const playing = ref(false)
const expanded = ref(false)

const evIndex = computed(() => {
  const i = props.task.events.findIndex((e) => e.id === props.selectedEvent)
  return i < 0 ? props.task.events.length - 1 : i
})
const ev = computed(() => props.task.events[evIndex.value])

/* Replay: step through the recorded events (selection is owned by the parent). */
function stepTo(i: number) {
  const n = props.task.events.length
  if (!n) return
  const j = Math.max(0, Math.min(n - 1, i))
  emit('select', j === n - 1 && props.task.live ? undefined : props.task.events[j].id)
}
let playTimer: number | undefined
function togglePlay() {
  if (playing.value) return stopPlay()
  if (evIndex.value >= props.task.events.length - 1) stepTo(0)
  playing.value = true
  playTimer = window.setInterval(() => {
    if (evIndex.value >= props.task.events.length - 1) return stopPlay()
    stepTo(evIndex.value + 1)
  }, 1100)
}
function stopPlay() {
  playing.value = false
  window.clearInterval(playTimer)
}
function seek(e: MouseEvent) {
  const r = (e.currentTarget as HTMLElement).getBoundingClientRect()
  stepTo(Math.round(((e.clientX - r.left) / r.width) * props.task.events.length) - 1)
}
onBeforeUnmount(stopPlay)
function takeOver() {
  const u = liveShot.value?.url
  router.push(u ? { path: '/browser', query: { url: u } } : '/browser')
}
const isLive = computed(() => props.task.live && evIndex.value === props.task.events.length - 1 && props.task.status === 'running')

const kindToTab: Record<string, Tab> = { browser: 'browser', search: 'browser', terminal: 'terminal', python: 'terminal', editor: 'editor', file: 'files', email: 'editor', think: 'editor', http: 'terminal', slides: 'files', chart: 'browser', site: 'files', agents: 'editor', app: 'editor' }
/** File open in the Files tab's inline preview (decks, documents, sheets, web pages…). */
const openFile = ref<string | null>(null)
const canPreview = computed(() => isBackend.value && !props.readonly)
const RICH = /\.(pptx|docx|pdf|xlsx|csv|html?|png|jpe?g|svg|md)$/i

const tabs = [
  { id: 'browser' as Tab, label: 'Browser', icon: Globe },
  { id: 'terminal' as Tab, label: 'Terminal', icon: SquareTerminal },
  { id: 'editor' as Tab, label: 'Editor', icon: FilePen },
  { id: 'files' as Tab, label: 'Files', icon: FolderOpen },
]
const status = computed(() => (ev.value ? `Nexora is using ${tabs.find((t) => t.id === tab.value)?.label}` : 'Idle'))
/** Latest real browser screenshot / search result at or before the selected event (backend tasks). */
const liveShot = computed(() => {
  for (let i = evIndex.value; i >= 0; i--) {
    const e = props.task.events[i]
    if (e.image) return { src: urlFor(e.image), url: e.url ?? e.detail ?? '' }
  }
  return null
})
const liveSearch = computed(() => {
  const e = ev.value
  if (!e || e.kind !== 'search' || e.output === undefined) return null
  return e.output
    .split('\n\n')
    .map((b) => b.split('\n'))
    .filter((l) => l.length >= 2 && l[1].startsWith('http'))
    .map((l) => ({ title: l[0].replace(/^\[\d+\]\s*/, ''), url: l[1], snippet: l.slice(2).join(' ') }))
})
const url = computed(() => liveShot.value?.url || (ev.value?.detail?.startsWith('http') ? ev.value.detail : 'https://deskly.io/pricing'))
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
watch(ev, (e) => {
  if (!e) return
  // Live (backend) file writes carry the file content — show it in the editor rather than the file list.
  const path = (e.detail ?? '').split(' · ')[0]
  if (canPreview.value && (e.kind === 'slides' || (e.kind === 'file' && RICH.test(path) && !/\.md$/i.test(path))) && RICH.test(path)) {
    tab.value = 'files'
    openFile.value = path
  } else if (canPreview.value && e.kind === 'site') {
    tab.value = 'files'
    openFile.value = liveFiles.value.find((f) => /(^|\/)index\.html?$/i.test(f.name))?.name ?? null
  } else if (e.kind === 'file' && e.output !== undefined && e.label !== 'Listing files') tab.value = 'editor'
  else tab.value = kindToTab[e.kind] ?? 'browser'
}, { immediate: true })
</script>

<template>
  <section class="computer" :class="{ expanded }">
    <header class="cp-head">
      <div class="grow">
        <div class="cp-title">Nexora Computer</div>
        <div class="cp-status muted"><span class="dot" :class="isLive ? 'dot-live' : ''" :style="!isLive ? 'color: var(--text-faint)' : ''" />{{ status }}<template v-if="ev?.detail"> · <code class="truncate">{{ ev.detail }}</code></template></div>
      </div>
      <button v-if="!readonly" class="icon-btn" title="Open this page in your own browser session" aria-label="Take over" @click="takeOver"><Hand /></button>
      <button class="icon-btn hide-sm" :title="expanded ? 'Exit full screen' : 'Full screen'" :aria-label="expanded ? 'Exit full screen' : 'Full screen'" @click="expanded = !expanded"><Minimize2 v-if="expanded" /><Maximize2 v-else /></button>
      <button v-if="!hideClose" class="icon-btn close-btn" title="Close" aria-label="Close" @click="emit('close')"><X /></button>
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
        <div v-if="isBackend && liveSearch && (ev?.kind === 'search')" class="b-view serp">
          <div class="serp-q faint">Results for “{{ ev?.detail }}”</div>
          <a v-for="r in liveSearch" :key="r.url" class="serp-r" :href="r.url" target="_blank" rel="noopener noreferrer">
            <span class="serp-u truncate">{{ r.url }}</span>
            <span class="serp-t">{{ r.title }}</span>
            <span class="serp-s muted">{{ r.snippet }}</span>
          </a>
          <div v-if="!liveSearch.length" class="faint serp-empty">{{ ev?.output }}</div>
        </div>
        <div v-else-if="isBackend && liveShot" class="b-view shot"><img :src="liveShot.src" :alt="`Screenshot of ${liveShot.url}`" /></div>
        <div v-else-if="isBackend" class="b-view b-idle faint"><Globe />No page opened yet in this task</div>
        <div v-else class="b-view"><MockWebPage :site="site" /></div>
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
        <div v-if="canPreview && openFile" class="fl-preview">
          <div class="fl-pv-bar">
            <button class="icon-btn icon-btn-sm" aria-label="Back to files" @click="openFile = null"><ArrowLeft /></button>
            <FileIcon :type="ext(openFile)" :size="14" /><span class="grow truncate">{{ openFile }}</span>
            <a class="icon-btn icon-btn-sm" :href="urlFor(openFile)" target="_blank" rel="noopener" title="Open in new tab" aria-label="Open in new tab"><ExternalLink /></a>
          </div>
          <div class="fl-pv-body"><LiveFilePreview :file-id="`${task.id}:${openFile}`" /></div>
        </div>
        <template v-else-if="isBackend">
          <template v-for="f in liveFiles" :key="f.name">
            <button v-if="canPreview" class="fl-row fl-link fl-btn" @click="openFile = f.name"><FileIcon :type="f.type" :size="15" /><span class="grow truncate">{{ f.name }}</span><a class="fl-ext-a" :href="urlFor(f.name)" target="_blank" rel="noopener" aria-label="Open in new tab" @click.stop><ExternalLink class="fl-ext" /></a></button>
            <a v-else class="fl-row fl-link" :href="urlFor(f.name)" target="_blank" rel="noopener"><FileIcon :type="f.type" :size="15" /><span class="grow truncate">{{ f.name }}</span><ExternalLink class="fl-ext" /></a>
          </template>
        </template>
        <div v-for="f in sandboxFiles" v-else :key="f.name" class="fl-row"><FileIcon :type="f.type" :size="15" /><span>{{ f.name }}</span></div>
      </div>
    </div>

    <footer class="replay">
      <button class="icon-btn icon-btn-sm" aria-label="Previous step" :disabled="evIndex <= 0" @click="(stopPlay(), stepTo(evIndex - 1))"><SkipBack /></button>
      <button class="icon-btn icon-btn-sm" :aria-label="playing ? 'Pause replay' : 'Play replay'" :disabled="task.events.length < 2" @click="togglePlay"><Pause v-if="playing" /><Play v-else /></button>
      <button class="icon-btn icon-btn-sm" aria-label="Next step" :disabled="evIndex >= task.events.length - 1" @click="(stopPlay(), stepTo(evIndex + 1))"><SkipForward /></button>
      <div class="track" role="slider" :aria-valuemin="1" :aria-valuemax="task.events.length" :aria-valuenow="evIndex + 1" aria-label="Replay position" @click="seek">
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
.computer.expanded {
  position: fixed;
  inset: 12px;
  z-index: var(--z-modal);
  border-radius: var(--r-lg);
  box-shadow: var(--shadow-lg);
  border: 1px solid var(--border);
}
.track {
  cursor: pointer;
}
.fl-link {
  text-decoration: none;
  color: inherit;
}
.fl-link:hover {
  background: var(--bg-hover);
}
.fl-ext {
  width: 13px;
  height: 13px;
  opacity: 0;
  color: var(--text-faint);
}
.fl-link:hover .fl-ext {
  opacity: 1;
}
.fl {
  position: relative;
  height: 100%;
  overflow: auto;
}
.fl-btn {
  width: 100%;
  text-align: left;
  font: inherit;
}
.fl-ext-a {
  display: inline-grid;
  place-items: center;
  color: inherit;
}
.fl-preview {
  display: flex;
  flex-direction: column;
  position: absolute;
  inset: 0;
  background: var(--bg-elevated);
}
.fl-pv-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border-bottom: 1px solid var(--border-subtle);
  font-size: var(--text-sm);
  flex: none;
}
.fl-pv-body {
  flex: 1;
  min-height: 0;
  overflow: auto;
}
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
.b-view.shot {
  background: #fff;
}
.b-view.shot img {
  display: block;
  width: 100%;
  height: auto;
}
.b-idle {
  display: grid;
  place-content: center;
  justify-items: center;
  gap: 8px;
  font-size: var(--text-sm);
}
.b-idle svg {
  width: 22px;
  height: 22px;
}
.serp {
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.serp-q {
  font-size: var(--text-xs);
}
.serp-r {
  display: flex;
  flex-direction: column;
  gap: 2px;
  text-decoration: none;
  color: inherit;
}
.serp-u {
  font-size: 11.5px;
  color: var(--success);
}
.serp-t {
  color: var(--accent-text);
  font-weight: 500;
}
.serp-r:hover .serp-t {
  text-decoration: underline;
}
.serp-s {
  font-size: var(--text-sm);
  line-height: 1.45;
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
