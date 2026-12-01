<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { Brain, Plus, Search, X, Database, FileText, Layers, Clock, Globe, Folder, GitBranch, RefreshCw, Upload, Trash2, Sparkles, StickyNote, LoaderCircle, Quote } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import NxTabs from '@/components/ui/NxTabs.vue'
import NxToggle from '@/components/ui/NxToggle.vue'
import NxProgress from '@/components/ui/NxProgress.vue'
import NxDialog from '@/components/ui/NxDialog.vue'
import { knowledgeSources, memoryFacts } from '@/data/mock'
import type { MemoryFact } from '@/types'
import { useUi } from '@/stores/ui'
import { api, upload } from '@/api/client'
import { useBackend } from '@/stores/backend'
import { useRemote } from '@/composables/remote'
import { useSettings } from '@/stores/settings'

const route = useRoute()
const ui = useUi()
const tab = computed(() => route.params.tab as string)
const settings = useSettings()
const backend = useBackend()
const { data: facts } = useRemote<MemoryFact[]>('/memory', memoryFacts)

/* ---------------- knowledge base ---------------- */
type Source = (typeof knowledgeSources)[number] & { size?: string; fileId?: string }
interface KHit { sourceId: string; source: string; chunk: number; text: string; score: number }
const { data: sources, live: kbLive } = useRemote<Source[]>('/knowledge', knowledgeSources)
const totalDocs = computed(() => sources.value.reduce((n, s) => n + s.docs, 0))
const totalChunks = computed(() => sources.value.reduce((n, s) => n + s.chunks, 0))
const compact = (n: number) => (n >= 1000 ? (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k' : String(n))
const catShare = computed(() => {
  const cs = ['Preference', 'Project', 'Profile', 'Contact', 'Workflow']
  const n = facts.value.length || 1
  return cs.map((c) => ({ l: c + 's', v: Math.round((facts.value.filter((f) => f.category === c).length / n) * 100) }))
})

const addOpen = ref(false)
const addMode = ref<'file' | 'note'>('file')
const noteName = ref('')
const noteText = ref('')
const adding = ref(false)
const fileInput = ref<HTMLInputElement>()
const dragOver = ref(false)
async function indexFiles(list: FileList | File[] | null | undefined) {
  const files = Array.from(list ?? [])
  if (!files.length) return
  if (!kbLive.value) return ui.toast('Connect the backend to index your own documents', 'info')
  adding.value = true
  for (const f of files) {
    try {
      const up = await upload(f)
      const src = await api.post<Source>('/knowledge', { fileId: up.id }, 120_000)
      sources.value.unshift(src)
      ui.toast(`Indexed ${f.name} · ${src.chunks} chunks`, 'success')
    } catch (e) {
      ui.toast(`${f.name}: ${e instanceof Error ? e.message : String(e)}`, 'error')
    }
  }
  adding.value = false
  addOpen.value = false
}
async function addNote() {
  if (!noteText.value.trim()) return
  adding.value = true
  try {
    const src = await api.post<Source>('/knowledge', { name: noteName.value.trim() || 'Note', text: noteText.value })
    sources.value.unshift(src)
    noteName.value = noteText.value = ''
    addOpen.value = false
    ui.toast('Note indexed', 'success')
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  } finally {
    adding.value = false
  }
}
function openAdd() {
  if (!kbLive.value) return ui.toast('Connect the backend to index your own documents', 'info')
  addOpen.value = true
}
async function removeSource(s: Source) {
  if (!kbLive.value || !confirm(`Remove “${s.name}” from the knowledge base?`)) return
  try {
    await api.del(`/knowledge/${s.id}`)
    sources.value = sources.value.filter((x) => x.id !== s.id)
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  }
}
const kq = ref('')
const hits = ref<KHit[] | null>(null)
const searching = ref(false)
async function searchKb() {
  if (!kq.value.trim()) return (hits.value = null)
  if (!kbLive.value) return ui.toast('Search needs the backend', 'info')
  searching.value = true
  try {
    hits.value = await api.get<KHit[]>(`/knowledge/search?q=${encodeURIComponent(kq.value)}&k=6`)
  } finally {
    searching.value = false
  }
}
const hitTerms = computed(() => kq.value.toLowerCase().split(/\W+/).filter((w) => w.length > 2))
function mark(text: string) {
  const esc = text.replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c]!)
  if (!hitTerms.value.length) return esc
  const re = new RegExp(`\\b(${hitTerms.value.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`, 'gi')
  return esc.replace(re, '<mark>$1</mark>')
}
const body = (f: MemoryFact) => ({ text: f.text, category: f.category, scope: f.scope, enabled: f.enabled })
function toggleFact(f: MemoryFact, v: boolean) {
  f.enabled = v
  if (backend.online) api.put(`/memory/${f.id}`, body(f)).catch((e) => ui.toast(String(e), 'error'))
}
const q = ref('')
const cat = ref('All')
const editing = ref<MemoryFact | null>(null)
const draft = ref<MemoryFact | null>(null)

