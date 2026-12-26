<template>
  <div class="yc-gallery">
    <div class="yc-gallery-header">
      <h3 class="yc-gallery-title">产物画廊</h3>
      <button type="button" class="yc-gallery-close" aria-label="关闭" @click="close">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg>
      </button>
    </div>

    <!-- 筛选 -->
    <div class="yc-gallery-filters">
      <div class="yc-gallery-filter-row">
        <button v-for="f in filterTabs" :key="f.key" type="button" class="yc-gallery-chip" :class="{ active: gallery.filter === f.key }" :aria-pressed="gallery.filter === f.key" @click="gallery.setFilter(f.key as any)">{{ f.label }}</button>
      </div>
      <div class="yc-gallery-filter-row">
        <button v-for="s in statusTabs" :key="s.key" type="button" class="yc-gallery-chip yc-gallery-chip-soft" :class="{ active: gallery.status === s.key }" :aria-pressed="gallery.status === s.key" @click="gallery.setStatus(s.key as any)">{{ s.label }}</button>
      </div>
    </div>

    <!-- 加载 / 空态 / 错误 -->
    <div v-if="gallery.loading" class="yc-gallery-state">正在加载产物…</div>
    <div v-else-if="gallery.error" class="yc-gallery-state yc-gallery-error">
      {{ gallery.error }}
      <button type="button" class="yc-gallery-retry" @click="gallery.load()">重试</button>
    </div>
    <div v-else-if="gallery.items.length === 0" class="yc-gallery-state">还没有完成的作品，去创作台生成一个吧</div>

    <!-- 网格 -->
    <div v-else class="yc-gallery-grid" @scroll="handleGridScroll">
      <button
        v-for="item in visibleItems"
        :key="item.task_id"
        type="button"
        class="yc-gallery-card"
        @click="openItem(item)"
      >
        <div class="yc-gallery-media">
          <video
            v-if="item.kind === 'video' && thumbUrl(item)"
            :src="thumbUrl(item)"
            muted
            playsinline
            preload="metadata"
          ></video>
          <img v-else-if="item.kind === 'video' && !thumbUrl(item)" :src="mediaUrl(item)" alt="" loading="lazy" />
          <img v-else :src="mediaUrl(item)" alt="" loading="lazy" />
          <span class="yc-gallery-kind">{{ item.kind === 'video' ? '视频' : '图片' }}</span>
          <span class="yc-gallery-status" :class="'st-' + item.status">{{ statusLabel(item.status) }}</span>
        </div>
        <div class="yc-gallery-meta">
          <span class="yc-gallery-name">{{ item.title || item.task_id.slice(0, 8) }}</span>
          <span class="yc-gallery-desc">{{ item.description || typeLabel(item.task_type) }}</span>
        </div>
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useGallery, type GalleryFilter, type GalleryStatus } from '@/composables/useGallery'
import { useNavigation } from '@/composables/useNavigation'
import { resolveApiUrl } from '@/api'
import type { GalleryItem } from '@/types'

// 分批渲染：图库数据量大时不一次性渲染全部，滚动到底部前再追加一批
const BATCH_SIZE = 48
const visibleCount = ref(BATCH_SIZE)
const visibleItems = computed(() => gallery.items.slice(0, visibleCount.value))

function handleGridScroll(e: Event) {
  const el = e.target as HTMLElement
  if (!el) return
  if (el.scrollTop + el.clientHeight >= el.scrollHeight - 400) {
    if (visibleCount.value < gallery.items.length) {
      visibleCount.value = Math.min(visibleCount.value + BATCH_SIZE, gallery.items.length)
    }
  }
}

// 切换筛选/状态时重置分批，避免停留在旧数据尾部
watch(
  () => [gallery.filter, gallery.status],
  () => { visibleCount.value = BATCH_SIZE }
)

const emit = defineEmits<{ (e: 'close'): void }>()

const gallery = useGallery()
const { goProgress } = useNavigation()

const filterTabs: { key: GalleryFilter; label: string }[] = [
  { key: 'all', label: '全部类型' },
  { key: 'video', label: '视频' },
  { key: 'image', label: '图片' },
]
const statusTabs: { key: GalleryStatus; label: string }[] = [
  { key: 'all', label: '全部状态' },
  { key: 'completed', label: '已完成' },
  { key: 'running', label: '生成中' },
  { key: 'failed', label: '失败' },
]

const TYPE_LABELS: Record<string, string> = {
  simple: '普通视频',
  creative: '创意视频',
  manuscript: '剧本视频',
  anchor: '锚点视频',
  poetry: '诗歌视频',
  image: '图片',
}

function typeLabel(t: string): string {
  return TYPE_LABELS[t] || t
}

function statusLabel(s: string): string {
  const map: Record<string, string> = {
    completed: '已完成',
    running: '生成中',
    queued: '排队中',
    retrying: '重试中',
    pending: '排队中',
    failed: '失败',
  }
  return map[s] || s
}

function mediaUrl(item: GalleryItem): string {
  return resolveApiUrl(item.media_url)
}

