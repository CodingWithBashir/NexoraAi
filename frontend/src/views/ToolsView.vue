<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Wrench, Search, Plug, Globe, Terminal, SquareTerminal, FolderOpen, Mail, Calendar, Sheet, Webhook, ImagePlus, FileText, CreditCard, Presentation, Rocket, Network, HardDrive, Github, MessageSquare, BookMarked } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import NxTabs from '@/components/ui/NxTabs.vue'
import NxToggle from '@/components/ui/NxToggle.vue'
import NxStatus from '@/components/ui/NxStatus.vue'
import { toolRuns, tools as seed } from '@/data/mock'
import type { ToolInfo, ToolRun } from '@/types'
import { api } from '@/api/client'
import { useBackend } from '@/stores/backend'
import { useUi } from '@/stores/ui'

const route = useRoute()
const tab = computed(() => route.params.tab as string)
const tools = ref<ToolInfo[]>(structuredClone(seed))
const history = ref<ToolRun[]>(structuredClone(toolRuns))
const backend = useBackend()
async function refresh() {
  if (!backend.online) return
  ;[tools.value, history.value] = await Promise.all([api.get<ToolInfo[]>('/tools'), api.get<ToolRun[]>('/tool-runs')])
}
watch(() => backend.online, refresh, { immediate: true })
/** Permissions are enforced by the backend agent runtime, so persist every change. */
async function update(t: ToolInfo, patch: Partial<Pick<ToolInfo, 'permission' | 'enabled'>>) {
  Object.assign(t, patch)
  if (!backend.online) return
  try {
    Object.assign(t, await api.patch<ToolInfo>(`/tools/${t.id}`, patch))
  } catch (e) {
    useUi().toast(e instanceof Error ? e.message : String(e), 'error')
  }
}
const q = ref('')
const cat = ref('All')
const status = ref('all')
const cats = ['All', 'Web', 'Code', 'Files', 'Communication', 'Data', 'Media']
const filtered = computed(() => tools.value.filter((t) => (cat.value === 'All' || t.category === cat.value) && (t.name + t.description).toLowerCase().includes(q.value.toLowerCase())))
const runs = computed(() => history.value.filter((r) => status.value === 'all' || r.status === status.value))
const iconMap: Record<string, unknown> = { Globe, Search, Terminal, SquareTerminal, FolderOpen, Mail, Calendar, Sheet, Webhook, ImagePlus, FileText, CreditCard, Presentation, Rocket, Network, HardDrive, Github, MessageSquare, Plug, BookMarked }
const icon = (n: string) => iconMap[n] ?? Wrench
const permLabel = { auto: 'Auto', ask: 'Requires approval', blocked: 'Blocked' }
const permTone = { auto: 'pill-success', ask: 'pill-warning', blocked: 'pill-danger' }
</script>

