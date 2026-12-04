<script setup lang="ts">
import MainLayout from './components/layout/MainLayout.vue'
import { provideAgentRun } from './composables/useAgentRun'
import { demoMessage, demoUpdates, mockRunApi } from './mocks/demoRun'

provideAgentRun(mockRunApi, demoMessage, demoUpdates)
</script>

<template>
  <MainLayout />
</template>
