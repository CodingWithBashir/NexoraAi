<script setup lang="ts">
import { ref } from 'vue'
import { ChevronRight, Copy, ThumbsUp, ThumbsDown, RotateCcw, Check } from 'lucide-vue-next'
import type { ChatMessage } from '@/types'
import MarkdownView from './MarkdownView.vue'
import ToolIcon from '@/components/ui/ToolIcon.vue'
import FileIcon from '@/components/ui/FileIcon.vue'
import NxLogo from '@/components/ui/NxLogo.vue'

const props = defineProps<{ message: ChatMessage }>()
const emit = defineEmits<{ feedback: [value: ChatMessage['feedback']] }>()
/** Clicking the active thumb again clears the rating. */
const rate = (v: 'up' | 'down') => emit('feedback', props.message.feedback === v ? undefined : v)
const showThought = ref(false)
const copied = ref(false)
function copy() {
  navigator.clipboard?.writeText(props.message.content)
  copied.value = true
  setTimeout(() => (copied.value = false), 1400)
}
</script>

<template>
  <div class="msg" :class="message.role">
    <template v-if="message.role === 'user'">
      <div class="user-wrap">
        <div v-if="message.attachments?.length" class="atts">
          <span v-for="a in message.attachments" :key="a.name" class="att"><FileIcon :type="a.type" :size="14" />{{ a.name }}</span>
        </div>
        <div class="bubble">{{ message.content }}</div>
      </div>
    </template>
    <template v-else>
      <div class="avatar"><NxLogo :size="18" /></div>
      <div class="body">
        <div v-if="message.thoughtFor || message.tools?.length" class="meta-row">
          <button v-if="message.thoughtFor" class="thought" :class="{ open: showThought }" @click="showThought = !showThought">
            <span v-if="message.streaming && !message.content" class="shimmer-text">Thinking…</span>
            <span v-else>Thought for {{ message.thoughtFor }}s</span>
            <ChevronRight class="chev" />
          </button>
          <span v-for="t in message.tools" :key="t.label" class="tool-chip"><ToolIcon :kind="t.kind" />{{ t.label }}</span>
        </div>
        <div v-if="showThought" class="thought-body muted">
          <template v-if="message.tools?.length">
            <div v-for="t in message.tools" :key="t.label">{{ t.label }}</div>
          </template>
          <template v-else>Answered directly, without tools.</template>
        </div>
        <div v-if="message.streaming && !message.content" class="typing"><span /><span /><span /></div>
        <MarkdownView v-else :source="message.content" :streaming="message.streaming" />
        <div v-if="message.sources?.length && !message.streaming" class="sources" aria-label="Sources">
          <a v-for="s in message.sources" :key="s.id" class="src" :href="s.url" target="_blank" rel="noopener noreferrer" :title="s.snippet || s.title">
            <span class="n">{{ s.id }}</span><span class="t truncate">{{ s.title }}</span><span class="d">{{ s.domain }}</span>
          </a>
        </div>
        <div v-if="!message.streaming" class="actions">
          <button class="icon-btn icon-btn-sm" :title="copied ? 'Copied' : 'Copy'" aria-label="Copy" @click="copy"><Check v-if="copied" /><Copy v-else /></button>
          <button class="icon-btn icon-btn-sm" :class="{ active: message.feedback === 'up' }" title="Good response" aria-label="Good response" @click="rate('up')"><ThumbsUp /></button>
          <button class="icon-btn icon-btn-sm" :class="{ active: message.feedback === 'down' }" title="Bad response" aria-label="Bad response" @click="rate('down')"><ThumbsDown /></button>
          <button class="icon-btn icon-btn-sm" title="Regenerate" aria-label="Regenerate"><RotateCcw /></button>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.msg {
  display: flex;
  gap: 14px;
  animation: nx-fade-up var(--dur-slow) var(--ease) both;
}
.msg.user {
  justify-content: flex-end;
}
.user-wrap {
  max-width: 78%;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 6px;
}
.bubble {
  background: var(--bg-raised);
  border: 1px solid var(--border-subtle);
  padding: 10px 14px;
  border-radius: 16px 16px 4px 16px;
  font-size: var(--text-md);
  line-height: 1.55;
  white-space: pre-wrap;
}
.atts {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  justify-content: flex-end;
}
.att {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 9px;
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  font-size: var(--text-xs);
}
.avatar {
  flex: none;
  width: 28px;
  height: 28px;
  display: grid;
  place-items: center;
  border-radius: 8px;
  background: var(--bg-raised);
  border: 1px solid var(--border);
  margin-top: 1px;
}
.body {
  flex: 1;
  min-width: 0;
}
.meta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 10px;
}
.thought,
.tool-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 26px;
  padding: 0 10px;
  border-radius: var(--r-full);
  font-size: var(--text-xs);
  color: var(--text-muted);
  background: var(--bg-hover);
  border: 1px solid var(--border-subtle);
}
.thought svg,
.tool-chip svg {
  width: 13px;
  height: 13px;
}
.sources {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}
.src {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  max-width: 280px;
  height: 26px;
  padding: 0 10px 0 4px;
  border-radius: var(--r-full);
  border: 1px solid var(--border-subtle);
  background: var(--bg-hover);
  font-size: var(--text-xs);
  color: var(--text-secondary);
  text-decoration: none;
}
.src:hover {
  border-color: var(--border);
  color: var(--text);
}
.src .n {
  display: grid;
  place-items: center;
  min-width: 18px;
  height: 18px;
  border-radius: var(--r-full);
  background: var(--accent-soft);
  color: var(--accent-text);
  font-size: 10.5px;
  font-weight: 600;
}
.src .t {
  min-width: 0;
}
.src .d {
  flex: none;
  color: var(--text-muted);
}
.thought:hover {
  color: var(--text);
}
.chev {
  transition: transform var(--dur-fast);
}
.thought.open .chev {
  transform: rotate(90deg);
}
.thought-body {
  font-size: var(--text-sm);
  border-left: 2px solid var(--border-strong);
  padding: 2px 0 2px 12px;
  margin: 0 0 12px;
}
.shimmer-text {
  background: linear-gradient(90deg, var(--text-muted) 30%, var(--text) 50%, var(--text-muted) 70%);
  background-size: 200% 100%;
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  animation: nx-shimmer 1.6s linear infinite;
}
.typing {
  display: flex;
  gap: 4px;
  padding: 8px 0;
}
.typing span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--text-muted);
  animation: nx-pulse 1.2s infinite;
}
.typing span:nth-child(2) { animation-delay: 0.15s; }
.typing span:nth-child(3) { animation-delay: 0.3s; }
.actions {
  display: flex;
  gap: 2px;
  margin-top: 8px;
  margin-left: -4px;
  opacity: 0.7;
  transition: opacity var(--dur-fast);
}
.msg:hover .actions {
  opacity: 1;
}
@media (max-width: 640px) {
  .avatar {
    display: none;
  }
  .user-wrap {
    max-width: 90%;
  }
}
</style>
