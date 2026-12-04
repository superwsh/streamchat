import { computed, inject, onMounted, onScopeDispose, provide, ref } from 'vue'
import type { InjectionKey } from 'vue'
import { apiBaseUrl, HttpError } from '../api/http'
import { createRun, fetchRun, resumeRun, RunProtocolError } from '../api/runApi'
import type { RunEvent } from '../types/events'
import type { ApprovalRequest, RunSnapshot } from '../types/run'
import { useChatState } from './useChatState'
import { useSse } from './useSse'
import { useWorkflowState } from './useWorkflowState'

const storageKey = `streamchat.runId:${apiBaseUrl}`
const restoreInterval = 1500

function savedRunId() {
  try {
    return localStorage.getItem(storageKey) ?? ''
  } catch {
    return ''
  }
}

function saveRunId(id: string) {
  try {
    localStorage.setItem(storageKey, id)
  } catch {
    // Live runs still work when storage is unavailable.
  }
}

function forgetRunId(id: string) {
  try {
    if (savedRunId() === id) localStorage.removeItem(storageKey)
  } catch {
    // Storage does not control the active view.
  }
}

function requestError(error: unknown) {
  if (error instanceof HttpError && error.status === 422) {
    return '输入未通过服务端验证，请检查文本后重试。'
  }
  if (error instanceof RunProtocolError) return '无法读取服务端返回的任务数据。'
  if (error instanceof HttpError) return `服务端请求失败（HTTP ${error.status}）。`
  return '无法连接后端，请检查服务是否已启动。'
}

