import type { RunApi } from '../api/runApi'
import type { PromptDetails, SearchResult, StepId, StepStatus } from '../types/agent'
import type { RunUpdate } from '../types/events'
import cityImageUrl from './future-city.png'

export const demoMessage = '帮我生成一张黄昏时分的未来科技城市图片，带一点电影感。'

export const suggestions = [
  { title: '未来科技城市', message: demoMessage },
  { title: '赛博朋克海报', message: '帮我设计一张赛博朋克风格的海报。' },
  { title: '科幻机器人', message: '帮我生成一张科幻风格的机器人图片。' },
]

const references: SearchResult[] = [
  { title: '未来都市建筑', description: '玻璃幕墙、立体交通与城市天际线。', url: 'https://unsplash.com/s/photos/futuristic-city' },
  { title: '电影感光影', description: '蓝紫色暮光与暖色灯光的对比。', url: 'https://www.pexels.com/search/city%20at%20dusk/' },
  { title: '科幻城市概念设计', description: '街景构图、纵深和环境细节。', url: 'https://www.artstation.com/search?sort_by=relevance&query=futuristic%20city' },
]

const demoPrompt: PromptDetails = {
  text: '黄昏时分的未来科技城市，玻璃摩天大楼与高架轨道，雨后街面倒映金色灯光，蓝紫暮色与暖橙夕阳相衬，街道中轴构图，电影感广角镜头。',
  explanation: '结合城市建筑、电影光影与科幻街景三类参考，补充了构图、光线和材质细节。',
}

const opening = '收到。我会先收集视觉参考，再整理提示词给你确认。'
const finalText = '演示已完成。图中以暖橙夕阳为视觉中心，玻璃建筑与雨后街景呈现了未来都市的电影感。'
const sampleText = '演示已完成。下方是本地示例图，已确认的提示词可在工作流中查看。'

function step(id: StepId, status: StepStatus, summary?: string): RunUpdate {
  return { kind: 'step', id, status, summary }
}

function wait(ms: number, signal: AbortSignal) {
  signal.throwIfAborted()

  return new Promise<void>((resolve, reject) => {
    const timer = window.setTimeout(() => {
      signal.removeEventListener('abort', abort)
      resolve()
    }, ms)

    function abort() {
      window.clearTimeout(timer)
      reject(signal.reason)
    }

    signal.addEventListener('abort', abort, { once: true })
  })
}

function image(prompt: string): RunUpdate {
  return {
    kind: 'image',
    image: {
      url: cityImageUrl,
      name: '未来城市 · 黄昏',
      alt: '黄昏时分，玻璃建筑和高架轨道围绕一条倒映橙色夕阳的未来城市街道',
      prompt,
      isDemo: true,
    },
  }
}

const searchUpdates: RunUpdate[] = [
  { kind: 'search', results: references },
  step('search', 'COMPLETED', '找到 3 条演示参考'),
]

export const demoUpdates: RunUpdate[] = [
  { kind: 'message', text: opening },
  ...searchUpdates,
  { kind: 'prompt', prompt: demoPrompt },
  step('prompt', 'COMPLETED', '已整理场景、构图与光线'),
  step('confirm', 'COMPLETED', '提示词已通过'),
  image(demoPrompt.text),
  step('generate', 'COMPLETED', '已生成 1 张示例图像'),
  { kind: 'text', text: finalText },
  { kind: 'text-complete' },
  step('final', 'COMPLETED', '已发送最终回复'),
  { kind: 'status', status: 'COMPLETED' },
]

export const mockRunApi: RunApi = {
  async *createRun(message, signal) {
    yield { kind: 'message', text: opening }
    yield step('search', 'RUNNING', '正在整理演示参考…')
    await wait(650, signal)
    yield* searchUpdates
    yield step('prompt', 'RUNNING', '正在整理提示词…')
    await wait(500, signal)

    const prompt = message === demoMessage ? demoPrompt : {
      text: `${message}\n画面主体清晰，构图具有层次，使用细腻的材质与电影感光影。`,
      explanation: '根据你的需求补充构图、材质和光影描述。演示将使用固定参考和示例图像。',
    }
    yield { kind: 'prompt', prompt }
    yield step('prompt', 'COMPLETED', '已整理场景、构图与光线')
    yield step('confirm', 'WAITING_APPROVAL', '确认后继续生成图像')
    yield { kind: 'status', status: 'WAITING_APPROVAL' }
  },

  async *resumeRun(approval, prompt, signal) {
    await wait(280, signal)

    if (approval.decision === 'reject') {
      yield step('confirm', 'COMPLETED', '已拒绝提示词')
      yield step('generate', 'SKIPPED', '任务已结束')
      yield step('final', 'SKIPPED', '任务已结束')
      yield { kind: 'message', text: '已拒绝这次提示词，任务已结束。' }
      yield { kind: 'status', status: 'REJECTED' }
      return
    }

    yield { kind: 'status', status: 'RUNNING' }
    const approvedText = approval.edited_prompt ?? prompt.text
    yield step('confirm', 'COMPLETED', approval.decision === 'edit_approve' ? '已使用修改后的提示词' : '提示词已通过')
    yield step('generate', 'RUNNING', '正在准备示例图像…')
    await wait(750, signal)
    yield image(approvedText)
    yield step('generate', 'COMPLETED', '已生成 1 张示例图像')
    yield step('final', 'RUNNING', '正在发送最终回复…')

    const reply = approvedText === demoPrompt.text ? finalText : sampleText
    for (const chunk of reply.match(/.{1,3}/gu) ?? []) {
      yield { kind: 'text', text: chunk }
      await wait(28, signal)
    }

    yield { kind: 'text-complete' }
    yield step('final', 'COMPLETED', '已发送最终回复')
    yield { kind: 'status', status: 'COMPLETED' }
  },
}
