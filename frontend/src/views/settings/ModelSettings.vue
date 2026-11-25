<script setup lang="ts">
import { computed, ref } from 'vue'
import { Zap, Sparkles, Brain, Lock, Check, Plus, KeyRound } from 'lucide-vue-next'
import NxToggle from '@/components/ui/NxToggle.vue'
import { useSettings } from '@/stores/settings'
import { useUi } from '@/stores/ui'

const s = useSettings()
const ui = useUi()
const tierIcon = { fast: Zap, balanced: Sparkles, reasoning: Brain, local: Lock }
const tierLabel = { fast: 'Fast', balanced: 'Balanced', reasoning: 'Reasoning', local: 'Local' }
const configId = ref('nexora-pro')
const configModel = computed(() => s.models.find((m) => m.id === configId.value))
</script>

<template>
  <section class="setting-section">
    <h2>Model selection</h2>
    <p class="desc">Choose which models are available in the composer and which one is the default.</p>
    <div class="mgrid">
      <article v-for="m in s.models" :key="m.id" class="card mcard" :class="{ def: s.defaultModel === m.id, sel: configId === m.id, off: !m.enabled }" @click="configId = m.id">
        <div class="row">
          <span class="mi" :class="m.tier"><component :is="tierIcon[m.tier]" /></span>
          <div class="grow">
            <div class="row" style="gap: 6px"><strong style="font-weight: 600">{{ m.name }}</strong><span v-if="s.defaultModel === m.id" class="pill pill-accent" style="height: 18px; font-size: 10.5px">Default</span></div>
            <div class="faint" style="font-size: 11.5px">{{ m.provider }} · {{ tierLabel[m.tier] }}</div>
          </div>
          <NxToggle v-model="m.enabled" size="sm" :label="`Enable ${m.name}`" @click.stop />
        </div>
        <p class="muted md">{{ m.description }}</p>
        <div class="specs">
          <div><span class="faint">Context</span><b>{{ m.context }}</b></div>
          <div><span class="faint">Speed</span><span class="bars"><i v-for="n in 5" :key="n" :class="{ on: n <= m.speed }" /></span></div>
          <div><span class="faint">Quality</span><span class="bars"><i v-for="n in 5" :key="n" :class="{ on: n <= m.quality }" /></span></div>
          <div><span class="faint">Cost</span><b>{{ m.cost }}</b></div>
        </div>
        <div class="row caps">
          <span v-for="c in m.capabilities" :key="c" class="tag">{{ c }}</span>
          <span class="spacer" />
          <button v-if="s.defaultModel !== m.id" class="btn btn-ghost btn-sm" :disabled="!m.enabled" @click.stop="(s.defaultModel = m.id), ui.toast(`${m.name} is now the default`, 'success')"><Check />Make default</button>
        </div>
      </article>
      <button class="mcard add"><Plus />Add provider or local model</button>
    </div>
  </section>

  <section v-if="configModel" class="setting-section">
    <h2>Configuration · {{ configModel.name }}</h2>
    <p class="desc">Sampling and behaviour for this model. Applies to chat and agent tasks.</p>
    <div class="setting-group">
      <div class="setting-row">
        <div class="meta"><div class="title">Temperature</div><div class="help">Lower is more focused and deterministic.</div></div>
        <div class="control slider"><input v-model.number="s.modelConfig.temperature" type="range" min="0" max="1" step="0.05" aria-label="Temperature" /><span class="tabular val">{{ s.modelConfig.temperature.toFixed(2) }}</span></div>
      </div>
      <div class="setting-row">
        <div class="meta"><div class="title">Top P</div></div>
        <div class="control slider"><input v-model.number="s.modelConfig.topP" type="range" min="0" max="1" step="0.05" aria-label="Top P" /><span class="tabular val">{{ s.modelConfig.topP.toFixed(2) }}</span></div>
      </div>
      <div class="setting-row">
        <div class="meta"><div class="title">Max output tokens</div></div>
        <div class="control"><select v-model.number="s.modelConfig.maxTokens" class="select"><option :value="4096">4,096</option><option :value="8192">8,192</option><option :value="16384">16,384</option><option :value="32768">32,768</option></select></div>
      </div>
      <div class="setting-row">
        <div class="meta"><div class="title">Reasoning effort</div><div class="help">Higher effort thinks longer before acting.</div></div>
        <div class="control seg">
          <button v-for="r in ['low', 'medium', 'high']" :key="r" :class="{ on: s.modelConfig.reasoning === r }" @click="s.modelConfig.reasoning = r">{{ r }}</button>
        </div>
      </div>
      <div class="setting-row"><div class="meta"><div class="title">Stream responses</div></div><div class="control"><NxToggle v-model="s.modelConfig.streaming" label="Stream responses" /></div></div>
      <div class="setting-row col-row">
        <div class="meta"><div class="title">System prompt</div><div class="help">Prepended to every conversation and task.</div></div>
        <textarea v-model="s.modelConfig.systemPrompt" class="textarea" rows="3" />
      </div>
    </div>
  </section>

  <section class="setting-section">
    <h2>API keys</h2>
    <p class="desc">Bring your own keys. Keys are encrypted at rest and never shown to the agent.</p>
    <div class="setting-group">
      <div class="setting-row"><KeyRound class="kk" /><div class="meta"><div class="title">Nexora Cloud</div><div class="help mono">nx_live_••••••••3f9a</div></div><div class="control"><span class="pill pill-success">Connected</span></div></div>
      <div class="setting-row"><KeyRound class="kk" /><div class="meta"><div class="title">Ollama (local)</div><div class="help mono">http://localhost:11434</div></div><div class="control"><button class="btn btn-secondary btn-sm">Connect</button></div></div>
    </div>
  </section>
