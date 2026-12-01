<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Mail, HardDrive, CalendarDays, Github, MessageSquare, Plug, Plus, RefreshCw, Trash2, Copy, LoaderCircle, PlugZap, Pencil, TriangleAlert, LogIn } from 'lucide-vue-next'
import NxToggle from '@/components/ui/NxToggle.vue'
import NxDialog from '@/components/ui/NxDialog.vue'
import ConnectorCatalog from '@/components/connectors/ConnectorCatalog.vue'
import { api } from '@/api/client'
import { useUi } from '@/stores/ui'
import { useBackend } from '@/stores/backend'

interface McpTool { name: string; description: string }
interface McpServer {
  id: string; name: string; transport: 'http' | 'stdio'; url?: string; command?: string; args?: string[]
  headers: Record<string, string>; env: Record<string, string>; enabled: boolean; requireApproval: boolean; tools: McpTool[]; error?: string
  preset?: string; auth?: 'oauth' | 'google' | null; oauth?: { connected: boolean; needsAuth: boolean; refreshable: boolean } | null
}
interface Overview {
  google: { connected: boolean; email?: string; hasClient: boolean; clientId?: string; clientFromEnv: boolean; refreshable: boolean; services: Record<string, boolean>; tools: string[] }
  github: { connected: boolean; login?: string; tools: string[] }
  slack: { connected: boolean; team?: string; bot?: string; tools: string[] }
  mcp: McpServer[]
  mcpStdio: boolean
  googleRedirectUri: string
}

const route = useRoute()
const router = useRouter()
const ui = useUi()
const backend = useBackend()
const data = ref<Overview | null>(null)
const catalog = ref<InstanceType<typeof ConnectorCatalog> | null>(null)
const busy = ref('')
const err = (e: unknown) => ui.toast(e instanceof Error ? e.message : String(e), 'error')

async function load() {
  if (!backend.online) return
  try {
    data.value = await api.get<Overview>('/connectors')
    catalog.value?.load()
  } catch (e) {
    err(e)
  }
}
async function act<T>(key: string, fn: () => Promise<T>, ok?: string): Promise<T | undefined> {
  busy.value = key
  try {
    const r = await fn()
    if (ok) ui.toast(ok, 'success')
    return r
  } catch (e) {
    err(e)
  } finally {
    busy.value = ''
  }
}
onMounted(async () => {
  await load()
  const g = route.query.google
  if (g === 'connected') ui.toast('Google account connected', 'success')
  else if (g === 'error') ui.toast(`Google sign-in failed (${route.query.reason ?? 'unknown'})`, 'error')
  const m = route.query.mcp
  if (m === 'connected') ui.toast(`${route.query.name ?? 'App'} connected`, 'success')
  else if (m === 'error') ui.toast(`Sign-in failed: ${route.query.reason ?? 'unknown error'}`, 'error')
  if (g || m) router.replace({ query: {} })
})

/* ---- Google ---- */
const gForm = reactive({ clientId: '', clientSecret: '', token: '' })
const showClient = ref(false)
const showToken = ref(false)
const services = [
  { id: 'gmail', label: 'Gmail', help: 'Search and read mail; send (always asks first).', icon: Mail },
  { id: 'drive', label: 'Drive & Docs', help: 'Search Drive, read files, create Google Docs.', icon: HardDrive },
  { id: 'calendar', label: 'Calendar', help: 'List events; create events (always asks first).', icon: CalendarDays },
]
async function saveClient() {
  const r = await act('gclient', () => api.put<Overview>('/connectors/google/client', { clientId: gForm.clientId, clientSecret: gForm.clientSecret }), 'Google OAuth client saved')
  if (r) {
    data.value = r
    gForm.clientSecret = ''
    showClient.value = false
  }
}
async function connectGoogle() {
  const r = await act('gauth', () => api.post<{ url: string }>('/connectors/google/authorize'))
  if (r) window.location.href = r.url
}
async function saveToken() {
  const r = await act('gtoken', () => api.post<Overview>('/connectors/google/token', { accessToken: gForm.token }, 30000), 'Google token added')
  if (r) {
    data.value = r
    gForm.token = ''
    showToken.value = false
  }
}
async function setService(id: string, on: boolean) {
  const r = await act('gsvc', () => api.put<Overview>('/connectors/google/services', { [id]: on }))
  if (r) data.value = r
}
async function copyRedirect() {
  if (!data.value) return
  await navigator.clipboard.writeText(data.value.googleRedirectUri)
  ui.toast('Redirect URI copied', 'success')
}

