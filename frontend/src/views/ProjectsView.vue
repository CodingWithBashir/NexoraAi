<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Plus, FolderGit2, GitBranch, FileCode } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import NxStatus from '@/components/ui/NxStatus.vue'
import NxDialog from '@/components/ui/NxDialog.vue'
import { projects as demoProjects } from '@/data/mock'
import { useRemote } from '@/composables/remote'
import { useUi } from '@/stores/ui'
import { api } from '@/api/client'

type Project = (typeof demoProjects)[number]
const router = useRouter()
const ui = useUi()
const { data: projects, live } = useRemote<Project[]>('/projects', demoProjects)

const open = ref(false)
const busy = ref(false)
const form = reactive({ name: '', description: '', lang: 'Python' })
const templates = [
  { lang: 'Python', label: 'Python script', hint: 'main.py + README' },
  { lang: 'TypeScript', label: 'TypeScript module', hint: 'src/index.ts + package.json' },
]
function newProject(lang = 'Python') {
  if (!live.value) return ui.toast('Creating projects needs the backend', 'info')
  Object.assign(form, { name: '', description: '', lang })
  open.value = true
}
async function create() {
  busy.value = true
  try {
    const p = await api.post<Project>('/projects', form)
    projects.value.unshift(p)
    open.value = false
    router.push(`/projects/${p.id}`)
  } catch (e) {
    ui.toast(e instanceof Error ? e.message : String(e), 'error')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="page">
    <PageHeader title="Projects" subtitle="Code workspaces with a persistent sandbox, terminal and AI pair-programmer." :icon="FolderGit2">
      <template #actions>
        <span v-if="!live" class="pill">Demo</span>
        <button class="btn btn-primary" @click="newProject()"><Plus />New project</button>
      </template>
    </PageHeader>
    <div class="page-body">
      <div class="page-pad" style="padding-top: 8px">
        <div class="pgrid">
          <RouterLink v-for="p in projects" :key="p.id" :to="`/projects/${p.id}`" class="card pcard">
            <div class="row">
              <span class="pico"><FolderGit2 /></span>
              <div class="grow">
                <div class="pname mono">{{ p.name }}</div>
                <div class="faint" style="font-size: 12px">Updated {{ p.updated }}</div>
              </div>
              <NxStatus :status="p.status === 'running' ? 'running' : p.status === 'error' ? 'failed' : 'idle'" variant="pill" />
            </div>
            <p class="muted desc">{{ p.description }}</p>
            <div class="row meta faint">
              <span class="row"><span class="lang" :class="p.lang.toLowerCase()" />{{ p.lang }}</span>
              <span class="row"><FileCode />{{ p.files }} files</span>
              <span class="row"><GitBranch />main</span>
            </div>
          </RouterLink>
          <button v-for="t in templates" :key="t.lang" class="pcard new" @click="newProject(t.lang)">
            <Plus />
            <span>New {{ t.label }}</span>
            <span class="faint" style="font-size: 12px">{{ t.hint }}</span>
          </button>
        </div>
      </div>
    </div>
    <NxDialog :open="open" title="New project" @close="open = false">
      <form id="np" @submit.prevent="create">
        <label>Name<input v-model="form.name" class="input mono" placeholder="my-project" required pattern="[A-Za-z0-9 _-]+" maxlength="48" /></label>
        <label style="margin-top: 12px">Description<input v-model="form.description" class="input" placeholder="What is it for?" maxlength="200" /></label>
        <label style="margin-top: 12px">Starter
          <select v-model="form.lang" class="select"><option v-for="t in templates" :key="t.lang" :value="t.lang">{{ t.label }}</option></select>
        </label>
      </form>
      <template #footer>
        <button class="btn btn-ghost" @click="open = false">Cancel</button>
        <button class="btn btn-primary" type="submit" form="np" :disabled="busy || !form.name.trim()">Create</button>
      </template>
    </NxDialog>
  </div>
</template>

<style scoped>
.pgrid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 14px;
}
.pcard {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px;
  transition: border-color var(--dur-fast);
}
.pcard:hover {
  border-color: var(--border-strong);
}
.pico {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: var(--accent-soft);
  color: var(--accent-text);
}
.pico svg {
  width: 17px;
  height: 17px;
}
.pname {
  font-weight: 600;
  font-size: 13.5px;
}
.desc {
  min-height: 40px;
}
.meta {
  gap: 14px !important;
  font-size: var(--text-xs);
}
.meta svg {
  width: 13px;
  height: 13px;
}
.meta .row {
  gap: 5px;
}
.lang {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #3572a5;
}
.lang.typescript {
  background: #3178c6;
}
.pcard.new {
  align-items: center;
  justify-content: center;
  border: 1px dashed var(--border-strong);
  border-radius: var(--r-lg);
  color: var(--text-secondary);
  gap: 6px;
  min-height: 160px;
}
.pcard.new > svg {
  width: 20px;
  height: 20px;
}
</style>
