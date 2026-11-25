<script setup lang="ts">
/* An original, self-contained fake website used inside the sandboxed browser viewport.
   Never uses third-party screenshots. */
import { Check } from 'lucide-vue-next'
withDefaults(defineProps<{ site?: 'pricing' | 'article' | 'search'; highlight?: boolean; cursor?: boolean }>(), { site: 'pricing', highlight: true, cursor: true })
const plans = [
  { name: 'Starter', price: 19, feats: ['3 agents', 'Email support', 'Basic reports'] },
  { name: 'Team', price: 49, feats: ['15 agents', 'AI triage', 'SLA rules'], hot: true },
  { name: 'Business', price: 99, feats: ['Unlimited agents', 'SSO / SAML', 'Audit logs'] },
]
</script>

<template>
  <div class="web" :class="site">
    <template v-if="site === 'pricing'">
      <nav class="w-nav">
        <span class="w-logo"><i />Deskly</span>
        <span>Product</span><span class="on">Pricing</span><span>Customers</span><span>Docs</span>
        <span class="sp" />
        <span>Log in</span><span class="w-cta">Start free</span>
      </nav>
      <div class="w-hero">
        <h2>Simple pricing for every support team</h2>
        <p>Billed annually. Switch plans anytime.</p>
        <div class="w-toggle"><span class="on">Annual</span><span>Monthly</span></div>
      </div>
      <div class="w-plans">
        <div v-for="p in plans" :key="p.name" class="w-plan" :class="{ hot: p.hot }">
          <div v-if="p.hot" class="w-badge">Most popular</div>
          <div class="w-pname">{{ p.name }}</div>
          <div class="w-price" :class="{ hl: highlight && p.hot }">
            ${{ p.price }}<small>/agent/mo</small>
            <span v-if="highlight && p.hot" class="hl-label">extract · price</span>
          </div>
          <ul>
            <li v-for="f in p.feats" :key="f"><Check class="w-check" />{{ f }}</li>
          </ul>
          <div class="w-btn" :class="{ primary: p.hot }">Choose {{ p.name }}</div>
          <div v-if="cursor && p.hot" class="w-cursor" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="18" height="18"><path d="M4 2l16 9-7 2-3 7z" fill="#111" stroke="#fff" stroke-width="1.5" /></svg>
            <span>click</span>
          </div>
        </div>
      </div>
    </template>

    <template v-else-if="site === 'article'">
      <nav class="w-nav"><span class="w-logo alt"><i />TechDaily</span><span>EV</span><span>Energy</span><span>Science</span></nav>
      <article class="w-article">
        <div class="kicker">BATTERIES · 8 MIN READ</div>
        <h2>Solid-state cells promise faster charging. Can they be built at scale?</h2>
        <div class="byline">By Staff Writer · Nov 21, 2026</div>
        <div class="img" />
        <p class="hlp">Prototype cells reached 10–80% charge in under 12 minutes without lithium plating, researchers said.</p>
        <p>Manufacturers are racing to move from lab-scale pouches to automotive-grade packs, but stack pressure and dendrite control remain open problems…</p>
      </article>
    </template>

    <template v-else>
      <div class="w-search">
        <div class="sbar">helpdesk software pricing 2026</div>
        <div v-for="i in 4" :key="i" class="res">
          <div class="url">deskly.io › pricing</div>
          <div class="ttl">Pricing plans for support teams — result {{ i }}</div>
          <div class="snip">Compare Starter, Team and Business plans. Annual billing saves 20%…</div>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
