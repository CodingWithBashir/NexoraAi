<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, Share2, Ellipsis, Pause, Play, Square, RotateCcw, Download, Monitor, MessageSquare, CircleCheck, CircleX, Copy, PanelRight, Link2, Link2Off, Coins, CornerDownRight } from 'lucide-vue-next'
import PlanCard from '@/components/agent/PlanCard.vue'
import ExecutionTimeline from '@/components/agent/ExecutionTimeline.vue'
import ApprovalCard from '@/components/agent/ApprovalCard.vue'
import ComputerPanel from '@/components/agent/ComputerPanel.vue'
import PromptComposer, { type ComposerPayload } from '@/components/agent/PromptComposer.vue'
import NxStatus from '@/components/ui/NxStatus.vue'
import NxEmpty from '@/components/ui/NxEmpty.vue'
import FileIcon from '@/components/ui/FileIcon.vue'
import MarkdownView from '@/components/agent/MarkdownView.vue'
import NxLogo from '@/components/ui/NxLogo.vue'
import { useTasks } from '@/stores/tasks'
import { useBackend } from '@/stores/backend'
import { useUi } from '@/stores/ui'
import { taskFileUrl } from '@/api/client'
import type { TaskMessage } from '@/types'

const route = useRoute()
const router = useRouter()
const backend = useBackend()
const tasks = useTasks()
const ui = useUi()
const task = computed(() => tasks.byId(route.params.id as string))
async function retryTask() {
  if (!task.value) return
  const id = await tasks.retry(task.value.id)
  if (id && id !== task.value.id) router.push(`/tasks/${id}`)
}
const selectedEvent = ref<string | undefined>()
const view = ref<'chat' | 'computer'>('chat')
const computerOpen = ref(true)
const scroller = ref<HTMLElement>()
const steer = ref('')

watch(() => task.value?.events.length, async () => {
  selectedEvent.value = undefined
  await nextTick()
  scroller.value?.scrollTo({ top: scroller.value.scrollHeight, behavior: 'smooth' })
})
watch(() => route.params.id, () => (selectedEvent.value = undefined))

function closeComputer() {
  if (window.innerWidth < 1100) view.value = 'chat'
  else computerOpen.value = false
}
const sending = ref(false)
async function onSteer(p: ComposerPayload) {
  if (!task.value) return
  sending.value = true
  try {
    const mode = await tasks.message(task.value.id, p.text, p.attachments)
    if (backend.online) ui.toast(mode === 'queued' ? 'Instruction queued — the agent will apply it on its next step' : 'Continuing the task with your follow-up', 'success')
  } catch (e) {
    steer.value = p.text
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  } finally {
    sending.value = false
  }
}

/** Timeline split into segments with the in-task conversation (steering, follow-ups, replies) between them. */
const segments = computed(() => {
  const t = task.value
  if (!t) return []
  const thread = (t.thread ?? []).filter((m, i, all) => {
    // The final summary is shown by the outcome card instead.
    const isLast = !all.slice(i + 1).some((x) => x.kind === 'summary')
    return !(m.kind === 'summary' && isLast && t.status === 'completed')
  })
  const out: { events: typeof t.events; message?: TaskMessage }[] = []
  let from = 0
  for (const m of thread) {
    const at = Math.min(m.at ?? t.events.length, t.events.length)
    out.push({ events: t.events.slice(from, Math.max(at, from)), message: m })
    from = Math.max(at, from)
  }
  out.push({ events: t.events.slice(from) })
  return out
})

const usageText = computed(() => {
  const u = task.value?.usage
  if (!u || !(u.inputTokens + u.outputTokens)) return ''
  const tok = u.inputTokens + u.outputTokens
  const k = tok >= 1000 ? (tok / 1000).toFixed(tok >= 10000 ? 0 : 1) + 'k' : String(tok)
  return `${k} tokens${u.cost ? ` · $${u.cost < 0.01 ? u.cost.toFixed(4) : u.cost.toFixed(2)}` : ''}`
})
const isReal = computed(() => !!task.value?.events.some((e) => e.output !== undefined))
const fileHref = (name: string) => (task.value ? taskFileUrl(task.value.id, name) : '#')

