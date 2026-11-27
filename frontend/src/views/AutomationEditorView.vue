<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, Play, Clock, Telescope, FileText, GitFork, Mail, MessageSquare, Plus, X, Save, Bot, Zap, Trash2, LoaderCircle, Eye } from 'lucide-vue-next'
import NxToggle from '@/components/ui/NxToggle.vue'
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
const enabled = ref(true)
type NodeKind = 'trigger' | 'agent' | 'condition' | 'action'
interface FlowNode { id: string; kind: NodeKind; title: string; sub: string; icon: unknown; prompt?: string; tools?: string[]; approval?: boolean }

/* ---------------- demo (offline) ---------------- */
const nodes = ref<FlowNode[]>([
  { id: 'n1', kind: 'trigger', title: 'Every Monday at 09:00', sub: 'Schedule · Africa/Kigali', icon: Clock },
  { id: 'n2', kind: 'agent', title: 'Research competitor pricing', sub: 'Agent step · Nexora Pro', icon: Telescope, prompt: 'Visit the pricing pages of Deskly, Supportly, HelpHub and Ticketo. Extract every plan, price and seat limit. Compare with last week.', tools: ['Browser', 'Python'], approval: false },
  { id: 'n3', kind: 'agent', title: 'Generate digest (Markdown)', sub: 'Agent step · Nexora Flash', icon: FileText, prompt: 'Write a one-page digest with an executive summary first.', tools: ['Files'], approval: false },
  { id: 'n4', kind: 'condition', title: 'If any price changed > 5%', sub: 'Condition', icon: GitFork },
])
const branches: FlowNode[] = [
  { id: 'n5', kind: 'action', title: 'Send email to team', sub: 'Email · 4 recipients', icon: Mail, approval: true },
  { id: 'n6', kind: 'action', title: 'Post to #pricing', sub: 'Slack message', icon: MessageSquare },
]
const model = ref('Nexora Pro')
const demoHistory = ['success', 'success', 'success', 'failed', 'success', 'success', 'success', 'success', 'success', 'success', 'failed', 'success', 'success', 'success']
const allTools = ['Browser', 'Search', 'Python', 'Files', 'Email']

/* ---------------- live (backend) ---------------- */
interface Step { id: string; kind: 'agent' | 'condition' | 'action'; title: string; prompt?: string; tools?: string[]; approval?: boolean }
interface Automation { id: string; name: string; trigger: string; enabled: boolean; steps: Step[]; runs: number; lastRun: string; next?: string; history: string[]; lastTask?: string; prompt?: string }
const live = ref(false)
const a = ref<Automation | null>(null)
const savedJson = ref('')
const saving = ref(false)
const showPrompt = ref(false)
const isNew = computed(() => route.params.id === 'new')
const dirty = computed(() => !!a.value && JSON.stringify({ ...a.value, prompt: undefined }) !== savedJson.value)
const blank = (): Automation => ({
  id: 'new', name: 'Untitled automation', trigger: 'Every Monday 09:00', enabled: true, runs: 0, lastRun: 'never', history: [],
  steps: [{ id: 's1', kind: 'agent', title: 'Do the work', prompt: '', tools: ['Browser', 'Python'], approval: false }],
})
function adopt(x: Automation) {
  a.value = x
  savedJson.value = JSON.stringify({ ...x, prompt: undefined })
  parseTrigger(x.trigger)
}

