<script setup lang="ts">
import { useAgentRun } from '../../composables/useAgentRun'

const {
  canDisconnect, disconnect, reconnecting, failNextImage, approving, canResend, resend,
} = useAgentRun()
</script>

<template>
  <div class="debug-actions" role="group" aria-label="调试控件">
    <button class="button button-outline debug-button" type="button" :disabled="!canDisconnect" @click="disconnect">
      {{ reconnecting ? '等待重连…' : '断开连接' }}
    </button>
    <label class="debug-switch">
      <input v-model="failNextImage" type="checkbox" role="switch" :disabled="approving" />
      生图失败
    </label>
    <button class="button button-outline debug-button" type="button" :disabled="!canResend" @click="resend">
      再发一次
    </button>
    <p class="sr-only" role="status">
      {{ reconnecting ? '连接已断开，3 秒后重连并补发。' : failNextImage ? '下一次通过审批后将模拟生图失败。' : '' }}
    </p>
  </div>
</template>

<style scoped>
.debug-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; min-width: 0; }
.debug-button, .debug-switch {
  min-height: 30px;
  padding-inline: 8px;
  font-size: 12px;
}
.debug-button:disabled { color: var(--quiet); opacity: 1; }
.debug-switch {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  color: var(--text);
  white-space: nowrap;
  cursor: pointer;
}
.debug-switch:has(input:checked) { background: var(--red-light); color: var(--red); }
.debug-switch:has(input:disabled) { color: var(--quiet); cursor: not-allowed; }
.debug-switch input {
  appearance: none;
  display: grid;
  align-items: center;
  width: 24px;
  height: 14px;
  padding: 2px;
  margin: 0;
  border: 1px solid var(--quiet);
  border-radius: 999px;
  background: var(--surface-muted);
  cursor: inherit;
}
.debug-switch input::before {
  content: "";
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--quiet);
}
.debug-switch input:checked { border-color: var(--red); background: var(--red); }
.debug-switch input:checked::before { justify-self: end; background: var(--surface); }
.debug-switch input:focus-visible { outline: 2px solid var(--blue); outline-offset: 3px; }
</style>
