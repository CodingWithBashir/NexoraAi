<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { Paperclip, ArrowUp, Square, Wrench, Bot, X, Mic, MicOff, Globe, Telescope, Code2, LoaderCircle } from 'lucide-vue-next'
import ModelPicker from './ModelPicker.vue'
import FileIcon from '@/components/ui/FileIcon.vue'
import { useSettings } from '@/stores/settings'
import { useBackend } from '@/stores/backend'
import { useUi } from '@/stores/ui'
import { upload } from '@/api/client'
import type { Attachment } from '@/types'

export interface ComposerPayload {
  text: string
  model: string
  agent: boolean
  mode: string
  attachments: Attachment[]
  webSearch: boolean
}

const props = withDefaults(
  defineProps<{ placeholder?: string; streaming?: boolean; showAgent?: boolean; size?: 'md' | 'lg'; autofocus?: boolean; mode?: string; modes?: boolean; initialAttachments?: Attachment[] }>(),
  { placeholder: 'Message Nexora…', showAgent: true, size: 'md' },
)
const emit = defineEmits<{ submit: [payload: ComposerPayload]; stop: [] }>()
const backend = useBackend()
const ui = useUi()
const settings = useSettings()
const text = defineModel<string>('text', { default: '' })
const model = ref(settings.defaultModel)
const agent = ref(settings.general.agentMode)
const toolsOpen = ref(false)
const attachments = ref<(Attachment & { uploading?: boolean })[]>([...(props.initialAttachments ?? [])])
watch(() => props.initialAttachments, (a) => a?.length && (attachments.value = [...a]))
const uploading = computed(() => attachments.value.some((a) => a.uploading))
const ta = ref<HTMLTextAreaElement>()
const fileInput = ref<HTMLInputElement>()
const activeMode = ref(props.mode ?? 'auto')
const webSearch = ref(localStorage.getItem('nx.webSearch') !== '0')
watch(webSearch, (v) => localStorage.setItem('nx.webSearch', v ? '1' : '0'))

function resize() {
  const el = ta.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = Math.min(el.scrollHeight, 240) + 'px'
}
watch(text, () => nextTick(resize))

function submit() {
  if (props.streaming) return emit('stop')
  if (!text.value.trim() || uploading.value) return
  stopVoice()
  emit('submit', { text: text.value.trim(), model: model.value, agent: agent.value, mode: activeMode.value, attachments: attachments.value.map(({ uploading: _u, ...a }) => a), webSearch: webSearch.value })
  text.value = ''
  attachments.value = []
}
function onKey(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey && settings.general.sendOnEnter && !e.isComposing) {
    e.preventDefault()
    submit()
  }
}
function onFiles(e: Event) {
  const input = e.target as HTMLInputElement
  const list = input.files
  if (!list) return
  for (const f of Array.from(list)) {
    const ext = f.name.split('.').pop()?.toLowerCase() ?? 'txt'
    const size = f.size > 1e6 ? (f.size / 1e6).toFixed(1) + ' MB' : Math.ceil(f.size / 1e3) + ' KB'
    attachments.value.push({ name: f.name, type: ext, size, uploading: backend.online })
    if (!backend.online) continue // offline demo: name only
    const entry = attachments.value[attachments.value.length - 1] // reactive proxy: updates re-render the chip
    upload(f)
      .then((u) => Object.assign(entry, { id: u.id, size: u.size, uploading: false }))
      .catch((err) => {
        attachments.value.splice(attachments.value.indexOf(entry), 1)
        ui.toast(`Upload failed: ${err instanceof Error ? err.message : err}`, 'error')
      })
  }
  input.value = ''
}

