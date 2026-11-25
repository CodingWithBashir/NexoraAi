<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Telescope, Plus, Share2, Download, Copy, RotateCcw, CornerDownRight, Search, Globe, FileText, BookOpen, X, ExternalLink, CircleCheck, PanelRight, Clock } from 'lucide-vue-next'
import PromptComposer from '@/components/agent/PromptComposer.vue'
import MarkdownView from '@/components/agent/MarkdownView.vue'
import NxTabs from '@/components/ui/NxTabs.vue'
import NxProgress from '@/components/ui/NxProgress.vue'
import { citations, researchHistory, researchReport } from '@/data/mock'

const route = useRoute()
const router = useRouter()
const id = computed(() => route.params.id as string | undefined)
const item = computed(() => researchHistory.find((r) => r.id === id.value))
const tab = ref('report')
const hot = ref<number | null>(null)
const sourcesOpen = ref(window.innerWidth >= 1280)
const prompt = ref('')
const depth = ref('deep')

const steps = [
  { label: 'Understood question & planned 4 sub-queries', time: '0:02' },
  { label: 'Searched 4 queries · 38 results', time: '0:09' },
  { label: 'Read 12 sources in depth', time: '1:24' },
  { label: 'Cross-checked 9 claims across sources', time: '1:51' },
  { label: 'Wrote report with 14 citations', time: '2:18' },
]
const followUps = ['Which automakers are closest to mass production?', 'How do solid-state costs compare per kWh?', 'What are the main safety advantages?']

function start(p: { text: string }) {
  router.push('/research/r1')
  prompt.value = ''
  void p
}
function focusCite(n: number) {
  hot.value = n
  sourcesOpen.value = true
  document.getElementById(`src-${n}`)?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
}
</script>

