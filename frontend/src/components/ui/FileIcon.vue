<script setup lang="ts">
import { computed } from 'vue'
import { Folder, FileText, FileSpreadsheet, FileImage, FileCode, FileJson, File, Presentation } from 'lucide-vue-next'
const props = withDefaults(defineProps<{ type: string; size?: number }>(), { size: 16 })
const conf = computed(() => {
  switch (props.type) {
    case 'folder': return { icon: Folder, color: 'var(--accent-text)' }
    case 'pdf': return { icon: FileText, color: '#f2555a' }
    case 'docx': return { icon: FileText, color: '#4c8dff' }
    case 'pptx': return { icon: Presentation, color: '#f08a4b' }
    case 'xlsx': case 'csv': return { icon: FileSpreadsheet, color: '#3ccb7f' }
    case 'png': case 'jpg': case 'jpeg': case 'svg': return { icon: FileImage, color: '#c084fc' }
    case 'py': case 'ts': case 'html': return { icon: FileCode, color: '#f5b544' }
    case 'json': return { icon: FileJson, color: '#f5b544' }
    case 'md': return { icon: FileText, color: 'var(--text-secondary)' }
    default: return { icon: File, color: 'var(--text-muted)' }
  }
})
</script>

<template>
  <component :is="conf.icon" :style="{ color: conf.color, width: size + 'px', height: size + 'px', flex: 'none' }" />
</template>
