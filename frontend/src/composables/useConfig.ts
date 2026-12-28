import { reactive, ref, computed } from 'vue'
import { appState } from '@/store'
import * as api from '@/api'
import { t } from '@/i18n'
import { useToast } from './useToast'
import { useConfirm } from './useConfirm'
import { useGa } from './useGa'

const { showToast } = useToast()
const { confirm: showConfirm } = useConfirm()
const { trackEvent } = useGa()

// ── API Key ──
const apiKeyStatus = ref<'none' | 'configured' | 'env'>('none')
const keyCount = ref(0)
const keySource = ref('')
const keyList = ref<{ id: string; mask: string; source: string; types?: string[]; origin?: string; provider?: string }[]>([])

function isApiKeyConfigured() {
  return apiKeyStatus.value !== 'none'
}

async function saveApiKey(key: string) {
  const r = await api.saveApiKey(key)
  if (r.ok) {
    trackEvent('config_action', { action: 'save_api_key' })
    apiKeyStatus.value = 'configured'
    await loadKeyInfo()
  }
}

async function loadKeyInfo() {
  try {
    const d = await api.getConfigKeys()
    keyCount.value = d.key_count || 0
    keySource.value = d.source || ''
    keyList.value = d.keys || []
    if (keyCount.value > 0) {
      apiKeyStatus.value = keySource.value.startsWith('env') ? 'env' : 'configured'
    } else {
      apiKeyStatus.value = 'none'
    }
  } catch (e) {
    console.error('load /api/config/keys failed:', e)
  }
}

async function removeKey(id: string) {
  const ok = await showConfirm({
    title: '移除 Key',
    message: t('removeKeyConfirm'),
    confirmText: '移除',
    danger: true,
  })
  if (!ok) return false
  const r = await api.removeConfigKey(id)
  if (r.ok) {
    trackEvent('config_action', { action: 'remove_api_key' })
    if (r.still_active) {
      showToast(t('keyStillActive') + ': ' + r.removed, 3500)
    } else {
      showToast(t('removedKey') + ': ' + r.removed, 3000)
    }
    await loadKeyInfo()
    return true
  }
  showToast(r.detail || t('failRemoveKey'), 3500)
  return false
}

async function saveMultiKeys(keysText: string) {
  const parts = keysText
    .split(/[\n,，;；\s]+/)
    .map((s) => s.trim())
    .filter(Boolean)
  if (parts.length === 0) return false
  const append = keyCount.value > 0
  const r = await api.saveConfigKeys(parts, append)
  if (r.ok) {
    trackEvent('config_action', { action: append ? 'add_api_key' : 'save_multi_api_keys', count: parts.length })
    await loadKeyInfo()
    return true
  }
  return false
}

async function clearApiKey() {
  if (apiKeyStatus.value === 'env') {
    showToast(t('clearEnvHint'), 3500)
    return
  }
  const ok = await showConfirm({
    title: '清空 Key',
    message: t('clearConfirm'),
    confirmText: '清空',
    danger: true,
  })
  if (!ok) return
  const r = await api.clearApiKey()
  if (r.ok) {
    trackEvent('config_action', { action: 'clear_api_key' })
    apiKeyStatus.value = 'none'
  } else {
    const d = await r.json().catch(() => ({}))
    showToast(d.detail || 'Failed to clear', 3500)
  }
}

// ── 模型 ──
const modelSyncStatus = ref<'idle' | 'syncing' | 'ok' | 'error'>('idle')
const modelSaveStatus = ref<'idle' | 'ok' | 'error'>('idle')
const modelErrorMsg = ref('')

function isBetaModel(m: string): boolean {
  return typeof m === 'string' && /beta/i.test(m)
}

function isPaidModel(m: string): boolean {
  return typeof m === 'string' && /youchuang-2\.5-pro|youchuang-2\.5-pro-alpha/.test(m)
}

const betaHintVisible = computed(() => {
  const val = (appState.models.text || '').replace(t('modelBetaTag'), '')
  return isBetaModel(val)
})

async function loadModels() {
  try {
    const d = await api.getModels(false)
    if (d?.models) appState.modelListCache = d.models
  } catch (e) {
    console.error('load /api/models failed:', e)
  }
  try {
    const cd = await api.getConfig()
    const sel = cd.models || {}
    appState.models = { text: sel.text || '', image: sel.image || '', video: sel.video || '' }
    // 同步到 localStorage，保证创作台/聊天提交时与设置一致
    if (sel.text) localStorage.setItem('yc_chat_model', sel.text)
    if (sel.image) localStorage.setItem('yc_image_model', sel.image)
    if (sel.video) {
      localStorage.setItem('yc_video_model', sel.video)
      localStorage.setItem('yc_video_chat_model', sel.video)
    }
    window.dispatchEvent(new CustomEvent('yc-models-changed', { detail: sel }))
  } catch (e) {
    console.error('load model config failed:', e)
  }
}

async function syncModels() {
  modelSyncStatus.value = 'syncing'
  try {
    const d = await api.getModels(true)
    if (d && d.models) {
      appState.modelListCache = d.models
      modelSyncStatus.value = 'ok'
      setTimeout(() => (modelSyncStatus.value = 'idle'), 1500)
    } else {
      modelSyncStatus.value = 'error'
      setTimeout(() => (modelSyncStatus.value = 'idle'), 1500)
    }
  } catch (e) {
    modelSyncStatus.value = 'error'
    setTimeout(() => (modelSyncStatus.value = 'idle'), 1500)
  }
}