<template>
  <!-- Start state -->
  <div v-if="!item" class="page">
    <div class="page-body">
      <div class="r-start">
        <div class="r-badge"><Telescope /></div>
        <h1>Research anything, with sources</h1>
        <p class="muted">Nexora searches, reads and cross-checks dozens of sources, then writes a cited report.</p>
        <div class="depth">
          <button class="chip" :class="{ active: depth === 'quick' }" @click="depth = 'quick'"><Search />Quick answer</button>
          <button class="chip" :class="{ active: depth === 'deep' }" @click="depth = 'deep'"><Telescope />Deep research</button>
          <button class="chip" :class="{ active: depth === 'academic' }" @click="depth = 'academic'"><BookOpen />Academic</button>
        </div>
        <PromptComposer v-model:text="prompt" size="lg" :show-agent="false" placeholder="What do you want to research?" @submit="start" />
        <div class="history">
          <div class="section-label" style="padding: 0 4px 8px">Recent research</div>
          <RouterLink v-for="r in researchHistory" :key="r.id" :to="`/research/${r.id}`" class="h-row">
            <Telescope class="hi" />
            <span class="grow truncate">{{ r.title }}</span>
            <span class="faint">{{ r.sources }} sources · {{ r.when }}</span>
          </RouterLink>
        </div>
      </div>
    </div>
  </div>

  <!-- Report state -->
  <div v-else class="r-layout">
    <section class="r-main">
      <header class="r-top">
        <RouterLink to="/research" class="btn btn-ghost btn-sm"><Plus />New research</RouterLink>
        <span class="spacer" />
        <span class="pill pill-success hide-sm"><CircleCheck />Completed in 2m 18s</span>
        <button class="icon-btn" aria-label="Share"><Share2 /></button>
        <button class="icon-btn" aria-label="Export"><Download /></button>
        <button class="icon-btn" :class="{ active: sourcesOpen }" aria-label="Toggle sources" @click="sourcesOpen = !sourcesOpen"><PanelRight /></button>
      </header>
      <div class="r-scroll">
        <div class="r-inner">
          <h1 class="q">{{ item.title }}</h1>

          <div class="src-row">
            <button v-for="c in citations.slice(0, 4)" :key="c.id" class="src-card" :class="{ hot: hot === c.id }" @mouseenter="hot = c.id" @mouseleave="hot = null" @click="focusCite(c.id)">
              <span class="src-title">{{ c.title }}</span>
              <span class="row src-dom"><span class="fav" :style="{ background: c.color }" /><span class="truncate">{{ c.domain }}</span><span class="faint">· {{ c.id }}</span></span>
            </button>
            <button class="src-card more" @click="(sourcesOpen = true), (tab = 'sources')">
              <span class="favs"><span v-for="c in citations.slice(4)" :key="c.id" class="fav" :style="{ background: c.color }" /></span>
              <span class="faint">+8 more</span>
            </button>
          </div>

          <NxTabs v-model="tab" :tabs="[{ id: 'report', label: 'Report' }, { id: 'sources', label: 'Sources', count: 12 }, { id: 'steps', label: 'Steps', count: steps.length }]" />

          <div v-if="tab === 'report'" class="report">
            <MarkdownView :source="researchReport" :hot-cite="hot" @cite="(n) => (hot = n)" @cite-click="focusCite" />
            <div class="r-actions">
              <button class="icon-btn icon-btn-sm" aria-label="Copy"><Copy /></button>
              <button class="icon-btn icon-btn-sm" aria-label="Regenerate"><RotateCcw /></button>
              <button class="btn btn-ghost btn-sm"><FileText />Export as DOCX</button>
            </div>
            <div class="follow">
              <h3>Follow-ups</h3>
              <button v-for="f in followUps" :key="f" class="fu" @click="prompt = f"><CornerDownRight />{{ f }}</button>
            </div>
          </div>

          <div v-else-if="tab === 'sources'" class="src-list">
            <a v-for="c in citations" :key="c.id" class="src-item" :href="c.url" target="_blank" rel="noopener" @mouseenter="hot = c.id" @mouseleave="hot = null">
              <span class="num">{{ c.id }}</span>
              <div class="grow">
                <div class="row src-dom"><span class="fav" :style="{ background: c.color }" />{{ c.domain }}</div>
                <div class="st">{{ c.title }}</div>
                <div class="muted sn">{{ c.snippet }}</div>
              </div>
              <ExternalLink class="ext" />
            </a>
          </div>

          <ol v-else class="steps">
            <li v-for="(s, i) in steps" :key="i"><CircleCheck class="ok" /><span class="grow">{{ s.label }}</span><span class="faint tabular"><Clock class="ck" />{{ s.time }}</span></li>
          </ol>
        </div>
      </div>
      <div class="r-compose">
        <PromptComposer v-model:text="prompt" :show-agent="false" placeholder="Ask a follow-up…" mode="research" />
      </div>
    </section>

    <aside v-if="sourcesOpen" class="sources">
      <header class="s-head"><span class="card-title">Sources</span><span class="faint">· 12</span><span class="spacer" /><button class="icon-btn icon-btn-sm" aria-label="Close" @click="sourcesOpen = false"><X /></button></header>
      <div class="s-list">
        <a v-for="c in citations" :id="`src-${c.id}`" :key="c.id" class="s-card" :class="{ hot: hot === c.id }" :href="c.url" target="_blank" rel="noopener" @mouseenter="hot = c.id" @mouseleave="hot = null">
          <div class="row src-dom"><span class="fav" :style="{ background: c.color }" />{{ c.domain }}<span class="spacer" /><span class="cite" :class="{ hot: hot === c.id }">{{ c.id }}</span></div>
          <div class="st truncate">{{ c.title }}</div>
          <div class="muted sn">{{ c.snippet }}</div>
          <div class="row rel"><span class="faint">Relevance</span><NxProgress :value="c.relevance * 100" :height="3" /></div>
        </a>
        <div class="faint s-more"><Globe />6 more sources were read but not cited</div>
      </div>
    </aside>
  </div>
</template>

