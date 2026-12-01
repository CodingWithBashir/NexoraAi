<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { LoaderCircle, FileWarning, Download, Eye, Code } from 'lucide-vue-next'
import MarkdownView from './MarkdownView.vue'
import SlideDeckViewer, { type Slide } from './SlideDeckViewer.vue'
import { highlight } from '@/composables/markdown'
import { api, fileUrl } from '@/api/client'

/** Preview of a stored file (upload, task output or project file) from GET /api/files/{id}/preview. */
interface Preview {
  kind: 'image' | 'pdf' | 'table' | 'markdown' | 'code' | 'text' | 'binary' | 'slides' | 'html'
  slides?: Slide[]
  dark?: boolean
  size: number
  text?: string
  lang?: string
  rows?: string[][]
  sheets?: string[]
  sheet?: string | null
  truncated?: boolean
  pages?: number
  error?: string
}
const props = defineProps<{ fileId: string }>()
const data = ref<Preview | null>(null)
const error = ref('')
const loading = ref(false)
const pdfMode = ref<'page' | 'text'>('page')
const htmlMode = ref<'page' | 'code'>('page')

watch(
  () => props.fileId,
  async (id) => {
    data.value = null
    error.value = ''
    loading.value = true
    try {
      data.value = await api.get<Preview>(`/files/${encodeURI(id)}/preview`, 20000)
    } catch (e) {
      error.value = e instanceof Error ? e.message : String(e)
    } finally {
      loading.value = false
    }
  },
  { immediate: true },
)
const src = computed(() => fileUrl(props.fileId))
const lang = computed(() => {
  const l = data.value?.lang ?? ''
  return l === 'py' ? 'python' : ['js', 'ts', 'mjs', 'vue', 'jsx', 'tsx'].includes(l) ? 'js' : l === 'sh' ? 'bash' : null
})
const cols = computed(() => {
  const n = Math.max(0, ...(data.value?.rows ?? []).map((r) => r.length))
  return Array.from({ length: Math.min(n, 26) }, (_, i) => String.fromCharCode(65 + i))
})
</script>

