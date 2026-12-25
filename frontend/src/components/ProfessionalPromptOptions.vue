<template>
  <div class="professional-prompt-options">
    <!-- 展开/收起按钮 -->
    <button 
      type="button" 
      class="toggle-btn"
      @click="expanded = !expanded"
    >
      <span class="toggle-icon" :class="{ 'is-open': expanded }">
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>
      </span>
      <span class="toggle-text">专业镜头选项</span>
      <span v-if="hasSelection" class="selection-badge">{{ selectionCount }}项已选</span>
    </button>

    <!-- 专业选项面板 -->
    <div v-show="expanded" class="options-panel">
      <!-- 景别 -->
      <div class="option-group">
        <label class="option-label">景别</label>
        <div class="option-buttons">
          <button
            v-for="(shot, key) in shotTypes"
            :key="key"
            type="button"
            class="option-btn"
            :class="{ active: selected.shotType === key }"
            @click="selectOption('shotType', key)"
          >
            {{ shot.label }}
          </button>
        </div>
      </div>

      <!-- 运镜 -->
      <div class="option-group">
        <label class="option-label">运镜</label>
        <div class="option-buttons">
          <button
            v-for="(movement, key) in cameraMovements"
            :key="key"
            type="button"
            class="option-btn"
            :class="{ active: selected.cameraMovement === key }"
            @click="selectOption('cameraMovement', key)"
          >
            {{ movement.label }}
          </button>
        </div>
      </div>

      <!-- 镜头类型 -->
      <div class="option-group">
        <label class="option-label">镜头</label>
        <div class="option-buttons">
          <button
            v-for="(lens, key) in lensTypes"
            :key="key"
            type="button"
            class="option-btn"
            :class="{ active: selected.lens === key }"
            @click="selectOption('lens', key)"
          >
            {{ lens.label }}
          </button>
        </div>
      </div>

      <!-- 光影 -->
      <div class="option-group">
        <label class="option-label">光影</label>
        <div class="option-buttons">
          <button
            v-for="(light, key) in lightingStyles"
            :key="key"
            type="button"
            class="option-btn"
            :class="{ active: selected.lighting === key }"
            @click="selectOption('lighting', key)"
          >
            {{ light.label }}
          </button>
        </div>
      </div>

      <!-- 色彩 -->
      <div class="option-group">
        <label class="option-label">色彩调色</label>
        <div class="option-buttons">
          <button
            v-for="(color, key) in colorPalettes"
            :key="key"
            type="button"
            class="option-btn"
            :class="{ active: selected.colorPalette === key }"
            @click="selectOption('colorPalette', key)"
          >
            {{ color.label }}
          </button>
        </div>
      </div>

        <!-- 风格选择 -->
      <div class="option-group">
        <label class="option-label">风格</label>
        <div class="option-buttons yc-style-buttons">
          <button
            v-for="(style, key) in currentStyles"
            :key="key"
            type="button"
            class="option-btn"
            :class="{ active: selected.styleKey === key }"
            @click="selectOption('styleKey', key)"
          >
            {{ style.label }}
          </button>
        </div>
      </div>


      <!-- 角色一致性（短剧模式） -->
      <div v-if="showCharacterConsistency" class="option-group">
        <label class="option-label">
          <input type="checkbox" v-model="selected.characterConsistency" @change="emitChange" class="yc-ppo-checkbox" />
          <span class="yc-ppo-checkbox-custom"></span>
          角色一致性（短剧多镜头推荐开启）
        </label>
      </div>

      <!-- 预设管理 -->
      <div class="preset-row">
        <div class="preset-select-wrap">
          <YCSelect v-model="selectedPreset" :options="[{ label: '选择预设...', value: '' }, ...presets.map((p) => ({ label: p.name, value: p.name }))]" @change="loadPreset" />
        </div>
        <button type="button" class="preset-btn preset-save" @click="openSavePreset">保存</button>
        <button v-if="selectedPreset" type="button" class="preset-btn preset-delete" @click="deletePreset">删除</button>
      </div>
      <div v-if="namingPreset" class="preset-row">
        <input
          v-model="presetName"
          type="text"
          class="preset-name-input"
          placeholder="输入预设名称"
          maxlength="20"
          @keydown.enter.prevent="confirmSavePreset"
          @keydown.esc.prevent="namingPreset = false"
        />
        <button type="button" class="preset-btn preset-save" @click="confirmSavePreset">确定</button>
        <button type="button" class="preset-btn" @click="namingPreset = false">取消</button>
      </div>

      <!-- 重置按钮 -->
      <div class="reset-row">
        <button type="button" class="reset-btn" @click="resetAll">
          重置全部
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import YCSelect from '@/components/shared/YCSelect.vue'
import { useToast } from '@/composables/useToast'
import { useConfirm } from '@/composables/useConfirm'
import { SHOT_TYPES, CAMERA_MOVEMENTS, LENS_TYPES, LIGHTING_STYLES, COLOR_PALETTES, VIDEO_STYLES, IMAGE_STYLES } from '@/utils/promptBuilder'

