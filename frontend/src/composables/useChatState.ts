import { ref } from 'vue'
import type { ChatEntry, GeneratedImage } from '../types/agent'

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

  function markCancelled(at: Date) {
    const message = response(at)
    message.text = message.text ? `${message.text}\n\n任务已取消。` : '任务已取消。'
    message.streaming = false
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
    draft, messages, beginRun, restoreDraft, addImage, startResponse, appendText, setResponse, pauseResponse, markCancelled, reset,
  }
}
