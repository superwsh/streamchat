<script setup lang="ts">
import { ArrowUp, LoaderCircle } from 'lucide-vue-next'
import { computed } from 'vue'
import { useAgentRun } from '../../composables/useAgentRun'

const { chat: { draft }, busy, awaitingApproval, send } = useAgentRun()
const blocked = computed(() => busy.value || awaitingApproval.value)

function submit() {
  if (!blocked.value) void send(draft.value)
}

function handleEnter(event: KeyboardEvent) {
  if (event.shiftKey || event.isComposing || event.keyCode === 229) return
  event.preventDefault()
  submit()
}
</script>

<template>
  <form class="chat-composer" @submit.prevent="submit">
    <div class="input-shell">
      <textarea
        id="chat-draft"
        v-model="draft"
        rows="2"
        aria-label="输入图像创作需求"
        :placeholder="awaitingApproval ? '请先在执行流程中确认提示词' : '描述你想生成的图像…'"
        :disabled="blocked"
        @keydown.enter="handleEnter"
      ></textarea>
      <button class="button button-primary send-button" type="submit" :disabled="blocked || !draft.trim()" aria-label="发送消息">
        <LoaderCircle v-if="busy" class="spinner" :size="19" aria-hidden="true" />
        <ArrowUp v-else :size="20" aria-hidden="true" />
      </button>
    </div>
    <p class="composer-hint">
      <template v-if="busy">Agent 正在处理当前任务…</template>
      <template v-else-if="awaitingApproval">任务已暂停，等待人工确认。</template>
      <template v-else><kbd>Enter</kbd> 发送 <span class="hint-divider"></span> <kbd>Shift + Enter</kbd> 换行</template>
    </p>
  </form>
</template>
