<script setup lang="ts">
import { computed, ref } from 'vue'
import { ZoomIn, ZoomOut, ChevronLeft, ChevronRight } from 'lucide-vue-next'
import type { FileItem } from '@/types'
import MarkdownView from './MarkdownView.vue'
import { highlight } from '@/composables/markdown'

const props = defineProps<{ file: FileItem }>()
const page = ref(1)
const zoom = ref(100)
const sheet = ref('Summary')

const sheetData: Record<string, string[][]> = {
  Summary: [
    ['Vendor', 'Plan', 'USD / mo', 'Seats', 'Annual −%'],
    ['Deskly', 'Starter', '19', '1', '20%'],
    ['Deskly', 'Team', '49', '1', '20%'],
    ['Deskly', 'Business', '99', '1', '15%'],
    ['Supportly', 'Basic', '25', '1', '10%'],
    ['Supportly', 'Growth', '55', '1', '10%'],
    ['HelpHub', 'Essential', '15', '1', '0%'],
    ['HelpHub', 'Pro', '39', '1', '17%'],
    ['Ticketo', 'Lite', '9', '1', '0%'],
    ['Ticketo', 'Plus', '29', '1', '12%'],
    ['Median', '', '=MEDIAN(C2:C10)', '', ''],
  ],
  'Raw data': [
    ['source_url', 'scraped_at', 'plans'],
    ['deskly.io/pricing', '14:02:48', '3'],
    ['supportly.com/plans', '14:03:12', '2'],
    ['helphub.app/pricing', '14:03:25', '2'],
    ['ticketo.io/pricing', '14:03:33', '2'],
  ],
}
const rows = computed(() => sheetData[sheet.value])
const cols = computed(() => 'ABCDEFG'.slice(0, rows.value[0].length).split(''))

const mdSample = `# Q3 summary

**Executive summary:** Revenue grew **18% QoQ** to $4.2M ARR, net retention reached 121%, and burn fell 9%.

## Highlights
- Enterprise pipeline up 34%
- Two new strategic partnerships
- Churn down to 1.8% monthly

## Risks
- Sales cycle lengthening to 94 days
- Hiring plan depends on Q4 close`

const pySample = `import json
import pandas as pd

def normalize(raw: dict) -> pd.DataFrame:
    rows = []
    for vendor, plans in raw.items():
        for p in plans:
            rows.append({"vendor": vendor, "plan": p["name"], "usd": float(p["price"])})
    return pd.DataFrame(rows)`
const jsonSample = `{
  "deskly": [
    { "name": "Starter", "price": 19 },
    { "name": "Team", "price": 49 },
    { "name": "Business", "price": 99 }
  ],
  "supportly": [
    { "name": "Basic", "price": 25 },
    { "name": "Growth", "price": 55 }
  ]
}`
const bars = [
  { v: 'Deskly', p: 49 },
  { v: 'Supportly', p: 55 },
  { v: 'HelpHub', p: 39 },
  { v: 'Ticketo', p: 29 },
  { v: 'Nexora', p: 45 },
]
</script>

