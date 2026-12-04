import { request } from './http'
import type { SearchResult } from '../types/agent'
import type { RunEvent } from '../types/events'
import type { ImagePayload, RunSnapshot, ApprovalRequest } from '../types/run'
import type { SseFrame } from '../utils/sseParser'

export class RunProtocolError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'RunProtocolError'
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isHttpUrl(value: unknown, allowRelative = false) {
  if (typeof value !== 'string' || !value.trim()) return false
  try {
    const { protocol } = new URL(value, allowRelative ? 'https://example.invalid' : undefined)
    return protocol === 'http:' || protocol === 'https:'
  } catch {
    return false
  }
}

function isSearchResults(value: unknown): value is SearchResult[] {
  return Array.isArray(value) && value.every((result: unknown) =>
    isRecord(result) && typeof result.title === 'string' &&
    typeof result.description === 'string' && isHttpUrl(result.url),
  )
}

function isImage(value: unknown): value is ImagePayload {
  return isRecord(value) && typeof value.image_id === 'string' &&
    isHttpUrl(value.image_url, true) && typeof value.prompt === 'string' &&
    typeof value.mime_type === 'string' &&
    [value.width, value.height].every((dimension) =>
      typeof dimension === 'number' && Number.isSafeInteger(dimension) && dimension > 0,
    )
}

function validEventData(event: string, data: Record<string, unknown>) {
  switch (event) {
    case 'run.started': return data.status === 'RUNNING'
    case 'search.started':
    case 'image.started':
    case 'message.started': return true
    case 'search.completed': return isSearchResults(data.search_results)
    case 'approval.required':
      return typeof data.approval_id === 'string' &&
        typeof data.prompt === 'string' && typeof data.explanation === 'string'
    case 'prompt.generated':
      return typeof data.prompt === 'string' && typeof data.explanation === 'string'
    case 'image.completed': return isImage(data)
    case 'message.delta': return typeof data.delta === 'string'
    case 'message.completed': return typeof data.text === 'string'
    case 'run.completed': return data.status === 'COMPLETED' || data.status === 'REJECTED'
    case 'run.failed': return data.status === 'FAILED' && typeof data.error === 'string'
    case 'run.cancelled': return data.status === 'CANCELLED'
    case 'error': return typeof data.code === 'string' && typeof data.message === 'string'
    default: return false
  }
}

export function decodeRunEvent(frame: SseFrame): RunEvent {
  let payload: unknown
  try {
    payload = JSON.parse(frame.data)
  } catch {
    throw new RunProtocolError('Invalid SSE JSON')
  }

  if (!isRecord(payload) || payload.event !== frame.event ||
      typeof payload.run_id !== 'string' || !payload.run_id ||
      typeof payload.seq !== 'number' || !Number.isSafeInteger(payload.seq) || payload.seq < 1 ||
      typeof payload.timestamp !== 'number' || !Number.isFinite(new Date(payload.timestamp).getTime()) ||
      !isRecord(payload.data) || !validEventData(frame.event, payload.data)) {
    throw new RunProtocolError('Invalid SSE event')
  }
  return payload as RunEvent
}

const statuses = ['RUNNING', 'WAITING_APPROVAL', 'COMPLETED', 'REJECTED', 'FAILED', 'CANCELLED']
const steps = ['search', 'prompt', 'approval', 'generate_image', 'final_response']
const decisions = ['approve', 'edit_approve', 'reject']

function isRunSnapshot(value: unknown): value is RunSnapshot {
  return isRecord(value) &&
    typeof value.run_id === 'string' && typeof value.user_input === 'string' &&
    typeof value.status === 'string' && statuses.includes(value.status) &&
    typeof value.current_step === 'string' && steps.includes(value.current_step) &&
    isSearchResults(value.search_results) &&
    [value.prompt, value.prompt_explanation, value.approval_id, value.final_response, value.partial_response, value.error]
      .every((field) => field === null || typeof field === 'string') &&
    (value.approval_decision === null ||
      (typeof value.approval_decision === 'string' && decisions.includes(value.approval_decision))) &&
    (value.generated_image === null || isImage(value.generated_image)) &&
    [value.created_at, value.updated_at]
      .every((field) => typeof field === 'string' && Number.isFinite(Date.parse(field)))
}

async function streamRequest(path: string, init: RequestInit, signal: AbortSignal) {
  const connection = new AbortController()
  const timer = window.setTimeout(() => {
    connection.abort(new DOMException('SSE response headers timed out', 'TimeoutError'))
  }, 12000)

  try {
    return await request(path, {
      ...init,
      signal: AbortSignal.any([signal, connection.signal]),
    })
  } finally {
    window.clearTimeout(timer)
  }
}

function post(path: string, body: object, signal: AbortSignal) {
  return streamRequest(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify(body),
  }, signal)
}

function runPath(runId: string) {
  return `/api/runs/${encodeURIComponent(runId)}`
}

export function createRun(message: string, conversationId: string, signal: AbortSignal) {
  return post('/api/runs', { message, conversation_id: conversationId }, signal)
}

export async function fetchConversation(conversationId: string, signal: AbortSignal): Promise<RunSnapshot[]> {
  const querySignal = AbortSignal.any([signal, AbortSignal.timeout(8000)])
  const response = await request(`/api/conversations/${encodeURIComponent(conversationId)}/runs`, {
    headers: { Accept: 'application/json' },
    cache: 'no-store',
    signal: querySignal,
  })
  const payload: unknown = await response.json().catch(() => null)
  querySignal.throwIfAborted()
  if (!Array.isArray(payload) || !payload.every(isRunSnapshot)) {
    throw new RunProtocolError('Invalid conversation history')
  }
  return payload
}

export function resumeRun(runId: string, approval: ApprovalRequest, signal: AbortSignal) {
  return post(`${runPath(runId)}/resume`, approval, signal)
}

export function replayRun(runId: string, after: number, signal: AbortSignal) {
  return streamRequest(`${runPath(runId)}/events?after=${after}`, {
    headers: { Accept: 'text/event-stream' },
    cache: 'no-store',
  }, signal)
}

export async function cancelRun(runId: string) {
  const response = await request(`${runPath(runId)}/cancel`, {
    method: 'POST',
    signal: AbortSignal.timeout(12000),
  })
  const payload: unknown = await response.json()
  if (!isRunSnapshot(payload) || payload.run_id !== runId) {
    throw new RunProtocolError('Invalid cancellation snapshot')
  }
  return payload
}

export async function fetchRun(runId: string, signal: AbortSignal) {
  const querySignal = AbortSignal.any([signal, AbortSignal.timeout(8000)])
  const response = await request(runPath(runId), {
    headers: { Accept: 'application/json' },
    cache: 'no-store',
    signal: querySignal,
  })
  const payload: unknown = await response.json().catch(() => null)
  querySignal.throwIfAborted()
  if (!isRunSnapshot(payload) || payload.run_id !== runId) {
    throw new RunProtocolError('Invalid run snapshot')
  }
  return payload
}
