<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { Zap, Sparkles, Brain, Lock, Check, Plus, KeyRound, PlugZap, CircleCheck, CircleX, LoaderCircle, Coins } from 'lucide-vue-next'
import NxToggle from '@/components/ui/NxToggle.vue'
import NxProgress from '@/components/ui/NxProgress.vue'
import { useSettings } from '@/stores/settings'
import { useUi } from '@/stores/ui'
import { useBackend } from '@/stores/backend'
import { useUsage } from '@/stores/usage'
import { api } from '@/api/client'

const s = useSettings()
const ui = useUi()
const tierIcon = { fast: Zap, balanced: Sparkles, reasoning: Brain, local: Lock }
const tierLabel = { fast: 'Fast', balanced: 'Balanced', reasoning: 'Reasoning', local: 'Local' }
const configId = ref('nexora-pro')
const configModel = computed(() => s.models.find((m) => m.id === configId.value))
const backend = useBackend()
const usage = useUsage()

function toggleModel(id: string, enabled: boolean) {
  if (backend.online) api.patch(`/models/${id}`, { enabled }).catch(() => {})
}

/* ---- Model connection: Amazon Bedrock (API key) or any OpenAI-compatible endpoint ---- */
type Kind = 'bedrock' | 'openai'
interface Preset { id: string; name: string; priceInput: number; priceOutput: number }
interface Conn {
  kind: Kind; baseUrl: string; model: string; region: string; source: string | null; configured: boolean
  hasKey: boolean; keyHint: string; priceInput: number; priceOutput: number; customPrices: boolean; provider: string; bedrockPresets: Preset[]
}
const conn = ref<Conn | null>(null)
const form = reactive({ kind: 'bedrock' as Kind, baseUrl: '', model: '', region: 'us-east-1', apiKey: '', priceInput: 0, priceOutput: 0 })
const presets = [
  { label: 'OpenAI', baseUrl: 'https://api.openai.com/v1', model: 'gpt-4o-mini' },
  { label: 'OpenRouter', baseUrl: 'https://openrouter.ai/api/v1', model: 'openai/gpt-4o-mini' },
  { label: 'Groq', baseUrl: 'https://api.groq.com/openai/v1', model: 'llama-3.3-70b-versatile' },
  { label: 'Ollama (local)', baseUrl: 'http://localhost:11434/v1', model: 'llama3.1' },
]
const regions = ['us-east-1', 'us-east-2', 'us-west-2', 'eu-central-1', 'eu-west-1', 'eu-west-3', 'ap-northeast-1', 'ap-south-1', 'ap-southeast-2', 'ca-central-1', 'sa-east-1']
const bedrockModels = ref<{ id: string; name: string }[]>([])
const listing = ref(false)
const listMsg = ref('')
const testing = ref(false)
const saving = ref(false)
const testResult = ref<{ ok: boolean; message: string } | null>(null)
const kindChanged = computed(() => !!conn.value && conn.value.configured && form.kind !== conn.value.kind)
/** Inference-profile prefix must match the region's geography (us./eu./apac.). */
const regionHint = computed(() => {
  if (form.kind !== 'bedrock') return ''
  const geo = form.region.startsWith('eu-') ? 'eu' : form.region.startsWith('ap-') ? 'apac' : 'us'
  const m = form.model.match(/^(us|eu|apac)\./)
  return m && m[1] !== geo ? `This profile is for "${m[1]}" regions; in ${form.region} use the "${geo}." version.` : ''
})
function fill(c: Conn) {
  conn.value = c
  testResult.value = null
  Object.assign(form, {
    kind: c.configured ? c.kind : 'bedrock',
    baseUrl: c.baseUrl ?? '',
    model: c.model || (c.configured ? '' : c.bedrockPresets[0]?.id ?? ''),
    region: c.region || 'us-east-1',
    apiKey: '',
    priceInput: c.priceInput,
    priceOutput: c.priceOutput,
  })
}
async function loadConn() {
  if (!backend.online) return
  fill(await api.get<Conn>('/llm'))
  usage.refresh()
}
onMounted(loadConn)
watch(() => backend.online, loadConn)
function setKind(k: Kind) {
  if (form.kind === k) return
  form.kind = k
  form.apiKey = ''
  testResult.value = null
  if (k === 'bedrock' && !form.model.includes('.')) form.model = conn.value?.bedrockPresets[0]?.id ?? ''
  if (k === 'openai' && form.model.includes('.')) form.model = form.baseUrl ? '' : 'gpt-4o-mini'
}
function pickBedrock(id: string) {
  form.model = id
  const p = conn.value?.bedrockPresets.find((x) => x.id === id)
  if (p && !conn.value?.customPrices) Object.assign(form, { priceInput: p.priceInput, priceOutput: p.priceOutput })
}
const payload = () => ({ kind: form.kind, baseUrl: form.baseUrl, model: form.model, region: form.region, apiKey: form.apiKey || undefined })
const dirty = computed(() => {
  const c = conn.value
  if (!c) return false
  return form.kind !== (c.configured ? c.kind : 'bedrock') || form.baseUrl !== (c.baseUrl ?? '') || form.model !== (c.model ?? '') || form.region !== (c.region || 'us-east-1') || !!form.apiKey || form.priceInput !== c.priceInput || form.priceOutput !== c.priceOutput
})
const canTest = computed(() => (form.kind === 'bedrock' ? !!form.apiKey || (!!conn.value?.hasKey && !kindChanged.value) : !!form.baseUrl))
async function testConn() {
  testing.value = true
  testResult.value = null
  try {
    testResult.value = await api.post<{ ok: boolean; message: string }>('/llm/test', payload(), 60000)
  } catch (e) {
    testResult.value = { ok: false, message: e instanceof Error ? e.message : String(e) }
  } finally {
    testing.value = false
  }
}
async function listModels() {
  listing.value = true
  try {
    const r = await api.post<{ models: { id: string; name: string }[]; message: string }>('/llm/models', payload(), 30000)
    bedrockModels.value = r.models
    listMsg.value = r.message
  } catch (e) {
    listMsg.value = e instanceof Error ? e.message : String(e)
  } finally {
    listing.value = false
  }
}
async function saveConn() {
  saving.value = true
  try {
    const c = conn.value
    const presetPrices = form.kind === 'bedrock' && !c?.customPrices && c?.bedrockPresets.some((p) => p.id === form.model && p.priceInput === form.priceInput && p.priceOutput === form.priceOutput)
    const pricesTouched = !!c && (form.priceInput !== c.priceInput || form.priceOutput !== c.priceOutput) && !presetPrices
    fill(await api.put<Conn>('/llm', { ...payload(), ...(pricesTouched ? { priceInput: form.priceInput, priceOutput: form.priceOutput } : {}) }))
    await backend.connect()
    ui.toast(conn.value?.configured ? 'Model connection saved — new tasks use it' : 'Back to demo mode', 'success')
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  } finally {
    saving.value = false
  }
}
async function disconnect() {
  saving.value = true
  try {
    fill(await api.put<Conn>('/llm', { kind: 'openai', baseUrl: '' }))
    await backend.connect()
    ui.toast('Back to demo mode', 'success')
  } finally {
    saving.value = false
  }
}