/* ---- Voice input (Web Speech API; Chrome, Edge, Safari) ---- */
type Recognition = { lang: string; interimResults: boolean; continuous: boolean; start(): void; stop(): void; onresult: ((e: any) => void) | null; onend: (() => void) | null; onerror: ((e: any) => void) | null }
const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
const voiceSupported = !!SpeechRecognition
const listening = ref(false)
let rec: Recognition | null = null
let baseText = ''
function toggleVoice() {
  if (listening.value) return stopVoice()
  if (!voiceSupported) return ui.toast('Voice input is not supported in this browser', 'info')
  rec = new SpeechRecognition() as Recognition
  rec.lang = navigator.language || 'en-US'
  rec.interimResults = true
  rec.continuous = true
  baseText = text.value ? text.value.replace(/\s*$/, ' ') : ''
  rec.onresult = (e: any) => {
    let finalText = ''
    let interim = ''
    for (let i = 0; i < e.results.length; i++) {
      const r = e.results[i]
      if (r.isFinal) finalText += r[0].transcript
      else interim += r[0].transcript
    }
    text.value = (baseText + finalText + interim).replace(/\s+/g, ' ').trimStart()
  }
  rec.onerror = (e: any) => {
    if (e.error === 'not-allowed') ui.toast('Microphone access was blocked', 'error')
    listening.value = false
  }
  rec.onend = () => (listening.value = false)
  rec.start()
  listening.value = true
}
function stopVoice() {
  rec?.stop()
  listening.value = false
}
onBeforeUnmount(stopVoice)
const modeList = [
  { id: 'auto', label: 'Auto', icon: Bot },
  { id: 'research', label: 'Deep research', icon: Telescope },
  { id: 'browse', label: 'Browse', icon: Globe },
  { id: 'code', label: 'Code', icon: Code2 },
]
defineExpose({ focus: () => ta.value?.focus() })
</script>

<template>
  <form class="composer" :class="[size, { focused: false }]" @submit.prevent="submit">
    <div v-if="attachments.length" class="atts">
      <span v-for="(a, i) in attachments" :key="i" class="att">
        <LoaderCircle v-if="a.uploading" class="spin" :size="14" /><FileIcon v-else :type="a.type" :size="14" />
        <span class="truncate">{{ a.name }}</span>
        <span class="faint">{{ a.uploading ? 'Uploading…' : a.size }}</span>
        <button type="button" class="icon-btn icon-btn-sm" aria-label="Remove attachment" @click="attachments.splice(i, 1)"><X /></button>
      </span>
    </div>
    <textarea
      ref="ta"
      v-model="text"
      :placeholder="placeholder"
      rows="1"
      :autofocus="autofocus"
      aria-label="Prompt"
      @keydown="onKey"
    />
    <div class="bar">
      <input ref="fileInput" type="file" multiple hidden @change="onFiles" />
      <button type="button" class="icon-btn" title="Attach files" aria-label="Attach files" @click="fileInput?.click()"><Paperclip /></button>
      <div class="tools-wrap">
        <button type="button" class="pill-btn" :class="{ on: toolsOpen }" @click="toolsOpen = !toolsOpen"><Wrench />Tools</button>
        <div v-if="toolsOpen" class="menu tools-menu" @mouseleave="toolsOpen = false">
          <div class="section-label menu-label">Mode</div>
          <button v-for="m in modeList" :key="m.id" type="button" class="menu-item" :class="{ active: activeMode === m.id }" @click="(activeMode = m.id), (toolsOpen = false)">
            <component :is="m.icon" />{{ m.label }}
          </button>
        </div>
      </div>
      <button v-if="showAgent" type="button" class="pill-btn" :class="{ on: agent }" :aria-pressed="agent" title="Agent mode runs the request as an autonomous task" @click="agent = !agent">
        <Bot />Agent
      </button>
      <button v-if="showAgent && !agent" type="button" class="pill-btn" :class="{ on: webSearch }" :aria-pressed="webSearch" title="Let Nexora search the web and read pages before answering" @click="webSearch = !webSearch">
        <Globe />Search
      </button>
      <span v-if="activeMode !== 'auto'" class="pill pill-accent">{{ modeList.find((m) => m.id === activeMode)?.label }}</span>
      <span class="spacer" />
      <button
        v-if="voiceSupported"
        type="button"
        class="icon-btn hide-sm"
        :class="{ rec: listening }"
        :title="listening ? 'Stop dictation' : 'Voice input'"
        :aria-label="listening ? 'Stop dictation' : 'Voice input'"
        :aria-pressed="listening"
        @click="toggleVoice"
      >
        <MicOff v-if="listening" /><Mic v-else />
      </button>
      <ModelPicker v-model="model" />
      <button type="submit" class="send" :class="{ stop: streaming }" :disabled="!streaming && (!text.trim() || uploading)" :aria-label="streaming ? 'Stop generating' : 'Send'">
        <Square v-if="streaming" class="sq" /><ArrowUp v-else />
      </button>
    </div>
  </form>
