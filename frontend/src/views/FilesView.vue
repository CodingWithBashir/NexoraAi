<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Search, LayoutGrid, List, Upload, ChevronRight, Star, Download, ExternalLink, MessageSquare, X, HardDrive, Clock, Bot, Trash2, LoaderCircle } from 'lucide-vue-next'
import FileIcon from '@/components/ui/FileIcon.vue'
import FilePreview from '@/components/agent/FilePreview.vue'
import LiveFilePreview from '@/components/agent/LiveFilePreview.vue'
import NxEmpty from '@/components/ui/NxEmpty.vue'
import { files as demoFiles } from '@/data/mock'
import { useUi } from '@/stores/ui'
import { useBackend } from '@/stores/backend'
import { useRemote } from '@/composables/remote'
import { api, fileUrl, upload } from '@/api/client'
import type { FileItem } from '@/types'

type Item = FileItem & { stored?: boolean }
const backend = useBackend()
const { data: files, live, reload } = useRemote<Item[]>('/files', demoFiles)
const fileInput = ref<HTMLInputElement>()
const uploading = ref(0)
/** Current folder ('' = root). Task outputs land in '' (or 'Research'); uploads in 'Uploads'. */
const folder = ref((useRoute().query.folder as string) ?? '')
const norm = (f: string) => (f === '/' ? '' : f)

const route = useRoute()
const router = useRouter()
const ui = useUi()
const q = ref('')
const view = ref<'list' | 'grid'>('list')
const typeFilter = ref('all')
const selectedId = ref<string | null>((route.query.f as string) ?? null)
watch(() => route.query.f, (f) => f && (selectedId.value = f as string))
const selected = computed(() => files.value.find((f) => f.id === selectedId.value && f.type !== 'folder'))
watch(live, (isLive) => {
  if (!isLive && !selectedId.value && window.innerWidth >= 1100) selectedId.value = 'f3'
}, { immediate: true })

/** Rows for the current folder: sub-folders first (explicit ones plus any folder a file points at), then files. */
const inFolder = computed<Item[]>(() => {
  if (q.value) return files.value.filter((f) => f.type !== 'folder')
  const here = files.value.filter((f) => f.type !== 'folder' && norm(f.folder) === folder.value)
  if (folder.value) return here
  const named = new Map<string, Item>()
  for (const f of files.value) if (f.type === 'folder') named.set(f.name, f)
  for (const f of files.value) {
    const fo = norm(f.folder)
    if (f.type !== 'folder' && fo && !named.has(fo)) named.set(fo, { id: 'dir:' + fo, name: fo, type: 'folder', size: '—', modified: f.modified, source: '', folder: '' })
  }
  for (const [name, d] of named) d.source = `${files.value.filter((f) => f.type !== 'folder' && norm(f.folder) === name).length} items`
  return [...named.values(), ...here]
})
const totalBytes = computed(() =>
  files.value.reduce((s, f) => {
    const m = /^([\d.]+)\s*(B|KB|MB|GB)$/.exec(f.size)
    return s + (m ? parseFloat(m[1]) * { B: 1, KB: 1e3, MB: 1e6, GB: 1e9 }[m[2] as 'B'] : 0)
  }, 0),
)
const usedLabel = computed(() => (totalBytes.value >= 1e9 ? (totalBytes.value / 1e9).toFixed(1) + ' GB' : totalBytes.value >= 1e6 ? (totalBytes.value / 1e6).toFixed(1) + ' MB' : Math.ceil(totalBytes.value / 1e3) + ' KB'))

const filtered = computed(() =>
  inFolder.value.filter((f) => {
    if (q.value && !f.name.toLowerCase().includes(q.value.toLowerCase())) return false
    if (typeFilter.value === 'docs') return ['pdf', 'docx', 'pptx', 'md', 'txt'].includes(f.type)
    if (typeFilter.value === 'data') return ['xlsx', 'csv', 'json'].includes(f.type)
    if (typeFilter.value === 'generated') return f.source.startsWith('Task')
    return true
  }),
)
const typeLabel: Record<string, string> = { folder: 'Folder', pdf: 'PDF', docx: 'Word', pptx: 'Slides', html: 'Web page', xlsx: 'Spreadsheet', png: 'Image', md: 'Markdown', py: 'Python', csv: 'CSV', json: 'JSON' }

