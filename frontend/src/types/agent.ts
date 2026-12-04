export type StepId = 'search' | 'prompt' | 'confirm' | 'generate' | 'final'

export type StepStatus =
  | 'PENDING'
  | 'RUNNING'
  | 'COMPLETED'
  | 'WAITING_APPROVAL'
  | 'FAILED'
  | 'SKIPPED'

export interface WorkflowStep {
  id: StepId
  name: string
  description: string
  status: StepStatus
  summary?: string
  at?: Date
}

export interface SearchResult {
  title: string
  description: string
  url: string
}

export interface PromptDetails {
  text: string
  explanation: string
}

export interface GeneratedImage {
  url: string
  name: string
  alt: string
  prompt: string
  width: number
  height: number
}

export interface ChatEntry {
  id: string
  role: 'user' | 'agent'
  text: string
  at: Date
  streaming?: boolean
  image?: GeneratedImage
}
