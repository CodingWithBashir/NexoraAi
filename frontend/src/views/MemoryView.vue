<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { Brain, Plus, Search, Ellipsis, X, Database, FileText, Layers, Clock, Globe, Folder, GitBranch, RefreshCw, Upload, Trash2, Sparkles } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import NxTabs from '@/components/ui/NxTabs.vue'
import NxToggle from '@/components/ui/NxToggle.vue'
import NxProgress from '@/components/ui/NxProgress.vue'
import { knowledgeSources, memoryFacts } from '@/data/mock'
import type { MemoryFact } from '@/types'
import { useUi } from '@/stores/ui'
import { api } from '@/api/client'
import { useBackend } from '@/stores/backend'

const route = useRoute()
const ui = useUi()
const tab = computed(() => route.params.tab as string)
const enabled = ref(true)
const facts = ref<MemoryFact[]>(structuredClone(memoryFacts))
const backend = useBackend()
onMounted(async () => {
  if (backend.online) facts.value = await api.get<MemoryFact[]>('/memory')
})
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
        <label class="row muted master"><NxToggle v-model="enabled" label="Memory enabled" />Memory {{ enabled ? 'on' : 'off' }}</label>
        <button v-if="tab === 'facts'" class="btn btn-primary" @click="addFact"><Plus />Add memory</button>
        <button v-if="tab === 'knowledge'" class="btn btn-primary"><Upload />Add source</button>
      </template>
      <template #tabs>
        <NxTabs :tabs="[{ id: 'overview', label: 'Overview', to: '/memory/overview' }, { id: 'facts', label: 'Facts', count: facts.length, to: '/memory/facts' }, { id: 'knowledge', label: 'Knowledge base', count: knowledgeSources.length, to: '/memory/knowledge' }]" />
      </template>
    </PageHeader>

    <div class="mem-split">
      <div class="page-body">
        <!-- Overview -->
        <div v-if="tab === 'overview'" class="page-pad ov">
          <div class="stats">
            <div class="card stat"><Brain class="si" /><div><div class="sv">{{ facts.length }}</div><div class="faint">Facts</div></div></div>
            <div class="card stat"><FileText class="si" /><div><div class="sv">136</div><div class="faint">Documents</div></div></div>
            <div class="card stat"><Layers class="si" /><div><div class="sv">13.5k</div><div class="faint">Embeddings</div></div></div>
            <div class="card stat"><Clock class="si" /><div><div class="sv">2m</div><div class="faint">Last updated</div></div></div>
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
                <div v-for="c in [{ l: 'Preferences', v: 34 }, { l: 'Projects', v: 28 }, { l: 'Profile', v: 14 }, { l: 'Contacts', v: 12 }, { l: 'Workflows', v: 12 }]" :key="c.l" class="u-row">
                  <span class="u-l">{{ c.l }}</span><NxProgress :value="c.v * 2.5" tone="gradient" /><span class="faint tabular">{{ c.v }}%</span>
                </div>
                <p class="faint note"><Sparkles />Nexora asks before remembering sensitive details.</p>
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
              <button class="icon-btn icon-btn-sm" aria-label="More" @click.stop><Ellipsis /></button>
            </div>
          </div>
        </div>

        <!-- Knowledge -->
        <div v-else class="page-pad">
          <table class="table">
            <thead><tr><th>Source</th><th>Type</th><th class="hide-sm">Documents</th><th class="hide-sm">Chunks</th><th>Status</th><th class="hide-sm">Updated</th><th /></tr></thead>
            <tbody>
              <tr v-for="k in knowledgeSources" :key="k.id">
                <td><span class="row"><component :is="srcIcon[k.type] ?? Database" class="k-ico" /><strong style="font-weight: 500">{{ k.name }}</strong></span></td>
                <td class="muted">{{ k.type }}</td>
                <td class="muted tabular hide-sm">{{ k.docs }}</td>
                <td class="muted tabular hide-sm">{{ k.chunks.toLocaleString() }}</td>
                <td><span class="pill" :class="k.status === 'Indexed' ? 'pill-success' : 'pill-accent'"><RefreshCw v-if="k.status !== 'Indexed'" class="spin" />{{ k.status }}</span></td>
                <td class="muted hide-sm">{{ k.updated }}</td>
                <td><button class="icon-btn icon-btn-sm" aria-label="Re-index"><RefreshCw /></button></td>
              </tr>
            </tbody>
          </table>
          <div class="kb-drop"><Upload /><div><strong>Drop files, folders or paste a URL</strong><div class="faint">PDF, DOCX, Markdown, websites and Git repositories are chunked and embedded locally.</div></div></div>
        </div>
      </div>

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