function thumbUrl(item: GalleryItem): string {
  return item.thumb_url ? resolveApiUrl(item.thumb_url) : ''
}

function openItem(item: GalleryItem) {
  goProgress(item.task_id, 'list')
}

function close() {
  emit('close')
}

onMounted(() => {
  gallery.load()
})
</script>

<style scoped>
.yc-gallery {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  padding: 2px 2px 0;
}

.yc-gallery-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 36px;
  margin-bottom: 14px;
  flex-shrink: 0;
}

.yc-gallery-title {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: var(--yc-text-primary);
}

/* 图标按钮：显式 min-height:0，避免被全局 button { min-height:48px } 拉成椭圆 */
.yc-gallery-close {
  flex: 0 0 36px;
  width: 36px;
  height: 36px;
  min-height: 0;
  padding: 0;
  aspect-ratio: 1 / 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--yc-border);
  border-radius: 50%;
  background: var(--yc-card);
  color: var(--yc-text-secondary);
  box-shadow: var(--yc-shadow-1);
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition: background var(--yc-dur-fast) var(--yc-ease), color var(--yc-dur-fast) var(--yc-ease), border-color var(--yc-dur-fast) var(--yc-ease);
}
.yc-gallery-close:hover {
  background: var(--yc-surface);
  border-color: var(--yc-border-hover);
  color: var(--yc-text-primary);
}
.yc-gallery-close:active { transform: scale(0.94); }
.yc-gallery-close svg { width: 16px; height: 16px; }

.yc-gallery-filters {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 14px;
  flex-shrink: 0;
}
.yc-gallery-filter-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 1px;
  overflow-x: auto;
  scrollbar-width: none;
  -webkit-overflow-scrolling: touch;
}
.yc-gallery-filter-row::-webkit-scrollbar { display: none; }

.yc-gallery-chip {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 32px;
  min-height: 0;
  padding: 0 14px;
  line-height: 1;
  white-space: nowrap;
  border: 1px solid rgba(122, 155, 122, 0.28);
  border-radius: 999px;
  background: var(--yc-card);
  font-size: 13px;
  font-weight: 500;
  color: var(--yc-text-secondary);
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition: background var(--yc-dur-fast) var(--yc-ease), color var(--yc-dur-fast) var(--yc-ease), border-color var(--yc-dur-fast) var(--yc-ease);
}
.yc-gallery-chip:hover {
  border-color: var(--yc-border-hover);
  color: var(--yc-text-primary);
}
.yc-gallery-chip.active {
  background: var(--yc-brand);
  border-color: var(--yc-brand);
  color: #fff;
  font-weight: 600;
}
.yc-gallery-chip-soft {
  border-color: rgba(232, 154, 94, 0.35);
  color: var(--yc-accent-warm);
}
.yc-gallery-chip-soft:hover {
  border-color: rgba(232, 154, 94, 0.6);
  color: var(--yc-accent-warm);
}
.yc-gallery-chip-soft.active {
  background: var(--yc-accent-warm);
  border-color: var(--yc-accent-warm);
  color: #fff;
}

.yc-gallery-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 40px 16px;
  text-align: center;
  font-size: 13px;
  line-height: 1.6;
  color: var(--yc-text-secondary);
}
.yc-gallery-error { color: var(--yc-danger); }
.yc-gallery-retry {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 36px;
  min-height: 0;
  padding: 0 20px;
  border: none;
  border-radius: 999px;
  background: var(--yc-brand);
  color: #fff;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.yc-gallery-grid {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
  gap: 12px 10px;
  align-content: start;
  padding: 2px 2px 20px;
  -webkit-overflow-scrolling: touch;
}

.yc-gallery-card {
  display: flex;
  flex-direction: column;
  min-height: 0;
  border: none;
  padding: 0;
  border-radius: 14px;
  background: transparent;
  text-align: left;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}
.yc-gallery-media {
  position: relative;
  aspect-ratio: 9 / 16;
  border-radius: 14px;
  overflow: hidden;
  background: var(--yc-surface);
  border: 1px solid var(--yc-border);
}
.yc-gallery-media video,
.yc-gallery-media img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.yc-gallery-kind,
.yc-gallery-status {
  position: absolute;
  left: 8px;
  font-size: 10px;
  line-height: 1.4;
  padding: 2px 7px;
  border-radius: 8px;
  background: rgba(14, 18, 16, 0.62);
  color: #fff;
  backdrop-filter: blur(4px);
}
.yc-gallery-kind { top: 8px; }
.yc-gallery-status { bottom: 8px; }
.yc-gallery-status.st-completed { background: rgba(85, 122, 87, 0.9); }
.yc-gallery-status.st-running,
.yc-gallery-status.st-pending { background: rgba(216, 133, 74, 0.9); }
.yc-gallery-status.st-failed { background: rgba(217, 83, 79, 0.9); }

.yc-gallery-meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 7px 2px 0;
}
.yc-gallery-name {
  font-size: 12.5px;
  font-weight: 500;
  color: var(--yc-text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.yc-gallery-desc {
  font-size: 11px;
  color: var(--yc-text-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
