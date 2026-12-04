<script setup lang="ts">
import { MessagesSquare } from 'lucide-vue-next'
import { useAgentRun } from '../../composables/useAgentRun'
import ChatInput from './ChatInput.vue'
import ChatMessageList from './ChatMessageList.vue'
import DebugPanel from '../layout/DebugPanel.vue'

defineProps<{ suggestions: readonly { title: string; message: string }[] }>()
const { chat: { messages } } = useAgentRun()
</script>

<template>
  <section class="panel chat-panel" aria-labelledby="chat-title">
    <header class="panel-heading chat-heading">
      <div class="panel-heading-label">
        <span class="panel-icon"><MessagesSquare :size="19" aria-hidden="true" /></span>
        <div>
          <h2 id="chat-title">任务对话</h2>
          <p>与 Agent 协作生成图像</p>
        </div>
      </div>
      <DebugPanel class="chat-debug" />
      <span class="message-count">{{ messages.length }} 条消息</span>
    </header>
    <ChatMessageList :suggestions="suggestions" />
    <ChatInput />
  </section>
</template>

<style scoped>
.chat-panel { container-type: inline-size; }
.chat-heading {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr) max-content;
  grid-template-areas: "title controls count";
}
.panel-heading-label { grid-area: title; }
.chat-debug { grid-area: controls; padding-inline-start: var(--space-md); }
.message-count { grid-area: count; justify-self: end; }

@container (max-width: 510px) {
  .chat-heading {
    grid-template-columns: minmax(0, 1fr) max-content;
    grid-template-areas: "title count" "controls controls";
    row-gap: var(--space-sm);
  }
  .chat-debug { padding-inline-start: 0; }
}
</style>
