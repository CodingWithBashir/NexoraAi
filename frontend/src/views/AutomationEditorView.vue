<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowLeft, Play, Clock, Telescope, FileText, GitFork, Mail, MessageSquare, Plus, X, Save } from 'lucide-vue-next'
import NxToggle from '@/components/ui/NxToggle.vue'
import { useUi } from '@/stores/ui'

const router = useRouter()
const ui = useUi()
const enabled = ref(true)
type NodeKind = 'trigger' | 'agent' | 'condition' | 'action'
interface FlowNode { id: string; kind: NodeKind; title: string; sub: string; icon: unknown; prompt?: string; tools?: string[]; approval?: boolean }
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
const selId = ref('n2')
const sel = computed(() => [...nodes.value, ...branches].find((n) => n.id === selId.value))
const model = ref('Nexora Pro')
const history = ['success', 'success', 'success', 'failed', 'success', 'success', 'success', 'success', 'success', 'success', 'failed', 'success', 'success', 'success']
const allTools = ['Browser', 'Python', 'Files', 'Email', 'Search']
function toggleTool(t: string) {
  if (!sel.value) return
  sel.value.tools ??= []
  const i = sel.value.tools.indexOf(t)
  if (i >= 0) sel.value.tools.splice(i, 1)
  else sel.value.tools.push(t)
}
</script>

<template>
  <div class="ae">
    <header class="ae-head">
      <button class="icon-btn" aria-label="Back" @click="router.push('/automations')"><ArrowLeft /></button>
      <div class="grow">
        <input class="name" value="Weekly competitor digest" aria-label="Automation name" />
        <div class="faint" style="font-size: 12px">Last run Mon 09:00 · 3m 40s · success</div>
      </div>
      <label class="row muted en"><NxToggle v-model="enabled" label="Enabled" />{{ enabled ? 'Enabled' : 'Disabled' }}</label>
      <button class="btn btn-secondary btn-sm hide-sm"><Save />Save</button>
      <button class="btn btn-primary btn-sm" @click="ui.toast('Automation started — see Tasks', 'success')"><Play />Run now</button>
    </header>

    <div class="ae-body">
      <div class="canvas">
        <div class="flow">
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
          <span v-for="(h, i) in history" :key="i" class="run" :class="h" :title="h" />
        </div>
      </div>

      <aside v-if="sel" class="inspector">
        <header class="i-head"><span class="n-ico sm"><component :is="sel.icon" /></span><span class="card-title grow truncate">{{ sel.title }}</span><button class="icon-btn icon-btn-sm" aria-label="Close" @click="selId = ''"><X /></button></header>
        <div class="i-body">
          <template v-if="sel.kind === 'agent'">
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
