<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { Mail, Webhook, Plus, Trash2, Send, LoaderCircle, PlugZap, Check, X, Copy, Server, Pencil } from 'lucide-vue-next'
import NxToggle from '@/components/ui/NxToggle.vue'
import NxDialog from '@/components/ui/NxDialog.vue'
import { api } from '@/api/client'
import { useUi } from '@/stores/ui'
import { useBackend } from '@/stores/backend'

type Format = 'json' | 'slack' | 'discord'
interface Hook { id: string; name?: string; url: string; format: Format; events: string[]; enabled: boolean; hasSecret: boolean }
interface LogEntry { time: string; channel: string; event: string; ok: boolean; detail: string }
interface Smtp { host: string; port: number; user: string; from: string; tls: string; hasPassword: boolean; source: 'settings' | 'env' | null }
interface NotifyState {
  events: Record<string, string>
  email: { enabled: boolean; to: string[]; events: string[]; smtp: Smtp }
  webhooks: Hook[]
  log: LogEntry[]
  smtpConfigured: boolean
  secret?: string
}

const ui = useUi()
const backend = useBackend()
const data = ref<NotifyState | null>(null)
const busy = ref('')
const err = (e: unknown) => ui.toast(e instanceof Error ? e.message : String(e), 'error')
const recipients = ref('')
const smtp = reactive({ host: '', port: 587, user: '', password: '', from: '', tls: 'starttls' })
const showSmtp = ref(false)

function apply(s: NotifyState) {
  data.value = s
  recipients.value = s.email.to.join(', ')
}
async function load() {
  if (!backend.online) return
  try {
    apply(await api.get<NotifyState>('/notify'))
  } catch (e) {
    err(e)
  }
}
onMounted(load)

async function putEmail(body: Record<string, unknown>, ok?: string) {
  busy.value = 'email'
  try {
    apply(await api.put<NotifyState>('/notify/email', body))
    if (ok) ui.toast(ok, 'success')
  } catch (e) {
    err(e)
  } finally {
    busy.value = ''
  }
}
function toggleEmailEvent(ev: string, on: boolean) {
  if (!data.value) return
  const set = new Set(data.value.email.events)
  if (on) set.add(ev)
  else set.delete(ev)
  putEmail({ events: [...set] })
}
function openSmtp() {
  const s = data.value?.email.smtp
  Object.assign(smtp, { host: s?.source === 'settings' ? s.host : '', port: s?.port ?? 587, user: s?.source === 'settings' ? s.user : '', password: '', from: s?.source === 'settings' ? s.from : '', tls: s?.tls ?? 'starttls' })
  showSmtp.value = true
}
async function saveSmtp() {
  await putEmail({ smtp: { ...smtp, port: Number(smtp.port) || 587 } }, smtp.host ? 'SMTP server saved' : 'Using the server environment for SMTP')
  showSmtp.value = false
}

async function test(channel: string) {
  busy.value = `test-${channel}`
  try {
    const r = await api.post<{ ok: boolean; message: string }>('/notify/test', { channel }, 30000)
    ui.toast(r.message, r.ok ? 'success' : 'error')
    await load()
  } catch (e) {
    err(e)
  } finally {
    busy.value = ''
  }
}