/* ---- GitHub / Slack ---- */
const tokens = reactive({ github: '', slack: '' })
async function connectToken(name: 'github' | 'slack') {
  const r = await act(name, () => api.post<Overview>(`/connectors/${name}`, { token: tokens[name] }, 30000), `${name === 'github' ? 'GitHub' : 'Slack'} connected`)
  if (r) {
    data.value = r
    tokens[name] = ''
  }
}
async function disconnect(name: 'google' | 'github' | 'slack') {
  if (!confirm(`Disconnect ${name === 'google' ? 'Google' : name === 'github' ? 'GitHub' : 'Slack'}? The agent loses access to it.`)) return
  const r = await act(`dc-${name}`, () => api.del(`/connectors/${name}`).then(() => api.get<Overview>('/connectors')), 'Disconnected')
  if (r) data.value = r
}

/* ---- MCP ---- */
interface McpForm { id?: string; name: string; transport: 'http' | 'stdio'; url: string; command: string; args: string; headers: string; env: string; requireApproval: boolean }
const mcpForm = ref<McpForm | null>(null)
const pairs = (o: Record<string, string>) => Object.entries(o).map(([k, v]) => `${k}: ${v}`).join('\n')
function parsePairs(text: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const line of text.split('\n')) {
    const m = line.match(/^\s*([^:=]+?)\s*[:=]\s*(.*)$/)
    if (m) out[m[1]] = m[2].trim()
  }
  return out
}
function openMcp(s?: McpServer) {
  mcpForm.value = s
    ? { id: s.id, name: s.name, transport: s.transport, url: s.url ?? '', command: s.command ?? '', args: (s.args ?? []).join(' '), headers: pairs(s.headers), env: pairs(s.env), requireApproval: s.requireApproval }
    : { name: '', transport: 'http', url: '', command: '', args: '', headers: '', env: '', requireApproval: true }
}
async function saveMcp() {
  const f = mcpForm.value
  if (!f || !data.value) return
  const body = { name: f.name, transport: f.transport, url: f.url, command: f.command, args: f.args.split(/\s+/).filter(Boolean), headers: parsePairs(f.headers), env: parsePairs(f.env), requireApproval: f.requireApproval }
  const r = await act('mcp-save', () => (f.id ? api.put<McpServer>(`/connectors/mcp/${f.id}`, body) : api.post<McpServer>('/connectors/mcp', body, 60000)))
  if (!r) return
  mcpForm.value = null
  await load()
  if (r.error) ui.toast(`Saved, but listing tools failed: ${r.error}`, 'error')
  else ui.toast(`${r.name}: ${r.tools.length} tool${r.tools.length === 1 ? '' : 's'} available`, 'success')
}
async function patchMcp(s: McpServer, patch: Partial<McpServer>) {
  const r = await act(`mcp-${s.id}`, () => api.put<McpServer>(`/connectors/mcp/${s.id}`, patch))
  if (r) Object.assign(s, r)
}
async function refreshMcp(s: McpServer) {
  const r = await act(`mcp-${s.id}`, () => api.post<McpServer>(`/connectors/mcp/${s.id}/refresh`, {}, 60000))
  if (r) {
    Object.assign(s, r)
    if (!r.error) delete s.error
    ui.toast(r.error ? `Refresh failed: ${r.error}` : `${r.tools.length} tools`, r.error ? 'error' : 'success')
  }
}
const needsSignIn = (s: McpServer) => (s.auth === 'oauth' && (!s.oauth?.connected || s.oauth.needsAuth)) || (s.transport === 'http' && !!s.error?.includes('(401)'))
async function signInMcp(s: McpServer) {
  const r = await act(`mcp-${s.id}`, () => api.post<{ url: string }>(`/connectors/mcp/${s.id}/authorize`, {}, 60000))
  if (r) window.location.href = r.url
}
async function removeMcp(s: McpServer) {
  if (!confirm(`Remove MCP server “${s.name}”?`)) return
  await act(`mcp-${s.id}`, () => api.del(`/connectors/mcp/${s.id}`))
  await load()
}
const connectedCount = computed(() => (data.value ? [data.value.google.connected, data.value.github.connected, data.value.slack.connected].filter(Boolean).length + data.value.mcp.filter((m) => m.enabled && !m.error).length : 0))
</script>

