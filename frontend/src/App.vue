<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch } from 'vue'

function hideBrokenImage(e: Event) {
  const el = e.target as HTMLImageElement | null
  if (el) el.style.display = 'none'
}
import { useTheme } from '@/composables/useTheme'
import { useToast } from '@/composables/useToast'
import { useConfig } from '@/composables/useConfig'
import { useVoice } from '@/composables/useVoice'
import { useTasks } from '@/composables/useTasks'
import { useNavigation } from '@/composables/useNavigation'
import BottomNav from '@/components/BottomNav.vue'
import { defineAsyncComponent } from 'vue'
import LoadingSpinner from '@/components/LoadingSpinner.vue'
const asyncOptions = { loadingComponent: LoadingSpinner, delay: 200 }
const ChatView = defineAsyncComponent({ ...asyncOptions, loader: () => import('@/components/ChatView.vue') })
const StudioView = defineAsyncComponent({ ...asyncOptions, loader: () => import('@/components/StudioView.vue') })
const ProfileView = defineAsyncComponent({ ...asyncOptions, loader: () => import('@/components/ProfileView.vue') })
const HistorySidebar = defineAsyncComponent({ ...asyncOptions, loader: () => import('@/components/HistorySidebar.vue') })
const ProgressPage = defineAsyncComponent({ ...asyncOptions, loader: () => import('@/components/ProgressPage.vue') })
const ShortDramaPage = defineAsyncComponent({ ...asyncOptions, loader: () => import('@/components/ShortDramaPage.vue') })
import Toast from '@/components/Toast.vue'
import UsageLimitModal from '@/components/UsageLimitModal.vue'
import ConfirmModal from '@/components/ConfirmModal.vue'
import AdminAuthModal from '@/components/AdminAuthModal.vue'

const { visible: toastVisible, message: toastMessage, showToast } = useToast()
const { loadModels, renderWorkspaces, loadKeyInfo } = useConfig()
const { initVoiceSelector } = useVoice()
const { loadTaskList, startTaskListTimer, stopTaskListTimer } = useTasks()
const { parseHash, goHome } = useNavigation()
const { cycleTheme, themeIcon, themeLabel, initThemeListener } = useTheme()

type TabType = 'chat' | 'studio' | 'profile'
const activeTab = ref<TabType>('chat')
const showHistory = ref(false)
const isProgressPage = ref(false)
const progressTaskId = ref('')
const isDramaPage = ref(false)
const usageModalRef = ref()

function switchTab(tab: string) {
  activeTab.value = tab as TabType
  isProgressPage.value = false
  isDramaPage.value = false
  if (tab === 'chat') {
    loadTaskList()
    startTaskListTimer()
  } else {
    stopTaskListTimer()
  }
}

function handleThemeToggle() {
  cycleTheme()
  showToast(themeLabel.value, 2000)
}

function handleLogoClick() {
  activeTab.value = 'chat'
  isProgressPage.value = false
}

function openHistory() {
  showHistory.value = true
}

function handleSelectHistorySession(sessionId: string) {
  window.dispatchEvent(new CustomEvent('yc-load-session', { detail: { sessionId } }))
  showHistory.value = false
  activeTab.value = 'chat'
  isProgressPage.value = false
}

function handleNewChat() {
  window.dispatchEvent(new CustomEvent('yc-new-chat'))
  showHistory.value = false
  activeTab.value = 'chat'
  isProgressPage.value = false
}

function handleCloseProgress() {
  isProgressPage.value = false
  activeTab.value = 'chat'
  location.hash = ''
}

function handleHashChange() {
  const parsed = parseHash()
  if (parsed.view === 'progress' && parsed.taskId) {
    isProgressPage.value = true
    progressTaskId.value = parsed.taskId
  } else {
    isProgressPage.value = false
  }
}

function handleSwitchTabEvent(e: Event) {
  const tab = (e as CustomEvent).detail?.tab
  if (tab === 'studio' || tab === 'chat' || tab === 'profile') {
    switchTab(tab)
  }
}

function handleUsageLimitEvent() {
  usageModalRef.value?.show()
}

function handleOpenDrama() {
  isDramaPage.value = true
}

function handleCloseDrama() {
  isDramaPage.value = false
}

const originalTitle = document.title
watch(() => activeTab.value, (tab) => {
  if (tab === 'chat') {
    document.title = '柚创'
  } else if (tab === 'studio') {
    document.title = '创作台 · 柚创'
  } else {
    document.title = '我的 · 柚创'
  }
})

onMounted(async () => {
  initThemeListener()
  handleHashChange()
  window.addEventListener('hashchange', handleHashChange)
  window.addEventListener('yc-switch-tab', handleSwitchTabEvent)
  window.addEventListener('yc-usage-limit', handleUsageLimitEvent)
  window.addEventListener('yc-open-drama', handleOpenDrama)

  try {
    await renderWorkspaces()
    await loadModels()
    await loadKeyInfo()
  } catch (e) {
    console.error('Config init error:', e)
  }

  try {
    await initVoiceSelector()
  } catch (e) {
    console.error('Voice init error:', e)
  }

  await loadTaskList()
  startTaskListTimer()
})

onUnmounted(() => {
  stopTaskListTimer()
  document.title = originalTitle
  window.removeEventListener('hashchange', handleHashChange)
  window.removeEventListener('yc-switch-tab', handleSwitchTabEvent)
  window.removeEventListener('yc-usage-limit', handleUsageLimitEvent)
  window.removeEventListener('yc-open-drama', handleOpenDrama)
})
</script>

