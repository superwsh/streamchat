<script setup lang="ts">
import { Check, LoaderCircle, Pencil, ShieldAlert } from 'lucide-vue-next'
import { ref, nextTick } from 'vue'
import type { PromptDetails } from '../../types/agent'
import { useAgentRun } from '../../composables/useAgentRun'

const props = defineProps<{ prompt: PromptDetails }>()
const { approving, approvalBlocked, approvalError, approve } = useAgentRun()
const editing = ref(false)
const editedPrompt = ref(props.prompt.text)
const editor = ref<HTMLTextAreaElement>()

async function edit() {
  if (editing.value) {
    editing.value = false
    editedPrompt.value = props.prompt.text
    return
  }

  editing.value = true
  await nextTick()
  editor.value?.focus()
}
</script>

<template>
  <div class="detail-card approval-card" :aria-busy="approving">
    <h4><ShieldAlert :size="16" aria-hidden="true" />审核提示词</h4>
    <label v-if="editing" class="sr-only" for="approval-prompt">修改提示词</label>
    <textarea
      v-if="editing"
      id="approval-prompt"
      ref="editor"
      v-model="editedPrompt"
      rows="5"
      :disabled="approvalBlocked"
    ></textarea>
    <p v-else class="prompt-text">{{ prompt.text }}</p>
    <p class="detail-caption">{{ prompt.explanation }}</p>
    <p v-if="approvalError" class="error-text" role="alert">{{ approvalError }}</p>
    <div class="approval-actions">
      <button class="button button-outline" type="button" :disabled="approvalBlocked" @click="approve({ decision: 'reject', edited_prompt: null })">拒绝</button>
      <button class="button button-outline" type="button" :disabled="approvalBlocked" @click="edit">
        <Pencil v-if="!editing" :size="14" aria-hidden="true" />{{ editing ? '取消编辑' : '编辑' }}
      </button>
      <button
        v-if="editing"
        class="button button-primary"
        type="button"
        :disabled="approvalBlocked || !editedPrompt.trim()"
        @click="approve({ decision: 'edit_approve', edited_prompt: editedPrompt.trim() })"
      >
        <LoaderCircle v-if="approving" class="spinner" :size="15" aria-hidden="true" />
        修改后通过
      </button>
      <button
        v-else
        class="button button-primary"
        type="button"
        :disabled="approvalBlocked"
        @click="approve({ decision: 'approve', edited_prompt: null })"
      >
        <LoaderCircle v-if="approving" class="spinner" :size="15" aria-hidden="true" />
        <Check v-else :size="15" aria-hidden="true" />
        直接通过
      </button>
    </div>
  </div>
</template>