interface Props {
  showCharacterConsistency?: boolean
  type?: 'video' | 'image'
  modelValue?: {
    styleKey?: string
    shotType?: string
    cameraMovement?: string
    lens?: string
    lighting?: string
    colorPalette?: string
    characterConsistency?: boolean
  }
}

const props = withDefaults(defineProps<Props>(), {
  showCharacterConsistency: false,
  modelValue: () => ({}),
})

const emit = defineEmits<{
  (e: 'update:modelValue', value: typeof props.modelValue): void
  (e: 'change', value: typeof props.modelValue): void
}>()

const expanded = ref(false)

const selected = ref({
  styleKey: props.modelValue.styleKey || '',
    shotType: props.modelValue.shotType || '',
  cameraMovement: props.modelValue.cameraMovement || '',
  lens: props.modelValue.lens || '',
  lighting: props.modelValue.lighting || '',
  colorPalette: props.modelValue.colorPalette || '',
  characterConsistency: props.modelValue.characterConsistency || false,
})

const shotTypes = SHOT_TYPES
const cameraMovements = CAMERA_MOVEMENTS
const lensTypes = LENS_TYPES
const lightingStyles = LIGHTING_STYLES
const colorPalettes = COLOR_PALETTES

const currentStyles = computed(() => {
  return props.type === 'image' ? IMAGE_STYLES : VIDEO_STYLES
})

const hasSelection = computed(() => {
  return !!(
    selected.value.shotType ||
    selected.value.cameraMovement ||
    selected.value.lens ||
    selected.value.lighting ||
    selected.value.colorPalette
  )
})

const selectionCount = computed(() => {
  let count = 0
  if (selected.value.shotType) count++
  if (selected.value.cameraMovement) count++
  if (selected.value.lens) count++
  if (selected.value.lighting) count++
  if (selected.value.colorPalette) count++
  return count
})

function selectOption(field: keyof typeof selected.value, key: string) {
  // 再次点击取消选择
  if (selected.value[field] === key) {
    ;(selected.value[field] as string) = ''
  } else {
    ;(selected.value[field] as string) = key
  }
  emitChange()
}

function emitChange() {
  emit('update:modelValue', { ...selected.value })
  emit('change', { ...selected.value })
}

function resetAll() {
  selected.value = {
    styleKey: '',
    shotType: '',
    cameraMovement: '',
    lens: '',
    lighting: '',
    colorPalette: '',
    characterConsistency: false,
  }
  selectedPreset.value = ''
  emitChange()
}

// 预设管理（存储在 localStorage）
const { showToast } = useToast()
const { confirm: showConfirm } = useConfirm()
const PRESET_KEY = 'youchuang_prompt_presets'
const presets = ref<Array<{ name: string; config: any }>>([])
const selectedPreset = ref('')
const namingPreset = ref(false)
const presetName = ref('')

function openSavePreset() {
  namingPreset.value = true
  presetName.value = selectedPreset.value || ''
}

function loadPresets() {
  try {
    const raw = localStorage.getItem(PRESET_KEY)
    presets.value = raw ? JSON.parse(raw) : []
  } catch {
    presets.value = []
  }
}

function savePresets() {
  localStorage.setItem(PRESET_KEY, JSON.stringify(presets.value))
}

async function confirmSavePreset() {
  const trimmed = presetName.value.trim()
  if (!trimmed) {
    showToast('请输入预设名称', 1800)
    return
  }
  const existing = presets.value.findIndex(p => p.name === trimmed)
  const config = { ...selected.value }
  if (existing >= 0) {
    const ok = await showConfirm({ title: '覆盖预设', message: `预设「${trimmed}」已存在，是否覆盖？`, confirmText: '覆盖' })
    if (!ok) return
    presets.value[existing].config = config
  } else {
    presets.value.push({ name: trimmed, config })
  }
  savePresets()
  selectedPreset.value = trimmed
  namingPreset.value = false
  showToast(`预设「${trimmed}」已保存`, 1800)
}

function loadPreset() {
  if (!selectedPreset.value) return
  const preset = presets.value.find(p => p.name === selectedPreset.value)
  if (!preset) return
  selected.value = { ...selected.value, ...preset.config }
  emitChange()
}

async function deletePreset() {
  if (!selectedPreset.value) return
  const ok = await showConfirm({
    title: '删除预设',
    message: `确定删除预设「${selectedPreset.value}」？`,
    confirmText: '删除',
    danger: true,
  })
  if (!ok) return
  presets.value = presets.value.filter(p => p.name !== selectedPreset.value)
  savePresets()
  selectedPreset.value = ''
}

loadPresets()

