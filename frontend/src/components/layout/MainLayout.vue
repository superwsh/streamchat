<script setup lang="ts">
import { FlaskConical, RotateCcw } from 'lucide-vue-next'
import ChatContainer from '../chat/ChatContainer.vue'
import WorkflowPanel from './WorkflowPanel.vue'
import AppHeader from './AppHeader.vue'
import { useAgentRun } from '../../composables/useAgentRun'
import { demoMessage, suggestions } from '../../mocks/demoRun'

const { busy, canReset, send } = useAgentRun()
</script>

<template>
  <AppHeader />
  <main class="page-width workspace">
    <section class="workspace-heading" aria-labelledby="workspace-title">
      <div>
        <div class="mode-label"><FlaskConical :size="14" aria-hidden="true" />本地演示</div>
        <h1 id="workspace-title">Agent 工作台</h1>
        <p>从创作需求到生成图像，查看 Agent 的每一步。</p>
      </div>
      <button class="button button-outline replay" type="button" :disabled="busy || !canReset" @click="send(demoMessage)">
        <RotateCcw :size="15" aria-hidden="true" />运行示例
      </button>
    </section>

    <div class="workspace-grid">
      <ChatContainer :suggestions="suggestions" />
      <WorkflowPanel />
    </div>
  </main>
</template>
