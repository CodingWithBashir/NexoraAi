<script setup lang="ts">
import { Plus, FolderGit2, GitBranch, FileCode, Github } from 'lucide-vue-next'
import PageHeader from '@/components/ui/PageHeader.vue'
import NxStatus from '@/components/ui/NxStatus.vue'
import { projects } from '@/data/mock'
</script>

<template>
  <div class="page">
    <PageHeader title="Projects" subtitle="Code workspaces with a persistent sandbox, terminal and AI pair-programmer." :icon="FolderGit2">
      <template #actions>
        <button class="btn btn-secondary"><Github />Import from GitHub</button>
        <button class="btn btn-primary"><Plus />New project</button>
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
          <button class="pcard new">
            <Plus />
            <span>Start from a template</span>
            <span class="faint" style="font-size: 12px">FastAPI · Vue 3 · Data notebook · CLI tool</span>
          </button>
        </div>
      </div>
    </div>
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
