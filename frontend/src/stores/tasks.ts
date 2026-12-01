import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { tasks as seed } from '@/data/mock'
import type { Attachment, Task, TaskEvent, ToolKind } from '@/types'
import { api } from '@/api/client'
import { useBackend } from './backend'
import { useSettings } from './settings'
import { useUi } from './ui'

/**
 * Tasks store. Two modes:
 *  - online: the Python backend runs the agent; snapshots arrive over SSE (`upsert`).
 *  - offline: a built-in simulation with the same contract (plan → events → approval? → result | error),
 *    so the UI is fully explorable without a server.
 */
const script: { step: string; kind: ToolKind; label: string; detail: string }[] = [
  { step: 's3', kind: 'terminal', label: 'Running', detail: 'python normalize.py' },
  { step: 's3', kind: 'python', label: 'Validating schema', detail: '23 plans · 5 vendors' },
  { step: 's4', kind: 'file', label: 'Creating file', detail: 'competitor-pricing.xlsx' },
  { step: 's4', kind: 'python', label: 'Rendering chart', detail: 'pricing-chart.png' },
  { step: 's5', kind: 'editor', label: 'Writing report', detail: 'pricing-report.md' },
  { step: 's5', kind: 'think', label: 'Reviewing recommendations', detail: '3 recommendations' },
]

function now() {
  return new Date().toTimeString().slice(0, 8)
}

