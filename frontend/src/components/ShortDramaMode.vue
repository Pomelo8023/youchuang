<template>
  <div class="yc-drama">
    <!-- 顶部操作栏 -->
    <div class="yc-drama-toolbar">
      <div class="yc-drama-toolbar-left">
        <span class="yc-drama-count">{{ dramaForm.scenes.length }} 个分镜</span>
        <span v-if="beautifiedCount > 0" class="yc-drama-beautified">{{ beautifiedCount }} 个已美化</span>
      </div>
      <div class="yc-drama-toolbar-right">
        <button type="button" class="yc-drama-tool-btn" @click="showScriptSheet = true">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
          剧本拆分
        </button>
        <button type="button" class="yc-drama-tool-btn" @click="beautifyAll" :disabled="beautifying">
          <svg v-if="beautifying" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="yc-spin"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg>
          <svg v-else width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2l2.4 7.4H22l-6.2 4.5 2.4 7.4L12 16.8 5.8 21.3l2.4-7.4L2 9.4h7.6z"/></svg>
          {{ beautifying ? '美化中...' : 'AI一键美化' }}
        </button>
      </div>
    </div>

    <!-- 全局设置 -->
    <div class="yc-drama-global">
      <div class="yc-drama-global-row">
        <div class="yc-drama-field" @click="openPicker('sceneCount')">
          <label>分镜数</label>
          <div class="yc-drama-picker"><span>{{ dramaForm.sceneCount }}</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
        </div>
        <div class="yc-drama-field" @click="openPicker('resolution')">
          <label>分辨率</label>
          <div class="yc-drama-picker"><span>{{ getResolutionLabel(dramaForm.resolution) }}</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
        </div>
        <div class="yc-drama-field" @click="openPicker('duration')">
          <label>单镜时长</label>
          <div class="yc-drama-picker"><span>{{ dramaForm.duration }}秒</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
        </div>
      </div>
      <div class="yc-drama-field" @click="openStylePicker">
        <label>整体风格</label>
        <div class="yc-drama-picker"><span>{{ getStyleLabel(dramaForm.style) }}</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
      </div>
      <!-- 链式收尾帧开关 -->
      <div class="yc-drama-chain">
        <label class="yc-drama-chain-label">
          <input type="checkbox" v-model="dramaForm.chainFrames" class="yc-drama-checkbox" />
          <span class="yc-drama-checkbox-custom"></span>
        </label>
      </div>

      <!-- 角色参考图 -->
      <div class="yc-drama-ref-section">
        <label class="yc-drama-ref-label">角色参考图（1-3张，锁定角色外观）</label>
        <div class="yc-drama-ref-list">
          <div v-for="(ref, ridx) in dramaForm.characterRefs" :key="ridx" class="yc-drama-ref-item">
            <img :src="getImageUrl(ref)" class="yc-drama-ref-thumb" alt="角色参考" />
            <button type="button" class="yc-drama-ref-remove" @click="removeCharRef(ridx)"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
          </div>
          <button v-if="dramaForm.characterRefs.length < 3" type="button" class="yc-drama-ref-add" @click="triggerCharRefUpload">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
            <span>添加角色</span>
          </button>
        </div>
        <input ref="charRefInput" type="file" accept="image/*" class="yc-hidden" @change="handleCharRef($event)" />
      </div>

      <!-- 场景参考图 -->
      <div class="yc-drama-ref-section">
        <label class="yc-drama-ref-label">场景参考图（锁定场景风格）</label>
        <div class="yc-drama-ref-list">
          <div v-if="dramaForm.sceneRef" class="yc-drama-ref-item">
            <img :src="getImageUrl(dramaForm.sceneRef)" class="yc-drama-ref-thumb" alt="场景参考" />
            <button type="button" class="yc-drama-ref-remove" @click="removeSceneRef"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
          </div>
          <button v-if="!dramaForm.sceneRef" type="button" class="yc-drama-ref-add" @click="triggerSceneRefUpload">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
            <span>添加场景</span>
          </button>
        </div>
        <input ref="sceneRefInput" type="file" accept="image/*" class="yc-hidden" @change="handleSceneRef($event)" />
      </div>
    </div>

    <!-- 分镜列表 -->
    <div class="yc-drama-scenes">
      <div v-for="(scene, idx) in dramaForm.scenes" :key="idx" class="yc-drama-scene-card">
        <div class="yc-drama-scene-header">
          <div class="yc-drama-scene-title">
            <span class="yc-drama-scene-num">{{ idx + 1 }}</span>
            <span>分镜 {{ idx + 1 }}</span>
            <span v-if="scene.beautified" class="yc-drama-scene-badge">已美化</span>
            <span v-if="idx > 0 && dramaForm.chainFrames" class="yc-drama-scene-badge yc-drama-scene-badge--chain">链式</span>
          </div>
          <div class="yc-drama-scene-actions">
            <button type="button" class="yc-drama-icon-btn" title="AI美化此分镜" @click="beautifyScene(idx)" :disabled="beautifying">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2l2.4 7.4H22l-6.2 4.5 2.4 7.4L12 16.8 5.8 21.3l2.4-7.4L2 9.4h7.6z"/></svg>
            </button>
            <button v-if="dramaForm.scenes.length > 1" type="button" class="yc-drama-icon-btn yc-drama-icon-btn--danger" title="删除分镜" @click="removeScene(idx)">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg>
            </button>
          </div>
        </div>

        <!-- 分镜描述 -->
        <div class="yc-drama-scene-body">
          <textarea v-model="scene.prompt" rows="3" :placeholder="`描述分镜 ${idx + 1} 的画面、动作、台词...`" class="yc-drama-scene-textarea"></textarea>

          <!-- 参考图上传 -->
          <div class="yc-drama-scene-image">
            <button type="button" class="yc-drama-upload-btn" @click="triggerImageUpload(idx)">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
              {{ scene.image ? '更换参考图' : '上传参考图' }}
            </button>
            <div v-if="scene.image" class="yc-drama-image-preview">
              <img :src="getImageUrl(scene.image)" class="yc-drama-image-thumb" alt="参考图" />
              <button type="button" class="yc-drama-image-remove" @click="removeImage(idx)"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
            </div>
            <input :ref="el => setFileInput(el, idx)" type="file" accept="image/*" class="yc-hidden" @change="handleImage($event, idx)" />
          </div>

          <!-- 专业镜头选项（每个分镜独立） -->

          <!-- 尾帧上传 -->
          <div class="yc-drama-scene-image">
            <button type="button" class="yc-drama-upload-btn yc-drama-upload-btn--secondary" @click="triggerEndFrameUpload(idx)">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="4" width="20" height="16" rx="2"/><line x1="7" y1="4" x2="7" y2="20"/><line x1="17" y1="4" x2="17" y2="20"/></svg>
              {{ scene.endFrame ? '更换尾帧' : '上传尾帧' }}
            </button>
            <div v-if="scene.endFrame" class="yc-drama-image-preview">
              <img :src="getImageUrl(scene.endFrame)" class="yc-drama-image-thumb" alt="尾帧" />
              <button type="button" class="yc-drama-image-remove" @click="removeEndFrame(idx)"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
            </div>
            <input :ref="el => setEndFrameInput(el, idx)" type="file" accept="image/*" class="yc-hidden" @change="handleEndFrame($event, idx)" />
          </div>

          <!-- 分镜级链式开关（除第一个分镜外） -->
          <div v-if="idx > 0" class="yc-drama-scene-chain">
            <label class="yc-drama-chain-label">
              <input type="checkbox" v-model="scene.chainEnabled" class="yc-drama-checkbox" />
              <span class="yc-drama-checkbox-custom"></span>
              <span class="yc-drama-chain-text">与上一镜头链式衔接</span>
            </label>
          </div>
          <ProfessionalPromptOptions v-model="scene.proOptions" :show-character-consistency="true" :type="'video'" />
        </div>
      </div>

      <!-- 添加分镜按钮 -->
      <button type="button" class="yc-drama-add-scene" @click="addScene" :disabled="dramaForm.scenes.length >= 20">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
        添加分镜
      </button>
    </div>

    <!-- 底部提交栏 -->
    <div class="yc-drama-submit-bar">
      <div class="yc-drama-submit-info">
        <span>{{ filledCount }}/{{ dramaForm.scenes.length }} 分镜已填写</span>
      </div>
      <button type="button" class="yc-drama-submit-btn" :disabled="!canSubmit || submitting" @click="submitDrama">
        <span v-if="submitting" class="yc-spinner"></span>
        {{ submitting ? '创作中...' : '开始生成短剧' }}
      </button>
    </div>

    <!-- 剧本拆分 Sheet -->
    <Transition name="yc-sheet">
      <div v-if="showScriptSheet" class="yc-sheet-overlay" @click="showScriptSheet = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">剧本一键拆分</h3>
          <div class="yc-sheet-content">
            <textarea v-model="scriptText" rows="6" placeholder="粘贴剧本内容，AI会自动按场景拆分成多个分镜..." class="yc-drama-script-input"></textarea>
            <button type="button" class="yc-drama-parse-btn" :disabled="parsing || !scriptText.trim()" @click="parseScript">
              <svg v-if="parsing" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="yc-spin"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg>
              {{ parsing ? '拆分中...' : 'AI拆分分镜' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 通用选择器 Sheet -->
    <Transition name="yc-sheet">
      <div v-if="pickerOpen" class="yc-sheet-overlay" @click="pickerOpen = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">{{ pickerTitle }}</h3>
          <div class="yc-sheet-content">
            <div class="yc-drama-picker-list">
              <button
                v-for="opt in pickerOptions"
                :key="opt.value"
                type="button"
                class="yc-drama-picker-item"
                :class="{ 'yc-drama-picker-item--active': isPickerSelected(opt.value) }"
                @click="selectPicker(opt.value)"
              >
                {{ opt.label }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 风格选择 Sheet -->
    <Transition name="yc-sheet">
      <div v-if="stylePickerOpen" class="yc-sheet-overlay" @click="stylePickerOpen = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">选择风格</h3>
          <div class="yc-sheet-content">
            <div class="yc-drama-picker-list">
              <button
                v-for="(style, key) in VIDEO_STYLES"
                :key="key"
                type="button"
                class="yc-drama-picker-item"
                :class="{ 'yc-drama-picker-item--active': dramaForm.style === key }"
                @click="selectStyle(key)"
              >
                {{ style.label }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed } from 'vue'
import ProfessionalPromptOptions from '@/components/ProfessionalPromptOptions.vue'
import { VIDEO_STYLES } from '@/utils/promptBuilder'
import { useUsage } from '@/composables/useUsage'
import { useToast } from '@/composables/useToast'
import * as api from '@/api'

interface ProOptions {
  styleKey: string
  shotType: string
  cameraMovement: string
  lens: string
  lighting: string
  colorPalette: string
  characterConsistency: boolean
}

interface DramaScene {
  prompt: string
  image: File | null
  endFrame: File | null
  chainEnabled: boolean
  beautified: boolean
  proOptions: ProOptions
}

const { showToast } = useToast()

const defaultProOptions = (): ProOptions => ({
  styleKey: '',
  shotType: '',
  cameraMovement: '',
  lens: '',
  lighting: '',
  colorPalette: '',
  characterConsistency: false,
})

const dramaForm = reactive({
  sceneCount: 4,
  scenes: [
    { prompt: '', image: null, endFrame: null, chainEnabled: true, beautified: false, proOptions: defaultProOptions() },
    { prompt: '', image: null, endFrame: null, chainEnabled: true, beautified: false, proOptions: defaultProOptions() },
    { prompt: '', image: null, endFrame: null, chainEnabled: true, beautified: false, proOptions: defaultProOptions() },
    { prompt: '', image: null, endFrame: null, chainEnabled: true, beautified: false, proOptions: defaultProOptions() },
  ] as DramaScene[],
  resolution: '9:16',
  duration: 5,
  style: '',
  chainFrames: true,
  characterRefs: [] as File[],
  sceneRef: null as File | null,
})

const submitting = ref(false)
const beautifying = ref(false)
const parsing = ref(false)
const scriptText = ref('')
const showScriptSheet = ref(false)

const pickerOpen = ref(false)
const pickerType = ref('')
const stylePickerOpen = ref(false)
const fileInputs = ref<(HTMLInputElement | null)[]>([])
const endFrameInputs = ref<(HTMLInputElement | null)[]>([])
const charRefInput = ref<HTMLInputElement | null>(null)
const sceneRefInput = ref<HTMLInputElement | null>(null)
const imageUrls = new Map<File, string>()

const filledCount = computed(() => dramaForm.scenes.filter(s => s.prompt.trim().length > 0).length)
const beautifiedCount = computed(() => dramaForm.scenes.filter(s => s.beautified).length)
const canSubmit = computed(() => filledCount.value > 0)

const pickerTitle = computed(() => {
  const map: Record<string, string> = {
    sceneCount: '分镜数',
    resolution: '分辨率',
    duration: '单镜时长',
  }
  return map[pickerType.value] || '选择'
})

const pickerOptions = computed(() => {
  const map: Record<string, { value: any; label: string }[]> = {
    sceneCount: Array.from({ length: 20 }, (_, i) => ({ value: i + 1, label: `${i + 1} 个分镜` })),
    resolution: [
      { value: '9:16', label: '竖屏 9:16' },
      { value: '16:9', label: '横屏 16:9' },
      { value: '1:1', label: '方形 1:1' },
      { value: '3:4', label: '肖像 3:4' },
    ],
    duration: [
      { value: 3, label: '3 秒' },
      { value: 5, label: '5 秒' },
      { value: 8, label: '8 秒' },
      { value: 10, label: '10 秒' },
      { value: 15, label: '15 秒' },
    ],
  }
  return map[pickerType.value] || []
})

function getImageUrl(file: File): string {
  if (!imageUrls.has(file)) {
    imageUrls.set(file, URL.createObjectURL(file))
  }
  return imageUrls.get(file)!
}

function setFileInput(el: any, idx: number) {
  if (el) fileInputs.value[idx] = el
}

function setEndFrameInput(el: any, idx: number) {
  endFrameInputs.value[idx] = el
}

function triggerCharRefUpload() { charRefInput.value?.click() }
function triggerSceneRefUpload() { sceneRefInput.value?.click() }
function triggerEndFrameUpload(idx: number) { endFrameInputs.value[idx]?.click() }

function handleCharRef(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (file && dramaForm.characterRefs.length < 3) {
    dramaForm.characterRefs.push(file)
  }
  ;(e.target as HTMLInputElement).value = ""
}

function handleSceneRef(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (file) dramaForm.sceneRef = file
  ;(e.target as HTMLInputElement).value = ""
}

function handleEndFrame(e: Event, idx: number) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (file) dramaForm.scenes[idx].endFrame = file
  ;(e.target as HTMLInputElement).value = ""
}

function removeCharRef(idx: number) { dramaForm.characterRefs.splice(idx, 1) }
function removeSceneRef() { dramaForm.sceneRef = null }
function removeEndFrame(idx: number) { dramaForm.scenes[idx].endFrame = null }

function triggerImageUpload(idx: number) {
  fileInputs.value[idx]?.click()
}

function handleImage(event: Event, idx: number) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0] || null
  if (file) {
    if (file.size > 20 * 1024 * 1024) {
      showToast('图片过大，请压缩后上传', 3000)
      return
    }
    dramaForm.scenes[idx].image = file
  }
  input.value = ''
}