/* Intentionally theme-independent: this is "someone else's website". */
.web {
  position: relative;
  background: #fff;
  color: #1a1d24;
  font-family: var(--font-sans);
  font-size: 12px;
  min-height: 100%;
  overflow: hidden;
}
.w-nav {
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 12px 22px;
  border-bottom: 1px solid #eceef2;
  color: #5b6170;
}
.w-nav .on {
  color: #1a1d24;
  font-weight: 600;
}
.w-logo {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 700;
  color: #1a1d24;
  margin-right: 8px;
}
.w-logo i {
  width: 14px;
  height: 14px;
  border-radius: 4px;
  background: #ff7a45;
  display: block;
}
.w-logo.alt i {
  background: #111;
  border-radius: 50%;
}
.sp {
  flex: 1;
}
.w-cta {
  background: #1a1d24;
  color: #fff;
  padding: 5px 10px;
  border-radius: 6px;
}
.w-hero {
  text-align: center;
  padding: 26px 20px 14px;
}
.w-hero h2 {
  font-size: 22px;
  letter-spacing: -0.02em;
}
.w-hero p {
  color: #6b7180;
  margin-top: 6px;
}
.w-toggle {
  display: inline-flex;
  margin-top: 12px;
  background: #f1f2f5;
  border-radius: 999px;
  padding: 3px;
}
.w-toggle span {
  padding: 4px 12px;
  border-radius: 999px;
  color: #6b7180;
}
.w-toggle .on {
  background: #fff;
  color: #1a1d24;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.08);
}
.w-plans {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  padding: 12px 22px 26px;
}
.w-plan {
  position: relative;
  border: 1px solid #e6e8ec;
  border-radius: 10px;
  padding: 14px;
}
.w-plan.hot {
  border-color: #ff7a45;
  box-shadow: 0 6px 20px rgba(255, 122, 69, 0.15);
}
.w-badge {
  position: absolute;
  top: -9px;
  left: 50%;
  transform: translateX(-50%);
  background: #ff7a45;
  color: #fff;
  font-size: 10px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
}
.w-pname {
  font-weight: 600;
}
.w-price {
  position: relative;
  font-size: 22px;
  font-weight: 700;
  margin: 6px 0 10px;
  display: inline-block;
}
.w-price small {
  font-size: 11px;
  color: #6b7180;
  font-weight: 400;
}
.w-price.hl {
  outline: 2px solid #6e7bff;
  outline-offset: 3px;
  border-radius: 3px;
  background: rgba(110, 123, 255, 0.08);
}
.hl-label {
  position: absolute;
  top: -22px;
  left: -5px;
  font-size: 10px;
  font-weight: 600;
  background: #6e7bff;
  color: #fff;
  padding: 1px 6px;
  border-radius: 4px;
  white-space: nowrap;
  font-family: var(--font-mono);
}
.w-plan ul {
  list-style: none;
  color: #4a505c;
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-bottom: 12px;
}
.w-btn {
  text-align: center;
  border: 1px solid #e0e2e7;
  border-radius: 6px;
  padding: 6px;
  font-weight: 500;
}
.w-btn.primary {
  background: #ff7a45;
  border-color: #ff7a45;
  color: #fff;
}
.w-plan li {
  display: flex;
  align-items: center;
}
.w-check {
  flex: none;
  width: 12px;
  height: 12px;
  margin-right: 6px;
  vertical-align: -1px;
  color: #16a34a;
}
.w-cursor {
  position: absolute;
  left: 58%;
  bottom: 2px;
  pointer-events: none;
  display: flex;
  align-items: flex-start;
  gap: 2px;
  animation: cursor-move 4s var(--ease) infinite alternate;
}
.w-cursor span {
  margin-top: 14px;
  font-size: 10px;
  background: #3ce0c8;
  color: #062b26;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 4px;
}
@keyframes cursor-move {
  from { transform: translate(-60px, -90px); }
  to { transform: translate(0, 0); }
}
.w-article {
  max-width: 560px;
  margin: 0 auto;
  padding: 26px 22px;
}
.kicker {
  font-size: 10px;
  letter-spacing: 0.08em;
  color: #c2410c;
  font-weight: 700;
}
.w-article h2 {
  font-size: 22px;
  letter-spacing: -0.02em;
  margin: 8px 0;
  font-family: Georgia, serif;
}
.byline {
  color: #6b7180;
}
.img {
  height: 120px;
  border-radius: 8px;
  margin: 14px 0;
  background: linear-gradient(135deg, #dfe7ff, #d5f7f1);
}
.w-article p {
  line-height: 1.65;
  color: #333a46;
  margin-top: 8px;
}
.hlp {
  background: rgba(110, 123, 255, 0.12);
  outline: 2px solid #6e7bff;
  border-radius: 3px;
}
.w-search {
  padding: 22px 26px;
}
.sbar {
  border: 1px solid #dfe1e6;
  border-radius: 999px;
  padding: 8px 16px;
  margin-bottom: 18px;
  max-width: 460px;
}
.res {
  margin-bottom: 16px;
  max-width: 520px;
}
.url {
  color: #3d6b3d;
  font-size: 11px;
}
.ttl {
  color: #1a44c2;
  font-size: 14px;
  margin: 2px 0;
}
.snip {
  color: #4a505c;
}
@media (max-width: 640px) {
  .w-plans {
    grid-template-columns: 1fr;
  }
  .w-nav span:not(.w-logo):not(.on) {
    display: none;
  }
}
</style>