/* ---- Budget ---- */
const monthly = computed({ get: () => s.budget.monthlyUsd ?? '', set: (v: number | string) => (s.budget.monthlyUsd = v === '' || v === null ? null : Number(v)) })
const perTask = computed({ get: () => s.budget.perTaskUsd ?? '', set: (v: number | string) => (s.budget.perTaskUsd = v === '' || v === null ? null : Number(v)) })
const fmtTok = (n: number) => (n >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : n >= 1000 ? (n / 1000).toFixed(1) + 'k' : String(n))
</script>

<template>
  <section class="setting-section">
    <h2>Model selection</h2>
    <p class="desc">Choose which models are available in the composer and which one is the default.</p>
    <div class="mgrid">
      <article v-for="m in s.models" :key="m.id" class="card mcard" :class="{ def: s.defaultModel === m.id, sel: configId === m.id, off: !m.enabled }" @click="configId = m.id">
        <div class="row">
          <span class="mi" :class="m.tier"><component :is="tierIcon[m.tier]" /></span>
          <div class="grow">
            <div class="row" style="gap: 6px"><strong style="font-weight: 600">{{ m.name }}</strong><span v-if="s.defaultModel === m.id" class="pill pill-accent" style="height: 18px; font-size: 10.5px">Default</span></div>
            <div class="faint" style="font-size: 11.5px">{{ m.provider }} · {{ tierLabel[m.tier] }}</div>
          </div>
          <NxToggle v-model="m.enabled" size="sm" :label="`Enable ${m.name}`" @click.stop @update:model-value="(v: boolean) => toggleModel(m.id, v)" />
        </div>
        <p class="muted md">{{ m.description }}</p>
        <div class="specs">
          <div><span class="faint">Context</span><b>{{ m.context }}</b></div>
          <div><span class="faint">Speed</span><span class="bars"><i v-for="n in 5" :key="n" :class="{ on: n <= m.speed }" /></span></div>
          <div><span class="faint">Quality</span><span class="bars"><i v-for="n in 5" :key="n" :class="{ on: n <= m.quality }" /></span></div>
          <div><span class="faint">Cost</span><b>{{ m.cost }}</b></div>
        </div>
        <div class="row caps">
          <span v-for="c in m.capabilities" :key="c" class="tag">{{ c }}</span>
          <span class="spacer" />
          <button v-if="s.defaultModel !== m.id" class="btn btn-ghost btn-sm" :disabled="!m.enabled" @click.stop="(s.defaultModel = m.id), ui.toast(`${m.name} is now the default`, 'success')"><Check />Make default</button>
        </div>
      </article>
      <a href="#connection" class="mcard add"><Plus />Add provider or local model</a>
    </div>
  </section>

  <section v-if="configModel" class="setting-section">
    <h2>Configuration · {{ configModel.name }}</h2>
    <p class="desc">Sampling and behaviour for this model. Applies to chat and agent tasks.</p>
    <div class="setting-group">
      <div class="setting-row">
        <div class="meta"><div class="title">Temperature</div><div class="help">Lower is more focused and deterministic.</div></div>
        <div class="control slider"><input v-model.number="s.modelConfig.temperature" type="range" min="0" max="1" step="0.05" aria-label="Temperature" /><span class="tabular val">{{ s.modelConfig.temperature.toFixed(2) }}</span></div>
      </div>
      <div class="setting-row">
        <div class="meta"><div class="title">Top P</div></div>
        <div class="control slider"><input v-model.number="s.modelConfig.topP" type="range" min="0" max="1" step="0.05" aria-label="Top P" /><span class="tabular val">{{ s.modelConfig.topP.toFixed(2) }}</span></div>
      </div>
      <div class="setting-row">
        <div class="meta"><div class="title">Max output tokens</div></div>
        <div class="control"><select v-model.number="s.modelConfig.maxTokens" class="select"><option :value="4096">4,096</option><option :value="8192">8,192</option><option :value="16384">16,384</option><option :value="32768">32,768</option></select></div>
      </div>
      <div class="setting-row">
        <div class="meta"><div class="title">Reasoning effort</div><div class="help">Higher effort thinks longer before acting.</div></div>
        <div class="control seg">
          <button v-for="r in ['low', 'medium', 'high']" :key="r" :class="{ on: s.modelConfig.reasoning === r }" @click="s.modelConfig.reasoning = r">{{ r }}</button>
        </div>
      </div>
      <div class="setting-row"><div class="meta"><div class="title">Stream responses</div></div><div class="control"><NxToggle v-model="s.modelConfig.streaming" label="Stream responses" /></div></div>
      <div class="setting-row col-row">
        <div class="meta"><div class="title">System prompt</div><div class="help">Prepended to every conversation and task.</div></div>
        <textarea v-model="s.modelConfig.systemPrompt" class="textarea" rows="3" />
      </div>
    </div>
  </section>

  <section id="connection" class="setting-section">
    <h2>Model connection</h2>
    <p class="desc">Use an <b>Amazon Bedrock API key</b> (Claude, Nova, Llama and Mistral through your AWS account) or any OpenAI-compatible endpoint (OpenAI, OpenRouter, Groq, a local Ollama or vLLM server). Without one, Nexora runs its built-in demo agent. The key is stored on your server and is never sent back to the browser or shown to the agent.</p>
    <div v-if="!backend.online" class="setting-group"><div class="setting-row"><PlugZap class="kk" /><div class="meta"><div class="title">Backend offline</div><div class="help">Start the Python backend to connect a real model.</div></div></div></div>
    <div v-else-if="conn" class="setting-group">
      <div class="setting-row">
        <PlugZap class="kk" />
        <div class="meta">
          <div class="title">Status</div>
          <div class="help">
            <template v-if="conn.configured && conn.kind === 'bedrock'">Amazon Bedrock · <span class="mono">{{ conn.region }}</span> · <span class="mono">{{ conn.model }}</span></template>
            <template v-else-if="conn.configured">Connected to <span class="mono">{{ conn.baseUrl }}</span> · {{ conn.model }}</template>
            <template v-else>Demo mode, using the scripted agent with no model calls</template>
            <template v-if="conn.source === 'env'"> (from server environment)</template>
          </div>
        </div>
        <div class="control"><span class="pill" :class="conn.configured ? 'pill-success' : ''">{{ conn.configured ? 'Live model' : 'Demo' }}</span></div>
      </div>
      <div class="setting-row">
        <div class="meta"><div class="title">Provider</div></div>
        <div class="control seg" role="tablist" aria-label="Provider">
          <button role="tab" :aria-selected="form.kind === 'bedrock'" :class="{ on: form.kind === 'bedrock' }" @click="setKind('bedrock')">Amazon Bedrock</button>
          <button role="tab" :aria-selected="form.kind === 'openai'" :class="{ on: form.kind === 'openai' }" @click="setKind('openai')">OpenAI-compatible</button>
        </div>
      </div>

      <template v-if="form.kind === 'bedrock'">
        <div class="setting-row">
          <KeyRound class="kk" />
          <div class="meta"><div class="title">Bedrock API key</div><div class="help">{{ conn.hasKey && !kindChanged ? `Saved key ${conn.keyHint}. Leave blank to keep it.` : 'Create one in the AWS console → Amazon Bedrock → API keys.' }}</div></div>
          <div class="control wide"><input v-model="form.apiKey" class="input mono" type="password" autocomplete="off" :placeholder="conn.hasKey && !kindChanged ? conn.keyHint : 'ABSK…'" aria-label="Bedrock API key" /></div>
        </div>
        <div class="setting-row">
          <div class="meta"><div class="title">Region</div><div class="help">Where your key and model access live.</div></div>
          <div class="control wide"><input v-model.trim="form.region" class="input mono" list="nx-regions" spellcheck="false" aria-label="AWS region" /><datalist id="nx-regions"><option v-for="r in regions" :key="r" :value="r" /></datalist></div>
        </div>
        <div class="setting-row col-row">
          <div class="meta"><div class="title">Model</div><div class="help">Newer models need a cross-region inference profile id (for example <span class="mono">us.…</span>). The model must be enabled under Bedrock → Model access.</div></div>
          <div class="row" style="flex-wrap: wrap; gap: 6px">
            <button v-for="p in conn.bedrockPresets" :key="p.id" class="btn btn-secondary btn-sm" :class="{ on: form.model === p.id }" :title="`$${p.priceInput} / $${p.priceOutput} per 1M tokens`" @click="pickBedrock(p.id)">{{ p.name }}</button>
          </div>
          <div class="row" style="gap: 6px">
            <input v-model.trim="form.model" class="input mono grow" list="nx-bedrock-models" placeholder="us.amazon.nova-pro-v1:0" spellcheck="false" aria-label="Bedrock model id" />
            <datalist id="nx-bedrock-models"><option v-for="m in bedrockModels" :key="m.id" :value="m.id">{{ m.name }}</option></datalist>
            <button class="btn btn-ghost btn-sm" :disabled="listing || !canTest" @click="listModels"><LoaderCircle v-if="listing" class="spin" />List my models</button>
          </div>
          <div v-if="regionHint" class="test bad">{{ regionHint }}</div>
          <div v-else-if="listMsg" class="faint" style="font-size: var(--text-xs)">{{ listMsg }}</div>
        </div>
      </template>

      <template v-else>
        <div class="setting-row col-row">
          <div class="meta"><div class="title">Presets</div></div>
          <div class="row" style="flex-wrap: wrap; gap: 6px">
            <button v-for="p in presets" :key="p.label" class="btn btn-secondary btn-sm" :class="{ on: form.baseUrl === p.baseUrl }" @click="(form.baseUrl = p.baseUrl), (form.model = p.model)">{{ p.label }}</button>
          </div>
        </div>
        <div class="setting-row"><div class="meta"><div class="title">Base URL</div><div class="help">Ends in <span class="mono">/v1</span> for most providers.</div></div><div class="control wide"><input v-model.trim="form.baseUrl" class="input mono" placeholder="https://api.openai.com/v1" spellcheck="false" /></div></div>
        <div class="setting-row"><div class="meta"><div class="title">Model</div><div class="help">Must support tool/function calling for agent tasks.</div></div><div class="control wide"><input v-model.trim="form.model" class="input mono" placeholder="gpt-4o-mini" spellcheck="false" /></div></div>
        <div class="setting-row">
          <KeyRound class="kk" />
          <div class="meta"><div class="title">API key</div><div class="help">{{ conn.hasKey && !kindChanged ? `Saved key ${conn.keyHint}. Leave blank to keep it.` : 'Not needed for local servers.' }}</div></div>
          <div class="control wide"><input v-model="form.apiKey" class="input mono" type="password" autocomplete="off" :placeholder="conn.hasKey && !kindChanged ? conn.keyHint : 'sk-…'" /></div>
        </div>
      </template>

      <div class="setting-row"><div class="meta"><div class="title">Price per 1M tokens</div><div class="help">Used for cost tracking and budgets (input / output, USD).<template v-if="form.kind === 'bedrock' && !conn.customPrices"> Filled from the model's list price.</template></div></div>
        <div class="control prices"><input v-model.number="form.priceInput" class="input" type="number" min="0" step="0.01" aria-label="Input price" /><span class="faint">/</span><input v-model.number="form.priceOutput" class="input" type="number" min="0" step="0.01" aria-label="Output price" /></div>
      </div>
      <div class="setting-row actions-row">
        <div v-if="testResult" class="test" :class="testResult.ok ? 'ok' : 'bad'" role="status"><CircleCheck v-if="testResult.ok" /><CircleX v-else />{{ testResult.message }}</div>
        <span class="spacer" />
        <button v-if="conn.source === 'settings'" class="btn btn-ghost btn-sm" :disabled="saving" @click="disconnect">Use demo mode</button>
        <button class="btn btn-secondary btn-sm" :disabled="testing || !canTest" @click="testConn"><LoaderCircle v-if="testing" class="spin" /><PlugZap v-else />Test connection</button>
        <button class="btn btn-primary btn-sm" :disabled="saving || !dirty || (form.kind === 'bedrock' && !canTest)" @click="saveConn"><Check />Save</button>
      </div>
    </div>
  </section>

  <section class="setting-section">
    <h2>Usage &amp; limits</h2>
    <p class="desc">Tokens and estimated cost this month. When a limit is reached, running tasks stop with a clear message and new ones won't start.</p>
    <div class="setting-group">
      <div class="setting-row">
        <Coins class="kk" />
        <div class="meta">
          <div class="title">{{ usage.data ? `$${usage.data.spendUsd.toFixed(usage.data.spendUsd < 1 ? 4 : 2)} spent · ${fmtTok(usage.data.tokens)} tokens` : 'No usage yet' }}</div>
          <div class="help">{{ usage.data?.month ?? 'This month' }}<template v-if="usage.percent !== null"> · {{ usage.percent }}% of monthly budget</template></div>
          <NxProgress v-if="usage.percent !== null" :value="usage.percent" class="ubar" :tone="usage.percent >= 100 ? 'danger' : usage.percent >= 80 ? 'warning' : 'accent'" />
        </div>
      </div>
      <div class="setting-row"><div class="meta"><div class="title">Monthly budget</div><div class="help">Blank = no limit.</div></div><div class="control prices"><span class="faint">$</span><input v-model="monthly" class="input" type="number" min="0" step="1" placeholder="No limit" aria-label="Monthly budget in USD" /></div></div>
      <div class="setting-row"><div class="meta"><div class="title">Per-task limit</div><div class="help">Stops a single runaway task.</div></div><div class="control prices"><span class="faint">$</span><input v-model="perTask" class="input" type="number" min="0" step="0.1" placeholder="No limit" aria-label="Per-task limit in USD" /></div></div>
      <div v-if="usage.data?.tasks.length" class="setting-row col-row">
        <div class="meta"><div class="title">Most expensive tasks</div></div>
        <table class="utable">
          <tr v-for="t in usage.data.tasks" :key="t.id">
            <td><RouterLink :to="`/tasks/${t.id}`" class="mono">{{ t.id }}</RouterLink></td>
            <td class="truncate">{{ t.title }}</td>
            <td class="tabular faint">{{ fmtTok(t.inputTokens + t.outputTokens) }}</td>
            <td class="tabular">${{ t.cost.toFixed(4) }}</td>
          </tr>
        </table>
      </div>
    </div>
  </section>
