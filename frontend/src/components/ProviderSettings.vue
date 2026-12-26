<template>
  <div class="yc-config-form yc-provider-settings">
    <div class="yc-provider-kind" v-for="kind in kinds" :key="kind.key">
      <label>{{ kind.label }}供应商</label>
      <div class="yc-provider-options" role="group" :aria-label="`${kind.label}供应商`">
        <button
          v-for="opt in providerOptions"
          :key="opt.id"
          type="button"
          class="yc-provider-option"
          :class="{ active: active[kind.key] === opt.id }"
          @click="chooseProvider(kind.key, opt.id)"
        >{{ opt.label }}</button>
      </div>
    </div>

    <p class="yc-provider-hint">聊天、图片、视频可分别选择；付费与自定义网关需先在下方填写配置并保存。</p>
    <p v-if="error" class="yc-provider-msg error">{{ error }}</p>
    <p v-if="notice" class="yc-provider-msg">{{ notice }}</p>

    <div v-if="paidConfigured" class="yc-provider-tip">
      <span>当前有模型在使用付费/自定义供应商，按量计费；可随时一键切回免费。</span>
      <button type="button" class="yc-provider-reset" @click="resetToFree">一键切回免费</button>
    </div>

    <details
      v-for="pid in ['infistar', 'custom']"
      :key="pid"
      class="yc-provider-block"
      :open="isProviderActive(pid)"
    >
      <summary class="yc-provider-block-title">
        <span class="yc-provider-block-name">{{ pid === 'infistar' ? 'Infistar 付费模型' : '自定义网关（OpenAI 兼容）' }}</span>
        <span class="yc-provider-block-meta">
          <span class="yc-provider-status" :class="{ on: providers[pid]?.configured }">
            {{ providers[pid]?.configured ? '已配置' : '未配置' }}
          </span>
          <svg class="yc-provider-chevron" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <polyline points="6 9 12 15 18 9"/>
          </svg>
        </span>
      </summary>

      <div class="yc-provider-block-body">
        <div class="yc-config-field">
          <label>Base URL（含 /v1）</label>
          <input
            v-model="forms[pid].base_url"
            type="text"
            class="yc-config-input"
            :placeholder="pid === 'infistar' ? 'https://infistar.ai/v1' : 'https://your-gateway.com/v1'"
          />
          <div v-if="providers[pid]?.base_url_options?.length" class="yc-model-chips">
            <button
              v-for="u in providers[pid].base_url_options"
              :key="u"
              type="button"
              class="yc-model-chip"
              :class="{ active: forms[pid].base_url === u }"
              @click="forms[pid].base_url = u"
            >{{ u.replace('https://', '') }}</button>
          </div>
        </div>

        <div class="yc-config-field">
          <label>API Key（只保存在你自己的服务器）</label>
          <input
            v-model="forms[pid].api_key"
            type="password"
            class="yc-config-input"
            autocomplete="new-password"
            :placeholder="providers[pid]?.api_key_configured ? '已保存，留空保持不变' : '粘贴你的 Key'"
          />
        </div>

        <div class="yc-config-field" v-for="kind in kinds" :key="pid + kind.key">
          <label>{{ kind.label }}模型</label>
          <input
            v-model="forms[pid].models[kind.key]"
            type="text"
            class="yc-config-input"
            :list="`yc-models-${pid}-${kind.key}`"
            :placeholder="kind.placeholder"
          />
          <datalist :id="`yc-models-${pid}-${kind.key}`">
            <option v-for="m in providers[pid]?.presets?.[kind.key] || []" :key="m" :value="m" />
          </datalist>
          <div v-if="providers[pid]?.presets?.[kind.key]?.length" class="yc-model-chips">
            <button
              v-for="m in providers[pid].presets[kind.key]"
              :key="m"
              type="button"
              class="yc-model-chip"
              :class="{ active: forms[pid].models[kind.key] === m }"
              @click="forms[pid].models[kind.key] = m"
            >{{ m }}</button>
          </div>
        </div>

        <div class="yc-provider-actions">
          <button type="button" class="yc-provider-test" :disabled="busy === pid + '-test'" @click="testProvider(pid)">
            {{ busy === pid + '-test' ? '测试中…' : '测试连接' }}
          </button>
          <button type="button" class="yc-provider-save" :disabled="busy === pid + '-save'" @click="saveProvider(pid)">
            {{ busy === pid + '-save' ? '保存中…' : '保存并启用' }}
          </button>
        </div>
        <p v-if="testResult[pid]" class="yc-provider-msg" :class="{ error: !testResult[pid].ok }">{{ testResult[pid].detail }}</p>
      </div>
    </details>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref, computed, onMounted } from 'vue'
