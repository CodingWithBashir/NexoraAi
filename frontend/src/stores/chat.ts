import { defineStore } from 'pinia'
import { ref } from 'vue'
import { conversations as seed } from '@/data/mock'
import type { ChatMessage, Conversation } from '@/types'
import { api, postStream } from '@/api/client'
import { useBackend } from './backend'
import { useUi } from './ui'

const cannedReply = `Here's a plan to get that done:

1. **Clarify the goal** — I'll restate what success looks like so we agree on scope.
2. **Gather inputs** — pull the relevant files, pages and prior notes from memory.
3. **Draft the deliverable** — produce a first version you can react to quickly.

A few things worth knowing up front:
- I can run this as an **agent task** so it continues in the background.
- Anything that sends data outside the workspace will **ask for approval** first.

\`\`\`python
# example: what I'd run in the sandbox
import pandas as pd
df = pd.read_csv("inputs.csv")
print(df.describe())
\`\`\`

Should I start the task now, or would you like to adjust the plan?`

export const useChat = defineStore('chat', () => {
  const conversations = ref<Conversation[]>(structuredClone(seed))
  const streaming = ref(false)
  let stopFlag = false
  let abort: AbortController | undefined
  let loaded = false

  const byId = (id: string) => conversations.value.find((c) => c.id === id)
  const online = () => useBackend().online

  /** Online: replace the mock list with the server's (once), and fetch full messages on demand. */
  async function load() {
    if (!online() || loaded) return
    loaded = true
    const list = await api.get<Conversation[]>('/conversations')
    conversations.value = list.map((c) => ({ ...c, messages: c.messages ?? [] }))
  }

  async function open(id: string) {
    if (!online()) return
    const c = await api.get<Conversation>(`/conversations/${id}`)
    const i = conversations.value.findIndex((x) => x.id === id)
    if (i >= 0) conversations.value[i] = c
    else conversations.value.unshift(c)
  }

  async function create(model: string): Promise<Conversation> {
    if (online()) {
      const c = await api.post<Conversation>('/conversations', { title: 'New chat', model })
      conversations.value.unshift({ ...c, messages: [] })
      return conversations.value[0]
    }
    const c: Conversation = { id: 'c' + Date.now(), title: 'New conversation', model, updatedAt: 'now', group: 'Today', messages: [] }
    conversations.value.unshift(c)
    return c
  }

  async function sendOnline(c: Conversation, text: string, attachments: ChatMessage['attachments'], model?: string, webSearch = true) {
    streaming.value = true
    abort = new AbortController()
    let reply: ChatMessage | undefined
    try {
      await postStream(
        `/conversations/${c.id}/messages`,
        { content: text, attachments, model, webSearch },
        (event, data) => {
          if (event === 'user') c.messages.push(data)
          else if (event === 'start') {
            c.messages.push(data)
            reply = c.messages[c.messages.length - 1]
          } else if (event === 'tool' && reply) reply.tools = [...(reply.tools ?? []), data]
          else if (event === 'delta' && reply) reply.content += data.text
          else if (event === 'done' && reply) Object.assign(reply, data, { streaming: false })
          else if (event === 'error') useUi().toast(data.message, 'error')
        },
        abort.signal,
      )
      if (c.messages.length <= 2) c.title = text.length > 48 ? text.slice(0, 46) + '…' : text
    } catch (e) {
      if (!(e instanceof DOMException && e.name === 'AbortError')) useUi().toast(e instanceof Error ? e.message : String(e), 'error')
    } finally {
      if (reply) reply.streaming = false
      streaming.value = false
      c.updatedAt = 'now'
    }
  }

  async function send(convId: string, text: string, attachments: ChatMessage['attachments'] = [], model?: string, webSearch = true) {
    const c = byId(convId)
    if (!c) return
    if (online()) return sendOnline(c, text, attachments, model, webSearch)
    if (c.messages.length === 0) c.title = text.length > 42 ? text.slice(0, 40) + '…' : text
    c.messages.push({ id: 'u' + Date.now(), role: 'user', content: text, createdAt: 'now', attachments })
    const reply: ChatMessage = {
      id: 'a' + Date.now(),
      role: 'assistant',
      content: '',
      createdAt: 'now',
      streaming: true,
      thoughtFor: 2,
      tools: [{ kind: 'think', label: 'Planned response' }],
    }
    c.messages.push(reply)
    const msg = c.messages[c.messages.length - 1]
    streaming.value = true
    stopFlag = false
    await new Promise((r) => setTimeout(r, 650))
    const tokens = cannedReply.match(/\S+\s*|\s+/g) ?? []
    for (const tok of tokens) {
      if (stopFlag) break
      msg.content += tok
      await new Promise((r) => setTimeout(r, 18 + Math.random() * 30))
    }
    msg.streaming = false
    streaming.value = false
    c.updatedAt = 'now'
  }

  function stop() {
    stopFlag = true
    abort?.abort()
  }

  function remove(id: string) {
    conversations.value = conversations.value.filter((c) => c.id !== id)
    if (online()) api.del(`/conversations/${id}`).catch(() => {})
  }

  function setFeedback(convId: string, msg: ChatMessage, feedback: ChatMessage['feedback']) {
    msg.feedback = feedback
    if (online()) api.patch(`/conversations/${convId}/messages/${msg.id}`, { feedback: feedback ?? null }).catch(() => {})
  }

  return { conversations, streaming, byId, load, open, create, send, stop, remove, setFeedback }
})