/* ---- webhooks ---- */
interface HookForm { id?: string; name: string; url: string; format: Format; events: string[] }
const hookForm = ref<HookForm | null>(null)
const newSecret = ref('')
function openHook(h?: Hook) {
  hookForm.value = h ? { id: h.id, name: h.name ?? '', url: h.url, format: h.format, events: [...h.events] } : { name: '', url: '', format: 'json', events: ['task.completed', 'task.failed', 'approval.needed'] }
}
const guessFormat = (url: string): Format => (url.includes('hooks.slack.com') ? 'slack' : /discord(app)?\.com\/api\/webhooks/.test(url) ? 'discord' : 'json')
function onUrl() {
  if (hookForm.value && !hookForm.value.id) hookForm.value.format = guessFormat(hookForm.value.url)
}
async function saveHook() {
  const f = hookForm.value
  if (!f) return
  busy.value = 'hook'
  try {
    const body = { name: f.name, url: f.url, format: f.format, events: f.events }
    if (f.id) apply(await api.put<NotifyState>(`/notify/webhooks/${f.id}`, body))
    else {
      const r = await api.post<NotifyState>('/notify/webhooks', body)
      apply(r)
      if (r.secret) newSecret.value = r.secret
    }
    hookForm.value = null
  } catch (e) {
    err(e)
  } finally {
    busy.value = ''
  }
}
async function patchHook(h: Hook, patch: Partial<Hook>) {
  try {
    apply(await api.put<NotifyState>(`/notify/webhooks/${h.id}`, patch))
  } catch (e) {
    err(e)
  }
}
async function removeHook(h: Hook) {
  if (!confirm(`Delete webhook “${h.name || h.url}”?`)) return
  await api.del(`/notify/webhooks/${h.id}`)
  await load()
}
async function copySecret() {
  await navigator.clipboard.writeText(newSecret.value)
  ui.toast('Secret copied', 'success')
}
const formatLabel: Record<Format, string> = { json: 'JSON (signed)', slack: 'Slack', discord: 'Discord' }
const smtpLabel = computed(() => {
  const s = data.value?.email.smtp
  if (!s?.host) return 'Not configured'
  return `${s.host}:${s.port} · ${s.tls}${s.source === 'env' ? ' (from server environment)' : ''}`
})
const when = (iso: string) => new Date(iso).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
</script>

