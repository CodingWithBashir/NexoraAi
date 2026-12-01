<script setup lang="ts">
import { computed } from 'vue'
import { Globe, SquareTerminal, FilePen, Search, FileText, Mail, Code2, Lightbulb, Wrench, Webhook, Presentation, ChartColumn, Rocket, Network, Plug } from 'lucide-vue-next'
import type { ToolKind } from '@/types'
const props = defineProps<{ kind: ToolKind }>()
const icons: Record<ToolKind, unknown> = { browser: Globe, terminal: SquareTerminal, editor: FilePen, search: Search, file: FileText, email: Mail, python: Code2, think: Lightbulb, http: Webhook, slides: Presentation, chart: ChartColumn, site: Rocket, agents: Network, app: Plug }
const icon = computed(() => icons[props.kind] ?? Wrench)
</script>

<template><component :is="icon" /></template>
