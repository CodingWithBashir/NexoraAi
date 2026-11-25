<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Files, Search, GitBranch, Play, Bug, ChevronRight, ChevronDown, X, Plus, Trash2, SplitSquareHorizontal,
  Sparkles, ArrowLeft, Check, Circle, TriangleAlert, Ellipsis, Send, PanelRight, PanelBottom, Server,
} from 'lucide-vue-next'
import FileIcon from '@/components/ui/FileIcon.vue'
import NxLogo from '@/components/ui/NxLogo.vue'
import { highlight } from '@/composables/markdown'
import { useUi } from '@/stores/ui'

const route = useRoute()
const router = useRouter()
const ui = useUi()
const name = computed(() => route.params.id as string)

interface Node { name: string; type: string; children?: Node[]; git?: 'M' | 'U' | 'D'; open?: boolean }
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
const code = computed(() => files[active.value] ?? `# ${active.value}\n`)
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
</script>

<template>
  <div class="ide">
    <!-- Activity bar -->
    <nav class="actbar" aria-label="Workspace">
      <button class="icon-btn" title="Back to projects" aria-label="Back to projects" @click="router.push('/projects')"><ArrowLeft /></button>
      <span class="ab-sep" />
      <button class="icon-btn" :class="{ active: activity === 'files' && explorerOpen }" title="Explorer" aria-label="Explorer" @click="pickActivity('files')"><Files /></button>
      <button class="icon-btn" :class="{ active: activity === 'search' }" title="Search" aria-label="Search" @click="pickActivity('search')"><Search /></button>
      <button class="icon-btn" :class="{ active: activity === 'git' }" title="Source control" aria-label="Source control" @click="pickActivity('git')"><GitBranch /><span class="ab-badge">2</span></button>
      <button class="icon-btn" :class="{ active: activity === 'run' }" title="Run & debug" aria-label="Run and debug" @click="pickActivity('run')"><Bug /></button>
      <span class="spacer" />
      <button class="icon-btn" :class="{ active: aiOpen }" title="Nexora assistant" aria-label="Toggle assistant" @click="aiOpen = !aiOpen"><Sparkles /></button>
    </nav>

    <!-- Explorer -->
    <aside v-if="explorerOpen" class="explorer">
      <div class="ex-head section-label">
        {{ activity === 'files' ? 'Explorer' : activity === 'search' ? 'Search' : activity === 'git' ? 'Source control' : 'Run' }}
        <span class="spacer" /><button class="icon-btn icon-btn-sm" aria-label="More"><Ellipsis /></button>
      </div>
      <template v-if="activity === 'files'">
        <div class="ex-root"><ChevronDown class="cv" /><span class="mono">{{ name }}</span></div>
        <ul class="tree">
          <template v-for="n in tree" :key="n.name">
            <li>
              <button class="tn" :class="{ on: active === n.name }" @click="open(n)">
                <component :is="n.open ? ChevronDown : ChevronRight" v-if="n.type === 'folder'" class="cv" /><span v-else class="cv" />
                <FileIcon :type="n.type" :size="14" />
                <span class="truncate grow" :class="n.git && `git-${n.git}`">{{ n.name }}</span>
                <span v-if="n.children?.some((c) => c.git)" class="gdot" />
              </button>
              <ul v-if="n.open && n.children" class="tree">
                <li v-for="c in n.children" :key="c.name">
                  <button class="tn child" :class="{ on: active === c.name }" @click="open(c)">
                    <span class="cv" /><FileIcon :type="c.type" :size="14" />
                    <span class="truncate grow" :class="c.git && `git-${c.git}`">{{ c.name }}</span>
                    <span v-if="c.git" class="gl" :class="`git-${c.git}`">{{ c.git }}</span>
                  </button>
                </li>
              </ul>
            </li>
          </template>
        </ul>
      </template>
      <div v-else-if="activity === 'search'" class="ex-pad"><div class="input-wrap"><Search /><input class="input" placeholder="Search in project" /></div><p class="faint" style="margin-top: 10px; font-size: 12px">Type to search 14 files.</p></div>
      <div v-else-if="activity === 'git'" class="ex-pad">
        <textarea class="textarea" rows="2" placeholder="Commit message" />
        <button class="btn btn-primary btn-sm" style="width: 100%; margin: 8px 0 12px"><Check />Commit to main</button>
        <div class="section-label" style="margin-bottom: 6px">Changes · 2</div>
        <div class="tn"><FileIcon type="py" :size="14" /><span class="grow git-M">scraper.py</span><span class="gl git-M">M</span></div>
        <div class="tn"><FileIcon type="py" :size="14" /><span class="grow git-U">test_pagination.py</span><span class="gl git-U">U</span></div>
      </div>
      <div v-else class="ex-pad"><button class="btn btn-primary btn-sm" style="width: 100%"><Play />Run main.py</button></div>
    </aside>

    <!-- Editor + panel -->
    <section class="center">
      <div class="etabs">
        <button v-for="t in openTabs" :key="t" class="etab" :class="{ on: active === t }" @click="active = t">
          <FileIcon type="py" :size="13" /><span>{{ t }}</span>
          <span class="ex" role="button" aria-label="Close tab" @click.stop="closeTab(t)"><Circle v-if="t === 'scraper.py' && active !== t" class="mod" /><X v-else /></span>
        </button>
        <span class="spacer" />
        <button class="icon-btn icon-btn-sm" title="Run" aria-label="Run file"><Play /></button>
        <button class="icon-btn icon-btn-sm" title="Split editor" aria-label="Split editor"><SplitSquareHorizontal /></button>
        <button class="icon-btn icon-btn-sm" :class="{ active: panelOpen }" title="Toggle panel" aria-label="Toggle panel" @click="panelOpen = !panelOpen"><PanelBottom /></button>
        <button v-if="!aiOpen" class="icon-btn icon-btn-sm" title="Assistant" aria-label="Show assistant" @click="aiOpen = true"><PanelRight /></button>
      </div>
      <div class="crumb faint mono">{{ name }} <ChevronRight /> src <ChevronRight /> <span class="secondary">{{ active }}</span></div>
      <div class="editor">
        <pre><code><span v-for="(line, i) in code.split('\n')" :key="i" class="ln" :class="{ chg: active === 'scraper.py' && changedLines.has(i + 1) }"><span class="no">{{ i + 1 }}</span><span class="src" v-html="highlight(line, 'python') || ' '" /></span></code></pre>
      </div>

      <div v-if="panelOpen" class="panel">
        <div class="ptabs">
          <button :class="{ on: panel === 'terminal' }" @click="panel = 'terminal'">Terminal</button>
          <button :class="{ on: panel === 'output' }" @click="panel = 'output'">Output</button>
          <button :class="{ on: panel === 'problems' }" @click="panel = 'problems'">Problems <span class="pcount">1</span></button>
          <span class="spacer" />
          <span class="faint sb-name mono hide-sm">bash · sandbox-7f3a</span>
          <button class="icon-btn icon-btn-sm" aria-label="New terminal"><Plus /></button>
          <button class="icon-btn icon-btn-sm" aria-label="Clear" @click="term = []"><Trash2 /></button>
          <button class="icon-btn icon-btn-sm" aria-label="Close panel" @click="panelOpen = false"><X /></button>
        </div>
        <div v-if="panel === 'terminal'" class="term">
          <div v-for="(l, i) in term" :key="i" :class="['tl', l.t]"><template v-if="l.t === 'cmd'"><span class="prompt">(venv) ~/{{ name }} $</span> {{ l.s }}</template><template v-else>{{ l.s }}</template></div>
          <form class="tl cmd input-line" @submit.prevent="runCmd"><span class="prompt">(venv) ~/{{ name }} $</span><input v-model="cmd" aria-label="Terminal input" spellcheck="false" /></form>
        </div>
        <div v-else-if="panel === 'output'" class="term"><div class="tl out">[sandbox] python 3.11.9 · 2 vCPU · 4 GB · network: allowlist</div><div class="tl out">[lsp] pyright ready (14 files)</div></div>
        <div v-else class="term problems"><div class="prob"><TriangleAlert class="w" /><span>Import "bs4" could not be resolved from source</span><span class="faint">parser.py:2</span></div></div>
      </div>

      <footer class="status mono">
        <span class="row"><GitBranch />main*</span>
        <span class="row"><Server /><span class="dot dot-live" />Sandbox running</span>
        <span class="spacer" />
        <span class="hide-sm">Ln 18, Col 9</span>
        <span class="hide-sm">UTF-8</span>
        <span>Python 3.11</span>
      </footer>
    </section>

    <!-- AI assistant -->
    <aside v-if="aiOpen" class="ai">
      <header class="ai-head"><NxLogo :size="16" /><span class="card-title">Nexora</span><span class="spacer" /><button class="icon-btn icon-btn-sm" aria-label="Close assistant" @click="aiOpen = false"><X /></button></header>
      <div class="ai-body">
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
      <form class="ai-input" @submit.prevent>
        <input class="input" placeholder="Ask about this project…" />
        <button class="btn btn-primary btn-icon" aria-label="Send"><Send /></button>
      </form>
    </aside>
  </div>
</template>

<style scoped>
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
