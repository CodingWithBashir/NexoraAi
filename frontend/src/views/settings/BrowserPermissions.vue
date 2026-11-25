<script setup lang="ts">
import { ref } from 'vue'
import { Plus, Trash2, Globe } from 'lucide-vue-next'
import NxToggle from '@/components/ui/NxToggle.vue'
import { useSettings } from '@/stores/settings'

const s = useSettings()
const newDomain = ref('')
function add() {
  if (!newDomain.value.trim()) return
  s.sitePermissions.push({ domain: newDomain.value.trim(), access: 'ask', login: false, downloads: false })
  newDomain.value = ''
}
</script>

<template>
  <section class="setting-section">
    <h2>Browser behaviour</h2>
    <p class="desc">How the sandboxed browser behaves when Nexora uses it.</p>
    <div class="setting-group">
      <div class="setting-row"><div class="meta"><div class="title">Show browser while agent works</div><div class="help">Stream the live viewport to the Computer panel.</div></div><div class="control"><NxToggle :model-value="!s.browser.headless" label="Show browser" @update:model-value="(v) => (s.browser.headless = !v)" /></div></div>
      <div class="setting-row"><div class="meta"><div class="title">Block trackers and ads</div></div><div class="control"><NxToggle v-model="s.browser.blockTrackers" label="Block trackers" /></div></div>
      <div class="setting-row"><div class="meta"><div class="title">Allow automatic downloads</div><div class="help">Otherwise each download asks for approval.</div></div><div class="control"><NxToggle v-model="s.browser.autoDownload" label="Automatic downloads" /></div></div>
      <div class="setting-row">
        <div class="meta"><div class="title">Cookies</div><div class="help">Where browser sessions are stored.</div></div>
        <div class="control"><select v-model="s.browser.cookies" class="select"><option value="session">Per task (cleared after)</option><option value="persist">Persist across tasks</option><option value="none">Block all</option></select></div>
      </div>
    </div>
  </section>

  <section class="setting-section">
    <h2>Site permissions</h2>
    <p class="desc">Allow, ask, or block specific sites. Wildcards like <code>*.example.com</code> are supported.</p>
    <div class="setting-group">
      <div class="perm-head">
        <span class="grow">Site</span><span class="c-acc">Access</span><span class="c-t">Sign in</span><span class="c-t">Downloads</span><span class="c-x" />
      </div>
      <div v-for="(p, i) in s.sitePermissions" :key="p.domain" class="perm-row">
        <span class="grow row"><Globe class="gi" /><span class="mono">{{ p.domain }}</span></span>
        <span class="c-acc">
          <select v-model="p.access" class="select sm" :class="p.access" :aria-label="`Access for ${p.domain}`">
            <option value="allow">Allow</option><option value="ask">Ask</option><option value="block">Block</option>
          </select>
        </span>
        <span class="c-t"><NxToggle v-model="p.login" size="sm" :disabled="p.access === 'block'" :label="`Sign in on ${p.domain}`" /></span>
        <span class="c-t"><NxToggle v-model="p.downloads" size="sm" :disabled="p.access === 'block'" :label="`Downloads on ${p.domain}`" /></span>
        <span class="c-x"><button class="icon-btn icon-btn-sm" aria-label="Remove" @click="s.sitePermissions.splice(i, 1)"><Trash2 /></button></span>
      </div>
      <form class="perm-add" @submit.prevent="add">
        <input v-model="newDomain" class="input" placeholder="Add a site, e.g. notion.so" />
        <button class="btn btn-secondary"><Plus />Add</button>
      </form>
    </div>
  </section>
</template>

<style scoped>
.perm-head,
.perm-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 16px;
}
.perm-head {
  height: 36px;
  font-size: var(--text-xs);
  color: var(--text-muted);
  border-bottom: 1px solid var(--border);
}
.perm-row {
  height: 48px;
  border-bottom: 1px solid var(--border-subtle);
}
.gi {
  width: 14px;
  height: 14px;
  color: var(--text-faint);
}
.c-acc {
  width: 110px;
}
.c-t {
  width: 76px;
  display: flex;
  justify-content: center;
}
.c-x {
  width: 28px;
}
.select.sm {
  height: 28px;
  font-size: 12px;
}
.select.allow {
  color: var(--success);
}
.select.block {
  color: var(--danger);
}
.select.ask {
  color: var(--warning);
}
.perm-add {
  display: flex;
  gap: 8px;
  padding: 12px 16px;
}
@media (max-width: 600px) {
  .c-t:last-of-type {
    display: none;
  }
  .c-t {
    width: 50px;
  }
  .perm-head .c-t {
    font-size: 10px;
  }
}
</style>
