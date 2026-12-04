<script setup lang="ts">
import type { PromptDetails } from '../../types/agent'

defineProps<{ prompt: PromptDetails }>()
</script>

<template>
  <div class="detail-card prompt-card">
    <h4>生成的提示词</h4>
    <p class="prompt-text">{{ prompt.text }}</p>
    <p class="detail-caption">{{ prompt.explanation }}</p>
  </div>
</template>
