<script setup lang="ts">
// YCSelect：自定义下拉选择器（替代原生 <select>）
// - 深色主题，绿/橙主题色，无点击发光
// - 点击展开就地弹层，点击外部/选项自动关闭
// - 事件：update:modelValue（v-model）、change（选择后回调）
import { ref, computed, onMounted, onUnmounted } from 'vue'

const props = defineProps<{
  modelValue: string
  options: { label: string; value: string }[]
  placeholder?: string
  small?: boolean
}>()
const emit = defineEmits<{
  (e: 'update:modelValue', v: string): void
  (e: 'change', v: string): void
}>()

const open = ref(false)
const rootRef = ref<HTMLElement | null>(null)

const current = computed(() => props.options.find((o) => o.value === props.modelValue))

function toggle() {
  open.value = !open.value
}
function select(v: string) {
  emit('update:modelValue', v)
  emit('change', v)
  open.value = false
}
function onDocClick(e: MouseEvent) {
  if (rootRef.value && !rootRef.value.contains(e.target as Node)) {
    open.value = false
  }
}
onMounted(() => document.addEventListener('click', onDocClick))
onUnmounted(() => document.removeEventListener('click', onDocClick))
</script>

<template>
  <div ref="rootRef" class="yc-select" :class="{ 'yc-select--small': small }">
    <button type="button" class="yc-select-trigger" @click="toggle">
      <span :class="{ 'yc-select-trigger--placeholder': !current }">
        {{ current ? current.label : placeholder }}
      </span>
      <svg
        width="10"
        height="10"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
        :style="{ transform: open ? 'rotate(180deg)' : 'none' }"
        class="yc-select-arrow"
      >
        <polyline points="6 9 12 15 18 9" />
      </svg>
    </button>
    <Transition name="yc-select-pop">
      <div v-if="open" class="yc-select-pop">
        <button
          v-for="o in options"
          :key="o.value"
          type="button"
          class="yc-select-opt"
          :class="{ 'yc-select-opt--active': o.value === modelValue }"
          @click="select(o.value)"
        >
          {{ o.label }}
        </button>
        <div v-if="options.length === 0" class="yc-select-empty">无选项</div>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.yc-select {
  position: relative;
  display: inline-block;
  min-width: 0;
  width: 100%;
  vertical-align: middle;
}
.yc-select--small {
  width: auto;
}
.yc-select-trigger {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  width: 100%;
  padding: 10px 12px;
  font-size: 14px;
  line-height: 1.4;
  color: var(--ink, #E7E9E7);
  background: rgba(30, 36, 32, 0.85);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 10px;
  cursor: pointer;
  text-align: left;
  transition: border-color 0.15s ease, background 0.15s ease;
}
.yc-select--small .yc-select-trigger {
  padding: 5px 10px;
  font-size: 12px;
  border-radius: 8px;
}
.yc-select-trigger:hover {
  border-color: rgba(122, 155, 122, 0.45);
}
.yc-select-trigger:focus-visible {
  outline: none;
  border-color: rgba(122, 155, 122, 0.55);
}
.yc-select-trigger--placeholder {
  color: rgba(231, 233, 231, 0.45);
}
.yc-select-arrow {
  flex-shrink: 0;
  color: rgba(231, 233, 231, 0.55);
  transition: transform 0.15s ease;
}
.yc-select-pop {
  position: absolute;
  z-index: 60;
  top: calc(100% + 6px);
  left: 0;
  right: 0;
  min-width: 100%;
  max-height: 260px;
  overflow-y: auto;
  padding: 4px;
  background: #1E2420;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 10px;
}
.yc-select--small .yc-select-pop {
  right: auto;
  min-width: 150px;
}
.yc-select-opt {
  display: block;
  width: 100%;
  padding: 9px 10px;
  font-size: 13px;
  line-height: 1.4;
  color: #E7E9E7;
  background: transparent;
  border: none;
  border-radius: 7px;
  cursor: pointer;
  text-align: left;
  transition: background 0.12s ease, color 0.12s ease;
}
.yc-select-opt:hover {
  background: rgba(122, 155, 122, 0.14);
  color: #7A9B7A;
}
.yc-select-opt--active {
  background: rgba(122, 155, 122, 0.18);
  color: #8FB08F;
  font-weight: 500;
}
.yc-select-empty {
  padding: 8px;
  font-size: 12px;
  color: rgba(231, 233, 231, 0.45);
  text-align: center;
}
.yc-select-pop-enter-active,
.yc-select-pop-leave-active {
  transition: opacity 0.12s ease, transform 0.12s ease;
}
.yc-select-pop-enter-from,
.yc-select-pop-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
</style>