<template>
  <div class="page">
    <PageHeader title="Tools" subtitle="Capabilities Nexora can use, their permissions, and every call it has made." :icon="Wrench">
      <template #actions>
        <RouterLink to="/settings/connectors" class="btn btn-secondary"><Plug />Connect apps &amp; MCP</RouterLink>
        <RouterLink to="/playbooks" class="btn btn-primary"><BookMarked />Playbooks</RouterLink>
      </template>
      <template #tabs>
        <NxTabs :tabs="[{ id: 'directory', label: 'Directory', count: tools.length, to: '/tools/directory' }, { id: 'history', label: 'Execution history', count: history.length, to: '/tools/history' }]" />
      </template>
    </PageHeader>

    <div class="page-body">
      <div v-if="tab === 'directory'" class="page-pad" style="padding-top: 16px">
        <div class="t-tools">
          <div class="input-wrap" style="width: 240px"><Search /><input v-model="q" class="input" placeholder="Search tools" /></div>
          <button v-for="c in cats" :key="c" class="chip" :class="{ active: cat === c }" @click="cat = c">{{ c }}</button>
        </div>
        <div class="tgrid">
          <article v-for="t in filtered" :key="t.id" class="card tcard" :class="{ off: !t.enabled }">
            <div class="row">
              <span class="ticon"><component :is="icon(t.icon)" /></span>
              <div class="grow">
                <div class="tname">{{ t.name }}</div>
                <div class="faint" style="font-size: 11.5px">{{ t.category }}</div>
              </div>
              <NxToggle :model-value="t.enabled" :disabled="t.permission === 'blocked'" :label="`Enable ${t.name}`" @update:model-value="(v: boolean) => update(t, { enabled: v })" />
            </div>
            <p class="muted tdesc">{{ t.description }}</p>
            <div class="row tfoot">
              <select :value="t.permission" class="select perm" @change="update(t, { permission: ($event.target as HTMLSelectElement).value as ToolInfo['permission'] })" :aria-label="`${t.name} permission`">
                <option value="auto">Auto</option><option value="ask">Requires approval</option><option value="blocked">Blocked</option>
              </select>
              <span class="perm-dot" :class="permTone[t.permission]" :title="permLabel[t.permission]" />
              <span class="spacer" />
              <span class="faint tabular" style="font-size: 12px">{{ t.uses.toLocaleString() }} uses</span>
            </div>
          </article>
        </div>
      </div>

      <div v-else>
        <div class="t-tools pad-x">
          <button v-for="s in ['all', 'success', 'running', 'error', 'denied']" :key="s" class="chip" :class="{ active: status === s }" @click="status = s">{{ s === 'all' ? 'All' : s[0].toUpperCase() + s.slice(1) }}</button>
        </div>
        <table class="table">
          <thead><tr><th class="pl">Status</th><th>Tool</th><th>Action</th><th class="hide-sm">Task</th><th class="hide-sm">Duration</th><th class="pr">Time</th></tr></thead>
          <tbody>
            <tr v-for="r in runs" :key="r.id">
              <td class="pl"><NxStatus :status="r.status" variant="pill" /></td>
              <td style="font-weight: 500">{{ r.tool }}</td>
              <td><code class="act truncate">{{ r.action }}</code></td>
              <td class="hide-sm"><RouterLink :to="`/tasks/${r.task}`" class="tag mono">{{ r.task }}</RouterLink></td>
              <td class="muted tabular hide-sm">{{ r.duration }}</td>
              <td class="muted tabular pr">{{ r.time }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<style scoped>
.t-tools {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 16px;
  overflow-x: auto;
}
.pad-x {
  padding: 16px var(--sp-8) 0;
}
.tgrid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
  gap: 12px;
}
.tcard {
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  transition: border-color var(--dur-fast), opacity var(--dur-fast);
}
.tcard:hover {
  border-color: var(--border-strong);
}
.tcard.off {
  opacity: 0.6;
}
.ticon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: var(--bg-raised);
  border: 1px solid var(--border);
  color: var(--text-secondary);
}
.ticon svg {
  width: 16px;
  height: 16px;
}
.tname {
  font-weight: 600;
}
.tdesc {
  min-height: 40px;
  font-size: var(--text-sm);
}
.perm {
  width: 170px;
  height: 28px;
  font-size: 12px;
}
.perm-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  padding: 0;
}
.perm-dot.pill-success { background: var(--success); }
.perm-dot.pill-warning { background: var(--warning); }
.perm-dot.pill-danger { background: var(--danger); }
.pl {
  padding-left: var(--sp-8) !important;
}
.pr {
  padding-right: var(--sp-8) !important;
}
.act {
  font-size: 12px;
  color: var(--text-secondary);
  display: inline-block;
  max-width: 340px;
}
@media (max-width: 768px) {
  .pad-x {
    padding: 12px var(--sp-4) 0;
  }
  .pl {
    padding-left: var(--sp-4) !important;
  }
  .pr {
    padding-right: var(--sp-4) !important;
  }
  .hide-sm {
    display: none;
  }
  .act {
    max-width: 140px;
  }
}
</style>
