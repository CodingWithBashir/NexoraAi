<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Mail, KeyRound, Github, ArrowRight, Sparkles } from 'lucide-vue-next'
import NxLogo from '@/components/ui/NxLogo.vue'
import { useAuth } from '@/stores/auth'

const auth = useAuth()
const router = useRouter()
const route = useRoute()
/** Where to go after signing in (only same-origin paths). */
const next = () => {
  const n = typeof route.query.next === 'string' ? route.query.next : '/'
  return n.startsWith('/') && !n.startsWith('//') ? n : '/'
}
const mode = ref<'signin' | 'signup' | 'magic'>('signin')
const email = ref('')
const password = ref('')
const busy = ref(false)
const error = ref('')
const notice = ref('')

auth.init().then((ok) => {
  if (ok) router.replace(next())
})

async function submit() {
  error.value = notice.value = ''
  busy.value = true
  try {
    if (mode.value === 'magic') {
      await auth.magicLink(email.value)
      notice.value = `We sent a sign-in link to ${email.value}.`
    } else if (mode.value === 'signup') {
      const { needsConfirmation } = await auth.signUp(email.value, password.value)
      if (needsConfirmation) notice.value = 'Check your inbox to confirm your email, then sign in.'
      else router.replace(next())
    } else {
      await auth.signInWithPassword(email.value, password.value)
      router.replace(next())
    }
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <main class="login">
    <section class="panel card">
      <header class="head">
        <NxLogo :size="34" />
        <h1>{{ mode === 'signup' ? 'Create your Nexora account' : 'Sign in to Nexora' }}</h1>
        <p class="muted">Your tasks, chats, files and memory stay private to your account.</p>
      </header>

      <div class="seg" role="tablist">
        <button :class="{ on: mode === 'signin' }" @click="mode = 'signin'">Password</button>
        <button :class="{ on: mode === 'magic' }" @click="mode = 'magic'">Email link</button>
        <button :class="{ on: mode === 'signup' }" @click="mode = 'signup'">Sign up</button>
      </div>

      <form class="form" @submit.prevent="submit">
        <label class="field">
          <span>Email</span>
          <div class="input-wrap"><Mail /><input v-model="email" class="input" type="email" required autocomplete="email" placeholder="you@company.com" /></div>
        </label>
        <label v-if="mode !== 'magic'" class="field">
          <span>Password</span>
          <div class="input-wrap"><KeyRound /><input v-model="password" class="input" type="password" required minlength="6" :autocomplete="mode === 'signup' ? 'new-password' : 'current-password'" /></div>
        </label>
        <p v-if="error" class="msg err" role="alert">{{ error }}</p>
        <p v-if="notice" class="msg ok" role="status">{{ notice }}</p>
        <button class="btn btn-primary" type="submit" :disabled="busy">
          {{ busy ? 'Please wait…' : mode === 'signup' ? 'Create account' : mode === 'magic' ? 'Send link' : 'Sign in' }}<ArrowRight />
        </button>
      </form>

      <div class="or"><span>or</span></div>
      <button class="btn btn-secondary" @click="auth.oauth('github').catch((e) => (error = e.message))"><Github />Continue with GitHub</button>
      <p class="faint foot"><Sparkles :size="12" /> Accounts are provided by Supabase Auth.</p>
    </section>
  </main>
</template>

<style scoped>
.login {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 24px;
  background: radial-gradient(1200px 600px at 50% -10%, var(--accent-soft), transparent 70%), var(--bg);
}
.panel {
  width: min(400px, 100%);
  padding: 28px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.head {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 8px;
}
.head h1 {
  font-size: var(--text-xl);
  font-weight: 600;
  margin: 6px 0 0;
}
.head p {
  margin: 0;
  font-size: var(--text-sm);
}
.seg {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  padding: 3px;
  gap: 3px;
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  background: var(--bg);
}
.seg button {
  height: 28px;
  border-radius: calc(var(--r-md) - 3px);
  color: var(--text-muted);
  font-size: var(--text-sm);
}
.seg button.on {
  background: var(--bg-raised);
  color: var(--text);
}
.form {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: var(--text-sm);
  color: var(--text-muted);
}
.msg {
  margin: 0;
  font-size: var(--text-sm);
  padding: 8px 10px;
  border-radius: var(--r-sm);
}
.msg.err {
  color: var(--danger);
  background: var(--danger-soft);
}
.msg.ok {
  color: var(--success);
  background: var(--success-soft);
}
.btn {
  justify-content: center;
}
.or {
  display: flex;
  align-items: center;
  gap: 10px;
  color: var(--text-faint);
  font-size: var(--text-xs);
}
.or::before,
.or::after {
  content: '';
  flex: 1;
  height: 1px;
  background: var(--border);
}
.foot {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-size: var(--text-xs);
  margin: 0;
}
</style>
