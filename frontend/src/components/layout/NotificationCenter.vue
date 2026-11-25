<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { X, TriangleAlert, CircleCheck, CircleX, Info, CheckCheck, BellOff } from 'lucide-vue-next'
import { useUi } from '@/stores/ui'
import NxEmpty from '@/components/ui/NxEmpty.vue'

const ui = useUi()
const router = useRouter()
const filter = ref<'all' | 'unread'>('all')
const list = computed(() => (filter.value === 'unread' ? ui.notifications.filter((n) => !n.read) : ui.notifications))
const icons = { approval: TriangleAlert, success: CircleCheck, error: CircleX, info: Info }

function open(n: (typeof ui.notifications)[number]) {
  n.read = true
  if (n.to) router.push(n.to)
  ui.notificationsOpen = false
}
function markAll() {
  ui.notifications.forEach((n) => (n.read = true))
}
</script>

<template>
  <Transition name="drawer">
    <div v-if="ui.notificationsOpen" class="nc-scrim" @mousedown.self="ui.notificationsOpen = false" @keydown.esc="ui.notificationsOpen = false">
      <aside class="nc" role="dialog" aria-label="Notifications">
        <header class="nc-head">
          <h2>Notifications</h2>
          <span class="spacer" />
          <button class="btn btn-ghost btn-sm" @click="markAll"><CheckCheck />Mark all read</button>
          <button class="icon-btn" aria-label="Close" @click="ui.notificationsOpen = false"><X /></button>
        </header>
        <div class="nc-filter">
          <button class="chip" :class="{ active: filter === 'all' }" @click="filter = 'all'">All</button>
          <button class="chip" :class="{ active: filter === 'unread' }" @click="filter = 'unread'">
            Unread <span class="count">{{ ui.notifications.filter((n) => !n.read).length }}</span>
          </button>
        </div>
        <div class="nc-list">
          <NxEmpty v-if="!list.length" :icon="BellOff" title="You're all caught up" body="Approvals, completions and failures will appear here." />
          <button v-for="n in list" :key="n.id" class="nc-item" :class="[{ unread: !n.read }, n.kind]" @click="open(n)">
            <span class="nc-ico"><component :is="icons[n.kind]" /></span>
            <span class="grow">
              <span class="row"><strong>{{ n.title }}</strong><span class="spacer" /><span class="faint t">{{ n.time }}</span></span>
              <span class="muted body">{{ n.body }}</span>
              <span v-if="n.kind === 'approval'" class="row acts">
                <span class="btn btn-primary btn-sm">Review</span>
              </span>
            </span>
            <span v-if="!n.read" class="udot" />
          </button>
        </div>
      </aside>
    </div>
  </Transition>
</template>

<style scoped>
.nc-scrim {
  position: fixed;
  inset: 0;
  z-index: var(--z-modal);
  background: var(--scrim);
  display: flex;
  justify-content: flex-end;
}
.nc {
  width: min(400px, 100vw);
  height: 100%;
  background: var(--bg-elevated);
  border-left: 1px solid var(--border);
  box-shadow: var(--shadow-lg);
  display: flex;
  flex-direction: column;
}
.nc-head {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 14px 12px 10px 18px;
}
.nc-head h2 {
  font-size: var(--text-lg);
}
.nc-filter {
  display: flex;
  gap: 6px;
  padding: 0 18px 12px;
  border-bottom: 1px solid var(--border);
}
.nc-list {
  overflow-y: auto;
  flex: 1;
}
.nc-item {
  position: relative;
  display: flex;
  gap: 12px;
  width: 100%;
  text-align: left;
  padding: 14px 18px;
  border-bottom: 1px solid var(--border-subtle);
}
.nc-item:hover {
  background: var(--bg-hover);
}
.nc-item .body {
  display: block;
  margin-top: 2px;
}
.t {
  font-size: var(--text-xs);
}
.nc-ico {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  flex: none;
}
.nc-ico svg {
  width: 15px;
  height: 15px;
}
.approval .nc-ico { background: var(--warning-soft); color: var(--warning); }
.success .nc-ico { background: var(--success-soft); color: var(--success); }
.error .nc-ico { background: var(--danger-soft); color: var(--danger); }
.info .nc-ico { background: var(--info-soft); color: var(--info); }
.acts {
  margin-top: 8px;
}
.udot {
  position: absolute;
  left: 7px;
  top: 24px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent);
}
.drawer-enter-active,
.drawer-leave-active {
  transition: opacity var(--dur) var(--ease);
}
.drawer-enter-active .nc,
.drawer-leave-active .nc {
  transition: transform var(--dur-slow) var(--ease);
}
.drawer-enter-from,
.drawer-leave-to {
  opacity: 0;
}
.drawer-enter-from .nc,
.drawer-leave-to .nc {
  transform: translateX(24px);
}
</style>