/* ---- Share ---- */
const shareOpen = ref(false)
const shareUrl = ref('')
async function openShare() {
  if (!task.value) return
  shareOpen.value = !shareOpen.value
  if (!shareOpen.value) return
  shareUrl.value = task.value.shareToken ? `${location.origin}/share/${task.value.shareToken}` : ''
}
async function createShare() {
  if (!task.value) return
  try {
    shareUrl.value = await tasks.share(task.value.id)
    await copyShare()
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  }
}
async function copyShare() {
  try {
    await navigator.clipboard.writeText(shareUrl.value)
    ui.toast('Replay link copied', 'success')
  } catch {
    ui.toast('Link created — copy it from the box', 'info')
  }
}
async function revokeShare() {
  if (!task.value) return
  await tasks.unshare(task.value.id)
  shareUrl.value = ''
  ui.toast('Link disabled — it no longer works', 'info')
}
async function copyLog() {
  const t = task.value
  if (!t) return
  const log = t.events.map((e) => `[${e.time}] ${e.label}${e.detail ? ' ' + e.detail : ''}${e.output ? '\n' + e.output : ''}`).join('\n')
  await navigator.clipboard.writeText(`${t.error?.message ?? ''}\n${t.error?.detail ?? ''}\n\n${log}`).catch(() => {})
  ui.toast('Log copied', 'success')
}
async function letNexoraFix() {
  const t = task.value
  if (!t) return
  await onSteer({ text: `The task failed with: ${t.error?.message ?? 'an error'}. Diagnose the cause, fix it and finish the original request.`, model: '', agent: true, mode: 'auto', attachments: [] })
}
</script>

