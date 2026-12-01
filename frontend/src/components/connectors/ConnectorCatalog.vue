<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Search, ExternalLink, LoaderCircle, Check, LogIn, KeyRound, Terminal, Copy, ChevronDown, TriangleAlert } from 'lucide-vue-next'
import NxDialog from '@/components/ui/NxDialog.vue'
import { api } from '@/api/client'
import { useUi } from '@/stores/ui'

/** Catalog of official MCP servers: pick an app, choose Sign in / API key, done. */
interface Field { id: string; label: string; secret: boolean; required: boolean; type?: 'bool'; default?: string | boolean; placeholder?: string; help?: string; advanced?: boolean }
interface Method { id: string; label: string; kind: 'oauth' | 'token' | 'env' | 'google' | 'cli'; help?: string; fields: Field[]; available: boolean; reason?: string | null }
interface Preset { id: string; name: string; category: string; color: string; description: string; docs: string; note?: string | null; transport: 'http' | 'stdio'; endpoint: string; methods: Method[]; servers: string[] }
interface Catalog { presets: Preset[]; redirectUri: string; googleConnected: boolean }
interface AddResult { authorizeUrl?: string; googleReconnect?: boolean; server: { id: string; name: string; tools: unknown[]; error?: string } }

const emit = defineEmits<{ changed: [] }>()
const ui = useUi()
const cat = ref<Catalog | null>(null)
const q = ref('')
const category = ref('All')
const open = ref<Preset | null>(null)
const methodId = ref('')
const values = ref<Record<string, string | boolean>>({})
const showAdvanced = ref(false)
const busy = ref(false)

async function load() {
  try {
    cat.value = await api.get<Catalog>('/connectors/catalog')
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  }
}
onMounted(load)
defineExpose({ load })

const categories = computed(() => ['All', ...new Set((cat.value?.presets ?? []).map((p) => p.category))])
const shown = computed(() => {
  const term = q.value.trim().toLowerCase()
  return (cat.value?.presets ?? []).filter(
    (p) => (category.value === 'All' || p.category === category.value) && (!term || `${p.name} ${p.description} ${p.category}`.toLowerCase().includes(term)),
  )
})
const method = computed(() => open.value?.methods.find((m) => m.id === methodId.value) ?? open.value?.methods[0])
const mainFields = computed(() => method.value?.fields.filter((f) => !f.advanced) ?? [])
const advFields = computed(() => method.value?.fields.filter((f) => f.advanced) ?? [])
const canSubmit = computed(() => !!method.value?.available && mainFields.value.every((f) => !f.required || f.type === 'bool' || String(values.value[f.id] ?? '').trim()))

