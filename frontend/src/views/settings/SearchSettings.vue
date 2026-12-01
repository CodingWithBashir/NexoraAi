<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { Search, KeyRound, ExternalLink, LoaderCircle, CircleCheck, CircleX, PlugZap, Server } from 'lucide-vue-next'
import NxToggle from '@/components/ui/NxToggle.vue'
import { api } from '@/api/client'
import { useUi } from '@/stores/ui'
import { useBackend } from '@/stores/backend'

interface Engine { id: string; label: string; needsKey: boolean; configured: boolean; fromEnv: boolean; signup?: string; note?: string }
interface SearchState { provider: string; order: string[]; searxngUrl: string; chat: boolean; engines: Engine[] }
interface TestResult { ok: boolean; engine?: string; error?: string; notes?: string[]; results: { title: string; url: string; snippet: string }[] }

const ui = useUi()
const backend = useBackend()
const data = ref<SearchState | null>(null)
const keys = reactive<Record<string, string>>({})
const searx = ref('')
const busy = ref('')
const query = ref('latest AI news')
const test = ref<TestResult | null>(null)
const err = (e: unknown) => ui.toast(e instanceof Error ? e.message : String(e), 'error')

async function load() {
  if (!backend.online) return
  try {
    data.value = await api.get<SearchState>('/settings/search')
    searx.value = data.value.searxngUrl
  } catch (e) {
    err(e)
  }
}
onMounted(load)

async function save(body: Record<string, unknown>, ok?: string) {
  busy.value = 'save'
  try {
    data.value = await api.put<SearchState>('/settings/search', body)
    if (ok) ui.toast(ok, 'success')
  } catch (e) {
    err(e)
  } finally {
    busy.value = ''
  }
}
async function saveKey(id: string) {
  await save({ keys: { [id]: keys[id] } }, 'Key saved')
  keys[id] = ''
}
async function runTest(engine?: string) {
  busy.value = engine ? `t-${engine}` : 'test'
  test.value = null
  try {
    test.value = await api.post<TestResult>('/settings/search/test', { query: query.value, engine }, 45000)
  } catch (e) {
    err(e)
  } finally {
    busy.value = ''
  }
}
const label = (id: string) => data.value?.engines.find((e) => e.id === id)?.label ?? id
</script>

