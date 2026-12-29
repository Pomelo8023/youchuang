<template>
  <Transition name="yc-sheet">
    <div v-if="open" class="yc-sheet-overlay" @click="$emit('close')">
      <div class="yc-sheet yc-key-sheet" @click.stop>
        <div class="yc-sheet-handle"></div>
        <h3 class="yc-sheet-title">密钥管理</h3>
        <div class="yc-sheet-content">
          <!-- 列表视图 -->
          <template v-if="!editorOpen && !backupMode">
            <div class="yc-key-summary">
              <div class="yc-key-summary-title">密钥池 <span>{{ items.length }} 把</span></div>
              <div class="yc-key-summary-line">
                <span>聊天：{{ active.chat || '未配置' }}</span>
                <span>图片：{{ active.image || '未配置' }}</span>
                <span>视频：{{ active.video || '未配置' }}</span>
              </div>
            </div>

            <button type="button" class="yc-key-add-btn" @click="openAdd">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>
              添加密钥
            </button>
            <div class="yc-key-backup-actions">
              <button type="button" class="yc-key-secondary-btn" @click="openBackup('export')">导出加密备份</button>
              <button type="button" class="yc-key-secondary-btn" @click="openBackup('import')">导入备份</button>
            </div>

            <div v-if="loading" class="yc-key-empty">正在读取密钥池…</div>
            <div v-else-if="!items.length" class="yc-key-empty">
              <p>还没有保存任何密钥</p>
              <span>添加后即可直接聊天和生成图片/视频，无需联网校验。</span>
            </div>
            <div v-else class="yc-key-list">
              <div v-for="item in items" :key="item.id" class="yc-key-row">
                <div class="yc-key-row-main">
                  <div class="yc-key-row-top">
                    <span class="yc-key-mask">{{ item.mask }}</span>
                    <span class="yc-key-badge">{{ typeLabel(item) }}</span>
                    <span v-if="item.source === 'env'" class="yc-key-badge yc-key-badge--env">环境变量</span>
                    <span v-else-if="item.origin === 'provider'" class="yc-key-badge yc-key-badge--provider">{{ providerLabel(item.provider) }}</span>
                  </div>
                  <div class="yc-key-row-sub">{{ originLabel(item) }}</div>
                </div>
                <div class="yc-key-row-actions">
                  <button type="button" class="yc-key-action" :disabled="testingId === item.id" @click="testItem(item)">{{ testingId === item.id ? '测试中' : '测试' }}</button>
                  <button type="button" class="yc-key-action" :disabled="item.source === 'env'" @click="openEdit(item)">编辑</button>
                  <button type="button" class="yc-key-action yc-key-action--danger" :disabled="item.source === 'env'" @click="removeItem(item)">删除</button>
                </div>
              </div>
            </div>
            <p class="yc-key-tip">密钥只保存在本机应用私有目录；同一类型有多把密钥时自动轮换使用。</p>
          </template>

          <!-- 加密备份导入 / 导出 -->
          <template v-else-if="backupMode">
            <button type="button" class="yc-key-back" @click="closeBackup">← 返回密钥列表</button>
            <div class="yc-config-form">
              <div class="yc-config-field">
                <label>备份密码（至少 6 位）</label>
                <input v-model="backupPassword" type="password" class="yc-key-password-input" placeholder="输入用于加解密备份的密码" autocomplete="new-password" />
              </div>
              <template v-if="backupMode === 'export'">
                <p class="yc-key-tip">导出内容包含本机全部密钥、供应商和模型配置，使用 PBKDF2 + AES-GCM 加密。</p>
                <button type="button" class="yc-config-save" :disabled="backupBusy" @click="doExport">{{ backupBusy ? '生成中…' : '生成加密备份' }}</button>
                <textarea v-if="backupText" v-model="backupText" readonly rows="5" class="yc-key-textarea" placeholder="备份内容"></textarea>
                <button v-if="backupText" type="button" class="yc-key-secondary-btn" @click="copyBackup">复制备份内容</button>
              </template>
              <template v-else>
                <textarea v-model="backupText" rows="5" class="yc-key-textarea" placeholder="粘贴 YCB1: 开头的加密备份内容"></textarea>
                <button type="button" class="yc-config-save" :disabled="backupBusy" @click="doImport">{{ backupBusy ? '导入中…' : '导入并恢复配置' }}</button>
              </template>
              <p v-if="errorMsg" class="yc-key-error">{{ errorMsg }}</p>
            </div>
          </template>

          <!-- 添加 / 编辑视图 -->
          <template v-else>
            <button type="button" class="yc-key-back" @click="closeEditor">← 返回密钥列表</button>
            <div class="yc-config-form">
              <div v-if="!editingProvider" class="yc-config-field">
                <label>密钥用途</label>
                <div class="yc-key-type-grid">
                  <button
                    v-for="opt in typeOptions"
                    :key="opt.value"
                    type="button"
                    class="yc-key-type-btn"
                    :class="{ active: formType === opt.value }"
                    @click="formType = opt.value"
                  >{{ opt.label }}</button>
                </div>
              </div>
              <div v-else class="yc-key-provider-note">
                当前编辑的是「{{ providerLabel(editingProvider) }}」密钥，仅替换密钥内容。
              </div>

              <div class="yc-config-field">
                <label>{{ editingId ? '新的 API Key' : 'API Key（支持一次粘贴多行）' }}</label>
                <textarea
                  v-if="!editingId"
                  v-model="formKey"
                  rows="3"
                  class="yc-key-textarea"
                  placeholder="粘贴 API Key，每行一个"
                  autocomplete="off"
                  spellcheck="false"
                ></textarea>
                <div v-else class="yc-key-input-wrapper">
                  <input
                    v-model="formKey"
                    :type="showKey ? 'text' : 'password'"
                    placeholder="留空仅修改用途；填入则替换原密钥"
                    autocomplete="new-password"
                    spellcheck="false"
                  />
                  <button type="button" class="yc-key-toggle" @click="showKey = !showKey" aria-label="显示或隐藏密钥">
                    <svg v-if="!showKey" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
                      <circle cx="12" cy="12" r="3"/>
                    </svg>
                    <svg v-else width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                      <path d="M17.94 17.94A10.07 10.07 0 0112 20c-7 0-11-8-11-8a18.45 18.45 0 015.06-5.94M9.9 4.24A9.12 9.12 0 0112 4c7 0 11 8 11 8a18.5 18.5 0 01-2.16 3.19m-6.72-1.07a3 3 0 11-4.24-4.24"/>
                      <line x1="1" y1="1" x2="23" y2="23"/>
                    </svg>
                  </button>
                </div>
                <p v-if="editingId" class="yc-key-edit-hint">原密钥：{{ editingMask }}（出于安全不回显完整明文）</p>
              </div>

              <p v-if="errorMsg" class="yc-key-error">{{ errorMsg }}</p>
              <button type="button" class="yc-config-save" :disabled="saving" @click="submit">
                {{ saving ? '保存中…' : (editingId ? '保存修改' : '保存到密钥池') }}
              </button>
            </div>
          </template>
        </div>
      </div>
    </div>
  </Transition>
