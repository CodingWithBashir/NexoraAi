<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Telescope, Plus, Share2, Download, Copy, RotateCcw, CornerDownRight, Search, Globe, FileText, BookOpen, X, ExternalLink, CircleCheck, PanelRight, Clock, LoaderCircle, CircleX, ListTodo } from 'lucide-vue-next'
import PromptComposer, { type ComposerPayload } from '@/components/agent/PromptComposer.vue'
import MarkdownView from '@/components/agent/MarkdownView.vue'
import NxTabs from '@/components/ui/NxTabs.vue'
import NxProgress from '@/components/ui/NxProgress.vue'
import { citations as sampleCitations, researchHistory, researchReport } from '@/data/mock'
import { useTasks } from '@/stores/tasks'
import { useBackend } from '@/stores/backend'
import { useUi } from '@/stores/ui'
import { api, taskFileUrl } from '@/api/client'
import type { Citation, Task } from '@/types'

const route = useRoute()
const router = useRouter()
const tasks = useTasks()
const backend = useBackend()
const ui = useUi()
const id = computed(() => route.params.id as string | undefined)

/* Live research runs are agent tasks with kind "research" (they also appear in Tasks). The bundled
   report stays available as a clearly labelled sample. */
const runs = computed(() => tasks.items.filter((t) => t.kind === 'research'))
const run = computed<Task | undefined>(() => runs.value.find((t) => t.id === id.value))
const sample = computed(() => (run.value ? undefined : researchHistory.find((r) => r.id === id.value)))
const item = computed(() => (run.value ? { id: run.value.id, title: run.value.title } : sample.value))
const running = computed(() => !!run.value && ['queued', 'planning', 'running', 'awaiting_approval', 'paused'].includes(run.value.status))

const tab = ref('report')
const hot = ref<number | null>(null)
const sourcesOpen = ref(window.innerWidth >= 1280)
const prompt = ref('')
const depth = ref('deep')

/* Report: the agent writes report.md into the task sandbox. */
const report = ref('')
const reportFile = computed(() => run.value?.result?.artifacts.find((a) => /(^|\/)report\.md$/i.test(a.name))?.name ?? run.value?.result?.artifacts.find((a) => a.name.endsWith('.md'))?.name)
watch(
  () => [run.value?.id, run.value?.status, reportFile.value] as const,
  async ([rid, status, file]) => {
    report.value = ''
    if (!rid || status !== 'completed') return
    if (!file) return (report.value = run.value?.result?.summary ?? '')
    try {
      const r = await fetch(taskFileUrl(rid, file))
      report.value = r.ok ? await r.text() : (run.value?.result?.summary ?? '')
    } catch {
      report.value = run.value?.result?.summary ?? ''
    }
  },
  { immediate: true },
)
const reportMd = computed(() => (run.value ? report.value : researchReport))
const cites = computed<Citation[]>(() => (run.value ? (run.value.sources ?? []) : sampleCitations))
const citedIds = computed(() => new Set([...reportMd.value.matchAll(/\[(\d{1,2})\]/g)].map((m) => Number(m[1]))))
const uncited = computed(() => cites.value.filter((c) => !citedIds.value.has(c.id)).length)

const sampleSteps = [
  { label: 'Understood question & planned 4 sub-queries', time: '0:02' },
  { label: 'Searched 4 queries · 38 results', time: '0:09' },
  { label: 'Read 12 sources in depth', time: '1:24' },
  { label: 'Cross-checked 9 claims across sources', time: '1:51' },
  { label: 'Wrote report with 14 citations', time: '2:18' },
]
const steps = computed(() => (run.value ? run.value.events.map((e) => ({ label: `${e.label}${e.detail ? ' · ' + e.detail : ''}`, time: e.time.slice(0, 8), status: e.status })) : sampleSteps.map((s) => ({ ...s, status: 'done' }))))
const progress = computed(() => {
  const st = run.value?.steps ?? []
  return st.length ? Math.round((st.filter((s) => s.status === 'done').length / st.length) * 100) : 5
})
const followUps = computed(() => (run.value ? [] : ['Which automakers are closest to mass production?', 'How do solid-state costs compare per kWh?', 'What are the main safety advantages?']))