<template>
  <section class="setting-section">
    <h2>Web search</h2>
    <p class="desc">How Nexora searches the internet in chats, agent tasks and research. Engines are tried in order: when one fails or is rate-limited, the next takes over. The no-key engines always work, but a free API key gives faster, more reliable and better-ranked results.</p>
    <div v-if="!backend.online" class="setting-group"><div class="setting-row"><PlugZap class="kk" /><div class="meta"><div class="title">Backend offline</div><div class="help">Start the Python backend to configure search.</div></div></div></div>
  </section>

  <template v-if="data">
    <section class="setting-section">
      <div class="setting-group">
        <div class="setting-row">
          <Search class="kk" />
          <div class="meta">
            <div class="title">Search in chat</div>
            <div class="help">Let the assistant search and read pages before answering. You can also switch it per message with the Search button in the composer.</div>
          </div>
          <div class="control"><NxToggle :model-value="data.chat" label="Search in chat" @update:model-value="(v: boolean) => save({ chat: v })" /></div>
        </div>
        <div class="setting-row">
          <Search class="kk" />
          <div class="meta">
            <div class="title">Preferred engine</div>
            <div class="help">Current order: {{ data.order.map(label).join(' → ') }}</div>
          </div>
          <div class="control">
            <select class="select" :value="data.provider" aria-label="Preferred engine" @change="save({ provider: ($event.target as HTMLSelectElement).value })">
              <option value="auto">Automatic (best available)</option>
              <option v-for="e in data.engines" :key="e.id" :value="e.id" :disabled="!e.configured">{{ e.label }}{{ e.configured ? '' : ' (not set up)' }}</option>
            </select>
          </div>
        </div>
      </div>
    </section>

    <section class="setting-section">
      <h2 style="font-size: var(--text-lg)">Search APIs</h2>
      <p class="desc">Keys are stored on your server and never shown again. You can also set them as env vars, e.g. <span class="mono">NEXORA_TAVILY_API_KEY</span>.</p>
      <div class="setting-group">
        <div v-for="e in data.engines.filter((x) => x.needsKey)" :key="e.id" class="setting-row">
          <KeyRound class="kk" />
          <div class="meta">
            <div class="title">{{ e.label }} <span v-if="e.configured" class="pill pill-success" style="margin-left: 4px">{{ e.fromEnv ? 'From env' : 'Connected' }}</span></div>
            <div class="help">{{ e.note }} <a v-if="e.signup" :href="e.signup" target="_blank" rel="noopener noreferrer">Get a key <ExternalLink class="ext" /></a></div>
          </div>
          <div class="control">
            <input v-model.trim="keys[e.id]" class="input mono tok" type="password" autocomplete="off" :placeholder="e.configured ? '•••• (saved)' : 'API key'" :aria-label="`${e.label} API key`" @keydown.enter="keys[e.id] && saveKey(e.id)" />
            <button class="btn btn-primary btn-sm" :disabled="!keys[e.id] || busy === 'save'" @click="saveKey(e.id)">Save</button>
            <button v-if="e.configured" class="btn btn-ghost btn-sm" :disabled="busy === `t-${e.id}`" @click="runTest(e.id)"><LoaderCircle v-if="busy === `t-${e.id}`" class="spin" />Test</button>
            <button v-if="e.configured && !e.fromEnv" class="btn btn-ghost btn-sm" @click="save({ keys: { [e.id]: '' } }, 'Key removed')">Remove</button>
          </div>
        </div>
        <div class="setting-row">
          <Server class="kk" />
          <div class="meta">
            <div class="title">SearXNG <span v-if="data.searxngUrl" class="pill pill-success" style="margin-left: 4px">Connected</span></div>
            <div class="help">Your own metasearch instance (JSON format enabled). Free and private.</div>
          </div>
          <div class="control">
            <input v-model.trim="searx" class="input mono tok" placeholder="https://searx.example.com" aria-label="SearXNG URL" />
            <button class="btn btn-secondary btn-sm" :disabled="busy === 'save' || searx === data.searxngUrl" @click="save({ searxngUrl: searx }, 'SearXNG saved')">Save</button>
          </div>
        </div>
        <div class="setting-row">
          <Search class="kk" />
          <div class="meta">
            <div class="title">DuckDuckGo and Wikipedia</div>
            <div class="help">No key needed. Used last, as fallbacks. DuckDuckGo sometimes shows bot checks to servers; Nexora detects that and moves on.</div>
          </div>
          <div class="control"><button class="btn btn-ghost btn-sm" :disabled="busy === 't-duckduckgo'" @click="runTest('duckduckgo')"><LoaderCircle v-if="busy === 't-duckduckgo'" class="spin" />Test</button></div>
        </div>
      </div>
    </section>

    <section class="setting-section">
      <h2 style="font-size: var(--text-lg)">Try it</h2>
      <div class="row" style="gap: 8px">
        <input v-model="query" class="input grow" aria-label="Test query" @keydown.enter="runTest()" />
        <button class="btn btn-primary btn-sm" :disabled="busy === 'test' || !query.trim()" @click="runTest()"><LoaderCircle v-if="busy === 'test'" class="spin" />Search</button>
      </div>
      <div v-if="test" class="result">
        <div class="row status" :class="test.ok ? 'ok' : 'bad'">
          <CircleCheck v-if="test.ok" /><CircleX v-else />
          <span v-if="test.ok">{{ test.results.length }} results from <strong>{{ label(test.engine ?? '') }}</strong><template v-if="test.notes?.length"> · skipped: {{ test.notes.join('; ') }}</template></span>
          <span v-else>{{ test.error }}</span>
        </div>
        <a v-for="r in test.results" :key="r.url" class="hit" :href="r.url" target="_blank" rel="noopener noreferrer">
          <span class="t">{{ r.title }}</span>
          <span class="u mono truncate">{{ r.url }}</span>
          <span class="s">{{ r.snippet }}</span>
        </a>
      </div>
    </section>
  </template>
</template>

<style scoped>
.kk {
  width: 16px;
  height: 16px;
  color: var(--text-secondary);
  flex: none;
}
.tok {
  width: 200px;
}
.ext {
  width: 11px;
  height: 11px;
  vertical-align: -1px;
}
.result {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 12px;
}
.status {
  gap: 6px;
  font-size: var(--text-sm);
}
.status svg {
  width: 15px;
  height: 15px;
  flex: none;
}
.status.ok svg {
  color: var(--success);
}
.status.bad {
  color: var(--danger);
}
.hit {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 10px 12px;
  border-radius: var(--r-md);
  border: 1px solid var(--border-subtle);
  text-decoration: none;
  color: inherit;
}
.hit:hover {
  border-color: var(--border);
  background: var(--bg-hover);
}
.hit .t {
  font-weight: 600;
  font-size: var(--text-sm);
}
.hit .u {
  font-size: 11px;
  color: var(--text-muted);
}
.hit .s {
  font-size: var(--text-xs);
  color: var(--text-secondary);
}
</style>