function removeImage(idx: number) {
  const scene = dramaForm.scenes[idx]
  if (scene.image) {
    const url = imageUrls.get(scene.image)
    if (url) URL.revokeObjectURL(url)
    imageUrls.delete(scene.image)
    scene.image = null
  }
}

function addScene() {
  if (dramaForm.scenes.length >= 20) return
  dramaForm.scenes.push({ prompt: '', image: null, endFrame: null, chainEnabled: true, beautified: false, proOptions: defaultProOptions() })
  dramaForm.sceneCount = dramaForm.scenes.length
}

function removeScene(idx: number) {
  const scene = dramaForm.scenes[idx]
  if (scene.image) {
    const url = imageUrls.get(scene.image)
    if (url) URL.revokeObjectURL(url)
    imageUrls.delete(scene.image)
  }
  dramaForm.scenes.splice(idx, 1)
  dramaForm.sceneCount = dramaForm.scenes.length
}

function syncSceneCount() {
  const count = Math.min(Math.max(dramaForm.sceneCount || 1, 1), 20)
  dramaForm.sceneCount = count
  while (dramaForm.scenes.length < count) {
    dramaForm.scenes.push({ prompt: '', image: null, endFrame: null, chainEnabled: true, beautified: false, proOptions: defaultProOptions() })
  }
  while (dramaForm.scenes.length > count) {
    const removed = dramaForm.scenes.pop()
    if (removed?.image) {
      const url = imageUrls.get(removed.image)
      if (url) URL.revokeObjectURL(url)
      imageUrls.delete(removed.image)
    }
  }
}

