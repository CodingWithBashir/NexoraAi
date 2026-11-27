import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type { SupabaseClient, User } from '@supabase/supabase-js'
import { api, setAccessToken, setUnauthorizedHandler } from '@/api/client'
import { useBackend } from './backend'

interface AuthConfig {
  mode: 'none' | 'supabase'
  supabaseUrl?: string
  anonKey?: string
}

/**
 * Accounts. The backend tells us (GET /api/auth/config) whether sign-in is required, so the
 * frontend needs no build-time secrets. In single-user mode everything here is a no-op.
 */
export const useAuth = defineStore('auth', () => {
  const mode = ref<'unknown' | 'none' | 'supabase'>('unknown')
  const user = ref<User | null>(null)
  const ready = ref(false)
  let client: SupabaseClient | null = null

  const required = computed(() => mode.value === 'supabase')
  const signedIn = computed(() => mode.value === 'none' || !!user.value)
  const displayName = computed(() => (user.value?.user_metadata?.full_name as string) || user.value?.email?.split('@')[0] || 'Bashir')
  const email = computed(() => user.value?.email ?? null)

  /** Resolve the auth mode and any existing session. Returns false when the user must sign in. */
  async function init(): Promise<boolean> {
    if (ready.value) return signedIn.value
    let cfg: AuthConfig = { mode: 'none' }
    try {
      cfg = await api.get<AuthConfig>('/auth/config', 2500)
    } catch {
      /* backend offline → standalone demo, no accounts */
    }
    mode.value = cfg.mode
    if (cfg.mode === 'supabase' && cfg.supabaseUrl && cfg.anonKey) {
      const { createClient } = await import('@supabase/supabase-js')
      client = createClient(cfg.supabaseUrl, cfg.anonKey, { auth: { persistSession: true, autoRefreshToken: true } })
      const { data } = await client.auth.getSession()
      user.value = data.session?.user ?? null
      setAccessToken(data.session?.access_token ?? null)
      client.auth.onAuthStateChange((event, session) => {
        user.value = session?.user ?? null
        setAccessToken(session?.access_token ?? null)
        // The live event stream carries the token in its URL; reopen it with the fresh one.
        if (event === 'TOKEN_REFRESHED' && useBackend().online) useBackend().resubscribe()
      })
      setUnauthorizedHandler(() => {
        if (!window.location.pathname.startsWith('/login')) window.location.assign('/login')
      })
    }
    ready.value = true
    return signedIn.value
  }

  async function signInWithPassword(emailAddr: string, password: string) {
    if (!client) throw new Error('Accounts are not enabled')
    const { error } = await client.auth.signInWithPassword({ email: emailAddr, password })
    if (error) throw error
  }

  async function signUp(emailAddr: string, password: string) {
    if (!client) throw new Error('Accounts are not enabled')
    const { data, error } = await client.auth.signUp({ email: emailAddr, password, options: { emailRedirectTo: window.location.origin } })
    if (error) throw error
    return { needsConfirmation: !data.session }
  }

  async function magicLink(emailAddr: string) {
    if (!client) throw new Error('Accounts are not enabled')
    const { error } = await client.auth.signInWithOtp({ email: emailAddr, options: { emailRedirectTo: window.location.origin } })
    if (error) throw error
  }

  async function oauth(provider: 'github' | 'google') {
    if (!client) throw new Error('Accounts are not enabled')
    const { error } = await client.auth.signInWithOAuth({ provider, options: { redirectTo: window.location.origin } })
    if (error) throw error
  }

  async function signOut() {
    await client?.auth.signOut()
    user.value = null
    setAccessToken(null)
    window.location.assign('/login')
  }

  return { mode, user, ready, required, signedIn, displayName, email, init, signInWithPassword, signUp, magicLink, oauth, signOut }
})