/* Trigger editor ⇄ trigger text understood by the backend scheduler. */
const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
const repeat = ref<'weekly' | 'daily' | 'weekdays' | 'hourly' | 'interval' | 'event'>('weekly')
const day = ref('Monday')
const time = ref('09:00')
const every = ref(15)
function parseTrigger(t: string) {
  const s = t.toLowerCase()
  const hm = /(\d{1,2}):(\d{2})/.exec(s)
  if (hm) time.value = `${hm[1].padStart(2, '0')}:${hm[2]}`
  const m = /every\s+(\d+)\s*(minute|min|hour)/.exec(s)
  if (m) {
    repeat.value = 'interval'
    every.value = Number(m[1]) * (m[2].startsWith('hour') ? 60 : 1)
  } else if (/every\s+hour|hourly/.test(s)) repeat.value = 'hourly'
  else if (s.includes('weekday')) repeat.value = 'weekdays'
  else if (DAYS.some((d) => s.includes(d.toLowerCase()))) {
    repeat.value = 'weekly'
    day.value = DAYS.find((d) => s.includes(d.toLowerCase()))!
  } else if (s.includes('daily') || s.includes('every day')) repeat.value = 'daily'
  else repeat.value = 'event'
}
const triggerText = computed(() => {
  switch (repeat.value) {
    case 'weekly': return `Every ${day.value} ${time.value}`
    case 'daily': return `Daily ${time.value}`
    case 'weekdays': return `Weekdays ${time.value}`
    case 'hourly': return 'Every hour'
    case 'interval': return `Every ${Math.max(5, every.value)} minutes`
    default: return 'On demand (Run now)'
  }
})
/** Only user edits rewrite the trigger (keeps custom text such as “New email from …” intact on load). */
function applyTrigger() {
  if (a.value) a.value.trigger = triggerText.value
}

const kindIcon = { trigger: Clock, agent: Bot, condition: GitFork, action: Zap }
const liveNodes = computed<FlowNode[]>(() =>
  a.value
    ? [
        { id: 'trigger', kind: 'trigger', title: a.value.trigger, sub: repeat.value === 'event' ? 'Runs when you press Run now' : `Schedule · next ${a.value.next ?? '—'}`, icon: Clock },
        ...a.value.steps.map((s) => ({ id: s.id, kind: s.kind, title: s.title || 'Untitled step', sub: s.kind === 'agent' ? `Agent step${s.tools?.length ? ' · ' + s.tools.join(', ') : ''}` : s.kind === 'condition' ? 'Condition — later steps run only if it holds' : 'Action', icon: kindIcon[s.kind], approval: s.approval })),
      ]
    : [],
)
const selId = ref('n2')
const sel = computed(() => (live.value ? liveNodes.value.find((n) => n.id === selId.value) : [...nodes.value, ...branches].find((n) => n.id === selId.value)))
const selStep = computed(() => a.value?.steps.find((s) => s.id === selId.value))
function addStep(after: number) {
  if (!a.value) return
  const id = 's' + Date.now().toString(36)
  a.value.steps.splice(after, 0, { id, kind: 'agent', title: 'New step', prompt: '', tools: [], approval: false })
  selId.value = id
}
function removeStep(id: string) {
  if (!a.value) return
  a.value.steps = a.value.steps.filter((s) => s.id !== id)
  selId.value = ''
}
function toggleTool(t: string) {
  const target = live.value ? selStep.value : sel.value
  if (!target) return
  target.tools ??= []
  const i = target.tools.indexOf(t)
  if (i >= 0) target.tools.splice(i, 1)
  else target.tools.push(t)
}
async function save(): Promise<boolean> {
  if (!live.value) {
    ui.toast('Saved (demo)', 'success')
    return true
  }
  if (!a.value) return false
  saving.value = true
  try {
    const body = { name: a.value.name, trigger: a.value.trigger, enabled: a.value.enabled, steps: a.value.steps }
    if (isNew.value) {
      const created = await api.post<Automation>('/automations', body)
      adopt(created)
      router.replace(`/automations/${created.id}`)
    } else adopt(await api.put<Automation>(`/automations/${a.value.id}`, body))
    ui.toast('Automation saved', 'success')
    return true
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
    return false
  } finally {
    saving.value = false
  }
}
async function runNow() {
  if (!live.value) return ui.toast('Automation started — see Tasks', 'success')
  if ((dirty.value || isNew.value) && !(await save())) return
  try {
    const r = await api.post<{ automation: Automation; task: Task }>(`/automations/${a.value!.id}/run`)
    adopt(r.automation)
    tasks.upsert(r.task)
    ui.toast(`Running as ${r.task.id}`, 'success')
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  }
}
const lastTask = computed(() => (a.value?.lastTask ? tasks.byId(a.value.lastTask) : undefined))
watch(
  () => lastTask.value?.status,
  async (st) => {
    // Pull the folded-in run history once the run finishes.
    if (live.value && a.value && !isNew.value && (st === 'completed' || st === 'failed') && a.value.lastRun === 'running' && !dirty.value) adopt(await api.get<Automation>(`/automations/${a.value.id}`))
  },
)
const history = computed(() => (live.value ? (a.value?.history ?? []) : demoHistory))

