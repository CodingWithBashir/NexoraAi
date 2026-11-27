import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/client'

export interface UsageSummary {
  month: string
  spendUsd: number
  tokens: number
  budget: { monthlyUsd?: number | null; perTaskUsd?: number | null }
  tasks: { id: string; title: string; inputTokens: number; outputTokens: number; cost: number }[]
}

/** Month-to-date model usage and budget (GET /api/usage). Refreshed on connect and when tasks finish. */
export const useUsage = defineStore('usage', () => {
  const data = ref<UsageSummary | null>(null)
  let timer: number | undefined

  async function refresh() {
    try {
      data.value = await api.get<UsageSummary>('/usage')
    } catch {
      /* offline */
    }
  }
  /** Coalesce bursts of task updates into one request. */
  function refreshSoon() {
    window.clearTimeout(timer)
    timer = window.setTimeout(refresh, 800)
  }

  const percent = computed(() => {
    const b = data.value?.budget?.monthlyUsd
    return b ? Math.min(100, Math.round(((data.value?.spendUsd ?? 0) / b) * 100)) : null
  })
  const label = computed(() => {
    const d = data.value
    if (!d) return null
    const tok = d.tokens >= 1e6 ? (d.tokens / 1e6).toFixed(1) + 'M' : d.tokens >= 1000 ? Math.round(d.tokens / 1000) + 'k' : String(d.tokens)
    const usd = `$${d.spendUsd.toFixed(d.spendUsd < 1 ? 3 : 2)}`
    return percent.value !== null ? `${usd} of $${d.budget.monthlyUsd} · ${percent.value}%` : `${usd} · ${tok} tokens this month`
  })

  return { data, percent, label, refresh, refreshSoon }
})