async function saveModels() {
  if (!appState.models.text) {
    modelSaveStatus.value = 'error'
    modelErrorMsg.value = t('modelTextRequired')
    return
  }
  try {
    const r = await api.saveModels(appState.models)
    if (r.ok) {
      trackEvent('config_action', { action: 'save_models', text_model: appState.models.text })
      const m = appState.models
      if (m.text) localStorage.setItem('yc_chat_model', m.text)
      if (m.image) localStorage.setItem('yc_image_model', m.image)
      if (m.video) {
        localStorage.setItem('yc_video_model', m.video)
        localStorage.setItem('yc_video_chat_model', m.video)
      }
      modelSaveStatus.value = 'ok'
      setTimeout(() => (modelSaveStatus.value = 'idle'), 2000)
    } else {
      const d = await r.json().catch(() => ({}))
      modelErrorMsg.value = d.detail || t('modelSaveFailed')
      modelSaveStatus.value = 'error'
    }
  } catch (e) {
    modelErrorMsg.value = t('networkError')
    modelSaveStatus.value = 'error'
  }
}

// ── 域名 ──
const domainSaveStatus = ref<'idle' | 'ok' | 'error'>('idle')
const domainErrorMsg = ref('')

async function saveDomain() {
  const domain = appState.youchuangDomain
  try {
    const r = await api.saveDomain(domain)
    if (r.ok) {
      trackEvent('config_action', { action: 'save_domain', domain })
      domainSaveStatus.value = 'ok'
      setTimeout(() => (domainSaveStatus.value = 'idle'), 2000)
    } else {
      const d = await r.json().catch(() => ({}))
      domainErrorMsg.value = d.detail || t('domainSaveFailed')
      domainSaveStatus.value = 'error'
    }
  } catch (e) {
    domainErrorMsg.value = t('networkError')
    domainSaveStatus.value = 'error'
  }
}

// ── 水印 ──
async function toggleWatermark(enabled: boolean) {
  const r = await api.setWatermark(enabled)
  if (r.ok) {
    trackEvent('config_action', { action: 'toggle_watermark', enabled: enabled ? 'on' : 'off' })
    appState.watermarkEnabled = enabled
    showToast(enabled ? t('watermarkEnabled') : t('watermarkDisabled'))
  }
}

// ── 工作区 ──
const isRegression = computed(() => appState.workingDirSource === 'regression')

function wsDisplayName(ws: any): string {
  if (ws && ws.is_default) return t('workspaceDefault')
  return (ws && (ws.name || ws.path)) || ''
}

async function renderWorkspaces() {
  try {
    const d = await api.getWorkspaces()
    const cfg = await api.getConfig()
    appState.workspaces = d.workspaces || []
    appState.activeWorkspace = d.active_workspace || ''
    appState.workingDirSource = cfg.working_dir_source || 'config'
  } catch (e) {
    console.error('renderWorkspaces error:', e)
  }
}

async function activateWorkspace(path: string) {
  const r = await api.activateWorkspace(path)
  if (r.ok) {
    await renderWorkspaces()
  } else {
    const d = await r.json().catch(() => ({}))
    showToast(d.detail || '操作失败', 3500)
  }
}

async function removeWorkspaceEntry(path: string) {
  const ok = await showConfirm({
    title: '移除工作目录',
    message: t('workspaceRemoveConfirm'),
    confirmText: '移除',
    danger: true,
  })
  if (!ok) return
  const r = await api.removeWorkspace(path)
  if (r.ok) {
    await renderWorkspaces()
  } else {
    const d = await r.json().catch(() => ({}))
    showToast(d.detail || '操作失败', 3500)
  }
}

async function browseDirectory(): Promise<string | null> {
  try {
    const d = await api.pickDirectory()
    if (d.ok && d.path) return d.path
  } catch (e) {
    showToast('网络异常，无法选择目录', 3000)
  }
  return null
}

async function addWorkspace(path: string, name: string) {
  if (!path) return
  const r = await api.addWorkspace(path, name)
  if (r.ok) {
    await renderWorkspaces()
  } else {
    const d = await r.json().catch(() => ({}))
    showToast(d.detail || '操作失败', 3500)
  }
}

export function useConfig() {
  return {
    apiKeyStatus,
    keyCount,
    keySource,
    keyList,
    isApiKeyConfigured,
    saveApiKey,
    saveMultiKeys,
    loadKeyInfo,
    removeKey,
    clearApiKey,
    modelSyncStatus,
    modelSaveStatus,
    modelErrorMsg,
    betaHintVisible,
    isBetaModel,
    isPaidModel,
    loadModels,
    syncModels,
    saveModels,
    domainSaveStatus,
    domainErrorMsg,
    saveDomain,
    toggleWatermark,
    isRegression,
    wsDisplayName,
    renderWorkspaces,
    activateWorkspace,
    removeWorkspaceEntry,
    browseDirectory,
    addWorkspace,
  }
}