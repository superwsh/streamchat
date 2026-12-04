<script setup lang="ts">
import { Check, ChevronDown, FileText, Image, LoaderCircle, MessageSquare, Search, ShieldCheck } from 'lucide-vue-next'
import { ref, watch } from 'vue'
import type { WorkflowStep } from '../../types/agent'
import { STEP_LABELS } from '../../utils/constants'
import { formatTime } from '../../utils/format'

const props = defineProps<{ step: WorkflowStep; initiallyOpen?: boolean }>()
const open = ref(Boolean(props.initiallyOpen) || props.step.status === 'WAITING_APPROVAL')
const icons = { search: Search, prompt: FileText, confirm: ShieldCheck, generate: Image, final: MessageSquare }

watch(() => props.step.status, (status) => {
  if (status === 'WAITING_APPROVAL' ||
      (props.step.id === 'search' && (status === 'RUNNING' || status === 'COMPLETED')) ||
      (props.step.id === 'final' && status === 'RUNNING')) open.value = true
  if (props.step.id === 'confirm' && status === 'COMPLETED') open.value = false
})
</script>

<template>
  <li class="timeline-item" :class="{ 'step-open': open }">
    <span class="step-icon" :class="'status-' + step.status.toLowerCase()">
      <LoaderCircle v-if="step.status === 'RUNNING'" class="spinner" :size="17" aria-hidden="true" />
      <component :is="icons[step.id]" v-else :size="17" :stroke-width="1.9" aria-hidden="true" />
    </span>
    <div class="step-body">
      <button
        :id="'step-trigger-' + step.id"
        class="step-trigger"
        type="button"
        :aria-expanded="open"
        :aria-controls="'step-content-' + step.id"
        @click="open = !open"
      >
        <span class="step-text">
          <span class="step-title">{{ step.name }}</span>
          <span class="step-summary">{{ step.summary || step.description }}</span>
        </span>
        <span class="step-meta">
          <span class="status-pill" :class="'status-' + step.status.toLowerCase()">
            <Check v-if="step.status === 'COMPLETED'" :size="11" :stroke-width="2.5" aria-hidden="true" />
            {{ STEP_LABELS[step.status] }}
          </span>
          <time v-if="step.at" :datetime="step.at.toISOString()">{{ formatTime(step.at) }}</time>
        </span>
        <ChevronDown class="step-chevron" :size="15" aria-hidden="true" />
      </button>
      <div :id="'step-content-' + step.id" v-show="open" class="step-detail">
        <p v-if="step.summary" class="step-description">{{ step.description }}</p>
        <slot />
      </div>
    </div>
  </li>
</template>
