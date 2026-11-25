<script setup lang="ts">
withDefaults(defineProps<{ size?: number; wordmark?: boolean }>(), { size: 22, wordmark: false })
const gid = 'nxg' + Math.random().toString(36).slice(2, 7)
</script>

<template>
  <span class="nx-logo">
    <svg :width="size" :height="size" viewBox="0 0 32 32" aria-hidden="true">
      <defs>
        <linearGradient :id="gid" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stop-color="#6E7BFF" />
          <stop offset="1" stop-color="#3CE0C8" />
        </linearGradient>
      </defs>
      <path d="M16 3.5 26.8 9.75v12.5L16 28.5 5.2 22.25V9.75Z" fill="none" :stroke="`url(#${gid})`" stroke-width="3" stroke-linejoin="round" />
      <path d="M16 9.5 21.6 12.75v6.5L16 22.5l-5.6-3.25v-6.5Z" :fill="`url(#${gid})`" />
    </svg>
    <span v-if="wordmark" class="word">Nexora</span>
  </span>
</template>

<style scoped>
.nx-logo {
  display: inline-flex;
  align-items: center;
  gap: 9px;
}
.word {
  font-weight: 650;
  font-size: 15px;
  letter-spacing: -0.02em;
}
</style>
