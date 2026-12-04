<script setup lang="ts">
import { Workflow } from 'lucide-vue-next'
import { useAgentRun } from '../../composables/useAgentRun'
import { RUN_LABELS } from '../../utils/constants'
import AgentStepTimeline from '../agent/AgentStepTimeline.vue'

const {
  workflow: { completedCount, status, steps, error },
  connectionError, needsSync, pending, refreshRun,
} = useAgentRun()
</script>

<template>
  <section class="panel workflow-panel" aria-labelledby="workflow-title">
    <header class="panel-heading">
      <div class="panel-heading-label">
        <span class="panel-icon"><Workflow :size="19" aria-hidden="true" /></span>
        <div>
          <h2 id="workflow-title">执行流程</h2>
          <p>Agent Workflow Timeline</p>
        </div>
      </div>
      <span class="status-pill" :class="'status-' + status.toLowerCase()" role="status">
        <span class="status-dot"></span>{{ RUN_LABELS[status] }}
      </span>
    </header>

    <div class="workflow-content">
      <div v-if="connectionError || error" class="workflow-error">
        <p v-if="connectionError" role="status">{{ connectionError }}</p>
        <p v-if="error" role="alert">{{ error }}</p>
        <button v-if="needsSync" class="button button-outline" type="button" :disabled="pending" @click="refreshRun">
          重新查询
        </button>
      </div>
      <div class="progress-summary">
        <span>任务进度</span>
        <span><strong>{{ completedCount }}</strong> / {{ steps.length }} 步</span>
      </div>
      <div
        class="progress-track"
        role="progressbar"
        aria-label="任务进度"
        :aria-valuemax="steps.length"
        :aria-valuenow="completedCount"
      >
        <span v-for="index in steps.length" :key="index" :class="{ filled: index <= completedCount }"></span>
      </div>
      <AgentStepTimeline />
    </div>
  </section>
</template>