</template>

<style scoped>
.control.wide {
  flex: 1;
  max-width: 360px;
}
.control.wide .input {
  width: 100%;
}
.prices {
  display: flex;
  align-items: center;
  gap: 6px;
}
.prices .input {
  width: 96px;
}
.actions-row {
  gap: 8px;
  flex-wrap: wrap;
}
.btn.on {
  border-color: var(--accent);
  color: var(--accent-text);
}
.test {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: var(--text-sm);
  min-width: 0;
  max-width: 100%;
  overflow-wrap: anywhere;
}
.test svg {
  width: 15px;
  height: 15px;
  flex: none;
}
.test.ok {
  color: var(--success);
}
.test.bad {
  color: var(--danger);
}
.spin {
  animation: spin 0.9s linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
.ubar {
  margin-top: 8px;
  max-width: 320px;
}
.utable {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--text-sm);
  table-layout: fixed;
}
.utable td {
  padding: 6px 4px;
  border-top: 1px solid var(--border-subtle);
}
.utable td:nth-child(1) {
  width: 72px;
}
.utable td:nth-child(3),
.utable td:nth-child(4) {
  width: 80px;
  text-align: right;
}
.mgrid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 12px;
}
.mcard {
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  cursor: pointer;
  transition: border-color var(--dur-fast), box-shadow var(--dur-fast);
}
.mcard:hover {
  border-color: var(--border-strong);
}
.mcard.sel {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}
.mcard.off {
  opacity: 0.6;
}
.mi {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: var(--accent-soft);
  color: var(--accent-text);
}
.mi.fast { background: var(--warning-soft); color: var(--warning); }
.mi.reasoning { background: var(--aqua-soft); color: var(--nx-aqua); }
.mi.local { background: var(--bg-raised); color: var(--text-secondary); }
.mi svg {
  width: 15px;
  height: 15px;
}
.md {
  font-size: 12.5px;
}
.specs {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
  padding: 8px 0;
  border-top: 1px solid var(--border-subtle);
  border-bottom: 1px solid var(--border-subtle);
}
.specs > div {
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-size: 11.5px;
}
.specs b {
  font-weight: 600;
}
.bars {
  display: flex;
  gap: 2px;
  margin-top: 3px;
}
.bars i {
  width: 8px;
  height: 6px;
  border-radius: 1px;
  background: var(--bg-active);
}
.bars i.on {
  background: var(--accent);
}
.caps {
  gap: 4px !important;
  min-height: 26px;
}
.mcard.add {
  align-items: center;
  justify-content: center;
  flex-direction: row;
  border: 1px dashed var(--border-strong);
  border-radius: var(--r-lg);
  color: var(--text-secondary);
  min-height: 120px;
}
.mcard.add svg {
  width: 16px;
  height: 16px;
}
.slider input {
  width: 180px;
  accent-color: var(--accent);
}
.val {
  width: 36px;
  text-align: right;
  font-size: 12px;
}
.seg {
  display: flex;
  padding: 2px !important;
  gap: 2px !important;
  border: 1px solid var(--border);
  border-radius: var(--r-md);
}
.seg button {
  height: 26px;
  padding: 0 12px;
  border-radius: var(--r-sm);
  font-size: 12px;
  color: var(--text-muted);
  text-transform: capitalize;
}
.seg button.on {
  background: var(--bg-active);
  color: var(--text);
}
.col-row {
  flex-direction: column;
  align-items: stretch;
}
.kk {
  width: 16px;
  height: 16px;
  color: var(--text-muted);
}
</style>
