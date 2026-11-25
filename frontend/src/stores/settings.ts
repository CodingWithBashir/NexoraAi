import { defineStore } from 'pinia'
import { reactive, ref } from 'vue'
import { models as seedModels } from '@/data/mock'
import type { ModelInfo } from '@/types'

export const useSettings = defineStore('settings', () => {
  const models = ref<ModelInfo[]>(structuredClone(seedModels))
  const defaultModel = ref('nexora-pro')
  const modelConfig = reactive({ temperature: 0.4, maxTokens: 8192, topP: 0.95, reasoning: 'medium', streaming: true, systemPrompt: 'You are Nexora, an autonomous agent. Be concise, cite sources, and ask before irreversible actions.' })

  const general = reactive({ name: 'Bashir', email: 'bashir@nexora.dev', language: 'English', timezone: 'Africa/Kigali (UTC+2)', density: 'comfortable', sendOnEnter: true, agentMode: true, sounds: false })

  const security = reactive({
    approvalDestructive: true,
    approvalExternal: true,
    sandboxNetwork: 'allowlist',
    twoFactor: true,
    secretRedaction: true,
    sessionTimeout: '7d',
  })

  const sitePermissions = ref([
    { domain: 'github.com', access: 'allow', login: true, downloads: true },
    { domain: '*.google.com', access: 'allow', login: true, downloads: false },
    { domain: 'deskly.io', access: 'allow', login: false, downloads: false },
    { domain: 'linkedin.com', access: 'ask', login: false, downloads: false },
    { domain: '*.bank.*', access: 'block', login: false, downloads: false },
  ])

  const browser = reactive({ headless: false, blockTrackers: true, autoDownload: false, cookies: 'session' })

  const modelName = (id: string) => models.value.find((m) => m.id === id)?.name ?? id

  return { models, defaultModel, modelConfig, general, security, sitePermissions, browser, modelName }
})
