<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import * as api from '@/api'

const visible = ref(false)
const password = ref('')
const errorMsg = ref('')
const loading = ref(false)

let pendingPromise: Promise<boolean> | null = null
let settle: ((ok: boolean) => void) | null = null

function finish(ok: boolean) {
  visible.value = false
  password.value = ''
  errorMsg.value = ''
  loading.value = false
  const r = settle
  settle = null
  pendingPromise = null
  if (r) r(ok)
}

function promptAdminAuth(): Promise<boolean> {
  // 并发多个请求同时 401 时只弹一次密码框，成功后各自重试一次
  if (pendingPromise) return pendingPromise
  pendingPromise = new Promise<boolean>((resolve) => {
    settle = resolve
    visible.value = true
    password.value = ''
    errorMsg.value = ''
    loading.value = false
  })
  return pendingPromise
}

async function submit() {
  if (loading.value) return
  if (!password.value) {
    errorMsg.value = '请输入管理员密码'
    return
  }
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await api.adminLogin(password.value)
    if (res.ok) {
      finish(true)
      return
    }
    errorMsg.value = res.detail || '密码错误'
  } finally {
    loading.value = false
  }
}

onMounted(() => api.setAdminAuthPrompt(promptAdminAuth))
onUnmounted(() => {
  api.setAdminAuthPrompt(null)
  finish(false)
})
</script>

<template>
  <Teleport to="body">
    <div v-if="visible" class="yc-admin-modal-mask" @click.self="finish(false)">
      <div class="yc-admin-modal-card" role="dialog" aria-modal="true" aria-label="验证管理员身份">
        <h3 class="yc-admin-modal-title">验证管理员身份</h3>
        <p class="yc-admin-modal-desc">此项操作涉及全局配置修改，请输入服务器管理员密码后继续（令牌有效期 2 小时）。</p>
        <input
          v-model="password"
          type="password"
          class="yc-admin-modal-input"
          placeholder="管理员密码"
          autocomplete="off"
          @keyup.enter="submit"
        />
        <p v-if="errorMsg" class="yc-admin-modal-err">{{ errorMsg }}</p>
        <div class="yc-admin-modal-actions">
          <button type="button" class="yc-admin-modal-btn yc-admin-modal-btn--ghost" :disabled="loading" @click="finish(false)">取消</button>
          <button type="button" class="yc-admin-modal-btn yc-admin-modal-btn--primary" :disabled="loading" @click="submit">
            {{ loading ? '验证中...' : '确认' }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.yc-admin-modal-mask {
  position: fixed;
  inset: 0;
  z-index: 10000;
  background: rgba(0, 0, 0, 0.62);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}
.yc-admin-modal-card {
  width: 100%;
  max-width: 360px;
  background: var(--yc-card, #1e1e22);
  color: var(--yc-text-primary, #f4f4f5);
  border: 1px solid var(--yc-border, rgba(255, 255, 255, 0.1));
  border-radius: 16px;
  padding: 20px;
  box-shadow: 0 16px 48px rgba(0, 0, 0, 0.45);
}
.yc-admin-modal-title { margin: 0 0 8px; font-size: 17px; font-weight: 600; }
.yc-admin-modal-desc { margin: 0 0 16px; font-size: 13px; line-height: 1.5; color: var(--yc-text-secondary, #a1a1aa); }
.yc-admin-modal-input {
  width: 100%;
  box-sizing: border-box;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid var(--yc-border, rgba(255, 255, 255, 0.15));
  background: var(--yc-bg, #141417);
  color: inherit;
  font-size: 14px;
  outline: none;
}
.yc-admin-modal-input:focus { border-color: #e8925a; }
.yc-admin-modal-err { margin: 8px 0 0; font-size: 12px; color: #ef4444; }
.yc-admin-modal-actions { display: flex; justify-content: flex-end; gap: 10px; margin-top: 18px; }
.yc-admin-modal-btn { padding: 8px 18px; border-radius: 999px; font-size: 13px; border: none; cursor: pointer; }
.yc-admin-modal-btn:disabled { opacity: 0.6; cursor: not-allowed; }
.yc-admin-modal-btn--ghost { background: transparent; color: var(--yc-text-secondary, #a1a1aa); border: 1px solid var(--yc-border, rgba(255,255,255,0.15)); }
.yc-admin-modal-btn--primary { background: #e8925a; color: #18181b; font-weight: 600; }
</style>