</template>

<script setup lang="ts">
import { ref, reactive, watch } from 'vue'
import * as api from '@/api'
import { useToast } from '@/composables/useToast'
import { useConfirm } from '@/composables/useConfirm'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ (e: 'close'): void; (e: 'changed'): void }>()

const { showToast } = useToast()
const { confirm } = useConfirm()

const items = ref<any[]>([])
const active = reactive({ chat: '', image: '', video: '' })
const loading = ref(false)
const editorOpen = ref(false)
const editingId = ref('')
const editingMask = ref('')
const editingProvider = ref('')
const initialType = ref<'chat' | 'image' | 'video' | 'all'>('chat')
const formType = ref<'chat' | 'image' | 'video' | 'all'>('chat')
const formKey = ref('')
const showKey = ref(false)
const saving = ref(false)
const errorMsg = ref('')
const testingId = ref('')
const backupMode = ref<'' | 'export' | 'import'>('')
const backupPassword = ref('')
const backupText = ref('')
const backupBusy = ref(false)

const typeOptions = [
  { value: 'chat', label: '聊天' },
  { value: 'image', label: '图片' },
  { value: 'video', label: '视频' },
  { value: 'all', label: '通用（全部）' },
] as const

function normalizeType(item: any): 'chat' | 'image' | 'video' | 'all' {
  const types: string[] = item?.types || []
  if (item?.origin === 'provider') return 'all'
  if (types.includes('all') || types.length >= 2) return 'all'
  const t = types[0] || item?.type || 'chat'
  return (['chat', 'image', 'video', 'all'].includes(t) ? t : 'chat') as any
}