<template>
  <section class="setting-section">
    <h2>Notifications</h2>
    <p class="desc">Get told when tasks finish, fail or need your approval — even when Nexora isn't open. In-app notifications are always on; these channels are extra.</p>
    <div v-if="!backend.online" class="setting-group"><div class="setting-row"><PlugZap class="kk" /><div class="meta"><div class="title">Backend offline</div><div class="help">Start the Python backend to configure notifications.</div></div></div></div>
  </section>

  <template v-if="data">
    <section class="setting-section">
      <h2>Email</h2>
      <p class="desc">Sent through your own SMTP server (Gmail with an app password, SES, Mailgun, Postmark…).</p>
      <div class="setting-group">
        <div class="setting-row">
          <Mail class="kk" />
          <div class="meta"><div class="title">Email notifications</div><div class="help">{{ data.smtpConfigured ? 'Delivered to the recipients below.' : 'Configure an SMTP server first.' }}</div></div>
          <div class="control"><NxToggle :model-value="data.email.enabled" :label="'Email notifications'" @update:model-value="(v: boolean) => putEmail({ enabled: v })" /></div>
        </div>
        <div class="setting-row">
          <Server class="kk" />
          <div class="meta"><div class="title">SMTP server</div><div class="help mono">{{ smtpLabel }}</div></div>
          <div class="control"><button class="btn btn-secondary btn-sm" @click="openSmtp"><Pencil />{{ data.email.smtp.source === 'settings' ? 'Change' : 'Set up' }}</button></div>
        </div>
        <div class="setting-row">
          <div class="meta"><div class="title">Recipients</div><div class="help">Comma-separated addresses.</div></div>
          <div class="control wide">
            <input v-model="recipients" class="input" placeholder="you@example.com" aria-label="Recipients" @change="putEmail({ to: recipients }, 'Recipients saved')" />
            <button class="btn btn-secondary btn-sm" :disabled="!data.smtpConfigured || !data.email.to.length || busy === 'test-email'" @click="test('email')"><LoaderCircle v-if="busy === 'test-email'" class="spin" /><Send v-else />Test</button>
          </div>
        </div>
        <div class="setting-row col">
          <div class="meta"><div class="title">Email me when</div></div>
          <div class="evs">
            <label v-for="(label, ev) in data.events" :key="ev" class="ev"><input type="checkbox" :checked="data.email.events.includes(ev)" @change="toggleEmailEvent(ev, ($event.target as HTMLInputElement).checked)" />{{ label }}</label>
          </div>
        </div>
      </div>
    </section>

    <section class="setting-section">
      <div class="row"><h2 class="grow" style="font-size: var(--text-lg)">Webhooks</h2><button class="btn btn-secondary btn-sm" @click="openHook()"><Plus />Add webhook</button></div>
      <p class="desc">Post events to Slack, Discord, Zapier, n8n or your own endpoint. JSON webhooks are signed with HMAC-SHA256 in the <span class="mono">X-Nexora-Signature</span> header.</p>
      <div class="setting-group">
        <div v-if="!data.webhooks.length" class="setting-row"><Webhook class="kk" /><div class="meta"><div class="help">No webhooks yet.</div></div></div>
        <div v-for="h in data.webhooks" :key="h.id" class="setting-row">
          <Webhook class="kk" />
          <div class="meta">
            <div class="title">{{ h.name || formatLabel[h.format] }} <span class="pill" style="margin-left: 4px">{{ formatLabel[h.format] }}</span></div>
            <div class="help mono truncate">{{ h.url }}</div>
            <div class="help">{{ h.events.map((e) => data!.events[e] ?? e).join(' · ') || 'No events' }}</div>
          </div>
          <div class="control">
            <button class="btn btn-ghost btn-sm" :disabled="busy === `test-${h.id}`" @click="test(h.id)"><LoaderCircle v-if="busy === `test-${h.id}`" class="spin" /><Send v-else />Test</button>
            <NxToggle :model-value="h.enabled" size="sm" :label="`Enable ${h.name || h.url}`" @update:model-value="(v: boolean) => patchHook(h, { enabled: v })" />
            <button class="icon-btn icon-btn-sm" title="Edit" aria-label="Edit" @click="openHook(h)"><Pencil /></button>
            <button class="icon-btn icon-btn-sm" title="Delete" aria-label="Delete" @click="removeHook(h)"><Trash2 /></button>
          </div>
        </div>
      </div>
    </section>

    <section class="setting-section">
      <h2>Delivery log</h2>
      <p class="desc">The last 20 deliveries across all channels.</p>
      <div class="setting-group">
        <div v-if="!data.log.length" class="setting-row"><div class="meta"><div class="help">Nothing sent yet.</div></div></div>
        <div v-for="(l, i) in data.log" :key="i" class="setting-row log">
          <span class="st" :class="l.ok ? 'ok' : 'bad'"><Check v-if="l.ok" /><X v-else /></span>
          <span class="faint tabular t">{{ when(l.time) }}</span>
          <span class="pill">{{ l.channel }}</span>
          <span class="muted ev-name">{{ data.events[l.event] ?? l.event }}</span>
          <span class="faint truncate grow">{{ l.detail }}</span>
        </div>
      </div>
    </section>
  </template>

  <NxDialog :open="showSmtp" title="SMTP server" :width="500" @close="showSmtp = false">
    <p class="muted" style="margin: 0 0 12px; font-size: var(--text-sm)">Leave the host empty to use the server's <span class="mono">NEXORA_SMTP_*</span> environment variables instead.</p>
    <div class="row" style="gap: 10px">
      <label class="fld grow"><span>Host</span><input v-model.trim="smtp.host" class="input mono" placeholder="smtp.gmail.com" /></label>
      <label class="fld" style="width: 100px"><span>Port</span><input v-model.number="smtp.port" class="input mono" type="number" /></label>
    </div>
    <label class="fld"><span>Security</span><select v-model="smtp.tls" class="select"><option value="starttls">STARTTLS (587)</option><option value="ssl">SSL/TLS (465)</option><option value="none">None (local relay)</option></select></label>
    <label class="fld"><span>Username</span><input v-model.trim="smtp.user" class="input" autocomplete="off" /></label>
    <label class="fld"><span>Password</span><input v-model="smtp.password" class="input" type="password" autocomplete="new-password" :placeholder="data?.email.smtp.hasPassword && data.email.smtp.source === 'settings' ? 'Leave blank to keep' : 'App password'" /></label>
    <label class="fld"><span>From address</span><input v-model.trim="smtp.from" class="input" placeholder="Nexora <nexora@example.com>" /></label>
    <template #footer>
      <button class="btn btn-ghost" @click="showSmtp = false">Cancel</button>
      <button class="btn btn-primary" :disabled="busy === 'email'" @click="saveSmtp">Save</button>
    </template>
  </NxDialog>

  <NxDialog :open="!!hookForm" :title="hookForm?.id ? 'Edit webhook' : 'Add webhook'" :width="520" @close="hookForm = null">
    <template v-if="hookForm && data">
      <label class="fld"><span>Name <span class="faint">(optional)</span></span><input v-model="hookForm.name" class="input" placeholder="Team channel" /></label>
      <label class="fld"><span>URL</span><input v-model.trim="hookForm.url" class="input mono" placeholder="https://hooks.slack.com/services/…" @input="onUrl" /></label>
      <label class="fld"><span>Format</span><select v-model="hookForm.format" class="select"><option value="json">JSON (signed, for your own endpoint / Zapier / n8n)</option><option value="slack">Slack incoming webhook</option><option value="discord">Discord webhook</option></select></label>
      <div class="fld">
        <span>Events</span>
        <div class="evs">
          <label v-for="(label, ev) in data.events" :key="ev" class="ev"><input v-model="hookForm.events" type="checkbox" :value="ev" />{{ label }}</label>
        </div>
      </div>
    </template>
    <template #footer>
      <button class="btn btn-ghost" @click="hookForm = null">Cancel</button>
      <button class="btn btn-primary" :disabled="!hookForm?.url || busy === 'hook'" @click="saveHook">Save</button>
    </template>
  </NxDialog>

  <NxDialog :open="!!newSecret" title="Signing secret" :width="480" @close="newSecret = ''">
    <p class="muted" style="margin: 0 0 10px; font-size: var(--text-sm)">Use this to verify the <span class="mono">X-Nexora-Signature</span> header (<span class="mono">sha256=HMAC(secret, body)</span>). It won't be shown again.</p>
    <div class="row copy-row"><code class="mono grow" style="overflow-wrap: anywhere">{{ newSecret }}</code><button class="icon-btn icon-btn-sm" aria-label="Copy secret" @click="copySecret"><Copy /></button></div>
    <template #footer><button class="btn btn-primary" @click="newSecret = ''">Done</button></template>
  </NxDialog>
