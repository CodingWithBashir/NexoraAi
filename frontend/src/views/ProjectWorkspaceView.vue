<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Files, Search, GitBranch, Play, Bug, ChevronRight, ChevronDown, X, Plus, Trash2, SplitSquareHorizontal,
  Sparkles, ArrowLeft, Check, Circle, TriangleAlert, Ellipsis, Send, PanelRight, PanelBottom, Server, Save, FilePlus, LoaderCircle, ExternalLink,
} from 'lucide-vue-next'
import FileIcon from '@/components/ui/FileIcon.vue'
import NxLogo from '@/components/ui/NxLogo.vue'
import NxStatus from '@/components/ui/NxStatus.vue'
import MarkdownView from '@/components/agent/MarkdownView.vue'
import { highlight } from '@/composables/markdown'
import { useUi } from '@/stores/ui'
import { useBackend } from '@/stores/backend'
import { useTasks } from '@/stores/tasks'
import { api } from '@/api/client'
import type { Task } from '@/types'

const route = useRoute()
const router = useRouter()
const ui = useUi()
const backend = useBackend()
const tasks = useTasks()
const name = computed(() => route.params.id as string)

interface Node { name: string; type: string; children?: Node[]; git?: 'M' | 'U' | 'D'; open?: boolean; path?: string }
const tree = ref<Node[]>([
  { name: 'src', type: 'folder', open: true, children: [
    { name: 'scraper.py', type: 'py', git: 'M' },
    { name: 'parser.py', type: 'py' },
    { name: 'utils.py', type: 'py' },
  ] },
  { name: 'tests', type: 'folder', open: true, children: [
    { name: 'test_scraper.py', type: 'py' },
    { name: 'test_pagination.py', type: 'py', git: 'U' },
  ] },
  { name: 'data', type: 'folder', open: false, children: [{ name: 'prices.csv', type: 'csv' }] },
  { name: 'main.py', type: 'py' },
  { name: 'requirements.txt', type: 'txt' },
  { name: 'README.md', type: 'md' },
])

const files: Record<string, string> = {
  'scraper.py': `import requests
from bs4 import BeautifulSoup
from .parser import parse_plans

BASE = "https://deskly.io"

def scrape_page(url: str) -> list[dict]:
    """Fetch a pricing page and return plan dicts."""
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    return parse_plans(soup)

def scrape_all(start: str) -> list[dict]:
    results, url = [], start
    while url:
        soup = BeautifulSoup(requests.get(url).text, "html.parser")
        results.extend(parse_plans(soup))
        # fix: follow rel="next" instead of counting pages
        nxt = soup.select_one('a[rel="next"]')
        url = BASE + nxt["href"] if nxt else None
    return results`,
  'main.py': `from src.scraper import scrape_all
import json

if __name__ == "__main__":
    plans = scrape_all("https://deskly.io/pricing?page=1")
    json.dump(plans, open("data/raw.json", "w"), indent=2)
    print(f"Scraped {len(plans)} items")`,
  'test_pagination.py': `from src.scraper import scrape_all

def test_follows_next_links(requests_mock):
    requests_mock.get("https://deskly.io/p1", text='<a rel="next" href="/p2">')
    requests_mock.get("https://deskly.io/p2", text="<div></div>")
    assert scrape_all("https://deskly.io/p1") == []`,
}
const openTabs = ref(['scraper.py', 'main.py'])
const active = ref('scraper.py')
const changedLines = new Set([17, 18, 19])
const panel = ref<'terminal' | 'output' | 'problems'>('terminal')
const panelOpen = ref(true)
const aiOpen = ref(window.innerWidth >= 1280)
const explorerOpen = ref(window.innerWidth >= 900)
const activity = ref<'files' | 'search' | 'git' | 'run'>('files')

function pickActivity(a: 'files' | 'search' | 'git' | 'run') {
  if (activity.value === a && explorerOpen.value) explorerOpen.value = false
  else {
    activity.value = a
    explorerOpen.value = true
  }
}
function open(n: Node) {
  if (n.type === 'folder') return (n.open = !n.open)
  if (live.value && n.path) return openPath(n.path)
  if (!openTabs.value.includes(n.name)) openTabs.value.push(n.name)
  active.value = n.name
}
function closeTab(t: string) {
  openTabs.value = openTabs.value.filter((x) => x !== t)
  if (active.value === t) active.value = openTabs.value[0] ?? ''
}
const term = ref([
  { t: 'cmd', s: 'pytest tests/ -q' },
  { t: 'ok', s: '....                                       [100%]' },
  { t: 'ok', s: '4 passed in 0.82s' },
  { t: 'cmd', s: 'python main.py' },
  { t: 'out', s: '[14:23:01] Starting scrape…' },
  { t: 'out', s: '[14:23:02] Fetching page 1… OK' },
  { t: 'out', s: '[14:23:04] Fetching page 2… OK' },
  { t: 'out', s: '[14:23:05] Fetching page 3… OK' },
  { t: 'ok', s: 'Scraped 48 items in 4.2s' },
])
const cmd = ref('')
function runCmd() {
  if (!cmd.value.trim()) return
  if (live.value) {
    const c = cmd.value.trim()
    cmd.value = ''
    if (c === 'clear') return (term.value = [])
    return execLive(c)
  }
  term.value.push({ t: 'cmd', s: cmd.value }, { t: 'out', s: cmd.value.startsWith('ls') ? 'data  main.py  README.md  requirements.txt  src  tests' : `sandbox: executed "${cmd.value}"` })
  cmd.value = ''
}
function apply() {
  ui.toast('Patch applied to src/scraper.py', 'success')
}
const diffLines = [
  '-    for page in range(1, 3):',
  '+    while url:',
  "+        nxt = soup.select_one('a[rel=\"next\"]')",
  '+        url = BASE + nxt["href"] if nxt else None',
]