function typeLabel(item: any): string {
  if (item?.origin === 'provider') return '供应商'
  const types: string[] = item?.types || []
  if (types.includes('all') || types.length >= 3) return '通用'
  if (types.length > 1) {
    return types.map((t) => typeOptions.find((o) => o.value === t)?.label || t).join(' / ')
  }
  const t = normalizeType(item)
  return typeOptions.find((o) => o.value === t)?.label || '通用'
}

function providerLabel(pid: string): string {
  if (pid === 'agnes') return 'Agnes 供应商'
  if (pid === 'infistar') return 'Infistar 供应商'
  if (pid === 'custom') return '自定义网关'
  return '供应商'
}

function originLabel(item: any): string {
  if (item.source === 'env') return '来源：环境变量（只读）'
  if (item.origin === 'provider') return '来源：供应商配置'
  if (item.origin === 'user_keys') return '来源：手动添加'
  if (item.origin === 'api_keys') return '来源：通用密钥池'
  if (item.origin === 'api_key') return '来源：旧版单密钥'
  return '来源：本机配置'
}

async function load() {
  loading.value = true
  try {
    const d: any = await api.getConfigKeys()
    items.value = d?.keys || []
    active.chat = d?.active?.chat || ''
    active.image = d?.active?.image || ''
    active.video = d?.active?.video || ''
  } catch (e: any) {
    errorMsg.value = e?.message || '读取密钥池失败'
    showToast(errorMsg.value, 2500)
  } finally {
    loading.value = false
  }
}

function resetForm() {
  formKey.value = ''
  showKey.value = false
  errorMsg.value = ''
}

async function testItem(item: any) {
  if (testingId.value) return
  testingId.value = item.id
  try {
    const r: any = await api.testKeyPoolKey(item.id)
    showToast(r?.detail || (r?.ok ? '连接成功' : '测试失败'), r?.ok ? 2200 : 3200)
  } catch (e: any) {
    showToast(e?.message || '测试失败，请检查网络', 3000)
  } finally {
    testingId.value = ''
  }
}

function openBackup(mode: 'export' | 'import') {
  backupMode.value = mode
  backupPassword.value = ''
  backupText.value = ''
  errorMsg.value = ''
}

function closeBackup() {
  backupMode.value = ''
  backupPassword.value = ''
  backupText.value = ''
  errorMsg.value = ''
}

async function doExport() {
  errorMsg.value = ''
  if (backupPassword.value.length < 6) {
    errorMsg.value = '备份密码至少 6 位'
    return
  }
  backupBusy.value = true
  try {
    const r: any = await api.exportKeyBackup(backupPassword.value)
    if (r?.ok && r.backup) {
      backupText.value = r.backup
      showToast('备份已生成，请妥善保存', 2500)
    } else {
      errorMsg.value = r?.detail || '生成备份失败'
      showToast(errorMsg.value, 3000)
    }
  } catch (e: any) {
    errorMsg.value = e?.message || '生成备份失败'
    showToast(errorMsg.value, 3000)
  } finally {
    backupBusy.value = false
  }
}

async function doImport() {
  errorMsg.value = ''
  if (backupPassword.value.length < 6) {
    errorMsg.value = '备份密码至少 6 位'
    return
  }
  if (!backupText.value.trim()) {
    errorMsg.value = '请粘贴备份内容'
    return
  }
  backupBusy.value = true
  try {
    const r: any = await api.importKeyBackup(backupPassword.value, backupText.value.trim())
    if (r?.ok) {
      showToast(r.detail || '备份已导入', 2500)
      emit('changed')
      await load()
      closeBackup()
    } else {
      errorMsg.value = r?.detail || '导入失败'
      showToast(errorMsg.value, 3200)
    }
  } catch (e: any) {
    errorMsg.value = e?.message || '导入失败'
    showToast(errorMsg.value, 3200)
  } finally {
    backupBusy.value = false
  }
}

