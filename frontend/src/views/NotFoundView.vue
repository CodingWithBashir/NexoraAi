<script setup lang="ts">
import { Compass } from 'lucide-vue-next'
import NxEmpty from '@/components/ui/NxEmpty.vue'
</script>

<template>
  <div class="page" style="justify-content: center">
    <NxEmpty :icon="Compass" title="Page not found" body="This route doesn't exist in Nexora. Use ⌘K to jump anywhere.">
      <RouterLink to="/" class="btn btn-primary">Go home</RouterLink>
    </NxEmpty>
  </div>
</template>
