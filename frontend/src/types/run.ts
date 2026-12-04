import type { SearchResult } from './agent'

export type ServerRunStatus = 'RUNNING' | 'WAITING_APPROVAL' | 'COMPLETED' | 'REJECTED' | 'FAILED' | 'CANCELLED'
export type RunStatus = 'IDLE' | ServerRunStatus
export type BackendStep = 'search' | 'prompt' | 'approval' | 'generate_image' | 'final_response'

export type ApprovalRequest = (
  | { decision: 'approve' | 'reject'; edited_prompt: null }
  | { decision: 'edit_approve'; edited_prompt: string }
) & { simulate_image_failure?: boolean }

export interface ImagePayload {
  image_id: string
  image_url: string
  prompt: string
  mime_type: string
  width: number
  height: number
}

export interface RunSnapshot {
  run_id: string
  user_input: string
  status: ServerRunStatus
  current_step: BackendStep
  search_results: SearchResult[]
  prompt: string | null
  prompt_explanation: string | null
  approval_id: string | null
  approval_decision: ApprovalRequest['decision'] | null
  generated_image: ImagePayload | null
  final_response: string | null
  partial_response: string | null
  error: string | null
  created_at: string
  updated_at: string
}
