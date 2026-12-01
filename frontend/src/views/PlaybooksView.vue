<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  BookMarked, Plus, Play, Pencil, Trash2, Network, Presentation, Rocket, FileText, Mail, Github, Sheet, Paperclip, X, LoaderCircle, Telescope, ListTodo,
} from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import NxDialog from '@/components/ui/NxDialog.vue'
import NxEmpty from '@/components/ui/NxEmpty.vue'
import { useRemote } from '@/composables/remote'
import { useUi } from '@/stores/ui'
import { useTasks } from '@/stores/tasks'
import { useBackend } from '@/stores/backend'
import { api, upload, type Uploaded } from '@/api/client'
import type { Task } from '@/types'

interface Variable { name: string; label: string; placeholder?: string; default?: string; required?: boolean }
interface Playbook {
  id: string; name: string; description: string; icon: string; category: string; mode: 'task' | 'research' | 'wide'
  prompt: string; variables: Variable[]; steps?: string[]; builtin: boolean; uses?: number; requires?: string[]
}

const router = useRouter()
const ui = useUi()
const tasks = useTasks()
const backend = useBackend()
const { data: playbooks, live, reload } = useRemote<Playbook[]>('/playbooks', [])
const icons: Record<string, unknown> = { Network, Presentation, Rocket, FileText, Mail, Github, Sheet, BookMarked }
const modeLabel = { task: 'Task', research: 'Research', wide: 'Wide research' }
const modeIcon = { task: ListTodo, research: Telescope, wide: Network }

const category = ref('All')
const categories = computed(() => ['All', ...new Set(playbooks.value.map((p) => p.category))])
const shown = computed(() => playbooks.value.filter((p) => category.value === 'All' || p.category === category.value))

/* ---- run ---- */
const running = ref<Playbook | null>(null)
const values = reactive<Record<string, string>>({})
const files = ref<Uploaded[]>([])
const uploading = ref(false)
const starting = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)
function openRun(p: Playbook) {
  running.value = p
  files.value = []
  for (const k of Object.keys(values)) delete values[k]
  for (const v of p.variables) values[v.name] = v.default ?? ''
}
const preview = computed(() => {
  const p = running.value
  if (!p) return ''
  return p.prompt.replace(/\{\{\s*(\w+)\s*\}\}/g, (_, n: string) => values[n]?.trim() || `‹${p.variables.find((v) => v.name === n)?.label ?? n}›`)
})
const missing = computed(() => (running.value?.variables ?? []).filter((v) => v.required && !values[v.name]?.trim()))
async function addFiles(e: Event) {
  const list = (e.target as HTMLInputElement).files
  if (!list?.length) return
  uploading.value = true
  try {
    for (const f of Array.from(list)) files.value.push(await upload(f))
  } catch (err) {
    ui.toast(err instanceof Error ? err.message : String(err), 'error')
  } finally {
    uploading.value = false
    if (fileInput.value) fileInput.value.value = ''
  }
}
async function run() {
  const p = running.value
  if (!p) return
  starting.value = true
  try {
    const t = await api.post<Task>(`/playbooks/${p.id}/run`, { values, attachments: files.value }, 30000)
    tasks.upsert(t)
    running.value = null
    router.push(`/tasks/${t.id}`)
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  } finally {
    starting.value = false
  }
}

/* ---- create / edit ---- */
const editing = ref<Partial<Playbook> | null>(null)
const stepsText = ref('')
const detected = computed(() => [...new Set([...(editing.value?.prompt ?? '').matchAll(/\{\{\s*(\w+)\s*\}\}/g)].map((m) => m[1]))])
function openEditor(p?: Playbook) {
  editing.value = p ? { ...p } : { name: '', description: '', category: 'Custom', mode: 'task', prompt: '' }
  stepsText.value = (p?.steps ?? []).join('\n')
}
function duplicate(p: Playbook) {
  openEditor({ ...p, id: '', name: `${p.name} (copy)`, builtin: false })
}
async function save() {
  const e = editing.value
  if (!e) return
  const body = { name: e.name, description: e.description, category: e.category, mode: e.mode, prompt: e.prompt, steps: stepsText.value.split('\n').map((s) => s.trim()).filter(Boolean), variables: e.variables, icon: e.icon }
  try {
    if (e.id && !e.builtin) await api.put(`/playbooks/${e.id}`, body)
    else await api.post('/playbooks', body)
    editing.value = null
    await reload()
    ui.toast('Playbook saved', 'success')
  } catch (err) {
    ui.toast(err instanceof Error ? err.message : String(err), 'error')
  }
}
async function remove(p: Playbook) {
  if (!confirm(`Delete “${p.name}”?`)) return
  await api.del(`/playbooks/${p.id}`)
  playbooks.value = playbooks.value.filter((x) => x.id !== p.id)
}
</script>

