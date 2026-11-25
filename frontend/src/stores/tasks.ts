import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { tasks as seed } from '@/data/mock'
import type { Task, TaskEvent, ToolKind } from '@/types'
import { useUi } from './ui'

/**
 * Simulated agent runtime. Mirrors the event contract the Python backend
 * will stream over SSE/WebSocket: plan → events → approval? → result | error.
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
  const counts = computed(() => {
    const c: Record<string, number> = { all: items.value.length }
    for (const t of items.value) c[t.status] = (c[t.status] ?? 0) + 1
    return c
  })
  const active = computed(() => items.value.filter((t) => ['running', 'planning', 'awaiting_approval', 'queued'].includes(t.status)))

  let cursor = 1
  let timer: number | undefined

  function startSimulation() {
    if (timer) return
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

  function approve(id: string) {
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

  function retry(id: string) {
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
  }

  function create(prompt: string, model = 'Nexora Pro'): Task {
    const id = 'NX-' + (149 + items.value.filter((t) => Number(t.id.slice(3)) >= 149).length)
    const t: Task = {
      id,
      title: prompt.length > 60 ? prompt.slice(0, 57) + '…' : prompt,
      prompt,
      status: 'planning',
      tags: ['New'],
      model,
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

  return { items, byId, counts, active, startSimulation, approve, deny, retry, create }
})