</template>

<style scoped>
.mgrid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 12px;
}
.mcard {
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  cursor: pointer;
  transition: border-color var(--dur-fast), box-shadow var(--dur-fast);
}
.mcard:hover {
  border-color: var(--border-strong);
}
.mcard.sel {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}
.mcard.off {
  opacity: 0.6;
}
.mi {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: var(--accent-soft);
  color: var(--accent-text);
}
.mi.fast { background: var(--warning-soft); color: var(--warning); }
.mi.reasoning { background: var(--aqua-soft); color: var(--nx-aqua); }
.mi.local { background: var(--bg-raised); color: var(--text-secondary); }
.mi svg {
  width: 15px;
  height: 15px;
}
.md {
  font-size: 12.5px;
}
.specs {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
  padding: 8px 0;
  border-top: 1px solid var(--border-subtle);
  border-bottom: 1px solid var(--border-subtle);
}
.specs > div {
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-size: 11.5px;
}
.specs b {
  font-weight: 600;
}
.bars {
  display: flex;
  gap: 2px;
  margin-top: 3px;
}
.bars i {
  width: 8px;
  height: 6px;
  border-radius: 1px;
  background: var(--bg-active);
}
.bars i.on {
  background: var(--accent);
}
.caps {
  gap: 4px !important;
  min-height: 26px;
}
.mcard.add {
  align-items: center;
  justify-content: center;
  flex-direction: row;
  border: 1px dashed var(--border-strong);
  border-radius: var(--r-lg);
  color: var(--text-secondary);
  min-height: 120px;
}
.mcard.add svg {
  width: 16px;
  height: 16px;
}
.slider input {
  width: 180px;
  accent-color: var(--accent);
}
.val {
  width: 36px;
  text-align: right;
  font-size: 12px;
}
.seg {
  display: flex;
  padding: 2px !important;
  gap: 2px !important;
  border: 1px solid var(--border);
  border-radius: var(--r-md);
}
.seg button {
  height: 26px;
  padding: 0 12px;
  border-radius: var(--r-sm);
  font-size: 12px;
  color: var(--text-muted);
  text-transform: capitalize;
}
.seg button.on {
  background: var(--bg-active);
  color: var(--text);
}
.col-row {
  flex-direction: column;
  align-items: stretch;
}
.kk {
  width: 16px;
  height: 16px;
  color: var(--text-muted);
}
</style>
