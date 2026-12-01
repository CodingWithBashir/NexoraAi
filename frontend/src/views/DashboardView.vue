<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Telescope, Code2, ChartNoAxesColumn, Globe, FileText, Network, Presentation, Rocket, BookMarked, ArrowRight, TriangleAlert, Cpu, HardDrive, Boxes, ChevronRight } from 'lucide-vue-next'
import PromptComposer, { type ComposerPayload } from '@/components/agent/PromptComposer.vue'
import NxStatus from '@/components/ui/NxStatus.vue'
import NxProgress from '@/components/ui/NxProgress.vue'
import FileIcon from '@/components/ui/FileIcon.vue'
import { useTasks } from '@/stores/tasks'
import { useChat } from '@/stores/chat'
import { useSettings } from '@/stores/settings'
import { useUi } from '@/stores/ui'
import { activityLogs, files } from '@/data/mock'
import { useRemote } from '@/composables/remote'
import { useAuth } from '@/stores/auth'
import type { UsageSummary } from '@/stores/usage'
import type { FileItem } from '@/types'

const tasks = useTasks()
const chat = useChat()
const router = useRouter()
const route = useRoute()
const composer = ref<InstanceType<typeof PromptComposer>>()
const prompt = ref('')

const hour = new Date().getHours()
const greeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening'

const caps = [
  { label: 'Deep research', icon: Telescope, prompt: 'Research the latest developments in ' },
  { label: 'Wide research', icon: Network, prompt: 'Wide research: ' },
  { label: 'Slides', icon: Presentation, prompt: 'Make a pitch deck about ' },
  { label: 'Website', icon: Rocket, prompt: 'Build a landing page website for ' },
  { label: 'Build an app', icon: Code2, prompt: 'Build a small web app that ' },
  { label: 'Analyze data', icon: ChartNoAxesColumn, prompt: 'Analyze the attached spreadsheet and chart ' },
  { label: 'Browse the web', icon: Globe, prompt: 'Go to the website and ' },
  { label: 'Write a document', icon: FileText, prompt: 'Write a one-page brief (DOCX) about ' },
]

const activeTasks = computed(() => tasks.top.filter((t) => ['running', 'planning', 'awaiting_approval'].includes(t.status)))
const approvals = computed(() => tasks.items.filter((t) => t.status === 'awaiting_approval'))
const pct = (t: (typeof tasks.items)[number]) => (t.steps.filter((s) => s.status === 'done').length / Math.max(1, t.steps.length)) * 100
const currentStep = (t: (typeof tasks.items)[number]) => t.steps.find((s) => s.status === 'active')?.title ?? 'Planning…'
interface Dash {
  usage: UsageSummary
  storageBytes: number
  sandboxes: { running: number; waiting: number; mode: string }
  activity: typeof activityLogs
  recentFiles: (FileItem & { stored?: boolean })[]
}
const demo: Dash = {
  usage: { month: '', spendUsd: 0, tokens: 1_240_000, budget: {}, tasks: [] },
  storageBytes: 4.2e9,
  sandboxes: { running: 2, waiting: 1, mode: 'local' },
  activity: activityLogs,
  recentFiles: files.filter((f) => f.type !== 'folder').slice(0, 4),
}
const { data: dash, live } = useRemote<Dash>('/dashboard', demo)
const recentFiles = computed(() => dash.value.recentFiles)
const human = (n: number) => (n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : n >= 1e6 ? (n / 1e6).toFixed(1) + ' MB' : n >= 1e3 ? Math.round(n / 1e3) + ' KB' : n + ' B')
const tok = (n: number) => (n >= 1e6 ? (n / 1e6).toFixed(2) + 'M' : n >= 1e3 ? Math.round(n / 1e3) + 'k' : String(n))
const spend = computed(() => {
  const u = dash.value.usage
  if (!live.value) return { label: '1.24M / 2M', pct: 62, title: 'Tokens this month' }
  const b = u.budget?.monthlyUsd
  if (b) return { label: `$${u.spendUsd.toFixed(2)} / $${b}`, pct: Math.min(100, (u.spendUsd / b) * 100), title: 'Spend this month' }
  return { label: `${tok(u.tokens)} · $${u.spendUsd.toFixed(u.spendUsd < 1 ? 3 : 2)}`, pct: 0, title: 'Tokens this month' }
})
const STORAGE_SOFT_LIMIT = 20e9
const auth = useAuth()
const firstName = computed(() => {
  const n = auth.displayName.split(/\s+/)[0]
  return n.charAt(0).toUpperCase() + n.slice(1)
})