<template>
  <section class="setting-section">
    <h2>Connectors</h2>
    <p class="desc">Give the agent access to your apps. Each connector adds tools the agent can call during tasks; anything that sends, posts or creates something asks for your approval first. Tokens are stored on your server and never shown to the agent.</p>
    <div v-if="!backend.online" class="setting-group"><div class="setting-row"><PlugZap class="kk" /><div class="meta"><div class="title">Backend offline</div><div class="help">Start the Python backend to connect apps.</div></div></div></div>
    <p v-else-if="data" class="faint" style="font-size: var(--text-xs); margin: 0 0 var(--sp-3)">{{ connectedCount }} connected · tools appear under <RouterLink to="/tools">Tools</RouterLink>, where you can change their approval policy.</p>
  </section>

  <template v-if="data">
    <!-- Google -->
    <section class="setting-section">
      <h2>Google Workspace</h2>
      <p class="desc">Gmail, Google Drive, Docs and Calendar through one Google sign-in.</p>
      <div class="setting-group">
        <div class="setting-row">
          <span class="logo g">G</span>
          <div class="meta">
            <div class="title">Google account</div>
            <div class="help">
              <template v-if="data.google.connected">Connected{{ data.google.email ? ` as ${data.google.email}` : '' }}{{ data.google.refreshable ? '' : ' · access token (expires after ~1 hour)' }}</template>
              <template v-else-if="data.google.hasClient">OAuth client ready. Sign in to grant access.</template>
              <template v-else>Add an OAuth client (Google Cloud console → APIs &amp; Services → Credentials → OAuth client ID → Web application), or paste an access token.</template>
            </div>
          </div>
          <div class="control">
            <template v-if="data.google.connected">
              <span class="pill pill-success">Connected</span>
              <button class="btn btn-ghost btn-sm" :disabled="busy === 'dc-google'" @click="disconnect('google')">Disconnect</button>
            </template>
            <button v-else class="btn btn-primary btn-sm" :disabled="!data.google.hasClient || busy === 'gauth'" @click="connectGoogle"><LoaderCircle v-if="busy === 'gauth'" class="spin" />Sign in with Google</button>
          </div>
        </div>
        <div class="setting-row col">
          <div class="row" style="gap: 8px; width: 100%">
            <div class="meta">
              <div class="title">OAuth client</div>
              <div class="help">
                <template v-if="data.google.hasClient">Client <span class="mono">{{ data.google.clientId?.slice(0, 18) }}…</span>{{ data.google.clientFromEnv ? ' (from server environment)' : '' }}</template>
                <template v-else>Not configured</template>
              </div>
            </div>
            <button class="btn btn-secondary btn-sm" @click="(showClient = !showClient), (gForm.clientId = data.google.clientId ?? '')"><Pencil />{{ data.google.hasClient ? 'Change' : 'Add client' }}</button>
            <button class="btn btn-ghost btn-sm" @click="showToken = !showToken">Paste token instead</button>
          </div>
          <div v-if="showClient" class="sub">
            <div class="help-line">Authorised redirect URI to add in Google Cloud:</div>
            <div class="row copy-row"><code class="mono truncate">{{ data.googleRedirectUri }}</code><button class="icon-btn icon-btn-sm" aria-label="Copy redirect URI" @click="copyRedirect"><Copy /></button></div>
            <input v-model.trim="gForm.clientId" class="input mono" placeholder="Client ID (…apps.googleusercontent.com)" aria-label="Google client ID" />
            <input v-model.trim="gForm.clientSecret" class="input mono" type="password" autocomplete="off" :placeholder="data.google.hasClient ? 'Client secret (leave blank to keep)' : 'Client secret'" aria-label="Google client secret" />
            <div class="row" style="gap: 8px"><button class="btn btn-primary btn-sm" :disabled="!gForm.clientId || busy === 'gclient'" @click="saveClient">Save client</button><button class="btn btn-ghost btn-sm" @click="showClient = false">Cancel</button></div>
          </div>
          <div v-if="showToken" class="sub">
            <div class="help-line">An OAuth access token with the Gmail/Drive/Docs/Calendar scopes you need (e.g. from the OAuth 2.0 Playground). It can't be refreshed, so it stops working after about an hour.</div>
            <input v-model.trim="gForm.token" class="input mono" type="password" autocomplete="off" placeholder="ya29.…" aria-label="Google access token" />
            <div class="row" style="gap: 8px"><button class="btn btn-primary btn-sm" :disabled="!gForm.token || busy === 'gtoken'" @click="saveToken">Use token</button><button class="btn btn-ghost btn-sm" @click="showToken = false">Cancel</button></div>
          </div>
        </div>
        <div v-for="s in services" :key="s.id" class="setting-row">
          <component :is="s.icon" class="kk" />
          <div class="meta"><div class="title">{{ s.label }}</div><div class="help">{{ s.help }}</div></div>
          <div class="control"><NxToggle :model-value="data.google.services[s.id] !== false" size="sm" :label="`Allow ${s.label}`" @update:model-value="(v: boolean) => setService(s.id, v)" /></div>
        </div>
        <div v-if="data.google.connected" class="setting-row"><div class="meta"><div class="help">Agent tools: <span class="mono">{{ data.google.tools.join(', ') || 'none' }}</span></div></div></div>
      </div>
    </section>

    <!-- GitHub & Slack -->
    <section class="setting-section">
      <h2>GitHub &amp; Slack</h2>
      <p class="desc">Use a fine-grained GitHub personal access token and a Slack bot token (<span class="mono">xoxb-…</span>) with the scopes you want the agent to have.</p>
      <div class="setting-group">
        <div class="setting-row">
          <Github class="kk" />
          <div class="meta">
            <div class="title">GitHub</div>
            <div class="help">{{ data.github.connected ? `Connected as @${data.github.login} · search code, read files, list and create issues` : 'Repos, files, issues and pull requests.' }}</div>
          </div>
          <div class="control">
            <template v-if="data.github.connected"><span class="pill pill-success">Connected</span><button class="btn btn-ghost btn-sm" @click="disconnect('github')">Disconnect</button></template>
            <template v-else>
              <input v-model.trim="tokens.github" class="input mono tok" type="password" autocomplete="off" placeholder="github_pat_…" aria-label="GitHub token" @keydown.enter="tokens.github && connectToken('github')" />
              <button class="btn btn-primary btn-sm" :disabled="!tokens.github || busy === 'github'" @click="connectToken('github')"><LoaderCircle v-if="busy === 'github'" class="spin" />Connect</button>
            </template>
          </div>
        </div>
        <div class="setting-row">
          <MessageSquare class="kk" />
          <div class="meta">
            <div class="title">Slack</div>
            <div class="help">{{ data.slack.connected ? `Connected to ${data.slack.team}${data.slack.bot ? ` as ${data.slack.bot}` : ''} · read channels, post messages` : 'Read channel history and post messages.' }}</div>
          </div>
          <div class="control">
            <template v-if="data.slack.connected"><span class="pill pill-success">Connected</span><button class="btn btn-ghost btn-sm" @click="disconnect('slack')">Disconnect</button></template>
            <template v-else>
              <input v-model.trim="tokens.slack" class="input mono tok" type="password" autocomplete="off" placeholder="xoxb-…" aria-label="Slack bot token" @keydown.enter="tokens.slack && connectToken('slack')" />
              <button class="btn btn-primary btn-sm" :disabled="!tokens.slack || busy === 'slack'" @click="connectToken('slack')"><LoaderCircle v-if="busy === 'slack'" class="spin" />Connect</button>
            </template>
          </div>
        </div>
      </div>
    </section>

    <ConnectorCatalog ref="catalog" @changed="load" />

    <!-- MCP -->
    <section class="setting-section">
      <div class="row"><h2 class="grow" style="font-size: var(--text-lg)">MCP servers</h2><button class="btn btn-secondary btn-sm" @click="openMcp()"><Plus />Add server</button></div>
      <p class="desc">Everything added from the catalog appears here, plus any other Model Context Protocol server you add yourself (servers that need OAuth show a Sign in button). Its tools become agent tools. Streamable HTTP servers work everywhere; local (stdio) servers need <span class="mono">NEXORA_MCP_STDIO=1</span> on the backend{{ data.mcpStdio ? ' (enabled)' : '' }}.</p>
      <div class="setting-group">
        <div v-if="!data.mcp.length" class="setting-row"><Plug class="kk" /><div class="meta"><div class="help">No MCP servers yet.</div></div></div>
        <div v-for="s in data.mcp" :key="s.id" class="setting-row col">
          <div class="row" style="gap: 10px; width: 100%">
            <Plug class="kk" />
            <div class="meta">
              <div class="title">
                {{ s.name }} <span class="pill" style="margin-left: 4px">{{ s.transport }}</span>
                <span v-if="s.auth === 'oauth'" class="pill" :class="needsSignIn(s) ? 'pill-warning' : 'pill-success'" style="margin-left: 4px">{{ needsSignIn(s) ? 'Sign-in needed' : 'Signed in' }}</span>
              </div>
              <div class="help mono truncate">{{ s.transport === 'http' ? s.url : [s.command, ...(s.args ?? [])].join(' ') }}</div>
            </div>
            <div class="control">
              <button v-if="s.transport === 'http' && (needsSignIn(s) || s.auth === 'oauth')" class="btn btn-sm" :class="needsSignIn(s) ? 'btn-primary' : 'btn-ghost'" :disabled="busy === `mcp-${s.id}`" @click="signInMcp(s)"><LogIn />{{ needsSignIn(s) ? 'Sign in' : 'Reconnect' }}</button>
              <label class="row faint small"><NxToggle :model-value="s.requireApproval" size="sm" label="Ask before each call" @update:model-value="(v: boolean) => patchMcp(s, { requireApproval: v })" />Ask first</label>
              <NxToggle :model-value="s.enabled" size="sm" :label="`Enable ${s.name}`" @update:model-value="(v: boolean) => patchMcp(s, { enabled: v })" />
              <button class="icon-btn icon-btn-sm" title="Refresh tools" aria-label="Refresh tools" :disabled="busy === `mcp-${s.id}`" @click="refreshMcp(s)"><RefreshCw :class="{ spin: busy === `mcp-${s.id}` }" /></button>
              <button class="icon-btn icon-btn-sm" title="Edit" aria-label="Edit" @click="openMcp(s)"><Pencil /></button>
              <button class="icon-btn icon-btn-sm" title="Remove" aria-label="Remove" @click="removeMcp(s)"><Trash2 /></button>
            </div>
          </div>
          <div v-if="s.error" class="mcp-err"><TriangleAlert />{{ s.error }}</div>
          <div v-else-if="s.tools.length" class="row tools"><span v-for="t in s.tools" :key="t.name" class="pill mono" :title="t.description">{{ t.name }}</span></div>
        </div>
      </div>
    </section>
  </template>

  <NxDialog :open="!!mcpForm" :title="mcpForm?.id ? 'Edit MCP server' : 'Add MCP server'" :width="540" @close="mcpForm = null">
    <template v-if="mcpForm">
      <label class="fld"><span>Name</span><input v-model="mcpForm.name" class="input" placeholder="Linear, Notion, internal-db…" /></label>
      <div class="fld">
        <span>Transport</span>
        <div class="seg">
          <button :class="{ on: mcpForm.transport === 'http' }" @click="mcpForm.transport = 'http'">Streamable HTTP</button>
          <button :class="{ on: mcpForm.transport === 'stdio' }" :disabled="!data?.mcpStdio" :title="data?.mcpStdio ? '' : 'Set NEXORA_MCP_STDIO=1 on the backend'" @click="mcpForm.transport = 'stdio'">Local command (stdio)</button>
        </div>
      </div>
      <template v-if="mcpForm.transport === 'http'">
        <label class="fld"><span>Server URL</span><input v-model.trim="mcpForm.url" class="input mono" placeholder="https://mcp.example.com/mcp" /></label>
        <label class="fld"><span>Headers <span class="faint">(one per line, e.g. Authorization: Bearer …)</span></span><textarea v-model="mcpForm.headers" class="textarea mono" rows="3" /></label>
      </template>
      <template v-else>
        <label class="fld"><span>Command</span><input v-model.trim="mcpForm.command" class="input mono" placeholder="npx" /></label>
        <label class="fld"><span>Arguments</span><input v-model="mcpForm.args" class="input mono" placeholder="-y @modelcontextprotocol/server-filesystem /data" /></label>
        <label class="fld"><span>Environment <span class="faint">(KEY=value per line)</span></span><textarea v-model="mcpForm.env" class="textarea mono" rows="3" /></label>
      </template>
      <label class="row fld-inline"><NxToggle v-model="mcpForm.requireApproval" size="sm" label="Ask before each call" />Ask for approval before every tool call</label>
    </template>
    <template #footer>
      <button class="btn btn-ghost" @click="mcpForm = null">Cancel</button>
      <button class="btn btn-primary" :disabled="!mcpForm?.name || busy === 'mcp-save'" @click="saveMcp"><LoaderCircle v-if="busy === 'mcp-save'" class="spin" />{{ mcpForm?.id ? 'Save' : 'Add & list tools' }}</button>
    </template>
  </NxDialog>