<template>
  <div v-if="task" class="td" :class="[`v-${view}`, { 'no-computer': !computerOpen }]">
    <div class="seg-wrap">
      <div class="seg" role="tablist">
        <button :class="{ on: view === 'chat' }" @click="view = 'chat'"><MessageSquare />Task</button>
        <button :class="{ on: view === 'computer' }" @click="view = 'computer'"><Monitor />Computer</button>
      </div>
    </div>

    <!-- Left: narrative -->
    <section class="narrative">
      <header class="td-head">
        <button class="icon-btn" aria-label="Back to tasks" @click="router.push('/tasks')"><ArrowLeft /></button>
        <div class="grow td-title-wrap">
          <div class="row" style="gap: 8px">
            <h1 class="truncate">{{ task.title }}</h1>
            <NxStatus :status="task.status" variant="pill" />
          </div>
          <div class="faint td-sub"><span class="mono">{{ task.id }}</span> · {{ task.model }} · started {{ task.createdAt }}<template v-if="task.duration"> · took {{ task.duration }}</template><span v-if="usageText" class="usage" title="Tokens and estimated cost for this task"><Coins />{{ usageText }}</span></div>
        </div>
        <template v-if="['running', 'paused', 'awaiting_approval', 'planning'].includes(task.status)">
          <button v-if="task.status === 'paused'" class="btn btn-ghost btn-sm hide-md" @click="tasks.resume(task.id)"><Play />Resume</button>
          <button v-else class="btn btn-ghost btn-sm hide-md" :disabled="task.status !== 'running'" @click="tasks.pause(task.id)"><Pause />Pause</button>
          <button class="btn btn-ghost btn-sm hide-md" @click="tasks.stop(task.id)"><Square />Stop</button>
        </template>
        <div class="share-wrap">
          <button class="icon-btn" :class="{ on: shareOpen || task.shareToken }" title="Share a read-only replay" aria-label="Share" @click="openShare"><Share2 /></button>
          <div v-if="shareOpen" class="menu share-pop" role="dialog" aria-label="Share task">
            <strong>Share replay</strong>
            <p class="muted">Anyone with the link can watch a read-only replay of this task: plan, steps, outputs and result. No sign-in needed.</p>
            <template v-if="!backend.online"><p class="faint">Connect the backend to create links.</p></template>
            <template v-else-if="shareUrl">
              <div class="share-row"><input class="input" :value="shareUrl" readonly aria-label="Replay link" @focus="($event.target as HTMLInputElement).select()" /><button class="btn btn-secondary btn-sm" @click="copyShare"><Copy />Copy</button></div>
              <button class="btn btn-ghost btn-sm danger-text" @click="revokeShare"><Link2Off />Disable link</button>
            </template>
            <button v-else class="btn btn-primary btn-sm" @click="createShare"><Link2 />Create link</button>
          </div>
        </div>
        <button class="icon-btn" aria-label="More"><Ellipsis /></button>
        <button v-if="!computerOpen" class="icon-btn" title="Show computer" aria-label="Show computer" @click="computerOpen = true"><PanelRight /></button>
      </header>

      <div ref="scroller" class="n-scroll">
        <div class="n-inner">
          <div class="user-prompt">{{ task.prompt }}</div>
          <div v-if="task.attachments?.length" class="t-atts">
            <span v-for="a in task.attachments" :key="a.id ?? a.name" class="t-att"><FileIcon :type="a.type" :size="13" />{{ a.name }}<span class="faint">{{ a.size }}</span></span>
          </div>

          <div class="agent-line">
            <span class="av"><NxLogo :size="16" /></span>
            <span v-if="task.status === 'planning'" class="muted">Creating a plan…</span>
            <span v-else class="muted">I'll work through this in {{ task.steps.length }} steps.</span>
          </div>

          <PlanCard :steps="task.steps" :planning="task.status === 'planning'" />

          <div v-if="task.events.length" class="section-label tl-label">Execution</div>
          <template v-for="(seg, si) in segments" :key="si">
            <ExecutionTimeline v-if="seg.events.length" :events="seg.events" :steps="task.steps" :selected="selectedEvent" @select="(id) => ((selectedEvent = id), (view = 'computer'))" />
            <div v-if="seg.message" class="tmsg" :class="[seg.message.role, seg.message.kind]">
              <template v-if="seg.message.role === 'user'">
                <div class="tmsg-label faint"><CornerDownRight />{{ seg.message.kind === 'instruction' ? 'You steered the agent' : 'Follow-up' }} · {{ seg.message.time.slice(0, 5) }}</div>
                <div class="tmsg-body">{{ seg.message.content }}</div>
              </template>
              <template v-else>
                <div class="agent-line"><span class="av"><NxLogo :size="16" /></span><span class="muted">Result · {{ seg.message.time.slice(0, 5) }}</span></div>
                <MarkdownView class="summary-md" :source="seg.message.content" />
              </template>
            </div>
          </template>

          <div v-if="task.status === 'running' && task.live" class="thinking"><span class="dot dot-live" />Working…</div>

          <ApprovalCard v-if="task.approval" :approval="task.approval" @approve="tasks.approve(task.id)" @deny="tasks.deny(task.id)" />

          <section v-if="task.status === 'failed' && task.error" class="outcome failed">
            <header class="row"><CircleX class="oi" /><strong>Task failed</strong><span class="spacer" /><span class="faint">at step 2 of {{ task.steps.length }}</span></header>
            <p>{{ task.error.message }}</p>
            <pre>{{ task.error.detail }}</pre>
            <div class="row">
              <button class="btn btn-primary btn-sm" @click="retryTask"><RotateCcw />Retry from failed step</button>
              <button class="btn btn-secondary btn-sm" :disabled="!backend.online || sending" @click="letNexoraFix">Let Nexora fix it</button>
              <button class="btn btn-ghost btn-sm" @click="copyLog"><Copy />Copy log</button>
            </div>
          </section>

          <section v-if="task.status === 'completed' && task.result" class="outcome done">
            <header class="row"><CircleCheck class="oi" /><strong>Task completed</strong><span class="spacer" /><span class="faint">{{ task.duration }}</span></header>
            <MarkdownView class="summary-md" :source="task.result.summary" />
            <div v-if="task.result.artifacts.length" class="artifacts">
              <div v-for="a in task.result.artifacts" :key="a.name" class="artifact">
                <FileIcon :type="a.type" :size="18" />
                <div class="grow"><div class="truncate">{{ a.name }}</div><div class="faint" style="font-size: 11px">{{ a.size }}</div></div>
                <a v-if="backend.online && isReal" class="icon-btn icon-btn-sm" :href="fileHref(a.name)" :download="a.name.split('/').pop()" aria-label="Download"><Download /></a><button v-else class="icon-btn icon-btn-sm" aria-label="Download" disabled title="Only files from tasks run by the backend can be downloaded"><Download /></button>
              </div>
            </div>
            <div v-if="task.sources?.length" class="t-sources">
              <div class="section-label">Sources</div>
              <a v-for="c in task.sources" :key="c.id" class="t-src" :href="c.url" target="_blank" rel="noopener noreferrer">
                <span class="t-src-n">{{ c.id }}</span>
                <span class="grow"><span class="truncate t-src-title">{{ c.title }}</span><span class="faint truncate">{{ c.domain }}</span></span>
              </a>
            </div>
          </section>
        </div>
      </div>

      <div class="n-compose">
        <PromptComposer
          v-model:text="steer"
          :show-agent="false"
          :placeholder="['completed', 'failed'].includes(task.status) ? 'Ask a follow-up or request changes…' : 'Steer the agent — add instructions or corrections…'"
          @submit="onSteer"
        />
      </div>
    </section>

    <!-- Right: computer -->
    <section v-if="computerOpen" class="computer-pane">
      <ComputerPanel :task="task" :selected-event="selectedEvent" @close="closeComputer" @select="(id) => (selectedEvent = id)" />
    </section>
  </div>
  <div v-else class="page"><NxEmpty title="Task not found" body="It may have been deleted."><RouterLink to="/tasks" class="btn btn-secondary">Back to tasks</RouterLink></NxEmpty></div>
</template>

