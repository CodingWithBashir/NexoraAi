<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Menu, Search, Bell, House, MessageSquare, ListTodo, FolderOpen, Ellipsis, CircleCheck, CircleX, Info } from 'lucide-vue-next'
import AppSidebar from './AppSidebar.vue'
import CommandPalette from './CommandPalette.vue'
import NotificationCenter from './NotificationCenter.vue'
import NxLogo from '@/components/ui/NxLogo.vue'
import { useUi } from '@/stores/ui'
import { useTasks } from '@/stores/tasks'
import { useBackend } from '@/stores/backend'

const ui = useUi()
const tasks = useTasks()
const route = useRoute()
const router = useRouter()

/* Breakpoints (design/design-system/README.md §7): mobile < 768 ≤ tablet < 1180 ≤ desktop */
const width = ref(window.innerWidth)
const onResize = () => (width.value = window.innerWidth)
const isMobile = computed(() => width.value < 768)
const isTablet = computed(() => width.value >= 768 && width.value < 1180)
const rail = computed(() => isTablet.value || ui.sidebarCollapsed || !!route.meta.bare)

const unread = computed(() => ui.notifications.filter((n) => !n.read).length)

function onKey(e: KeyboardEvent) {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    ui.commandOpen = !ui.commandOpen
  } else if (e.key === 'Escape') {
    ui.commandOpen = false
    ui.notificationsOpen = false
    ui.mobileNavOpen = false
  }
}
onMounted(() => {
  window.addEventListener('resize', onResize)
  window.addEventListener('keydown', onKey)
  useBackend()
    .connect()
    .then((online) => {
      if (!online) tasks.startSimulation()
    })
})
onBeforeUnmount(() => {
  window.removeEventListener('resize', onResize)
  window.removeEventListener('keydown', onKey)
})
watch(() => route.fullPath, () => (ui.mobileNavOpen = false))

const tabs = [
  { to: '/', label: 'Home', icon: House, exact: true },
  { to: '/chat', label: 'Chat', icon: MessageSquare },
  { to: '/tasks', label: 'Tasks', icon: ListTodo },
  { to: '/files', label: 'Files', icon: FolderOpen },
]
const isTab = (to: string, exact?: boolean) => (exact ? route.path === to : route.path.startsWith(to))
const toastIcon = { success: CircleCheck, error: CircleX, info: Info }
</script>

<template>
  <div class="shell" :class="{ mobile: isMobile }">
    <AppSidebar v-if="!isMobile" :rail="rail" :mobile="false" />

    <!-- Mobile drawer -->
    <Transition name="mnav">
      <div v-if="isMobile && ui.mobileNavOpen" class="mnav-scrim" @mousedown.self="ui.mobileNavOpen = false">
        <AppSidebar :rail="false" :mobile="true" />
      </div>
    </Transition>

    <div class="main">
      <header v-if="isMobile" class="m-top">
        <button class="icon-btn" aria-label="Open menu" @click="ui.mobileNavOpen = true"><Menu /></button>
        <NxLogo :size="20" wordmark />
        <span class="spacer" />
        <button class="icon-btn" aria-label="Search" @click="ui.commandOpen = true"><Search /></button>
        <button class="icon-btn" aria-label="Notifications" @click="ui.notificationsOpen = true">
          <Bell /><span v-if="unread" class="m-dot" />
        </button>
      </header>

      <main class="view">
        <RouterView v-slot="{ Component }">
          <component :is="Component" :key="route.matched[0]?.path" />
        </RouterView>
      </main>

      <nav v-if="isMobile" class="m-tabs" aria-label="Primary">
        <button v-for="t in tabs" :key="t.to" class="m-tab" :class="{ active: isTab(t.to, t.exact) }" @click="router.push(t.to)">
          <component :is="t.icon" /><span>{{ t.label }}</span>
        </button>
        <button class="m-tab" @click="ui.mobileNavOpen = true"><Ellipsis /><span>More</span></button>
      </nav>
    </div>

    <CommandPalette />
    <NotificationCenter />

    <div class="toasts" aria-live="polite">
      <TransitionGroup name="toast">
        <div v-for="t in ui.toasts" :key="t.id" class="toast" :class="t.kind">
          <component :is="toastIcon[t.kind]" />{{ t.text }}
        </div>
      </TransitionGroup>
    </div>
  </div>
</template>

<style scoped>
.shell {
  display: flex;
  height: 100%;
  overflow: hidden;
  background: var(--bg);
}
.main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: var(--bg-canvas);
}
.view {
  flex: 1;
  min-height: 0;
  overflow: hidden;
}
.m-top {
  display: flex;
  align-items: center;
  gap: 6px;
  height: 52px;
  padding: 0 8px;
  border-bottom: 1px solid var(--border);
  background: var(--bg);
  flex: none;
}
.m-dot {
  position: absolute;
  top: 6px;
  right: 6px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--accent);
}
.m-tabs {
  display: flex;
  border-top: 1px solid var(--border);
  background: var(--bg);
  padding-bottom: env(safe-area-inset-bottom);
  flex: none;
}
.m-tab {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  padding: 8px 0 7px;
  font-size: 10.5px;
  color: var(--text-muted);
}
.m-tab svg {
  width: 19px;
  height: 19px;
}
.m-tab.active {
  color: var(--text);
}
.m-tab.active svg {
  color: var(--accent-text);
}
.mnav-scrim {
  position: fixed;
  inset: 0;
  z-index: var(--z-overlay);
  background: var(--scrim);
}
.mnav-enter-active,
.mnav-leave-active {
  transition: opacity var(--dur) var(--ease);
}
.mnav-enter-active :deep(.sidebar),
.mnav-leave-active :deep(.sidebar) {
  transition: transform var(--dur-slow) var(--ease);
}
.mnav-enter-from,
.mnav-leave-to {
  opacity: 0;
}
.mnav-enter-from :deep(.sidebar),
.mnav-leave-to :deep(.sidebar) {
  transform: translateX(-100%);
}
.toasts {
  position: fixed;
  bottom: 20px;
  left: 50%;
  transform: translateX(-50%);
  z-index: var(--z-toast);
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
  pointer-events: none;
}
.mobile .toasts {
  bottom: 76px;
}
.toast {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 14px;
  border-radius: var(--r-lg);
  background: var(--bg-elevated);
  border: 1px solid var(--border-strong);
  box-shadow: var(--shadow-md);
  font-weight: 500;
}
.toast svg {
  width: 15px;
  height: 15px;
}
.toast.success svg { color: var(--success); }
.toast.error svg { color: var(--danger); }
.toast.info svg { color: var(--info); }
.toast-enter-active,
.toast-leave-active {
  transition: all var(--dur-slow) var(--ease);
}
.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(8px);
}
</style>