function initials(name: string) {
  return name.replace(/[^A-Za-z0-9 &.]/g, '').split(/[\s&.]+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase()
}
function pick(p: Preset) {
  open.value = p
  showAdvanced.value = false
  selectMethod(p.methods.find((m) => m.available)?.id ?? p.methods[0].id)
}
function selectMethod(id: string) {
  methodId.value = id
  const m = open.value?.methods.find((x) => x.id === id)
  values.value = Object.fromEntries((m?.fields ?? []).map((f) => [f.id, f.default ?? (f.type === 'bool' ? false : '')]))
}
const methodIcon = (k: Method['kind']) => (k === 'oauth' || k === 'google' ? LogIn : k === 'cli' ? Terminal : KeyRound)

async function connect() {
  const p = open.value
  const m = method.value
  if (!p || !m) return
  busy.value = true
  try {
    const r = await api.post<AddResult>(`/connectors/catalog/${p.id}`, { method: m.id, values: values.value }, 90000)
    if (r.authorizeUrl) {
      ui.toast(`Opening ${p.name} sign-in…`, 'info')
      window.location.href = r.authorizeUrl
      return
    }
    open.value = null
    emit('changed')
    await load()
    if (r.googleReconnect) ui.toast(`${p.name} added. Sign in with Google again (above) to grant access.`, 'info')
    else if (r.server.error) ui.toast(`${p.name} added, but: ${r.server.error}`, 'error')
    else ui.toast(`${p.name} connected · ${r.server.tools.length} tools`, 'success')
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
    emit('changed')
  } finally {
    busy.value = false
  }
}
async function copy(text: string) {
  await navigator.clipboard.writeText(text)
  ui.toast('Copied', 'success')
}
</script>

<template>
  <section class="setting-section">
    <h2 style="font-size: var(--text-lg)">App catalog</h2>
    <p class="desc">One-click connections to each vendor's <strong>official</strong> MCP server. Most use “Sign in” (OAuth — you approve access on the vendor's site); some take an API key. Every connection starts in “Ask first” mode.</p>
    <div v-if="cat" class="bar">
      <label class="search"><Search /><input v-model="q" class="input" placeholder="Search apps…" aria-label="Search apps" /></label>
      <div class="chips" role="tablist" aria-label="Category">
        <button v-for="c in categories" :key="c" role="tab" :aria-selected="category === c" class="chip" :class="{ on: category === c }" @click="category = c">{{ c }}</button>
      </div>
    </div>
    <div v-if="cat" class="grid">
      <button v-for="p in shown" :key="p.id" class="card" @click="pick(p)">
        <span class="mark" :style="{ '--brand': p.color }" aria-hidden="true">{{ initials(p.name) }}</span>
        <span class="body">
          <span class="name">{{ p.name }}<Check v-if="p.servers.length" class="ok" :aria-label="'Added'" /></span>
          <span class="d">{{ p.description }}</span>
          <span class="meta">
            <span class="tag">{{ p.category }}</span>
            <span v-for="m in p.methods" :key="m.id" class="tag faint">{{ m.label }}</span>
          </span>
        </span>
      </button>
      <p v-if="!shown.length" class="faint empty">No apps match “{{ q }}”. Add any other server under Custom MCP servers.</p>
    </div>
    <div v-else class="faint"><LoaderCircle class="spin" style="width: 14px; height: 14px" /> Loading catalog…</div>
  </section>

  <NxDialog :open="!!open" :title="open ? `Connect ${open.name}` : ''" :width="520" @close="open = null">
    <template v-if="open && method">
      <div class="head">
        <span class="mark lg" :style="{ '--brand': open.color }" aria-hidden="true">{{ initials(open.name) }}</span>
        <div>
          <div class="d">{{ open.description }}</div>
          <div class="ep mono">{{ open.endpoint }}</div>
        </div>
      </div>
      <div v-if="open.methods.length > 1" class="fld">
        <span>Connect with</span>
        <div class="seg">
          <button v-for="m in open.methods" :key="m.id" :class="{ on: method.id === m.id }" :disabled="!m.available" :title="m.reason ?? ''" @click="selectMethod(m.id)"><component :is="methodIcon(m.kind)" />{{ m.label }}</button>
        </div>
      </div>
      <p v-if="!method.available" class="warn"><TriangleAlert />{{ method.reason }}</p>
      <p v-if="method.kind === 'oauth'" class="hint">You'll be sent to {{ open.name }} to approve access, then brought back here. Nexora registers itself automatically and stores the tokens on your server.</p>
      <p v-else-if="method.kind === 'google'" class="hint">Uses your Google connection{{ cat?.googleConnected ? '' : ' (not connected yet — set it up in Google Workspace above)' }}. After adding, sign in with Google once more to grant the extra permission.</p>
      <p v-else-if="method.help" class="hint">{{ method.help }}</p>
      <p v-if="open.note" class="hint note">{{ open.note }}</p>

      <template v-for="f in mainFields" :key="f.id">
        <label v-if="f.type === 'bool'" class="row check"><input v-model="values[f.id]" type="checkbox" /> {{ f.label }}<span v-if="f.help" class="faint">— {{ f.help }}</span></label>
        <label v-else class="fld">
          <span>{{ f.label }}<span v-if="!f.required" class="faint"> (optional)</span></span>
          <input v-model.trim="values[f.id] as string" class="input" :class="{ mono: f.secret }" :type="f.secret ? 'password' : 'text'" autocomplete="off" :placeholder="f.placeholder ?? ''" />
          <small v-if="f.help" class="faint">{{ f.help }}</small>
        </label>
      </template>

      <template v-if="advFields.length">
        <button class="adv" :aria-expanded="showAdvanced" @click="showAdvanced = !showAdvanced"><ChevronDown :class="{ rot: showAdvanced }" />Advanced: use your own OAuth app</button>
        <div v-if="showAdvanced" class="sub">
          <p class="hint">Only needed for providers that don't allow automatic registration. Register this redirect URL in your app:</p>
          <div class="row copy-row"><code class="mono truncate">{{ cat?.redirectUri }}</code><button class="icon-btn icon-btn-sm" aria-label="Copy redirect URL" @click="copy(cat?.redirectUri ?? '')"><Copy /></button></div>
          <label v-for="f in advFields" :key="f.id" class="fld">
            <span>{{ f.label }}</span>
            <input v-model.trim="values[f.id] as string" class="input mono" :type="f.secret ? 'password' : 'text'" autocomplete="off" />
          </label>
        </div>
      </template>
      <a class="docs" :href="open.docs" target="_blank" rel="noopener noreferrer"><ExternalLink />{{ open.name }} MCP docs</a>
    </template>
    <template #footer>
      <button class="btn btn-ghost btn-sm" @click="open = null">Cancel</button>
      <button class="btn btn-primary btn-sm" :disabled="!canSubmit || busy" @click="connect">
        <LoaderCircle v-if="busy" class="spin" />{{ method?.kind === 'oauth' ? `Sign in to ${open?.name}` : 'Connect' }}
      </button>
    </template>
  </NxDialog>