async function submit(p: ComposerPayload) {
  try {
    if (p.agent || p.mode === 'research') {
      const t = await tasks.create(p.text, p.model, p.attachments, p.mode)
      router.push(`/tasks/${t.id}`)
    } else {
      const c = await chat.create(useSettings().modelName(p.model))
      router.push(`/chat/${c.id}`)
      chat.send(c.id, p.text, p.attachments, p.model, p.webSearch)
    }
  } catch (e) {
    useUi().toast(e instanceof Error ? e.message : String(e), 'error')
  }
}
onMounted(() => {
  if (typeof route.query.prompt === 'string') prompt.value = route.query.prompt
  if (route.query.compose || route.query.prompt) composer.value?.focus()
})
</script>

<template>
  <div class="page">
    <div class="page-body">
      <div class="dash page-pad">
        <section class="hero">
          <h1>{{ greeting }}, {{ firstName }}</h1>
          <p class="muted">What should Nexora work on? Agent mode runs tasks autonomously in a secure sandbox.</p>
          <PromptComposer ref="composer" v-model:text="prompt" size="lg" placeholder="Give Nexora a task to work on…" @submit="submit" />
          <div class="caps">
            <button v-for="c in caps" :key="c.label" class="chip" @click="(prompt = c.prompt), composer?.focus()"><component :is="c.icon" />{{ c.label }}</button>
            <RouterLink to="/playbooks" class="chip"><BookMarked />Playbooks</RouterLink>
          </div>
        </section>

        <div v-if="approvals.length" class="attention">
          <TriangleAlert class="ai" />
          <span><strong>{{ approvals.length }} task needs your approval</strong> <span class="muted">— {{ approvals[0].approval?.title }}</span></span>
          <span class="spacer" />
          <RouterLink :to="`/tasks/${approvals[0].id}`" class="btn btn-secondary btn-sm">Review<ArrowRight /></RouterLink>
        </div>

        <div class="grid">
          <section class="card span-2">
            <header class="card-header">
              <span class="card-title">Active tasks</span><span class="faint">{{ activeTasks.length }}</span>
              <span class="spacer" />
              <RouterLink to="/tasks" class="btn btn-ghost btn-sm">View all<ChevronRight /></RouterLink>
            </header>
            <div class="list">
              <RouterLink v-for="t in activeTasks" :key="t.id" :to="`/tasks/${t.id}`" class="task-row">
                <NxStatus :status="t.status" />
                <div class="grow">
                  <div class="row"><span class="truncate tr-title">{{ t.title }}</span><span class="faint mono id">{{ t.id }}</span></div>
                  <div class="faint truncate tr-step">{{ t.status === 'awaiting_approval' ? 'Waiting for your approval' : currentStep(t) }}</div>
                </div>
                <div class="tr-prog">
                  <NxProgress :value="pct(t)" :tone="t.status === 'awaiting_approval' ? 'warning' : 'accent'" />
                  <span class="faint tabular">{{ t.steps.filter((s) => s.status === 'done').length }}/{{ t.steps.length }}</span>
                </div>
              </RouterLink>
            </div>
          </section>

          <section class="card">
            <header class="card-header"><span class="card-title">System</span><span class="spacer" /><RouterLink to="/settings/diagnostics" class="btn btn-ghost btn-sm">Diagnostics</RouterLink></header>
            <div class="card-body sys">
              <div class="meter">
                <div class="row"><Cpu class="mi" /><span>{{ spend.title }}</span><span class="spacer" /><span class="tabular">{{ spend.label }}</span></div>
                <NxProgress :value="spend.pct" :tone="spend.pct > 90 ? 'danger' : 'gradient'" />
              </div>
              <div class="meter">
                <div class="row"><HardDrive class="mi" /><span>Storage</span><span class="spacer" /><span class="tabular">{{ live ? human(dash.storageBytes) : '4.2 / 20 GB' }}</span></div>
                <NxProgress :value="(dash.storageBytes / STORAGE_SOFT_LIMIT) * 100" />
              </div>
              <div class="meter">
                <div class="row"><Boxes class="mi" /><span>Sandboxes</span><span class="spacer" /><span class="tabular">{{ dash.sandboxes.running }} running · {{ dash.sandboxes.waiting }} waiting</span></div>
                <div class="sandboxes" :title="live ? (dash.sandboxes.mode === 'docker' ? 'Docker containers' : 'Local subprocesses') : ''">
                  <span v-for="i in 5" :key="i" class="sb" :class="{ on: i <= dash.sandboxes.running, q: i > dash.sandboxes.running && i <= dash.sandboxes.running + dash.sandboxes.waiting }" />
                </div>
              </div>
            </div>
          </section>

          <section class="card span-2">
            <header class="card-header"><span class="card-title">Recent activity</span><span class="spacer" /><RouterLink to="/settings/activity" class="btn btn-ghost btn-sm">Logs<ChevronRight /></RouterLink></header>
            <ol class="activity">
              <li v-if="!dash.activity.length" class="faint">Nothing yet.</li>
              <li v-for="a in dash.activity.slice(0, 6)" :key="a.id" :class="a.level">
                <span class="a-dot" />
                <span class="faint tabular a-time">{{ a.time.split('.')[0] }}</span>
                <span class="truncate grow">{{ a.message }}</span>
                <span class="tag mono">{{ a.actor }}</span>
              </li>
            </ol>
          </section>

          <section class="card">
            <header class="card-header"><span class="card-title">Recent files</span><span class="spacer" /><RouterLink to="/files" class="btn btn-ghost btn-sm">Files<ChevronRight /></RouterLink></header>
            <div class="rf">
              <span v-if="!recentFiles.length" class="faint" style="padding: 8px 16px; font-size: 13px">Task outputs and uploads show up here.</span>
              <RouterLink v-for="f in recentFiles" :key="f.id" :to="{ path: '/files', query: { f: f.id } }" class="rf-row">
                <FileIcon :type="f.type" />
                <span class="grow truncate">{{ f.name }}</span>
                <span class="faint">{{ f.size }}</span>
              </RouterLink>
            </div>
          </section>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.dash {
  max-width: 1080px;
}
.hero {
  padding: 40px 0 8px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.hero h1 {
  font-size: var(--text-3xl);
  letter-spacing: -0.025em;
}
.hero > p {
  margin-bottom: 8px;
}
.caps {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 4px;
}
.attention {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 24px;
  padding: 10px 12px 10px 14px;
  border-radius: var(--r-lg);
  border: 1px solid color-mix(in srgb, var(--warning) 35%, transparent);
  background: var(--warning-soft);
}
.ai {
  width: 16px;
  height: 16px;
  color: var(--warning);
  flex: none;
}
.grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  margin-top: 24px;
}
.span-2 {
  grid-column: span 2;
}
.task-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 16px;
  border-top: 1px solid var(--border-subtle);
  transition: background var(--dur-fast);
}
.task-row:hover {
  background: var(--bg-hover);
}
.tr-title {
  font-weight: 500;
}
.id {
  font-size: 11px;
}
.tr-step {
  font-size: var(--text-xs);
  margin-top: 1px;
}
.tr-prog {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 150px;
  font-size: var(--text-xs);
}
.sys {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding-top: 8px;
}
.meter {
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: var(--text-xs);
  color: var(--text-secondary);
}
.mi {
  width: 14px;
  height: 14px;
  color: var(--text-muted);
}
.sandboxes {
  display: flex;
  gap: 4px;
}
.sb {
  flex: 1;
  height: 6px;
  border-radius: 3px;
  background: var(--bg-active);
}
.sb.on {
  background: var(--success);
}
.sb.q {
  background: var(--warning);
}
.activity {
  list-style: none;
  padding: 0 0 8px;
  margin: 0;
}
.activity li {
  display: flex;
  align-items: center;
  gap: 12px;
  height: 36px;
  padding: 0 16px;
  font-size: var(--text-sm);
}
.a-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--text-faint);
  flex: none;
}
.warn .a-dot { background: var(--warning); }
.error .a-dot { background: var(--danger); }
.info .a-dot { background: var(--accent); }
.a-time {
  width: 112px;
  font-size: var(--text-xs);
  flex: none;
}
.rf {
  padding: 0 8px 8px;
}
.rf-row {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 36px;
  padding: 0 8px;
  border-radius: var(--r-md);
}
.rf-row:hover {
  background: var(--bg-hover);
}
@media (max-width: 1080px) {
  .grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .grid {
    grid-auto-flow: row dense;
  }
  .span-2 {
    grid-column: 1 / -1;
  }
}
@media (max-width: 760px) {
  .hero {
    padding-top: 16px;
  }
  .hero h1 {
    font-size: var(--text-2xl);
  }
  .grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .span-2 {
    grid-column: auto;
  }
  .tr-prog {
    width: auto;
  }
  .tr-prog .nx-progress,
  .task-row .id {
    display: none;
  }
  .a-time {
    width: 64px;
  }
}
</style>
