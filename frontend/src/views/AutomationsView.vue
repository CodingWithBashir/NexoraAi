<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { Workflow, Plus, Clock, Mail, FolderInput, Play, Ellipsis } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import NxToggle from '@/components/ui/NxToggle.vue'
import NxStatus from '@/components/ui/NxStatus.vue'
import { automations as seed } from '@/data/mock'

const router = useRouter()
const automations = ref(structuredClone(seed))
const trigIcon = (t: string) => (t.startsWith('New email') ? Mail : t.startsWith('File') ? FolderInput : Clock)
const templates = [
  { title: 'Daily news briefing', body: 'Research top stories on your topics every morning.' },
  { title: 'Invoice to spreadsheet', body: 'Extract line items from invoices dropped into a folder.' },
  { title: 'Website change monitor', body: 'Alert me when a competitor changes their pricing page.' },
]
</script>

<template>
  <div class="page">
    <PageHeader title="Automations" subtitle="Run agent tasks on a schedule or when something happens." :icon="Workflow">
      <template #actions><button class="btn btn-primary" @click="router.push('/automations/au1')"><Plus />New automation</button></template>
    </PageHeader>
    <div class="page-body">
      <div class="list" style="border-top: 1px solid var(--border)">
        <div v-for="a in automations" :key="a.id" class="list-row au" @click="router.push(`/automations/${a.id}`)">
          <span class="au-ico"><component :is="trigIcon(a.trigger)" /></span>
          <div class="grow">
            <div style="font-weight: 500">{{ a.name }}</div>
            <div class="faint" style="font-size: 12px">{{ a.trigger }}</div>
          </div>
          <span class="hide-sm row faint" style="font-size: 12px"><NxStatus :status="a.lastRun === 'success' ? 'success' : 'failed'" />Last run</span>
          <span class="faint tabular hide-sm runs">{{ a.runs }} runs</span>
          <span class="faint hide-sm next">Next: {{ a.next }}</span>
          <button class="icon-btn icon-btn-sm" aria-label="Run now" @click.stop><Play /></button>
          <NxToggle v-model="a.enabled" :label="`Enable ${a.name}`" @click.stop />
          <button class="icon-btn icon-btn-sm" aria-label="More" @click.stop><Ellipsis /></button>
        </div>
      </div>
      <div class="page-pad">
        <div class="section-label" style="margin-bottom: 10px">Start from a template</div>
        <div class="tpl">
          <button v-for="t in templates" :key="t.title" class="card tcard" @click="router.push('/automations/au1')">
            <Workflow class="ti" />
            <div style="font-weight: 500">{{ t.title }}</div>
            <div class="muted" style="font-size: 12.5px">{{ t.body }}</div>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.au {
  height: 60px;
  padding: 0 var(--sp-8);
  gap: 14px;
}
.au-ico {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: var(--bg-raised);
  border: 1px solid var(--border);
  color: var(--text-secondary);
}
.au-ico svg {
  width: 15px;
  height: 15px;
}
.runs {
  width: 70px;
  text-align: right;
  font-size: 12px;
}
.next {
  width: 120px;
  font-size: 12px;
}
.tpl {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 12px;
}
.tcard {
  text-align: left;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.tcard:hover {
  border-color: var(--border-strong);
}
.ti {
  width: 16px;
  height: 16px;
  color: var(--accent-text);
}
@media (max-width: 768px) {
  .au {
    padding: 0 var(--sp-4);
  }
  .hide-sm {
    display: none !important;
  }
}
</style>
