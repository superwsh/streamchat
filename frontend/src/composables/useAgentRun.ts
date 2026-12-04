import { computed, inject, onMounted, onScopeDispose, provide, ref } from 'vue'
import type { InjectionKey } from 'vue'
import { apiBaseUrl, checkHealth, HttpError } from '../api/http'
import { cancelRun, createRun, fetchConversation, fetchRun, replayRun, resumeRun, RunProtocolError } from '../api/runApi'
import type { RunEvent } from '../types/events'
import type { ApprovalRequest, RunSnapshot } from '../types/run'
import { SseIdleTimeout } from '../utils/sseParser'
import { useChatState } from './useChatState'
import { useSse } from './useSse'
import { useWorkflowState } from './useWorkflowState'

const storageKey = `streamchat.runId:${apiBaseUrl}`
const conversationKey = `streamchat.conversationId:${apiBaseUrl}`
const restoreInterval = 1500
const maxSnapshotRetries = 2

type Submission = { message: string; messageId: string } | ApprovalRequest

function savedId(key: string) {
  try {
    return localStorage.getItem(key) ?? ''
  } catch {
    return ''
  }
}

function saveId(key: string, id: string) {
  try {
    localStorage.setItem(key, id)
  } catch {
    // Live runs still work when storage is unavailable.
  }
}

