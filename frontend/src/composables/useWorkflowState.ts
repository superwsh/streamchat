import { computed, ref } from 'vue'
import type { GeneratedImage, PromptDetails, SearchResult, WorkflowStep } from '../types/agent'
import type { RunUpdate } from '../types/events'
import type { RunStatus } from '../types/run'
import { STEP_DEFINITIONS } from '../utils/constants'

function freshSteps(): WorkflowStep[] {
  return STEP_DEFINITIONS.map((definition) => ({ ...definition, status: 'PENDING' }))
}

export function useWorkflowState() {
  const runId = ref('')
  const status = ref<RunStatus>('IDLE')
  const steps = ref(freshSteps())
  const searchResults = ref<SearchResult[]>([])
  const prompt = ref<PromptDetails>()
  const generatedImage = ref<GeneratedImage>()
  const completedCount = computed(() => steps.value.filter((step) => step.status === 'COMPLETED').length)

  function apply(update: RunUpdate, at: Date) {
    switch (update.kind) {
      case 'step': {
        const step = steps.value.find((entry) => entry.id === update.id)!
        Object.assign(step, { status: update.status, summary: update.summary, at })
        break
      }
      case 'status':
        status.value = update.status
        break
      case 'search':
        searchResults.value = update.results
        break
      case 'prompt':
        prompt.value = update.prompt
        break
      case 'image':
        generatedImage.value = update.image
        break
    }
  }

  function reset() {
    runId.value = ''
    status.value = 'IDLE'
    steps.value = freshSteps()
    searchResults.value = []
    prompt.value = undefined
    generatedImage.value = undefined
  }

  return { runId, status, steps, searchResults, prompt, generatedImage, completedCount, apply, reset }
}