<style scoped>
.usage {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  margin-left: 8px;
}
.usage svg {
  width: 12px;
  height: 12px;
}
.share-wrap {
  position: relative;
}
.icon-btn.on {
  color: var(--accent-text);
}
.share-pop {
  position: absolute;
  right: 0;
  top: calc(100% + 6px);
  width: 340px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  z-index: var(--z-overlay);
  font-size: var(--text-sm);
}
.share-pop p {
  margin: 0;
  line-height: 1.5;
}
.share-row {
  display: flex;
  gap: 6px;
}
.share-row .input {
  flex: 1;
  min-width: 0;
  font-size: var(--text-xs);
}
.danger-text {
  color: var(--danger);
  align-self: flex-start;
}
.t-atts {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  justify-content: flex-end;
  margin-top: -6px;
}
.t-att {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 8px;
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  font-size: var(--text-xs);
  background: var(--bg-raised);
}
.tmsg {
  margin: 4px 0 8px;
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
  border-color: var(--accent-soft);
  background: var(--accent-soft);
}
.tmsg.assistant {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.t-sources {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-top: 6px;
}
.t-src {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 8px;
  border-radius: var(--r-md);
  text-decoration: none;
  color: inherit;
  min-width: 0;
}
.t-src:hover {
  background: var(--bg-hover);
}
.t-src .grow {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.t-src-title {
  font-size: var(--text-sm);
}
.t-src .faint {
  font-size: var(--text-xs);
}
.t-src-n {
  flex: none;
  width: 20px;
  height: 20px;
  border-radius: var(--r-full);
  background: var(--accent-soft);
  color: var(--accent-text);
  display: grid;
  place-items: center;
  font-size: 11px;
  font-weight: 600;
}
.td {
  display: grid;
  grid-template-columns: minmax(0, 46fr) minmax(0, 54fr);
  height: 100%;
  min-height: 0;
}
.td.no-computer {
  grid-template-columns: 1fr;
}
.narrative {
  display: flex;
  flex-direction: column;
  min-height: 0;
  border-right: 1px solid var(--border-subtle);
}
.td-head {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 10px 10px 10px 10px;
  border-bottom: 1px solid var(--border-subtle);
  flex: none;
}
.td-title-wrap {
  padding: 0 6px;
}
.td-head h1 {
  font-size: var(--text-md);
}
.td-sub {
  font-size: 11.5px;
  margin-top: 2px;
}
.seg-wrap {
  display: none;
  padding: 10px 14px;
  border-bottom: 1px solid var(--border-subtle);
  flex: none;
}
.seg {
  display: flex;
  padding: 3px;
  border-radius: var(--r-md);
  background: var(--bg-raised);
  border: 1px solid var(--border);
}
.seg button {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 28px;
  border-radius: var(--r-sm);
  font-weight: 500;
  font-size: var(--text-xs);
  color: var(--text-muted);
}
.seg button svg {
  width: 14px;
  height: 14px;
}
.seg button.on {
  background: var(--bg-elevated);
  color: var(--text);
  box-shadow: var(--shadow-sm);
}
.n-scroll {
  flex: 1;
  overflow-y: auto;
  min-height: 0;
}
.n-inner {
  max-width: 720px;
  margin: 0 auto;
  padding: 20px 22px 24px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.user-prompt {
  align-self: flex-end;
  max-width: 88%;
  background: var(--bg-raised);
  border: 1px solid var(--border-subtle);
  border-radius: 16px 16px 4px 16px;
  padding: 10px 14px;
  font-size: var(--text-md);
}
.agent-line {
  display: flex;
  align-items: center;
  gap: 10px;
}
.av {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 8px;
  background: var(--bg-raised);
  border: 1px solid var(--border);
}
.tl-label {
  margin-top: 6px;
  margin-bottom: -6px;
}
.thinking {
  display: flex;
  align-items: center;
  gap: 10px;
  color: var(--text-muted);
  font-size: var(--text-sm);
  padding-left: 2px;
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
.done .oi { color: var(--success); }
.failed .oi { color: var(--danger); }
.outcome pre {
  margin: 0;
  padding: 10px 12px;
  border-radius: var(--r-md);
  background: var(--bg-inset);
  border: 1px solid var(--border);
  font-family: var(--font-mono);
  font-size: 11.5px;
  line-height: 1.6;
  overflow-x: auto;
  color: var(--text-secondary);
}
.artifacts {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
  gap: 8px;
}
.artifact {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 8px 8px 10px;
  border-radius: var(--r-md);
  border: 1px solid var(--border);
  background: var(--bg-raised);
}
.n-compose {
  flex: none;
  padding: 0 18px 14px;
  max-width: 756px;
  width: 100%;
  margin: 0 auto;
}
.computer-pane {
  min-height: 0;
  padding: 12px;
  background: var(--bg);
}
@media (max-width: 1099px) {
  .td {
    display: flex;
    flex-direction: column;
  }
  .narrative,
  .computer-pane {
    flex: 1;
  }
  .seg-wrap {
    display: block;
  }
  .computer-pane {
    display: none;
  }
  .v-computer .narrative {
    display: none;
  }
  .v-computer .computer-pane {
    display: block;
  }
  .hide-md {
    display: none;
  }
}
</style>