import { API_BASE, apiFetch, formatApiErrorDetail } from '@/api'

const emit = defineEmits<{ (e: 'changed'): void }>()

const kinds = [
  { key: 'text', label: '聊天', placeholder: '如 deepseek-v4.1-flash' },
  { key: 'image', label: '图片', placeholder: '如 gpt-image-2.5-flare' },
  { key: 'video', label: '视频', placeholder: '如 doubao-seedance-2.0-mini' },
]
const providerOptions = [
  { id: 'agnes', label: 'Agnes 免费' },
  { id: 'infistar', label: 'Infistar 付费' },
  { id: 'custom', label: '自定义网关' },
]

const active = reactive<Record<string, string>>({ text: 'agnes', image: 'agnes', video: 'agnes' })
const providers = reactive<Record<string, any>>({})
const forms = reactive<Record<string, any>>({
  infistar: { base_url: 'https://infistar.ai/v1', api_key: '', models: { text: '', image: '', video: '' } },
  custom: { base_url: '', api_key: '', models: { text: '', image: '', video: '' } },
})
const testResult = reactive<Record<string, { ok: boolean; detail: string }>>({})
const busy = ref('')
const error = ref('')
const notice = ref('')

const paidConfigured = computed(() => Object.values(active).some((v) => v && v !== 'agnes'))

function isProviderActive(pid: string) {
  return kinds.some((k) => active[k.key] === pid)
}

function authHeaders(): Record<string, string> {
  const token = localStorage.getItem('yc_token')
  const adminToken = sessionStorage.getItem('yc_admin_token') || ''
  const headers: Record<string, string> = {}
  if (token) headers['Authorization'] = 'Bearer ' + token
  if (adminToken) headers['x-admin-token'] = adminToken
  return headers
}

async function parseProviderJson(r: Response): Promise<any> {
  const data = await r.json().catch(() => ({}))
  if (!r.ok) {
    throw new Error(formatApiErrorDetail(data?.detail, `请求失败（HTTP ${r.status}）`))
  }
  return data
}

function applySnapshot(data: any) {
  if (!data || !data.ok) return
  Object.assign(active, data.active || {})
  for (const pid of ['agnes', 'infistar', 'custom']) {
    providers[pid] = data.providers?.[pid] || {}
  }
  for (const pid of ['infistar', 'custom']) {
    const p = providers[pid]
    if (p) {
      forms[pid].base_url = p.base_url || forms[pid].base_url
      // 已保存的掩码 Key 不直接覆盖输入框，留空表示保持不变
      forms[pid].api_key = ''
      forms[pid].models = { ...forms[pid].models, ...(p.models || {}) }
    }
  }
  // 同步当前选中的模型，并通知创作台/聊天页刷新（避免仍按旧的 Agnes 模型提交）
  const selected = data.selected_models
  if (selected) {
    if (selected.text) localStorage.setItem('yc_chat_model', selected.text)
    if (selected.image) localStorage.setItem('yc_image_model', selected.image)
    if (selected.video) {
      localStorage.setItem('yc_video_model', selected.video)
      localStorage.setItem('yc_video_chat_model', selected.video)
    }
    window.dispatchEvent(new CustomEvent('yc-models-changed', { detail: selected }))
  }
}

async function load() {
  error.value = ''
  try {
    const r = await apiFetch(`${API_BASE}/providers`, { headers: authHeaders() })
    applySnapshot(await parseProviderJson(r))
  } catch (e: any) {
    error.value = '加载供应商配置失败：' + (e?.message || '网络错误')
  }
}

async function chooseProvider(kind: string, pid: string) {
  error.value = ''
  notice.value = ''
  try {
    const form = new FormData()
    form.append('provider', pid)
    const r = await apiFetch(`${API_BASE}/providers/${kind}`, { method: 'POST', headers: authHeaders(), body: form })
    const data = await parseProviderJson(r)
    if (!r.ok || !data.ok) throw new Error(data.detail || '切换失败')
    applySnapshot(data)
    notice.value = `${kinds.find((k) => k.key === kind)?.label}已切换到 ${providerOptions.find((o) => o.id === pid)?.label}`
    emit('changed')
  } catch (e: any) {
    error.value = e?.message || '切换失败'
  }
}

