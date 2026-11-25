<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, Share2, Ellipsis, Pause, Play, Square, RotateCcw, Download, Monitor, MessageSquare, CircleCheck, CircleX, Copy, PanelRight } from 'lucide-vue-next'
import PlanCard from '@/components/agent/PlanCard.vue'
import ExecutionTimeline from '@/components/agent/ExecutionTimeline.vue'
import ApprovalCard from '@/components/agent/ApprovalCard.vue'
import ComputerPanel from '@/components/agent/ComputerPanel.vue'
import PromptComposer from '@/components/agent/PromptComposer.vue'
import NxStatus from '@/components/ui/NxStatus.vue'
import NxEmpty from '@/components/ui/NxEmpty.vue'
import FileIcon from '@/components/ui/FileIcon.vue'
import MarkdownView from '@/components/agent/MarkdownView.vue'
import NxLogo from '@/components/ui/NxLogo.vue'
import { useTasks } from '@/stores/tasks'
import { useBackend } from '@/stores/backend'
import { useUi } from '@/stores/ui'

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
function onSteer(p: { text: string }) {
  ui.toast(`Instruction sent: "${p.text.slice(0, 40)}"`, 'info')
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
          <div class="faint td-sub"><span class="mono">{{ task.id }}</span> · {{ task.model }} · started {{ task.createdAt }}<template v-if="task.duration"> · took {{ task.duration }}</template></div>
        </div>
        <template v-if="['running', 'paused', 'awaiting_approval', 'planning'].includes(task.status)">
          <button v-if="task.status === 'paused'" class="btn btn-ghost btn-sm hide-md" @click="tasks.resume(task.id)"><Play />Resume</button>
          <button v-else class="btn btn-ghost btn-sm hide-md" :disabled="task.status !== 'running'" @click="tasks.pause(task.id)"><Pause />Pause</button>
          <button class="btn btn-ghost btn-sm hide-md" @click="tasks.stop(task.id)"><Square />Stop</button>
        </template>
        <button class="icon-btn" aria-label="Share"><Share2 /></button>
        <button class="icon-btn" aria-label="More"><Ellipsis /></button>
        <button v-if="!computerOpen" class="icon-btn" title="Show computer" aria-label="Show computer" @click="computerOpen = true"><PanelRight /></button>
      </header>

      <div ref="scroller" class="n-scroll">
        <div class="n-inner">
          <div class="user-prompt">{{ task.prompt }}</div>

          <div class="agent-line">
            <span class="av"><NxLogo :size="16" /></span>
            <span v-if="task.status === 'planning'" class="muted">Creating a plan…</span>
            <span v-else class="muted">I'll work through this in {{ task.steps.length }} steps.</span>
          </div>

          <PlanCard :steps="task.steps" :planning="task.status === 'planning'" />

          <div v-if="task.events.length" class="section-label tl-label">Execution</div>
          <ExecutionTimeline :events="task.events" :steps="task.steps" :selected="selectedEvent" @select="(id) => ((selectedEvent = id), (view = 'computer'))" />

          <div v-if="task.status === 'running' && task.live" class="thinking"><span class="dot dot-live" />Working…</div>

          <ApprovalCard v-if="task.approval" :approval="task.approval" @approve="tasks.approve(task.id)" @deny="tasks.deny(task.id)" />

          <section v-if="task.status === 'failed' && task.error" class="outcome failed">
            <header class="row"><CircleX class="oi" /><strong>Task failed</strong><span class="spacer" /><span class="faint">at step 2 of {{ task.steps.length }}</span></header>
            <p>{{ task.error.message }}</p>
            <pre>{{ task.error.detail }}</pre>
            <div class="row">
              <button class="btn btn-primary btn-sm" @click="retryTask"><RotateCcw />Retry from failed step</button>
              <button class="btn btn-secondary btn-sm">Let Nexora fix it</button>
              <button class="btn btn-ghost btn-sm"><Copy />Copy log</button>
            </div>
          </section>

          <section v-if="task.status === 'completed' && task.result" class="outcome done">
            <header class="row"><CircleCheck class="oi" /><strong>Task completed</strong><span class="spacer" /><span class="faint">{{ task.duration }}</span></header>
            <MarkdownView class="summary-md" :source="task.result.summary" />
            <div v-if="task.result.artifacts.length" class="artifacts">
              <div v-for="a in task.result.artifacts" :key="a.name" class="artifact">
                <FileIcon :type="a.type" :size="18" />
                <div class="grow"><div class="truncate">{{ a.name }}</div><div class="faint" style="font-size: 11px">{{ a.size }}</div></div>
                <a v-if="backend.online && task.events.some((e) => e.output !== undefined)" class="icon-btn icon-btn-sm" :href="`/api/tasks/${task.id}/files/${encodeURI(a.name)}`" :download="a.name.split('/').pop()" aria-label="Download"><Download /></a><button v-else class="icon-btn icon-btn-sm" aria-label="Download" disabled title="Only files from tasks run by the backend can be downloaded"><Download /></button>
              </div>
            </div>
          </section>
        </div>
      </div>

      <div class="n-compose">
        <PromptComposer v-model:text="steer" :show-agent="false" :placeholder="task.status === 'completed' ? 'Ask a follow-up or request changes…' : 'Steer the agent — add instructions or corrections…'" @submit="onSteer" />
      </div>
    </section>

    <!-- Right: computer -->
    <section v-if="computerOpen" class="computer-pane">
      <ComputerPanel :task="task" :selected-event="selectedEvent" @close="closeComputer" />
    </section>
  </div>
  <div v-else class="page"><NxEmpty title="Task not found" body="It may have been deleted."><RouterLink to="/tasks" class="btn btn-secondary">Back to tasks</RouterLink></NxEmpty></div>
</template>

<style scoped>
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
