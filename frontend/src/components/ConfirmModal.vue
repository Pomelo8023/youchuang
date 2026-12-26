<template>
  <Teleport to="body">
    <Transition name="yc-modal-fade">
      <div v-if="isOpen" class="yc-modal-mask" @click.self="cancel">
        <div class="yc-modal" role="dialog" aria-modal="true" :aria-label="options.title">
          <h3 class="yc-modal-title">{{ options.title }}</h3>
          <p v-if="options.message" class="yc-modal-message">{{ options.message }}</p>
          <div class="yc-modal-actions">
            <button type="button" class="yc-modal-btn yc-modal-btn-ghost" @click="cancel">{{ options.cancelText }}</button>
            <button type="button" class="yc-modal-btn yc-modal-btn-primary" :class="{ 'is-danger': options.danger }" @click="confirm">{{ options.confirmText }}</button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { useConfirm } from '@/composables/useConfirm'

const { isOpen, options, resolve } = useConfirm()

function confirm() {
  resolve(true)
}
function cancel() {
  resolve(false)
}
</script>

<style scoped>
.yc-modal-mask {
  position: fixed;
  inset: 0;
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(20, 24, 20, 0.5);
  padding: 24px;
}
.yc-modal {
  width: min(88vw, 340px);
  background: var(--color-paper, #fff);
  border-radius: 18px;
  padding: 20px;
  box-sizing: border-box;
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.18);
}
.yc-modal-title {
  margin: 0 0 8px;
  font-size: 16px;
  font-weight: 600;
  color: var(--color-ink, #1a1b1c);
}
.yc-modal-message {
  margin: 0 0 18px;
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--color-muted, #6b7280);
  white-space: pre-wrap;
  word-break: break-all;
}
.yc-modal-actions {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
}
.yc-modal-btn {
  flex: 1;
  height: 42px;
  min-height: 0;
  border: none;
  border-radius: 12px;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
}
.yc-modal-btn-ghost {
  background: rgba(122, 155, 122, 0.12);
  color: var(--yc-brand, #7a9b7a);
}
.yc-modal-btn-primary {
  background: var(--yc-brand, #7a9b7a);
  color: #fff;
}
.yc-modal-btn-primary.is-danger {
  background: #e8746a;
}
.yc-modal-fade-enter-active,
.yc-modal-fade-leave-active {
  transition: opacity 0.18s ease;
}
.yc-modal-fade-enter-from,
.yc-modal-fade-leave-to {
  opacity: 0;
}
</style>
