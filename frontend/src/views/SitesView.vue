<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Rocket, ExternalLink, Copy, Trash2, Eye, Monitor, Smartphone, ListTodo, RefreshCw } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import NxEmpty from '@/components/ui/NxEmpty.vue'
import { useRemote } from '@/composables/remote'
import { useUi } from '@/stores/ui'
import { useBackend } from '@/stores/backend'
import { api, absoluteApiUrl } from '@/api/client'

interface Site { id: string; slug: string; name: string; url: string; taskId?: string; files: number; size: string; visits: number; createdAt: string; updatedAt: string }

const router = useRouter()
const ui = useUi()
const backend = useBackend()
const { data: sites, live, reload } = useRemote<Site[]>('/sites', [])
const selectedId = ref<string | null>(null)
const device = ref<'desktop' | 'mobile'>('desktop')
const frameKey = ref(0)
const selected = computed(() => sites.value.find((s) => s.id === selectedId.value) ?? sites.value[0])
const when = (iso: string) => new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })

async function copy(s: Site) {
  await navigator.clipboard.writeText(absoluteApiUrl(s.url))
  ui.toast('Link copied', 'success')
}
async function remove(s: Site) {
  if (!confirm(`Unpublish “${s.name}”? The link will stop working.`)) return
  try {
    await api.del(`/sites/${s.id}`)
    sites.value = sites.value.filter((x) => x.id !== s.id)
    ui.toast('Site unpublished', 'success')
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  }
}
</script>

<template>
  <div class="page">
    <PageHeader title="Sites" subtitle="Websites and web apps Nexora built and published. Anyone with the link can open them — no sign-in needed." :icon="Rocket">
      <template #actions>
        <button class="btn btn-secondary" :disabled="!live" @click="reload"><RefreshCw />Refresh</button>
        <button class="btn btn-primary" @click="router.push({ path: '/', query: { prompt: 'Build a landing page website for ' } })"><Rocket />Build a site</button>
      </template>
    </PageHeader>
    <div class="page-body">
      <NxEmpty v-if="!backend.online" :icon="Rocket" title="Backend offline" body="Start the Python backend to see published sites." />
      <NxEmpty
        v-else-if="!sites.length"
        :icon="Rocket"
        title="No published sites yet"
        body="Ask Nexora to build a website (or run the “Landing page” playbook). When it finishes it asks before publishing, then the site appears here with a shareable link."
      />
      <div v-else class="split">
        <div class="list">
          <div v-for="s in sites" :key="s.id" class="list-row site" :class="{ selected: selected?.id === s.id }" tabindex="0" @click="selectedId = s.id" @keydown.enter="selectedId = s.id">
            <span class="s-ico"><Rocket /></span>
            <div class="grow" style="min-width: 0">
              <div class="truncate" style="font-weight: 500">{{ s.name }}</div>
              <div class="faint truncate mono" style="font-size: 11.5px">{{ s.url }}</div>
              <div class="faint row meta"><span>{{ s.files }} files · {{ s.size }}</span><span class="row" style="gap: 3px"><Eye />{{ s.visits }}</span><span>Updated {{ when(s.updatedAt) }}</span></div>
            </div>
            <div class="row acts" @click.stop>
              <a class="icon-btn icon-btn-sm" :href="absoluteApiUrl(s.url)" target="_blank" rel="noopener" title="Open" aria-label="Open"><ExternalLink /></a>
              <button class="icon-btn icon-btn-sm" title="Copy link" aria-label="Copy link" @click="copy(s)"><Copy /></button>
              <button v-if="s.taskId" class="icon-btn icon-btn-sm" title="Open task" aria-label="Open task" @click="router.push(`/tasks/${s.taskId}`)"><ListTodo /></button>
              <button class="icon-btn icon-btn-sm" title="Unpublish" aria-label="Unpublish" @click="remove(s)"><Trash2 /></button>
            </div>
          </div>
        </div>
        <section v-if="selected" class="preview">
          <div class="pv-bar">
            <span class="dots"><i /><i /><i /></span>
            <span class="pv-url mono truncate">{{ absoluteApiUrl(selected.url) }}</span>
            <button class="icon-btn icon-btn-sm" :class="{ on: device === 'desktop' }" title="Desktop" aria-label="Desktop" @click="device = 'desktop'"><Monitor /></button>
            <button class="icon-btn icon-btn-sm" :class="{ on: device === 'mobile' }" title="Mobile" aria-label="Mobile" @click="device = 'mobile'"><Smartphone /></button>
            <button class="icon-btn icon-btn-sm" title="Reload" aria-label="Reload" @click="frameKey++"><RefreshCw /></button>
          </div>
          <div class="pv-stage">
            <iframe :key="`${selected.id}-${frameKey}`" :src="absoluteApiUrl(selected.url)" :class="device" sandbox="allow-scripts allow-forms allow-popups" :title="`Preview of ${selected.name}`" />
          </div>
        </section>
      </div>
    </div>
  </div>
</template>

<style scoped>
.split {
  display: grid;
  grid-template-columns: minmax(300px, 400px) 1fr;
  height: 100%;
  min-height: 0;
  border-top: 1px solid var(--border);
}
.list {
  overflow: auto;
  border-right: 1px solid var(--border);
}
.site {
  padding: 12px var(--sp-6);
  gap: 12px;
  align-items: flex-start;
  height: auto;
}
.s-ico {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  flex: none;
  border-radius: 9px;
  background: var(--accent-soft);
  color: var(--accent-text);
}
.s-ico svg {
  width: 15px;
  height: 15px;
}
.meta {
  gap: 10px;
  font-size: 11.5px;
  margin-top: 2px;
  flex-wrap: wrap;
}
.meta svg {
  width: 12px;
  height: 12px;
}
.acts {
  gap: 2px;
}
.preview {
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: var(--sp-4);
  gap: 10px;
}
.pv-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 10px;
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  background: var(--bg-subtle, transparent);
}
.dots {
  display: flex;
  gap: 5px;
  margin-right: 6px;
}
.dots i {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--border-strong);
}
.pv-url {
  flex: 1;
  font-size: 12px;
  color: var(--text-secondary);
}
.icon-btn.on {
  color: var(--accent-text);
  background: var(--accent-soft);
}
.pv-stage {
  flex: 1;
  min-height: 420px;
  display: flex;
  justify-content: center;
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  overflow: hidden;
  background: #fff;
}
iframe {
  border: 0;
  width: 100%;
  height: 100%;
  background: #fff;
}
iframe.mobile {
  width: 390px;
  max-width: 100%;
  border-left: 1px solid var(--border);
  border-right: 1px solid var(--border);
}
@media (max-width: 1180px) {
  .split {
    grid-template-columns: 1fr;
  }
  .list {
    border-right: 0;
    border-bottom: 1px solid var(--border);
    max-height: 40vh;
  }
}
</style>