function createAgentRun() {
  const chat = useChatState()
  const workflow = useWorkflowState()
  const sse = useSse()
  const pending = ref(false)
  const approving = ref(false)
  const approvalError = ref('')
  const connectionError = ref('')
  const connection = ref<'idle' | 'online' | 'offline'>('idle')
  const needsSync = ref(false)
  let controller: AbortController | undefined
  let pollTimer: number | undefined

  const awaitingApproval = computed(() => workflow.status.value === 'WAITING_APPROVAL')
  const busy = computed(() => (pending.value && !awaitingApproval.value) || workflow.status.value === 'RUNNING')
  const canReset = computed(() => !approving.value && (!awaitingApproval.value || needsSync.value))
  const approvalBlocked = computed(() => pending.value || needsSync.value)

  function beginRequest() {
    window.clearTimeout(pollTimer)
    const request = new AbortController()
    controller = request
    pending.value = true
    return request
  }

  function isCurrent(request: AbortController) {
    return controller === request && !request.signal.aborted
  }

  function endRequest(request: AbortController) {
    if (!isCurrent(request)) return
    controller = undefined
    pending.value = false
    approving.value = false
  }

  function cancelRequest() {
    window.clearTimeout(pollTimer)
    controller?.abort()
    controller = undefined
    pending.value = false
    approving.value = false
  }

  function apply(event: RunEvent, approval?: ApprovalRequest) {
    workflow.apply(event, approval?.decision)
    const at = new Date(event.timestamp)

    switch (event.event) {
      case 'run.started':
        saveRunId(event.run_id)
        break
      case 'image.started':
        approving.value = false
        break
      case 'image.completed':
        if (workflow.generatedImage.value) chat.addImage(workflow.generatedImage.value, at)
        break
      case 'message.started':
        chat.startResponse(at)
        break
      case 'message.delta':
        chat.appendText(event.data.delta, at)
        break
      case 'message.completed':
        chat.setResponse(event.data.text, at)
        break
      case 'run.completed':
        chat.pauseResponse()
        if (event.data.status === 'REJECTED') chat.setResponse('已拒绝这次提示词，任务已结束。', at)
        break
      case 'run.failed':
        chat.pauseResponse()
        break
    }
  }

  function applySnapshot(snapshot: RunSnapshot) {
    const at = new Date(snapshot.updated_at)
    if (!chat.messages.value.length) chat.beginRun(snapshot.user_input, new Date(snapshot.created_at))
    workflow.restore(snapshot)
    if (workflow.generatedImage.value) chat.addImage(workflow.generatedImage.value, at)
    if (snapshot.final_response !== null) chat.setResponse(snapshot.final_response, at)
    if (snapshot.status === 'REJECTED') chat.setResponse('已拒绝这次提示词，任务已结束。', at)
  }

  async function syncSnapshot(request: AbortController, resumeInterrupted = false) {
    const id = workflow.runId.value
    try {
      const snapshot = await fetchRun(id, request.signal)
      if (!isCurrent(request)) return

      applySnapshot(snapshot)
      needsSync.value = false
      connectionError.value = ''
      approvalError.value = resumeInterrupted && snapshot.status === 'WAITING_APPROVAL'
        ? '服务端仍在等待确认，请重试。'
        : ''
      connection.value = 'online'

      if (snapshot.status === 'RUNNING') {
        pollTimer = window.setTimeout(() => { void refreshRun() }, restoreInterval)
      }
    } catch (error) {
      if (!isCurrent(request)) return
      connection.value = error instanceof HttpError ? 'online' : 'offline'
      if (error instanceof HttpError && error.status === 404) {
        forgetRunId(id)
        workflow.reset()
        needsSync.value = false
        connectionError.value = '服务端找不到此任务，可以创建新任务。'
        return
      }
      needsSync.value = true
      connectionError.value = `任务状态暂时无法确认。${requestError(error)}`
    }
  }

  async function refreshRun() {
    if (!workflow.runId.value || pending.value) return
    const request = beginRequest()
    try {
      await syncSnapshot(request)
    } finally {
      endRequest(request)
    }
  }

  async function consume(input: string | ApprovalRequest) {
    const request = beginRequest()
    const approval = typeof input === 'string' ? undefined : input
    let reachedBoundary = false

    try {
      const response = typeof input === 'string'
        ? await createRun(input, request.signal)
        : await resumeRun(workflow.runId.value, input, request.signal)
      if (!isCurrent(request)) return
      connection.value = 'online'

      for await (const event of sse.read(response, request.signal)) {
        if (!isCurrent(request)) return
        const id = workflow.runId.value
        if (id ? event.run_id !== id || event.event === 'run.started' : event.event !== 'run.started') {
          throw new RunProtocolError('Unexpected SSE run ID or start event')
        }

        apply(event, approval)
        if (event.event === 'approval.required' || event.event === 'run.completed' || event.event === 'run.failed') {
          reachedBoundary = true
          break
        }
      }

      if (!reachedBoundary) throw new RunProtocolError('SSE disconnected before a workflow boundary')
    } catch (error) {
      if (!isCurrent(request)) return
      chat.pauseResponse()

      if (approval && error instanceof HttpError && error.status === 422) {
        connection.value = 'online'
        approvalError.value = requestError(error)
      } else if (workflow.runId.value) {
        needsSync.value = true
        connectionError.value = '正在查询服务端保存的任务状态…'
        await syncSnapshot(request, Boolean(approval))
      } else {
        connection.value = error instanceof HttpError ? 'online' : 'offline'
        connectionError.value = error instanceof HttpError
          ? requestError(error)
          : `未能取得任务 ID。${requestError(error)}`
        if (typeof input === 'string') chat.draft.value = input
      }
    } finally {
      endRequest(request)
    }
  }

  async function send(message: string) {
    const text = message.trim()
    if (!text || pending.value || busy.value || awaitingApproval.value) return

    forgetRunId(workflow.runId.value)
    workflow.reset()
    chat.draft.value = ''
    chat.beginRun(text, new Date())
    approvalError.value = ''
    connectionError.value = ''
    needsSync.value = false

    await consume(text)
  }

  async function approve(approval: ApprovalRequest) {
    const id = workflow.runId.value
    if (!id || !workflow.approvalId.value || !awaitingApproval.value || approvalBlocked.value) return
    if (approval.decision === 'edit_approve' && !approval.edited_prompt.trim()) return

    approving.value = true
    approvalError.value = ''
    await consume(approval)
  }

  function newRun() {
    if (!canReset.value) return

    cancelRequest()
    forgetRunId(workflow.runId.value)
    approvalError.value = ''
    connectionError.value = ''
    needsSync.value = false
    workflow.reset()
    chat.reset()
  }

  onMounted(() => {
    const id = savedRunId()
    if (id) {
      workflow.runId.value = id
      void refreshRun()
    }
  })
  onScopeDispose(cancelRequest)

  return {
    chat, workflow, busy, awaitingApproval, approvalBlocked, approving, approvalError, connectionError,
    connection, pending, needsSync, canReset, send, approve, newRun, refreshRun,
  }
}

const agentRunKey: InjectionKey<ReturnType<typeof createAgentRun>> = Symbol('agent workflow')

export function provideAgentRun() {
  provide(agentRunKey, createAgentRun())
}

export function useAgentRun() {
  const run = inject(agentRunKey)
  if (!run) throw new Error('Agent workflow provider is missing.')
  return run
}
