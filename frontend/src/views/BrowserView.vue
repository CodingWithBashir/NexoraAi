<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { Plus, X, ArrowLeft, ArrowRight, RotateCw, Lock, Hand, ShieldCheck, Navigation, MousePointerClick, Keyboard, ScanText, Camera, PanelRight, Star, Ellipsis, Bot, ArrowDown, ArrowUp, LoaderCircle, CornerDownLeft, Globe } from 'lucide-vue-next'
import MockWebPage from '@/components/agent/MockWebPage.vue'
import NxToggle from '@/components/ui/NxToggle.vue'
import { useUi } from '@/stores/ui'
import { useBackend } from '@/stores/backend'
import { api } from '@/api/client'

const ui = useUi()
const route = useRoute()
const backend = useBackend()

interface El { i: number; tag: string; type: string; label: string; x: number; y: number }
interface Shot { url: string; title: string; image: string; elements: El[]; at: string }
interface BTab { id: number; title: string; url: string; site: 'pricing' | 'article' | 'search'; color: string; shot?: Shot; busy?: boolean; error?: string }
interface Act { icon: unknown; action: string; detail: string; time: string; tab: number }

/* Live = a real sandboxed Chromium on the backend (Playwright). Otherwise: the offline demo below. */
const status = ref<{ enabled: boolean; reason?: string | null } | null>(null)
const live = computed(() => backend.online && !!status.value?.enabled)
const VW = 1280
const VH = 800

const demoTabs: BTab[] = [
  { id: 1, title: 'Deskly — Pricing', url: 'https://deskly.io/pricing', site: 'pricing', color: '#ff7a45' },
  { id: 2, title: 'helpdesk software pricing…', url: 'https://search.example/?q=helpdesk+software+pricing+2026', site: 'search', color: '#4c8dff' },
  { id: 3, title: 'Solid-state cells promise…', url: 'https://techdaily.example/ev/solid-state', site: 'article', color: '#111' },
]
const tabs = ref<BTab[]>(structuredClone(demoTabs))
const activeId = ref(1)
const active = computed(() => tabs.value.find((t) => t.id === activeId.value) ?? tabs.value[0])
const agentControl = ref(true)
const activityOpen = ref(window.innerWidth >= 1100)
const highlight = ref(true)
const address = ref('')
const typed = ref('')

const demoActivity: Act[] = [
  { icon: Navigation, action: 'Navigate', detail: 'deskly.io/pricing', time: '14:02:31', tab: 1 },
  { icon: MousePointerClick, action: 'Click', detail: 'button "Annual"', time: '14:02:36', tab: 1 },
  { icon: ScanText, action: 'Extract', detail: 'table · 3 plans, 9 features', time: '14:02:48', tab: 1 },
  { icon: Camera, action: 'Screenshot', detail: 'pricing-full.png', time: '14:02:49', tab: 1 },
  { icon: Navigation, action: 'New tab', detail: 'search · helpdesk pricing', time: '14:03:02', tab: 2 },
  { icon: Keyboard, action: 'Type', detail: '"helpdesk software pricing 2026"', time: '14:03:04', tab: 2 },
  { icon: MousePointerClick, action: 'Click', detail: 'result #1', time: '14:03:09', tab: 2 },
  { icon: ScanText, action: 'Extract', detail: 'article paragraph · 312 chars', time: '14:05:40', tab: 3 },
]
const activity = ref<Act[]>([...demoActivity])

let nextId = 4
const host = (u: string) => {
  try {
    return new URL(u).host
  } catch {
    return u
  }
}

async function act(action: string, body: Record<string, unknown> = {}, label?: { icon: unknown; action: string; detail: string }) {
  const t = active.value
  if (!live.value || t.busy) return
  t.busy = true
  t.error = undefined
  try {
    const shot = await api.post<Shot>(`/browser/t${t.id}/${action}`, body, 45000)
    t.shot = shot
    t.url = shot.url
    t.title = shot.title || host(shot.url)
    if (t.id === activeId.value) address.value = shot.url
    if (label) activity.value.unshift({ ...label, time: shot.at, tab: t.id })
  } catch (e) {
    t.error = e instanceof Error ? e.message : String(e)
  } finally {
    t.busy = false
  }
}