/* ================================================================ Live project (backend) */
const live = ref(false)
const project = ref<{ id: string; name: string; lang: string; description: string } | null>(null)
const liveTree = ref<Node[]>([])
const flat = ref<{ path: string; dir: boolean; size: string | null }[]>([])
const contents = ref<Record<string, string>>({})
const saved = ref<Record<string, string>>({})
const loadingFile = ref(false)
const searchQ = ref('')
const extOf = (p: string) => (p.includes('.') ? p.split('.').pop()!.toLowerCase() : 'txt')
const langOf = (p: string) => ({ py: 'python', js: 'js', ts: 'js', mjs: 'js', vue: 'js', sh: 'bash' })[extOf(p)] ?? null

function buildTree(items: { path: string; dir: boolean }[]): Node[] {
  const root: Node[] = []
  const dirs = new Map<string, Node>()
  const prevOpen = new Set<string>()
  const walk = (ns: Node[]) => ns.forEach((n) => (n.open && n.path && prevOpen.add(n.path), n.children && walk(n.children)))
  walk(liveTree.value)
  for (const it of [...items].sort((a, b) => Number(b.dir) - Number(a.dir) || a.path.localeCompare(b.path))) {
    const parts = it.path.split('/')
    const parent = parts.length > 1 ? dirs.get(parts.slice(0, -1).join('/')) : undefined
    const node: Node = { name: parts[parts.length - 1], type: it.dir ? 'folder' : extOf(it.path), path: it.path }
    if (it.dir) {
      node.children = []
      node.open = prevOpen.has(it.path) || parts.length === 1
      dirs.set(it.path, node)
    }
    ;(parent?.children ?? root).push(node)
  }
  return root
}
async function loadTree() {
  flat.value = await api.get('/projects/' + encodeURIComponent(name.value) + '/tree')
  liveTree.value = buildTree(flat.value)
}
async function openPath(path: string) {
  if (!openTabs.value.includes(path)) openTabs.value.push(path)
  active.value = path
  if (contents.value[path] !== undefined) return
  loadingFile.value = true
  try {
    const r = await api.get<{ content: string }>(`/projects/${encodeURIComponent(name.value)}/files/${path.split('/').map(encodeURIComponent).join('/')}`)
    contents.value[path] = r.content
    saved.value[path] = r.content
  } catch (e) {
    closeTab(path)
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  } finally {
    loadingFile.value = false
  }
}
const dirty = (p: string) => live.value && contents.value[p] !== undefined && contents.value[p] !== saved.value[p]
async function save(path = active.value) {
  if (!live.value || !path || !dirty(path)) return
  try {
    await api.put(`/projects/${encodeURIComponent(name.value)}/files/${path.split('/').map(encodeURIComponent).join('/')}`, { content: contents.value[path] })
    saved.value[path] = contents.value[path]
    ui.toast(`Saved ${path}`, 'success')
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  }
}
async function newFile() {
  const p = prompt('New file path (e.g. src/utils.py)')?.trim().replace(/^\/+/, '')
  if (!p) return
  await api.put(`/projects/${encodeURIComponent(name.value)}/files/${p.split('/').map(encodeURIComponent).join('/')}`, { content: '' })
  await loadTree()
  await openPath(p)
}
async function removePath(path: string) {
  if (!confirm(`Delete ${path}?`)) return
  await api.del(`/projects/${encodeURIComponent(name.value)}/files/${path.split('/').map(encodeURIComponent).join('/')}`)
  for (const t of openTabs.value.filter((t) => t === path || t.startsWith(path + '/'))) closeTab(t)
  await loadTree()
}
const searchHits = computed(() => {
  const q = searchQ.value.trim().toLowerCase()
  if (!q) return []
  const byName = flat.value.filter((f) => !f.dir && f.path.toLowerCase().includes(q)).map((f) => ({ path: f.path, line: 0, text: '' }))
  const inOpen = Object.entries(contents.value).flatMap(([path, c]) =>
    c.split('\n').flatMap((text, i) => (text.toLowerCase().includes(q) ? [{ path, line: i + 1, text: text.trim().slice(0, 80) }] : [])),
  )
  return [...byName, ...inOpen].slice(0, 60)
})

/* Editor: textarea over highlighted code (same metrics) so it stays editable and coloured. */
const ta = ref<HTMLTextAreaElement>()
const hl = ref<HTMLElement>()
const gut = ref<HTMLElement>()
const cursor = ref({ line: 1, col: 1 })
function syncScroll() {
  if (ta.value && hl.value) {
    hl.value.scrollTop = ta.value.scrollTop
    hl.value.scrollLeft = ta.value.scrollLeft
  }
  if (ta.value && gut.value) gut.value.scrollTop = ta.value.scrollTop
}
function trackCursor() {
  const el = ta.value
  if (!el) return
  const before = el.value.slice(0, el.selectionStart)
  const lines = before.split('\n')
  cursor.value = { line: lines.length, col: lines[lines.length - 1].length + 1 }
}
function onEditorKey(e: KeyboardEvent) {
  if (e.key === 'Tab') {
    e.preventDefault()
    const el = e.target as HTMLTextAreaElement
    const { selectionStart: a, selectionEnd: b } = el
    contents.value[active.value] = el.value.slice(0, a) + '    ' + el.value.slice(b)
    nextTick(() => el.setSelectionRange(a + 4, a + 4))
  }
}
function onGlobalKey(e: KeyboardEvent) {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 's') {
    e.preventDefault()
    save()
  }
}