function openPicker(type: string) {
  pickerType.value = type
  pickerOpen.value = true
}

function isPickerSelected(value: any): boolean {
  if (pickerType.value === 'sceneCount') return dramaForm.sceneCount === value
  if (pickerType.value === 'resolution') return dramaForm.resolution === value
  if (pickerType.value === 'duration') return dramaForm.duration === value
  return false
}

function selectPicker(value: any) {
  if (pickerType.value === 'sceneCount') {
    dramaForm.sceneCount = value
    syncSceneCount()
  } else if (pickerType.value === 'resolution') {
    dramaForm.resolution = value
  } else if (pickerType.value === 'duration') {
    dramaForm.duration = value
  }
  pickerOpen.value = false
}

function openStylePicker() {
  stylePickerOpen.value = true
}

function selectStyle(key: string) {
  dramaForm.style = key
  stylePickerOpen.value = false
}

function getStyleLabel(key: string): string {
  if (!key) return '默认风格'
  return (VIDEO_STYLES as any)[key]?.label || key
}

function getResolutionLabel(res: string): string {
  const map: Record<string, string> = {
    '9:16': '竖屏 9:16',
    '16:9': '横屏 16:9',
    '1:1': '方形 1:1',
    '3:4': '肖像 3:4',
  }
  return map[res] || res
}

