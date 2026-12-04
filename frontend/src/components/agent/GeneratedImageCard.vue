<script setup lang="ts">
import { ArrowUpRight, Image, ImageOff } from 'lucide-vue-next'
import { ref } from 'vue'
import type { GeneratedImage } from '../../types/agent'

defineProps<{ image: GeneratedImage; compact?: boolean }>()
const failed = ref(false)
</script>

<template>
  <figure class="generated-card" :class="{ 'generated-compact': compact }">
    <img v-if="!failed" :src="image.url" :alt="image.alt" :width="image.width" :height="image.height" @error="failed = true" />
    <div v-else class="image-fallback" role="status">
      <ImageOff :size="22" aria-hidden="true" />图片加载失败，可以通过下方链接重新打开。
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
