<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { SquarePen, Search, PanelLeft, Pin, Ellipsis, Share2, FileText, CalendarDays, Bug, Scale, Trash2 } from 'lucide-vue-next'
import PromptComposer, { type ComposerPayload } from '@/components/agent/PromptComposer.vue'
import ChatMessage from '@/components/agent/ChatMessage.vue'
import NxLogo from '@/components/ui/NxLogo.vue'
import { useChat } from '@/stores/chat'
import { useSettings } from '@/stores/settings'
import { useTasks } from '@/stores/tasks'
import { useUi } from '@/stores/ui'
import { useBackend } from '@/stores/backend'

const chat = useChat()
const settings = useSettings()
const tasks = useTasks()
const route = useRoute()
const router = useRouter()
const listOpen = ref(window.innerWidth >= 1180)
const q = ref('')
const prompt = ref('')
/* "Ask Nexora about this file" (Files) → /chat?ask=<name>&file=<id> */
const askAttachments = ref<import('@/types').Attachment[]>([])
if (typeof route.query.ask === 'string') {
  const name = route.query.ask
  prompt.value = `Summarize ${name} and list the key points.`
  if (typeof route.query.file === 'string') askAttachments.value = [{ id: route.query.file, name, type: name.split('.').pop() ?? 'txt', size: '' }]
}
const scroller = ref<HTMLElement>()

const convId = computed(() => route.params.id as string | undefined)
const conv = computed(() => (convId.value ? chat.byId(convId.value) : undefined))
const groups = computed(() => {
  const g: Record<string, typeof chat.conversations> = {}
  for (const c of chat.conversations.filter((c) => c.title.toLowerCase().includes(q.value.toLowerCase()))) (g[c.pinned ? 'Pinned' : c.group] ??= []).push(c)
  return g
})

const suggestions = [
  { icon: FileText, title: 'Summarize a PDF', body: 'Key points from the Q3 board deck', text: 'Summarize Q3-board-deck.pdf into 10 bullet points' },
  { icon: CalendarDays, title: 'Plan a product launch', body: 'A 6-week timeline with owners', text: 'Plan a 6-week product launch timeline with owners and milestones' },
  { icon: Bug, title: 'Debug my Python script', body: 'Find why pagination stops early', text: 'Help me debug why my scraper stops after page 2' },
  { icon: Scale, title: 'Compare options', body: '3 laptops for ML work under $2k', text: 'Compare 3 laptops for ML work under $2,000' },
]

async function scrollBottom() {
  await nextTick()
  scroller.value?.scrollTo({ top: scroller.value.scrollHeight })
}
watch(() => conv.value?.messages[conv.value.messages.length - 1]?.content, scrollBottom)
watch(convId, scrollBottom, { immediate: true })
const backend = useBackend()
watch(
  () => [backend.online, convId.value] as const,
  async ([online, id]) => {
    if (!online) return
    await chat.load()
    if (id && !chat.streaming) await chat.open(id).catch(() => router.replace('/chat'))
  },
  { immediate: true },
)

async function submit(p: ComposerPayload) {
  try {
    if ((p.agent || p.mode === 'research') && !conv.value) {
      const t = await tasks.create(p.text, p.model, p.attachments, p.mode)
      router.push(`/tasks/${t.id}`)
      return
    }
    let c = conv.value
    if (!c) {
      c = await chat.create(settings.modelName(p.model))
      router.replace(`/chat/${c.id}`)
    }
    await chat.send(c.id, p.text, p.attachments, p.model, p.webSearch)
  } catch (e) {
    useUi().toast(e instanceof Error ? e.message : String(e), 'error')
  }
}
function del(id: string) {
  chat.remove(id)
  if (id === convId.value) router.push('/chat')
}
</script>

