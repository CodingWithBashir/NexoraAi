import { defineStore } from 'pinia'
import { ref } from 'vue'
import { conversations as seed } from '@/data/mock'
import type { ChatMessage, Conversation } from '@/types'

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

  const byId = (id: string) => conversations.value.find((c) => c.id === id)

  function create(model: string): Conversation {
    const c: Conversation = { id: 'c' + Date.now(), title: 'New conversation', model, updatedAt: 'now', group: 'Today', messages: [] }
    conversations.value.unshift(c)
    return c
  }

  async function send(convId: string, text: string, attachments: ChatMessage['attachments'] = []) {
    const c = byId(convId)
    if (!c) return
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
  }

  function remove(id: string) {
    conversations.value = conversations.value.filter((c) => c.id !== id)
  }

  return { conversations, streaming, byId, create, send, stop, remove }
})
