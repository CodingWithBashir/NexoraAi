<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { CircleCheck, CircleX, Download, Eye, Monitor, MessageSquare, CornerDownRight, LoaderCircle, Link2Off, Sun, Moon } from 'lucide-vue-next'
import PlanCard from '@/components/agent/PlanCard.vue'
import ExecutionTimeline from '@/components/agent/ExecutionTimeline.vue'
import ComputerPanel from '@/components/agent/ComputerPanel.vue'
import MarkdownView from '@/components/agent/MarkdownView.vue'
import NxStatus from '@/components/ui/NxStatus.vue'
import NxLogo from '@/components/ui/NxLogo.vue'
import FileIcon from '@/components/ui/FileIcon.vue'
import { api, apiUrl } from '@/api/client'
import { useUi } from '@/stores/ui'
import type { Task, TaskMessage } from '@/types'

/**
 * Public, read-only replay of a shared task (`/share/:token`). Needs no account: the backend serves the
 * task without owner/approval data and its files from `/api/share/{token}/files/…`.
 */
const route = useRoute()
const ui = useUi()
const token = computed(() => String(route.params.token))
const task = ref<Task | null>(null)
const error = ref('')
const loading = ref(true)
const selectedEvent = ref<string | undefined>()
const view = ref<'task' | 'computer'>('task')

const shareFile = (path: string) => apiUrl(`/share/${encodeURIComponent(token.value)}/files/${path.split('/').map(encodeURIComponent).join('/')}`)