/* Terminal */
const running = ref(false)
async function execLive(command: string) {
  term.value.push({ t: 'cmd', s: command })
  running.value = true
  try {
    const r = await api.post<{ code: number; output: string }>(`/projects/${encodeURIComponent(name.value)}/exec`, { command }, 120000)
    for (const line of (r.output || '').replace(/\n$/, '').split('\n')) if (line || r.output) term.value.push({ t: r.code === 0 ? 'out' : 'err', s: line })
    term.value.push({ t: r.code === 0 ? 'ok' : 'err', s: r.code === 0 ? '' : `exit ${r.code}` })
    if (/^(touch|mkdir|rm|mv|cp|git|pip|npm|echo .*>|python|node)/.test(command)) loadTree()
  } catch (e) {
    term.value.push({ t: 'err', s: e instanceof Error ? e.message : String(e) })
  } finally {
    running.value = false
    nextTick(() => termEl.value?.scrollTo({ top: termEl.value.scrollHeight }))
  }
}
const termEl = ref<HTMLElement>()
async function runActive() {
  const p = active.value
  if (!p) return
  if (live.value) {
    await save(p)
    panelOpen.value = true
    panel.value = 'terminal'
    const x = extOf(p)
    const cmd = x === 'py' ? `python3 ${p}` : x === 'js' || x === 'mjs' ? `node ${p}` : x === 'sh' ? `sh ${p}` : x === 'ts' ? `npx --yes tsx ${p}` : ''
    if (!cmd) return ui.toast(`Don't know how to run .${x} files`, 'info')
    return execLive(cmd)
  }
  ui.toast('Run is available with the backend', 'info')
}

/* AI pair-programmer: each request is an agent task on a copy of the project; review the diff, then apply. */
interface Change { path: string; status: 'A' | 'M'; binary: boolean; diff: string; added: number; removed: number }
const aiPrompt = ref('')
const aiTaskIds = ref<string[]>(JSON.parse(localStorage.getItem(`nexora.project.${name.value}.tasks`) ?? '[]'))
const aiTasks = computed(() => aiTaskIds.value.map((id) => tasks.byId(id)).filter((t): t is Task => !!t))
const changes = ref<Record<string, Change[] | 'loading'>>({})
const applied = ref<Record<string, boolean>>({})
watch(aiTaskIds, (v) => localStorage.setItem(`nexora.project.${name.value}.tasks`, JSON.stringify(v.slice(-20))), { deep: true })
async function askAgent() {
  const text = aiPrompt.value.trim()
  if (!text) return
  if (!live.value) return ui.toast('The assistant works on real projects when the backend is running', 'info')
  for (const p of openTabs.value) await save(p)
  try {
    const t = await api.post<Task>(`/projects/${encodeURIComponent(name.value)}/agent`, { prompt: text })
    tasks.upsert(t)
    aiTaskIds.value.push(t.id)
    aiPrompt.value = ''
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  }
}
async function loadChanges(tid: string) {
  changes.value[tid] = 'loading'
  try {
    changes.value[tid] = (await api.get<{ changes: Change[] }>(`/projects/${encodeURIComponent(name.value)}/changes/${tid}`)).changes
  } catch {
    changes.value[tid] = []
  }
}
watch(
  () => aiTasks.value.map((t) => `${t.id}:${t.status}`).join(','),
  () => {
    for (const t of aiTasks.value) if (t.status === 'completed' && changes.value[t.id] === undefined) loadChanges(t.id)
  },
  { immediate: true },
)
async function applyTask(tid: string) {
  const r = await api.post<{ applied: string[] }>(`/projects/${encodeURIComponent(name.value)}/apply/${tid}`, {})
  applied.value[tid] = true
  for (const p of r.applied) {
    delete contents.value[p]
    delete saved.value[p]
    if (openTabs.value.includes(p) && active.value === p) openPath(p)
  }
  await loadTree()
  ui.toast(`Applied ${r.applied.length} file${r.applied.length === 1 ? '' : 's'}`, 'success')
}
function rejectTask(tid: string) {
  applied.value[tid] = false
  changes.value[tid] = []
  ui.toast('Changes discarded', 'info')
}

const shownTree = computed(() => (live.value ? liveTree.value : tree.value))
const code = computed(() => (live.value ? (contents.value[active.value] ?? '') : (files[active.value] ?? `# ${active.value}\n`)))
const crumbs = computed(() => (live.value ? active.value.split('/').slice(0, -1) : ['src']))
const tabName = (t: string) => t.split('/').pop() ?? t

onMounted(async () => {
  window.addEventListener('keydown', onGlobalKey)
  if (!backend.checked) await backend.connect()
  if (!backend.online) return
  try {
    const list = await api.get<{ id: string; name: string; lang: string; description: string }[]>('/projects')
    project.value = list.find((p) => p.id === name.value) ?? null
    if (!project.value) return
    live.value = true
    openTabs.value = []
    active.value = ''
    term.value = []
    await loadTree()
    const first = flat.value.find((f) => /^(main\.py|src\/index\.ts|README\.md)$/.test(f.path)) ?? flat.value.find((f) => !f.dir)
    if (first) await openPath(first.path)
  } catch {
    /* demo */
  }
})
onBeforeUnmount(() => window.removeEventListener('keydown', onGlobalKey))
</script>

