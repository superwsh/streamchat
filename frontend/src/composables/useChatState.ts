import { ref } from 'vue'
import { toGeneratedImage } from '../api/imageApi'
import type { ChatEntry, GeneratedImage } from '../types/agent'
import type { RunSnapshot } from '../types/run'

export function useChatState() {
  const draft = ref('')
  const messages = ref<ChatEntry[]>([])
  let responseId: string | undefined
  let nextId = 0

  function addMessage(role: ChatEntry['role'], text: string, at: Date) {
    const message: ChatEntry = { id: String(++nextId), role, text, at }
    messages.value.push(message)
    return message.id
  }

  function response(at: Date) {
    responseId ??= addMessage('agent', '', at)
    return messages.value.find((message) => message.id === responseId)!
  }

  function addImage(image: GeneratedImage, at: Date) {
    const message = response(at)
    if (message.image?.url !== image.url) message.image = image
  }

  function appendText(text: string, at: Date) {
    const message = response(at)
    message.text += text
    message.streaming = true
  }

  function startResponse(at: Date) {
    response(at).streaming = true
  }

  function setResponse(text: string, at: Date) {
    const message = response(at)
    message.text = text
    message.streaming = false
  }

  function pauseResponse() {
    const message = messages.value.find((entry) => entry.id === responseId)
    if (message) message.streaming = false
  }

  function appendOutcome(text: string, at: Date) {
    const message = response(at)
    message.text = [message.text, text].filter(Boolean).join('\n\n')
    message.streaming = false
  }

  function restoreResponse(snapshot: RunSnapshot) {
    const at = new Date(snapshot.updated_at)
    if (snapshot.generated_image) addImage(toGeneratedImage(snapshot.generated_image), at)
    const outcome = snapshot.status === 'CANCELLED' ? '任务已取消。'
      : snapshot.status === 'REJECTED' ? '已拒绝这次提示词，任务已结束。'
        : snapshot.status === 'FAILED' ? snapshot.error || '任务执行失败。' : ''
    const text = [snapshot.final_response ?? snapshot.partial_response, outcome].filter(Boolean).join('\n\n')
    if (text) setResponse(text, at)
  }

  function restoreConversation(runs: RunSnapshot[]) {
    reset()
    for (const run of runs) {
      beginRun(run.user_input, new Date(run.created_at))
      restoreResponse(run)
    }
  }

  function beginRun(text: string, at: Date) {
    pauseResponse()
    responseId = undefined
    return addMessage('user', text, at)
  }

  function restoreDraft(messageId: string, text: string) {
    if (messages.value.at(-1)?.id === messageId) messages.value.pop()
    draft.value = text
  }

  function reset() {
    draft.value = ''
    messages.value = []
    responseId = undefined
  }

  return {
    draft, messages, beginRun, restoreDraft, addImage, startResponse, appendText, setResponse, pauseResponse,
    appendOutcome, restoreResponse, restoreConversation, reset,
  }
}
