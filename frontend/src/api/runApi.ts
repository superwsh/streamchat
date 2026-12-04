import type { PromptDetails } from '../types/agent'
import type { RunUpdate } from '../types/events'
import type { ApprovalRequest } from '../types/run'

/** Workflow data source consumed by the UI. */
export interface RunApi {
  createRun(message: string, signal: AbortSignal): AsyncIterable<RunUpdate>
  resumeRun(approval: ApprovalRequest, prompt: PromptDetails, signal: AbortSignal): AsyncIterable<RunUpdate>
}
