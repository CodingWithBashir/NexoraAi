<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Plus, ListFilter, ArrowUpRight, X, ListTodo, Clock, Cpu, RotateCcw, Download } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import NxStatus from '@/components/ui/NxStatus.vue'
import NxEmpty from '@/components/ui/NxEmpty.vue'
import ApprovalCard from '@/components/agent/ApprovalCard.vue'
import PlanCard from '@/components/agent/PlanCard.vue'
import FileIcon from '@/components/ui/FileIcon.vue'
import MarkdownView from '@/components/agent/MarkdownView.vue'
import { taskFileUrl } from '@/api/client'
import { useTasks } from '@/stores/tasks'
import { useBackend } from '@/stores/backend'
import type { Task, TaskStatus } from '@/types'

const backend = useBackend()
const tasks = useTasks()
const router = useRouter()
const filter = ref<'all' | TaskStatus>('all')
const selectedId = ref<string | null>(window.innerWidth >= 1180 ? 'NX-147' : null)
const selected = computed(() => (selectedId.value ? tasks.byId(selectedId.value) : undefined))

const filters: { id: 'all' | TaskStatus; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'running', label: 'Running' },
  { id: 'awaiting_approval', label: 'Needs approval' },
  { id: 'completed', label: 'Completed' },
  { id: 'failed', label: 'Failed' },
]
const order: { status: TaskStatus; label: string }[] = [
  { status: 'awaiting_approval', label: 'Needs approval' },
  { status: 'planning', label: 'Planning' },
  { status: 'running', label: 'Running' },
  { status: 'queued', label: 'Queued' },
  { status: 'paused', label: 'Paused' },
  { status: 'failed', label: 'Failed' },
  { status: 'completed', label: 'Completed' },
]
const groups = computed(() =>
  order
    .map((g) => ({ ...g, items: tasks.items.filter((t) => t.status === g.status && (filter.value === 'all' || t.status === filter.value)) }))
    .filter((g) => g.items.length),
)
const progress = (t: Task) => `${t.steps.filter((s) => s.status === 'done').length}/${t.steps.length}`

function pick(t: Task) {
  if (window.innerWidth < 1180) router.push(`/tasks/${t.id}`)
  else selectedId.value = t.id
}
</script>