<template>
  <div class="ide">
    <!-- Activity bar -->
    <nav class="actbar" aria-label="Workspace">
      <button class="icon-btn" title="Back to projects" aria-label="Back to projects" @click="router.push('/projects')"><ArrowLeft /></button>
      <span class="ab-sep" />
      <button class="icon-btn" :class="{ active: activity === 'files' && explorerOpen }" title="Explorer" aria-label="Explorer" @click="pickActivity('files')"><Files /></button>
      <button class="icon-btn" :class="{ active: activity === 'search' }" title="Search" aria-label="Search" @click="pickActivity('search')"><Search /></button>
      <button class="icon-btn" :class="{ active: activity === 'git' }" title="Source control" aria-label="Source control" @click="pickActivity('git')"><GitBranch /><span v-if="!live" class="ab-badge">2</span><span v-else-if="openTabs.filter(dirty).length" class="ab-badge">{{ openTabs.filter(dirty).length }}</span></button>
      <button class="icon-btn" :class="{ active: activity === 'run' }" title="Run & debug" aria-label="Run and debug" @click="pickActivity('run')"><Bug /></button>
      <span class="spacer" />
      <button class="icon-btn" :class="{ active: aiOpen }" title="Nexora assistant" aria-label="Toggle assistant" @click="aiOpen = !aiOpen"><Sparkles /></button>
    </nav>

    <!-- Explorer -->
    <aside v-if="explorerOpen" class="explorer">
      <div class="ex-head section-label">
        {{ activity === 'files' ? 'Explorer' : activity === 'search' ? 'Search' : activity === 'git' ? 'Source control' : 'Run' }}
        <span class="spacer" />
        <button v-if="live && activity === 'files'" class="icon-btn icon-btn-sm" title="New file" aria-label="New file" @click="newFile"><FilePlus /></button>
        <button v-else class="icon-btn icon-btn-sm" aria-label="More"><Ellipsis /></button>
      </div>
      <template v-if="activity === 'files'">
        <div class="ex-root"><ChevronDown class="cv" /><span class="mono">{{ name }}</span></div>
        <ul class="tree">
          <template v-for="n in shownTree" :key="n.path ?? n.name">
            <li>
              <button class="tn" :class="{ on: active === (n.path ?? n.name) }" @click="open(n)" @keydown.delete="live && n.path && removePath(n.path)">
                <component :is="n.open ? ChevronDown : ChevronRight" v-if="n.type === 'folder'" class="cv" /><span v-else class="cv" />
                <FileIcon :type="n.type" :size="14" />
                <span class="truncate grow" :class="n.git && `git-${n.git}`">{{ n.name }}</span>
                <span v-if="n.children?.some((c) => c.git)" class="gdot" />
              </button>
              <ul v-if="n.open && n.children" class="tree">
                <li v-for="c in n.children" :key="c.path ?? c.name">
                  <button class="tn child" :class="{ on: active === (c.path ?? c.name) }" @click="open(c)" @keydown.delete="live && c.path && removePath(c.path)">
                    <component :is="c.open ? ChevronDown : ChevronRight" v-if="c.type === 'folder'" class="cv" /><span v-else class="cv" /><FileIcon :type="c.type" :size="14" />
                    <span class="truncate grow" :class="c.git && `git-${c.git}`">{{ c.name }}</span>
                    <span v-if="c.git" class="gl" :class="`git-${c.git}`">{{ c.git }}</span>
                    <span v-if="live && c.path" class="tn-del" role="button" :aria-label="`Delete ${c.name}`" @click.stop="removePath(c.path)"><Trash2 /></span>
                  </button>
                  <ul v-if="c.open && c.children?.length" class="tree">
                    <li v-for="g in c.children" :key="g.path ?? g.name">
                      <button class="tn child deep" :class="{ on: active === g.path }" @click="open(g)"><span class="cv" /><FileIcon :type="g.type" :size="14" /><span class="truncate grow">{{ g.name }}</span><span v-if="live && g.path" class="tn-del" role="button" :aria-label="`Delete ${g.name}`" @click.stop="removePath(g.path)"><Trash2 /></span></button>
                    </li>
                  </ul>
                </li>
              </ul>
            </li>
          </template>
        </ul>
      </template>
      <div v-else-if="activity === 'search'" class="ex-pad">
        <div class="input-wrap"><Search /><input v-model="searchQ" class="input" placeholder="Search in project" /></div>
        <p v-if="!searchHits.length" class="faint" style="margin-top: 10px; font-size: 12px">{{ live ? `Searches file names, and the contents of open files. ${flat.filter((f) => !f.dir).length} files.` : 'Type to search 14 files.' }}</p>
        <button v-for="(h, i) in searchHits" :key="i" class="tn hit" @click="openPath(h.path)"><FileIcon :type="extOf(h.path)" :size="13" /><span class="grow truncate">{{ h.path }}<template v-if="h.line">:{{ h.line }} <span class="faint">{{ h.text }}</span></template></span></button>
      </div>
      <div v-else-if="activity === 'git' && live" class="ex-pad">
        <div class="section-label" style="margin-bottom: 6px">Unsaved · {{ openTabs.filter(dirty).length }}</div>
        <div v-for="t in openTabs.filter(dirty)" :key="t" class="tn"><FileIcon :type="extOf(t)" :size="14" /><span class="grow git-M truncate">{{ t }}</span><span class="gl git-M">M</span></div>
        <button class="btn btn-primary btn-sm" style="width: 100%; margin: 8px 0 12px" :disabled="!openTabs.filter(dirty).length" @click="openTabs.filter(dirty).forEach((t) => save(t))"><Save />Save all</button>
        <p class="faint" style="font-size: 12px; line-height: 1.5">For Git, run <code>git init</code>, <code>git status</code> or <code>git commit</code> in the terminal below.</p>
      </div>
      <div v-else-if="activity === 'git'" class="ex-pad">
        <textarea class="textarea" rows="2" placeholder="Commit message" />
        <button class="btn btn-primary btn-sm" style="width: 100%; margin: 8px 0 12px"><Check />Commit to main</button>
        <div class="section-label" style="margin-bottom: 6px">Changes · 2</div>
        <div class="tn"><FileIcon type="py" :size="14" /><span class="grow git-M">scraper.py</span><span class="gl git-M">M</span></div>
        <div class="tn"><FileIcon type="py" :size="14" /><span class="grow git-U">test_pagination.py</span><span class="gl git-U">U</span></div>
      </div>
      <div v-else class="ex-pad"><button class="btn btn-primary btn-sm" style="width: 100%" :disabled="!active" @click="runActive"><Play />Run {{ active ? tabName(active) : 'file' }}</button></div>
    </aside>

    <!-- Editor + panel -->
    <section class="center">
      <div class="etabs">
        <button v-for="t in openTabs" :key="t" class="etab" :class="{ on: active === t }" :title="t" @click="active = t">
          <FileIcon :type="extOf(t)" :size="13" /><span>{{ tabName(t) }}</span>
          <span class="ex" role="button" aria-label="Close tab" @click.stop="closeTab(t)"><Circle v-if="(live ? dirty(t) : t === 'scraper.py') && active !== t" class="mod" /><X v-else /></span>
        </button>
        <span class="spacer" />
        <button v-if="live" class="icon-btn icon-btn-sm" title="Save (Ctrl+S)" aria-label="Save file" :disabled="!dirty(active)" @click="save()"><Save /></button>
        <button class="icon-btn icon-btn-sm" title="Run" aria-label="Run file" :disabled="running" @click="runActive"><LoaderCircle v-if="running" class="spin" /><Play v-else /></button>
        <button class="icon-btn icon-btn-sm" title="Split editor" aria-label="Split editor"><SplitSquareHorizontal /></button>
        <button class="icon-btn icon-btn-sm" :class="{ active: panelOpen }" title="Toggle panel" aria-label="Toggle panel" @click="panelOpen = !panelOpen"><PanelBottom /></button>
        <button v-if="!aiOpen" class="icon-btn icon-btn-sm" title="Assistant" aria-label="Show assistant" @click="aiOpen = true"><PanelRight /></button>
      </div>
      <div class="crumb faint mono">{{ name }} <template v-for="c in crumbs" :key="c"><ChevronRight /> {{ c }} </template><ChevronRight /> <span class="secondary">{{ tabName(active) }}</span><span v-if="dirty(active)" class="faint"> · unsaved</span></div>
      <div v-if="live && !active" class="editor empty-ed faint">Open a file from the explorer, or create one with <FilePlus class="inl" />.</div>
      <div v-else-if="live" class="editor live-ed">
        <div ref="gut" class="gutter" aria-hidden="true"><span v-for="i in code.split('\n').length" :key="i">{{ i }}</span></div>
        <div class="ed-stack">
          <pre ref="hl" class="ed-hl" aria-hidden="true"><code><span v-for="(line, i) in code.split('\n')" :key="i" class="ln-l"><span v-if="langOf(active)" v-html="highlight(line, langOf(active)!) || ' '" /><template v-else>{{ line || ' ' }}</template></span></code></pre>
          <textarea
            ref="ta"
            v-model="contents[active]"
            class="ed-ta"
            spellcheck="false"
            autocapitalize="off"
            :aria-label="`Editing ${active}`"
            :disabled="loadingFile"
            @scroll="syncScroll"
            @keyup="trackCursor"
            @click="trackCursor"
            @keydown="onEditorKey"
          />
        </div>
      </div>
      <div v-else class="editor">
        <pre><code><span v-for="(line, i) in code.split('\n')" :key="i" class="ln" :class="{ chg: active === 'scraper.py' && changedLines.has(i + 1) }"><span class="no">{{ i + 1 }}</span><span class="src" v-html="highlight(line, 'python') || ' '" /></span></code></pre>
      </div>

      <div v-if="panelOpen" class="panel">
        <div class="ptabs">
          <button :class="{ on: panel === 'terminal' }" @click="panel = 'terminal'">Terminal</button>
          <button :class="{ on: panel === 'output' }" @click="panel = 'output'">Output</button>
          <button :class="{ on: panel === 'problems' }" @click="panel = 'problems'">Problems <span v-if="!live" class="pcount">1</span></button>
          <span class="spacer" />
          <span class="faint sb-name mono hide-sm">{{ live ? `sh · ~/${name}` : 'bash · sandbox-7f3a' }}</span>
          <button class="icon-btn icon-btn-sm" aria-label="New terminal"><Plus /></button>
          <button class="icon-btn icon-btn-sm" aria-label="Clear" @click="term = []"><Trash2 /></button>
          <button class="icon-btn icon-btn-sm" aria-label="Close panel" @click="panelOpen = false"><X /></button>
        </div>
        <div v-if="panel === 'terminal'" ref="termEl" class="term">
          <div v-if="live && !term.length" class="tl out faint">Commands run in this project's sandbox folder. Try: python3 main.py · ls · pip install requests</div>
          <div v-for="(l, i) in term" :key="i" :class="['tl', l.t]"><template v-if="l.t === 'cmd'"><span class="prompt">(venv) ~/{{ name }} $</span> {{ l.s }}</template><template v-else>{{ l.s }}</template></div>
          <form class="tl cmd input-line" @submit.prevent="runCmd"><span class="prompt">(venv) ~/{{ name }} $</span><LoaderCircle v-if="running" class="spin" /><input v-else v-model="cmd" aria-label="Terminal input" spellcheck="false" /></form>
        </div>
        <div v-else-if="panel === 'output' && live" class="term"><div class="tl out">[project] {{ project?.name }} · {{ project?.lang }} · {{ flat.filter((f) => !f.dir).length }} files</div><div class="tl out">[sandbox] {{ backend.health?.provider ?? '' }} backend · commands time out after 60 s</div></div>
        <div v-else-if="panel === 'output'" class="term"><div class="tl out">[sandbox] python 3.11.9 · 2 vCPU · 4 GB · network: allowlist</div><div class="tl out">[lsp] pyright ready (14 files)</div></div>
        <div v-else-if="live" class="term problems"><div class="tl out faint">No linter is configured. Run one in the terminal, e.g. <code>python3 -m pyflakes .</code></div></div>
        <div v-else class="term problems"><div class="prob"><TriangleAlert class="w" /><span>Import "bs4" could not be resolved from source</span><span class="faint">parser.py:2</span></div></div>
      </div>

      <footer class="status mono">
        <span class="row"><GitBranch />main{{ live ? (openTabs.some(dirty) ? '*' : '') : '*' }}</span>
        <span class="row"><Server /><span class="dot" :class="live || !backend.online ? 'dot-live' : ''" />{{ live ? 'Sandbox ready' : backend.online ? 'Demo project' : 'Sandbox running' }}</span>
        <span class="spacer" />
        <span class="hide-sm">{{ live ? `Ln ${cursor.line}, Col ${cursor.col}` : 'Ln 18, Col 9' }}</span>
        <span class="hide-sm">UTF-8</span>
        <span>{{ live ? (project?.lang ?? '') : 'Python 3.11' }}</span>
      </footer>
    </section>

    <!-- AI assistant -->
    <aside v-if="aiOpen" class="ai">
      <header class="ai-head"><NxLogo :size="16" /><span class="card-title">Nexora</span><span class="spacer" /><button class="icon-btn icon-btn-sm" aria-label="Close assistant" @click="aiOpen = false"><X /></button></header>
      <div v-if="live" class="ai-body">
        <p v-if="!aiTasks.length" class="faint ai-hint">Ask for a change, e.g. “add a --verbose flag and a test”. Nexora works on a copy of the project, runs it, and shows you the diff to apply.</p>
        <template v-for="t in aiTasks" :key="t.id">
          <div class="ai-user">{{ t.prompt.split('\n\n').slice(1).join('\n\n') || t.prompt }}</div>
          <div class="ai-msg">
            <div class="row" style="gap: 6px; margin-bottom: 6px"><NxStatus :status="t.status" variant="pill" /><RouterLink :to="`/tasks/${t.id}`" class="faint mono" style="font-size: 11px">{{ t.id }} <ExternalLink class="inl" /></RouterLink></div>
            <p v-if="t.status !== 'completed' && t.status !== 'failed'" class="muted">{{ t.events[t.events.length - 1]?.label ?? 'Planning' }} {{ t.events[t.events.length - 1]?.detail ?? '' }}</p>
            <p v-else-if="t.status === 'failed'" style="color: var(--danger)">{{ t.error?.message }}</p>
            <template v-else>
              <MarkdownView class="ai-md" :source="t.result?.summary ?? ''" />
              <div v-if="changes[t.id] === 'loading'" class="faint"><LoaderCircle class="spin inl" /> Comparing files…</div>
              <template v-else-if="Array.isArray(changes[t.id]) && (changes[t.id] as Change[]).length">
                <div v-for="c in (changes[t.id] as Change[])" :key="c.path" class="diff card">
                  <div class="row diff-head"><FileIcon :type="extOf(c.path)" :size="13" /><span class="mono grow truncate">{{ c.path }}</span><span class="faint">{{ c.status === 'A' ? 'new' : '' }}</span><span class="add">+{{ c.added }}</span><span class="del">−{{ c.removed }}</span></div>
                  <div v-if="!c.binary" class="mono diff-body">
                    <div v-for="(l, i) in c.diff.split('\n').slice(2, 80)" :key="i" :class="l.startsWith('-') ? 'd-del' : l.startsWith('+') ? 'd-add' : l.startsWith('@@') ? 'd-hunk' : 'd-ctx'">{{ l || ' ' }}</div>
                  </div>
                </div>
                <div v-if="applied[t.id] === undefined" class="row" style="margin-top: 10px">
                  <button class="btn btn-primary btn-sm" @click="applyTask(t.id)"><Check />Apply {{ (changes[t.id] as Change[]).length }} file{{ (changes[t.id] as Change[]).length === 1 ? '' : 's' }}</button>
                  <button class="btn btn-secondary btn-sm" @click="rejectTask(t.id)">Reject</button>
                </div>
                <div v-else class="faint" style="margin-top: 6px">{{ applied[t.id] ? 'Applied to the project.' : 'Rejected.' }}</div>
              </template>
              <div v-else-if="Array.isArray(changes[t.id])" class="faint">{{ applied[t.id] ? 'Applied to the project.' : 'No file changes.' }}</div>
            </template>
          </div>
        </template>
      </div>
      <div v-else class="ai-body">
        <div class="ai-user">Pagination stops after page 2. Can you fix it and add a test?</div>
        <div class="ai-msg">
          <p>Found it — <code>scrape_all</code> counted pages instead of following the <code>rel="next"</code> link, so it stopped when the page count was stale.</p>
          <div class="diff card">
            <div class="row diff-head"><FileIcon type="py" :size="13" /><span class="mono grow">src/scraper.py</span><span class="add">+12</span><span class="del">−3</span></div>
            <div class="mono diff-body">
              <div v-for="(l, i) in diffLines" :key="i" :class="l.startsWith('-') ? 'd-del' : 'd-add'">{{ l }}</div>
            </div>
          </div>
          <p>I also added <code>tests/test_pagination.py</code>. All 4 tests pass.</p>
          <div class="row" style="margin-top: 10px">
            <button class="btn btn-primary btn-sm" @click="apply"><Check />Apply</button>
            <button class="btn btn-secondary btn-sm">Reject</button>
          </div>
        </div>
      </div>
      <form class="ai-input" @submit.prevent="askAgent">
        <input v-model="aiPrompt" class="input" placeholder="Ask Nexora to change this project…" />
        <button class="btn btn-primary btn-icon" aria-label="Send" :disabled="!aiPrompt.trim()"><Send /></button>
      </form>
    </aside>
  </div>
