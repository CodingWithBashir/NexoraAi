<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  House, MessageSquare, ListTodo, Globe, Telescope, FolderOpen, FolderGit2, Brain, Wrench, Workflow, BookMarked, Rocket,
  Settings, Search, Bell, Sun, Moon, SquarePen, PanelLeftClose, PanelLeft, ChevronDown, X, LogOut,
} from 'lucide-vue-next'
import NxLogo from '@/components/ui/NxLogo.vue'
import NxStatus from '@/components/ui/NxStatus.vue'
import { useUi } from '@/stores/ui'
import { useTasks } from '@/stores/tasks'
import { useAuth } from '@/stores/auth'
import { useUsage } from '@/stores/usage'
import { useBackend } from '@/stores/backend'
import { useSettings } from '@/stores/settings'

const props = defineProps<{ rail: boolean; mobile: boolean }>()
const ui = useUi()
const tasks = useTasks()
const route = useRoute()
const router = useRouter()

const unread = computed(() => ui.notifications.filter((n) => !n.read).length)
const activeCount = computed(() => tasks.active.length)
const recent = computed(() => tasks.top.slice(0, 5))
const auth = useAuth()
const usage = useUsage()
const backend = useBackend()
const settings = useSettings()
/** Signed-in name, else the name from Settings → General (single-user mode). */
const userName = computed(() => (auth.user ? auth.displayName : settings.general.name || 'You'))
const userSub = computed(() => usage.label ?? (backend.online ? (auth.email ?? 'Local workspace') : 'Demo mode · offline'))

const primary = computed(() => [
  { to: '/', label: 'Home', icon: House, exact: true },
  { to: '/chat', label: 'Chat', icon: MessageSquare },
  { to: '/tasks', label: 'Tasks', icon: ListTodo, badge: activeCount.value },
  { to: '/browser', label: 'Browser', icon: Globe },
  { to: '/research', label: 'Research', icon: Telescope },
  { to: '/files', label: 'Files', icon: FolderOpen },
  { to: '/projects', label: 'Projects', icon: FolderGit2 },
  { to: '/sites', label: 'Sites', icon: Rocket },
])
const intelligence = [
  { to: '/memory', label: 'Memory', icon: Brain },
  { to: '/tools', label: 'Tools', icon: Wrench },
  { to: '/playbooks', label: 'Playbooks', icon: BookMarked },
  { to: '/automations', label: 'Automations', icon: Workflow },
]

function isActive(to: string, exact?: boolean) {
  return exact ? route.path === to : route.path === to || route.path.startsWith(to + '/')
}
function go(to: string) {
  router.push(to)
  ui.mobileNavOpen = false
}
const showLabels = computed(() => !props.rail || props.mobile)
</script>

