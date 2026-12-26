<template>
  <Teleport to="body">
    <Transition name="yc-sheet-fade">
      <div v-if="isOpen" class="yc-preset-mask" @click.self="close">
        <div class="yc-preset-sheet">
          <div class="yc-preset-header">
            <h3 class="yc-preset-title">风格预设</h3>
            <button type="button" class="yc-preset-close" aria-label="关闭" @click="close">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg>
            </button>
          </div>

          <!-- 分类筛选 -->
          <div class="yc-preset-cats">
            <button
              v-for="cat in cats"
              :key="cat.key"
              type="button"
              class="yc-preset-cat"
              :class="{ active: activeCat === cat.key }"
              @click="setCat(cat.key)"
            >
              {{ cat.label }}
            </button>
          </div>

          <!-- 加载态 -->
          <div v-if="loading" class="yc-preset-state">正在加载预设…</div>
          <div v-else-if="error" class="yc-preset-state yc-preset-error">
            {{ error }}
            <button type="button" class="yc-preset-retry" @click="reload">重试</button>
          </div>

          <!-- 预设网格 -->
          <div v-else-if="visiblePresets.length > 0" class="yc-preset-grid">
            <button
              v-for="preset in visiblePresets"
              :key="preset.id"
              type="button"
              class="yc-preset-card"
              @click="pick(preset)"
            >
              <span class="yc-preset-card-name">{{ displayName(preset) }}</span>
              <span class="yc-preset-card-prompt">{{ preset.prompt }}</span>
              <span v-if="!preset.builtin" class="yc-preset-card-tag">我的</span>
            </button>
          </div>
          <div v-else class="yc-preset-state">没有匹配的预设</div>

          <!-- 保存自定义预设 -->
          <form class="yc-preset-save" @submit.prevent="saveCustom">
            <input
              v-model="saveName"
              class="yc-preset-input"
              type="text"
              placeholder="给这条提示词起个名字"
              maxlength="24"
            />
            <button type="submit" class="yc-preset-save-btn" :disabled="!saveName.trim() || !(currentPrompt || '').trim()">
              保存当前提示词
            </button>
          </form>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { usePresets } from '@/composables/usePresets'
import type { Preset } from '@/types'

const props = defineProps<{
  isOpen: boolean
  currentPrompt?: string
}>()

const emit = defineEmits<{
  (e: 'update:isOpen', v: boolean): void
  (e: 'select', preset: Preset): void
  (e: 'toast', msg: string): void
}>()

const { systemPresets, userPresets, recentPresets, loading, error, load, touch, save } = usePresets()

const activeCat = ref<'recent' | 'all' | 'custom'>('recent')
const saveName = ref('')

function setCat(key: string) {
  activeCat.value = key as 'recent' | 'all' | 'custom'
}

const CAT_LABELS: Record<string, string> = {
  photographic: '摄影',
  cinematic: '电影感',
  oriental: '国风',
  painting: '绘画',
  animation: '动漫',
  fantasy: '幻想',
}

const cats = computed(() => {
  const list: { key: string; label: string }[] = [
    { key: 'recent', label: '最近' },
    { key: 'all', label: '全部' },
  ]
  const seen = new Set<string>()
  for (const p of systemPresets.value) {
    if (p.category && !seen.has(p.category)) {
      seen.add(p.category)
      list.push({ key: p.category, label: CAT_LABELS[p.category] || p.category })
    }
  }
  if (userPresets.value.length > 0) list.push({ key: 'custom', label: '我的' })
  return list
})

const visiblePresets = computed<Preset[]>(() => {
  if (activeCat.value === 'recent') return recentPresets()
  if (activeCat.value === 'custom') return userPresets.value
  if (activeCat.value === 'all') return [...systemPresets.value, ...userPresets.value]
  return systemPresets.value.filter((p) => p.category === activeCat.value)
})

const ID_LABELS: Record<string, string> = {
  docu_real: '纪实写实', golden_hour: '黄金时刻', studio_portrait: '棚拍人像',
  blockbuster: '大片质感', film_noir: '黑白黑色电影', moody_drama: '情绪剧情',
  ink_wash: '水墨丹青', wuxia: '武侠江湖', guofeng: '国风古韵',
  watercolor: '水彩', oil_classic: '古典油画', storybook: '童话绘本',
  anime_vivid: '鲜亮动漫', anime_retro: '复古动漫', pixel_art: '像素艺术',
  cyberpunk: '赛博朋克', dreamscape: '梦境幻境', epic_fantasy: '史诗奇幻',
}

function displayName(p: Preset): string {
  if (p.name && p.name !== p.id) return p.name
  return ID_LABELS[p.id] || p.id
}

function pick(preset: Preset) {
  touch(preset)
  emit('select', preset)
  close()
}

function close() {
  emit('update:isOpen', false)
}

function reload() {
  load()
}

async function saveCustom() {
  if (!saveName.value.trim()) return
  const ok = await save(saveName.value.trim(), props.currentPrompt || '')
  if (ok) {
    emit('toast', '预设已保存')
    saveName.value = ''
    activeCat.value = 'custom'
  } else {
    emit('toast', '保存失败，请稍后重试')
  }
}