function forgetId(key: string, id: string) {
  try {
    if (savedId(key) === id) localStorage.removeItem(key)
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
  if (error instanceof SseIdleTimeout || (error instanceof DOMException && error.name === 'TimeoutError')) {
    return '等待服务端响应超时。'
  }
  return '无法连接后端，请检查服务是否已启动。'
}

function createAgentRun() {
  const chat = useChatState()
  const workflow = useWorkflowState()
  const sse = useSse()
  const pending = ref(false)
  const stopping = ref(false)
  const failNextImage = ref(false)
  const reconnecting = ref(false)
  const streamActive = ref(false)
  const pendingDecision = ref<ApprovalRequest['decision']>()
  const approving = computed(() => pendingDecision.value !== undefined)
  const approvalError = ref('')
  const connectionError = ref('')
  const connection = ref<'idle' | 'online' | 'offline'>('idle')
  const syncState = ref<'idle' | 'checking' | 'polling' | 'retry'>('idle')
  const healthProbe = new AbortController()
  let controller: AbortController | undefined
  let pollTimer: number | undefined
  let reconnectTimer: number | undefined
  let activeSubmission: Submission | undefined
  let lastSeq = 0
  let conversationId = savedId(conversationKey)

  const awaitingApproval = computed(() => workflow.status.value === 'WAITING_APPROVAL')
  const busy = computed(() => stopping.value || reconnecting.value || (pending.value && !awaitingApproval.value) || workflow.status.value === 'RUNNING')
  const syncing = computed(() => syncState.value === 'checking' || syncState.value === 'polling')
  const canRetrySync = computed(() => syncState.value === 'retry')
  const canReset = computed(() => !stopping.value && !approving.value && (!awaitingApproval.value || canRetrySync.value))
  const approvalBlocked = computed(() => stopping.value || reconnecting.value || pending.value || syncState.value !== 'idle')
  const canDisconnect = computed(() => !stopping.value && streamActive.value && !reconnecting.value && Boolean(workflow.runId.value))
  const activeRun = computed(() => Boolean(workflow.runId.value) &&
    (workflow.status.value === 'RUNNING' || awaitingApproval.value))
  const canCancel = computed(() => activeRun.value && !stopping.value)
  const lastMessage = computed(() => chat.messages.value.filter((entry) => entry.role === 'user').at(-1)?.text)
  const canResend = computed(() => Boolean(lastMessage.value) && !stopping.value && (activeRun.value || !pending.value))

  function beginRequest() {
    healthProbe.abort()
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
    streamActive.value = false
    activeSubmission = undefined
    pending.value = false
    pendingDecision.value = undefined
  }

  function cancelRequest() {
    window.clearTimeout(pollTimer)
    window.clearTimeout(reconnectTimer)
    controller?.abort()
    controller = undefined
    streamActive.value = false
    activeSubmission = undefined
    reconnecting.value = false
    pending.value = false
    pendingDecision.value = undefined
    syncState.value = 'idle'
  }

  function apply(event: RunEvent, approval?: ApprovalRequest) {
    workflow.apply(event, approval?.decision)
    const at = new Date(event.timestamp)

    switch (event.event) {
      case 'run.started':
        saveId(storageKey, event.run_id)
        break
      case 'image.started':
        if (approval?.simulate_image_failure) failNextImage.value = false
        pendingDecision.value = undefined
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
        chat.appendOutcome(event.data.error, at)
        break
      case 'run.cancelled':
        chat.appendOutcome('任务已取消。', at)
        break
    }
  }

  function applySnapshot(snapshot: RunSnapshot) {
    if (!chat.messages.value.length) chat.beginRun(snapshot.user_input, new Date(snapshot.created_at))
    workflow.restore(snapshot)
    chat.restoreResponse(snapshot)
  }

  function scheduleSnapshot(resumeInterrupted: boolean, failures: number) {
    syncState.value = 'polling'
    pollTimer = window.setTimeout(() => { void queryRun(resumeInterrupted, failures) }, restoreInterval)
  }

  async function syncSnapshot(request: AbortController, resumeInterrupted = false, failures = 0) {
    const id = workflow.runId.value
    syncState.value = 'checking'
    connectionError.value = ''
    try {
      const snapshot = await fetchRun(id, request.signal)
      if (!isCurrent(request)) return

      applySnapshot(snapshot)
      syncState.value = 'idle'
      approvalError.value = resumeInterrupted && snapshot.status === 'WAITING_APPROVAL'
        ? '服务端仍在等待确认，请重试。'
        : ''
      connection.value = 'online'

      if (snapshot.status === 'RUNNING') {
        scheduleSnapshot(resumeInterrupted, 0)
      }
    } catch (error) {
      if (!isCurrent(request)) return
      connection.value = error instanceof HttpError ? 'online' : 'offline'
      if (error instanceof HttpError && error.status === 404) {
        forgetId(storageKey, id)
        workflow.reset()
        syncState.value = 'idle'
        connectionError.value = '服务端找不到此任务，可以创建新任务。'
        return
      }
      if (failures < maxSnapshotRetries && (!(error instanceof HttpError) || error.status >= 500)) {
        scheduleSnapshot(resumeInterrupted, failures + 1)
        return
      }
      syncState.value = 'retry'
      connectionError.value = `任务状态暂时无法确认。${requestError(error)}`
    }
  }

  async function queryRun(resumeInterrupted = false, failures = 0) {
    if (!workflow.runId.value || pending.value || reconnecting.value) return
    const request = beginRequest()
    try {
      await syncSnapshot(request, resumeInterrupted, failures)
    } finally {
      endRequest(request)
    }
  }

  async function queryConversation() {
    if (!conversationId || pending.value) return
    const request = beginRequest()
    syncState.value = 'checking'
    connectionError.value = ''
    try {
      const runs = await fetchConversation(conversationId, request.signal)
      if (!isCurrent(request)) return
      chat.restoreConversation(runs)
      const latest = runs.at(-1)
      if (latest) {
        workflow.restore(latest)
        saveId(storageKey, latest.run_id)
      } else {
        forgetId(storageKey, savedId(storageKey))
        workflow.reset()
      }
      connection.value = 'online'
      syncState.value = 'idle'
      if (latest?.status === 'RUNNING') scheduleSnapshot(false, 0)
    } catch (error) {
      if (!isCurrent(request)) return
      connection.value = error instanceof HttpError ? 'online' : 'offline'
      syncState.value = 'retry'
      connectionError.value = `无法加载对话历史。 ${requestError(error)}`
    } finally {
      endRequest(request)
    }
  }

  async function consume(input: Submission, replay = false) {
    const request = beginRequest()
    const approval = 'decision' in input ? input : undefined
    activeSubmission = input
    let reachedBoundary = false
    let appliedEvent = false

    try {
      const response = replay
        ? await replayRun(workflow.runId.value, lastSeq, request.signal)
        : 'message' in input
          ? await createRun(input.message, conversationId, request.signal)
          : await resumeRun(workflow.runId.value, input, request.signal)
      if (!isCurrent(request)) return
      connection.value = 'online'
      reconnecting.value = false

      for await (const event of sse.read(response, request.signal)) {
        if (!isCurrent(request)) return
        const id = workflow.runId.value
        if (id ? event.run_id !== id : event.event !== 'run.started') {
          throw new RunProtocolError('Unexpected SSE run ID or start event')
        }
        if (event.seq <= lastSeq) continue
        if ((id && event.event === 'run.started') ||
            ((replay || appliedEvent) && event.seq !== lastSeq + 1)) {
          throw new RunProtocolError('Unexpected SSE event sequence')
        }

        apply(event, approval)
        lastSeq = event.seq
        appliedEvent = true
        streamActive.value = true
        if (event.event === 'approval.required' || event.event === 'run.completed' ||
            event.event === 'run.failed' || event.event === 'run.cancelled') {
          reachedBoundary = true
          break
        }
      }

      if (!reachedBoundary) throw new RunProtocolError('SSE disconnected before a workflow boundary')
    } catch (error) {
      if (!isCurrent(request)) return
      reconnecting.value = false
      streamActive.value = false
      chat.pauseResponse()

      if (approval && error instanceof HttpError && error.status === 422) {
        connection.value = 'online'
        approvalError.value = requestError(error)
      } else if (workflow.runId.value) {
        await syncSnapshot(request, Boolean(approval))
      } else {
        connection.value = error instanceof HttpError ? 'online' : 'offline'
        connectionError.value = error instanceof HttpError
          ? requestError(error)
          : `未能取得任务 ID。${requestError(error)}`
        if ('message' in input) chat.restoreDraft(input.messageId, input.message)
      }
    } finally {
      endRequest(request)
    }
  }

  function disconnect() {
    const input = activeSubmission
    if (!canDisconnect.value || !input) return

    cancelRequest()
    reconnecting.value = true
    connection.value = 'offline'
    reconnectTimer = window.setTimeout(() => {
      if ('decision' in input && awaitingApproval.value) pendingDecision.value = input.decision
      void consume(input, true)
    }, 3000)
  }

  async function send(message: string) {
    const text = message.trim()
    if (!text || pending.value || busy.value || awaitingApproval.value) return

    if (!conversationId) {
      conversationId = crypto.randomUUID()
      saveId(conversationKey, conversationId)
    }
    forgetId(storageKey, workflow.runId.value)
    workflow.reset()
    lastSeq = 0
    chat.draft.value = ''
    const messageId = chat.beginRun(text, new Date())
    approvalError.value = ''
    connectionError.value = ''
    syncState.value = 'idle'

    await consume({ message: text, messageId })
  }

  async function approve(approval: ApprovalRequest) {
    const id = workflow.runId.value
    if (!id || !workflow.approvalId.value || !awaitingApproval.value || approvalBlocked.value) return
    if (approval.decision === 'edit_approve' && !approval.edited_prompt.trim()) return

    pendingDecision.value = approval.decision
    approvalError.value = ''
    await consume(failNextImage.value && approval.decision !== 'reject'
      ? { ...approval, simulate_image_failure: true }
      : approval)
  }

  async function cancel() {
    if (!canCancel.value) return false
    stopping.value = true
    try {
      const snapshot = await cancelRun(workflow.runId.value)
      cancelRequest()
      applySnapshot(snapshot)
      connectionError.value = ''
      approvalError.value = ''
      connection.value = 'online'
      return true
    } catch (error) {
      connectionError.value = `取消请求未确认。${requestError(error)}`
      return false
    } finally {
      stopping.value = false
    }
  }

  async function resend() {
    const message = chat.draft.value.trim() || lastMessage.value
    if (!canResend.value || !message) return
    if (activeRun.value && !await cancel()) return
    await send(message)
  }

  function newRun() {
    if (!canReset.value) return

    cancelRequest()
    forgetId(storageKey, workflow.runId.value)
    forgetId(conversationKey, conversationId)
    conversationId = ''
    approvalError.value = ''
    connectionError.value = ''
    workflow.reset()
    lastSeq = 0
    chat.reset()
  }

  onMounted(async () => {
    if (conversationId) {
      await queryConversation()
      return
    }
    const id = savedId(storageKey)
    if (id) {
      workflow.runId.value = id
      await queryRun()
      return
    }
    try {
      const healthy = await checkHealth(healthProbe.signal)
      if (!healthProbe.signal.aborted) connection.value = healthy ? 'online' : 'offline'
    } catch {
      if (!healthProbe.signal.aborted) connection.value = 'offline'
    }
  })
  onScopeDispose(() => {
    healthProbe.abort()
    cancelRequest()
  })

  return {
    chat, workflow, busy, awaitingApproval, approvalBlocked, pendingDecision, approvalError, connectionError,
    connection, syncing, canRetrySync, canReset, send, approve, newRun,
    refreshRun: () => workflow.runId.value ? queryRun() : queryConversation(),
    canDisconnect, disconnect, reconnecting, failNextImage, approving, canResend, resend, canCancel, cancel, stopping,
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