<template>
  <aside class="sidebar" :class="{ rail: rail && !mobile, mobile }" aria-label="Main navigation">
    <!-- Header -->
    <div class="sb-head">
      <button class="workspace" :title="showLabels ? undefined : 'Nexora'" @click="go('/')">
        <NxLogo :size="22" />
        <template v-if="showLabels">
          <span class="ws-name">Nexora</span>
          <ChevronDown class="ws-chev" />
        </template>
      </button>
      <template v-if="showLabels">
        <button class="icon-btn" title="Notifications" aria-label="Notifications" @click="ui.notificationsOpen = true">
          <Bell /><span v-if="unread" class="badge-dot" />
        </button>
        <button v-if="mobile" class="icon-btn" aria-label="Close menu" @click="ui.mobileNavOpen = false"><X /></button>
        <button v-else class="icon-btn" title="Collapse sidebar" aria-label="Collapse sidebar" @click="ui.sidebarCollapsed = true"><PanelLeftClose /></button>
      </template>
    </div>

    <!-- Actions -->
    <div class="sb-actions" :class="{ stacked: !showLabels }">
      <button class="new-task" :title="showLabels ? undefined : 'New task'" @click="go('/?compose=1')">
        <SquarePen />
        <span v-if="showLabels">New task</span>
      </button>
      <button class="icon-btn search-btn" title="Search (⌘K)" aria-label="Search" @click="ui.commandOpen = true">
        <Search />
      </button>
    </div>

    <nav class="sb-scroll">
      <ul class="nav">
        <li v-for="item in primary" :key="item.to">
          <a :href="item.to" class="nav-item" :class="{ active: isActive(item.to, item.exact) }" :title="showLabels ? undefined : item.label" @click.prevent="go(item.to)">
            <component :is="item.icon" class="nav-ico" />
            <span v-if="showLabels" class="nav-label">{{ item.label }}</span>
            <span v-if="item.badge && showLabels" class="nav-badge">{{ item.badge }}</span>
            <span v-else-if="item.badge" class="rail-badge" />
          </a>
        </li>
      </ul>

      <div v-if="showLabels" class="section-label sb-section">Intelligence</div>
      <div v-else class="rail-sep" />
      <ul class="nav">
        <li v-for="item in intelligence" :key="item.to">
          <a :href="item.to" class="nav-item" :class="{ active: isActive(item.to) }" :title="showLabels ? undefined : item.label" @click.prevent="go(item.to)">
            <component :is="item.icon" class="nav-ico" />
            <span v-if="showLabels" class="nav-label">{{ item.label }}</span>
          </a>
        </li>
      </ul>

      <template v-if="showLabels">
        <div class="section-label sb-section">Recent tasks</div>
        <ul class="nav">
          <li v-for="t in recent" :key="t.id">
            <a :href="`/tasks/${t.id}`" class="nav-item recent" :class="{ active: route.path === `/tasks/${t.id}` }" @click.prevent="go(`/tasks/${t.id}`)">
              <NxStatus :status="t.status" />
              <span class="nav-label truncate">{{ t.title }}</span>
            </a>
          </li>
        </ul>
      </template>
    </nav>

    <!-- Footer -->
    <div class="sb-foot">
      <a href="/settings" class="nav-item" :class="{ active: isActive('/settings') }" :title="showLabels ? undefined : 'Settings'" @click.prevent="go('/settings')">
        <Settings class="nav-ico" />
        <span v-if="showLabels" class="nav-label">Settings</span>
      </a>
      <div class="user" :class="{ compact: !showLabels }">
        <span class="avatar" :title="auth.email ?? userName">{{ userName.slice(0, 1).toUpperCase() }}</span>
        <div v-if="showLabels" class="grow" style="min-width: 0">
          <div class="truncate" style="font-weight: 500">{{ userName }}</div>
          <RouterLink to="/settings/models" class="faint truncate usage-line" :class="{ warn: (usage.percent ?? 0) >= 80 }" :title="auth.email ?? undefined">{{ userSub }}</RouterLink>
        </div>
        <button v-if="showLabels && auth.required" class="icon-btn icon-btn-sm" title="Sign out" aria-label="Sign out" @click="auth.signOut()"><LogOut /></button>
        <button v-if="showLabels" class="icon-btn icon-btn-sm" :title="ui.theme === 'dark' ? 'Light theme' : 'Dark theme'" aria-label="Toggle theme" @click="ui.toggleTheme()">
          <Sun v-if="ui.theme === 'dark'" /><Moon v-else />
        </button>
      </div>
      <button v-if="rail && !mobile" class="icon-btn expand" title="Expand sidebar" aria-label="Expand sidebar" @click="ui.sidebarCollapsed = false"><PanelLeft /></button>
    </div>
  </aside>
</template>

