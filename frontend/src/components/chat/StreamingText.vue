<script setup lang="ts">
defineProps<{ text: string; active?: boolean }>()
</script>

<template>
  <span>{{ text }}<span v-if="active" class="streaming-cursor" aria-hidden="true"></span></span>
</template>