<template>
  <div class="preview" :data-type="file.type">
    <!-- PDF -->
    <div v-if="file.type === 'pdf'" class="pdf">
      <div class="pv-bar">
        <button class="icon-btn icon-btn-sm" aria-label="Previous page" @click="page = Math.max(1, page - 1)"><ChevronLeft /></button>
        <span class="tabular">{{ page }} / 24</span>
        <button class="icon-btn icon-btn-sm" aria-label="Next page" @click="page = Math.min(24, page + 1)"><ChevronRight /></button>
        <span class="spacer" />
        <button class="icon-btn icon-btn-sm" aria-label="Zoom out" @click="zoom = Math.max(50, zoom - 10)"><ZoomOut /></button>
        <span class="tabular">{{ zoom }}%</span>
        <button class="icon-btn icon-btn-sm" aria-label="Zoom in" @click="zoom = Math.min(200, zoom + 10)"><ZoomIn /></button>
      </div>
      <div class="pdf-body">
        <div class="thumbs">
          <button v-for="n in 5" :key="n" class="thumb" :class="{ on: page === n }" @click="page = n"><span v-for="l in 6" :key="l" class="tl" /><small>{{ n }}</small></button>
        </div>
        <div class="pages">
          <div class="paper" :style="{ transform: `scale(${zoom / 100})` }">
            <div class="p-kicker">Nexora Inc. · Board meeting</div>
            <h2>Q3 2026 Board Update</h2>
            <div class="p-sub">Page {{ page }} — Financial overview</div>
            <div class="kpis">
              <div><b>$4.2M</b><span>ARR</span></div>
              <div><b>+18%</b><span>QoQ growth</span></div>
              <div><b>121%</b><span>Net retention</span></div>
            </div>
            <div v-for="l in 7" :key="l" class="line" :style="{ width: 60 + ((l * 37) % 40) + '%' }" />
            <div class="chart"><span v-for="(h, i) in [30, 42, 38, 55, 61, 70, 82]" :key="i" :style="{ height: h + '%' }" /></div>
            <div v-for="l in 4" :key="'b' + l" class="line" :style="{ width: 50 + ((l * 23) % 45) + '%' }" />
          </div>
        </div>
      </div>
    </div>

    <!-- DOCX -->
    <div v-else-if="file.type === 'docx'" class="docx">
      <div class="pv-bar"><span>Word document · 3 pages</span><span class="spacer" /><span class="tabular">{{ zoom }}%</span></div>
      <div class="pages">
        <div class="paper doc">
          <h2>Offsite Venue Shortlist</h2>
          <p class="p-sub">Prepared by Nexora · Task NX-144 · March 2027, 30 guests</p>
          <h3>Recommendation</h3>
          <p>Lakeside Pavilion offers the best balance of capacity, price and availability, with breakout rooms and on-site catering.</p>
          <table>
            <thead><tr><th>Venue</th><th>Capacity</th><th>Price (RWF)</th><th>March</th></tr></thead>
            <tbody>
              <tr><td>Lakeside Pavilion</td><td>35</td><td>4.1M</td><td>✓</td></tr>
              <tr><td>Hillcrest Retreat</td><td>40</td><td>4.8M</td><td>✓</td></tr>
              <tr><td>Garden Court</td><td>30</td><td>3.6M</td><td>—</td></tr>
            </tbody>
          </table>
          <h3>Next steps</h3>
          <p>Confirm dates with the team, request formal quotes, and place a refundable hold by Dec 15.</p>
        </div>
      </div>
    </div>

    <!-- Spreadsheet -->
    <div v-else-if="file.type === 'xlsx' || file.type === 'csv'" class="xlsx">
      <div class="formula"><span class="cell-ref mono">C11</span><span class="fx mono">fx</span><span class="mono">=MEDIAN(C2:C10)</span></div>
      <div class="grid-wrap">
        <table class="grid">
          <thead><tr><th class="corner" /><th v-for="c in cols" :key="c">{{ c }}</th></tr></thead>
          <tbody>
            <tr v-for="(r, i) in rows" :key="i" :class="{ head: i === 0 }">
              <th>{{ i + 1 }}</th>
              <td v-for="(c, j) in r" :key="j" :class="{ num: /^[\d=]/.test(c) && i > 0, sel: i === 10 && j === 2 }">{{ c === '=MEDIAN(C2:C10)' ? '29' : c }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="sheets">
        <button v-for="s in Object.keys(sheetData)" :key="s" :class="{ on: sheet === s }" @click="sheet = s">{{ s }}</button>
      </div>
    </div>

    <!-- Image -->
    <div v-else-if="file.type === 'png'" class="img">
      <svg viewBox="0 0 420 260" class="chart-svg" role="img" aria-label="Median price per vendor bar chart">
        <text x="20" y="28" class="ct">Median Team-tier price (USD / agent / month)</text>
        <g v-for="(b, i) in bars" :key="b.v">
          <rect :x="40 + i * 74" :y="230 - b.p * 3" width="44" :height="b.p * 3" rx="5" :class="{ us: b.v === 'Nexora' }" />
          <text :x="62 + i * 74" :y="222 - b.p * 3" text-anchor="middle" class="cv">${{ b.p }}</text>
          <text :x="62 + i * 74" y="248" text-anchor="middle" class="cl">{{ b.v }}</text>
        </g>
      </svg>
    </div>

    <!-- Markdown -->
    <div v-else-if="file.type === 'md'" class="md-prev"><MarkdownView :source="mdSample" /></div>

    <!-- Code -->
    <pre v-else class="code"><code v-html="highlight(file.type === 'json' ? jsonSample : pySample, file.type === 'json' ? 'js' : 'python')" /></pre>
  </div>
</template>

<style scoped>
.preview {
  height: 100%;
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--bg-inset);
}
.preview > div {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}
.pv-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  height: 36px;
  padding: 0 10px;
  border-bottom: 1px solid var(--border);
  background: var(--bg-raised);
  font-size: var(--text-xs);
  color: var(--text-muted);
  flex: none;
}
.pdf-body {
  flex: 1;
  display: flex;
  min-height: 0;
}
.thumbs {
  width: 70px;
  flex: none;
  overflow-y: auto;
  padding: 10px 8px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  border-right: 1px solid var(--border);
}
.thumb {
  position: relative;
  aspect-ratio: 0.72;
  background: #fff;
  border-radius: 3px;
  padding: 6px 5px;
  display: flex;
  flex-direction: column;
  gap: 3px;
  outline: 2px solid transparent;
  outline-offset: 2px;
}
.thumb.on {
  outline-color: var(--accent);
}
.thumb .tl {
  height: 2px;
  background: #d9dce2;
  border-radius: 1px;
}
.thumb small {
  position: absolute;
  bottom: -2px;
  right: 3px;
  font-size: 9px;
  color: #888;
}
.pages {
  flex: 1;
  overflow: auto;
  padding: 20px;
  display: flex;
  justify-content: center;
}
.paper {
  width: 100%;
  max-width: 440px;
  min-height: 560px;
  background: #fff;
  color: #1d2129;
  padding: 34px 32px;
  box-shadow: 0 4px 18px rgba(0, 0, 0, 0.25);
  border-radius: 2px;
  transform-origin: top center;
  font-size: 11px;
  line-height: 1.6;
}
.p-kicker {
  font-size: 9px;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: #5a67f2;
  font-weight: 700;
}
.paper h2 {
  font-size: 19px;
  margin: 6px 0 2px;
  color: #11141a;
}
.paper h3 {
  font-size: 13px;
  margin: 14px 0 4px;
  color: #11141a;
}
.p-sub {
  color: #6b7180;
  font-size: 10.5px;
  margin-bottom: 16px;
}
.kpis {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
  margin-bottom: 18px;
}
.kpis div {
  border: 1px solid #e6e8ec;
  border-radius: 6px;
  padding: 8px;
  display: flex;
  flex-direction: column;
}
.kpis b {
  font-size: 15px;
}
.kpis span {
  color: #6b7180;
  font-size: 9.5px;
}
.line {
  height: 6px;
  background: #eceef2;
  border-radius: 3px;
  margin-bottom: 8px;
}
.chart {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  height: 90px;
  margin: 14px 0 18px;
  padding: 8px;
  border: 1px solid #eceef2;
  border-radius: 6px;
}
.chart span {
  flex: 1;
  background: linear-gradient(180deg, #6e7bff, #3ce0c8);
  border-radius: 3px 3px 0 0;
}
.doc table {
  width: 100%;
  border-collapse: collapse;
  margin: 8px 0;
}
.doc th,
.doc td {
  border: 1px solid #e3e5ea;
  padding: 5px 8px;
  text-align: left;
}
.doc th {
  background: #f4f5f8;
}
.doc p {
  margin-bottom: 6px;
}
.formula {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 34px;
  padding: 0 10px;
  border-bottom: 1px solid var(--border);
  background: var(--bg-raised);
  font-size: 12px;
  flex: none;
}
.cell-ref {
  padding: 1px 8px;
  border: 1px solid var(--border);
  border-radius: 4px;
  background: var(--bg-inset);
}
.fx {
  color: var(--text-faint);
  font-style: italic;
}
.grid-wrap {
  flex: 1;
  overflow: auto;
  min-height: 0;
}
.grid {
  border-collapse: collapse;
  font-size: 12px;
  min-width: 100%;
}
.grid th,
.grid td {
  border: 1px solid var(--border-subtle);
  padding: 0 8px;
  height: 26px;
  white-space: nowrap;
}
.grid thead th {
  background: var(--bg-raised);
  color: var(--text-muted);
  font-weight: 500;
  position: sticky;
  top: 0;
  min-width: 80px;
}
.grid tbody th {
  background: var(--bg-raised);
  color: var(--text-faint);
  font-weight: 400;
  width: 36px;
  text-align: center;
  position: sticky;
  left: 0;
}
.grid .corner {
  min-width: 36px;
  width: 36px;
}
.grid tr.head td {
  font-weight: 600;
  background: var(--accent-soft);
}
.grid td.num {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.grid td.sel {
  outline: 2px solid var(--success);
  outline-offset: -2px;
}
.sheets {
  display: flex;
  gap: 2px;
  padding: 0 8px;
  border-top: 1px solid var(--border);
  background: var(--bg-raised);
  flex: none;
}
.sheets button {
  height: 30px;
  padding: 0 12px;
  font-size: 12px;
  color: var(--text-muted);
  border-top: 2px solid transparent;
}
.sheets button.on {
  color: var(--text);
  border-top-color: var(--success);
  background: var(--bg-inset);
}
.img {
  align-items: center;
  justify-content: center;
  padding: 24px;
}
.chart-svg {
  width: 100%;
  max-width: 440px;
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: var(--r-md);
}
.chart-svg rect {
  fill: var(--border-strong);
}
.chart-svg rect.us {
  fill: var(--accent);
}
.ct {
  fill: var(--text);
  font-size: 12px;
  font-weight: 600;
}
.cv {
  fill: var(--text-secondary);
  font-size: 11px;
}
.cl {
  fill: var(--text-muted);
  font-size: 10.5px;
}
.md-prev {
  overflow: auto;
  padding: 20px 22px;
  background: var(--bg-canvas);
}
.code {
  margin: 0;
  padding: 14px 16px;
  overflow: auto;
  font-size: 12.5px;
  line-height: 1.65;
  height: 100%;
}
.code :deep(.tk-k) { color: var(--code-keyword); }
.code :deep(.tk-s) { color: var(--code-string); }
.code :deep(.tk-c) { color: var(--code-comment); }
.code :deep(.tk-f) { color: var(--code-fn); }
.code :deep(.tk-n) { color: var(--code-number); }
</style>
