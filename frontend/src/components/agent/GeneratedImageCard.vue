<script setup lang="ts">
import { ArrowUpRight, Image, ImageOff, LoaderCircle } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import type { GeneratedImage } from '../../types/agent'

const props = defineProps<{ image: GeneratedImage; compact?: boolean }>()
const state = ref<'loading' | 'ready' | 'failed'>('loading')
const attempt = ref(0)
const source = computed(() => {
  if (!attempt.value) return props.image.url
  const url = new URL(props.image.url)
  url.searchParams.set('_retry', String(attempt.value))
  return url.href
})

watch(() => props.image.url, () => {
  attempt.value = 0
  state.value = 'loading'
})

function retry() {
  attempt.value++
  state.value = 'loading'
}
</script>

<template>
  <figure class="generated-card" :class="{ 'generated-compact': compact }">
    <div v-if="state !== 'failed'" class="image-preview" :aria-busy="state === 'loading'">
      <img
        :key="source" :src="source" :alt="image.alt" :width="image.width" :height="image.height"
        :class="{ 'image-pending': state === 'loading' }" @load="state = 'ready'" @error="state = 'failed'"
      />
      <div v-if="state === 'loading'" class="image-loading" aria-hidden="true">
        <LoaderCircle class="spinner" :size="20" />正在加载图像…
      </div>
    </div>
    <div v-else class="image-fallback">
      <ImageOff :size="22" aria-hidden="true" />
      <p role="status">图片加载失败</p>
      <button class="button button-outline" type="button" @click="retry">重试图片</button>
    </div>
    <figcaption class="generated-caption">
      <span class="generated-icon"><Image :size="17" aria-hidden="true" /></span>
      <span class="generated-title">
        <strong>{{ image.name }}</strong>
        <span>{{ image.width }} × {{ image.height }} · 已完成</span>
      </span>
      <a class="image-link" :href="image.url" target="_blank" rel="noopener noreferrer" :aria-label="'打开原图：' + image.name" :title="image.url">
        <span>打开原图</span><ArrowUpRight :size="16" aria-hidden="true" />
      </a>
    </figcaption>
    <div v-if="!compact" class="generated-details">
      <h4>已确认提示词</h4>
      <p>{{ image.prompt }}</p>
      <a :href="image.url" target="_blank" rel="noopener noreferrer">{{ image.url }}</a>
    </div>
  </figure>
</template>
