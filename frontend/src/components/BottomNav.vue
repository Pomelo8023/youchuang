<template>
  <div class="yc-bottom-nav-wrapper" :class="{ 'yc-bottom-nav-hidden': keyboardOpen }">
    <nav class="yc-bottom-nav" aria-label="底部导航">
      <div class="yc-bottom-nav-content">
        <button
          v-for="tab in tabs"
          :key="tab.id"
          type="button"
          class="yc-bottom-nav-item"
          :class="{ 'yc-bottom-nav-item--active': activeTab === tab.id }"
          :aria-label="tab.label"
          @click="switchTab(tab.id)"
        >
          <span class="yc-bottom-nav-pill">
            <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
              <!-- 聊天：圆润对话气泡 -->
              <path v-if="tab.id === 'chat'" d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/>
              <!-- 创作台：AI 星芒魔法 -->
              <template v-else-if="tab.id === 'studio'">
                <path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/>
                <path d="M20 3v4"/>
                <path d="M22 5h-4"/>
              </template>
              <!-- 我的：圆润人像 -->
              <template v-else>
                <circle cx="12" cy="8" r="4"/>
                <path d="M6 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2"/>
              </template>
            </svg>
            <span class="yc-bottom-nav-label">{{ tab.label }}</span>
          </span>
        </button>
      </div>
    </nav>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'

interface Tab {
  id: 'chat' | 'studio' | 'profile'
  label: string
}

const tabs: Tab[] = [
  { id: 'chat', label: '聊天' },
  { id: 'studio', label: '创作台' },
  { id: 'profile', label: '我的' },
]

defineProps<{
  activeTab: string
}>()

const emit = defineEmits<{
  (e: 'update:activeTab', tab: string): void
}>()

const keyboardOpen = ref(false)

function switchTab(tab: string) {
  emit('update:activeTab', tab)
}

function setupKeyboardListener() {
  if (!window.visualViewport) return
  const vv = window.visualViewport

  const handleResize = () => {
    const keyboardHeight = window.innerHeight - vv.height
    if (keyboardHeight > 100) {
      keyboardOpen.value = true
    } else {
      setTimeout(() => {
        keyboardOpen.value = false
      }, 200)
    }
  }

  vv.addEventListener('resize', handleResize)
}

onMounted(() => {
  setupKeyboardListener()
})
</script>

<style scoped>
.yc-bottom-nav-wrapper {
  flex-shrink: 0;
  padding: 6px 16px;
  padding-bottom: calc(12px + env(safe-area-inset-bottom));
  background: transparent;
  z-index: 100;
  transition: opacity 260ms cubic-bezier(0.4, 0, 0.2, 1), transform 260ms cubic-bezier(0.4, 0, 0.2, 1);
}

.yc-bottom-nav-hidden {
  opacity: 0;
  transform: translateY(20px);
  pointer-events: none;
}

.yc-bottom-nav {
  max-width: 420px;
  margin: 0 auto;
  border-radius: 999px;
  border: 1px solid var(--yc-border);
  background: var(--yc-card);
  background: color-mix(in srgb, var(--yc-card) 88%, transparent);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  box-shadow: 0 6px 24px rgba(0, 0, 0, 0.16);
}

.yc-bottom-nav-content {
  display: flex;
  align-items: center;
  justify-content: space-around;
  height: 58px;
  margin: 0 auto;
  gap: 6px;
  padding: 0 8px;
}

.yc-bottom-nav-item {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 1;
  min-height: 48px;
  cursor: pointer;
}

.yc-bottom-nav-pill {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 8px 18px;
  border-radius: 999px;
  color: var(--yc-text-tertiary);
  transition: background-color 200ms var(--yc-ease), color 200ms var(--yc-ease), box-shadow 200ms var(--yc-ease), padding 200ms var(--yc-ease);
  font-size: 13px;
  font-weight: 500;
  white-space: nowrap;
}

.yc-bottom-nav-item:hover .yc-bottom-nav-pill {
  color: var(--yc-text-primary);
  background-color: var(--yc-surface);
}

.yc-bottom-nav-item--active .yc-bottom-nav-pill,
.yc-bottom-nav-item--active:hover .yc-bottom-nav-pill {
  background-color: var(--yc-brand);
  color: #FFFFFF;
  box-shadow: 0 4px 12px rgba(122, 155, 122, 0.28);
}

.yc-bottom-nav-label {
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.02em;
}
</style>