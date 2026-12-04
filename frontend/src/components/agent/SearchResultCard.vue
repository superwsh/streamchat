<script setup lang="ts">
import { ArrowUpRight, Globe2 } from 'lucide-vue-next'
import type { SearchResult } from '../../types/agent'
import { formatDomain } from '../../utils/format'

defineProps<{ results: SearchResult[] }>()
</script>

<template>
  <div class="search-card">
    <div class="search-card-heading">
      <span>参考资料</span><span>{{ results.length }} 条结果</span>
    </div>
    <ul>
      <li v-for="result in results" :key="result.url">
        <a :href="result.url" :title="result.url" target="_blank" rel="noopener noreferrer">
          <span class="source-icon"><Globe2 :size="15" aria-hidden="true" /></span>
          <span class="source-info">
            <strong>{{ result.title }}</strong>
            <span>{{ result.description }}</span>
            <span class="source-domain">{{ formatDomain(result.url) }}</span>
          </span>
          <ArrowUpRight class="external-icon" :size="14" aria-hidden="true" />
        </a>
      </li>
    </ul>
  </div>
</template>