function select(id: string, type: string) {
  if (type === 'folder') {
    const f = files.value.find((x) => x.id === id)
    folder.value = f?.name ?? ''
    q.value = ''
    router.replace({ query: folder.value ? { folder: folder.value } : {} })
    return
  }
  selectedId.value = id
  router.replace({ query: { ...(folder.value ? { folder: folder.value } : {}), f: id } })
}
async function uploadFiles(list: FileList | File[] | null | undefined) {
  const arr = Array.from(list ?? [])
  if (!arr.length) return
  if (!backend.online) return ui.toast('Uploads need the backend — this is the offline demo', 'info')
  uploading.value += arr.length
  let ok = 0
  for (const f of arr) {
    try {
      const item = await upload(f)
      ok++
      if (arr.length === 1) selectedId.value = item.id
    } catch (e) {
      ui.toast(`${f.name}: ${e instanceof Error ? e.message : e}`, 'error')
    } finally {
      uploading.value--
    }
  }
  if (ok) {
    ui.toast(`${ok} file${ok > 1 ? 's' : ''} uploaded`, 'success')
    await reload()
  }
}
function onDrop(e: DragEvent) {
  uploadFiles(e.dataTransfer?.files)
}
function onPick(e: Event) {
  const input = e.target as HTMLInputElement
  uploadFiles(input.files).finally(() => (input.value = ''))
}
async function toggleStar(f: Item) {
  f.starred = !f.starred
  if (live.value && f.stored !== undefined) await api.patch(`/files/${encodeURI(f.id)}`, { starred: f.starred }).catch(() => {})
}
async function remove(f: Item) {
  if (!live.value) return ui.toast('Deleting needs the backend', 'info')
  if (!confirm(`Delete ${f.name}?${f.id.startsWith('upload:') ? ' The uploaded file is removed from disk.' : ' It is removed from Files (task outputs stay in the task).'}`)) return
  await api.del(`/files/${encodeURI(f.id)}`)
  if (selectedId.value === f.id) selectedId.value = null
  files.value = files.value.filter((x) => x.id !== f.id)
  ui.toast('Deleted', 'success')
}
function askAbout(f: Item) {
  router.push({ path: '/chat', query: { ask: f.name, file: f.stored ? f.id : undefined } })
}
</script>