onMounted(async () => {
  if (!backend.checked) await backend.connect()
  if (!backend.online) return
  try {
    adopt(isNew.value ? blank() : await api.get<Automation>(`/automations/${route.params.id}`))
    if (isNew.value) savedJson.value = ''
    live.value = true
    enabled.value = a.value!.enabled
    selId.value = a.value!.steps[0]?.id ?? 'trigger'
  } catch {
    ui.toast('Automation not found', 'error')
    router.replace('/automations')
  }
})
watch(enabled, (v) => a.value && (a.value.enabled = v))
</script>

<template>
  <div class="ae">
    <header class="ae-head">
      <button class="icon-btn" aria-label="Back" @click="router.push('/automations')"><ArrowLeft /></button>
      <div class="grow">
        <input v-if="live && a" v-model="a.name" class="name" aria-label="Automation name" />
        <input v-else class="name" value="Weekly competitor digest" aria-label="Automation name" />
        <div v-if="live && a" class="faint" style="font-size: 12px">
          <template v-if="a.lastRun === 'never'">Never run</template>
          <template v-else>{{ a.runs }} run{{ a.runs === 1 ? '' : 's' }} · last {{ a.lastRun }}<template v-if="a.lastTask"> · <RouterLink :to="`/tasks/${a.lastTask}`">{{ a.lastTask }}</RouterLink></template></template>
          <template v-if="dirty"> · <span style="color: var(--warning)">unsaved changes</span></template>
        </div>
        <div v-else class="faint" style="font-size: 12px">Last run Mon 09:00 · 3m 40s · success</div>
      </div>
      <label class="row muted en"><NxToggle v-model="enabled" label="Enabled" />{{ enabled ? 'Enabled' : 'Disabled' }}</label>
      <button class="btn btn-secondary btn-sm hide-sm" :disabled="saving || (live && !dirty && !isNew)" @click="save"><LoaderCircle v-if="saving" class="spin" /><Save v-else />Save</button>
      <button class="btn btn-primary btn-sm" :disabled="lastTask && ['running', 'planning', 'queued'].includes(lastTask.status)" @click="runNow"><Play />Run now</button>
    </header>

    <div class="ae-body">
      <div class="canvas">
        <div v-if="live" class="flow">
          <template v-for="(n, i) in liveNodes" :key="n.id">
            <button class="node" :class="[n.kind, { sel: selId === n.id }]" @click="selId = n.id">
              <span class="n-ico"><component :is="n.icon" /></span>
              <span class="grow"><span class="n-title">{{ n.title }}</span><span class="n-sub faint">{{ n.sub }}</span></span>
              <span v-if="n.approval" class="pill pill-warning" style="height: 18px; font-size: 10.5px">approval</span>
              <span class="n-kind">{{ n.kind }}</span>
            </button>
            <div class="edge"><button class="add" title="Add a step here" aria-label="Add step" @click="addStep(i)"><Plus /></button></div>
          </template>
          <button class="btn btn-ghost btn-sm" style="align-self: center" @click="showPrompt = !showPrompt"><Eye />{{ showPrompt ? 'Hide' : 'Preview' }} the task prompt</button>
          <pre v-if="showPrompt" class="prompt-preview">{{ a?.prompt && !dirty ? a.prompt : 'Save to refresh the preview.' }}</pre>
        </div>
        <div v-else class="flow">
          <template v-for="(n, i) in nodes" :key="n.id">
            <button class="node" :class="[n.kind, { sel: selId === n.id }]" @click="selId = n.id">
              <span class="n-ico"><component :is="n.icon" /></span>
              <span class="grow"><span class="n-title">{{ n.title }}</span><span class="n-sub faint">{{ n.sub }}</span></span>
              <span class="n-kind">{{ n.kind }}</span>
            </button>
            <div v-if="i < nodes.length - 1" class="edge"><button class="add" aria-label="Add step"><Plus /></button></div>
          </template>
          <div class="branch-edge"><span>Yes</span><span>No</span></div>
          <div class="branches">
            <button v-for="b in branches" :key="b.id" class="node action" :class="{ sel: selId === b.id }" @click="selId = b.id">
              <span class="n-ico"><component :is="b.icon" /></span>
              <span class="grow"><span class="n-title">{{ b.title }}</span><span class="n-sub faint">{{ b.sub }}</span></span>
              <span v-if="b.approval" class="pill pill-warning" style="height: 18px; font-size: 10.5px">approval</span>
            </button>
          </div>
        </div>
        <div class="runs">
          <span class="faint" style="font-size: 12px">Run history</span>
          <span v-if="!history.length" class="faint" style="font-size: 12px">· no runs yet</span>
          <span v-for="(h, i) in history" :key="i" class="run" :class="h" :title="h" />
        </div>
      </div>

      <aside v-if="sel" class="inspector">
        <header class="i-head"><span class="n-ico sm"><component :is="sel.icon" /></span><span class="card-title grow truncate">{{ sel.title }}</span><button class="icon-btn icon-btn-sm" aria-label="Close" @click="selId = ''"><X /></button></header>
        <div class="i-body">
          <template v-if="live && selStep">
            <div class="field"><label for="lt">Step</label><input id="lt" v-model="selStep.title" class="input" /></div>
            <div class="field"><label for="lk">Type</label>
              <select id="lk" v-model="selStep.kind" class="select"><option value="agent">Agent step</option><option value="condition">Condition</option><option value="action">Action</option></select>
            </div>
            <div class="field"><label for="lp">{{ selStep.kind === 'condition' ? 'Details (optional)' : 'Instructions' }}</label><textarea id="lp" v-model="selStep.prompt" class="textarea" rows="6" :placeholder="selStep.kind === 'condition' ? 'How to check it' : 'What should Nexora do in this step?'" /></div>
            <div v-if="selStep.kind === 'agent'" class="field">
              <span class="label">Tools</span>
              <div class="tools"><label v-for="t in allTools" :key="t" class="checkbox"><input type="checkbox" :checked="selStep.tools?.includes(t)" @change="toggleTool(t)" />{{ t }}</label></div>
            </div>
            <div class="setting-row" style="padding: 0; border: 0"><div class="meta"><div class="title">Require approval</div><div class="help">The agent asks before doing this.</div></div><div class="control"><NxToggle v-model="selStep.approval" /></div></div>
            <button class="btn btn-ghost btn-sm" style="color: var(--danger); align-self: flex-start" :disabled="(a?.steps.length ?? 0) <= 1" @click="removeStep(selStep.id)"><Trash2 />Remove step</button>
          </template>
          <template v-else-if="live && sel.kind === 'trigger'">
            <div class="field"><label for="lr">Repeat</label>
              <select id="lr" v-model="repeat" @change="applyTrigger" class="select">
                <option value="weekly">Weekly</option><option value="weekdays">Weekdays</option><option value="daily">Daily</option><option value="hourly">Every hour</option><option value="interval">Every N minutes</option><option value="event">Manually (Run now)</option>
              </select>
            </div>
            <div v-if="repeat === 'weekly'" class="field"><label for="ld">Day</label><select id="ld" v-model="day" @change="applyTrigger" class="select"><option v-for="d in DAYS" :key="d">{{ d }}</option></select></div>
            <div v-if="['weekly', 'daily', 'weekdays'].includes(repeat)" class="field"><label for="ltm">Time (server time)</label><input id="ltm" v-model="time" @change="applyTrigger" type="time" class="input" /></div>
            <div v-if="repeat === 'interval'" class="field"><label for="le">Minutes</label><input id="le" v-model.number="every" @change="applyTrigger" type="number" min="5" step="5" class="input" /></div>
            <p class="faint" style="font-size: 12px; line-height: 1.5">The scheduler checks every 30 seconds while the backend runs. Each run is a normal agent task, so you get a replay, files and notifications.</p>
          </template>
          <template v-else-if="sel.kind === 'agent'">
            <div class="field"><label for="ip">Instructions</label><textarea id="ip" v-model="sel.prompt" class="textarea" rows="6" /></div>
            <div class="field"><label for="im">Model</label><select id="im" v-model="model" class="select"><option>Nexora Pro</option><option>Nexora Flash</option><option>Nexora Reason</option></select></div>
            <div class="field">
              <span class="label">Tools</span>
              <div class="tools">
                <label v-for="t in allTools" :key="t" class="checkbox"><input type="checkbox" :checked="sel.tools?.includes(t)" @change="toggleTool(t)" />{{ t }}</label>
              </div>
            </div>
            <div class="setting-row" style="padding: 0; border: 0"><div class="meta"><div class="title">Require approval</div><div class="help">Pause before this step runs.</div></div><div class="control"><NxToggle v-model="sel.approval" /></div></div>
          </template>
          <template v-else-if="sel.kind === 'trigger'">
            <div class="field"><label for="tt">Trigger type</label><select id="tt" class="select"><option>Schedule</option><option>New email</option><option>File added</option><option>Webhook</option></select></div>
            <div class="field"><label for="tc">Repeat</label><select id="tc" class="select"><option>Weekly</option><option>Daily</option><option>Hourly</option><option>Custom (cron)</option></select></div>
            <div class="field"><label for="tw">Day & time</label><input id="tw" class="input" value="Monday 09:00" /></div>
            <div class="field"><label for="tz">Time zone</label><input id="tz" class="input" value="Africa/Kigali (UTC+2)" /></div>
          </template>
          <template v-else-if="sel.kind === 'condition'">
            <div class="field"><label for="cf">Field</label><select id="cf" class="select"><option>max(price_change_pct)</option></select></div>
            <div class="row"><select class="select" style="width: 80px"><option>&gt;</option><option>&lt;</option><option>=</option></select><input class="input" value="5" /><span class="muted">%</span></div>
          </template>
          <template v-else>
            <div class="field"><label for="ar">Recipients</label><input id="ar" class="input" value="growth@nexora.dev, amina@nexora.dev" /></div>
            <div class="field"><label for="as">Subject</label><input id="as" class="input" value="Weekly pricing digest — {{date}}" /></div>
            <div class="setting-row" style="padding: 0; border: 0"><div class="meta"><div class="title">Require approval</div><div class="help">Policy requires approval for email.</div></div><div class="control"><NxToggle :model-value="true" disabled /></div></div>
          </template>
        </div>
      </aside>
    </div>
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
.prompt-preview {
  margin: 0;
  max-width: 520px;
  width: 100%;
  align-self: center;
  padding: 12px 14px;
  border-radius: var(--r-md);
  background: var(--bg-inset);
  border: 1px solid var(--border);
  font-family: var(--font-mono);
  font-size: 11.5px;
  line-height: 1.6;
  white-space: pre-wrap;
  color: var(--text-secondary);
}
.ae {
  display: flex;
  flex-direction: column;
  height: 100%;
}
.ae-head {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px 10px 10px;
  border-bottom: 1px solid var(--border);
  flex: none;
}
.name {
  background: none;
  border: 0;
  outline: none;
  font-size: var(--text-md);
  font-weight: 600;
  width: 100%;
  padding: 0 4px;
  border-radius: 4px;
}
.name:focus {
  background: var(--bg-raised);
}
.en {
  font-size: var(--text-xs);
  margin-right: 6px;
}
.ae-body {
  flex: 1;
  min-height: 0;
  display: flex;
}
.canvas {
  flex: 1;
  min-width: 0;
  overflow: auto;
  position: relative;
  background-color: var(--bg-canvas);
  background-image: radial-gradient(var(--border) 1px, transparent 1px);
  background-size: 18px 18px;
  display: flex;
  flex-direction: column;
}
.flow {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 36px 20px;
}
.node {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 340px;
  max-width: 100%;
  padding: 12px 14px;
  text-align: left;
  background: var(--bg-elevated);
  border: 1px solid var(--border-strong);
  border-radius: var(--r-lg);
  box-shadow: var(--shadow-sm);
  transition: border-color var(--dur-fast), box-shadow var(--dur-fast);
}
.node:hover {
  border-color: var(--text-faint);
}
.node.sel {
  border-color: var(--accent);
  box-shadow: 0 0 0 4px var(--accent-soft);
}
.n-ico {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 9px;
  flex: none;
  background: var(--accent-soft);
  color: var(--accent-text);
}
.n-ico svg {
  width: 15px;
  height: 15px;
}
.n-ico.sm {
  width: 26px;
  height: 26px;
}
.trigger .n-ico {
  background: var(--aqua-soft);
  color: var(--nx-aqua);
}
.condition .n-ico {
  background: var(--warning-soft);
  color: var(--warning);
}
.action .n-ico {
  background: var(--success-soft);
  color: var(--success);
}
.n-title {
  display: block;
  font-weight: 500;
}
.n-sub {
  display: block;
  font-size: 11.5px;
}
.n-kind {
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--text-faint);
}
.edge {
  position: relative;
  height: 44px;
  width: 2px;
  background: var(--border-strong);
}
.add {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--bg-elevated);
  border: 1px solid var(--border-strong);
  color: var(--text-muted);
  opacity: 0;
  transition: opacity var(--dur-fast);
}
.add svg {
  width: 12px;
  height: 12px;
}
.edge:hover .add {
  opacity: 1;
}
.branch-edge {
  width: 400px;
  max-width: 90%;
  height: 40px;
  border: 2px solid var(--border-strong);
  border-bottom: 0;
  border-radius: 12px 12px 0 0;
  margin-top: 22px;
  position: relative;
  display: flex;
  justify-content: space-between;
}
.branch-edge::before {
  content: '';
  position: absolute;
  left: 50%;
  top: -24px;
  height: 22px;
  width: 2px;
  background: var(--border-strong);
}
.branch-edge span {
  font-size: 10.5px;
  color: var(--text-faint);
  background: var(--bg-canvas);
  padding: 0 4px;
  align-self: flex-start;
  line-height: 16px;
  transform: translate(-50%, 10px);
}
.branch-edge span:last-child {
  transform: translate(50%, 10px);
}
.branches {
  display: flex;
  gap: 20px;
  width: 640px;
  max-width: 100%;
}
.branches .node {
  flex: 1;
  width: auto;
}
.runs {
  display: flex;
  align-items: center;
  gap: 3px;
  padding: 10px 18px;
  border-top: 1px solid var(--border);
  background: var(--bg-canvas);
  position: sticky;
  bottom: 0;
}
.runs > span:first-child {
  margin-right: 8px;
}
.run {
  width: 10px;
  height: 18px;
  border-radius: 2px;
  background: var(--success);
  opacity: 0.85;
}
.run.failed {
  background: var(--danger);
}
.inspector {
  width: 340px;
  flex: none;
  border-left: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  background: var(--bg-canvas);
}
.i-head {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 48px;
  padding: 0 10px 0 14px;
  border-bottom: 1px solid var(--border-subtle);
}
.i-body {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.tools {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}
@media (max-width: 1099px) {
  .inspector {
    position: fixed;
    right: 0;
    top: 0;
    bottom: 0;
    z-index: var(--z-overlay);
    box-shadow: var(--shadow-lg);
    width: min(360px, 100vw);
  }
}
@media (max-width: 640px) {
  .hide-sm {
    display: none;
  }
  .branches {
    flex-direction: column;
  }
  .branch-edge {
    display: none;
  }
}
</style>
