<script setup lang="ts">
import { ArrowUpRight, Bot } from 'lucide-vue-next'

defineProps<{ suggestions: readonly { title: string; message: string }[] }>()
defineEmits<{ select: [message: string] }>()
</script>

<template>
  <div class="welcome">
    <span class="welcome-icon"><Bot :size="27" aria-hidden="true" /></span>
    <h3>你好，我是 Agent</h3>
    <p>告诉我你想生成什么图片，我会展示完整的执行过程。</p>
    <div class="suggestions" aria-label="示例输入">
      <button v-for="suggestion in suggestions" :key="suggestion.title" class="button button-outline" type="button" @click="$emit('select', suggestion.message)">
        {{ suggestion.title }} <ArrowUpRight :size="14" aria-hidden="true" />
      </button>
    </div>
  </div>
</template>
