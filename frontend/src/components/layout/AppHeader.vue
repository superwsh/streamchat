<script setup lang="ts">
import { Network, Plus } from 'lucide-vue-next'
import { useAgentRun } from '../../composables/useAgentRun'

const { workflow: { runId }, connection, canReset, newRun } = useAgentRun()
const connectionLabels = { idle: '待连接', online: 'Online', offline: '连接异常' }
</script>

<template>
  <header class="app-header">
    <div class="page-width header-inner">
      <div class="product">
        <span class="product-mark"><Network :size="22" aria-hidden="true" /></span>
        <span>Agent Workflow</span>
      </div>
      <div class="header-actions">
        <span class="online" :class="'connection-' + connection">
          <span class="status-dot"></span>{{ connectionLabels[connection] }}
        </span>
        <span class="task-code" :title="runId" :aria-label="'当前任务 ID ' + (runId || '—')">{{ runId || '—' }}</span>
        <button class="button button-primary" type="button" :disabled="!canReset" @click="newRun">
          <Plus :size="17" aria-hidden="true" />新建任务
        </button>
      </div>
    </div>
  </header>
</template>