function getResolutionSize(res: string): { width: number; height: number } {
  const map: Record<string, { width: number; height: number }> = {
    '9:16': { width: 576, height: 1024 },
    '16:9': { width: 1024, height: 576 },
    '1:1': { width: 768, height: 768 },
    '3:4': { width: 768, height: 1024 },
  }
  return map[res] || { width: 576, height: 1024 }
}

// AI美化单个分镜提示词
async function beautifyScene(idx: number) {
  const scene = dramaForm.scenes[idx]
  if (!scene.prompt.trim()) {
    showToast('请先填写分镜描述', 2000)
    return
  }
  beautifying.value = true
  try {
    const d = await api.optimizeVideoPrompt(scene.prompt)
    const optimized = d?.optimized || d?.result || d?.reply || d?.content
    if (optimized) {
      scene.prompt = optimized
      scene.beautified = true
      showToast(`分镜 ${idx + 1} 已美化`, 2000)
    }
  } catch (e: any) {
    showToast(e.message || '美化失败，请重试', 3000)
  } finally {
    beautifying.value = false
  }
}

// AI一键美化所有分镜
async function beautifyAll() {
  const pending = dramaForm.scenes.filter(s => s.prompt.trim() && !s.beautified)
  if (pending.length === 0) {
    showToast('没有待美化的分镜', 2000)
    return
  }
  beautifying.value = true
  try {
    for (let i = 0; i < dramaForm.scenes.length; i++) {
      const scene = dramaForm.scenes[i]
      if (scene.prompt.trim() && !scene.beautified) {
        try {
          const d = await api.optimizeVideoPrompt(scene.prompt)
          const optimized = d?.optimized || d?.result || d?.reply || d?.content
          if (optimized) {
            scene.prompt = optimized
            scene.beautified = true
          }
        } catch (e) {
          // 单个失败不中断
        }
      }
    }
    showToast('批量美化完成', 2000)
  } finally {
    beautifying.value = false
  }
}

