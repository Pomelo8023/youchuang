<template>
  <Transition name="yc-slide">
    <div v-if="isOpen" class="yc-history-container">
      <div class="yc-history-overlay" @click="$emit('close')"></div>

      <div class="yc-history-sidebar" @click.stop>
        <div class="yc-history-header">
          <h2 class="yc-history-title">历史对话</h2>
          <button type="button" class="yc-history-close" aria-label="关闭" @click="$emit('close')">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round">
              <path d="M18 6L6 18M6 6l12 12"/>
            </svg>
          </button>
        </div>

        <button type="button" class="yc-history-new" @click="newChat">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round">
            <path d="M12 5v14M5 12h14"/>
          </svg>
          新建对话
        </button>

        <div class="yc-history-search">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round">
            <circle cx="11" cy="11" r="8"/>
            <path d="M21 21l-4.35-4.35"/>
          </svg>
          <input v-model="searchQuery" type="text" placeholder="搜索会话..." class="yc-history-search-input" />
        </div>

        <div class="yc-history-content" @scroll="handleHistoryScroll">
          <div v-if="filteredSessions.length === 0" class="yc-history-empty">
            <p v-if="searchQuery">未找到相关会话</p>
            <p v-else>暂无历史对话</p>
          </div>

          <template v-for="group in displayGroups" :key="group.label">
            <div class="yc-history-group" v-if="group.items.length > 0">
              <div class="yc-history-group-label">{{ group.label }}</div>
              <div
                v-for="session in group.items"
                :key="session.id"
                class="yc-history-item"
                @click="selectSession(session.id)"
              >
                <div class="yc-history-item-header">
                  <span class="yc-history-item-title">{{ session.title }}</span>
                  <div class="yc-history-item-actions">
                    <button type="button" class="yc-history-item-btn" aria-label="重命名" @click.stop="startRename(session)">
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/>
                        <path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/>
                      </svg>
                    </button>
                    <button type="button" class="yc-history-item-btn yc-history-item-btn--danger" aria-label="删除" @click.stop="deleteDirect(session)">
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                        <polyline points="3 6 5 6 21 6"/>
                        <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"/>
                      </svg>
                    </button>
                  </div>
                </div>
                <div v-if="renamingId === session.id" class="yc-history-rename" @click.stop>
                  <input v-model="renameText" type="text" class="yc-history-rename-input" @keydown.enter.prevent="confirmRename(session)" @keydown.esc.prevent="cancelRename" />
                  <button type="button" class="yc-history-rename-btn" @click="confirmRename(session)">保存</button>
                  <button type="button" class="yc-history-rename-btn yc-history-rename-btn--cancel" @click="cancelRename">取消</button>
                </div>
                <div v-else class="yc-history-item-preview">{{ getPreview(session) }}</div>
              </div>
            </div>
          </template>
        </div>
      </div>
    </div>
  </Transition>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useToast } from '@/composables/useToast'
import { useConfirm } from '@/composables/useConfirm'

defineProps<{ isOpen: boolean }>()

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'select', sessionId: string): void
  (e: 'new'): void
}>()

const { showToast } = useToast()
const { confirm: showConfirm } = useConfirm()

interface ChatSession {
  id: string
  title: string
  messages: any[]
  created_at: number
  updated_at: number
}

const sessions = ref<ChatSession[]>([])
const searchQuery = ref('')
const renamingId = ref('')
const renameText = ref('')

// 分批渲染：历史会话多时不一次性渲染全部，滚动到底前每组追加一批
const GROUP_BATCH = 30
const groupLimit = ref(GROUP_BATCH)
const displayGroups = computed(() =>
  groupedSessions.value
    .map(g => ({ label: g.label, items: g.items.slice(0, groupLimit.value) }))
    .filter(g => g.items.length > 0)
)