watch(
  () => props.isOpen,
  (v) => {
    if (v) load()
  }
)

onMounted(() => {
  if (props.isOpen) load()
})
</script>

<style scoped>
.yc-preset-mask {
  position: fixed;
  inset: 0;
  z-index: 900;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  background: rgba(20, 24, 20, 0.5);
}
.yc-preset-sheet {
  width: 100%;
  max-width: 520px;
  height: 72vh;
  background: var(--color-paper, #fff);
  border-radius: 20px 20px 0 0;
  display: flex;
  flex-direction: column;
  padding: 16px 16px calc(20px + env(safe-area-inset-bottom, 0px));
  box-sizing: border-box;
  overflow: hidden;
}
.yc-preset-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.yc-preset-title {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
  color: var(--yc-text-primary);
}
.yc-preset-close {
  flex: 0 0 36px;
  width: 36px;
  height: 36px;
  min-height: 0;
  padding: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  aspect-ratio: 1 / 1;
  border: 1px solid var(--yc-border);
  border-radius: 50%;
  background: var(--yc-card);
  color: var(--yc-text-secondary);
  cursor: pointer;
  transition: background var(--yc-dur-fast) var(--yc-ease), color var(--yc-dur-fast) var(--yc-ease), border-color var(--yc-dur-fast) var(--yc-ease);
}
.yc-preset-close:hover {
  color: var(--yc-text-primary);
  border-color: var(--yc-border-hover);
  background: var(--yc-surface);
}
.yc-preset-close:active { transform: scale(0.94); }
.yc-preset-close svg { width: 16px; height: 16px; }
.yc-preset-cats {
  display: flex;
  gap: 8px;
  overflow-x: auto;
  padding: 1px 1px 10px;
  flex-shrink: 0;
  scrollbar-width: none;
  -webkit-overflow-scrolling: touch;
}
.yc-preset-cats::-webkit-scrollbar { display: none; }
.yc-preset-cat {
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
}
.yc-preset-cat.active {
  background: var(--yc-brand, #7a9b7a);
  border-color: var(--yc-brand, #7a9b7a);
  color: #fff;
}
.yc-preset-grid {
  flex: 1;
  overflow-y: auto;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 10px;
  align-content: start;
  padding: 2px 0;
}
.yc-preset-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px;
  border: 1px solid rgba(122, 155, 122, 0.18);
  border-radius: 14px;
  background: rgba(122, 155, 122, 0.06);
  text-align: left;
  cursor: pointer;
  min-height: 84px;
  position: relative;
}
.yc-preset-card:active {
  background: rgba(232, 146, 90, 0.14);
  border-color: var(--yc-accent, #e8925a);
}
.yc-preset-card-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-ink, #1a1b1c);
}
.yc-preset-card-prompt {
  font-size: 12px;
  color: var(--color-muted, #6b7280);
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  word-break: break-all;
}
.yc-preset-card-tag {
  position: absolute;
  top: 8px;
  right: 8px;
  font-size: 10px;
  padding: 2px 6px;
  border-radius: 8px;
  background: var(--yc-accent-warm);
  color: #fff;
}
.yc-preset-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  font-size: 13px;
  color: var(--yc-text-secondary);
}
.yc-preset-error {
  color: var(--yc-danger);
}
.yc-preset-retry {
  height: 34px;
  min-height: 0;
  padding: 0 16px;
  border: none;
  border-radius: 10px;
  background: var(--yc-brand, #7a9b7a);
  color: #fff;
  font-size: 13px;
  cursor: pointer;
}
.yc-preset-save {
  display: flex;
  gap: 8px;
  margin-top: 12px;
  flex-shrink: 0;
}
.yc-preset-input {
  flex: 1;
  height: 40px;
  padding: 0 12px;
  border: 1px solid rgba(122, 155, 122, 0.3);
  border-radius: 10px;
  background: var(--color-paper, #fff);
  font-size: 13px;
  color: var(--color-ink, #1a1b1c);
  box-sizing: border-box;
  outline: none;
}
.yc-preset-input:focus {
  border-color: var(--yc-brand, #7a9b7a);
}
.yc-preset-save-btn {
  height: 40px;
  min-height: 0;
  padding: 0 14px;
  border: none;
  border-radius: 10px;
  background: var(--yc-brand, #7a9b7a);
  color: #fff;
  font-size: 13px;
  cursor: pointer;
  white-space: nowrap;
}
.yc-preset-save-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.yc-sheet-fade-enter-active,
.yc-sheet-fade-leave-active {
  transition: opacity 0.18s ease;
}
.yc-sheet-fade-enter-active .yc-preset-sheet,
.yc-sheet-fade-leave-active .yc-preset-sheet {
  transition: transform 0.22s ease;
}
.yc-sheet-fade-enter-from,
.yc-sheet-fade-leave-to {
  opacity: 0;
}
.yc-sheet-fade-enter-from .yc-preset-sheet,
.yc-sheet-fade-leave-to .yc-preset-sheet {
  transform: translateY(24px);
}
</style>