<template>
  <div class="lp">
    <div v-if="loading" class="lp-center"><LoaderCircle class="spin" /></div>
    <div v-else-if="error || !data" class="lp-center muted"><FileWarning />{{ error || 'No preview' }}</div>

    <div v-else-if="data.kind === 'image'" class="lp-image"><img :src="src" alt="" /></div>

    <div v-else-if="data.kind === 'pdf'" class="lp-pdf">
      <div class="lp-bar">
        <span class="faint">{{ data.pages ?? '?' }} page{{ data.pages === 1 ? '' : 's' }}</span>
        <span class="spacer" />
        <div class="seg-mini">
          <button :class="{ on: pdfMode === 'page' }" @click="pdfMode = 'page'">Pages</button>
          <button :class="{ on: pdfMode === 'text' }" @click="pdfMode = 'text'">Text</button>
        </div>
      </div>
      <iframe v-if="pdfMode === 'page'" :src="src" title="PDF preview" />
      <pre v-else class="lp-text">{{ data.text || data.error || 'No extractable text (scanned PDF?)' }}</pre>
    </div>

    <div v-else-if="data.kind === 'table'" class="lp-table">
      <div v-if="data.sheets?.length" class="lp-bar"><span class="faint">Sheet: {{ data.sheet }}</span><span v-if="data.sheets.length > 1" class="faint">· {{ data.sheets.length }} sheets</span></div>
      <div class="sheet">
        <table>
          <thead><tr><th /><th v-for="c in cols" :key="c">{{ c }}</th></tr></thead>
          <tbody>
            <tr v-for="(r, i) in data.rows" :key="i" :class="{ hdr: i === 0 }">
              <th>{{ i + 1 }}</th>
              <td v-for="(_c, j) in cols" :key="j" :class="{ num: /^-?[\d.,]+%?$/.test(r[j] ?? '') }">{{ r[j] ?? '' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="data.truncated" class="faint lp-note">Showing the first {{ data.rows?.length }} rows.</div>
    </div>

    <SlideDeckViewer v-else-if="data.kind === 'slides'" :slides="data.slides ?? []" :dark="data.dark" />

    <div v-else-if="data.kind === 'html'" class="lp-pdf">
      <div class="lp-bar">
        <span class="faint">Web page · scripts sandboxed</span>
        <span class="spacer" />
        <div class="seg-mini">
          <button :class="{ on: htmlMode === 'page' }" @click="htmlMode = 'page'"><Eye />Preview</button>
          <button :class="{ on: htmlMode === 'code' }" @click="htmlMode = 'code'"><Code />Code</button>
        </div>
      </div>
      <iframe v-if="htmlMode === 'page'" :srcdoc="data.text ?? ''" sandbox="allow-scripts" title="Web page preview" class="lp-html" />
      <pre v-else class="lp-code"><code><span v-for="(line, i) in (data.text ?? '').split('\n')" :key="i" class="ln"><span class="no">{{ i + 1 }}</span><span>{{ line || ' ' }}</span></span></code></pre>
    </div>

    <div v-else-if="data.kind === 'markdown'" class="lp-md"><MarkdownView :source="data.text ?? ''" /></div>

    <pre v-else-if="data.kind === 'code'" class="lp-code"><code><span v-for="(line, i) in (data.text ?? '').split('\n')" :key="i" class="ln"><span class="no">{{ i + 1 }}</span><span v-if="lang" v-html="highlight(line, lang) || ' '" /><span v-else>{{ line || ' ' }}</span></span></code></pre>

    <pre v-else-if="data.kind === 'text'" class="lp-text">{{ data.text }}</pre>

    <div v-else class="lp-center muted">
      <FileWarning />
      <span>No preview for this file type.</span>
      <a class="btn btn-secondary btn-sm" :href="fileUrl(fileId, true)"><Download />Download</a>
    </div>
  </div>
</template>

<style scoped>
.lp {
  height: 100%;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.lp-center {
  flex: 1;
  display: grid;
  place-content: center;
  justify-items: center;
  gap: 8px;
  padding: 24px;
  text-align: center;
  font-size: var(--text-sm);
}
.lp-center svg {
  width: 22px;
  height: 22px;
}
.spin {
  animation: spin 0.9s linear infinite;
  color: var(--accent);
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
.lp-image {
  padding: 16px;
  display: grid;
  place-items: center;
  background: var(--bg-inset);
  flex: 1;
}
.lp-image img {
  max-width: 100%;
  max-height: 100%;
  border-radius: var(--r-md);
  box-shadow: var(--shadow-md);
}
.lp-pdf,
.lp-table {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.lp-pdf iframe {
  flex: 1;
  border: 0;
  background: var(--bg-inset);
  min-height: 420px;
}
.lp-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  border-bottom: 1px solid var(--border-subtle);
  font-size: var(--text-xs);
  flex: none;
}
.seg-mini {
  display: flex;
  padding: 2px;
  border-radius: var(--r-sm);
  background: var(--bg-inset);
}
.seg-mini button {
  padding: 2px 8px;
  border-radius: var(--r-xs);
  font-size: var(--text-xs);
  color: var(--text-secondary);
}
.seg-mini button.on {
  background: var(--bg-raised);
  color: var(--text);
}
.seg-mini button svg {
  width: 12px;
  height: 12px;
  margin-right: 3px;
  vertical-align: -2px;
}
.lp-pdf iframe.lp-html {
  background: #fff;
}
.sheet {
  flex: 1;
  overflow: auto;
}
.sheet table {
  border-collapse: collapse;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}
.sheet th,
.sheet td {
  border: 1px solid var(--border-subtle);
  padding: 4px 8px;
  white-space: nowrap;
  max-width: 260px;
  overflow: hidden;
  text-overflow: ellipsis;
}
.sheet th {
  background: var(--bg-raised);
  color: var(--text-faint);
  font-weight: 500;
  position: sticky;
  top: 0;
}
.sheet tbody th {
  position: sticky;
  left: 0;
}
.sheet tr.hdr td {
  font-weight: 600;
  background: var(--bg-elevated);
}
.sheet td.num {
  text-align: right;
}
.lp-note {
  padding: 6px 14px;
  font-size: var(--text-xs);
}
.lp-md {
  padding: 16px 20px;
  overflow: auto;
}
.lp-text,
.lp-code {
  margin: 0;
  padding: 14px 16px;
  overflow: auto;
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  flex: 1;
}
.lp-code {
  white-space: normal;
  padding-left: 0;
}
.ln {
  display: flex;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.no {
  flex: none;
  width: 40px;
  padding-right: 12px;
  text-align: right;
  color: var(--text-faint);
  user-select: none;
}
</style>
