export type RunStatus = 'IDLE' | 'RUNNING' | 'WAITING_APPROVAL' | 'COMPLETED' | 'REJECTED' | 'FAILED'

export type ApprovalRequest =
  | { decision: 'approve' | 'reject'; edited_prompt: null }
  | { decision: 'edit_approve'; edited_prompt: string }