const history = computed(() => [
  ...runs.value.map((r) => ({ id: r.id, title: r.title, when: r.createdAt, sources: r.sources?.length ?? 0, status: r.status, sample: false })),
  ...researchHistory.map((r) => ({ ...r, status: 'completed', sample: true })),
])

async function start(p: ComposerPayload) {
  if (!backend.online) {
    ui.toast('Showing a sample report — connect the backend to research for real', 'info')
    router.push('/research/r1')
    return
  }
  try {
    const t = await api.post<Task>('/research', { query: p.text, depth: depth.value, model: p.model })
    tasks.upsert(t)
    router.push(`/research/${t.id}`)
  } catch (e) {
    prompt.value = p.text
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  }
}
async function followUp(p: ComposerPayload) {
  if (!run.value) return start(p)
  try {
    await tasks.message(run.value.id, p.text, p.attachments)
    tab.value = 'steps'
  } catch (e) {
    prompt.value = p.text
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  }
}
async function share() {
  if (!run.value) return ui.toast('Sample reports can’t be shared', 'info')
  try {
    const url = await tasks.share(run.value.id)
    await navigator.clipboard.writeText(url).catch(() => {})
    ui.toast('Replay link copied', 'success')
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  }
}
async function copyReport() {
  await navigator.clipboard.writeText(reportMd.value).catch(() => {})
  ui.toast('Report copied as Markdown', 'success')
}
function exportMd() {
  const blob = new Blob([reportMd.value], { type: 'text/markdown' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = (item.value?.title ?? 'report').replace(/[^\w-]+/g, '-').slice(0, 60) + '.md'
  a.click()
  URL.revokeObjectURL(a.href)
}
async function regenerate() {
  if (!run.value) return
  const nid = await tasks.retry(run.value.id)
  if (nid) router.push(`/research/${nid}`)
}
function focusCite(n: number) {
  hot.value = n
  sourcesOpen.value = true
  document.getElementById(`src-${n}`)?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
}
</script>

<template>
  <!-- Start state -->
  <div v-if="!item" class="page">
    <div class="page-body">
      <div class="r-start">
        <div class="r-badge"><Telescope /></div>
        <h1>Research anything, with sources</h1>
        <p class="muted">Nexora searches, reads and cross-checks dozens of sources, then writes a cited report.</p>
        <div class="depth">
          <button class="chip" :class="{ active: depth === 'quick' }" @click="depth = 'quick'"><Search />Quick answer</button>
          <button class="chip" :class="{ active: depth === 'deep' }" @click="depth = 'deep'"><Telescope />Deep research</button>
          <button class="chip" :class="{ active: depth === 'academic' }" @click="depth = 'academic'"><BookOpen />Academic</button>
        </div>
        <PromptComposer v-model:text="prompt" size="lg" :show-agent="false" placeholder="What do you want to research?" @submit="start" />
        <div class="history">
          <div class="section-label" style="padding: 0 4px 8px">Recent research</div>
          <RouterLink v-for="r in history" :key="r.id" :to="`/research/${r.id}`" class="h-row">
            <LoaderCircle v-if="!['completed', 'failed'].includes(r.status)" class="hi spin" /><CircleX v-else-if="r.status === 'failed'" class="hi" style="color: var(--danger)" /><Telescope v-else class="hi" />
            <span class="grow truncate">{{ r.title }}</span>
            <span v-if="r.sample" class="pill">Sample</span>
            <span class="faint">{{ r.sources }} sources · {{ r.when }}</span>
          </RouterLink>
        </div>
      </div>
    </div>
  </div>

  <!-- Report state -->
  <div v-else class="r-layout">
    <section class="r-main">
      <header class="r-top">
        <RouterLink to="/research" class="btn btn-ghost btn-sm"><Plus />New research</RouterLink>
        <span class="spacer" />
        <span v-if="!run" class="pill hide-sm">Sample report</span>
        <span v-if="running" class="pill pill-accent hide-sm"><LoaderCircle class="spin" />Researching… {{ cites.length }} sources so far</span>
        <span v-else-if="run?.status === 'failed'" class="pill pill-danger hide-sm"><CircleX />Failed</span>
        <span v-else class="pill pill-success hide-sm"><CircleCheck />Completed{{ run ? (run.duration ? ` in ${run.duration}` : '') : ' in 2m 18s' }}</span>
        <RouterLink v-if="run" :to="`/tasks/${run.id}`" class="icon-btn" title="Open as task (computer view)" aria-label="Open as task"><ListTodo /></RouterLink>
        <button class="icon-btn" title="Share replay link" aria-label="Share" @click="share"><Share2 /></button>
        <button class="icon-btn" title="Download Markdown" aria-label="Export" :disabled="!reportMd" @click="exportMd"><Download /></button>
        <button class="icon-btn" :class="{ active: sourcesOpen }" aria-label="Toggle sources" @click="sourcesOpen = !sourcesOpen"><PanelRight /></button>
      </header>
      <div class="r-scroll">
        <div class="r-inner">
          <h1 class="q">{{ item.title }}</h1>

          <div v-if="running" class="r-progress">
            <NxProgress :value="progress" tone="gradient" />
            <span class="faint">{{ run?.events[run.events.length - 1]?.label }} {{ run?.events[run.events.length - 1]?.detail }}</span>
          </div>
          <div v-if="cites.length" class="src-row">
            <button v-for="c in cites.slice(0, 4)" :key="c.id" class="src-card" :class="{ hot: hot === c.id }" @mouseenter="hot = c.id" @mouseleave="hot = null" @click="focusCite(c.id)">
              <span class="src-title">{{ c.title }}</span>
              <span class="row src-dom"><span class="fav" :style="{ background: c.color }" /><span class="truncate">{{ c.domain }}</span><span class="faint">· {{ c.id }}</span></span>
            </button>
            <button v-if="cites.length > 4" class="src-card more" @click="(sourcesOpen = true), (tab = 'sources')">
              <span class="favs"><span v-for="c in cites.slice(4, 12)" :key="c.id" class="fav" :style="{ background: c.color }" /></span>
              <span class="faint">+{{ cites.length - 4 }} more</span>
            </button>
          </div>

          <NxTabs v-model="tab" :tabs="[{ id: 'report', label: 'Report' }, { id: 'sources', label: 'Sources', count: cites.length }, { id: 'steps', label: 'Steps', count: steps.length }]" />

          <div v-if="tab === 'report'" class="report">
            <div v-if="running" class="r-wait muted"><LoaderCircle class="spin" />The report appears here when the agent finishes. Follow along in Steps.</div>
            <div v-else-if="run?.status === 'failed'" class="r-wait"><CircleX style="color: var(--danger)" />{{ run.error?.message }}</div>
            <MarkdownView v-else :source="reportMd" :hot-cite="hot" @cite="(n) => (hot = n)" @cite-click="focusCite" />
            <div v-if="reportMd" class="r-actions">
              <button class="icon-btn icon-btn-sm" title="Copy Markdown" aria-label="Copy" @click="copyReport"><Copy /></button>
              <button v-if="run" class="icon-btn icon-btn-sm" title="Run again" aria-label="Regenerate" @click="regenerate"><RotateCcw /></button>
              <button class="btn btn-ghost btn-sm" @click="exportMd"><FileText />Download .md</button>
              <a v-if="run && reportFile" class="btn btn-ghost btn-sm" :href="taskFileUrl(run.id, reportFile)" target="_blank" rel="noopener"><ExternalLink />Open file</a>
            </div>
            <div v-if="followUps.length" class="follow">
              <h3>Follow-ups</h3>
              <button v-for="f in followUps" :key="f" class="fu" @click="prompt = f"><CornerDownRight />{{ f }}</button>
            </div>
          </div>

          <div v-else-if="tab === 'sources'" class="src-list">
            <div v-if="!cites.length" class="faint r-wait">No sources yet.</div>
            <a v-for="c in cites" :key="c.id" class="src-item" :href="c.url" target="_blank" rel="noopener" @mouseenter="hot = c.id" @mouseleave="hot = null">
              <span class="num">{{ c.id }}</span>
              <div class="grow">
                <div class="row src-dom"><span class="fav" :style="{ background: c.color }" />{{ c.domain }}</div>
                <div class="st">{{ c.title }}</div>
                <div class="muted sn">{{ c.snippet }}</div>
              </div>
              <ExternalLink class="ext" />
            </a>
          </div>

          <ol v-else class="steps">
            <li v-for="(s, i) in steps" :key="i"><LoaderCircle v-if="s.status === 'active'" class="ok spin" /><CircleX v-else-if="s.status === 'failed'" class="ok" style="color: var(--danger)" /><CircleCheck v-else class="ok" /><span class="grow">{{ s.label }}</span><span class="faint tabular"><Clock class="ck" />{{ s.time }}</span></li>
          </ol>
        </div>
      </div>
      <div class="r-compose">
        <PromptComposer v-model:text="prompt" :show-agent="false" :placeholder="running ? 'Steer the research — e.g. “focus on 2026 sources”' : 'Ask a follow-up…'" mode="research" @submit="followUp" />
      </div>
    </section>

    <aside v-if="sourcesOpen" class="sources">
      <header class="s-head"><span class="card-title">Sources</span><span class="faint">· {{ cites.length }}</span><span class="spacer" /><button class="icon-btn icon-btn-sm" aria-label="Close" @click="sourcesOpen = false"><X /></button></header>
      <div class="s-list">
        <a v-for="c in cites" :id="`src-${c.id}`" :key="c.id" class="s-card" :class="{ hot: hot === c.id }" :href="c.url" target="_blank" rel="noopener" @mouseenter="hot = c.id" @mouseleave="hot = null">
          <div class="row src-dom"><span class="fav" :style="{ background: c.color }" />{{ c.domain }}<span class="spacer" /><span class="cite" :class="{ hot: hot === c.id }">{{ c.id }}</span></div>
          <div class="st truncate">{{ c.title }}</div>
          <div class="muted sn">{{ c.snippet }}</div>
          <div class="row rel"><span class="faint">Relevance</span><NxProgress :value="c.relevance * 100" :height="3" /></div>
        </a>
        <div v-if="uncited && reportMd" class="faint s-more"><Globe />{{ uncited }} source{{ uncited === 1 ? ' was' : 's were' }} read but not cited</div>
      </div>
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
.r-progress {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: var(--text-xs);
}
.r-wait {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 24px 0;
  font-size: var(--text-sm);
}
.r-wait svg {
  width: 16px;
  height: 16px;
  flex: none;
}
.pill svg {
  width: 12px;
  height: 12px;
}
.r-start {
  max-width: 720px;
  margin: 0 auto;
  padding: 10vh 24px 40px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 12px;
}
.r-badge {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: var(--aqua-soft);
  color: var(--nx-aqua);
}
.r-badge svg {
  width: 22px;
  height: 22px;
}
.r-start h1 {
  font-size: var(--text-2xl);
  letter-spacing: -0.02em;
}
.depth {
  display: flex;
  gap: 6px;
  margin: 8px 0 4px;
  flex-wrap: wrap;
  justify-content: center;
}
.r-start :deep(.composer) {
  width: 100%;
  text-align: left;
}
.history {
  width: 100%;
  text-align: left;
  margin-top: 28px;
}
.h-row {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 38px;
  padding: 0 8px;
  border-radius: var(--r-md);
  border-bottom: 1px solid var(--border-subtle);
}
.h-row:hover {
  background: var(--bg-hover);
}
.hi {
  width: 14px;
  height: 14px;
  color: var(--text-muted);
}
.h-row .faint {
  font-size: var(--text-xs);
}
.r-layout {
  display: flex;
  height: 100%;
  min-height: 0;
}
.r-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.r-top {
  display: flex;
  align-items: center;
  gap: 6px;
  height: 48px;
  padding: 0 10px 0 14px;
  border-bottom: 1px solid var(--border-subtle);
  flex: none;
}
.r-scroll {
  flex: 1;
  overflow-y: auto;
  min-height: 0;
}
.r-inner {
  max-width: var(--chat-max);
  margin: 0 auto;
  padding: 28px 24px 32px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.q {
  font-size: 26px;
  letter-spacing: -0.025em;
  line-height: 1.25;
}
.src-row {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 8px;
}
.src-card {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 8px;
  height: 78px;
  padding: 10px;
  text-align: left;
  border-radius: var(--r-md);
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  transition: border-color var(--dur-fast), background var(--dur-fast);
}
.src-card:hover,
.src-card.hot {
  border-color: var(--accent);
  background: var(--accent-soft);
}
.src-title {
  font-size: var(--text-xs);
  line-height: 1.35;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.src-dom {
  flex-wrap: nowrap;
  min-width: 0;
  white-space: nowrap;
  gap: 6px !important;
  font-size: 11px;
  color: var(--text-muted);
}
.fav {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  flex: none;
  display: inline-block;
}
.src-card.more {
  justify-content: center;
  align-items: center;
}
.favs {
  display: flex;
}
.favs .fav {
  margin-left: -3px;
  box-shadow: 0 0 0 2px var(--bg-elevated);
}
.report :deep(.prose) {
  font-size: 15px;
}
.r-actions {
  display: flex;
  gap: 4px;
  margin-top: 14px;
  padding-top: 10px;
  border-top: 1px solid var(--border-subtle);
}
.follow {
  margin-top: 22px;
}
.follow h3 {
  font-size: var(--text-md);
  margin-bottom: 6px;
}
.fu {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  text-align: left;
  padding: 10px 4px;
  border-bottom: 1px solid var(--border-subtle);
  color: var(--text-secondary);
}
.fu:hover {
  color: var(--text);
}
.fu svg {
  width: 14px;
  height: 14px;
  color: var(--text-faint);
}
.src-list {
  display: flex;
  flex-direction: column;
}
.src-item {
  display: flex;
  gap: 12px;
  padding: 14px 4px;
  border-bottom: 1px solid var(--border-subtle);
}
.src-item:hover .st {
  color: var(--accent-text);
}
.num {
  font-size: var(--text-xs);
  color: var(--text-faint);
  width: 16px;
  padding-top: 2px;
}
.st {
  font-weight: 500;
  margin: 3px 0;
}
.sn {
  font-size: var(--text-xs);
  line-height: 1.5;
}
.ext {
  width: 14px;
  height: 14px;
  color: var(--text-faint);
}
.steps {
  list-style: none;
  padding: 0;
  margin: 0;
}
.steps li {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 40px;
  border-bottom: 1px solid var(--border-subtle);
}
.ok {
  width: 15px;
  height: 15px;
  color: var(--success);
}
.ck {
  width: 12px;
  height: 12px;
  display: inline;
  vertical-align: -2px;
  margin-right: 4px;
}
.r-compose {
  flex: none;
  max-width: calc(var(--chat-max) + 48px);
  width: 100%;
  margin: 0 auto;
  padding: 0 24px 14px;
}
.sources {
  width: 340px;
  flex: none;
  border-left: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  background: var(--bg-canvas);
}
.s-head {
  display: flex;
  align-items: center;
  gap: 6px;
  height: 48px;
  padding: 0 10px 0 16px;
  border-bottom: 1px solid var(--border-subtle);
}
.s-list {
  overflow-y: auto;
  padding: 10px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.s-card {
  display: block;
  padding: 10px 12px;
  border-radius: var(--r-md);
  border: 1px solid var(--border);
  background: var(--bg-elevated);
  transition: border-color var(--dur-fast), background var(--dur-fast);
}
.s-card.hot {
  border-color: var(--accent);
  background: var(--accent-soft);
}
.rel {
  margin-top: 8px;
  font-size: 11px;
}
.s-more {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: var(--text-xs);
  padding: 8px 4px;
}
.s-more svg {
  width: 13px;
  height: 13px;
}
@media (max-width: 1279px) {
  .sources {
    position: absolute;
    right: 0;
    top: 0;
    bottom: 0;
    z-index: 5;
    box-shadow: var(--shadow-lg);
  }
  .r-layout {
    position: relative;
  }
}
@media (max-width: 720px) {
  .src-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .src-card.more {
    display: none;
  }
  .r-inner {
    padding: 18px 16px;
  }
  .q {
    font-size: 21px;
  }
  .r-compose {
    padding: 0 10px 10px;
  }
  .hide-sm {
    display: none;
  }
}
</style>
