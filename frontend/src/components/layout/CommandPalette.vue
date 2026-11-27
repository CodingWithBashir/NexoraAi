<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  Search, House, MessageSquare, ListTodo, Globe, Telescope, FolderOpen, FolderGit2, Brain, Wrench, Workflow,
  Settings, SquarePen, Sun, CornerDownLeft, FileText, Cpu, Shield, BookOpen,
} from 'lucide-vue-next'
import { useUi } from '@/stores/ui'
import { useTasks } from '@/stores/tasks'
import { useChat } from '@/stores/chat'
import { useBackend } from '@/stores/backend'
import { api } from '@/api/client'
import { files } from '@/data/mock'
import NxStatus from '@/components/ui/NxStatus.vue'
import FileIcon from '@/components/ui/FileIcon.vue'

const ui = useUi()
const tasks = useTasks()
const chat = useChat()
const router = useRouter()
const q = ref('')
const idx = ref(0)
const input = ref<HTMLInputElement>()
const backend = useBackend()

/* Server-side search (files, projects, automations, memory, knowledge, message content) when the backend is up. */
interface Hit { kind: string; id: string; title: string; sub: string; to: string }
const remote = ref<Hit[]>([])
let timer: number | undefined
let seq = 0
watch(q, (s) => {
  window.clearTimeout(timer)
  if (!backend.online || s.trim().length < 2) return (remote.value = [])
  const mine = ++seq
  timer = window.setTimeout(async () => {
    try {
      const r = await api.get<{ results: Hit[] }>(`/search?q=${encodeURIComponent(s.trim())}`)
      if (mine === seq) remote.value = r.results
    } catch {
      /* keep local results */
    }
  }, 180)
})
const KIND: Record<string, { group: string; icon: unknown }> = {
  task: { group: 'Tasks', icon: ListTodo },
  chat: { group: 'Conversations', icon: MessageSquare },
  file: { group: 'Files', icon: FileText },
  project: { group: 'Projects', icon: FolderGit2 },
  automation: { group: 'Automations', icon: Workflow },
  memory: { group: 'Memory', icon: Brain },
  knowledge: { group: 'Knowledge', icon: BookOpen },
}

interface Item { id: string; group: string; label: string; hint?: string; icon?: unknown; status?: string; fileType?: string; remote?: boolean; run: () => void }

const all = computed<Item[]>(() => {
  const nav = (label: string, to: string, icon: unknown, hint = 'Go to'): Item => ({ id: 'nav' + to, group: 'Navigation', label, hint, icon, run: () => router.push(to) })
  return [
    { id: 'new', group: 'Actions', label: 'New task', hint: 'Start an agent task', icon: SquarePen, run: () => router.push('/?compose=1') },
    { id: 'chat', group: 'Actions', label: 'New chat', icon: MessageSquare, run: () => router.push('/chat') },
    { id: 'theme', group: 'Actions', label: `Switch to ${ui.theme === 'dark' ? 'light' : 'dark'} theme`, icon: Sun, run: () => ui.toggleTheme() },
    nav('Home', '/', House),
    nav('Chat', '/chat', MessageSquare),
    nav('Tasks', '/tasks', ListTodo),
    nav('Browser', '/browser', Globe),
    nav('Research', '/research', Telescope),
    nav('Files', '/files', FolderOpen),
    nav('Projects', '/projects', FolderGit2),
    nav('Memory', '/memory', Brain),
    nav('Tools', '/tools', Wrench),
    nav('Automations', '/automations', Workflow),
    nav('Settings', '/settings', Settings),
    nav('Model settings', '/settings/models', Cpu, 'Settings'),
    nav('Security settings', '/settings/security', Shield, 'Settings'),
    ...tasks.items.map((t) => ({ id: t.id, group: 'Tasks', label: t.title, hint: t.id, status: t.status, run: () => router.push(`/tasks/${t.id}`) })),
    ...chat.conversations.map((c) => ({ id: c.id, group: 'Conversations', label: c.title, hint: c.updatedAt, icon: MessageSquare, run: () => router.push(`/chat/${c.id}`) })),
    ...(backend.online ? [] : files.filter((f) => f.type !== 'folder').map((f) => ({ id: f.id, group: 'Files', label: f.name, hint: f.size, fileType: f.type, icon: FileText, run: () => router.push({ path: '/files', query: { f: f.id } }) }))),
  ]
})
const remoteItems = computed<Item[]>(() =>
  remote.value.map((h) => ({
    id: h.kind === 'task' || h.kind === 'chat' ? h.id : `${h.kind}:${h.id}`,
    group: KIND[h.kind]?.group ?? 'Results',
    label: h.title,
    hint: h.sub.length > 48 ? h.sub.slice(0, 47) + '…' : h.sub,
    icon: KIND[h.kind]?.icon,
    fileType: h.kind === 'file' ? h.title.split('.').pop() : undefined,
    remote: true,
    run: () => router.push(h.to),
  })),
)