</template>

<style scoped>
.spin {
  animation: spin 0.9s linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
.inl {
  width: 12px;
  height: 12px;
  vertical-align: -2px;
}
.tn.deep {
  padding-left: 40px;
}
.tn-del {
  display: none;
  color: var(--text-faint);
}
.tn-del svg {
  width: 12px;
  height: 12px;
}
.tn:hover .tn-del {
  display: inline-flex;
}
.tn-del:hover {
  color: var(--danger);
}
.tn.hit {
  width: 100%;
  margin-top: 4px;
  font-size: 12px;
}
.empty-ed {
  display: grid;
  place-items: center;
  font-size: var(--text-sm);
}
.live-ed {
  display: flex;
  overflow: hidden;
  padding: 0;
}
.live-ed .gutter {
  flex: none;
  width: 48px;
  padding: 12px 12px 12px 0;
  text-align: right;
  color: var(--text-faint);
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 20px;
  overflow: hidden;
  user-select: none;
  display: flex;
  flex-direction: column;
}
.ed-stack {
  position: relative;
  flex: 1;
  min-width: 0;
}
.live-ed .ed-hl,
.live-ed .ed-ta {
  position: absolute;
  inset: 0;
  margin: 0;
  padding: 12px 16px 12px 4px;
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 20px;
  tab-size: 4;
  white-space: pre;
  overflow: auto;
  border: 0;
}
.live-ed .ed-hl {
  pointer-events: none;
  color: var(--text);
  overflow: hidden;
}
.ln-l {
  display: block;
  min-height: 20px;
}
.ed-ta {
  background: transparent;
  color: transparent;
  caret-color: var(--text);
  resize: none;
  outline: none;
}
.ed-ta::selection {
  background: color-mix(in srgb, var(--accent) 35%, transparent);
  color: transparent;
}
.ai-hint {
  font-size: var(--text-sm);
  line-height: 1.5;
}
.ai-md {
  font-size: 13px;
}
.d-hunk {
  color: var(--info);
}
.d-ctx {
  color: var(--text-faint);
}
.term .err {
  color: var(--danger);
}
.ide {
  display: flex;
  height: 100%;
  min-height: 0;
  background: var(--bg-canvas);
}
.actbar {
  width: 44px;
  flex: none;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 8px 0;
  background: var(--bg);
  border-right: 1px solid var(--border);
}
.ab-sep {
  width: 20px;
  height: 1px;
  background: var(--border);
  margin: 4px 0;
}
.ab-badge {
  position: absolute;
  bottom: 2px;
  right: 1px;
  font-size: 9px;
  min-width: 14px;
  height: 14px;
  border-radius: 7px;
  background: var(--accent);
  color: #fff;
  display: grid;
  place-items: center;
}
.explorer {
  width: 240px;
  flex: none;
  border-right: 1px solid var(--border);
  background: var(--bg);
  overflow-y: auto;
}
.ex-head {
  display: flex;
  align-items: center;
  height: 36px;
  padding: 0 6px 0 14px;
}
.ex-root {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  font-weight: 600;
  font-size: 12px;
}
.ex-pad {
  padding: 4px 12px;
}
.tree {
  list-style: none;
}
.tn {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  height: 24px;
  padding: 0 10px 0 8px;
  font-size: 12.5px;
  color: var(--text-secondary);
  text-align: left;
}
.tn.child {
  padding-left: 22px;
}
.tn:hover {
  background: var(--bg-hover);
}
.tn.on {
  background: var(--accent-soft);
  color: var(--text);
}
.cv {
  width: 14px;
  height: 14px;
  flex: none;
  color: var(--text-faint);
}
.git-M { color: var(--warning); }
.git-U { color: var(--success); }
.git-D { color: var(--danger); }
.gl {
  font-size: 11px;
  font-weight: 600;
  font-family: var(--font-mono);
}
.gdot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--warning);
  opacity: 0.8;
}
.center {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.etabs {
  display: flex;
  align-items: center;
  gap: 2px;
  height: 36px;
  padding-right: 6px;
  background: var(--bg);
  border-bottom: 1px solid var(--border);
  flex: none;
  overflow-x: auto;
  scrollbar-width: none;
}
.etab {
  display: flex;
  align-items: center;
  gap: 6px;
  height: 100%;
  padding: 0 6px 0 12px;
  font-size: 12.5px;
  color: var(--text-muted);
  border-right: 1px solid var(--border-subtle);
  position: relative;
  white-space: nowrap;
}
.etab.on {
  background: var(--bg-canvas);
  color: var(--text);
}
.etab.on::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: var(--accent);
}
.ex {
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  border-radius: 4px;
}
.ex:hover {
  background: var(--bg-active);
}
.ex svg {
  width: 12px;
  height: 12px;
}
.ex .mod {
  width: 8px;
  height: 8px;
  fill: currentColor;
}
.crumb {
  display: flex;
  align-items: center;
  gap: 4px;
  height: 24px;
  padding: 0 14px;
  font-size: 11.5px;
  flex: none;
}
.crumb svg {
  width: 11px;
  height: 11px;
}
.editor {
  flex: 1;
  overflow: auto;
  min-height: 0;
}
.editor pre {
  margin: 0;
  padding: 4px 0 20px;
  font-size: 13px;
  line-height: 1.65;
}
.ln {
  display: block;
  padding-right: 20px;
  border-left: 2px solid transparent;
}
.ln.chg {
  background: color-mix(in srgb, var(--success) 9%, transparent);
  border-left-color: var(--success);
}
.no {
  display: inline-block;
  width: 48px;
  padding-right: 18px;
  text-align: right;
  color: var(--text-faint);
  user-select: none;
}
.src :deep(.tk-k) { color: var(--code-keyword); }
.src :deep(.tk-s) { color: var(--code-string); }
.src :deep(.tk-c) { color: var(--code-comment); font-style: italic; }
.src :deep(.tk-f) { color: var(--code-fn); }
.src :deep(.tk-n) { color: var(--code-number); }
.ed-hl :deep(.tk-k) { color: var(--code-keyword); }
.ed-hl :deep(.tk-s) { color: var(--code-string); }
.ed-hl :deep(.tk-c) { color: var(--code-comment); font-style: italic; }
.ed-hl :deep(.tk-f) { color: var(--code-fn); }
.ed-hl :deep(.tk-n) { color: var(--code-number); }
.panel {
  height: 36%;
  min-height: 150px;
  display: flex;
  flex-direction: column;
  border-top: 1px solid var(--border);
  flex: none;
}
.ptabs {
  display: flex;
  align-items: center;
  gap: 2px;
  height: 34px;
  padding: 0 6px 0 8px;
  flex: none;
}
.ptabs > button:not(.icon-btn) {
  height: 100%;
  padding: 0 10px;
  font-size: 11.5px;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-muted);
  border-bottom: 1px solid transparent;
}
.ptabs > button.on {
  color: var(--text);
  border-bottom-color: var(--accent);
}
.pcount {
  display: inline-grid;
  place-items: center;
  min-width: 16px;
  height: 16px;
  border-radius: 8px;
  background: var(--bg-active);
  font-size: 10px;
}
.sb-name {
  font-size: 11px;
  margin-right: 6px;
}
.term {
  flex: 1;
  overflow: auto;
  padding: 6px 14px 10px;
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.65;
  color: var(--text-secondary);
  background: var(--bg-inset);
}
.tl.cmd {
  color: var(--text);
}
.tl.ok {
  color: var(--success);
}
.prompt {
  color: var(--accent-text);
  margin-right: 6px;
}
.input-line {
  display: flex;
}
.input-line input {
  flex: 1;
  background: none;
  border: 0;
  outline: none;
  font: inherit;
  color: var(--text);
}
.prob {
  display: flex;
  align-items: center;
  gap: 8px;
}
.prob .w {
  width: 14px;
  height: 14px;
  color: var(--warning);
}
.status {
  display: flex;
  align-items: center;
  gap: 16px;
  height: 24px;
  padding: 0 12px;
  font-size: 11px;
  color: var(--text-muted);
  background: var(--bg);
  border-top: 1px solid var(--border);
  flex: none;
}
.status svg {
  width: 12px;
  height: 12px;
}
.status .row {
  gap: 5px;
}
.ai {
  width: 320px;
  flex: none;
  display: flex;
  flex-direction: column;
  border-left: 1px solid var(--border);
  background: var(--bg);
}
.ai-head {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 6px 0 12px;
  border-bottom: 1px solid var(--border);
}
.ai-body {
  flex: 1;
  overflow-y: auto;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  font-size: 13px;
}
.ai-user {
  align-self: flex-end;
  background: var(--bg-raised);
  border: 1px solid var(--border-subtle);
  border-radius: 12px 12px 4px 12px;
  padding: 8px 12px;
  max-width: 90%;
}
.ai-msg p + p,
.ai-msg .diff + p {
  margin-top: 8px;
}
.ai-msg code {
  font-size: 11.5px;
  padding: 1px 4px;
  border-radius: 4px;
  background: var(--bg-raised);
}
.diff {
  margin-top: 10px;
  overflow: hidden;
}
.diff-head {
  padding: 7px 10px;
  border-bottom: 1px solid var(--border-subtle);
  font-size: 11.5px;
}
.add {
  color: var(--success);
  font-size: 11.5px;
}
.del {
  color: var(--danger);
  font-size: 11.5px;
}
.diff-body {
  white-space: pre;
  padding: 8px 0;
  font-size: 11px;
  line-height: 1.6;
  overflow-x: auto;
  background: var(--bg-inset);
}
.d-add,
.d-del {
  display: block;
  padding: 0 10px;
}
.d-add {
  background: var(--success-soft);
  color: var(--success);
}
.d-del {
  background: var(--danger-soft);
  color: var(--danger);
}
.ai-input {
  display: flex;
  gap: 6px;
  padding: 10px;
  border-top: 1px solid var(--border);
}
@media (max-width: 1279px) {
  .ai {
    position: absolute;
    right: 0;
    top: 0;
    bottom: 0;
    z-index: 5;
    box-shadow: var(--shadow-lg);
  }
  .ide {
    position: relative;
  }
}
@media (max-width: 899px) {
  .explorer {
    position: absolute;
    left: 44px;
    top: 0;
    bottom: 0;
    z-index: 5;
    box-shadow: var(--shadow-lg);
  }
}
@media (max-width: 640px) {
  .hide-sm {
    display: none;
  }
  .ai {
    width: 100%;
  }
}
</style>
