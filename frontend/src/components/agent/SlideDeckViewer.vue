<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ChevronLeft, ChevronRight, StickyNote, Image as ImageIcon } from 'lucide-vue-next'

/** Structured deck from the backend (`office.read_slides`): rendered natively, no Office needed. */
export interface SlideChart { type: 'column' | 'bar' | 'line' | 'area' | 'pie' | 'doughnut'; labels: string[]; series: { name: string; values: number[] }[] }
export interface Slide {
  title: string; subtitle: string; bullets: string[]; text: string[]; bg?: string
  left?: string[]; right?: string[]; leftTitle?: string; rightTitle?: string
  quote?: string; author?: string; caption?: string
  stats?: { value: string; label: string }[]
  table?: string[][]; chart?: SlideChart; picture?: string | boolean; notes?: string
}
const props = defineProps<{ slides: Slide[]; dark?: boolean }>()
const i = ref(0)
const showNotes = ref(false)
watch(() => props.slides, () => (i.value = 0))
const s = computed(() => props.slides[i.value])
const PALETTE = ['#6e7bff', '#3ce0c8', '#f5b544', '#f2555a', '#3ccb7f', '#b58cff']
function go(d: number) {
  i.value = Math.min(props.slides.length - 1, Math.max(0, i.value + d))
}
function onKey(e: KeyboardEvent) {
  if (e.key === 'ArrowRight' || e.key === 'PageDown') go(1)
  else if (e.key === 'ArrowLeft' || e.key === 'PageUp') go(-1)
}
const isDark = (sl: Slide) => {
  const hex = sl.bg?.replace('#', '')
  if (!hex || hex.length !== 6) return !!props.dark
  return [0, 2, 4].reduce((a, k) => a + parseInt(hex.slice(k, k + 2), 16), 0) < 384
}
const layout = (sl: Slide) => (sl.chart ? 'chart' : sl.table ? 'table' : sl.quote ? 'quote' : sl.stats?.length ? 'stats' : sl.left || sl.right ? 'two' : !sl.bullets.length && !sl.text.length && sl.subtitle ? 'title' : 'content')

/* ---- tiny SVG chart ---- */
const W = 520
const H = 250
function bars(c: SlideChart) {
  const max = Math.max(1, ...c.series.flatMap((x) => x.values))
  const n = c.labels.length || 1
  const group = (W - 40) / n
  const bw = Math.max(4, (group * 0.7) / Math.max(1, c.series.length))
  return c.series.flatMap((ser, si) =>
    ser.values.map((v, vi) => {
      const h = (v / max) * (H - 40)
      return { x: 30 + vi * group + group * 0.15 + si * bw, y: H - 20 - h, w: bw - 2, h, color: PALETTE[si % PALETTE.length], v }
    }),
  )
}
function lines(c: SlideChart) {
  const max = Math.max(1, ...c.series.flatMap((x) => x.values))
  const n = Math.max(1, c.labels.length - 1)
  return c.series.map((ser, si) => ({
    color: PALETTE[si % PALETTE.length],
    points: ser.values.map((v, vi) => `${30 + (vi / n) * (W - 50)},${H - 20 - (v / max) * (H - 40)}`).join(' '),
  }))
}
function pie(c: SlideChart) {
  const vals = c.series[0]?.values ?? []
  const total = vals.reduce((a, b) => a + b, 0) || 1
  let a0 = -Math.PI / 2
  const r = 95
  const cx = W / 2 - 80
  const cy = H / 2
  return vals.map((v, k) => {
    const a1 = a0 + (v / total) * Math.PI * 2
    const large = a1 - a0 > Math.PI ? 1 : 0
    const d = `M${cx},${cy} L${cx + r * Math.cos(a0)},${cy + r * Math.sin(a0)} A${r},${r} 0 ${large} 1 ${cx + r * Math.cos(a1)},${cy + r * Math.sin(a1)} Z`
    a0 = a1
    return { d, color: PALETTE[k % PALETTE.length], label: c.labels[k] ?? '', pct: Math.round((v / total) * 100) }
  })
}
const labelX = (c: SlideChart, k: number) => 30 + (k + 0.5) * ((W - 40) / Math.max(1, c.labels.length))
</script>