function handleHistoryScroll(e: Event) {
  const el = e.target as HTMLElement
  if (!el) return
  if (el.scrollTop + el.clientHeight >= el.scrollHeight - 400) {
    const totalShown = displayGroups.value.reduce((n, g) => n + g.items.length, 0)
    const totalAll = groupedSessions.value.reduce((n, g) => n + g.items.length, 0)
    if (totalShown < totalAll) groupLimit.value += GROUP_BATCH
  }
}

// 搜索变化时重置分批，避免命中结果被旧的截断隐藏
watch(searchQuery, () => { groupLimit.value = GROUP_BATCH })

function loadSessions() {
  try {
    const data = localStorage.getItem('yc_chat_sessions')
    sessions.value = data ? JSON.parse(data).sort((a: ChatSession, b: ChatSession) => b.updated_at - a.updated_at) : []
  } catch {
    sessions.value = []
  }
}

function saveSessions() {
  localStorage.setItem('yc_chat_sessions', JSON.stringify(sessions.value))
}

const filteredSessions = computed(() => {
  if (!searchQuery.value.trim()) return sessions.value
  const q = searchQuery.value.trim().toLowerCase()
  return sessions.value.filter(s => (s.title || '').toLowerCase().includes(q))
})

const groupedSessions = computed(() => {
  const now = new Date()
  const today = new Date(now).setHours(0, 0, 0, 0)
  const yesterday = today - 86400000
  const weekAgo = today - 604800000

  const groups = {
    today: { label: '今天', items: [] as ChatSession[] },
    yesterday: { label: '昨天', items: [] as ChatSession[] },
    thisWeek: { label: '本周', items: [] as ChatSession[] },
    earlier: { label: '更早', items: [] as ChatSession[] },
  }

  filteredSessions.value.forEach(session => {
    const date = new Date(session.updated_at)
    const dayStart = new Date(date).setHours(0, 0, 0, 0)
    if (dayStart === today) groups.today.items.push(session)
    else if (dayStart === yesterday) groups.yesterday.items.push(session)
    else if (dayStart > weekAgo) groups.thisWeek.items.push(session)
    else groups.earlier.items.push(session)
  })

  return Object.values(groups).filter(g => g.items.length > 0)
})

function getPreview(session: ChatSession): string {
  const lastMsg = session.messages[session.messages.length - 1]
  if (!lastMsg) return '暂无消息'
  return lastMsg.content.slice(0, 30)
}

function selectSession(sessionId: string) {
  emit('select', sessionId)
  emit('close')
}

function newChat() {
  emit('new')
  emit('close')
  loadSessions()
}

function startRename(session: ChatSession) {
  renamingId.value = session.id
  renameText.value = session.title
}

function cancelRename() {
  renamingId.value = ''
  renameText.value = ''
}

function confirmRename(session: ChatSession) {
  const newTitle = renameText.value.trim()
  if (newTitle) {
    session.title = newTitle
    saveSessions()
  }
  cancelRename()
  loadSessions()
}

async function deleteDirect(session: ChatSession) {
  const ok = await showConfirm({
    title: '删除对话',
    message: `确定删除对话「${session.title || '未命名'}」吗？删除后不可恢复。`,
    confirmText: '删除',
    danger: true,
  })
  if (!ok) return
  sessions.value = sessions.value.filter(s => s.id !== session.id)
  saveSessions()
  loadSessions()
  showToast('已删除', 1500)
}

function handleStorageChange() {
  loadSessions()
}

onMounted(() => {
  loadSessions()
  window.addEventListener('storage', handleStorageChange)
  window.addEventListener('yc-chat-updated', handleStorageChange)
})

onUnmounted(() => {
  window.removeEventListener('storage', handleStorageChange)
  window.removeEventListener('yc-chat-updated', handleStorageChange)
})
</script>

<style scoped>
.yc-history-container {
  position: fixed;
  inset: 0;
  z-index: 200;
  display: flex;
}

.yc-history-overlay {
  position: absolute;
  inset: 0;
  background: rgba(0, 0, 0, 0.4);
  z-index: 1;
}

.yc-history-sidebar {
  position: relative;
  z-index: 2;
  width: 75%;
  max-width: 280px;
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  background: var(--yc-card);
  border-right: 1px solid var(--yc-border);
}

