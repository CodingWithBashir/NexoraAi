<script setup lang="ts">
import { ref } from 'vue'
import { Monitor, Smartphone, TriangleAlert } from 'lucide-vue-next'
import NxToggle from '@/components/ui/NxToggle.vue'
import { useSettings } from '@/stores/settings'
import { useUi } from '@/stores/ui'

const s = useSettings()
const ui = useUi()
const sessions = ref([
  { id: 1, device: 'Chrome on macOS', where: 'Kigali, RW', when: 'Current session', icon: Monitor, current: true },
  { id: 2, device: 'Nexora for iOS', where: 'Kigali, RW', when: '2 hours ago', icon: Smartphone },
  { id: 3, device: 'Firefox on Ubuntu', where: 'Nairobi, KE', when: '5 days ago', icon: Monitor },
])
function revoke(id: number) {
  sessions.value = sessions.value.filter((x) => x.id !== id)
  ui.toast('Session revoked', 'success')
}
</script>

<template>
  <section class="setting-section">
    <h2>Agent safeguards</h2>
    <p class="desc">Control what Nexora may do without asking you first.</p>
    <div class="setting-group">
      <div class="setting-row"><div class="meta"><div class="title">Require approval for destructive actions</div><div class="help">Deleting files, force-pushing, dropping tables, cancelling subscriptions.</div></div><div class="control"><NxToggle v-model="s.security.approvalDestructive" label="Require approval for destructive actions" /></div></div>
      <div class="setting-row"><div class="meta"><div class="title">Require approval for external communication</div><div class="help">Sending email or messages, posting publicly, submitting forms.</div></div><div class="control"><NxToggle v-model="s.security.approvalExternal" label="Require approval for external communication" /></div></div>
      <div class="setting-row">
        <div class="meta"><div class="title">Sandbox network access</div><div class="help">Which hosts code running in the sandbox can reach.</div></div>
        <div class="control"><select v-model="s.security.sandboxNetwork" class="select"><option value="none">No network</option><option value="allowlist">Allowlist only</option><option value="all">Unrestricted</option></select></div>
      </div>
      <div class="setting-row"><div class="meta"><div class="title">Redact secrets from logs</div><div class="help">API keys, tokens and passwords are masked in transcripts.</div></div><div class="control"><NxToggle v-model="s.security.secretRedaction" label="Redact secrets" /></div></div>
    </div>
  </section>

  <section class="setting-section">
    <h2>Authentication</h2>
    <p class="desc">Protect your account and connected tools.</p>
    <div class="setting-group">
      <div class="setting-row"><div class="meta"><div class="title">Two-factor authentication</div><div class="help">Authenticator app · enabled Oct 2, 2026</div></div><div class="control"><NxToggle v-model="s.security.twoFactor" label="Two-factor authentication" /></div></div>
      <div class="setting-row"><div class="meta"><div class="title">Session timeout</div></div><div class="control"><select v-model="s.security.sessionTimeout" class="select"><option value="1d">1 day</option><option value="7d">7 days</option><option value="30d">30 days</option></select></div></div>
    </div>
  </section>

  <section class="setting-section">
    <h2>Active sessions</h2>
    <p class="desc">Devices currently signed in to your account.</p>
    <div class="setting-group">
      <div v-for="x in sessions" :key="x.id" class="setting-row">
        <component :is="x.icon" class="di" />
        <div class="meta"><div class="title">{{ x.device }}</div><div class="help">{{ x.where }} · {{ x.when }}</div></div>
        <div class="control">
          <span v-if="x.current" class="pill pill-success">This device</span>
          <button v-else class="btn btn-ghost btn-sm" @click="revoke(x.id)">Revoke</button>
        </div>
      </div>
    </div>
  </section>

  <section class="setting-section">
    <h2>Danger zone</h2>
    <div class="setting-group danger">
      <div class="setting-row">
        <TriangleAlert class="di" style="color: var(--danger)" />
        <div class="meta"><div class="title">Delete all data</div><div class="help">Permanently deletes tasks, chats, files, memory and knowledge sources. This cannot be undone.</div></div>
        <div class="control"><button class="btn btn-danger btn-sm">Delete all data</button></div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.di {
  width: 17px;
  height: 17px;
  color: var(--text-muted);
  flex: none;
}
.danger {
  border-color: color-mix(in srgb, var(--danger) 40%, transparent);
}
</style>
