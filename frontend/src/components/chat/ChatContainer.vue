<script setup lang="ts">
import { MessagesSquare } from 'lucide-vue-next'
import { useAgentRun } from '../../composables/useAgentRun'
import ChatInput from './ChatInput.vue'
import ChatMessageList from './ChatMessageList.vue'

defineProps<{ suggestions: readonly { title: string; message: string }[] }>()
const { chat: { messages } } = useAgentRun()
</script>

<template>
  <section class="panel chat-panel" aria-labelledby="chat-title">
    <header class="panel-heading">
      <div class="panel-heading-label">
        <span class="panel-icon"><MessagesSquare :size="19" aria-hidden="true" /></span>
        <div>
          <h2 id="chat-title">任务对话</h2>
          <p>与 Agent 协作生成图像</p>
        </div>
      </div>
      <span class="message-count">{{ messages.length }} 条消息</span>
    </header>
    <ChatMessageList :suggestions="suggestions" />
    <ChatInput />
  </section>
</template>
