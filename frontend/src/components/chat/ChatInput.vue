<script setup lang="ts">
import { ArrowDown, ArrowUp, LoaderCircle } from 'lucide-vue-next'
import { computed, nextTick } from 'vue'
import { useAgentRun } from '../../composables/useAgentRun'

const {
  chat: { draft }, workflow: { error }, busy, awaitingApproval, syncing, canRetrySync,
  connectionError, send, refreshRun,
} = useAgentRun()
const blocked = computed(() => busy.value || awaitingApproval.value)

function submit() {
  if (!blocked.value) void send(draft.value)
}

function handleEnter(event: KeyboardEvent) {
  if (event.shiftKey || event.isComposing || event.keyCode === 229) return
  event.preventDefault()
  submit()
}

async function openApproval() {
  const trigger = document.getElementById('step-trigger-confirm')
  if (trigger?.getAttribute('aria-expanded') === 'false') trigger.click()
  await nextTick()
  const heading = document.getElementById('approval-heading')
  heading?.focus({ preventScroll: true })
  heading?.scrollIntoView({ block: 'start' })
}
</script>

<template>
  <form class="chat-composer" @submit.prevent="submit">
    <div v-if="connectionError || error" class="composer-error">
      <p role="alert">{{ connectionError || error }}</p>
      <button v-if="canRetrySync" class="button button-outline" type="button" @click="refreshRun">
        重新查询
      </button>
    </div>
    <div v-else-if="awaitingApproval && !syncing" class="approval-notice">
      <span role="status">任务暂停，等待确认提示词</span>
      <button class="button button-outline" type="button" @click="openApproval">
        前往确认 <ArrowDown :size="15" aria-hidden="true" />
      </button>
    </div>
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
    <p v-if="!connectionError && !error && (syncing || busy)" class="composer-hint" role="status">
      {{ syncing ? '正在从后端同步任务状态…' : 'Agent 正在处理当前任务…' }}
    </p>
    <p v-else-if="!awaitingApproval && !busy" class="composer-hint">
      <kbd>Enter</kbd> 发送 <span class="hint-divider"></span> <kbd>Shift + Enter</kbd> 换行
    </p>
  </form>
</template>