</template>

<style scoped>
.icon-btn.rec {
  color: var(--danger);
  background: var(--danger-soft);
  animation: pulse 1.4s var(--ease) infinite;
}
@keyframes pulse {
  50% {
    box-shadow: 0 0 0 4px var(--danger-soft);
  }
}
.spin {
  animation: spin 0.9s linear infinite;
  color: var(--accent);
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
.composer {
  position: relative;
  display: flex;
  flex-direction: column;
  background: var(--bg-elevated);
  border: 1px solid var(--border-strong);
  border-radius: var(--r-xl);
  box-shadow: var(--shadow-sm);
  transition: border-color var(--dur-fast), box-shadow var(--dur-fast);
}
.composer:focus-within {
  border-color: color-mix(in srgb, var(--accent) 55%, var(--border-strong));
  box-shadow: 0 0 0 4px var(--accent-soft), var(--shadow-md);
}
textarea {
  resize: none;
  border: 0;
  outline: none;
  background: transparent;
  padding: 14px 16px 6px;
  font-size: var(--text-md);
  line-height: 1.55;
  min-height: 48px;
  max-height: 240px;
}
.lg textarea {
  min-height: 76px;
  padding: 16px 18px 8px;
  font-size: 15px;
}
textarea::placeholder {
  color: var(--text-faint);
}
.bar {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 6px 8px 8px 8px;
}
.pill-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 28px;
  padding: 0 10px;
  border-radius: var(--r-full);
  border: 1px solid var(--border);
  font-size: var(--text-xs);
  font-weight: 500;
  color: var(--text-secondary);
  white-space: nowrap;
}
.pill-btn svg {
  width: 13px;
  height: 13px;
}
.pill-btn:hover {
  color: var(--text);
  background: var(--bg-hover);
}
.pill-btn.on {
  color: var(--accent-text);
  background: var(--accent-soft);
  border-color: transparent;
}
.tools-wrap {
  position: relative;
}
.tools-menu {
  position: absolute;
  bottom: calc(100% + 6px);
  left: 0;
  min-width: 200px;
}
.send {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--accent);
  color: var(--on-accent);
  margin-left: 4px;
  transition: background var(--dur-fast), opacity var(--dur-fast);
}
.send svg {
  width: 17px;
  height: 17px;
}
.send .sq {
  width: 11px;
  height: 11px;
  fill: currentColor;
}
.send:hover:not(:disabled) {
  background: var(--accent-hover);
}
.send:disabled {
  background: var(--bg-active);
  color: var(--text-faint);
}
.send.stop {
  background: var(--text);
  color: var(--bg);
}
.atts {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 10px 12px 0;
}
.att {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  max-width: 260px;
  height: 30px;
  padding: 0 4px 0 9px;
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  background: var(--bg-raised);
  font-size: var(--text-xs);
}
@media (max-width: 560px) {
  .hide-sm {
    display: none;
  }
  .bar {
    gap: 2px;
  }
  .pill-btn {
    padding: 0 8px;
  }
}
</style>