const cats = ['All', 'Preference', 'Profile', 'Project', 'Contact', 'Workflow']
const catTone: Record<string, string> = { Preference: 'pill-accent', Profile: 'pill-info', Project: 'pill-success', Contact: 'pill-warning', Workflow: '' }
const filtered = computed(() => facts.value.filter((f) => (cat.value === 'All' || f.category === cat.value) && f.text.toLowerCase().includes(q.value.toLowerCase())))

function edit(f: MemoryFact) {
  editing.value = f
  draft.value = { ...f }
}
function addFact() {
  const f: MemoryFact = { id: 'mf' + Date.now(), text: '', category: 'Preference', source: 'Added manually', confidence: 1, scope: 'Global', enabled: true, updated: 'now' }
  editing.value = f
  draft.value = { ...f }
}
async function save() {
  if (!draft.value || !editing.value) return
  let saved: MemoryFact = { ...draft.value, updated: 'now' }
  const i = facts.value.findIndex((f) => f.id === saved.id)
  try {
    if (backend.online) saved = i >= 0 ? await api.put<MemoryFact>(`/memory/${saved.id}`, body(saved)) : await api.post<MemoryFact>('/memory', body(saved))
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
    return
  }
  if (i >= 0) facts.value[i] = saved
  else facts.value.unshift(saved)
  editing.value = null
  ui.toast('Memory saved', 'success')
}
async function remove(id: string) {
  if (backend.online && facts.value.some((f) => f.id === id)) await api.del(`/memory/${id}`).catch(() => {})
  facts.value = facts.value.filter((f) => f.id !== id)
  editing.value = null
}
const srcIcon: Record<string, unknown> = { Folder, Website: Globe, PDF: FileText, Git: GitBranch }
</script>

