<script setup lang="ts">
import { Bot, UserRound } from 'lucide-vue-next'
import type { ChatEntry } from '../../types/agent'
import { formatTime } from '../../utils/format'
import GeneratedImageCard from '../agent/GeneratedImageCard.vue'
import StreamingText from './StreamingText.vue'

defineProps<{ message: ChatEntry }>()
</script>

<template>
  <article class="message" :class="'message-' + message.role">
    <span class="message-avatar">
      <UserRound v-if="message.role === 'user'" :size="17" aria-hidden="true" />
      <Bot v-else :size="18" aria-hidden="true" />
    </span>
    <div class="message-body">
      <div class="message-meta">
        <strong>{{ message.role === 'user' ? '你' : 'Agent' }}</strong>
        <time :datetime="message.at.toISOString()">{{ formatTime(message.at) }}</time>
      </div>
      <div v-if="message.text || message.streaming" class="message-bubble" :class="{ 'message-with-image': message.image }">
        <StreamingText :text="message.text" :active="message.streaming" />
      </div>
      <GeneratedImageCard v-if="message.image" :image="message.image" compact />
    </div>
  </article>
</template>