<style scoped>
.r-start {
  max-width: 720px;
  margin: 0 auto;
  padding: 10vh 24px 40px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 12px;
}
.r-badge {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: var(--aqua-soft);
  color: var(--nx-aqua);
}
.r-badge svg {
  width: 22px;
  height: 22px;
}
.r-start h1 {
  font-size: var(--text-2xl);
  letter-spacing: -0.02em;
}
.depth {
  display: flex;
  gap: 6px;
  margin: 8px 0 4px;
  flex-wrap: wrap;
  justify-content: center;
}
.r-start :deep(.composer) {
  width: 100%;
  text-align: left;
}
.history {
  width: 100%;
  text-align: left;
  margin-top: 28px;
}
.h-row {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 38px;
  padding: 0 8px;
  border-radius: var(--r-md);
  border-bottom: 1px solid var(--border-subtle);
}
.h-row:hover {
  background: var(--bg-hover);
}
.hi {
  width: 14px;
  height: 14px;
  color: var(--text-muted);
}
.h-row .faint {
  font-size: var(--text-xs);
}
.r-layout {
  display: flex;
  height: 100%;
  min-height: 0;
}
.r-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.r-top {
  display: flex;
  align-items: center;
  gap: 6px;
  height: 48px;
  padding: 0 10px 0 14px;
  border-bottom: 1px solid var(--border-subtle);
  flex: none;
}
.r-scroll {
  flex: 1;
  overflow-y: auto;
  min-height: 0;
}
.r-inner {
  max-width: var(--chat-max);
  margin: 0 auto;
  padding: 28px 24px 32px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.q {
  font-size: 26px;
  letter-spacing: -0.025em;
  line-height: 1.25;
}
.src-row {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 8px;
}
.src-card {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 8px;
  height: 78px;
  padding: 10px;
  text-align: left;
  border-radius: var(--r-md);
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  transition: border-color var(--dur-fast), background var(--dur-fast);
}
.src-card:hover,
.src-card.hot {
  border-color: var(--accent);
  background: var(--accent-soft);
}
.src-title {
  font-size: var(--text-xs);
  line-height: 1.35;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.src-dom {
  flex-wrap: nowrap;
  min-width: 0;
  white-space: nowrap;
  gap: 6px !important;
  font-size: 11px;
  color: var(--text-muted);
}
.fav {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  flex: none;
  display: inline-block;
}
.src-card.more {
  justify-content: center;
  align-items: center;
}
.favs {
  display: flex;
}
.favs .fav {
  margin-left: -3px;
  box-shadow: 0 0 0 2px var(--bg-elevated);
}
.report :deep(.prose) {
  font-size: 15px;
}
.r-actions {
  display: flex;
  gap: 4px;
  margin-top: 14px;
  padding-top: 10px;
  border-top: 1px solid var(--border-subtle);
}
.follow {
  margin-top: 22px;
}
.follow h3 {
  font-size: var(--text-md);
  margin-bottom: 6px;
}
.fu {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  text-align: left;
  padding: 10px 4px;
  border-bottom: 1px solid var(--border-subtle);
  color: var(--text-secondary);
}
.fu:hover {
  color: var(--text);
}
.fu svg {
  width: 14px;
  height: 14px;
  color: var(--text-faint);
}
.src-list {
  display: flex;
  flex-direction: column;
}
.src-item {
  display: flex;
  gap: 12px;
  padding: 14px 4px;
  border-bottom: 1px solid var(--border-subtle);
}
.src-item:hover .st {
  color: var(--accent-text);
}
.num {
  font-size: var(--text-xs);
  color: var(--text-faint);
  width: 16px;
  padding-top: 2px;
}
.st {
  font-weight: 500;
  margin: 3px 0;
}
.sn {
  font-size: var(--text-xs);
  line-height: 1.5;
}
.ext {
  width: 14px;
  height: 14px;
  color: var(--text-faint);
}
.steps {
  list-style: none;
  padding: 0;
  margin: 0;
}
.steps li {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 40px;
  border-bottom: 1px solid var(--border-subtle);
}
.ok {
  width: 15px;
  height: 15px;
  color: var(--success);
}
.ck {
  width: 12px;
  height: 12px;
  display: inline;
  vertical-align: -2px;
  margin-right: 4px;
}
.r-compose {
  flex: none;
  max-width: calc(var(--chat-max) + 48px);
  width: 100%;
  margin: 0 auto;
  padding: 0 24px 14px;
}
.sources {
  width: 340px;
  flex: none;
  border-left: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  background: var(--bg-canvas);
}
.s-head {
  display: flex;
  align-items: center;
  gap: 6px;
  height: 48px;
  padding: 0 10px 0 16px;
  border-bottom: 1px solid var(--border-subtle);
}
.s-list {
  overflow-y: auto;
  padding: 10px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.s-card {
  display: block;
  padding: 10px 12px;
  border-radius: var(--r-md);
  border: 1px solid var(--border);
  background: var(--bg-elevated);
  transition: border-color var(--dur-fast), background var(--dur-fast);
}
.s-card.hot {
  border-color: var(--accent);
  background: var(--accent-soft);
}
.rel {
  margin-top: 8px;
  font-size: 11px;
}
.s-more {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: var(--text-xs);
  padding: 8px 4px;
}
.s-more svg {
  width: 13px;
  height: 13px;
}
@media (max-width: 1279px) {
  .sources {
    position: absolute;
    right: 0;
    top: 0;
    bottom: 0;
    z-index: 5;
    box-shadow: var(--shadow-lg);
  }
  .r-layout {
    position: relative;
  }
}
@media (max-width: 720px) {
  .src-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .src-card.more {
    display: none;
  }
  .r-inner {
    padding: 18px 16px;
  }
  .q {
    font-size: 21px;
  }
  .r-compose {
    padding: 0 10px 10px;
  }
  .hide-sm {
    display: none;
  }
}
</style>