</template>

<style scoped>
.bar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-bottom: 12px;
}
.search {
  position: relative;
  flex: 1 1 200px;
  max-width: 280px;
}
.search svg {
  position: absolute;
  left: 9px;
  top: 50%;
  width: 14px;
  height: 14px;
  transform: translateY(-50%);
  color: var(--text-muted);
}
.search .input {
  width: 100%;
  padding-left: 28px;
}
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.chip {
  padding: 3px 10px;
  border-radius: 999px;
  border: 1px solid var(--border-subtle);
  font-size: var(--text-xs);
  color: var(--text-secondary);
}
.chip.on {
  background: var(--accent-soft);
  border-color: transparent;
  color: var(--accent-text);
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
  gap: 8px;
}
.card {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  padding: 12px;
  text-align: left;
  border-radius: var(--r-md);
  border: 1px solid var(--border-subtle);
  background: var(--bg-raised);
  transition:
    border-color 0.15s,
    background 0.15s;
}
.card:hover,
.card:focus-visible {
  border-color: var(--border);
  background: var(--bg-hover);
}
.mark {
  --brand: #6e7bff;
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  flex: none;
  border-radius: 8px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: var(--text);
  background: color-mix(in srgb, var(--brand) 22%, transparent);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--brand) 45%, transparent);
}
.mark.lg {
  width: 40px;
  height: 40px;
  font-size: 13px;
  border-radius: 10px;
}
.body {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}
.name {
  display: flex;
  align-items: center;
  gap: 5px;
  font-weight: 600;
  font-size: var(--text-sm);
}
.ok {
  width: 13px;
  height: 13px;
  color: var(--success);
}
.d {
  font-size: var(--text-xs);
  color: var(--text-secondary);
  line-height: 1.4;
}
.meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 2px;
}
.tag {
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: var(--r-sm);
  background: var(--bg-hover);
  color: var(--text-secondary);
}
.empty {
  grid-column: 1 / -1;
  font-size: var(--text-sm);
}
.head {
  display: flex;
  gap: 12px;
  align-items: center;
  margin-bottom: 14px;
}
.ep {
  margin-top: 3px;
  font-size: 11px;
  color: var(--text-muted);
  overflow-wrap: anywhere;
}
.fld {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-bottom: 12px;
  font-size: var(--text-sm);
}
.fld small {
  font-size: var(--text-xs);
}
.seg {
  display: inline-flex;
  flex-wrap: wrap;
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  padding: 2px;
  gap: 2px;
  align-self: flex-start;
}
.seg button {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 10px;
  border-radius: var(--r-sm);
  font-size: var(--text-sm);
  color: var(--text-secondary);
}
.seg button svg {
  width: 13px;
  height: 13px;
}
.seg button.on {
  background: var(--accent-soft);
  color: var(--accent-text);
}
.seg button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.hint {
  margin: 0 0 12px;
  font-size: var(--text-xs);
  color: var(--text-secondary);
  line-height: 1.5;
}
.hint.note {
  padding: 8px 10px;
  border-radius: var(--r-sm);
  background: color-mix(in srgb, var(--warning) 10%, transparent);
  color: var(--text);
}
.warn {
  display: flex;
  gap: 6px;
  margin: 0 0 12px;
  font-size: var(--text-xs);
  color: var(--danger);
}
.warn svg {
  width: 13px;
  height: 13px;
  flex: none;
}
.check {
  gap: 8px;
  margin-bottom: 12px;
  font-size: var(--text-sm);
}
.adv {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-bottom: 10px;
  font-size: var(--text-xs);
  color: var(--text-secondary);
}
.adv svg {
  width: 13px;
  height: 13px;
  transition: transform 0.15s;
}
.adv svg.rot {
  transform: rotate(180deg);
}
.sub {
  display: flex;
  flex-direction: column;
  padding: 10px 12px;
  margin-bottom: 12px;
  border-radius: var(--r-md);
  border: 1px solid var(--border-subtle);
}
.copy-row {
  gap: 6px;
  padding: 4px 8px;
  margin-bottom: 10px;
  border-radius: var(--r-sm);
  background: var(--bg-hover);
  font-size: 12px;
}
.copy-row code {
  flex: 1;
}
.docs {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: var(--text-xs);
}
.docs svg {
  width: 12px;
  height: 12px;
}
</style>