<template>
  <div class="chat-layout">
    <!-- Conversation list -->
    <aside v-if="listOpen" class="conv-list">
      <div class="cl-head">
        <span class="card-title">Chats</span>
        <span class="spacer" />
        <button class="icon-btn" title="New chat" aria-label="New chat" @click="router.push('/chat')"><SquarePen /></button>
        <button class="icon-btn" title="Hide list" aria-label="Hide list" @click="listOpen = false"><PanelLeft /></button>
      </div>
      <div class="cl-search input-wrap"><Search /><input v-model="q" class="input" placeholder="Search chats" /></div>
      <div class="cl-scroll">
        <template v-for="(items, g) in groups" :key="g">
          <div class="section-label cl-group">{{ g }}</div>
          <RouterLink v-for="c in items" :key="c.id" :to="`/chat/${c.id}`" class="cl-item" :class="{ active: c.id === convId }">
            <Pin v-if="c.pinned" class="pin" />
            <span class="truncate grow">{{ c.title }}</span>
            <button class="icon-btn icon-btn-sm del" title="Delete" aria-label="Delete conversation" @click.prevent.stop="del(c.id)"><Trash2 /></button>
          </RouterLink>
        </template>
      </div>
    </aside>

    <section class="chat-main">
      <header class="chat-top">
        <button v-if="!listOpen" class="icon-btn" title="Show chats" aria-label="Show chats" @click="listOpen = true"><PanelLeft /></button>
        <h1 class="truncate">{{ conv?.title ?? 'New chat' }}</h1>
        <span v-if="conv" class="pill pill-accent">{{ conv.model }}</span>
        <span class="spacer" />
        <button v-if="conv" class="btn btn-ghost btn-sm"><Share2 />Share</button>
        <button class="icon-btn" aria-label="More"><Ellipsis /></button>
      </header>

      <div ref="scroller" class="chat-scroll">
        <!-- Empty state -->
        <div v-if="!conv || !conv.messages.length" class="empty">
          <NxLogo :size="40" />
          <h2>What should we work on?</h2>
          <p class="muted">Ask anything, attach files, or switch on <strong>Agent</strong> to run it as an autonomous task.</p>
          <div class="sugg">
            <button v-for="s in suggestions" :key="s.title" class="sugg-card" @click="prompt = s.text">
              <component :is="s.icon" class="si" />
              <span class="st">{{ s.title }}</span>
              <span class="faint sb">{{ s.body }}</span>
            </button>
          </div>
        </div>
        <div v-else class="thread">
          <ChatMessage v-for="m in conv.messages" :key="m.id" :message="m" @feedback="(f) => chat.setFeedback(conv!.id, m, f)" />
        </div>
      </div>

      <div class="chat-compose">
        <div class="cc-inner">
          <PromptComposer v-model:text="prompt" :initial-attachments="askAttachments" :streaming="chat.streaming" :show-agent="!conv" :placeholder="conv ? 'Reply to Nexora…' : 'Message Nexora or describe a task…'" @submit="submit" @stop="chat.stop()" />
          <p class="faint disclaimer">Nexora can make mistakes. Irreversible actions always ask for approval.</p>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.chat-layout {
  display: flex;
  height: 100%;
}
.conv-list {
  width: 260px;
  flex: none;
  display: flex;
  flex-direction: column;
  border-right: 1px solid var(--border);
  background: var(--bg);
}
.cl-head {
  display: flex;
  align-items: center;
  gap: 2px;
  height: 52px;
  padding: 0 8px 0 16px;
}
.cl-search {
  margin: 0 12px 8px;
}
.cl-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 0 8px 12px;
}
.cl-group {
  padding: 14px 8px 6px;
}
.cl-item {
  display: flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 4px 0 8px;
  border-radius: var(--r-sm);
  color: var(--text-secondary);
}
.cl-item:hover {
  background: var(--bg-hover);
  color: var(--text);
}
.cl-item.active {
  background: var(--bg-active);
  color: var(--text);
}
.pin {
  width: 12px;
  height: 12px;
  color: var(--text-faint);
  flex: none;
}
.del {
  opacity: 0;
}
.cl-item:hover .del {
  opacity: 1;
}
.chat-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.chat-top {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 52px;
  padding: 0 12px 0 20px;
  border-bottom: 1px solid var(--border-subtle);
  flex: none;
}
.chat-top h1 {
  font-size: var(--text-md);
  font-weight: 600;
}
.chat-scroll {
  flex: 1;
  overflow-y: auto;
  min-height: 0;
}
.thread {
  max-width: var(--chat-max);
  margin: 0 auto;
  padding: 28px 24px 24px;
  display: flex;
  flex-direction: column;
  gap: 28px;
}
.empty {
  max-width: var(--chat-max);
  margin: 0 auto;
  min-height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 12px;
  padding: 40px 24px 24px;
}
.empty h2 {
  font-size: var(--text-2xl);
  letter-spacing: -0.02em;
  margin-top: 8px;
}
.sugg {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  width: 100%;
  margin-top: 20px;
}
.sugg-card {
  display: grid;
  grid-template-columns: auto 1fr;
  grid-template-rows: auto auto;
  column-gap: 12px;
  text-align: left;
  padding: 14px;
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  background: var(--bg-elevated);
  transition: border-color var(--dur-fast), background var(--dur-fast);
}
.sugg-card:hover {
  border-color: var(--border-strong);
  background: var(--bg-raised);
}
.si {
  grid-row: span 2;
  width: 16px;
  height: 16px;
  color: var(--accent-text);
  margin-top: 2px;
}
.st {
  font-weight: 500;
}
.sb {
  font-size: var(--text-xs);
}
.chat-compose {
  flex: none;
  padding: 0 24px 14px;
}
.cc-inner {
  max-width: var(--chat-max);
  margin: 0 auto;
}
.disclaimer {
  text-align: center;
  font-size: 11px;
  margin-top: 8px;
}
@media (max-width: 1179px) {
  .conv-list {
    position: absolute;
    z-index: 5;
    height: 100%;
    box-shadow: var(--shadow-lg);
  }
}
@media (max-width: 640px) {
  .sugg {
    grid-template-columns: 1fr;
  }
  .thread {
    padding: 20px 14px;
  }
  .chat-compose {
    padding: 0 10px 10px;
  }
  .chat-top {
    padding-left: 12px;
  }
}
</style>