export const useTasks = defineStore('tasks', () => {
  const items = ref<Task[]>(structuredClone(seed))
  const byId = (id: string) => items.value.find((t) => t.id === id)
  /** Tasks the user started (sub-agents are shown inside their lead task instead). */
  const top = computed(() => items.value.filter((t) => !t.parentId))
  const counts = computed(() => {
    const c: Record<string, number> = { all: top.value.length }
    for (const t of top.value) c[t.status] = (c[t.status] ?? 0) + 1
    return c
  })
  const active = computed(() => top.value.filter((t) => ['running', 'planning', 'awaiting_approval', 'queued'].includes(t.status)))

  let cursor = 1
  let timer: number | undefined

  const online = () => useBackend().online

  function replaceAll(list: Task[]) {
    items.value = list
    stopSimulation()
  }

  function upsert(t: Task) {
    const i = items.value.findIndex((x) => x.id === t.id)
    if (i >= 0) items.value[i] = t
    else items.value.unshift(t)
  }

  function stopSimulation() {
    if (timer) window.clearInterval(timer)
    timer = undefined
  }

  async function act(id: string, action: string, ok: string, body?: unknown) {
    try {
      upsert(await api.post<Task>(`/tasks/${id}/${action}`, body))
      if (ok) useUi().toast(ok, 'success')
    } catch (e) {
      useUi().toast(e instanceof Error ? e.message : String(e), 'error')
    }
  }

  function startSimulation() {
    if (timer || online()) return
    timer = window.setInterval(tick, 4200)
  }

  function tick() {
    const t = byId('NX-148')
    if (!t || t.status !== 'running') return
    const last = t.events[t.events.length - 1]
    if (last) last.status = 'done'
    const next = script[cursor]
    if (!next) {
      t.steps.forEach((s) => (s.status = 'done'))
      t.status = 'completed'
      t.live = false
      t.duration = '4m 21s'
      t.updatedAt = 'just now'
      t.result = {
        summary:
          'Compared 23 plans across 5 competitors. Our Pro tier is 14% above median; recommend a usage-based Starter plan and annual discount parity.',
        artifacts: [
          { name: 'competitor-pricing.xlsx', type: 'xlsx', size: '18 KB' },
          { name: 'pricing-chart.png', type: 'png', size: '312 KB' },
          { name: 'pricing-report.md', type: 'md', size: '6 KB' },
        ],
      }
      useUi().notify({ kind: 'success', title: 'Task completed', body: 'NX-148 · Build competitor pricing report', to: '/tasks/NX-148' })
      window.clearInterval(timer)
      timer = undefined
      return
    }
    cursor++
    for (const s of t.steps) {
      if (s.id < next.step && s.status !== 'done') s.status = 'done'
      if (s.id === next.step) s.status = 'active'
    }
    const ev: TaskEvent = { id: 'e' + Date.now(), stepId: next.step, kind: next.kind, label: next.label, detail: next.detail, time: now(), status: 'active' }
    t.events.push(ev)
    t.updatedAt = 'just now'
  }

  function approve(id: string, alwaysAllow = false) {
    if (online()) return act(id, 'approve', 'Approved — Nexora is continuing the task', { alwaysAllow })
    const t = byId(id)
    if (!t) return
    t.approval = undefined
    t.status = 'running'
    const ev = t.events[t.events.length - 1]
    if (ev) {
      ev.status = 'done'
      ev.label = 'Approved'
    }
    t.events.push({ id: 'e' + Date.now(), stepId: 's3', kind: 'email', label: 'Sending email', detail: '12 recipients', time: now(), status: 'active' })
    useUi().toast('Approved — Nexora is continuing the task', 'success')
  }

  function deny(id: string) {
    if (online()) return act(id, 'deny', 'Action denied')
    const t = byId(id)
    if (!t) return
    t.approval = undefined
    t.status = 'paused'
    const ev = t.events[t.events.length - 1]
    if (ev) {
      ev.status = 'failed'
      ev.label = 'Denied by you'
    }
    useUi().toast('Action denied — task paused', 'info')
  }

  async function retry(id: string): Promise<string | undefined> {
    if (online()) {
      try {
        const t = await api.post<Task>(`/tasks/${id}/retry`)
        upsert(t)
        useUi().toast(`Retrying as ${t.id}`, 'info')
        return t.id
      } catch (e) {
        useUi().toast(e instanceof Error ? e.message : String(e), 'error')
        return
      }
    }
    const t = byId(id)
    if (!t) return
    t.status = 'running'
    t.error = undefined
    t.steps.forEach((s) => {
      if (s.status === 'failed') s.status = 'active'
      if (s.status === 'skipped') s.status = 'pending'
    })
    t.events.push({ id: 'e' + Date.now(), stepId: 's2', kind: 'terminal', label: 'Retrying', detail: 'npm run build', time: now(), status: 'active' })
    useUi().toast('Retrying from the failed step', 'info')
    return id
  }

  const pause = (id: string) => (online() ? act(id, 'pause', 'Paused') : useUi().toast('Paused (demo)', 'info'))
  const resume = (id: string) => (online() ? act(id, 'resume', 'Resumed') : useUi().toast('Resumed (demo)', 'info'))
  const stop = (id: string) => (online() ? act(id, 'stop', 'Stopped') : useUi().toast('Stopped (demo)', 'info'))

  async function create(prompt: string, model = 'nexora-pro', attachments: Attachment[] = [], mode = 'auto'): Promise<Task> {
    if (online()) {
      const t =
        mode === 'research'
          ? await api.post<Task>('/research', { query: prompt, model })
          : await api.post<Task>('/tasks', { prompt, model, attachments: attachments.filter((a) => a.id), tags: mode === 'auto' ? [] : [mode[0].toUpperCase() + mode.slice(1)] })
      upsert(t)
      return t
    }
    const id = 'NX-' + (149 + items.value.filter((t) => Number(t.id.slice(3)) >= 149).length)
    const t: Task = {
      id,
      title: prompt.length > 60 ? prompt.slice(0, 57) + '…' : prompt,
      prompt,
      status: 'planning',
      tags: ['New'],
      model: useSettings().modelName(model),
      createdAt: now().slice(0, 5),
      updatedAt: 'just now',
      steps: [],
      events: [{ id: 'e1', stepId: 's1', kind: 'think', label: 'Planning approach', time: now(), status: 'active' }],
      live: true,
    }
    items.value.unshift(t)
    setTimeout(() => {
      const nt = byId(id)
      if (!nt) return
      nt.status = 'running'
      nt.steps = [
        { id: 's1', title: 'Understand the request', status: 'done' },
        { id: 's2', title: 'Gather information', status: 'active' },
        { id: 's3', title: 'Produce deliverable', status: 'pending' },
        { id: 's4', title: 'Review and report back', status: 'pending' },
      ]
      nt.events[0].status = 'done'
      nt.events.push({ id: 'e2', stepId: 's2', kind: 'search', label: 'Searching', detail: prompt.slice(0, 48), time: now(), status: 'active' })
    }, 2600)
    return t
  }

  /**
   * Steer a running task (queued for the agent's next step) or, once finished, continue it with a follow-up.
   * Offline: appended locally so the conversation is still visible in the demo.
   */
  async function message(id: string, content: string, attachments: Attachment[] = []): Promise<'queued' | 'followup'> {
    if (online()) {
      const r = await api.post<{ mode: 'queued' | 'followup'; task: Task }>(`/tasks/${id}/messages`, { content, attachments: attachments.filter((a) => a.id) })
      upsert(r.task)
      return r.mode
    }
    const t = byId(id)
    const running = !!t && ['running', 'planning', 'queued', 'awaiting_approval', 'paused'].includes(t.status)
    t?.thread?.push({ id: 'm' + Date.now(), role: 'user', content, time: now().slice(0, 5), kind: running ? 'instruction' : 'followup' })
    if (t && !t.thread) t.thread = [{ id: 'm' + Date.now(), role: 'user', content, time: now().slice(0, 5), kind: running ? 'instruction' : 'followup' }]
    useUi().toast(running ? 'Instruction noted (demo — connect the backend to steer real runs)' : 'Follow-ups need the backend', 'info')
    return running ? 'queued' : 'followup'
  }

  /** Create (or reuse) a public read-only replay link. Returns an absolute URL. */
  async function share(id: string): Promise<string> {
    if (!online()) throw new Error('Sharing needs the backend')
    const r = await api.post<{ token: string; path: string }>(`/tasks/${id}/share`)
    const t = byId(id)
    if (t) t.shareToken = r.token
    return location.origin + r.path
  }
  async function unshare(id: string) {
    await api.del(`/tasks/${id}/share`)
    const t = byId(id)
    if (t) t.shareToken = undefined
  }

  return { items, top, byId, counts, active, startSimulation, replaceAll, upsert, approve, deny, retry, pause, resume, stop, create, message, share, unshare }
})
