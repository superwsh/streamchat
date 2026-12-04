export interface SseFrame {
  event: string
  data: string
}

export class SseIdleTimeout extends Error {
  constructor() {
    super('SSE stream stopped sending data')
  }
}

/** Decode SSE lines independently of the boundaries of the HTTP body chunks. */
export async function* parseSse(
  body: ReadableStream<Uint8Array>,
  signal: AbortSignal,
  idleTimeout = 45000,
): AsyncGenerator<SseFrame> {
  const reader = body.getReader()
  const decoder = new TextDecoder('utf-8', { fatal: true })
  const cancelReader = () => { void reader.cancel().catch(() => undefined) }
  signal.addEventListener('abort', cancelReader, { once: true })

  let line = ''
  let event = ''
  let data: string[] = []
  let skipLf = false
  let ended = false
  let timedOut = false
  let idleTimer: ReturnType<typeof setTimeout> | undefined

  try {
    while (!ended) {
      signal.throwIfAborted()
      // Heartbeat bytes keep the same deadline alive as business frames.
      idleTimer = setTimeout(() => {
        timedOut = true
        cancelReader()
      }, idleTimeout)
      const chunk = await reader.read()
      clearTimeout(idleTimer)
      signal.throwIfAborted()
      if (timedOut) throw new SseIdleTimeout()
      ended = chunk.done === true
      const text = decoder.decode(chunk.value, { stream: !ended })
      let start = 0

      for (let index = 0; index < text.length; index++) {
        const character = text[index]
        if (skipLf) {
          skipLf = false
          if (character === '\n') {
            start = index + 1
            continue
          }
        }

        if (character !== '\r' && character !== '\n') continue
        line += text.slice(start, index)
        start = index + 1
        skipLf = character === '\r'

        if (line === '') {
          const frame = data.length ? { event: event || 'message', data: data.join('\n') } : undefined
          event = ''
          data = []
          if (frame) {
            signal.throwIfAborted()
            yield frame
          }
        } else if (!line.startsWith(':')) {
          const colon = line.indexOf(':')
          const field = colon === -1 ? line : line.slice(0, colon)
          const value = colon === -1 ? '' : line.slice(colon + (line[colon + 1] === ' ' ? 2 : 1))
          if (field === 'event') event = value
          if (field === 'data') data.push(value)
        }

        line = ''
      }

      line += text.slice(start)
    }
  } finally {
    clearTimeout(idleTimer)
    signal.removeEventListener('abort', cancelReader)
    if (!ended) cancelReader()
    reader.releaseLock()
  }
}