const results = computed(() => {
  const s = q.value.trim().toLowerCase()
  if (s) {
    const local = all.value.filter((i) => (i.label + ' ' + (i.hint ?? '') + ' ' + i.group).toLowerCase().includes(s))
    const ids = new Set(local.map((i) => i.id))
    return [...local, ...remoteItems.value.filter((i) => !ids.has(i.id))].slice(0, 40)
  }
  const list = all.value.filter((i) => ['Actions', 'Navigation'].includes(i.group) || (i.group === 'Tasks' && tasks.active.some((t) => t.id === i.id)))
  return list.slice(0, 40)
})
const grouped = computed(() => {
  const g: Record<string, (Item & { i: number })[]> = {}
  results.value.forEach((it, i) => (g[it.group] ??= []).push({ ...it, i }))
  return g
})

watch(() => ui.commandOpen, async (open) => {
  if (open) {
    q.value = ''
    idx.value = 0
    await nextTick()
    input.value?.focus()
  }
})
watch(q, () => (idx.value = 0))

function onKey(e: KeyboardEvent) {
  if (e.key === 'ArrowDown') { idx.value = Math.min(results.value.length - 1, idx.value + 1); e.preventDefault() }
  else if (e.key === 'ArrowUp') { idx.value = Math.max(0, idx.value - 1); e.preventDefault() }
  else if (e.key === 'Enter') { const it = results.value[idx.value]; if (it) choose(it) }
  else if (e.key === 'Escape') ui.commandOpen = false
}
function choose(it: Item) {
  it.run()
  ui.commandOpen = false
}
</script>

<template>
  <Transition name="cmd">
    <div v-if="ui.commandOpen" class="cmd-scrim" @mousedown.self="ui.commandOpen = false">
      <div class="cmd" role="dialog" aria-label="Global search" @keydown="onKey">
        <div class="cmd-input">
          <Search />
          <input ref="input" v-model="q" placeholder="Search tasks, chats, files, or jump to…" aria-label="Search" />
          <span class="kbd">esc</span>
        </div>
        <div class="cmd-list">
          <div v-if="!results.length" class="empty muted">No results for "{{ q }}"</div>
          <div v-for="(items, group) in grouped" :key="group" class="cmd-group">
            <div class="section-label grp">{{ group }}</div>
            <button
              v-for="it in items"
              :key="it.id"
              class="cmd-item"
              :class="{ active: it.i === idx }"
              @mousemove="idx = it.i"
              @click="choose(it)"
            >
              <NxStatus v-if="it.status" :status="it.status" />
              <FileIcon v-else-if="it.fileType" :type="it.fileType" :size="15" />
              <component :is="it.icon" v-else class="ci" />
              <span class="truncate grow">{{ it.label }}</span>
              <span v-if="it.hint" class="faint hint">{{ it.hint }}</span>
              <CornerDownLeft v-if="it.i === idx" class="enter" />
            </button>
          </div>
        </div>
        <div class="cmd-foot faint">
          <span><span class="kbd">↑</span><span class="kbd">↓</span> navigate</span>
          <span><span class="kbd">↵</span> open</span>
          <span class="spacer" />
          <span><span class="kbd">⌘</span><span class="kbd">K</span> toggle</span>
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.cmd-scrim {
  position: fixed;
  inset: 0;
  background: var(--scrim);
  z-index: var(--z-modal);
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding: 12vh 16px 16px;
  backdrop-filter: blur(2px);
}
.cmd {
  width: 100%;
  max-width: 620px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-strong);
  border-radius: var(--r-xl);
  box-shadow: var(--shadow-lg);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  max-height: 70vh;
}
.cmd-input {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 16px;
  height: 52px;
  border-bottom: 1px solid var(--border);
}
.cmd-input svg {
  width: 17px;
  height: 17px;
  color: var(--text-muted);
}
.cmd-input input {
  flex: 1;
  background: none;
  border: 0;
  outline: none;
  font-size: 15px;
}
.cmd-input input::placeholder {
  color: var(--text-faint);
}
.cmd-list {
  overflow-y: auto;
  padding: 6px;
}
.grp {
  padding: 10px 10px 4px;
}
.cmd-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  height: 36px;
  padding: 0 10px;
  border-radius: var(--r-md);
  text-align: left;
  color: var(--text-secondary);
}
.cmd-item.active {
  background: var(--bg-active);
  color: var(--text);
}
.ci {
  width: 15px;
  height: 15px;
  color: var(--text-muted);
  flex: none;
}
.hint {
  font-size: var(--text-xs);
}
.enter {
  width: 13px;
  height: 13px;
  color: var(--text-muted);
}
.empty {
  padding: 28px;
  text-align: center;
}
.cmd-foot {
  display: flex;
  gap: 14px;
  align-items: center;
  padding: 8px 14px;
  border-top: 1px solid var(--border);
  font-size: var(--text-xs);
}
.cmd-foot .kbd {
  margin-right: 3px;
}
.cmd-enter-active,
.cmd-leave-active {
  transition: opacity var(--dur) var(--ease);
}
.cmd-enter-active .cmd,
.cmd-leave-active .cmd {
  transition: transform var(--dur) var(--ease);
}
.cmd-enter-from,
.cmd-leave-to {
  opacity: 0;
}
.cmd-enter-from .cmd {
  transform: scale(0.98) translateY(-6px);
}
</style>