onMounted(async () => {
  try {
    task.value = await api.get<Task>(`/share/${encodeURIComponent(token.value)}`)
    // A replay starts at the beginning so the viewer can step through it.
    selectedEvent.value = task.value.events[0]?.id
    document.title = `${task.value.title} · Shared on Nexora`
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
})

const segments = computed(() => {
  const t = task.value
  if (!t) return []
  const thread = (t.thread ?? []).filter((m, i, all) => !(m.kind === 'summary' && t.status === 'completed' && !all.slice(i + 1).some((x) => x.kind === 'summary')))
  const out: { events: Task['events']; message?: TaskMessage }[] = []
  let from = 0
  for (const m of thread) {
    const at = Math.max(Math.min(m.at ?? t.events.length, t.events.length), from)
    out.push({ events: t.events.slice(from, at), message: m })
    from = at
  }
  out.push({ events: t.events.slice(from) })
  return out
})
function toggleTheme() {
  ui.themePref = ui.theme === 'light' ? 'dark' : 'light'
}
</script>

<template>
  <div class="share-page">
    <header class="sp-top">
      <a href="/" class="brand"><NxLogo :size="20" /><span>Nexora</span></a>
      <span class="pill"><Eye />Read-only replay</span>
      <span class="spacer" />
      <button class="icon-btn" :aria-label="ui.theme === 'light' ? 'Dark theme' : 'Light theme'" @click="toggleTheme"><Moon v-if="ui.theme === 'light'" /><Sun v-else /></button>
      <a href="/" class="btn btn-primary btn-sm">Try Nexora</a>
    </header>

    <div v-if="loading" class="sp-center"><LoaderCircle class="spin" /></div>
    <div v-else-if="!task" class="sp-center">
      <Link2Off class="big" />
      <h1>Replay unavailable</h1>
      <p class="muted">{{ error || 'This link is invalid or was disabled by its owner.' }}</p>
    </div>

    <template v-else>
      <div class="seg-wrap">
        <div class="seg" role="tablist">
          <button :class="{ on: view === 'task' }" @click="view = 'task'"><MessageSquare />Task</button>
          <button :class="{ on: view === 'computer' }" @click="view = 'computer'"><Monitor />Computer</button>
        </div>
      </div>
      <main class="sp-main" :class="`v-${view}`">
        <section class="sp-narr">
          <div class="sp-inner">
            <div class="sp-head">
              <div class="row" style="gap: 8px; flex-wrap: wrap">
                <h1>{{ task.title }}</h1>
                <NxStatus :status="task.status" variant="pill" />
              </div>
              <div class="faint sp-sub">{{ task.model }} · {{ task.createdAt }}<template v-if="task.duration"> · took {{ task.duration }}</template> · {{ task.events.length }} steps</div>
            </div>

            <div class="user-prompt">{{ task.prompt }}</div>
            <PlanCard :steps="task.steps" :planning="false" />

            <div v-if="task.events.length" class="section-label">Execution — click a step to replay it</div>
            <template v-for="(seg, si) in segments" :key="si">
              <ExecutionTimeline v-if="seg.events.length" :events="seg.events" :steps="task.steps" :selected="selectedEvent" @select="(id) => ((selectedEvent = id), (view = 'computer'))" />
              <div v-if="seg.message" class="tmsg" :class="[seg.message.role, seg.message.kind]">
                <template v-if="seg.message.role === 'user'">
                  <div class="tmsg-label faint"><CornerDownRight />{{ seg.message.kind === 'instruction' ? 'Steered by the owner' : 'Follow-up' }}</div>
                  <div class="tmsg-body">{{ seg.message.content }}</div>
                </template>
                <MarkdownView v-else class="summary-md" :source="seg.message.content" />
              </div>
            </template>

            <section v-if="task.status === 'failed' && task.error" class="outcome failed">
              <header class="row"><CircleX class="oi" /><strong>Task failed</strong></header>
              <p>{{ task.error.message }}</p>
            </section>
            <section v-if="task.status === 'completed' && task.result" class="outcome done">
              <header class="row"><CircleCheck class="oi" /><strong>Task completed</strong><span class="spacer" /><span class="faint">{{ task.duration }}</span></header>
              <MarkdownView class="summary-md" :source="task.result.summary" />
              <div v-if="task.result.artifacts.length" class="artifacts">
                <a v-for="a in task.result.artifacts" :key="a.name" class="artifact" :href="shareFile(a.name)" target="_blank" rel="noopener">
                  <FileIcon :type="a.type" :size="18" />
                  <span class="grow"><span class="truncate">{{ a.name }}</span><span class="faint">{{ a.size }}</span></span>
                  <Download class="dl" />
                </a>
              </div>
              <div v-if="task.sources?.length" class="sources">
                <div class="section-label">Sources</div>
                <a v-for="c in task.sources" :key="c.id" :href="c.url" target="_blank" rel="noopener noreferrer" class="src"><span class="n">{{ c.id }}</span><span class="truncate">{{ c.title }}</span><span class="faint">{{ c.domain }}</span></a>
              </div>
            </section>
            <p class="faint sp-foot">Shared from Nexora. Replays show what the agent did; nothing here can be changed.</p>
          </div>
        </section>
        <section class="sp-computer">
          <ComputerPanel :task="task" :selected-event="selectedEvent" :file-url="shareFile" readonly hide-close @select="(id) => (selectedEvent = id ?? task?.events[task.events.length - 1]?.id)" />
        </section>
      </main>
    </template>
  </div>
</template>

<style scoped>
.share-page {
  height: 100dvh;
  display: flex;
  flex-direction: column;
  background: var(--bg);
}
.sp-top {
  height: var(--topbar-h, 52px);
  flex: none;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 16px;
  border-bottom: 1px solid var(--border);
  background: var(--bg-canvas);
}
.brand {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  color: inherit;
  text-decoration: none;
}
.pill svg {
  width: 12px;
  height: 12px;
}
.sp-center {
  flex: 1;
  display: grid;
  place-content: center;
  justify-items: center;
  gap: 8px;
  text-align: center;
  padding: 24px;
}
.sp-center h1 {
  font-size: var(--text-xl);
  margin: 0;
}
.sp-center .big {
  width: 30px;
  height: 30px;
  color: var(--text-faint);
}
.spin {
  animation: spin 0.9s linear infinite;
  color: var(--accent);
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
.sp-main {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 46fr 54fr;
}
.sp-narr {
  overflow: auto;
  border-right: 1px solid var(--border);
}
.sp-inner {
  max-width: var(--chat-max, 760px);
  margin: 0 auto;
  padding: 24px 20px 40px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.sp-head h1 {
  font-size: var(--text-xl);
  margin: 0;
  line-height: 1.3;
}
.sp-sub {
  font-size: var(--text-xs);
  margin-top: 4px;
}
.sp-computer {
  min-height: 0;
}
.user-prompt {
  align-self: flex-end;
  max-width: 88%;
  background: var(--bg-raised);
  border: 1px solid var(--border-subtle);
  border-radius: 16px 16px 4px 16px;
  padding: 10px 14px;
  white-space: pre-wrap;
}
.tmsg.user {
  margin-left: auto;
  max-width: 85%;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
}
.tmsg-label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: var(--text-xs);
}
.tmsg-label svg {
  width: 12px;
  height: 12px;
}
.tmsg-body {
  padding: 8px 12px;
  border-radius: var(--r-lg);
  background: var(--bg-raised);
  border: 1px solid var(--border);
  white-space: pre-wrap;
  font-size: var(--text-sm);
}
.tmsg.instruction .tmsg-body {
  background: var(--accent-soft);
  border-color: var(--accent-soft);
}
.outcome {
  border-radius: var(--r-lg);
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: var(--bg-elevated);
  border: 1px solid var(--border);
}
.outcome p {
  margin: 0;
}
.outcome.done {
  border-color: color-mix(in srgb, var(--success) 40%, transparent);
  background: color-mix(in srgb, var(--success) 6%, var(--bg-elevated));
}
.outcome.failed {
  border-color: color-mix(in srgb, var(--danger) 40%, transparent);
  background: color-mix(in srgb, var(--danger) 6%, var(--bg-elevated));
}
.oi {
  width: 17px;
  height: 17px;
}
.done .oi {
  color: var(--success);
}
.failed .oi {
  color: var(--danger);
}
.artifacts {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 8px;
}
.artifact {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: var(--r-md);
  border: 1px solid var(--border);
  background: var(--bg-canvas);
  color: inherit;
  text-decoration: none;
  min-width: 0;
}
.artifact:hover {
  border-color: var(--accent);
}
.artifact .grow {
  display: flex;
  flex-direction: column;
  min-width: 0;
  font-size: var(--text-sm);
}
.artifact .faint {
  font-size: 11px;
}
.dl {
  width: 14px;
  height: 14px;
  color: var(--text-faint);
}
.sources {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.src {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: var(--text-sm);
  color: inherit;
  text-decoration: none;
  min-width: 0;
}
.src:hover .truncate {
  text-decoration: underline;
}
.src .n {
  flex: none;
  width: 18px;
  height: 18px;
  border-radius: var(--r-full);
  background: var(--accent-soft);
  color: var(--accent-text);
  display: grid;
  place-items: center;
  font-size: 10.5px;
  font-weight: 600;
}
.sp-foot {
  font-size: var(--text-xs);
  text-align: center;
  margin-top: 10px;
}
.seg-wrap {
  display: none;
  padding: 8px 12px;
  border-bottom: 1px solid var(--border);
  flex: none;
}
.seg {
  display: flex;
  padding: 3px;
  border-radius: var(--r-md);
  background: var(--bg-inset);
}
.seg button {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 30px;
  border-radius: var(--r-sm);
  font-size: var(--text-sm);
  color: var(--text-secondary);
}
.seg button svg {
  width: 14px;
  height: 14px;
}
.seg button.on {
  background: var(--bg-raised);
  color: var(--text);
  box-shadow: var(--shadow-sm);
}
@media (max-width: 1099px) {
  .seg-wrap {
    display: block;
  }
  .sp-main {
    grid-template-columns: 1fr;
  }
  .sp-main.v-task .sp-computer,
  .sp-main.v-computer .sp-narr {
    display: none;
  }
  .sp-narr {
    border-right: 0;
  }
}
</style>