async function copyBackup() {
  try {
    await navigator.clipboard.writeText(backupText.value)
    showToast('备份内容已复制', 1800)
  } catch {
    showToast('复制失败，请长按备份文本手动复制', 2500)
  }
}

function openAdd() {
  editingId.value = ''
  editingMask.value = ''
  editingProvider.value = ''
  formType.value = 'chat'
  initialType.value = 'chat'
  resetForm()
  editorOpen.value = true
}

function openEdit(item: any) {
  if (item.source === 'env') return
  editingId.value = item.id
  editingMask.value = item.mask
  editingProvider.value = item.origin === 'provider' ? (item.provider || '') : ''
  formType.value = normalizeType(item)
  initialType.value = formType.value
  resetForm()
  editorOpen.value = true
}

function closeEditor() {
  editorOpen.value = false
  resetForm()
}

async function submit() {
  errorMsg.value = ''
  const raw = formKey.value.trim()
  if (!editingId.value && !raw) {
    errorMsg.value = '请粘贴 API Key'
    return
  }
  if (editingId.value && !raw && formType.value === normalizeType(items.value.find((i) => i.id === editingId.value))) {
    errorMsg.value = '请输入新密钥或修改用途'
    return
  }
  saving.value = true
  try {
    let r: any
    if (editingId.value) {
      const typeToSend = editingProvider.value || formType.value === initialType.value ? '' : formType.value
      r = await api.updateKeyPoolKey(editingId.value, typeToSend, raw)
    } else {
      r = await api.addKeyPoolKey(formType.value, raw)
    }
    if (r?.ok) {
      const added = Number(r.added ?? 0)
      if (editingId.value) {
        showToast('密钥已更新', 2000)
      } else if (added > 0) {
        showToast(`已保存 ${added} 把密钥`, 2000)
      } else {
        showToast('密钥已存在，无需重复添加', 2200)
      }
      await load()
      emit('changed')
      closeEditor()
    } else {
      errorMsg.value = r?.detail || '保存失败'
      showToast(errorMsg.value, 3000)
    }
  } catch (e: any) {
    errorMsg.value = e?.message || '网络异常，保存失败'
    showToast(errorMsg.value, 3000)
  } finally {
    saving.value = false
  }
}

async function removeItem(item: any) {
  if (item.source === 'env') return
  const ok = await confirm({
    title: '删除密钥',
    message: `确定删除 ${item.mask} 吗？删除后需要重新添加才能使用。`,
    confirmText: '删除',
    danger: true,
  })
  if (!ok) return
  try {
    const r: any = await api.removeConfigKey(item.id)
    if (r?.ok) {
      showToast('已删除密钥', 1800)
      await load()
      emit('changed')
    } else {
      showToast(r?.detail || '删除失败', 3000)
    }
  } catch (e: any) {
    showToast(e?.message || '网络异常，删除失败', 3000)
  }
}

watch(() => props.open, (v) => {
  if (v) {
    editorOpen.value = false
    backupMode.value = ''
    resetForm()
    load()
  }
})
</script>