async function saveProvider(pid: string) {
  busy.value = pid + '-save'
  error.value = ''
  notice.value = ''
  try {
    const form = new FormData()
    form.append('base_url', forms[pid].base_url || '')
    if (forms[pid].api_key) form.append('api_key', forms[pid].api_key)
    form.append('text_model', forms[pid].models.text || '')
    form.append('image_model', forms[pid].models.image || '')
    form.append('video_model', forms[pid].models.video || '')
    const r = await apiFetch(`${API_BASE}/providers/${pid}/config`, { method: 'POST', headers: authHeaders(), body: form })
    const data = await parseProviderJson(r)
    if (!r.ok || !data.ok) throw new Error(data.detail || '保存失败')
    notice.value = '已保存。点上方对应类型的供应商按钮即可启用。'
    await load()
    emit('changed')
  } catch (e: any) {
    error.value = e?.message || '保存失败'
  } finally {
    busy.value = ''
  }
}

async function testProvider(pid: string) {
  busy.value = pid + '-test'
  error.value = ''
  testResult[pid] = undefined as any
  try {
    const form = new FormData()
    form.append('base_url', forms[pid].base_url || '')
    form.append('api_key', forms[pid].api_key || '')
    const r = await apiFetch(`${API_BASE}/providers/${pid}/test`, { method: 'POST', headers: authHeaders(), body: form })
    const data = await parseProviderJson(r)
    testResult[pid] = { ok: !!data.ok, detail: data.detail || (data.ok ? '连接成功' : '连接失败') }
  } catch (e: any) {
    testResult[pid] = { ok: false, detail: e?.message || '测试失败' }
  } finally {
    busy.value = ''
  }
}

async function resetToFree() {
  error.value = ''
  notice.value = ''
  try {
    const r = await apiFetch(`${API_BASE}/providers/reset`, { method: 'POST', headers: authHeaders() })
    applySnapshot(await parseProviderJson(r))
    notice.value = '已全部切回 Agnes 免费供应商'
    emit('changed')
  } catch (e: any) {
    error.value = e?.message || '切换失败'
  }
}

onMounted(load)
</script>

<style scoped>
.yc-provider-settings { display: flex; flex-direction: column; gap: 16px; padding-bottom: 76px; }

.yc-provider-kind { display: flex; flex-direction: column; gap: 7px; }
.yc-provider-kind > label { font-size: 13px; font-weight: 500; color: var(--yc-text-secondary); padding-left: 2px; }
.yc-provider-options {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 4px;
  padding: 4px;
  border-radius: 14px;
  background: var(--yc-surface);
  border: 1px solid var(--yc-border);
}
.yc-provider-option {
  min-height: 40px;
  padding: 8px 4px;
  border: 1px solid transparent;
  border-radius: 10px;
  background: transparent;
  color: var(--yc-text-secondary);
  font-size: 12.5px;
  font-weight: 500;
  font-family: inherit;
  white-space: nowrap;
  cursor: pointer;
  transition: background-color 180ms var(--yc-ease), color 180ms var(--yc-ease), border-color 180ms var(--yc-ease), box-shadow 180ms var(--yc-ease);
}
.yc-provider-option.active {
  background: var(--yc-card);
  border-color: color-mix(in srgb, var(--yc-brand) 45%, transparent);
  color: var(--yc-brand-light);
  font-weight: 600;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.16);
}
[data-theme="light"] .yc-provider-option.active {
  color: var(--yc-brand);
  box-shadow: 0 2px 8px rgba(38, 48, 42, 0.08);
}