<template>
  <div class="page">
    <PageHeader title="Playbooks" subtitle="Reusable recipes: fill in a few blanks and Nexora runs the whole task — research, decks, websites and more." :icon="BookMarked">
      <template #actions><button class="btn btn-primary" :disabled="!live" @click="openEditor()"><Plus />New playbook</button></template>
    </PageHeader>
    <div class="page-body page-pad">
      <NxEmpty v-if="!backend.online" :icon="BookMarked" title="Backend offline" body="Start the Python backend to browse and run playbooks." />
      <template v-else>
        <div class="row cats">
          <button v-for="c in categories" :key="c" class="chip" :class="{ active: category === c }" @click="category = c">{{ c }}</button>
        </div>
        <div class="grid">
          <article v-for="p in shown" :key="p.id" class="card pb">
            <div class="row" style="gap: 10px; align-items: flex-start">
              <span class="pb-ico"><component :is="icons[p.icon] ?? BookMarked" /></span>
              <div class="grow" style="min-width: 0">
                <div class="pb-name">{{ p.name }}</div>
                <div class="row faint meta"><component :is="modeIcon[p.mode]" class="mi" />{{ modeLabel[p.mode] }}<span>·</span>{{ p.category }}<template v-if="p.uses"><span>·</span>{{ p.uses }} run{{ p.uses === 1 ? '' : 's' }}</template></div>
              </div>
            </div>
            <p class="muted desc">{{ p.description }}</p>
            <div class="row" style="gap: 6px; flex-wrap: wrap">
              <span v-for="r in p.requires ?? []" :key="r" class="pill">Needs {{ r === 'google' ? 'Google' : 'GitHub' }}</span>
              <span v-if="!p.builtin" class="pill pill-accent">Yours</span>
              <span class="spacer" />
              <template v-if="!p.builtin">
                <button class="icon-btn icon-btn-sm" title="Edit" aria-label="Edit" @click="openEditor(p)"><Pencil /></button>
                <button class="icon-btn icon-btn-sm" title="Delete" aria-label="Delete" @click="remove(p)"><Trash2 /></button>
              </template>
              <button v-else class="btn btn-ghost btn-sm" @click="duplicate(p)">Duplicate</button>
              <button class="btn btn-primary btn-sm" @click="openRun(p)"><Play />Run</button>
            </div>
          </article>
        </div>
        <p v-if="!shown.length" class="faint">No playbooks in this category.</p>
      </template>
    </div>

    <NxDialog :open="!!running" :title="running?.name ?? ''" :width="560" @close="running = null">
      <template v-if="running">
        <p class="muted" style="margin: 0 0 14px; font-size: var(--text-sm)">{{ running.description }}</p>
        <label v-for="v in running.variables" :key="v.name" class="field">
          <span>{{ v.label }}<span v-if="v.required" class="req">*</span></span>
          <input v-model="values[v.name]" class="input" :placeholder="v.placeholder ?? v.default ?? ''" @keydown.enter="!missing.length && run()" />
        </label>
        <div class="field">
          <span>Attachments <span class="faint">(optional)</span></span>
          <div class="row" style="gap: 6px; flex-wrap: wrap">
            <span v-for="(f, i) in files" :key="f.id" class="chip active">{{ f.name }}<button class="x" :aria-label="`Remove ${f.name}`" @click="files.splice(i, 1)"><X /></button></span>
            <button class="btn btn-secondary btn-sm" :disabled="uploading" @click="fileInput?.click()"><LoaderCircle v-if="uploading" class="spin" /><Paperclip v-else />Add files</button>
            <input ref="fileInput" type="file" multiple hidden @change="addFiles" />
          </div>
        </div>
        <div class="section-label" style="margin: 14px 0 6px">Prompt Nexora will run</div>
        <div class="prompt-preview">{{ preview }}</div>
        <ol v-if="running.steps?.length" class="steps"><li v-for="s in running.steps" :key="s">{{ s }}</li></ol>
      </template>
      <template #footer>
        <span v-if="missing.length" class="faint" style="font-size: var(--text-xs); margin-right: auto">Fill in: {{ missing.map((m) => m.label).join(', ') }}</span>
        <button class="btn btn-ghost" @click="running = null">Cancel</button>
        <button class="btn btn-primary" :disabled="!!missing.length || starting || uploading" @click="run"><LoaderCircle v-if="starting" class="spin" /><Play v-else />Run playbook</button>
      </template>
    </NxDialog>

    <NxDialog :open="!!editing" :title="editing?.id && !editing?.builtin ? 'Edit playbook' : 'New playbook'" :width="600" @close="editing = null">
      <template v-if="editing">
        <label class="field"><span>Name</span><input v-model="editing.name" class="input" placeholder="Competitor teardown" /></label>
        <label class="field"><span>Description</span><input v-model="editing.description" class="input" placeholder="What it produces" /></label>
        <div class="row" style="gap: 10px">
          <label class="field grow"><span>Category</span><input v-model="editing.category" class="input" /></label>
          <label class="field grow">
            <span>Mode</span>
            <select v-model="editing.mode" class="select"><option value="task">Task</option><option value="research">Research</option><option value="wide">Wide research (parallel sub-agents)</option></select>
          </label>
        </div>
        <label class="field">
          <span>Prompt — use <code v-pre>{{variable}}</code> for blanks</span>
          <textarea v-model="editing.prompt" class="textarea" rows="5" :placeholder="editing.mode === 'wide' ? 'Wide research: {{companies}}\nFor each, find pricing and reviews…' : 'Write a one-page brief on {{topic}} for {{audience}}…'" />
        </label>
        <div v-if="detected.length" class="row" style="gap: 6px; flex-wrap: wrap; margin: -4px 0 10px"><span class="faint" style="font-size: var(--text-xs)">Blanks:</span><span v-for="d in detected" :key="d" class="pill">{{ d }}</span></div>
        <label class="field"><span>Steps <span class="faint">(optional, one per line)</span></span><textarea v-model="stepsText" class="textarea" rows="3" placeholder="Search for sources&#10;Build the comparison table&#10;Write the recommendation" /></label>
      </template>
      <template #footer>
        <button class="btn btn-ghost" @click="editing = null">Cancel</button>
        <button class="btn btn-primary" :disabled="!editing?.name || !editing?.prompt" @click="save">Save playbook</button>
      </template>
    </NxDialog>
  </div>