function go() {
  const u = address.value.trim()
  if (!u) return
  if (!live.value) return ui.toast('Connect the backend (with Playwright installed) to browse for real', 'info')
  const url = /^[a-z]+:\/\//i.test(u) || /^[\w-]+(\.[\w-]+)+(\/|$)/.test(u) ? u : `https://duckduckgo.com/html/?q=${encodeURIComponent(u)}`
  act('open', { url }, { icon: Navigation, action: 'Navigate', detail: host(url.includes('://') ? url : 'https://' + url) })
}
function onShotClick(e: MouseEvent) {
  const img = e.currentTarget as HTMLElement
  const r = img.getBoundingClientRect()
  const x = Math.round(((e.clientX - r.left) / r.width) * VW)
  const y = Math.round(((e.clientY - r.top) / r.height) * VH)
  const hit = active.value.shot?.elements.find((el) => Math.abs(el.x - x) < 24 && Math.abs(el.y - y) < 14)
  act('click', { x, y }, { icon: MousePointerClick, action: 'Click', detail: hit ? `${hit.tag} "${hit.label.slice(0, 40)}"` : `(${x}, ${y})` })
}
function clickEl(el: El) {
  act('click', { index: el.i }, { icon: MousePointerClick, action: 'Click', detail: `${el.tag} "${el.label.slice(0, 40)}"` })
}
let wheelAt = 0
function onWheel(e: WheelEvent) {
  if (!live.value || !active.value.shot) return
  e.preventDefault()
  const now = Date.now()
  if (now - wheelAt < 700) return
  wheelAt = now
  act('scroll', { direction: e.deltaY > 0 ? 'down' : 'up' })
}
function sendTyped(submit: boolean) {
  if (!typed.value) return act('key', { key: 'Enter' }, { icon: Keyboard, action: 'Key', detail: 'Enter' })
  const text = typed.value
  typed.value = ''
  act('type', { text, submit }, { icon: Keyboard, action: 'Type', detail: `"${text.slice(0, 40)}"${submit ? ' ↵' : ''}` })
}
const pos = (el: El) => ({ left: (el.x / VW) * 100 + '%', top: (el.y / VH) * 100 + '%' })

function newTab() {
  tabs.value.push({ id: nextId, title: 'New tab', url: live.value ? '' : 'about:blank', site: 'search', color: 'var(--text-faint)' })
  activeId.value = nextId++
  address.value = ''
}
function selectTab(id: number) {
  activeId.value = id
  address.value = active.value.url
}
function closeTab(id: number) {
  if (tabs.value.length === 1) return
  const i = tabs.value.findIndex((t) => t.id === id)
  if (live.value && tabs.value[i].shot) api.post(`/browser/t${id}/close`, {}).catch(() => {})
  tabs.value.splice(i, 1)
  if (activeId.value === id) selectTab(tabs.value[Math.max(0, i - 1)].id)
}
function takeOver() {
  agentControl.value = !agentControl.value
  ui.toast(agentControl.value ? 'Control returned to Nexora' : 'You have control — Nexora is paused', 'info')
}

onMounted(async () => {
  if (!backend.checked) await backend.connect()
  if (backend.online) status.value = await api.get<{ enabled: boolean; reason?: string }>('/browser/status').catch(() => ({ enabled: false, reason: 'unreachable' }))
  if (live.value) {
    tabs.value = [{ id: 1, title: 'New tab', url: '', site: 'search', color: 'var(--accent)' }]
    activity.value = []
    agentControl.value = false
    const q = typeof route.query.url === 'string' ? route.query.url : ''
    if (q) {
      address.value = q
      go()
    }
  } else {
    address.value = active.value.url
  }
})
onBeforeUnmount(() => {
  if (live.value) for (const t of tabs.value) if (t.shot) api.post(`/browser/t${t.id}/close`, {}).catch(() => {})
})
</script>

