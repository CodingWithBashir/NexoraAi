<script setup lang="ts">
import { computed } from 'vue'
import { Globe, SquareTerminal, FilePen, Search, FileText, Mail, Code2, Sparkles, Webhook, Presentation, ChartColumn, Rocket, Network, Plug } from 'lucide-vue-next'
import type { ToolKind } from '@/types'
const props = defineProps<{ kind: ToolKind }>()
const icons: Record<ToolKind, unknown> = { browser: Globe, terminal: SquareTerminal, editor: FilePen, search: Search, file: FileText, email: Mail, python: Code2, think: Sparkles, http: Webhook, slides: Presentation, chart: ChartColumn, site: Rocket, agents: Network, app: Plug }
const icon = computed(() => icons[props.kind] ?? Sparkles)
</script>

<template><component :is="icon" /></template>