.yc-history-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 16px; flex-shrink: 0;
}
.yc-history-title { font-size: 18px; font-weight: 600; color: var(--yc-text-primary); }
.yc-history-close {
  width: 44px; height: 44px; min-height: 0; padding: 0; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  border-radius: 10px; color: var(--yc-text-tertiary);
}
.yc-history-close:hover { color: var(--yc-text-primary); background: var(--yc-surface); }

.yc-history-new {
  display: flex; align-items: center; justify-content: center; gap: 6px;
  margin: 12px 16px; padding: 10px; border-radius: 999px;
  background: var(--yc-brand); color: #FFFFFF; font-size: 14px; font-weight: 500;
  min-height: 44px; flex-shrink: 0;
}

.yc-history-search {
  display: flex; align-items: center; justify-content: center; gap: 6px;
  margin: 12px 16px; padding: 10px; border-radius: 999px;
  background: var(--yc-surface); border: 1px solid var(--yc-border);
  color: var(--yc-text-secondary); font-size: 14px; font-weight: 500;
  min-height: 44px; flex-shrink: 0;
}

.yc-history-search-input {
  flex: 1; background: transparent; border: none; outline: none;
  color: var(--yc-text-primary); font-size: 14px; font-family: inherit;
  height: 24px;
  min-height: 24px !important;
  line-height: 24px;
  padding: 0;
  min-width: 0;
  text-align: center;
}
.yc-history-search-input::placeholder { color: var(--yc-text-tertiary); }

.yc-history-content { flex: 1; overflow-y: auto; padding: 0 16px 16px; }
.yc-history-empty {
  text-align: center; color: var(--yc-text-tertiary);
  padding: 40px 0; font-size: 14px;
}
.yc-history-group { margin-bottom: 8px; }
.yc-history-group-label {
  font-size: 11px; font-weight: 600; color: var(--yc-text-tertiary);
  padding: 8px 4px 4px;
}
.yc-history-item {
  padding: 12px; border-radius: 12px; cursor: pointer;
  transition: background 260ms var(--yc-ease);
}
.yc-history-item:hover { background: var(--yc-surface); }
.yc-history-item-header {
  display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px;
}
.yc-history-item-title {
  font-size: 14px; font-weight: 500; color: var(--yc-text-primary);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  flex: 1;
}
.yc-history-item-actions { display: flex; gap: 4px; flex-shrink: 0; }
.yc-history-item-btn {
  width: 32px; height: 32px; min-height: 0; padding: 0; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  border-radius: 8px; color: var(--yc-text-tertiary);
}
.yc-history-item-btn:hover { color: var(--yc-text-primary); background: var(--yc-surface); }
.yc-history-item-btn--danger:hover { color: var(--yc-danger); }
.yc-history-item-preview {
  font-size: 12px; color: var(--yc-text-tertiary);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.yc-history-rename { display: flex; gap: 6px; margin-top: 8px; }
.yc-history-rename-input {
  flex: 1; padding: 8px; border-radius: 8px; background: var(--yc-surface);
  border: 1px solid var(--yc-brand); color: var(--yc-text-primary); font-size: 13px;
  font-family: inherit; min-width: 0; min-height: 36px;
}
.yc-history-rename-btn {
  padding: 8px 12px; border-radius: 8px; background: var(--yc-brand);
  color: #FFFFFF; font-size: 12px; min-height: 36px; flex-shrink: 0;
}
.yc-history-rename-btn--cancel {
  background: var(--yc-surface); color: var(--yc-text-secondary);
  border: 1px solid var(--yc-border);
}

.yc-slide-enter-active, .yc-slide-leave-active {
  transition: opacity 260ms var(--yc-ease);
}
.yc-slide-enter-from, .yc-slide-leave-to { opacity: 0; }
.yc-slide-enter-from .yc-history-sidebar,
.yc-slide-leave-to .yc-history-sidebar { transform: translateX(-100%); }
</style>