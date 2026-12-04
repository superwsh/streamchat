<script setup lang="ts">
import { ref, watch } from 'vue'
import { useAgentRun } from '../../composables/useAgentRun'
import ChatMessage from './ChatMessage.vue'
import WelcomeScreen from './WelcomeScreen.vue'

defineProps<{ suggestions: readonly { title: string; message: string }[] }>()

const { chat: { messages, draft }, awaitingApproval } = useAgentRun()
const scroller = ref<HTMLElement>()

function fill(message: string) {
  draft.value = message
  document.getElementById('chat-draft')?.focus({ preventScroll: true })
}

function openApproval(event: MouseEvent) {
  const trigger = document.getElementById('step-trigger-confirm')
  if (!trigger) return
  event.preventDefault()
  if (trigger.getAttribute('aria-expanded') === 'false') trigger.click()
  trigger.focus({ preventScroll: true })
  trigger.scrollIntoView({ block: 'nearest' })
}

watch(
  () => [messages.value.length, messages.value.at(-1)?.text, messages.value.at(-1)?.image, awaitingApproval.value],
  () => {
    const element = scroller.value
    if (element) element.scrollTop = element.scrollHeight
  },
  { flush: 'post' },
)
</script>

<template>
  <div ref="scroller" class="chat-scroll">
    <div v-if="messages.length" class="message-list" role="log" aria-label="对话记录" aria-live="off">
      <ChatMessage v-for="message in messages" :key="message.id" :message="message" />
      <a v-if="awaitingApproval" class="approval-jump" href="#step-trigger-confirm" @click="openApproval">
        提示词已准备好，前往确认 →
      </a>
    </div>
    <WelcomeScreen v-else :suggestions="suggestions" @select="fill" />
  </div>
</template>