// 剧本一键拆分
async function parseScript() {
  if (!scriptText.value.trim()) return
  parsing.value = true
  try {
    const d = await api.sendChat(
      `你是专业的短剧编剧。将以下剧本内容按场景拆分成多个分镜，每个分镜用一行简洁的画面描述。返回JSON格式：{"scenes": ["分镜1描述", "分镜2描述", ...]}，最多20个分镜。只返回JSON，不要解释。\n\n剧本：${scriptText.value}`,
      []
    )
    const replyText = d?.reply || d?.content || ''
    if (replyText) {
      try {
        const jsonMatch = replyText.match(/\{[\s\S]*\}/)
        if (jsonMatch) {
          const parsed = JSON.parse(jsonMatch[0])
          if (parsed.scenes && Array.isArray(parsed.scenes)) {
            dramaForm.scenes = parsed.scenes.slice(0, 20).map((p: string) => ({
              prompt: p,
              image: null,
              beautified: false,
              proOptions: defaultProOptions(),
            }))
            dramaForm.sceneCount = dramaForm.scenes.length
            showScriptSheet.value = false
            showToast(`已拆分为 ${dramaForm.scenes.length} 个分镜`, 2000)
            return
          }
        }
      } catch (e) {
        // JSON解析失败，按行拆分
      }
      // 降级：按换行/句号拆分
      const lines = replyText.split(/[。！？\n]/).filter((l: string) => l.trim()).slice(0, 20)
      if (lines.length > 0) {
        dramaForm.scenes = lines.map((p: string) => ({
          prompt: p.trim(),
          image: null,
          beautified: false,
          proOptions: defaultProOptions(),
        }))
        dramaForm.sceneCount = dramaForm.scenes.length
        showScriptSheet.value = false
        showToast(`已拆分为 ${dramaForm.scenes.length} 个分镜`, 2000)
      }
    }
  } catch (e: any) {
    showToast(e.message || '拆分失败', 3000)
  } finally {
    parsing.value = false
  }
}