<template>
  <div class="yc-app no-horizontal-scroll">
    <template v-if="!isProgressPage && !isDramaPage">
      <header class="yc-header">
        <div class="yc-header-content">
          <div class="yc-header-left">
            <button
              v-if="activeTab === 'chat'"
              type="button"
              class="yc-header-btn"
              aria-label="历史对话"
              title="历史对话"
              @click="openHistory"
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
                <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
                <path d="M3 3v5h5"/>
                <path d="M12 7v5l4 2"/>
              </svg>
            </button>
            <button type="button" class="yc-header-brand-btn" aria-label="回到首页" @click="handleLogoClick">
              <img src="@/assets/logo.svg" width="28" height="28" alt="柚创" class="yc-header-logo" loading="lazy" @error="hideBrokenImage" />
              <span class="yc-header-brand">柚创</span>
            </button>
          </div>

          <div class="yc-header-actions">
            <button
              v-if="activeTab === 'chat'"
              type="button"
              class="yc-header-btn"
              aria-label="新建对话"
              title="新建对话"
              @click="handleNewChat"
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
                <path d="M12 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
                <path d="M18.375 2.625a1 1 0 0 1 3 3l-9.013 9.014a2 2 0 0 1-.853.505l-2.873.84a.5.5 0 0 1-.62-.62l.84-2.873a2 2 0 0 1 .506-.852z"/>
              </svg>
            </button>
            <button type="button" class="yc-header-btn" aria-label="切换主题" title="切换主题" @click="handleThemeToggle">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
                <path :d="themeIcon"/>
              </svg>
            </button>
          </div>
        </div>
      </header>

      <main class="yc-main">
        <Transition name="yc-tab-fade" mode="out-in">
          <ChatView v-if="activeTab === 'chat'" key="chat" />
          <StudioView v-else-if="activeTab === 'studio'" key="studio" />
          <ProfileView v-else key="profile" />
        </Transition>
      </main>

      <BottomNav :active-tab="activeTab" @update:active-tab="switchTab" />

      <HistorySidebar
        :is-open="showHistory"
        @close="showHistory = false"
        @select="handleSelectHistorySession"
        @new="handleNewChat"
      />
    </template>

    <ShortDramaPage
      v-else-if="isDramaPage"
      @close="handleCloseDrama"
    />

    <ProgressPage
      v-else
      :task-id="progressTaskId"
      @close="handleCloseProgress"
    />

    <Toast :visible="toastVisible" :message="toastMessage" />
    <UsageLimitModal ref="usageModalRef" />
    <ConfirmModal />
    <AdminAuthModal />
  </div>
</template>

<style scoped>
.yc-header-logo {
  margin-right: 6px;
  border-radius: 6px;
}
.yc-app {
  display: flex;
  flex-direction: column;
  height: 100vh;
  height: 100dvh;
  background: transparent;
  color: var(--yc-text-primary);
  overflow: hidden;
  position: relative;
}

/* 顶部一抹很淡的抹茶光晕，增加纵深又不抢内容 */
.yc-app::before {
  content: '';
  position: absolute;
  top: -160px;
  left: 50%;
  width: min(680px, 92vw);
  height: 320px;
  transform: translateX(-50%);
  background: radial-gradient(closest-side, rgba(122, 155, 122, 0.16), transparent 100%);
  pointer-events: none;
  z-index: 0;
}

.yc-header {
  flex-shrink: 0;
  height: 56px;
  z-index: 100;
  background: var(--yc-bg);
  background: color-mix(in srgb, var(--yc-bg) 74%, transparent);
  backdrop-filter: blur(18px) saturate(145%);
  -webkit-backdrop-filter: blur(18px) saturate(145%);
  border-bottom: 1px solid var(--yc-border);
  position: relative;
}

.yc-header::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: -1px;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(122, 155, 122, 0.35), rgba(232, 154, 94, 0.22), transparent);
  pointer-events: none;
}

.yc-header-content {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 100%;
  max-width: 980px;
  margin: 0 auto;
  padding: 0 20px;
}

.yc-header-left {
  display: flex;
  align-items: center;
  gap: 4px;
}

.yc-header-brand-btn {
  padding: 0 10px;
  min-height: 48px;
  display: flex;
  align-items: center;
  gap: 2px;
  cursor: pointer;
  border-radius: var(--yc-radius-md);
}

.yc-header-brand-btn:hover .yc-header-logo {
  transform: rotate(-6deg) scale(1.06);
}

.yc-header-logo {
  transition: transform 300ms var(--yc-ease-out);
  filter: drop-shadow(0 2px 6px rgba(0, 0, 0, 0.2));
}

.yc-header-brand {
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--yc-text-primary);
}

.yc-header-actions {
  display: flex;
  align-items: center;
  gap: 6px;
}

.yc-header-btn {
  width: 44px;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 14px;
  color: var(--yc-text-tertiary);
  transition: all var(--yc-dur) var(--yc-ease);
  flex-shrink: 0;
}

.yc-header-btn:hover {
  color: var(--yc-brand-light);
  background: var(--yc-brand-soft);
  transform: translateY(-1px);
}

.yc-header-btn:active {
  transform: scale(0.94);
}

.yc-main {
  flex: 1;
  overflow: hidden;
  position: relative;
  /* 高于底部导航（100）与顶栏（100），让主内容区内的底部弹层遮罩完整覆盖导航栏，避免弹层被导航栏压住 */
  z-index: 200;
}

.yc-tab-fade-enter-active,
.yc-tab-fade-leave-active {
  transition: opacity 300ms var(--yc-ease-out), transform 300ms var(--yc-ease-out);
}

.yc-tab-fade-enter-from {
  opacity: 0;
  transform: translateY(10px) scale(0.995);
}

.yc-tab-fade-leave-to {
  opacity: 0;
  transform: translateY(-10px) scale(0.995);
}
</style>