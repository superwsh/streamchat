<script setup lang="ts">
import { LoaderCircle } from 'lucide-vue-next'
import { ref, watch } from 'vue'
import { useAgentRun } from '../../composables/useAgentRun'
import ChatMessage from './ChatMessage.vue'
import WelcomeScreen from './WelcomeScreen.vue'

defineProps<{ suggestions: readonly { title: string; message: string }[] }>()

const { chat: { messages, draft }, syncing, busy } = useAgentRun()
const scroller = ref<HTMLElement>()
let followLatest = true

function fill(message: string) {
  draft.value = message
  document.getElementById('chat-draft')?.focus({ preventScroll: true })
}

function rememberScroll() {
  const element = scroller.value
  if (element) followLatest = element.scrollHeight - element.clientHeight - element.scrollTop < 48
}

watch(
  () => [messages.value.at(-1)?.id, messages.value.at(-1)?.text, messages.value.at(-1)?.image],
  ([id], [previousId]) => {
    if (!id || (id !== previousId && messages.value.at(-1)?.role === 'user')) followLatest = true
    const element = scroller.value
    if (element && followLatest) element.scrollTop = element.scrollHeight
  },
  { flush: 'post' },
)
</script>

<template>
  <div ref="scroller" class="chat-scroll" @scroll.passive="rememberScroll">
    <div v-if="messages.length" class="message-list" role="log" aria-label="对话记录" aria-live="off">
      <ChatMessage v-for="message in messages" :key="message.id" :message="message" />
    </div>
    <div v-else-if="syncing || busy" class="welcome" aria-busy="true">
      <LoaderCircle class="spinner" :size="26" aria-hidden="true" />
      <p>正在恢复任务…</p>
    </div>
    <WelcomeScreen v-else :suggestions="suggestions" @select="fill" />
  </div>
</template>