// 提交短剧生成
async function submitDrama() {
  if (!canSubmit.value || submitting.value) return
  const usage = useUsage()
  const allowed = await usage.checkBeforeSubmit()
  if (!allowed) {
    window.dispatchEvent(new CustomEvent('yc-usage-limit'))
    return
  }
  submitting.value = true
  try {
    const size = getResolutionSize(dramaForm.resolution)
    const form = new FormData()
    const validScenes = dramaForm.scenes.filter(s => s.prompt.trim().length > 0)
    const scenePrompts = validScenes.map(s => s.prompt.trim())
    const ideaText = scenePrompts.join('\n\n')

    form.append('idea', ideaText)
    form.append('scene_count', String(validScenes.length))
    form.append('scene_prompts_json', JSON.stringify(scenePrompts))
    form.append('scene_durations_json', JSON.stringify(validScenes.map(() => dramaForm.duration)))
    form.append('video_width', String(size.width))
    form.append('video_height', String(size.height))
    form.append('chain_frames', dramaForm.chainFrames ? '1' : '0')
    if (dramaForm.style) form.append('style', dramaForm.style)

    // 每个分镜的专业镜头选项
    const proOptionsList = validScenes.map(s => ({
      shotType: s.proOptions.shotType || undefined,
      cameraMovement: s.proOptions.cameraMovement || undefined,
      lens: s.proOptions.lens || undefined,
      lighting: s.proOptions.lighting || undefined,
      colorPalette: s.proOptions.colorPalette || undefined,
      characterConsistency: s.proOptions.characterConsistency,
    }))
    form.append('scene_pro_options_json', JSON.stringify(proOptionsList))

    // 参考图
    validScenes.forEach((scene) => {
      if (scene.image) form.append('scene_reference_images', scene.image)
    })

    const d = await api.submitCreative(form)
    if (d.ok) {
      await usage.afterSubmitSuccess()
      showToast('短剧任务已创建', 2000)
      // 触发父组件打开任务详情
      window.dispatchEvent(new CustomEvent('yc-open-task', { detail: { taskId: d.task_id } }))
    } else {
      showToast(api.formatApiErrorDetail(d?.detail, '创建失败，请重试'), 3000)
    }

    // 角色参考图
    dramaForm.characterRefs.forEach(f => form.append('character_ref_images', f))

    // 场景参考图
    if (dramaForm.sceneRef) form.append('scene_ref_image', dramaForm.sceneRef)

    // 分镜级链式开关
    const chainEnabledList = validScenes.map(s => s.chainEnabled)
    form.append('scene_chain_enabled_json', JSON.stringify(chainEnabledList))

    // 尾帧
    const hasEndFrames = validScenes.some(s => s.endFrame)
    if (hasEndFrames) {
      form.append('use_custom_end_frames', 'true')
      validScenes.forEach(s => {
        if (s.endFrame) form.append('end_frame_images', s.endFrame)
        else form.append('end_frame_images', new Blob())
      })
    }
  } catch (e: any) {
    showToast(e.message || '创建失败', 3000)
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.yc-drama {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

/* 顶部工具栏 */
.yc-drama-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}
.yc-drama-toolbar-left {
  display: flex;
  align-items: center;
  gap: 10px;
}
.yc-drama-count {
  font-size: 13px;
  font-weight: 600;
  color: var(--yc-text-primary);
}
.yc-drama-beautified {
  font-size: 11px;
  color: var(--yc-accent);
  background: rgba(212, 130, 74, 0.1);
  padding: 2px 8px;
  border-radius: 999px;
}
.yc-drama-toolbar-right {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.yc-drama-tool-btn {
  display: flex;
  align-items: center;
  gap: 5px;
  padding: 7px 12px;
  border-radius: 999px;
  background: var(--yc-surface);
  border: 1px solid var(--yc-border);
  color: var(--yc-text-secondary);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: all var(--yc-dur) var(--yc-ease);
  white-space: nowrap;
  min-height: 34px;
}
.yc-drama-tool-btn:hover:not(:disabled) {
  border-color: var(--yc-brand);
  color: var(--yc-brand);
}
.yc-drama-tool-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* 全局设置 */
.yc-drama-global {
  background: var(--yc-card);
  border: 1px solid var(--yc-border);
  border-radius: 12px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.yc-drama-global-row {
  display: grid;
  grid-template-columns: 1fr 1fr 1fr;
  gap: 8px;
}
.yc-drama-field {
  background: var(--yc-surface);
  border-radius: 8px;
  padding: 8px 10px;
  cursor: pointer;
  transition: border-color var(--yc-dur);
}
.yc-drama-field label {
  display: block;
  font-size: 11px;
  color: var(--yc-text-tertiary);
  margin-bottom: 3px;
}
.yc-drama-picker {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
  color: var(--yc-text-primary);
  font-weight: 500;
}
.yc-drama-chain {
  padding-top: 8px;
  border-top: 1px solid var(--yc-border);
}
.yc-drama-chain-label {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 12px;
  color: var(--yc-text-secondary);
  cursor: pointer;
  line-height: 1.4;
}
.yc-drama-chain-label input {
  margin-top: 2px;
  flex-shrink: 0;
}

.yc-drama-checkbox {
  display: none !important;
}
.yc-drama-checkbox-custom {
  width: 18px;
  height: 18px;
  border: 2px solid var(--yc-border);
  border-radius: 5px;
  flex-shrink: 0;
  margin-top: 1px;
  position: relative;
  transition: all 0.2s ease;
  background: var(--yc-card);
}
.yc-drama-checkbox:checked + .yc-drama-checkbox-custom {
  background: var(--yc-brand);
  border-color: var(--yc-brand);
}
.yc-drama-checkbox:checked + .yc-drama-checkbox-custom::after {
  content: "";
  position: absolute;
  left: 5px;
  top: 1px;
  width: 5px;
  height: 10px;
  border: solid #fff;
  border-width: 0 2px 2px 0;
  transform: rotate(45deg);
}

/* 分镜卡片 */
.yc-drama-scenes {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.yc-drama-scene-card {
  background: var(--yc-card);
  border: 1px solid var(--yc-border);
  border-radius: 12px;
  overflow: hidden;
}
.yc-drama-scene-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  background: var(--yc-surface);
  border-bottom: 1px solid var(--yc-border);
}
.yc-drama-scene-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--yc-text-primary);
}
.yc-drama-scene-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--yc-brand);
  color: #fff;
  font-size: 11px;
  font-weight: 700;
}
.yc-drama-scene-badge {
  font-size: 10px;
  padding: 2px 6px;
  border-radius: 4px;
  background: rgba(212, 130, 74, 0.12);
  color: var(--yc-accent);
  font-weight: 500;
}
.yc-drama-scene-badge--chain {
  background: rgba(148, 216, 195, 0.15);
  color: #3a9d80;
}
.yc-drama-scene-actions {
  display: flex;
  gap: 4px;
}
.yc-drama-icon-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  min-height: 0;
  padding: 0;
  flex-shrink: 0;
  border-radius: 6px;
  border: none;
  background: transparent;
  color: var(--yc-text-tertiary);
  cursor: pointer;
  transition: all var(--yc-dur);
}
.yc-drama-icon-btn:hover:not(:disabled) {
  background: var(--yc-border);
  color: var(--yc-brand);
}
.yc-drama-icon-btn--danger:hover:not(:disabled) {
  color: var(--yc-danger);
}
.yc-drama-icon-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.yc-drama-scene-body {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.yc-drama-scene-textarea {
  width: 100%;
  padding: 10px;
  border: 1px solid var(--yc-border);
  border-radius: 8px;
  background: var(--yc-surface);
  color: var(--yc-text-primary);
  font-size: 13px;
  resize: vertical;
  outline: none;
  box-sizing: border-box;
  font-family: inherit;
}
.yc-drama-scene-textarea:focus {
  border-color: var(--yc-brand);
}

.yc-drama-scene-image {
  position: relative;
}
.yc-drama-upload-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  border: 1px dashed var(--yc-border);
  border-radius: 8px;
  background: transparent;
  color: var(--yc-text-tertiary);
  font-size: 12px;
  cursor: pointer;
  transition: all var(--yc-dur);
}
.yc-drama-upload-btn:hover {
  border-color: var(--yc-brand);
  color: var(--yc-brand);
}
.yc-drama-image-preview {
  position: relative;
  display: inline-block;
  margin-top: 8px;
}
.yc-drama-image-thumb {
  width: 80px;
  height: 80px;
  object-fit: cover;
  border-radius: 8px;
  border: 1px solid var(--yc-border);
}
.yc-drama-image-remove {
  position: absolute;
  top: -6px;
  right: -6px;
  width: 22px;
  height: 22px;
  min-height: 0;
  padding: 0;
  border-radius: 50%;
  background: var(--yc-danger);
  color: #fff;
  border: none;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}
