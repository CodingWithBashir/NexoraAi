<script setup lang="ts">
import { Moon, Sun, Monitor } from 'lucide-vue-next'
import NxToggle from '@/components/ui/NxToggle.vue'
import { useSettings } from '@/stores/settings'
import { useUi, type ThemePref } from '@/stores/ui'

const s = useSettings()
const ui = useUi()
const themes: { id: ThemePref; label: string; icon: unknown }[] = [
  { id: 'dark', label: 'Dark', icon: Moon },
  { id: 'light', label: 'Light', icon: Sun },
  { id: 'system', label: 'System', icon: Monitor },
]
</script>

<template>
  <section class="setting-section">
    <h2>Profile</h2>
    <p class="desc">How Nexora addresses you and formats dates.</p>
    <div class="setting-group">
      <div class="setting-row">
        <span class="avatar">B</span>
        <div class="meta"><div class="title">{{ s.general.name }}</div><div class="help">{{ s.general.email }}</div></div>
        <div class="control"><button class="btn btn-secondary btn-sm">Change avatar</button></div>
      </div>
      <div class="setting-row"><div class="meta"><div class="title">Display name</div></div><div class="control"><input v-model="s.general.name" class="input" style="width: 220px" /></div></div>
      <div class="setting-row"><div class="meta"><div class="title">Language</div></div><div class="control"><select v-model="s.general.language" class="select"><option>English</option><option>Français</option><option>Kinyarwanda</option><option>Kiswahili</option></select></div></div>
      <div class="setting-row"><div class="meta"><div class="title">Time zone</div></div><div class="control"><select v-model="s.general.timezone" class="select"><option>Africa/Kigali (UTC+2)</option><option>UTC</option><option>Europe/London</option><option>America/New_York</option></select></div></div>
    </div>
  </section>

  <section class="setting-section">
    <h2>Appearance</h2>
    <p class="desc">Theme applies across every workspace. "System" follows your OS.</p>
    <div class="themes">
      <button v-for="t in themes" :key="t.id" class="theme-card" :class="[{ on: ui.themePref === t.id }, `prev-${t.id}`]" @click="ui.themePref = t.id">
        <div class="tp">
          <div class="tp-side" /><div class="tp-main"><div class="tp-line w60" /><div class="tp-line w80" /><div class="tp-box" /></div>
        </div>
        <div class="row tl"><component :is="t.icon" />{{ t.label }}</div>
      </button>
    </div>
    <div class="setting-group" style="margin-top: 14px">
      <div class="setting-row"><div class="meta"><div class="title">Density</div><div class="help">Compact shows more rows in lists and tables.</div></div><div class="control"><select v-model="s.general.density" class="select"><option value="comfortable">Comfortable</option><option value="compact">Compact</option></select></div></div>
    </div>
  </section>

  <section class="setting-section">
    <h2>Behaviour</h2>
    <p class="desc">Defaults for the composer and agent.</p>
    <div class="setting-group">
      <div class="setting-row"><div class="meta"><div class="title">Send with Enter</div><div class="help">Use Shift+Enter for a new line.</div></div><div class="control"><NxToggle v-model="s.general.sendOnEnter" label="Send with Enter" /></div></div>
      <div class="setting-row"><div class="meta"><div class="title">Agent mode by default</div><div class="help">New prompts on Home run as autonomous tasks.</div></div><div class="control"><NxToggle v-model="s.general.agentMode" label="Agent mode by default" /></div></div>
      <div class="setting-row"><div class="meta"><div class="title">Sounds</div><div class="help">Play a sound when a task completes or needs approval.</div></div><div class="control"><NxToggle v-model="s.general.sounds" label="Sounds" /></div></div>
    </div>
  </section>
</template>

<style scoped>
.avatar {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: var(--nx-gradient);
  color: #0b0c0f;
  font-weight: 700;
}
.themes {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}
.theme-card {
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  padding: 8px;
  text-align: left;
  background: var(--bg-elevated);
  transition: border-color var(--dur-fast), box-shadow var(--dur-fast);
}
.theme-card.on {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}
.tp {
  display: flex;
  height: 84px;
  border-radius: var(--r-md);
  overflow: hidden;
  border: 1px solid var(--border);
}
.tp-side {
  width: 28%;
}
.tp-main {
  flex: 1;
  padding: 10px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.tp-line {
  height: 6px;
  border-radius: 3px;
}
.w60 { width: 60%; }
.w80 { width: 80%; }
.tp-box {
  flex: 1;
  border-radius: 5px;
}
.prev-dark .tp-side { background: #0e0f13; }
.prev-dark .tp-main { background: #121318; }
.prev-dark .tp-line { background: #2a2d36; }
.prev-dark .tp-box { background: #1c1e25; border: 1px solid #6e7bff; }
.prev-light .tp-side { background: #f6f7f9; }
.prev-light .tp-main { background: #fff; }
.prev-light .tp-line { background: #e4e6eb; }
.prev-light .tp-box { background: #f3f4f6; border: 1px solid #5a67f2; }
.prev-system .tp-side { background: linear-gradient(180deg, #0e0f13 50%, #f6f7f9 50%); }
.prev-system .tp-main { background: linear-gradient(135deg, #121318 50%, #fff 50%); }
.prev-system .tp-line { background: #888; opacity: 0.4; }
.prev-system .tp-box { background: transparent; border: 1px solid #6e7bff; }
.tl {
  padding: 8px 4px 2px;
  font-weight: 500;
}
.tl svg {
  width: 14px;
  height: 14px;
  color: var(--text-muted);
}
@media (max-width: 560px) {
  .themes {
    grid-template-columns: 1fr 1fr 1fr;
    gap: 8px;
  }
  .tp {
    height: 56px;
  }
}
</style>
