<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ChevronDown, Check, Zap, Sparkles, Brain, Lock, SlidersHorizontal } from 'lucide-vue-next'
import { useSettings } from '@/stores/settings'

const model = defineModel<string>({ required: true })
const props = withDefaults(defineProps<{ placement?: 'top' | 'bottom' }>(), { placement: 'top' })
const settings = useSettings()
const router = useRouter()
const open = ref(false)
const root = ref<HTMLElement>()
const current = computed(() => settings.models.find((m) => m.id === model.value) ?? settings.models[0])
const tierIcon = { fast: Zap, balanced: Sparkles, reasoning: Brain, local: Lock }

const close = (e: MouseEvent) => {
  if (!root.value?.contains(e.target as Node)) open.value = false
}
onMounted(() => document.addEventListener('mousedown', close))
onBeforeUnmount(() => document.removeEventListener('mousedown', close))
</script>

<template>
  <div ref="root" class="mp">
    <button type="button" class="mp-btn" :aria-expanded="open" aria-haspopup="listbox" @click="open = !open">
      <component :is="tierIcon[current.tier]" class="mp-ico" />
      <span>{{ current.name }}</span>
      <ChevronDown class="chev" />
    </button>
    <div v-if="open" class="menu mp-menu" :class="props.placement" role="listbox">
      <div class="section-label menu-label">Models</div>
      <button
        v-for="m in settings.models"
        :key="m.id"
        class="menu-item mp-item"
        :class="{ active: m.id === model }"
        :disabled="!m.enabled"
        role="option"
        :aria-selected="m.id === model"
        @click="(model = m.id), (open = false)"
      >
        <component :is="tierIcon[m.tier]" />
        <span class="grow">
          <span class="row" style="gap: 6px">{{ m.name }}<span v-if="!m.enabled" class="tag">Off</span></span>
          <span class="faint d">{{ m.description }}</span>
        </span>
        <Check v-if="m.id === model" class="ok" />
      </button>
      <hr class="divider" style="margin: 4px 0" />
      <button class="menu-item" @click="router.push('/settings/models'), (open = false)"><SlidersHorizontal />Configure models…</button>
    </div>
  </div>
</template>

<style scoped>
.mp {
  position: relative;
}
.mp-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 28px;
  padding: 0 8px 0 9px;
  border-radius: var(--r-full);
  font-size: var(--text-xs);
  font-weight: 500;
  color: var(--text-secondary);
  border: 1px solid var(--border);
  background: var(--bg-raised);
  white-space: nowrap;
}
.mp-btn:hover {
  color: var(--text);
  border-color: var(--border-strong);
}
.mp-ico {
  width: 13px;
  height: 13px;
  color: var(--accent-text);
}
.chev {
  width: 12px;
  height: 12px;
  color: var(--text-faint);
}
.mp-menu {
  position: absolute;
  right: 0;
  width: 300px;
}
.mp-menu.top {
  bottom: calc(100% + 6px);
}
.mp-menu.bottom {
  top: calc(100% + 6px);
}
.mp-item {
  align-items: flex-start;
}
.mp-item > svg:first-child {
  margin-top: 2px;
}
.mp-item:disabled {
  opacity: 0.5;
}
.d {
  display: block;
  font-size: var(--text-xs);
  line-height: 1.4;
  margin-top: 1px;
}
.ok {
  color: var(--accent-text);
}
</style>