.yc-hidden {
  display: none;
}

/* 添加分镜 */
.yc-drama-add-scene {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  width: 100%;
  padding: 12px;
  border: 1px dashed var(--yc-border);
  border-radius: 12px;
  background: transparent;
  color: var(--yc-text-tertiary);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all var(--yc-dur);
}
.yc-drama-add-scene:hover:not(:disabled) {
  border-color: var(--yc-brand);
  color: var(--yc-brand);
}
.yc-drama-add-scene:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

/* 底部提交栏 */
.yc-drama-submit-bar {
  position: sticky;
  bottom: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px;
  background: var(--yc-card);
  border: 1px solid var(--yc-border);
  border-radius: 12px;
  margin-top: 4px;
}
.yc-drama-submit-info {
  font-size: 12px;
  color: var(--yc-text-tertiary);
}
.yc-drama-submit-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 12px 28px;
  border: none;
  border-radius: 999px;
  background: var(--yc-brand);
  color: #fff;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: all var(--yc-dur);
  min-height: 44px;
  flex-shrink: 0;
}
.yc-drama-submit-btn:hover:not(:disabled) {
  background: var(--yc-brand-dark);
}
.yc-drama-submit-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* 剧本输入 */
.yc-drama-script-input {
  width: 100%;
  padding: 12px;
  border: 1px solid var(--yc-border);
  border-radius: 8px;
  background: var(--yc-surface);
  color: var(--yc-text-primary);
  font-size: 13px;
  resize: vertical;
  outline: none;
  box-sizing: border-box;
  margin-bottom: 12px;
  font-family: inherit;
}
.yc-drama-parse-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  width: 100%;
  padding: 12px;
  border: none;
  border-radius: 8px;
  background: var(--yc-brand);
  color: #fff;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
}
.yc-drama-parse-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* 选择器列表 */
.yc-drama-picker-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.yc-drama-picker-item {
  display: flex;
  align-items: center;
  padding: 12px 14px;
  border: none;
  border-radius: 8px;
  background: var(--yc-surface);
  color: var(--yc-text-primary);
  font-size: 14px;
  cursor: pointer;
  text-align: left;
  transition: all var(--yc-dur);
}
.yc-drama-picker-item:hover {
  background: var(--yc-border);
}
.yc-drama-picker-item--active {
  background: var(--yc-brand);
  color: #fff;
}

