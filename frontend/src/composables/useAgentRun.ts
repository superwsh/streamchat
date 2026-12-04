import { computed, inject, onScopeDispose, provide, ref } from 'vue'
import type { InjectionKey } from 'vue'
import type { RunApi } from '../api/runApi'
import type { RunUpdate } from '../types/events'
import type { ApprovalRequest } from '../types/run'
import { useChatState } from './useChatState'
import { useWorkflowState } from './useWorkflowState'

function createAgentRun(api: RunApi, initialMessage: string, initialUpdates: RunUpdate[]) {
  const chat = useChatState()
  const workflow = useWorkflowState()
  const approving = ref(false)
  const approvalError = ref('')
  let controller: AbortController | undefined
  let runNumber = 0

  const busy = computed(() => workflow.status.value === 'RUNNING')
  const awaitingApproval = computed(() => workflow.status.value === 'WAITING_APPROVAL')
  const canReset = computed(() => !awaitingApproval.value && !approving.value)

  function startRun(message: string, at: Date) {
    workflow.reset()
    workflow.runId.value = `RUN-${String(++runNumber).padStart(3, '0')}`
    workflow.status.value = 'RUNNING'
    chat.addMessage('user', message, at)
  }

  function apply(update: RunUpdate, at = new Date()) {
    workflow.apply(update, at)

    switch (update.kind) {
      case 'status':
        if (update.status !== 'WAITING_APPROVAL') approving.value = false
        break
      case 'message':
        chat.addMessage('agent', update.text, at)
        break
      case 'text':
        chat.appendText(update.text, at)
        break
      case 'text-complete':
        chat.finishResponse()
        break
      case 'image':
        chat.addImage(update.image, at)
        break
    }
  }

  const demoTime = new Date()
  demoTime.setHours(10, 42, 0, 0)
  startRun(initialMessage, demoTime)
  for (const update of initialUpdates) apply(update, demoTime)

  async function consume(source: (signal: AbortSignal) => AsyncIterable<RunUpdate>, isApproval = false) {
    const request = new AbortController()
    controller = request

    try {
      for await (const update of source(request.signal)) {
        if (request.signal.aborted) break
        apply(update)
      }
    } catch {
      if (request.signal.aborted) return
      if (isApproval && awaitingApproval.value) {
        approvalError.value = '提交确认失败，请重试。'
        return
      }

      const currentStep = workflow.steps.value.find((step) => step.status === 'RUNNING')
      if (currentStep) apply({ kind: 'step', id: currentStep.id, status: 'FAILED', summary: '任务执行失败' })
      workflow.status.value = 'FAILED'
      chat.finishResponse()
      chat.addMessage('agent', '任务执行失败。你可以重新发送需求再试一次。', new Date())
    } finally {
      if (controller === request) {
        controller = undefined
        approving.value = false
      }
    }
  }

  async function send(message: string) {
    const text = message.trim()
    if (!text || busy.value || awaitingApproval.value || approving.value) return

    chat.draft.value = ''
    approvalError.value = ''
    startRun(text, new Date())
    await consume((signal) => api.createRun(text, signal))
  }

  async function approve(approval: ApprovalRequest) {
    const prompt = workflow.prompt.value
    if (!prompt || !awaitingApproval.value || approving.value) return
    if (approval.decision === 'edit_approve' && !approval.edited_prompt.trim()) return

    approving.value = true
    approvalError.value = ''
    await consume((signal) => api.resumeRun(approval, prompt, signal), true)
  }

  function newRun() {
    if (!canReset.value) return

    controller?.abort()
    controller = undefined
    approvalError.value = ''
    workflow.reset()
    chat.reset()
  }

  onScopeDispose(() => controller?.abort())

  return { chat, workflow, busy, awaitingApproval, approving, approvalError, canReset, send, approve, newRun }
}

const agentRunKey: InjectionKey<ReturnType<typeof createAgentRun>> = Symbol('agent workflow')

export function provideAgentRun(api: RunApi, initialMessage: string, initialUpdates: RunUpdate[]) {
  provide(agentRunKey, createAgentRun(api, initialMessage, initialUpdates))
}

export function useAgentRun() {
  const run = inject(agentRunKey)
  if (!run) throw new Error('Agent workflow provider is missing.')
  return run
}