<template>
  <div class="files-page" @dragover.prevent @drop.prevent="onDrop">
    <section class="f-main">
      <header class="f-head">
        <nav class="crumbs" aria-label="Breadcrumb">
          <button class="crumb" :class="folder ? 'muted' : ''" @click="select('', 'folder')">Files</button>
          <template v-if="folder"><ChevronRight /><span>{{ folder }}</span></template>
          <span v-if="!live" class="pill">Demo</span>
        </nav>
        <span class="spacer" />
        <span class="faint usage hide-sm"><HardDrive />{{ live ? `${usedLabel} · ${files.length} files` : '4.2 GB of 20 GB' }}</span>
        <input ref="fileInput" type="file" multiple hidden @change="onPick" />
        <button class="btn btn-primary btn-sm" :disabled="uploading > 0" @click="fileInput?.click()"><LoaderCircle v-if="uploading" class="spin" /><Upload v-else />{{ uploading ? `Uploading ${uploading}…` : 'Upload' }}</button>
      </header>
      <div class="f-tools">
        <div class="input-wrap search"><Search /><input v-model="q" class="input" placeholder="Search files" /></div>
        <button v-for="t in [{ id: 'all', l: 'All' }, { id: 'docs', l: 'Documents' }, { id: 'data', l: 'Data' }, { id: 'generated', l: 'Generated by Nexora' }]" :key="t.id" class="chip" :class="{ active: typeFilter === t.id }" @click="typeFilter = t.id">{{ t.l }}</button>
        <span class="spacer" />
        <div class="seg-mini">
          <button :class="{ on: view === 'list' }" aria-label="List view" @click="view = 'list'"><List /></button>
          <button :class="{ on: view === 'grid' }" aria-label="Grid view" @click="view = 'grid'"><LayoutGrid /></button>
        </div>
      </div>

      <div class="f-scroll">
        <NxEmpty v-if="!filtered.length && (q || typeFilter !== 'all')" :icon="Search" title="No files match" body="Try a different search or filter." />
        <NxEmpty v-else-if="!filtered.length" :icon="Upload" title="Nothing here yet" body="Upload documents, spreadsheets or images, or run a task. Its outputs show up here automatically." />
        <table v-else-if="view === 'list'" class="table">
          <thead><tr><th>Name</th><th class="hide-sm">Type</th><th>Size</th><th class="hide-md">Modified</th><th class="hide-md">Source</th><th style="width: 40px" /></tr></thead>
          <tbody>
            <tr v-for="f in filtered" :key="f.id" :class="{ selected: f.id === selectedId }" tabindex="0" @click="select(f.id, f.type)" @keydown.enter="select(f.id, f.type)">
              <td><span class="row"><FileIcon :type="f.type" /><span class="truncate fname">{{ f.name }}</span><Star v-if="f.starred" class="star" /><span v-if="q && norm(f.folder)" class="faint">· {{ norm(f.folder) }}</span></span></td>
              <td class="muted hide-sm">{{ typeLabel[f.type] }}</td>
              <td class="muted tabular">{{ f.size }}</td>
              <td class="muted hide-md">{{ f.modified }}</td>
              <td class="hide-md"><span v-if="f.source.startsWith('Task')" class="pill pill-accent"><Bot />{{ f.source }}</span><span v-else class="muted">{{ f.source }}</span></td>
              <td class="acts">
                <template v-if="f.type !== 'folder'">
                  <button class="icon-btn icon-btn-sm" :aria-label="f.starred ? 'Unstar' : 'Star'" @click.stop="toggleStar(f)"><Star :class="{ starred: f.starred }" /></button>
                  <button v-if="live" class="icon-btn icon-btn-sm" aria-label="Delete" @click.stop="remove(f)"><Trash2 /></button>
                </template>
              </td>
            </tr>
          </tbody>
        </table>
        <div v-else class="fgrid">
          <button v-for="f in filtered" :key="f.id" class="fcard" :class="{ selected: f.id === selectedId }" @click="select(f.id, f.type)">
            <div class="thumb"><FileIcon :type="f.type" :size="30" /></div>
            <div class="truncate fname">{{ f.name }}</div>
            <div class="faint meta">{{ f.type === 'folder' ? f.source : f.size + ' · ' + f.modified }}</div>
          </button>
        </div>
        <div class="drop faint"><Upload />Drop files anywhere to upload: PDF, Word, Excel/CSV, text, code, images (max 25 MB)</div>
      </div>
    </section>

    <aside v-if="selected" class="f-preview">
      <header class="p-head">
        <FileIcon :type="selected.type" :size="18" />
        <div class="grow">
          <div class="truncate" style="font-weight: 600">{{ selected.name }}</div>
          <div class="faint p-meta"><Clock />{{ selected.modified }} · {{ selected.size }}</div>
        </div>
        <template v-if="live && selected.stored">
          <a class="icon-btn" aria-label="Download" :href="fileUrl(selected.id, true)"><Download /></a>
          <a class="icon-btn" aria-label="Open in new tab" :href="fileUrl(selected.id)" target="_blank" rel="noopener"><ExternalLink /></a>
        </template>
        <template v-else>
          <button class="icon-btn" aria-label="Download" disabled title="Sample file (demo)"><Download /></button>
          <button class="icon-btn" aria-label="Open in new tab" disabled title="Sample file (demo)"><ExternalLink /></button>
        </template>
        <button class="icon-btn" aria-label="Close preview" @click="selectedId = null"><X /></button>
      </header>
      <div class="p-body"><LiveFilePreview v-if="live && selected.stored" :file-id="selected.id" /><FilePreview v-else :file="selected" /></div>
      <footer class="p-foot">
        <RouterLink v-if="selected.source.startsWith('Task ')" :to="`/tasks/${selected.source.slice(5)}`" class="btn btn-ghost"><Bot />Open task</RouterLink>
        <button class="btn btn-secondary" style="flex: 1" @click="askAbout(selected)"><MessageSquare />Ask Nexora about this file</button>
      </footer>
    </aside>
  </div>