</template>

<style scoped>
.cats {
  gap: 6px;
  flex-wrap: wrap;
  margin-bottom: var(--sp-4);
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 12px;
}
.pb {
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.pb:hover {
  border-color: var(--border-strong);
}
.pb-ico {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  flex: none;
  border-radius: 10px;
  background: var(--accent-soft);
  color: var(--accent-text);
}
.pb-ico svg {
  width: 16px;
  height: 16px;
}
.pb-name {
  font-weight: 600;
}
.meta {
  gap: 5px;
  font-size: var(--text-xs);
  flex-wrap: wrap;
}
.mi {
  width: 12px;
  height: 12px;
}
.desc {
  margin: 0;
  font-size: 12.5px;
  flex: 1;
}
.field {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-bottom: 12px;
  font-size: var(--text-sm);
}
.field .input,
.field .select,
.field .textarea {
  width: 100%;
}
.req {
  color: var(--danger);
  margin-left: 2px;
}
.prompt-preview {
  white-space: pre-wrap;
  font-size: var(--text-sm);
  padding: 10px 12px;
  border-radius: var(--r-md);
  background: var(--bg-raised, var(--bg-subtle));
  border: 1px solid var(--border-subtle);
  overflow-wrap: anywhere;
}
.steps {
  margin: 8px 0 0;
  padding-left: 20px;
  font-size: var(--text-sm);
  color: var(--text-secondary);
}
.chip .x {
  display: inline-grid;
  place-items: center;
  margin-left: 4px;
}
.chip .x svg {
  width: 12px;
  height: 12px;
}
.spin {
  animation: spin 0.9s linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
