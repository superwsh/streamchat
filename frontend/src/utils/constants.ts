import type { RunStatus } from '../types/run'
import type { StepStatus, WorkflowStep } from '../types/agent'

export const EXAMPLE_REQUESTS = [
  { title: '未来科技城市', message: '帮我生成一张黄昏时分的未来科技城市图片，带一点电影感。' },
  { title: '赛博朋克海报', message: '帮我设计一张赛博朋克风格的海报。' },
  { title: '科幻机器人', message: '帮我生成一张科幻风格的机器人图片。' },
] as const

export const STEP_DEFINITIONS: Pick<WorkflowStep, 'id' | 'name' | 'description'>[] = [
  { id: 'search', name: 'Search', description: '搜索相关视觉参考' },
  { id: 'prompt', name: 'Prompt', description: '整理并生成图像提示词' },
  { id: 'confirm', name: 'Confirm', description: '人工审核并确认提示词' },
  { id: 'generate', name: 'Generate Image', description: '根据确认的提示词生成图像' },
  { id: 'final', name: 'Final Response', description: '汇总任务结果并回复' },
]

export const STEP_LABELS: Record<StepStatus, string> = {
  PENDING: '待执行',
  RUNNING: '执行中',
  COMPLETED: '已完成',
  WAITING_APPROVAL: '待确认',
  FAILED: '失败',
  SKIPPED: '已跳过',
}

export const RUN_LABELS: Record<RunStatus, string> = {
  IDLE: '待开始',
  RUNNING: '进行中',
  WAITING_APPROVAL: '待确认',
  COMPLETED: '已完成',
  REJECTED: '已结束',
  CANCELLED: '已取消',
  FAILED: '失败',
}
