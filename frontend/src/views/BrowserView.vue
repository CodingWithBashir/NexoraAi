<script setup lang="ts">
import { computed, ref } from 'vue'
import { Plus, X, ArrowLeft, ArrowRight, RotateCw, Lock, Hand, ShieldCheck, Navigation, MousePointerClick, Keyboard, ScanText, Camera, PanelRight, Star, Ellipsis, Bot } from 'lucide-vue-next'
import MockWebPage from '@/components/agent/MockWebPage.vue'
import NxToggle from '@/components/ui/NxToggle.vue'
import { useUi } from '@/stores/ui'

const ui = useUi()
interface BTab { id: number; title: string; url: string; site: 'pricing' | 'article' | 'search'; color: string }
const tabs = ref<BTab[]>([
  { id: 1, title: 'Deskly — Pricing', url: 'https://deskly.io/pricing', site: 'pricing', color: '#ff7a45' },
  { id: 2, title: 'helpdesk software pricing…', url: 'https://search.example/?q=helpdesk+software+pricing+2026', site: 'search', color: '#4c8dff' },
  { id: 3, title: 'Solid-state cells promise…', url: 'https://techdaily.example/ev/solid-state', site: 'article', color: '#111' },
])
const activeId = ref(1)
const active = computed(() => tabs.value.find((t) => t.id === activeId.value) ?? tabs.value[0])
const agentControl = ref(true)
const activityOpen = ref(window.innerWidth >= 1100)
const highlight = ref(true)

const activity = [
  { icon: Navigation, action: 'Navigate', detail: 'deskly.io/pricing', time: '14:02:31', tab: 1 },
  { icon: MousePointerClick, action: 'Click', detail: 'button "Annual"', time: '14:02:36', tab: 1 },
  { icon: ScanText, action: 'Extract', detail: 'table · 3 plans, 9 features', time: '14:02:48', tab: 1 },
  { icon: Camera, action: 'Screenshot', detail: 'pricing-full.png', time: '14:02:49', tab: 1 },
  { icon: Navigation, action: 'New tab', detail: 'search · helpdesk pricing', time: '14:03:02', tab: 2 },
  { icon: Keyboard, action: 'Type', detail: '"helpdesk software pricing 2026"', time: '14:03:04', tab: 2 },
  { icon: MousePointerClick, action: 'Click', detail: 'result #1', time: '14:03:09', tab: 2 },
  { icon: ScanText, action: 'Extract', detail: 'article paragraph · 312 chars', time: '14:05:40', tab: 3 },
]

let nextId = 4
function newTab() {
  tabs.value.push({ id: nextId, title: 'New tab', url: 'about:blank', site: 'search', color: 'var(--text-faint)' })
  activeId.value = nextId++
}
function closeTab(id: number) {
  if (tabs.value.length === 1) return
  const i = tabs.value.findIndex((t) => t.id === id)
  tabs.value.splice(i, 1)
  if (activeId.value === id) activeId.value = tabs.value[Math.max(0, i - 1)].id
}
function takeOver() {
  agentControl.value = !agentControl.value
  ui.toast(agentControl.value ? 'Control returned to Nexora' : 'You have control — Nexora is paused', 'info')
}
</script>

<template>
  <div class="browser-page">
    <section class="browser">
      <!-- Tab strip -->
      <div class="tabstrip">
        <div class="tabs" role="tablist">
          <button v-for="t in tabs" :key="t.id" class="btab" :class="{ active: t.id === activeId }" role="tab" :aria-selected="t.id === activeId" @click="activeId = t.id">
            <span class="fav" :style="{ background: t.color }" />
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
        <button class="icon-btn" aria-label="Back"><ArrowLeft /></button>
        <button class="icon-btn" aria-label="Forward"><ArrowRight /></button>
        <button class="icon-btn" aria-label="Reload"><RotateCw /></button>
        <div class="url">
          <Lock class="lock" />
          <input :value="active.url" aria-label="Address" spellcheck="false" />
          <Star class="star" />
        </div>
        <span class="ctl" :class="{ agent: agentControl }">
          <span class="dot" :class="agentControl ? 'dot-live' : ''" />
          <template v-if="agentControl"><Bot />Nexora controlling</template>
          <template v-else><Hand />You're in control</template>
        </span>
        <button class="btn btn-sm" :class="agentControl ? 'btn-secondary' : 'btn-primary'" @click="takeOver"><Hand />{{ agentControl ? 'Take over' : 'Resume agent' }}</button>
        <RouterLink to="/settings/permissions" class="icon-btn" title="Site permissions" aria-label="Site permissions"><ShieldCheck /></RouterLink>
        <button class="icon-btn hide-sm" aria-label="More"><Ellipsis /></button>
      </div>

      <!-- Viewport -->
      <div class="viewport" :class="{ locked: agentControl }">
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
        <li v-for="(a, i) in activity" :key="i" :class="{ cur: a.tab === activeId }" @click="activeId = a.tab">
          <span class="a-ico"><component :is="a.icon" /></span>
          <div class="grow">
            <div class="a-action">{{ a.action }}</div>
            <code class="faint truncate a-detail">{{ a.detail }}</code>
          </div>
          <span class="faint tabular a-time">{{ a.time }}</span>
        </li>
      </ol>
      <footer class="a-foot">
        <div class="row faint"><ShieldCheck />Sandboxed Chromium · cookies isolated per task</div>
      </footer>
    </aside>
  </div>
</template>

<style scoped>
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