<style scoped>
.usage-line {
  display: block;
  font-size: 11px;
  text-decoration: none;
}
.usage-line:hover {
  color: var(--text-secondary);
}
.usage-line.warn {
  color: var(--warning);
}
.sidebar {
  width: var(--sidebar-w);
  flex: none;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: var(--bg);
  border-right: 1px solid var(--border);
  transition: width var(--dur-slow) var(--ease);
  z-index: var(--z-sidebar);
}
.sidebar.rail {
  width: var(--sidebar-rail-w);
  align-items: center;
}
.sidebar.mobile {
  width: min(300px, 86vw);
  box-shadow: var(--shadow-lg);
}
.sb-head {
  display: flex;
  align-items: center;
  gap: 2px;
  padding: 10px 10px 6px 10px;
  height: 52px;
}
.workspace {
  display: flex;
  align-items: center;
  gap: 9px;
  flex: 1;
  min-width: 0;
  height: 32px;
  padding: 0 6px;
  border-radius: var(--r-md);
}
.rail .workspace {
  flex: none;
  padding: 0 5px;
}
.workspace:hover {
  background: var(--bg-hover);
}
.ws-name {
  font-weight: 650;
  font-size: 14.5px;
  letter-spacing: -0.02em;
}
.ws-chev {
  width: 13px;
  height: 13px;
  color: var(--text-faint);
}
.badge-dot {
  position: absolute;
  top: 6px;
  right: 6px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--accent);
  box-shadow: 0 0 0 2px var(--bg);
}
.sb-actions {
  display: flex;
  gap: 6px;
  padding: 4px 10px 10px;
}
.sb-actions.stacked {
  flex-direction: column;
  align-items: center;
  padding: 4px 0 8px;
}
.new-task {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 8px;
  height: 32px;
  padding: 0 10px;
  border-radius: var(--r-md);
  background: var(--bg-raised);
  border: 1px solid var(--border);
  font-weight: 500;
  color: var(--text);
  transition: border-color var(--dur-fast), background var(--dur-fast);
}
.new-task:hover {
  border-color: var(--border-strong);
  background: var(--bg-active);
}
.new-task svg {
  width: 15px;
  height: 15px;
  color: var(--accent-text);
}
.stacked .new-task {
  flex: none;
  width: 34px;
  padding: 0;
  justify-content: center;
}
.search-btn {
  width: 32px;
  height: 32px;
  border: 1px solid var(--border);
}
.sb-scroll {
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 0 8px 8px;
  width: 100%;
}
.nav {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 1px;
}
.nav-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  height: 30px;
  padding: 0 8px;
  border-radius: var(--r-sm);
  color: var(--text-secondary);
  font-weight: 450;
  transition: background var(--dur-fast), color var(--dur-fast);
}
.rail .nav-item {
  justify-content: center;
  width: 36px;
  height: 34px;
  margin: 0 auto;
  padding: 0;
}
.nav-item:hover {
  background: var(--bg-hover);
  color: var(--text);
}
.nav-item.active {
  background: var(--bg-active);
  color: var(--text);
}
.nav-ico {
  width: 16px;
  height: 16px;
  flex: none;
  color: var(--text-muted);
}
.nav-item.active .nav-ico {
  color: var(--text);
}
.nav-label {
  flex: 1;
  min-width: 0;
}
.nav-badge {
  font-size: 11px;
  color: var(--text-muted);
  background: var(--bg-active);
  padding: 0 6px;
  border-radius: 999px;
  line-height: 18px;
}
.rail-badge {
  position: absolute;
  top: 6px;
  right: 6px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent);
}
.recent {
  font-size: 12.5px;
}
.sb-section {
  padding: 18px 8px 6px;
}
.rail-sep {
  height: 1px;
  background: var(--border);
  margin: 10px 10px;
}
.sb-foot {
  border-top: 1px solid var(--border-subtle);
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 100%;
}
.user {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 6px;
  border-radius: var(--r-md);
}
.user.compact {
  justify-content: center;
  padding: 4px 0;
}
.avatar {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  flex: none;
  border-radius: 50%;
  background: var(--nx-gradient);
  color: #0b0c0f;
  font-weight: 700;
  font-size: 12px;
}
.expand {
  margin: 0 auto;
}
</style>
