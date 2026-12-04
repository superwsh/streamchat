import { decodeRunEvent, RunProtocolError } from '../api/runApi'
import { parseSse } from '../utils/sseParser'

export function useSse() {
  async function* read(response: Response, signal: AbortSignal) {
    const contentType = response.headers.get('content-type')?.split(';', 1)[0]?.trim().toLowerCase()
    if (contentType !== 'text/event-stream' || !response.body) {
      void response.body?.cancel().catch(() => undefined)
      throw new RunProtocolError('Expected a text/event-stream response')
    }

    for await (const frame of parseSse(response.body, signal)) {
      yield decodeRunEvent(frame)
    }
  }

  return { read }
}