.yc-spin {
  animation: yc-spin 1s linear infinite;
}
@keyframes yc-spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}
.yc-spinner {
  display: inline-block;
  width: 14px;
  height: 14px;
  border: 2px solid rgba(255,255,255,0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: yc-spin 0.8s linear infinite;
}

@media (max-width: 480px) {
  .yc-drama-global-row {
    grid-template-columns: 1fr 1fr;
  }
  .yc-drama-toolbar {
    flex-direction: column;
    align-items: stretch;
  }
  .yc-drama-toolbar-right {
    justify-content: flex-end;
  }
  .yc-drama-submit-bar {
    flex-direction: column;
    align-items: stretch;
  }
  .yc-drama-submit-btn {
    width: 100%;
  }
}

/* 角色/场景参考图 */
.yc-drama-ref-section {
  padding-top: 10px;
  border-top: 1px solid var(--yc-border);
}
.yc-drama-ref-label {
  display: block;
  font-size: 12px;
  color: var(--yc-text-secondary);
  margin-bottom: 8px;
  font-weight: 500;
}
.yc-drama-ref-list {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.yc-drama-ref-item {
  position: relative;
  width: 56px;
  height: 56px;
  border-radius: 10px;
  overflow: hidden;
  border: 1px solid var(--yc-border);
}
.yc-drama-ref-thumb {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.yc-drama-ref-remove {
  position: absolute;
  top: -4px;
  right: -4px;
  width: 20px;
  height: 20px;
  min-height: 0;
  border-radius: 50%;
  background: var(--yc-danger);
  color: #fff;
  border: none;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  padding: 0;
}
.yc-drama-ref-add {
  width: 56px;
  height: 56px;
  border-radius: 10px;
  border: 1px dashed var(--yc-border);
  background: var(--yc-surface);
  color: var(--yc-text-tertiary);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  cursor: pointer;
  font-size: 10px;
  transition: all 0.2s;
}
.yc-drama-ref-add:hover {
  border-color: var(--yc-brand);
  color: var(--yc-brand);
}

/* 分镜尾帧上传 */
.yc-drama-upload-btn--secondary {
  background: var(--yc-surface);
  color: var(--yc-text-secondary);
}

/* 分镜级链式开关 */
.yc-drama-scene-chain {
  padding-top: 8px;
  border-top: 1px solid var(--yc-border);
  margin-top: 8px;
}
.yc-drama-chain-text {
  font-size: 12px;
  color: var(--yc-text-secondary);
}
</style>