// 监听外部值变化
watch(
  () => props.modelValue,
  (newVal) => {
    selected.value = {
      styleKey: newVal.styleKey || '',
      shotType: newVal.shotType || '',
      cameraMovement: newVal.cameraMovement || '',
      lens: newVal.lens || '',
      lighting: newVal.lighting || '',
      colorPalette: newVal.colorPalette || '',
      characterConsistency: newVal.characterConsistency || false,
    }
  },
  { deep: true }
)
</script>

<style scoped>
.professional-prompt-options {
  margin-top: 12px;
  border: 1px solid var(--yc-border);
  border-radius: var(--yc-radius-md);
  overflow: hidden;
  background: var(--yc-surface);
}

.toggle-btn {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  background: transparent;
  border: none;
  cursor: pointer;
  color: var(--yc-text-primary);
  font-size: 14px;
  font-weight: 500;
  transition: background var(--yc-dur) var(--yc-ease);
}

.toggle-btn:hover {
  background: var(--yc-card);
}

.toggle-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--yc-text-tertiary);
  transform: rotate(-90deg);
  transition: transform var(--yc-dur) var(--yc-ease);
}
.toggle-icon.is-open {
  transform: rotate(0deg);
}
.preset-name-input {
  flex: 1;
  min-width: 0;
  min-height: 36px;
  padding: 6px 10px;
  border-radius: 8px;
  border: 1px solid var(--yc-border);
  background: var(--yc-input-bg);
  color: var(--yc-text-primary);
  font-size: 13px;
  outline: none;
}
.preset-name-input:focus {
  border-color: var(--yc-brand);
}

.toggle-text {
  flex: 1;
  text-align: left;
}

.selection-badge {
  background: var(--yc-brand);
  color: white;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
}

.options-panel {
  padding: 16px;
  border-top: 1px solid var(--yc-border);
  background: var(--yc-card);
}

.option-group {
  margin-bottom: 16px;
}

.option-group:last-of-type {
  margin-bottom: 12px;
}

.option-label {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: var(--yc-text-secondary);
  margin-bottom: 8px;
}

.option-label input[type="checkbox"] {
  margin-right: 8px;
  transform: translateY(1px);
}

.option-buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.option-btn {
  padding: 6px 12px;
  border: 1px solid var(--yc-border);
  border-radius: var(--yc-radius-sm);
  background: var(--yc-surface);
  color: var(--yc-text-secondary);
  font-size: 12px;
  cursor: pointer;
  transition: all var(--yc-dur) var(--yc-ease);
  white-space: nowrap;
}

.option-btn:hover {
  border-color: var(--yc-brand);
  color: var(--yc-brand);
}

.option-btn.active {
  background: var(--yc-brand);
  border-color: var(--yc-brand);
  color: white;
}

.reset-row {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--yc-border);
}

.reset-btn {
  padding: 6px 16px;
  border: 1px solid var(--yc-border);
  border-radius: var(--yc-radius-sm);
  background: transparent;
  color: var(--yc-text-tertiary);
  font-size: 12px;
  cursor: pointer;
  transition: all var(--yc-dur) var(--yc-ease);
}

.reset-btn:hover {
  border-color: var(--yc-danger);
  color: var(--yc-danger);
}
.preset-row {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid rgba(0,0,0,0.06);
}

.preset-select-wrap {
  flex: 1;
  min-width: 0;
}

.preset-select {
  width: 100%;
  padding: 6px 10px;
  border: 1px solid rgba(0,0,0,0.12);
  border-radius: 8px;
  font-size: 13px;
  background: #fff;
  color: #333;
  outline: none;
}

.preset-select:focus {
  border-color: var(--yc-accent);
}

.preset-btn {
  padding: 6px 12px;
  border: none;
  border-radius: 8px;
  font-size: 13px;
  cursor: pointer;
  white-space: nowrap;
  transition: opacity 0.2s;
}

.preset-btn:hover {
  opacity: 0.85;
}

.preset-save {
  background: var(--yc-accent);
  color: #fff;
}

.preset-delete {
  background: #f5f5f5;
  color: #e74c3c;
}

.yc-ppo-checkbox {
  display: none !important;
}
.yc-ppo-checkbox-custom {
  width: 16px;
  height: 16px;
  border: 2px solid var(--yc-border);
  border-radius: 4px;
  flex-shrink: 0;
  position: relative;
  transition: all 0.2s ease;
  background: var(--yc-card);
  margin-right: 6px;
}
.yc-ppo-checkbox:checked + .yc-ppo-checkbox-custom {
  background: var(--yc-brand);
  border-color: var(--yc-brand);
}
.yc-ppo-checkbox:checked + .yc-ppo-checkbox-custom::after {
  content: "";
  position: absolute;
  left: 4px;
  top: 1px;
  width: 4px;
  height: 8px;
  border: solid #fff;
  border-width: 0 2px 2px 0;
  transform: rotate(45deg);
}
</style>