</template>

<style scoped>
.kk {
  width: 16px;
  height: 16px;
  color: var(--text-secondary);
  flex: none;
}
.logo.g {
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  border-radius: 5px;
  font-weight: 700;
  font-size: 12px;
  color: #fff;
  background: linear-gradient(135deg, #4285f4, #34a853 55%, #fbbc05 75%, #ea4335);
  flex: none;
}
.setting-row.col {
  flex-direction: column;
  align-items: stretch;
}
.sub {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px 12px;
  border-radius: var(--r-md);
  border: 1px solid var(--border-subtle);
}
.help-line {
  font-size: var(--text-xs);
  color: var(--text-muted);
}
.copy-row {
  gap: 6px;
  padding: 4px 8px;
  border-radius: var(--r-sm);
  background: var(--bg-hover);
  font-size: 12px;
}
.copy-row code {
  flex: 1;
}
.tok {
  width: 220px;
}
.small {
  gap: 6px;
  font-size: var(--text-xs);
}
.tools {
  flex-wrap: wrap;
  gap: 5px;
  padding-left: 26px;
}
.mcp-err {
  display: flex;
  gap: 6px;
  align-items: flex-start;
  padding-left: 26px;
  font-size: var(--text-xs);
  color: var(--danger);
  overflow-wrap: anywhere;
}
.mcp-err svg {
  width: 13px;
  height: 13px;
  flex: none;
  margin-top: 1px;
}
.fld {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-bottom: 12px;
  font-size: var(--text-sm);
}
.fld-inline {
  gap: 8px;
  font-size: var(--text-sm);
}
.seg {
  display: inline-flex;
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  padding: 2px;
  gap: 2px;
  align-self: flex-start;
}
.seg button {
  padding: 5px 10px;
  border-radius: var(--r-sm);
  font-size: var(--text-sm);
  color: var(--text-secondary);
}
.seg button.on {
  background: var(--accent-soft);
  color: var(--accent-text);
}
.seg button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.spin {
  animation: spin 0.9s linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
@media (max-width: 640px) {
  .tok {
    width: 100%;
  }
  .setting-row .control {
    flex-wrap: wrap;
  }
}
</style>
