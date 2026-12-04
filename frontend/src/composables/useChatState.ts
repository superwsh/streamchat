import { ref } from 'vue'
import type { ChatEntry, GeneratedImage } from '../types/agent'

export function useChatState() {
  const draft = ref('')
  const messages = ref<ChatEntry[]>([])
  const streamingId = ref<string>()
  let nextId = 0

  function addMessage(role: ChatEntry['role'], text: string, at: Date) {
    const message: ChatEntry = { id: String(++nextId), role, text, at }
    messages.value.push(message)
    return message.id
  }

  function response(at: Date) {
    streamingId.value ??= addMessage('agent', '', at)
    return messages.value.find((message) => message.id === streamingId.value)!
  }

  function addImage(image: GeneratedImage, at: Date) {
    response(at).image = image
  }

  function appendText(text: string, at: Date) {
    const message = response(at)
    message.text += text
    message.streaming = true
  }

  function finishResponse() {
    const message = messages.value.find((entry) => entry.id === streamingId.value)
    if (message) message.streaming = false
    streamingId.value = undefined
  }

  function reset() {
    draft.value = ''
    messages.value = []
    streamingId.value = undefined
  }

  return { draft, messages, addMessage, addImage, appendText, finishResponse, reset }
}