<template>
  <div class="browser-page">
    <section class="browser">
      <!-- Tab strip -->
      <div class="tabstrip">
        <div class="tabs" role="tablist">
          <button v-for="t in tabs" :key="t.id" class="btab" :class="{ active: t.id === activeId }" role="tab" :aria-selected="t.id === activeId" @click="selectTab(t.id)">
            <LoaderCircle v-if="t.busy" class="spin fav-spin" /><span v-else class="fav" :style="{ background: t.color }" />
            <span class="truncate">{{ t.title }}</span>
            <span class="x" role="button" aria-label="Close tab" @click.stop="closeTab(t.id)"><X /></span>
          </button>
          <button class="icon-btn icon-btn-sm" aria-label="New tab" @click="newTab"><Plus /></button>
        </div>
        <span class="spacer" />
        <button class="icon-btn" :class="{ active: activityOpen }" title="Activity" aria-label="Toggle activity" @click="activityOpen = !activityOpen"><PanelRight /></button>
      </div>

      <!-- Toolbar -->
      <div class="toolbar">
        <button class="icon-btn" aria-label="Back" :disabled="live && !active.shot" @click="act('back', {}, { icon: ArrowLeft, action: 'Back', detail: '' })"><ArrowLeft /></button>
        <button class="icon-btn" aria-label="Forward" :disabled="live && !active.shot" @click="act('forward', {}, { icon: ArrowRight, action: 'Forward', detail: '' })"><ArrowRight /></button>
        <button class="icon-btn" aria-label="Reload" :disabled="live && !active.shot" @click="active.url && act('open', { url: active.url }, { icon: RotateCw, action: 'Reload', detail: host(active.url) })"><RotateCw /></button>
        <form class="url" @submit.prevent="go">
          <Lock v-if="address.startsWith('https://')" class="lock" /><Globe v-else class="lock" />
          <input v-model="address" aria-label="Address" spellcheck="false" placeholder="Search or enter an address" />
          <Star class="star" />
        </form>
        <span v-if="live" class="ctl"><span class="dot" /><Hand />You're in control</span>
        <span v-else class="ctl" :class="{ agent: agentControl }">
          <span class="dot" :class="agentControl ? 'dot-live' : ''" />
          <template v-if="agentControl"><Bot />Nexora controlling</template>
          <template v-else><Hand />You're in control</template>
        </span>
        <button v-if="!live" class="btn btn-sm" :class="agentControl ? 'btn-secondary' : 'btn-primary'" @click="takeOver"><Hand />{{ agentControl ? 'Take over' : 'Resume agent' }}</button>
        <RouterLink to="/settings/permissions" class="icon-btn" title="Site permissions" aria-label="Site permissions"><ShieldCheck /></RouterLink>
        <button class="icon-btn hide-sm" aria-label="More"><Ellipsis /></button>
      </div>

      <!-- Viewport -->
      <div v-if="live" class="viewport live">
        <div v-if="active.error" class="vp-error" role="alert"><X />{{ active.error }}</div>
        <div v-if="active.shot" class="vp-frame shot" :class="{ busy: active.busy }" @wheel="onWheel">
          <img :src="active.shot.image" :alt="`Screenshot of ${active.shot.url}`" draggable="false" @click="onShotClick" />
          <template v-if="highlight">
            <button v-for="el in active.shot.elements" :key="el.i" class="el-pin" :style="pos(el)" :title="`${el.tag} · ${el.label}`" @click.stop="clickEl(el)">{{ el.i }}</button>
          </template>
        </div>
        <div v-else class="vp-empty">
          <LoaderCircle v-if="active.busy" class="spin" />
          <template v-else>
            <Globe />
            <strong>Sandboxed browser</strong>
            <p class="muted">Type an address or a search above. Click the page to interact, scroll with the wheel, and type into fields below. Cookies stay isolated in this session.</p>
          </template>
        </div>
        <div v-if="active.shot" class="vp-bar">
          <Keyboard class="faint" />
          <input v-model="typed" class="input" placeholder="Type into the focused field…" aria-label="Type into page" @keydown.enter.prevent="sendTyped(true)" />
          <button class="btn btn-ghost btn-sm" :disabled="!typed" @click="sendTyped(false)">Type</button>
          <button class="btn btn-secondary btn-sm" title="Type and press Enter" @click="sendTyped(true)"><CornerDownLeft />Enter</button>
          <span class="spacer" />
          <button class="icon-btn icon-btn-sm" aria-label="Scroll up" @click="act('scroll', { direction: 'up' })"><ArrowUp /></button>
          <button class="icon-btn icon-btn-sm" aria-label="Scroll down" @click="act('scroll', { direction: 'down' })"><ArrowDown /></button>
        </div>
      </div>
      <div v-else class="viewport" :class="{ locked: agentControl }">
        <div v-if="backend.online && status && !status.enabled" class="vp-note">Real browsing is off on the server: {{ status.reason }}. Showing a demo.</div>
        <div class="vp-frame">
          <MockWebPage :site="active.site" :highlight="highlight" :cursor="agentControl" />
        </div>
      </div>
    </section>

    <aside v-if="activityOpen" class="activity">
      <header class="a-head">
        <span class="card-title">Activity</span>
        <span class="faint">{{ activity.length }} actions</span>
        <span class="spacer" />
        <button class="icon-btn icon-btn-sm" aria-label="Close" @click="activityOpen = false"><X /></button>
      </header>
      <div class="a-opts">
        <label class="row muted"><NxToggle v-model="highlight" size="sm" label="Highlight targets" />Highlight targets</label>
      </div>
      <ol class="a-list">
        <li v-if="!activity.length" class="faint a-none">Your actions will appear here.</li>
        <li v-for="(a, i) in activity" :key="i" :class="{ cur: a.tab === activeId }" @click="tabs.some((t) => t.id === a.tab) && selectTab(a.tab)">
          <span class="a-ico"><component :is="(a.icon as any)" /></span>
          <div class="grow">
            <div class="a-action">{{ a.action }}</div>
            <code class="faint truncate a-detail">{{ a.detail }}</code>
          </div>
          <span class="faint tabular a-time">{{ a.time }}</span>
        </li>
      </ol>
      <footer class="a-foot">
        <div class="row faint"><ShieldCheck />{{ live ? 'Live Chromium · public sites only · cookies isolated' : 'Sandboxed Chromium · cookies isolated per task' }}</div>
      </footer>
    </aside>
  </div>