<template>
  <div class="deck" tabindex="0" @keydown="onKey">
    <div class="stage">
      <div v-if="s" class="slide" :class="[layout(s), { dark: isDark(s) }]" :style="s.bg ? { background: s.bg } : undefined">
        <template v-if="layout(s) === 'title'">
          <h1>{{ s.title }}</h1>
          <p class="sub">{{ s.subtitle }}</p>
        </template>
        <template v-else-if="layout(s) === 'quote'">
          <blockquote>“{{ s.quote }}”</blockquote>
          <p v-if="s.author" class="sub">— {{ s.author }}</p>
        </template>
        <template v-else>
          <h2 v-if="s.title">{{ s.title }}</h2>
          <p v-if="s.subtitle" class="sub">{{ s.subtitle }}</p>
          <div v-if="layout(s) === 'two'" class="two">
            <div><h3 v-if="s.leftTitle">{{ s.leftTitle }}</h3><ul><li v-for="b in s.left" :key="b">{{ b }}</li></ul></div>
            <div><h3 v-if="s.rightTitle">{{ s.rightTitle }}</h3><ul><li v-for="b in s.right" :key="b">{{ b }}</li></ul></div>
          </div>
          <div v-else-if="layout(s) === 'stats'" class="stats">
            <div v-for="st in s.stats" :key="st.value + st.label" class="stat"><b>{{ st.value }}</b><span>{{ st.label }}</span></div>
          </div>
          <div v-else-if="layout(s) === 'table'" class="tbl">
            <table>
              <tr v-for="(r, ri) in s.table" :key="ri" :class="{ h: ri === 0 }"><td v-for="(c, ci) in r" :key="ci">{{ c }}</td></tr>
            </table>
          </div>
          <div v-else-if="layout(s) === 'chart' && s.chart" class="chart">
            <svg :viewBox="`0 0 ${W} ${H}`" role="img" :aria-label="`${s.chart.type} chart`">
              <template v-if="s.chart.type === 'pie' || s.chart.type === 'doughnut'">
                <path v-for="(p, k) in pie(s.chart)" :key="k" :d="p.d" :fill="p.color" stroke="rgba(0,0,0,.15)" />
                <circle v-if="s.chart.type === 'doughnut'" :cx="W / 2 - 80" :cy="H / 2" r="50" :fill="s.bg ?? (isDark(s) ? '#14161c' : '#fff')" />
                <g v-for="(p, k) in pie(s.chart)" :key="`l${k}`" :transform="`translate(${W / 2 + 40}, ${40 + k * 22})`">
                  <rect width="10" height="10" :fill="p.color" rx="2" /><text x="16" y="9" class="lbl">{{ p.label }} · {{ p.pct }}%</text>
                </g>
              </template>
              <template v-else>
                <line x1="30" :y1="H - 20" :x2="W - 10" :y2="H - 20" class="axis" />
                <template v-if="s.chart.type === 'line' || s.chart.type === 'area'">
                  <polyline v-for="(l, k) in lines(s.chart)" :key="k" :points="l.points" fill="none" :stroke="l.color" stroke-width="3" stroke-linejoin="round" />
                </template>
                <template v-else>
                  <rect v-for="(b, k) in bars(s.chart)" :key="k" :x="b.x" :y="b.y" :width="b.w" :height="b.h" :fill="b.color" rx="2" />
                </template>
                <text v-for="(lab, k) in s.chart.labels" :key="`x${k}`" :x="labelX(s.chart, k)" :y="H - 5" text-anchor="middle" class="lbl">{{ lab.length > 12 ? lab.slice(0, 11) + '…' : lab }}</text>
              </template>
            </svg>
            <div v-if="s.chart.series.length > 1" class="legend"><span v-for="(ser, k) in s.chart.series" :key="ser.name"><i :style="{ background: PALETTE[k % PALETTE.length] }" />{{ ser.name }}</span></div>
          </div>
          <template v-else>
            <ul v-if="s.bullets.length"><li v-for="b in s.bullets" :key="b">{{ b }}</li></ul>
            <p v-for="t in s.text" :key="t" class="txt">{{ t }}</p>
          </template>
          <div v-if="s.picture" class="pic"><ImageIcon />{{ typeof s.picture === 'string' ? s.picture : 'Image' }}</div>
          <p v-if="s.caption" class="cap">{{ s.caption }}</p>
        </template>
        <span class="num">{{ i + 1 }}</span>
      </div>
    </div>
    <div class="ctrl">
      <button class="icon-btn icon-btn-sm" :disabled="i === 0" aria-label="Previous slide" @click="go(-1)"><ChevronLeft /></button>
      <span class="tabular faint">{{ i + 1 }} / {{ slides.length }}</span>
      <button class="icon-btn icon-btn-sm" :disabled="i >= slides.length - 1" aria-label="Next slide" @click="go(1)"><ChevronRight /></button>
      <span class="spacer" />
      <button v-if="s?.notes" class="btn btn-ghost btn-sm" :class="{ on: showNotes }" @click="showNotes = !showNotes"><StickyNote />Notes</button>
    </div>
    <div v-if="showNotes && s?.notes" class="notes">{{ s.notes }}</div>
    <div class="thumbs">
      <button v-for="(sl, k) in slides" :key="k" class="thumb" :class="{ on: k === i, dark: isDark(sl) }" :style="sl.bg ? { background: sl.bg } : undefined" :aria-label="`Slide ${k + 1}`" @click="i = k">
        <span class="tt">{{ sl.title || sl.quote || `Slide ${k + 1}` }}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.deck {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  height: 100%;
  min-height: 0;
  outline: none;
  overflow: auto;
}
.stage {
  container-type: inline-size;
}
.slide {
  position: relative;
  aspect-ratio: 16 / 9;
  width: 100%;
  background: #fff;
  color: #1b1d24;
  border-radius: 8px;
  border: 1px solid var(--border);
  padding: 5cqw 6cqw;
  display: flex;
  flex-direction: column;
  gap: 1.6cqw;
  overflow: hidden;
  font-size: 2.1cqw;
  box-shadow: var(--shadow-md, 0 4px 18px rgba(0, 0, 0, 0.18));
}
.slide.dark {
  color: #f2f3f7;
}
.slide h1 {
  font-size: 5.2cqw;
  line-height: 1.1;
  margin: auto 0 0;
  font-weight: 700;
}
.slide h2 {
  font-size: 3.6cqw;
  margin: 0;
  font-weight: 700;
  line-height: 1.15;
}
.slide h3 {
  font-size: 2.3cqw;
  margin: 0 0 0.8cqw;
  color: #6e7bff;
}
.slide.title .sub {
  margin: 0 0 auto;
  font-size: 2.6cqw;
}
.sub {
  margin: 0;
  opacity: 0.7;
}
ul {
  margin: 0;
  padding-left: 1.2em;
  display: flex;
  flex-direction: column;
  gap: 0.9cqw;
}
li::marker {
  color: #6e7bff;
}
.txt {
  margin: 0;
  opacity: 0.85;
}
.two {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 4cqw;
}
.stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(20cqw, 1fr));
  gap: 3cqw;
  margin: auto 0;
}
.stat {
  display: flex;
  flex-direction: column;
  gap: 0.6cqw;
}
.stat b {
  font-size: 5.6cqw;
  color: #6e7bff;
  line-height: 1;
}
.stat span {
  opacity: 0.75;
}
.slide.quote {
  justify-content: center;
}
blockquote {
  margin: 0;
  font-size: 3.8cqw;
  font-weight: 600;
  line-height: 1.25;
  border-left: 0.6cqw solid #3ce0c8;
  padding-left: 3cqw;
}
.tbl {
  overflow: hidden;
}
.tbl table {
  width: 100%;
  border-collapse: collapse;
  font-size: 1.8cqw;
}
.tbl td {
  padding: 0.7cqw 1cqw;
  border-bottom: 1px solid rgba(128, 128, 128, 0.25);
}
.tbl tr.h td {
  font-weight: 700;
  background: rgba(110, 123, 255, 0.14);
}
.chart {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.chart svg {
  flex: 1;
  min-height: 0;
  width: 100%;
}
.axis {
  stroke: currentColor;
  opacity: 0.3;
}
.lbl {
  font-size: 11px;
  fill: currentColor;
  opacity: 0.75;
}
.legend {
  display: flex;
  gap: 2cqw;
  justify-content: center;
  font-size: 1.6cqw;
}
.legend i {
  display: inline-block;
  width: 1.2cqw;
  height: 1.2cqw;
  border-radius: 2px;
  margin-right: 0.6cqw;
}
.pic {
  display: flex;
  align-items: center;
  gap: 1cqw;
  font-size: 1.6cqw;
  opacity: 0.6;
}
.pic svg {
  width: 2cqw;
  height: 2cqw;
}
.cap {
  margin: 0;
  font-size: 1.6cqw;
  opacity: 0.65;
}
.num {
  position: absolute;
  right: 2.4cqw;
  bottom: 1.8cqw;
  font-size: 1.5cqw;
  opacity: 0.45;
}
.ctrl {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
}
.btn.on {
  color: var(--accent-text);
  background: var(--accent-soft);
}
.notes {
  font-size: 12.5px;
  padding: 8px 10px;
  border-radius: var(--r-md);
  border: 1px solid var(--border-subtle);
  color: var(--text-secondary);
  white-space: pre-wrap;
}
.thumbs {
  display: flex;
  gap: 6px;
  overflow-x: auto;
  padding-bottom: 4px;
  flex: none;
}
.thumb {
  flex: none;
  width: 96px;
  aspect-ratio: 16 / 9;
  border-radius: 5px;
  border: 1px solid var(--border);
  background: #fff;
  color: #1b1d24;
  padding: 5px;
  text-align: left;
  overflow: hidden;
}
.thumb.dark {
  color: #f2f3f7;
}
.thumb.on {
  outline: 2px solid var(--accent);
  outline-offset: 1px;
}
.tt {
  font-size: 8.5px;
  font-weight: 600;
  line-height: 1.2;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>
