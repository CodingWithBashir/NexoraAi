<script setup lang="ts">
import { useRouter } from 'vue-router'
import { Workflow, Plus, Clock, Mail, FolderInput, Play, Trash2 } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import NxToggle from '@/components/ui/NxToggle.vue'
import NxStatus from '@/components/ui/NxStatus.vue'
import { automations as seed } from '@/data/mock'
import { useRemote } from '@/composables/remote'
import { useUi } from '@/stores/ui'
import { useTasks } from '@/stores/tasks'
import { api } from '@/api/client'
import type { Task } from '@/types'

type Automation = (typeof seed)[number] & { lastTask?: string; steps?: unknown[] }
const router = useRouter()
const ui = useUi()
const tasks = useTasks()
const { data: automations, live } = useRemote<Automation[]>('/automations', seed)
const trigIcon = (t: string) => (t.startsWith('New email') ? Mail : t.startsWith('File') ? FolderInput : Clock)
const templates = [
  {
    title: 'Daily news briefing',
    body: 'Research top stories on your topics every morning.',
    trigger: 'Weekdays 07:30',
    steps: [
      { id: 's1', kind: 'agent', title: 'Find today’s top stories', prompt: 'Search the news for the most important stories today about AI, African tech and fintech. Read the top sources.', tools: ['Search', 'Browser'], approval: false },
      { id: 's2', kind: 'agent', title: 'Write the briefing', prompt: 'Write briefing.md: 5–8 bullet points, each with a one-line why-it-matters and a source link.', tools: ['Files'], approval: false },
    ],
  },
  {
    title: 'Invoice to spreadsheet',
    body: 'Extract line items from uploaded invoices into a CSV.',
    trigger: 'On demand',
    steps: [{ id: 's1', kind: 'agent', title: 'Extract line items', prompt: 'Read the attached invoices (PDF) and write invoices.csv with columns vendor, date, description, quantity, unit_price, total.', tools: ['Files', 'Python'], approval: false }],
  },
  {
    title: 'Website change monitor',
    body: 'Check a competitor’s pricing page and report changes.',
    trigger: 'Daily 09:00',
    steps: [
      { id: 's1', kind: 'agent', title: 'Snapshot the pricing page', prompt: 'Open the competitor pricing page and extract every plan and price into prices.json.', tools: ['Browser'], approval: false },
      { id: 's2', kind: 'condition', title: 'Any price differs from the previous run', prompt: '', tools: [], approval: false },
      { id: 's3', kind: 'action', title: 'Summarise what changed', prompt: 'Write changes.md describing each change.', tools: ['Files'], approval: false },
    ],
  },
]

async function useTemplate(t: (typeof templates)[number]) {
  if (!live.value) return router.push('/automations/au1')
  const a = await api.post<Automation>('/automations', { name: t.title, trigger: t.trigger, steps: t.steps, enabled: !t.trigger.startsWith('On') })
  router.push(`/automations/${a.id}`)
}
async function newAutomation() {
  if (!live.value) return router.push('/automations/au1')
  router.push('/automations/new')
}
async function setEnabled(a: Automation, enabled: boolean) {
  if (!live.value) return
  try {
    Object.assign(a, await api.patch<Automation>(`/automations/${a.id}`, { enabled }))
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  }
}
async function runNow(a: Automation) {
  if (!live.value) return ui.toast('Automation started (demo) — connect the backend to run it for real', 'info')
  try {
    const r = await api.post<{ automation: Automation; task: Task }>(`/automations/${a.id}/run`)
    Object.assign(a, r.automation)
    tasks.upsert(r.task)
    ui.toast(`Started ${r.task.id}`, 'success')
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  }
}
async function remove(a: Automation) {
  if (!live.value || !confirm(`Delete “${a.name}”?`)) return
  await api.del(`/automations/${a.id}`)
  automations.value = automations.value.filter((x) => x.id !== a.id)
}
</script>

<template>
  <div class="page">
    <PageHeader title="Automations" subtitle="Run agent tasks on a schedule or when something happens." :icon="Workflow">
      <template #actions><span v-if="!live" class="pill">Demo</span><button class="btn btn-primary" @click="newAutomation"><Plus />New automation</button></template>
    </PageHeader>
    <div class="page-body">
      <div class="list" style="border-top: 1px solid var(--border)">
        <div v-if="!automations.length" class="faint" style="padding: 24px 32px">No automations yet. Create one, or start from a template below.</div>
        <div v-for="a in automations" :key="a.id" class="list-row au" @click="router.push(`/automations/${a.id}`)">
          <span class="au-ico"><component :is="trigIcon(a.trigger)" /></span>
          <div class="grow">
            <div style="font-weight: 500">{{ a.name }}</div>
            <div class="faint" style="font-size: 12px">{{ a.trigger }}</div>
          </div>
          <span class="hide-sm row faint" style="font-size: 12px">
            <template v-if="a.lastRun === 'never'">Never run</template>
            <template v-else><NxStatus :status="a.lastRun === 'success' ? 'success' : a.lastRun === 'running' ? 'running' : 'failed'" />{{ a.lastRun === 'running' ? 'Running' : 'Last run' }}</template>
          </span>
          <span class="faint tabular hide-sm runs">{{ a.runs }} runs</span>
          <span class="faint hide-sm next">Next: {{ a.next }}</span>
          <button class="icon-btn icon-btn-sm" title="Run now" aria-label="Run now" @click.stop="runNow(a)"><Play /></button>
          <NxToggle v-model="a.enabled" :label="`Enable ${a.name}`" @click.stop @update:model-value="(v: boolean) => setEnabled(a, v)" />
          <button v-if="live" class="icon-btn icon-btn-sm" title="Delete" aria-label="Delete" @click.stop="remove(a)"><Trash2 /></button>
        </div>
      </div>
      <div class="page-pad">
        <div class="section-label" style="margin-bottom: 10px">Start from a template</div>
        <div class="tpl">
          <button v-for="t in templates" :key="t.title" class="card tcard" @click="useTemplate(t)">
            <Workflow class="ti" />
            <div style="font-weight: 500">{{ t.title }}</div>
            <div class="muted" style="font-size: 12.5px">{{ t.body }}</div>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.au {
  height: 60px;
  padding: 0 var(--sp-8);
  gap: 14px;
}
.au-ico {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: var(--bg-raised);
  border: 1px solid var(--border);
  color: var(--text-secondary);
}
.au-ico svg {
  width: 15px;
  height: 15px;
}
.runs {
  width: 70px;
  text-align: right;
  font-size: 12px;
}
.next {
  width: 120px;
  font-size: 12px;
}
.tpl {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 12px;
}
.tcard {
  text-align: left;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.tcard:hover {
  border-color: var(--border-strong);
}
.ti {
  width: 16px;
  height: 16px;
  color: var(--accent-text);
}
@media (max-width: 768px) {
  .au {
    padding: 0 var(--sp-4);
  }
  .hide-sm {
    display: none !important;
  }
}
</style>