</template>

<style scoped>
.crumb {
  font-weight: 500;
  color: inherit;
}
.crumb.muted:hover {
  color: var(--text);
}
.acts {
  white-space: nowrap;
  text-align: right;
}
.acts .icon-btn {
  opacity: 0;
}
tr:hover .acts .icon-btn,
tr:focus-within .acts .icon-btn,
.acts .icon-btn:has(.starred) {
  opacity: 1;
}
.starred {
  fill: var(--warning);
  color: var(--warning);
}
.spin {
  animation: spin 0.9s linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
.files-page {
  display: flex;
  height: 100%;
  min-height: 0;
}
.f-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.f-head {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 52px;
  padding: 0 16px 0 24px;
  border-bottom: 1px solid var(--border-subtle);
  flex: none;
}
.crumbs {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 500;
}
.crumbs svg {
  width: 13px;
  height: 13px;
  color: var(--text-faint);
}
.usage {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: var(--text-xs);
  margin-right: 6px;
}
.usage svg {
  width: 13px;
  height: 13px;
}
.f-tools {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 12px 24px;
  flex: none;
  overflow-x: auto;
}
.search {
  width: 220px;
  flex: none;
  margin-right: 4px;
}
.seg-mini {
  display: flex;
  padding: 2px;
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  flex: none;
}
.seg-mini button {
  display: grid;
  place-items: center;
  width: 28px;
  height: 24px;
  border-radius: var(--r-sm);
  color: var(--text-muted);
}
.seg-mini button.on {
  background: var(--bg-active);
  color: var(--text);
}
.seg-mini svg {
  width: 14px;
  height: 14px;
}
.f-scroll {
  flex: 1;
  overflow: auto;
  min-height: 0;
  padding: 0 12px;
}
.table tbody tr {
  cursor: pointer;
}
.fname {
  font-weight: 500;
  max-width: 320px;
}
.star {
  width: 13px;
  height: 13px;
  color: var(--warning);
  fill: currentColor;
}
.fgrid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 12px;
  padding: 4px 12px;
}
.fcard {
  text-align: left;
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  padding: 8px;
  background: var(--bg-elevated);
  transition: border-color var(--dur-fast);
}
.fcard:hover {
  border-color: var(--border-strong);
}
.fcard.selected {
  border-color: var(--accent);
}
.thumb {
  display: grid;
  place-items: center;
  height: 90px;
  border-radius: var(--r-md);
  background: var(--bg-raised);
  margin-bottom: 8px;
}
.meta {
  font-size: 11px;
}
.drop {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin: 18px 12px 24px;
  padding: 18px;
  border: 1px dashed var(--border-strong);
  border-radius: var(--r-lg);
  font-size: var(--text-xs);
}
.drop svg {
  width: 14px;
  height: 14px;
}
.f-preview {
  width: 480px;
  flex: none;
  display: flex;
  flex-direction: column;
  border-left: 1px solid var(--border);
  background: var(--bg-canvas);
}
.p-head {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 52px;
  padding: 0 8px 0 16px;
  border-bottom: 1px solid var(--border-subtle);
  flex: none;
}
.p-meta {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
}
.p-meta svg {
  width: 11px;
  height: 11px;
}
.p-body {
  flex: 1;
  min-height: 0;
}
.p-foot {
  display: flex;
  padding: 10px 12px;
  border-top: 1px solid var(--border-subtle);
}
@media (max-width: 1279px) {
  .f-preview {
    width: 420px;
  }
  .hide-md {
    display: none;
  }
}
@media (max-width: 1099px) {
  .f-preview {
    position: fixed;
    right: 0;
    top: 0;
    bottom: 0;
    z-index: var(--z-overlay);
    box-shadow: var(--shadow-lg);
    width: min(480px, 100vw);
  }
}
@media (max-width: 640px) {
  .hide-sm {
    display: none;
  }
  .f-head,
  .f-tools {
    padding-left: 16px;
    padding-right: 12px;
  }
  .search {
    width: 160px;
  }
}
</style>
