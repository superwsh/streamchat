<script setup lang="ts">
import MainLayout from './components/layout/MainLayout.vue'
import { provideAgentRun } from './composables/useAgentRun'
provideAgentRun()
</script>

<template>
  <MainLayout />
</template>
