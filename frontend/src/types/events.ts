import type { SearchResult } from './agent'
import type { ImagePayload } from './run'

interface EventData {
  'run.started': { status: 'RUNNING' }
  'search.started': Record<string, never>
  'search.completed': { search_results: SearchResult[] }
  'prompt.generated': { prompt: string; explanation: string }
  'approval.required': { approval_id: string; prompt: string; explanation: string }
  'image.started': Record<string, never>
  'image.completed': ImagePayload
  'message.started': Record<string, never>
  'message.delta': { delta: string }
  'message.completed': { text: string }
  'run.completed': { status: 'COMPLETED' | 'REJECTED' }
  'run.failed': { status: 'FAILED'; error: string }
  'run.cancelled': { status: 'CANCELLED' }
  error: { code: string; message: string }
}

export type RunEvent = {
  [Name in keyof EventData]: {
    event: Name
    run_id: string
    seq: number
    timestamp: number
    data: EventData[Name]
  }
}[keyof EventData]
