import type { GeneratedImage, PromptDetails, SearchResult, StepId, StepStatus } from './agent'
import type { RunStatus } from './run'

export type RunUpdate =
  | { kind: 'step'; id: StepId; status: StepStatus; summary?: string }
  | { kind: 'status'; status: RunStatus }
  | { kind: 'search'; results: SearchResult[] }
  | { kind: 'prompt'; prompt: PromptDetails }
  | { kind: 'image'; image: GeneratedImage }
  | { kind: 'message'; text: string }
  | { kind: 'text'; text: string }
  | { kind: 'text-complete' }