<style scoped>
.yc-key-sheet { max-height: 86vh; }
.yc-key-summary {
  padding: 14px 16px;
  border-radius: 16px;
  background: var(--yc-surface);
  border: 1px solid var(--yc-border);
  margin-bottom: 12px;
}
.yc-key-summary-title { font-size: 14px; font-weight: 600; color: var(--yc-text-primary); }
.yc-key-summary-title span { color: var(--yc-brand-light); margin-left: 4px; }
.yc-key-summary-line {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  margin-top: 8px;
  font-size: 12px;
  color: var(--yc-text-secondary);
}
.yc-key-add-btn {
  width: 100%;
  min-height: 48px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  border-radius: 14px;
  border: 1px solid var(--yc-brand);
  background: var(--yc-brand-soft);
  color: var(--yc-brand-light);
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 12px;
  cursor: pointer;
}
.yc-key-empty {
  padding: 28px 16px;
  text-align: center;
  color: var(--yc-text-secondary);
  font-size: 13px;
  line-height: 1.7;
}
.yc-key-empty p { margin: 0 0 4px; color: var(--yc-text-primary); font-weight: 500; }
.yc-key-list { display: flex; flex-direction: column; gap: 8px; }
.yc-key-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 12px 12px 14px;
  border-radius: 14px;
  background: var(--yc-surface);
  border: 1px solid var(--yc-border);
}
.yc-key-row-main { flex: 1; min-width: 0; }
.yc-key-row-top { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.yc-key-mask {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 13px;
  color: var(--yc-text-primary);
  word-break: break-all;
}
.yc-key-badge {
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 999px;
  background: var(--yc-brand-soft);
  color: var(--yc-brand-light);
  white-space: nowrap;
}
.yc-key-badge--env { background: rgba(150, 150, 150, 0.18); color: var(--yc-text-secondary); }
.yc-key-badge--provider { background: rgba(120, 170, 255, 0.16); color: #9ec1ff; }
.yc-key-row-sub { margin-top: 5px; font-size: 11px; color: var(--yc-text-secondary); }
.yc-key-row-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 4px; flex-shrink: 0; max-width: 150px; }
.yc-key-backup-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 12px; }
.yc-key-secondary-btn {
  min-height: 44px;
  padding: 0 10px;
  border-radius: 12px;
  border: 1px solid var(--yc-border);
  background: var(--yc-surface);
  color: var(--yc-text-primary);
  font-size: 12px;
  cursor: pointer;
  margin-top: 8px;
}
.yc-key-password-input {
  width: 100%;
  box-sizing: border-box;
  border-radius: 12px;
  border: 1px solid var(--yc-border);
  background: var(--yc-surface);
  color: var(--yc-text-primary);
  padding: 12px;
  font-size: 14px;
}
.yc-key-action {
  min-height: 44px;
  padding: 0 10px;
  border-radius: 10px;
  border: 1px solid var(--yc-border);
  background: transparent;
  color: var(--yc-text-primary);
  font-size: 12px;
  cursor: pointer;
}
.yc-key-action:disabled { opacity: 0.4; cursor: not-allowed; }
.yc-key-action--danger { color: #ff8a80; border-color: rgba(255, 138, 128, 0.35); }
.yc-key-tip { margin: 14px 2px 0; font-size: 11px; color: var(--yc-text-secondary); line-height: 1.6; }
.yc-key-back {
  border: 0;
  background: transparent;
  color: var(--yc-brand-light);
  font-size: 13px;
  padding: 4px 0 12px;
  cursor: pointer;
}
.yc-key-type-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.yc-key-type-btn {
  min-height: 44px;
  border-radius: 12px;
  border: 1px solid var(--yc-border);
  background: var(--yc-surface);
  color: var(--yc-text-secondary);
  font-size: 13px;
  cursor: pointer;
}
.yc-key-type-btn.active { border-color: var(--yc-brand); background: var(--yc-brand-soft); color: var(--yc-brand-light); font-weight: 600; }
.yc-key-textarea {
  width: 100%;
  box-sizing: border-box;
  border-radius: 12px;
  border: 1px solid var(--yc-border);
  background: var(--yc-surface);
  color: var(--yc-text-primary);
  padding: 12px;
  font-size: 14px;
  line-height: 1.5;
  resize: vertical;
  min-height: 88px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}
.yc-key-provider-note {
  padding: 10px 12px;
  border-radius: 12px;
  background: var(--yc-surface);
  border: 1px solid var(--yc-border);
  font-size: 12px;
  color: var(--yc-text-secondary);
  line-height: 1.6;
}
.yc-key-edit-hint { margin: 6px 0 0; font-size: 11px; color: var(--yc-text-secondary); }
.yc-key-error { margin: 4px 0 0; color: #ff8a80; font-size: 12px; }
</style>