</template>

<style scoped>
.viewport.live {
  display: flex;
  flex-direction: column;
  gap: 10px;
  overflow: auto;
}
.vp-frame.shot {
  position: relative;
  aspect-ratio: 1280 / 800;
  height: auto;
  width: min(100%, calc((100dvh - 210px) * 1.6));
  margin: 0 auto;
  overflow: hidden;
  flex: none;
  cursor: pointer;
  transition: opacity var(--dur) var(--ease);
}
.vp-frame.shot.busy {
  opacity: 0.6;
  cursor: progress;
}
.vp-frame.shot img {
  display: block;
  width: 100%;
  height: 100%;
  user-select: none;
}
.el-pin {
  position: absolute;
  transform: translate(-50%, -50%);
  min-width: 16px;
  height: 16px;
  padding: 0 3px;
  border-radius: var(--r-full);
  background: var(--accent);
  color: var(--on-accent);
  font: 600 9.5px/16px var(--font-mono, monospace);
  opacity: 0.75;
  border: 0;
  cursor: pointer;
}
.el-pin:hover {
  opacity: 1;
  outline: 2px solid var(--accent-soft);
}
.vp-empty {
  flex: 1;
  display: grid;
  place-content: center;
  justify-items: center;
  gap: 8px;
  text-align: center;
  max-width: 420px;
  margin: 0 auto;
}
.vp-empty svg {
  width: 26px;
  height: 26px;
  color: var(--text-faint);
}
.vp-empty p {
  margin: 0;
  font-size: var(--text-sm);
  line-height: 1.5;
}
.vp-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: none;
}
.vp-bar .input {
  flex: 1;
  max-width: 420px;
}
.vp-bar > svg {
  width: 15px;
  height: 15px;
}
.vp-error,
.vp-note {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  border-radius: var(--r-md);
  font-size: var(--text-sm);
  background: var(--danger-soft);
  color: var(--danger);
  flex: none;
}
.vp-note {
  background: var(--warning-soft);
  color: var(--warning);
  margin-bottom: 10px;
}
.vp-error svg {
  width: 14px;
  height: 14px;
}
.a-none {
  padding: 10px 14px;
  font-size: var(--text-sm);
  cursor: default;
}
.spin {
  animation: spin 0.9s linear infinite;
}
.fav-spin {
  width: 12px;
  height: 12px;
  color: var(--accent);
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
.browser-page {
  display: flex;
  height: 100%;
  min-height: 0;
}
.browser {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.tabstrip {
  display: flex;
  align-items: flex-end;
  gap: 6px;
  padding: 8px 10px 0;
  background: var(--bg);
  border-bottom: 1px solid var(--border);
  flex: none;
}
.tabs {
  display: flex;
  align-items: center;
  gap: 2px;
  overflow-x: auto;
  scrollbar-width: none;
  min-width: 0;
  padding-bottom: 0;
}
.btab {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 200px;
  min-width: 120px;
  height: 34px;
  padding: 0 6px 0 12px;
  border-radius: var(--r-md) var(--r-md) 0 0;
  border: 1px solid transparent;
  border-bottom: 0;
  font-size: var(--text-xs);
  color: var(--text-muted);
  position: relative;
  top: 1px;
}
.btab:hover {
  background: var(--bg-hover);
}
.btab.active {
  background: var(--bg-canvas);
  border-color: var(--border);
  color: var(--text);
}
.fav {
  width: 12px;
  height: 12px;
  border-radius: 3px;
  flex: none;
}
.btab .truncate {
  flex: 1;
  text-align: left;
}
.x {
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  border-radius: 4px;
  opacity: 0;
}
.x svg {
  width: 12px;
  height: 12px;
}
.btab:hover .x,
.btab.active .x {
  opacity: 1;
}
.x:hover {
  background: var(--bg-active);
}
.tabstrip > .icon-btn {
  margin-bottom: 3px;
}
.toolbar {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 8px 10px;
  border-bottom: 1px solid var(--border);
  flex: none;
}
.url {
  flex: 1;
  min-width: 120px;
  display: flex;
  align-items: center;
  gap: 8px;
  height: 32px;
  padding: 0 12px;
  margin: 0 6px;
  border-radius: var(--r-full);
  background: var(--bg-raised);
  border: 1px solid var(--border);
}
.url:focus-within {
  border-color: var(--accent);
}
.url input {
  flex: 1;
  min-width: 0;
  background: none;
  border: 0;
  outline: none;
  font-size: var(--text-sm);
  color: var(--text-secondary);
}
.lock {
  width: 13px;
  height: 13px;
  color: var(--success);
}
.star {
  width: 14px;
  height: 14px;
  color: var(--text-faint);
}
.ctl {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 26px;
  padding: 0 10px;
  border-radius: var(--r-full);
  font-size: var(--text-xs);
  font-weight: 500;
  white-space: nowrap;
  background: var(--bg-raised);
  color: var(--text-secondary);
  margin-right: 4px;
}
.ctl svg {
  width: 13px;
  height: 13px;
}
.ctl.agent {
  background: var(--aqua-soft);
  color: var(--text);
}
.ctl .dot {
  color: var(--text-faint);
}
.ctl.agent .dot {
  color: var(--nx-aqua);
}
.viewport {
  flex: 1;
  min-height: 0;
  padding: 14px;
  background: var(--bg-inset);
}
.vp-frame {
  height: 100%;
  overflow: auto;
  border-radius: var(--r-md);
  box-shadow: var(--shadow-md);
  border: 1px solid var(--border);
  position: relative;
}
.viewport.locked .vp-frame {
  outline: 2px solid color-mix(in srgb, var(--nx-aqua) 55%, transparent);
  outline-offset: -1px;
}
.activity {
  width: 320px;
  flex: none;
  border-left: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  background: var(--bg-canvas);
}
.a-head {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 43px;
  padding: 0 10px 0 16px;
  border-bottom: 1px solid var(--border-subtle);
}
.a-opts {
  padding: 10px 16px;
  border-bottom: 1px solid var(--border-subtle);
  font-size: var(--text-xs);
}
.a-list {
  list-style: none;
  margin: 0;
  padding: 6px;
  overflow-y: auto;
  flex: 1;
}
.a-list li {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: var(--r-md);
  cursor: pointer;
  opacity: 0.55;
}
.a-list li.cur {
  opacity: 1;
}
.a-list li:hover {
  background: var(--bg-hover);
  opacity: 1;
}
.a-ico {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 7px;
  background: var(--bg-raised);
  border: 1px solid var(--border);
  color: var(--text-secondary);
  flex: none;
}
.a-ico svg {
  width: 13px;
  height: 13px;
}
.a-action {
  font-weight: 500;
}
.a-detail {
  display: block;
  font-size: 11px;
}
.a-time {
  font-size: 11px;
}
.a-foot {
  padding: 10px 16px;
  border-top: 1px solid var(--border-subtle);
  font-size: 11px;
}
.a-foot svg {
  width: 13px;
  height: 13px;
}
@media (max-width: 1099px) {
  .activity {
    position: absolute;
    right: 0;
    top: 0;
    bottom: 0;
    z-index: 5;
    box-shadow: var(--shadow-lg);
  }
  .browser-page {
    position: relative;
  }
}
@media (max-width: 720px) {
  .ctl,
  .hide-sm {
    display: none;
  }
  .viewport {
    padding: 0;
  }
  .vp-frame {
    border-radius: 0;
  }
}
</style>
