<script setup lang="ts">
import { ref } from 'vue'
import ShortDramaMode from '@/components/ShortDramaMode.vue'
import OneClickDrama from '@/components/OneClickDrama.vue'

defineEmits<{
  (e: 'close'): void
}>()

// 创作模式：oneclick = 一键短剧（默认），manual = 手动分镜
const mode = ref<'oneclick' | 'manual'>('oneclick')
</script>

<template>
  <div class="yc-drama-page">
    <header class="yc-drama-header">
      <button type="button" class="yc-drama-back" aria-label="返回" @click="$emit('close')">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="15 18 9 12 15 6"/>
        </svg>
      </button>
      <h1 class="yc-drama-title">短剧创作</h1>
      <div class="yc-drama-mode-switch">
        <button
          type="button"
          class="yc-drama-mode-btn"
          :class="{ 'yc-drama-mode-btn--active': mode === 'oneclick' }"
          @click="mode = 'oneclick'"
        >
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/></svg>
          一键
        </button>
        <button
          type="button"
          class="yc-drama-mode-btn"
          :class="{ 'yc-drama-mode-btn--active': mode === 'manual' }"
          @click="mode = 'manual'"
        >
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 013 3L7 19l-4 1 1-4L16.5 3.5z"/></svg>
          手动
        </button>
      </div>
    </header>
    <main class="yc-drama-content">
      <OneClickDrama v-if="mode === 'oneclick'" />
      <ShortDramaMode v-else />
    </main>
  </div>
</template>

<style scoped>
.yc-drama-page {
  display: flex;
  flex-direction: column;
  height: 100vh;
  height: 100dvh;
  background: var(--yc-bg);
  color: var(--yc-text-primary);
  overflow: hidden;
}

.yc-drama-header {
  flex-shrink: 0;
  height: 56px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 12px;
  background: var(--yc-card);
  border-bottom: 1px solid var(--yc-border);
  z-index: 100;
}

.yc-drama-back {
  width: 40px;
  height: 40px;
  min-height: 0;
  padding: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: var(--yc-radius-md);
  color: var(--yc-text-primary);
  transition: background var(--yc-dur) var(--yc-ease);
  flex-shrink: 0;
}

.yc-drama-back:hover {
  background: var(--yc-surface);
}

.yc-drama-title {
  font-size: 17px;
  font-weight: 700;
  margin: 0;
  flex: 1;
  text-align: center;
}

.yc-drama-mode-switch {
  display: flex;
  gap: 4px;
  background: var(--yc-surface);
  border-radius: 10px;
  padding: 3px;
  flex-shrink: 0;
}

.yc-drama-mode-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 6px 10px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--yc-text-secondary);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: all var(--yc-dur) var(--yc-ease);
}

.yc-drama-mode-btn--active {
  background: linear-gradient(135deg, var(--yc-brand, #7a9b7a), var(--yc-accent, #e8925a));
  color: #fff;
}

.yc-drama-content {
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  -webkit-overflow-scrolling: touch;
  padding: 0 14px;
}
</style>