<template>
  <div class="page tasks-page">
    <PageHeader title="Tasks" subtitle="Everything Nexora is doing, has done, or is waiting on you for.">
      <template #actions>
        <button class="btn btn-ghost"><ListFilter />Display</button>
        <button class="btn btn-primary" @click="router.push('/?compose=1')"><Plus />New task</button>
      </template>
    </PageHeader>
    <div class="filters">
      <button v-for="f in filters" :key="f.id" class="chip" :class="{ active: filter === f.id }" @click="filter = f.id">
        {{ f.label }}<span class="count">{{ f.id === 'all' ? tasks.counts.all : tasks.counts[f.id] ?? 0 }}</span>
      </button>
    </div>

    <div class="split">
      <div class="list-pane">
        <NxEmpty v-if="!groups.length" :icon="ListTodo" title="No tasks here" body="Tasks matching this filter will show up here." />
        <section v-for="g in groups" :key="g.status">
          <div class="list-group">
            <NxStatus :status="g.status" />{{ g.label }}<span class="faint">{{ g.items.length }}</span>
          </div>
          <div v-for="t in g.items" :key="t.id" class="list-row task" :class="{ selected: selectedId === t.id }" tabindex="0" @click="pick(t)" @keydown.enter="pick(t)" @dblclick="router.push(`/tasks/${t.id}`)">
            <span class="id mono faint">{{ t.id }}</span>
            <NxStatus :status="t.status" />
            <span class="truncate title">{{ t.title }}</span>
            <span class="tags">
              <span v-for="tag in t.tags" :key="tag" class="tag">{{ tag }}</span>
            </span>
            <span class="spacer" />
            <span class="faint tabular prog">{{ progress(t) }}</span>
            <span class="faint model">{{ t.model }}</span>
            <span class="faint time">{{ t.updatedAt }}</span>
          </div>
        </section>
      </div>

      <aside v-if="selected" class="detail">
        <header class="d-head">
          <span class="mono faint">{{ selected.id }}</span>
          <NxStatus :status="selected.status" variant="pill" />
          <span class="spacer" />
          <RouterLink :to="`/tasks/${selected.id}`" class="btn btn-secondary btn-sm">Open<ArrowUpRight /></RouterLink>
          <button class="icon-btn" aria-label="Close" @click="selectedId = null"><X /></button>
        </header>
        <div class="d-body">
          <h2>{{ selected.title }}</h2>
          <p class="muted prompt">{{ selected.prompt }}</p>
          <div class="d-meta">
            <span class="row"><Cpu />{{ selected.model }}</span>
            <span class="row"><Clock />Started {{ selected.createdAt }}<template v-if="selected.duration"> · {{ selected.duration }}</template></span>
          </div>

          <ApprovalCard v-if="selected.approval" :approval="selected.approval" @approve="tasks.approve(selected.id)" @deny="tasks.deny(selected.id)" />

          <div v-if="selected.error" class="err card">
            <div class="err-title">{{ selected.error.message }}</div>
            <pre>{{ selected.error.detail }}</pre>
            <div class="row"><button class="btn btn-secondary btn-sm" @click="tasks.retry(selected.id)"><RotateCcw />Retry from failed step</button></div>
          </div>

          <div v-if="selected.result" class="res card">
            <div class="section-label">Result</div>
            <MarkdownView class="summary-md" :source="selected.result.summary" />
            <div v-for="a in selected.result.artifacts" :key="a.name" class="artifact">
              <FileIcon :type="a.type" /><span class="grow">{{ a.name }}</span><span class="faint">{{ a.size }}</span><a v-if="backend.online && selected.events.some((e) => e.output !== undefined)" class="icon-btn icon-btn-sm" :href="taskFileUrl(selected.id, a.name)" :download="a.name.split('/').pop()" aria-label="Download"><Download /></a><button v-else class="icon-btn icon-btn-sm" aria-label="Download" disabled title="Only files from tasks run by the backend can be downloaded"><Download /></button>
            </div>
          </div>

          <PlanCard :steps="selected.steps" />
        </div>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.filters {
  display: flex;
  gap: 6px;
  padding: 0 var(--sp-8) 12px;
  border-bottom: 1px solid var(--border);
  overflow-x: auto;
  flex: none;
}
.split {
  flex: 1;
  min-height: 0;
  display: flex;
}
.list-pane {
  flex: 1;
  min-width: 0;
  overflow-y: auto;
}
.list-group {
  padding-left: var(--sp-8);
}
.task {
  padding-left: var(--sp-8);
  padding-right: var(--sp-8);
  height: 40px;
}
.id {
  width: 54px;
  font-size: 12px;
  flex: none;
}
.title {
  font-weight: 500;
  max-width: 46%;
}
.tags {
  display: flex;
  gap: 4px;
}
.prog {
  width: 32px;
  text-align: right;
  font-size: var(--text-xs);
}
.model {
  width: 104px;
  font-size: var(--text-xs);
  text-align: right;
}
.time {
  width: 64px;
  text-align: right;
  font-size: var(--text-xs);
}
.detail {
  width: 420px;
  flex: none;
  border-left: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  background: var(--bg-canvas);
}
.d-head {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 48px;
  padding: 0 10px 0 18px;
  border-bottom: 1px solid var(--border-subtle);
  font-size: 12px;
}
.d-body {
  flex: 1;
  overflow-y: auto;
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.d-body h2 {
  font-size: var(--text-lg);
}
.prompt {
  margin-top: -6px;
}
.d-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  font-size: var(--text-xs);
  color: var(--text-muted);
}
.d-meta svg {
  width: 13px;
  height: 13px;
}
.err {
  border-color: color-mix(in srgb, var(--danger) 40%, transparent);
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.err-title {
  color: var(--danger);
  font-weight: 500;
}
.err pre {
  margin: 0;
  font-family: var(--font-mono);
  font-size: 11.5px;
  background: var(--bg-inset);
  border-radius: var(--r-md);
  padding: 10px;
  overflow-x: auto;
  color: var(--text-secondary);
}
.res {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  border-color: color-mix(in srgb, var(--success) 35%, transparent);
}
.artifact {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 8px;
  border-radius: var(--r-md);
  background: var(--bg-raised);
}
@media (max-width: 1179px) {
  .detail {
    display: none;
  }
}
@media (max-width: 900px) {
  .model,
  .tags {
    display: none;
  }
  .title {
    max-width: none;
  }
}
@media (max-width: 768px) {
  .filters {
    padding: 0 var(--sp-4) 10px;
  }
  .task,
  .list-group {
    padding-left: var(--sp-4);
    padding-right: var(--sp-4);
  }
  .id {
    display: none;
  }
}
</style>