<template>
  <div class="page">
    <PageHeader title="Memory" subtitle="What Nexora remembers about you, your work and your knowledge sources." :icon="Brain">
      <template #actions>
        <label class="row muted master" title="After each task, Nexora saves durable facts it learned about you (name, preferences, projects). You can edit or delete them here."><NxToggle v-model="settings.memorySettings.autoLearn" label="Auto-learn from tasks" />Auto-learn {{ settings.memorySettings.autoLearn ? 'on' : 'off' }}</label>
        <button v-if="tab === 'facts'" class="btn btn-primary" @click="addFact"><Plus />Add memory</button>
        <span v-if="tab === 'knowledge' && !kbLive" class="pill">Demo</span>
        <button v-if="tab === 'knowledge'" class="btn btn-primary" @click="openAdd"><Upload />Add source</button>
      </template>
      <template #tabs>
        <NxTabs :tabs="[{ id: 'overview', label: 'Overview', to: '/memory/overview' }, { id: 'facts', label: 'Facts', count: facts.length, to: '/memory/facts' }, { id: 'knowledge', label: 'Knowledge base', count: sources.length, to: '/memory/knowledge' }]" />
      </template>
    </PageHeader>

    <div class="mem-split">
      <div class="page-body">
        <!-- Overview -->
        <div v-if="tab === 'overview'" class="page-pad ov">
          <div class="stats">
            <div class="card stat"><Brain class="si" /><div><div class="sv">{{ facts.length }}</div><div class="faint">Facts</div></div></div>
            <div class="card stat"><FileText class="si" /><div><div class="sv">{{ totalDocs }}</div><div class="faint">Documents</div></div></div>
            <div class="card stat"><Layers class="si" /><div><div class="sv">{{ compact(totalChunks) }}</div><div class="faint">Indexed chunks</div></div></div>
            <div class="card stat"><Clock class="si" /><div><div class="sv">{{ sources[0]?.updated ?? '—' }}</div><div class="faint">Last indexed</div></div></div>
          </div>
          <div class="ov-grid">
            <section class="card">
              <header class="card-header"><span class="card-title">Recently learned</span><span class="spacer" /><RouterLink to="/memory/facts" class="btn btn-ghost btn-sm">All facts</RouterLink></header>
              <div class="recent">
                <div v-for="f in facts.slice(0, 4)" :key="f.id" class="r-item">
                  <span class="pill" :class="catTone[f.category]">{{ f.category }}</span>
                  <span class="grow">{{ f.text }}</span>
                </div>
              </div>
            </section>
            <section class="card">
              <header class="card-header"><span class="card-title">Memory usage</span></header>
              <div class="card-body usage">
                <div v-for="c in catShare" :key="c.l" class="u-row">
                  <span class="u-l">{{ c.l }}</span><NxProgress :value="c.v" tone="gradient" /><span class="faint tabular">{{ c.v }}%</span>
                </div>
                <p class="faint note"><Sparkles />{{ settings.memorySettings.autoLearn ? 'Nexora learns from what you write in tasks and never stores secrets or passwords.' : 'Auto-learn is off: only memories you add are kept.' }}</p>
              </div>
            </section>
          </div>
        </div>

        <!-- Facts -->
        <div v-else-if="tab === 'facts'" class="facts">
          <div class="f-tools">
            <div class="input-wrap" style="width: 240px"><Search /><input v-model="q" class="input" placeholder="Search memories" /></div>
            <button v-for="c in cats" :key="c" class="chip" :class="{ active: cat === c }" @click="cat = c">{{ c }}</button>
          </div>
          <div class="list">
            <div v-for="f in filtered" :key="f.id" class="list-row fact" :class="{ selected: editing?.id === f.id, off: !f.enabled }" @click="edit(f)">
              <span class="pill cat" :class="catTone[f.category]">{{ f.category }}</span>
              <div class="grow">
                <div class="f-text">{{ f.text }}</div>
                <div class="faint f-src">{{ f.source }} · {{ f.scope }} · updated {{ f.updated }}</div>
              </div>
              <div class="conf hide-sm" :title="`Confidence ${Math.round(f.confidence * 100)}%`"><NxProgress :value="f.confidence * 100" :tone="f.confidence > 0.85 ? 'success' : 'warning'" :height="3" /></div>
              <NxToggle :model-value="f.enabled" size="sm" label="Enabled" @click.stop @update:model-value="(v: boolean) => toggleFact(f, v)" />
              <button class="icon-btn icon-btn-sm" title="Forget" aria-label="Forget" @click.stop="remove(f.id)"><Trash2 /></button>
            </div>
            <div v-if="!filtered.length" class="faint" style="padding: 24px 32px">No memories{{ q || cat !== 'All' ? ' match' : ' yet' }}.</div>
          </div>
        </div>

        <!-- Knowledge -->
        <div v-else class="page-pad">
          <form class="kb-search" @submit.prevent="searchKb">
            <div class="input-wrap grow"><Search /><input v-model="kq" class="input" placeholder="Search your knowledge base — the agent and chat cite the same passages" @input="!kq && (hits = null)" /></div>
            <button class="btn btn-secondary" :disabled="searching"><LoaderCircle v-if="searching" class="spin" />Search</button>
          </form>
          <div v-if="hits" class="hits">
            <p v-if="!hits.length" class="faint">No passages match “{{ kq }}”.</p>
            <div v-for="(h, i) in hits" :key="h.sourceId + h.chunk" class="card hit">
              <div class="row hit-head"><span class="cite">K{{ i + 1 }}</span><strong class="truncate">{{ h.source }}</strong><span class="faint">· chunk {{ h.chunk + 1 }}</span><span class="spacer" /><span class="faint tabular">score {{ h.score }}</span></div>
              <p class="hit-text"><Quote class="q" /><span v-html="mark(h.text.length > 420 ? h.text.slice(0, 420) + '…' : h.text)" /></p>
            </div>
          </div>
          <table class="table">
            <thead><tr><th>Source</th><th>Type</th><th class="hide-sm">Documents</th><th class="hide-sm">Chunks</th><th>Status</th><th class="hide-sm">Updated</th><th /></tr></thead>
            <tbody>
              <tr v-if="!sources.length"><td colspan="7" class="faint">Nothing indexed yet. Add PDFs, Word documents, spreadsheets or notes.</td></tr>
              <tr v-for="k in sources" :key="k.id">
                <td><span class="row"><component :is="srcIcon[k.type] ?? Database" class="k-ico" /><strong style="font-weight: 500">{{ k.name }}</strong></span></td>
                <td class="muted">{{ k.type }}</td>
                <td class="muted tabular hide-sm">{{ k.docs }}</td>
                <td class="muted tabular hide-sm">{{ k.chunks.toLocaleString() }}</td>
                <td><span class="pill" :class="k.status === 'Indexed' ? 'pill-success' : 'pill-accent'"><RefreshCw v-if="k.status !== 'Indexed'" class="spin" />{{ k.status }}</span></td>
                <td class="muted hide-sm">{{ k.updated }}</td>
                <td><button v-if="kbLive" class="icon-btn icon-btn-sm" title="Remove" aria-label="Remove source" @click="removeSource(k)"><Trash2 /></button></td>
              </tr>
            </tbody>
          </table>
          <div class="kb-drop" :class="{ over: dragOver }" role="button" tabindex="0" @click="kbLive ? fileInput?.click() : openAdd()" @keydown.enter="fileInput?.click()" @dragover.prevent="dragOver = true" @dragleave="dragOver = false" @drop.prevent="dragOver = false; indexFiles($event.dataTransfer?.files)">
            <LoaderCircle v-if="adding" class="spin" /><Upload v-else />
            <div><strong>{{ adding ? 'Indexing…' : 'Drop files here or click to choose' }}</strong><div class="faint">PDF, DOCX, XLSX, CSV, Markdown and text are split into passages and indexed for keyword (BM25) search on your server.</div></div>
          </div>
          <input ref="fileInput" type="file" multiple hidden accept=".pdf,.docx,.xlsx,.csv,.md,.txt,.json,.html" @change="indexFiles(($event.target as HTMLInputElement).files); ($event.target as HTMLInputElement).value = ''" />
        </div>
      </div>

      <NxDialog :open="addOpen" title="Add to knowledge base" @close="addOpen = false">
        <div class="row" style="gap: 6px">
          <button class="chip" :class="{ active: addMode === 'file' }" @click="addMode = 'file'"><Upload />Files</button>
          <button class="chip" :class="{ active: addMode === 'note' }" @click="addMode = 'note'"><StickyNote />Paste text</button>
        </div>
        <template v-if="addMode === 'file'">
          <button class="kb-drop" style="margin: 0" :disabled="adding" @click="fileInput?.click()"><LoaderCircle v-if="adding" class="spin" /><Upload v-else /><div><strong>{{ adding ? 'Indexing…' : 'Choose files' }}</strong><div class="faint">Up to 25 MB each.</div></div></button>
        </template>
        <template v-else>
          <label>Name<input v-model="noteName" class="input" placeholder="e.g. Brand voice guide" /></label>
          <label>Text<textarea v-model="noteText" class="textarea" rows="8" placeholder="Paste anything you want Nexora to be able to cite" /></label>
        </template>
        <template #footer>
          <button class="btn btn-ghost" @click="addOpen = false">Cancel</button>
          <button v-if="addMode === 'note'" class="btn btn-primary" :disabled="adding || !noteText.trim()" @click="addNote">Index note</button>
        </template>
      </NxDialog>

      <!-- Edit panel -->
      <aside v-if="editing && draft && tab === 'facts'" class="edit">
        <header class="e-head"><span class="card-title">{{ facts.some((f) => f.id === draft!.id) ? 'Edit memory' : 'New memory' }}</span><span class="spacer" /><button class="icon-btn" aria-label="Close" @click="editing = null"><X /></button></header>
        <div class="e-body">
          <div class="field"><label for="mt">Memory</label><textarea id="mt" v-model="draft.text" class="textarea" rows="4" placeholder="e.g. Prefers weekly summaries on Fridays" /></div>
          <div class="field"><label for="mc">Category</label><select id="mc" v-model="draft.category" class="select"><option v-for="c in cats.slice(1)" :key="c">{{ c }}</option></select></div>
          <div class="field"><label for="ms">Scope</label><select id="ms" v-model="draft.scope" class="select"><option>Global</option><option>Project</option></select></div>
          <div class="setting-row" style="padding: 0; border: 0"><div class="meta"><div class="title">Use in responses</div><div class="help">Disabled memories are kept but ignored.</div></div><div class="control"><NxToggle v-model="draft.enabled" /></div></div>
          <div class="faint" style="font-size: 12px">Source: {{ draft.source }}</div>
        </div>
        <footer class="e-foot">
          <button class="btn btn-danger btn-sm" @click="remove(draft.id)"><Trash2 />Forget</button>
          <span class="spacer" />
          <button class="btn btn-ghost btn-sm" @click="editing = null">Cancel</button>
          <button class="btn btn-primary btn-sm" :disabled="!draft.text.trim()" @click="save">Save</button>
        </footer>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.kb-search {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
}
.hits {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 20px;
}
.hit {
  padding: 10px 14px;
}
.hit-head {
  gap: 6px;
  font-size: var(--text-sm);
}
.cite {
  display: inline-grid;
  place-items: center;
  min-width: 24px;
  height: 18px;
  padding: 0 5px;
  border-radius: var(--r-xs);
  background: var(--accent-soft);
  color: var(--accent-text);
  font-size: 10.5px;
  font-weight: 600;
}
.hit-text {
  margin: 6px 0 0;
  font-size: 13px;
  line-height: 1.55;
  color: var(--text-secondary);
}
.hit-text .q {
  width: 12px;
  height: 12px;
  margin-right: 4px;
  vertical-align: -1px;
  color: var(--text-faint);
}
.hit-text :deep(mark) {
  background: color-mix(in srgb, var(--warning) 30%, transparent);
  color: inherit;
  border-radius: 2px;
}
.kb-drop.over {
  border-color: var(--accent);
  background: var(--accent-soft);
}
.master {
  font-size: var(--text-xs);
  margin-right: 6px;
}
.mem-split {
  flex: 1;
  min-height: 0;
  display: flex;
}
.mem-split > .page-body {
  flex: 1;
}
.stats {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
}
.stat {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
}
.si {
  width: 18px;
  height: 18px;
  color: var(--accent-text);
}
.sv {
  font-size: var(--text-xl);
  font-weight: 600;
  letter-spacing: -0.02em;
}
.ov-grid {
  display: grid;
  grid-template-columns: 3fr 2fr;
  gap: 16px;
  margin-top: 16px;
}
.recent {
  padding: 0 16px 12px;
}
.r-item {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  padding: 10px 0;
  border-top: 1px solid var(--border-subtle);
}
.usage {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.u-row {
  display: grid;
  grid-template-columns: 90px 1fr 36px;
  align-items: center;
  gap: 10px;
  font-size: var(--text-xs);
}
.note {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: var(--text-xs);
  margin-top: 4px;
}
.note svg {
  width: 13px;
  height: 13px;
}
.f-tools {
  display: flex;
  gap: 6px;
  align-items: center;
  padding: 14px var(--sp-8);
  overflow-x: auto;
}
.fact {
  min-height: 58px;
  padding: 8px var(--sp-8);
  align-items: center;
}
.fact.off {
  opacity: 0.55;
}
.cat {
  width: 86px;
  justify-content: center;
  flex: none;
}
.f-text {
  font-weight: 450;
}
.f-src {
  font-size: 11.5px;
  margin-top: 2px;
}
.conf {
  width: 70px;
}
.k-ico {
  width: 15px;
  height: 15px;
  color: var(--text-muted);
}
.kb-drop {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-top: 20px;
  padding: 20px;
  border: 1px dashed var(--border-strong);
  border-radius: var(--r-lg);
}
.kb-drop > svg {
  width: 20px;
  height: 20px;
  color: var(--text-muted);
}
.edit {
  width: 360px;
  flex: none;
  border-left: 1px solid var(--border);
  display: flex;
  flex-direction: column;
}
.e-head {
  display: flex;
  align-items: center;
  height: 48px;
  padding: 0 10px 0 18px;
  border-bottom: 1px solid var(--border-subtle);
}
.e-body {
  flex: 1;
  overflow-y: auto;
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.e-foot {
  display: flex;
  gap: 6px;
  padding: 12px 18px;
  border-top: 1px solid var(--border-subtle);
}
@media (max-width: 1099px) {
  .edit {
    position: fixed;
    right: 0;
    top: 0;
    bottom: 0;
    z-index: var(--z-overlay);
    background: var(--bg-canvas);
    box-shadow: var(--shadow-lg);
  }
  .stats {
    grid-template-columns: repeat(2, 1fr);
  }
  .ov-grid {
    grid-template-columns: 1fr;
  }
}
@media (max-width: 768px) {
  .f-tools,
  .fact {
    padding-left: var(--sp-4);
    padding-right: var(--sp-4);
  }
  .cat {
    display: none;
  }
  .hide-sm {
    display: none;
  }
  .edit {
    width: 100%;
  }
}
</style>