</template>

<style scoped>
.kk {
  width: 16px;
  height: 16px;
  color: var(--text-secondary);
  flex: none;
}
.setting-row.col {
  flex-direction: column;
  align-items: stretch;
  gap: 8px;
}
.control.wide .input {
  width: 260px;
}
.evs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 16px;
}
.ev {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: var(--text-sm);
}
.ev input {
  accent-color: var(--accent);
}
.log {
  padding: 8px 16px;
  gap: 10px;
  font-size: 12.5px;
}
.st {
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  flex: none;
}
.st svg {
  width: 11px;
  height: 11px;
}
.st.ok {
  color: var(--success);
  background: color-mix(in srgb, var(--success) 15%, transparent);
}
.st.bad {
  color: var(--danger);
  background: color-mix(in srgb, var(--danger) 15%, transparent);
}
.t {
  width: 110px;
  flex: none;
}
.ev-name {
  flex: none;
}
.fld {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-bottom: 12px;
  font-size: var(--text-sm);
}
.copy-row {
  gap: 6px;
  padding: 8px 10px;
  border-radius: var(--r-sm);
  background: var(--bg-hover);
  font-size: 12px;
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
  .control.wide .input {
    width: 100%;
  }
  .setting-row .control {
    flex-wrap: wrap;
  }
  .t {
    display: none;
  }
}
</style>