.yc-provider-hint { margin: -2px 0 0; font-size: 11.5px; line-height: 1.55; color: var(--yc-text-tertiary); }
.yc-provider-msg { margin: 0; font-size: 12px; line-height: 1.5; color: var(--yc-brand-light); }
[data-theme="light"] .yc-provider-msg { color: #2E6B36; }
.yc-provider-msg.error { color: var(--yc-danger); }

.yc-provider-tip {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 12px;
  background: rgba(232, 154, 94, 0.10);
  border: 1px solid rgba(232, 154, 94, 0.28);
  color: var(--yc-text-secondary);
  font-size: 12px;
  line-height: 1.55;
}
.yc-provider-reset {
  align-self: flex-end;
  min-height: 34px;
  padding: 6px 12px;
  border-radius: 999px;
  border: 1px solid rgba(232, 154, 94, 0.4);
  background: transparent;
  color: var(--yc-accent-warm);
  font-size: 12px;
  font-weight: 600;
  font-family: inherit;
  cursor: pointer;
}

.yc-provider-block {
  border: 1px solid var(--yc-border);
  border-radius: 14px;
  background: color-mix(in srgb, var(--yc-card) 78%, transparent);
  overflow: hidden;
}
.yc-provider-block-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 14px;
  cursor: pointer;
  list-style: none;
  user-select: none;
}
.yc-provider-block-title::-webkit-details-marker { display: none; }
.yc-provider-block-name { font-size: 13.5px; font-weight: 600; color: var(--yc-text-primary); }
.yc-provider-block-meta { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
.yc-provider-status {
  font-size: 11px;
  line-height: 1;
  padding: 4px 8px;
  border-radius: 999px;
  background: var(--yc-surface);
  color: var(--yc-text-tertiary);
  border: 1px solid var(--yc-border);
}
.yc-provider-status.on { background: var(--yc-brand-soft); color: var(--yc-brand-light); border-color: transparent; }
[data-theme="light"] .yc-provider-status.on { color: var(--yc-brand); }
.yc-provider-chevron { color: var(--yc-text-tertiary); transition: transform 200ms var(--yc-ease); }
.yc-provider-block[open] .yc-provider-chevron { transform: rotate(180deg); }
.yc-provider-block-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 12px 14px 14px;
  border-top: 1px solid var(--yc-border);
}

.yc-provider-settings .yc-config-field { display: flex; flex-direction: column; gap: 7px; }
.yc-provider-settings .yc-config-field label { font-size: 12.5px; font-weight: 500; color: var(--yc-text-secondary); }
.yc-provider-settings .yc-config-field input {
  width: 100%;
  box-sizing: border-box;
  min-height: 44px;
  padding: 10px 12px;
  border-radius: 11px;
  background: var(--yc-input-bg);
  border: 1px solid var(--yc-border);
  color: var(--yc-text-primary);
  font-size: 13.5px;
  font-family: inherit;
  outline: none;
  transition: border-color 180ms var(--yc-ease), box-shadow 180ms var(--yc-ease);
}
.yc-provider-settings .yc-config-field input::placeholder { color: var(--yc-text-tertiary); }
.yc-provider-settings .yc-config-field input:focus { border-color: var(--yc-border-hover); box-shadow: var(--yc-ring); }

.yc-model-chips { display: flex; flex-wrap: wrap; gap: 6px; }
.yc-model-chip {
  min-height: 30px;
  padding: 5px 10px;
  border-radius: 999px;
  border: 1px solid var(--yc-border);
  background: var(--yc-surface);
  color: var(--yc-text-secondary);
  font-size: 12px;
  font-family: inherit;
  cursor: pointer;
  transition: border-color 180ms var(--yc-ease), background-color 180ms var(--yc-ease), color 180ms var(--yc-ease);
}
.yc-model-chip.active { background: var(--yc-brand-soft); border-color: var(--yc-brand); color: var(--yc-brand-light); }
[data-theme="light"] .yc-model-chip.active { color: var(--yc-brand); }

.yc-provider-actions { display: flex; gap: 8px; margin-top: 2px; }
.yc-provider-test {
  flex: 0 0 auto;
  min-height: 44px;
  padding: 10px 16px;
  border-radius: 999px;
  border: 1px solid var(--yc-border);
  background: var(--yc-surface);
  color: var(--yc-text-secondary);
  font-size: 13px;
  font-weight: 500;
  font-family: inherit;
  cursor: pointer;
}
.yc-provider-save {
  flex: 1;
  min-height: 44px;
  padding: 10px 14px;
  border: none;
  border-radius: 999px;
  background: var(--yc-brand);
  color: #FFFFFF;
  font-size: 13.5px;
  font-weight: 600;
  font-family: inherit;
  cursor: pointer;
}
.yc-provider-test:disabled, .yc-provider-save:disabled, .yc-provider-reset:disabled { opacity: 0.55; cursor: default; }

@media (max-width: 360px) {
  .yc-provider-option { font-size: 11.5px; }
}
</style>
