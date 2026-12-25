<template>
  <Transition name="yc-fade">
    <div v-if="visible" class="yc-usage-modal-overlay" @click.self="close">
      <div class="yc-usage-modal">
        <button type="button" class="yc-usage-modal-close" @click="close">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round">
            <path d="M18 6L6 18M6 6l12 12"/>
          </svg>
        </button>
        <h3 class="yc-usage-modal-title">温馨提醒</h3>
        <div class="yc-usage-modal-body">
          <p>今日免费额度已用尽，每日凌晨自动重置。</p>
          <p>你可以免费注册专属 API Key，就能继续使用。</p>
          <p>公共 Key 使用人数较多，生成速度偏慢；使用个人专属 Key，生成更快、稳定性更强。</p>
          <p>注册全程免费，一键直达申请：</p>
          <p class="yc-usage-modal-link">platform.agnes-ai.com/settings/apiKeys</p>
          <p>注册后复制 Key，前往「我的 → API 配置」填入即可解锁不限量使用。</p>
        </div>
        <div class="yc-usage-modal-actions">
          <a href="https://platform.agnes-ai.com/settings/apiKeys" target="_blank" rel="noopener" class="yc-usage-modal-btn yc-usage-modal-btn--primary">
            免费注册 Key
          </a>
          <button type="button" class="yc-usage-modal-btn" @click="close">
            暂不注册
          </button>
        </div>
      </div>
    </div>
  </Transition>
</template>

<script setup lang="ts">
import { ref } from 'vue'

const visible = ref(false)

function show() {
  visible.value = true
}

function close() {
  visible.value = false
}

defineExpose({ show, close })
</script>

<style scoped>
.yc-usage-modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.6);
  z-index: 500;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.yc-usage-modal {
  position: relative;
  width: 100%;
  max-width: 420px;
  background: var(--yc-card);
  border: 1px solid var(--yc-border);
  border-radius: 16px;
  padding: 24px 20px 20px;
}

.yc-usage-modal-close {
  position: absolute;
  top: 12px;
  right: 12px;
  width: 36px;
  height: 36px;
  min-height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  color: var(--yc-text-tertiary);
  cursor: pointer;
}
.yc-usage-modal-close:hover {
  background: var(--yc-surface);
  color: var(--yc-text-primary);
}

.yc-usage-modal-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--yc-text-primary);
  margin-bottom: 12px;
  text-align: center;
}

.yc-usage-modal-body {
  font-size: 14px;
  color: var(--yc-text-secondary);
  line-height: 1.6;
  margin-bottom: 20px;
}
.yc-usage-modal-body p {
  margin-bottom: 8px;
}
.yc-usage-modal-link {
  color: var(--yc-brand);
  font-weight: 500;
  word-break: break-all;
}

.yc-usage-modal-actions {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.yc-usage-modal-btn {
  width: 100%;
  padding: 12px;
  border-radius: 999px;
  font-size: 14px;
  font-weight: 500;
  min-height: 48px;
  cursor: pointer;
  background: var(--yc-surface);
  color: var(--yc-text-secondary);
  border: 1px solid var(--yc-border);
  text-align: center;
  text-decoration: none;
  display: flex;
  align-items: center;
  justify-content: center;
}

.yc-usage-modal-btn--primary {
  background: var(--yc-brand);
  color: #FFFFFF;
  border-color: var(--yc-brand);
  font-weight: 600;
}
</style>