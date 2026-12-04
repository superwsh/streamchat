<script setup lang="ts">
import { computed } from 'vue'
import { useAgentRun } from '../../composables/useAgentRun'
import StreamingText from '../chat/StreamingText.vue'
import AgentStepItem from './AgentStepItem.vue'
import ApprovalCard from './ApprovalCard.vue'
import GeneratedImageCard from './GeneratedImageCard.vue'
import PromptCard from './PromptCard.vue'
import SearchResultCard from './SearchResultCard.vue'

const {
  workflow: { steps, runId, searchResults, prompt, approvalId, generatedImage, finalResponse },
  chat: { messages },
} = useAgentRun()

const streamingReply = computed(() => {
  const lastMessage = messages.value.at(-1)
  return lastMessage?.streaming ? lastMessage : undefined
})
</script>

<template>
  <ol class="timeline" aria-label="工作流步骤">
    <AgentStepItem
      v-for="step in steps"
      :key="runId + step.id"
      :step="step"
      :initially-open="step.id === 'search' && step.status === 'COMPLETED'"
    >
      <SearchResultCard v-if="step.id === 'search' && searchResults.length" :results="searchResults" />
      <PromptCard v-else-if="step.id === 'prompt' && prompt" :prompt="prompt" />
      <ApprovalCard v-else-if="step.id === 'confirm' && step.status === 'WAITING_APPROVAL' && approvalId && prompt" :key="approvalId" :prompt="prompt" />
      <GeneratedImageCard v-else-if="step.id === 'generate' && generatedImage" :image="generatedImage" />
      <p v-else-if="step.id === 'final' && (streamingReply || finalResponse !== undefined)" class="timeline-note">
        <StreamingText :text="streamingReply?.text ?? finalResponse ?? ''" :active="!!streamingReply" />
      </p>
      <p v-else class="timeline-note">{{ step.summary || '此步骤尚未执行。' }}</p>
    </AgentStepItem>
  </ol>
</template>
