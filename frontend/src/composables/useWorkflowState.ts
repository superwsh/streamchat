import { computed, ref } from 'vue'
import { toGeneratedImage } from '../api/imageApi'
import type { GeneratedImage, PromptDetails, SearchResult, StepId, StepStatus, WorkflowStep } from '../types/agent'
import type { RunEvent } from '../types/events'
import type { ApprovalRequest, BackendStep, ImagePayload, RunSnapshot, RunStatus } from '../types/run'
import { STEP_DEFINITIONS } from '../utils/constants'

const stepIds: Record<BackendStep, StepId> = {
  search: 'search',
  prompt: 'prompt',
  approval: 'confirm',
  generate_image: 'generate',
  final_response: 'final',
}

function freshSteps(): WorkflowStep[] {
  return STEP_DEFINITIONS.map((definition) => ({ ...definition, status: 'PENDING' }))
}

function approvalSummary(decision?: ApprovalRequest['decision'] | null) {
  if (decision === 'reject') return '已拒绝提示词'
  if (decision === 'edit_approve') return '已使用修改后的提示词'
  return '提示词已通过'
}

export function useWorkflowState() {
  const runId = ref('')
  const status = ref<RunStatus>('IDLE')
  const currentStep = ref<StepId>('search')
  const steps = ref(freshSteps())
  const searchResults = ref<SearchResult[]>([])
  const prompt = ref<PromptDetails>()
  const approvalId = ref<string>()
  const generatedImage = ref<GeneratedImage>()
  const finalResponse = ref<string>()
  const error = ref('')
  const completedCount = computed(() => steps.value.filter((step) => step.status === 'COMPLETED').length)

  function setStep(id: StepId, state: StepStatus, summary?: string, at?: Date) {
    const step = steps.value.find((entry) => entry.id === id)!
    const timestamp = step.status === state && step.at ? step.at : at
    Object.assign(step, { status: state, summary, at: timestamp })
  }

  function skipAfterRejection(at?: Date) {
    setStep('confirm', 'COMPLETED', approvalSummary('reject'), at)
    setStep('generate', 'SKIPPED', '任务已结束')
    setStep('final', 'SKIPPED', '任务已结束')
  }

  function skipAfterCancellation(at: Date) {
    for (const step of steps.value) {
      if (step.status === 'PENDING' || step.status === 'RUNNING' || step.status === 'WAITING_APPROVAL') {
        setStep(step.id, 'SKIPPED', '任务已取消', at)
      }
    }
  }

  function setImage(payload: ImagePayload) {
    generatedImage.value = toGeneratedImage(payload)
    if (prompt.value) prompt.value = { ...prompt.value, text: payload.prompt }
  }

  function apply(event: RunEvent, decision?: ApprovalRequest['decision']) {
    const at = new Date(event.timestamp)

    switch (event.event) {
      case 'run.started':
        runId.value = event.run_id
        status.value = event.data.status
        break
      case 'search.started':
        setStep('search', 'RUNNING', '正在搜索参考资料…', at)
        break
      case 'search.completed':
        searchResults.value = event.data.search_results
        setStep('search', 'COMPLETED', `找到 ${searchResults.value.length} 条参考`, at)
        currentStep.value = 'prompt'
        break
      case 'prompt.generated':
        prompt.value = { text: event.data.prompt, explanation: event.data.explanation }
        setStep('prompt', 'COMPLETED', '已生成提示词', at)
        currentStep.value = 'confirm'
        break
      case 'approval.required':
        approvalId.value = event.data.approval_id
        prompt.value = { text: event.data.prompt, explanation: event.data.explanation }
        status.value = 'WAITING_APPROVAL'
        setStep('confirm', 'WAITING_APPROVAL', '确认后继续生成图像', at)
        break
      case 'image.started':
        status.value = 'RUNNING'
        setStep('confirm', 'COMPLETED', approvalSummary(decision), at)
        currentStep.value = 'generate'
        setStep('generate', 'RUNNING', '正在生成图像…', at)
        break
      case 'image.completed':
        setImage(event.data)
        setStep('generate', 'COMPLETED', '已生成图像', at)
        currentStep.value = 'final'
        break
      case 'message.started':
        setStep('final', 'RUNNING', '正在发送最终回复…', at)
        break
      case 'message.delta':
        break
      case 'message.completed':
        finalResponse.value = event.data.text
        setStep('final', 'COMPLETED', '已发送最终回复', at)
        break
      case 'run.completed':
        status.value = event.data.status
        if (status.value === 'REJECTED') skipAfterRejection(at)
        break
      case 'error':
        error.value = event.data.message
        break
      case 'run.failed':
        status.value = event.data.status
        error.value = event.data.error
        setStep(currentStep.value, 'FAILED', event.data.error, at)
        break
      case 'run.cancelled':
        status.value = 'CANCELLED'
        skipAfterCancellation(at)
        break
    }
  }

  function restore(snapshot: RunSnapshot) {
    runId.value = snapshot.run_id
    status.value = snapshot.status
    currentStep.value = stepIds[snapshot.current_step]
    searchResults.value = snapshot.search_results
    prompt.value = snapshot.prompt === null
      ? undefined
      : { text: snapshot.prompt, explanation: snapshot.prompt_explanation ?? '' }
    approvalId.value = snapshot.approval_id ?? undefined
    generatedImage.value = snapshot.generated_image ? toGeneratedImage(snapshot.generated_image) : undefined
    finalResponse.value = snapshot.final_response ?? undefined
    error.value = snapshot.error ?? ''

    const at = new Date(snapshot.updated_at)
    const index = steps.value.findIndex((step) => step.id === currentStep.value)
    const outcomes = [
      { done: index > 0 || searchResults.value.length > 0 || prompt.value !== undefined,
        summary: `找到 ${searchResults.value.length} 条参考` },
      { done: prompt.value !== undefined, summary: '已生成提示词' },
      { done: snapshot.approval_decision !== null || index > 2,
        summary: approvalSummary(snapshot.approval_decision) },
      { done: generatedImage.value !== undefined, summary: '已生成图像' },
      { done: snapshot.status === 'COMPLETED' && finalResponse.value !== undefined,
        summary: '已发送最终回复' },
    ]

    for (const [position, step] of steps.value.entries()) {
      const { done, summary } = outcomes[position]!
      if (position === index && snapshot.status === 'FAILED') {
        setStep(step.id, 'FAILED', snapshot.error || '任务执行失败', at)
      } else if (done) {
        setStep(step.id, 'COMPLETED', summary, position === index ? at : undefined)
      } else if (position === index && snapshot.status === 'RUNNING') {
        setStep(step.id, 'RUNNING', undefined, at)
      } else {
        setStep(step.id, 'PENDING')
      }
    }

    if (snapshot.status === 'WAITING_APPROVAL') {
      setStep('confirm', 'WAITING_APPROVAL', '确认后继续生成图像', at)
    } else if (snapshot.status === 'REJECTED') {
      skipAfterRejection(at)
    } else if (snapshot.status === 'CANCELLED') {
      skipAfterCancellation(at)
    }
  }

  function reset() {
    runId.value = ''
    status.value = 'IDLE'
    currentStep.value = 'search'
    steps.value = freshSteps()
    searchResults.value = []
    prompt.value = undefined
    approvalId.value = undefined
    generatedImage.value = undefined
    finalResponse.value = undefined
    error.value = ''
  }

  return {
    runId, status, steps, searchResults, prompt, approvalId, generatedImage, finalResponse, error,
    completedCount, apply, restore, reset,
  }
}
