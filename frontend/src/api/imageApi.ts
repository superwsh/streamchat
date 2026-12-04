import { apiUrl } from './http'
import type { GeneratedImage } from '../types/agent'
import type { ImagePayload } from '../types/run'

export function toGeneratedImage(payload: ImagePayload): GeneratedImage {
  return {
    url: apiUrl(payload.image_url),
    name: '生成图像',
    alt: payload.prompt,
    prompt: payload.prompt,
    width: payload.width,
    height: payload.height,
  }
}
