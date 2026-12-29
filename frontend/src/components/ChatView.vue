<template>
  <div class="yc-chat">
    <div ref="messageContainer" class="yc-chat-messages" @scroll="onMessagesScroll">
      <div v-if="messages.length === 0" class="yc-chat-welcome">
        <div class="yc-chat-welcome-logo animate-breathe">
          <img src="@/assets/logo.svg" width="80" height="80" alt="柚创" loading="lazy" @error="hideBrokenImage" />
        </div>
        <h1 class="yc-chat-welcome-title">柚创</h1>
        <p class="yc-chat-welcome-subtitle">对话即创作</p>
        <p class="yc-chat-welcome-greeting">{{ greeting }}</p>
        <div class="yc-chat-examples">
          <button
            v-for="ex in examples"
            :key="ex"
            type="button"
            class="yc-chat-example-card"
            @click="fillExample(ex)"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z" />
            </svg>
            <span>{{ ex }}</span>
          </button>
        </div>
      </div>

      <template v-else>
        <div
          v-for="msg in messages"
          :key="msg.id"
          class="yc-chat-message"
          :class="`yc-chat-message--${msg.role}`"
        >
          <template v-if="msg.role === 'user'">
            <div class="yc-chat-message-user">
              <div class="yc-chat-message-user-content">{{ msg.content }}</div>
              <div class="yc-chat-message-actions yc-chat-message-actions--user">
                <button type="button" class="yc-chat-msg-btn" aria-label="复制" title="复制" @click="copyText(msg.content)">
                  <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/></svg>
                </button>
              </div>
            </div>
          </template>

          <template v-else-if="msg.role === 'assistant' && msg.type === 'text'">
            <div class="yc-chat-message-assistant">
              <div class="yc-chat-message-assistant-avatar">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></svg>
              </div>
              <div class="yc-chat-message-assistant-content">
                <div class="yc-chat-message-assistant-text" v-html="renderMarkdown(msg.content)"></div>
                <div class="yc-chat-message-actions">
                  <button type="button" class="yc-chat-msg-btn" aria-label="复制" title="复制" @click="copyText(msg.content)">
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/></svg>
                  </button>
                  <button
                    v-if="msg.regenerable"
                    type="button"
                    class="yc-chat-msg-btn"
                    aria-label="重新生成"
                    title="重新生成"
                    @click="regenerateDaily(msg)"
                  >
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/></svg>
                  </button>
                </div>
              </div>
            </div>
          </template>

          <template v-else-if="msg.role === 'assistant' && msg.type === 'progress'">
            <div class="yc-chat-progress-wrap">
              <div
                class="yc-chat-progress-card"
                :class="{ 'yc-chat-progress-card--done': msg.done && msg.result_type, 'yc-chat-progress-card--failed': msg.failed }"
                @click="msg.task_id && openTaskDetail(msg.task_id)"
              >
                <span
                  class="yc-chat-progress-dot"
                  :class="{
                    'yc-chat-progress-dot--done': msg.done,
                    'yc-chat-progress-dot--failed': msg.failed,
                    'yc-chat-progress-dot--paused': msg.paused,
                  }"
                ></span>
                <div class="yc-chat-progress-body">
                  <div class="yc-chat-progress-text">{{ msg.content }}</div>
                  <div v-if="msg.task_id" class="yc-chat-progress-meta">
                    <span v-if="msg.model_id || msg.model_mode" class="yc-chat-model-chip">{{ modelChipText(msg) }}</span>
                    <span v-if="msg.started_at && !msg.done && !msg.failed" class="yc-chat-waited">已等待 {{ waitedText(msg) }}</span>
                  </div>
                </div>
                <button
                  v-if="!msg.done && !msg.failed && !msg.paused"
                  type="button"
                  class="yc-chat-progress-cancel"
                  @click.stop="cancelTask(msg)"
                >
                  取消
                </button>
                <button
                  v-if="msg.paused && msg.task_id"
                  type="button"
                  class="yc-chat-progress-cancel"
                  @click.stop="openTaskDetail(msg.task_id)"
                >
                  去续传
                </button>
                <span class="yc-chat-progress-action" @click.stop="openTaskDetail(msg.task_id)">查看</span>
              </div>

              <!-- 排队中且尚未真正开始生成：可直接切换模型 -->
              <div v-if="canSwitchModel(msg)" class="yc-chat-model-switch">
                <span class="yc-chat-model-switch-label">切换模型</span>
                <button
                  v-for="opt in modelOptions"
                  :key="opt.value"
                  type="button"
                  class="yc-chat-model-switch-btn"
                  :class="{ 'yc-chat-model-switch-btn--active': (msg.model_mode || 'smart') === opt.value }"
                  @click="switchModel(msg, opt.value)"
                >
                  {{ opt.label }}
                </button>
              </div>

              <!-- 生成结果内联展示 -->
              <div v-if="msg.done && msg.result_type && msg.result_url" class="yc-chat-result">
                <img
                  v-if="msg.result_type === 'image'"
                  :src="msg.result_url"
                  class="yc-chat-result-image"
                  alt="生成的图片"
                  loading="lazy"
                  @click="previewSrc = msg.result_url"
                />
                <video
                  v-else
                  :src="msg.result_url"
                  class="yc-chat-result-video"
                  controls
                  playsinline
                  preload="metadata"
                ></video>
                <div class="yc-chat-result-actions">
                  <button type="button" class="yc-chat-result-btn" @click="openTaskDetail(msg.task_id)">查看详情</button>
                  <a
                    class="yc-chat-result-btn"
                    :href="msg.result_url"
                    :download="`youchuang-${msg.task_id}.${msg.result_type === 'image' ? 'png' : 'mp4'}`"
                    target="_blank"
                    rel="noopener"
                  >下载</a>
                </div>
              </div>

              <!-- 失败：展示原因 + 重试 -->
              <div v-else-if="msg.failed" class="yc-chat-progress-fail">
                <span class="yc-chat-progress-fail-text">{{ msg.fail_detail || '生成失败，可重试或查看详情' }}</span>
                <button v-if="msg.retry_text" type="button" class="yc-chat-retry-btn" @click="retryError(msg)">重试</button>
              </div>
            </div>
          </template>

          <template v-else-if="msg.role === 'assistant' && msg.type === 'error'">
            <div class="yc-chat-message-error">
              <span class="yc-chat-message-error-text">{{ msg.content }}</span>
              <button v-if="msg.retry_text" type="button" class="yc-chat-retry-btn" @click="retryError(msg)">重试</button>
            </div>
          </template>
        </div>

        <div v-if="isThinking" class="yc-chat-message yc-chat-message--assistant">
          <div class="yc-chat-message-assistant">
            <div class="yc-chat-message-assistant-avatar">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></svg>
            </div>
            <div class="yc-chat-message-assistant-content">
              <div class="yc-thinking-dots">
                <span></span><span></span><span></span>
              </div>
            </div>
          </div>
        </div>
      </template>
    </div>

    <Transition name="yc-fade">
      <button
        v-if="!atBottom"
        type="button"
        class="yc-chat-scroll-bottom"
        aria-label="回到底部"
        @click="scrollToBottom(true)"
      >
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14"/><polyline points="19 12 12 19 5 12"/></svg>
      </button>
    </Transition>

    <div class="yc-chat-input-area">
      <div class="yc-chat-mode-switch">
        <button type="button" class="yc-chat-mode-switch-btn" :class="{ 'yc-chat-mode-switch-btn--active': chatMode === 'daily' }" @click="chatMode = 'daily'">日常对话</button>
        <button type="button" class="yc-chat-mode-switch-btn" :class="{ 'yc-chat-mode-switch-btn--active': chatMode === 'create' }" @click="chatMode = 'create'">创作模式</button>
      </div>

      <div class="yc-chat-input-wrapper">
        <button
          v-if="chatMode === 'create'"
          type="button"
          class="yc-chat-type-toggle"
          @click.stop="openTypeSheet"
        >
          {{ createType === 'video' ? '视频' : '图片' }}
          <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg>
        </button>

        <textarea
          ref="inputRef"
          v-model="inputText"
          class="yc-chat-input"
          :placeholder="chatMode === 'create' ? (createType === 'video' ? '描述你想要的画面，生成视频' : '描述你想要的画面，生成图片') : '想聊点什么？我在这里陪你...'"
          rows="1"
          @input="autoResize"
          @keydown.enter.exact.prevent="handleSend"
          @compositionstart="isComposing = true"
          @compositionend="isComposing = false"
        ></textarea>

        <button
          v-if="chatMode === 'daily'"
          type="button"
          class="yc-chat-voice-toggle"
          :class="{ 'yc-chat-voice-toggle--on': voiceOn }"
          :aria-label="voiceOn ? '关闭自动朗读' : '开启自动朗读'"
          :title="voiceOn ? '关闭自动朗读' : '开启自动朗读'"
          @click="toggleVoice"
        >
          <svg v-if="voiceOn" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>
          <svg v-else width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="22" y1="9" x2="16" y2="15"/><line x1="16" y1="9" x2="22" y2="15"/></svg>
        </button>

        <button
          type="button"
          class="yc-chat-input-send"
          :class="{ 'yc-chat-input-send--active': inputText.trim().length > 0 && !isThinking }"
          :disabled="isThinking"
          aria-label="发送"
          @click="handleSend"
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <line x1="12" y1="19" x2="12" y2="5"/>
            <polyline points="5 12 12 5 19 12"/>
          </svg>
        </button>
      </div>
    </div>

    <Transition name="yc-sheet">
      <div v-if="typeSheetOpen" class="yc-sheet-overlay" @click="typeSheetOpen = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">选择生成类型</h3>
          <div class="yc-sheet-content">
            <div class="yc-picker-options">
              <button
                type="button"
                class="yc-picker-option"
                :class="{ 'yc-picker-option--active': createType === 'video' }"
                @click="selectType('video')"
              >
                <span>视频</span>
                <svg v-if="createType === 'video'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="yc-picker-check"><polyline points="20 6 9 17 4 12"/></svg>
              </button>
              <button
                type="button"
                class="yc-picker-option"
                :class="{ 'yc-picker-option--active': createType === 'image' }"
                @click="selectType('image')"
              >
                <span>图片</span>
                <svg v-if="createType === 'image'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="yc-picker-check"><polyline points="20 6 9 17 4 12"/></svg>
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <Transition name="yc-fade">
      <div v-if="previewSrc" class="yc-chat-preview" @click="previewSrc = ''">
        <img :src="previewSrc" alt="图片预览" class="yc-chat-preview-img" />
        <button type="button" class="yc-chat-preview-close" aria-label="关闭预览">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg>
        </button>
      </div>
    </Transition>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, nextTick, watch, onMounted, onUnmounted } from 'vue'

function hideBrokenImage(e: Event) {
  const el = e.target as HTMLImageElement | null
  if (el) el.style.display = 'none'
}
import { useToast } from '@/composables/useToast'
import { useXiaoyou } from '@/composables/useXiaoyou'
import { useUsage } from '@/composables/useUsage'
import * as api from '@/api'
import { buildProfessionalPrompt, getNegativePrompt } from '@/utils/promptBuilder'

const { showToast } = useToast()
const { speak } = useXiaoyou()
const usage = useUsage()

const examples = [
  '生成一只猫在花园里打盹',
  '生成一个未来城市霓虹夜晚',
  '生成一杯热咖啡冒着热气',
]

const modelOptions = [
  { value: 'smart', label: '智能' },
  { value: 'only25', label: '只等 2.5' },
  { value: 'only20', label: '只用 2.0' },
]

const messages = ref<any[]>([])
const inputText = ref('')
const inputRef = ref<HTMLTextAreaElement>()
const messageContainer = ref<HTMLDivElement>()
const chatMode = ref<'daily' | 'create'>('create')
const createType = ref<'video' | 'image'>('video')
const isComposing = ref(false)
const isThinking = ref(false)
const currentSessionId = ref('')
const typeSheetOpen = ref(false)
const previewSrc = ref('')
const atBottom = ref(true)
const clock = ref(Date.now())
const voiceOn = ref(localStorage.getItem('yc_voice') !== 'false')

let progressTimers: Record<string, ReturnType<typeof setInterval>> = {}
let clockTimer: ReturnType<typeof setInterval> | null = null
const MAX_MESSAGES_PER_SESSION = 100

const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour >= 5 && hour < 12) return '早上好，今天想创作点什么？'
  if (hour >= 12 && hour < 18) return '下午好，来点灵感？'
  return '夜深了，我在这里陪你创作'
})

function openTypeSheet() {
  typeSheetOpen.value = true
}

function selectType(type: 'video' | 'image') {
  createType.value = type
  typeSheetOpen.value = false
  inputRef.value?.focus()
}

function toggleVoice() {
  voiceOn.value = !voiceOn.value
  localStorage.setItem('yc_voice', voiceOn.value ? 'true' : 'false')
  window.dispatchEvent(new Event('yc-voice-changed'))
  showToast(voiceOn.value ? '已开启自动朗读' : '已关闭自动朗读', 1500)
}

function loadSession(sessionId?: string) {
  const sessions = JSON.parse(localStorage.getItem('yc_chat_sessions') || '[]')
  if (sessionId) {
    const target = sessions.find((s: any) => s.id === sessionId)
    if (target) {
      currentSessionId.value = target.id
      messages.value = target.messages || []
      resumeProgressPolling()
      return
    }
  }
  if (sessions.length > 0) {
    const last = sessions[sessions.length - 1]
    currentSessionId.value = last.id
    messages.value = last.messages || []
    resumeProgressPolling()
  } else {
    createNewSession()
  }
}

function createNewSession() {
  Object.values(progressTimers).forEach(t => clearInterval(t))
  progressTimers = {}
  currentSessionId.value = String(Date.now())
  messages.value = []
  previewSrc.value = ''
  atBottom.value = true
}

function saveSession() {
  if (messages.value.length > MAX_MESSAGES_PER_SESSION) {
    messages.value = messages.value.slice(-MAX_MESSAGES_PER_SESSION)
  }
  const sessions = JSON.parse(localStorage.getItem('yc_chat_sessions') || '[]')
  const cleanSessions = sessions.filter((s: any) => s.id !== currentSessionId.value)
  if (cleanSessions.length >= 50) {
    cleanSessions.splice(0, cleanSessions.length - 49)
  }
  const session = {
    id: currentSessionId.value,
    title: messages.value.find(m => m.role === 'user')?.content?.slice(0, 20) || '新对话',
    messages: messages.value,
    created_at: Date.now(),
    updated_at: Date.now(),
  }
  cleanSessions.push(session)
  localStorage.setItem('yc_chat_sessions', JSON.stringify(cleanSessions))
}

function getErrorMessage(e: any): string {
  const msg = String(e?.message || e || '')
  if (msg.includes('429') || msg.includes('rate')) return '使用人数较多，请稍等几分钟再试'
  if (msg.includes('retries')) return '生成超时，请稍后重试'
  if (msg.includes('api key') || msg.includes('api_key')) return 'API 密钥无效，请检查设置'
  if (msg.includes('network') || msg.includes('timeout')) return '网络不稳定，请检查网络'
  return '生成失败，请稍后重试'
}

function renderMarkdown(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/\n/g, '<br>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
}

function modelLabel(id: string): string {
  if (!id) return ''
  if (!id.startsWith('agnes-')) return id
  if (id.includes('2.0')) return 'Agnes 2.0'
  if (id.includes('2.5')) return 'Agnes 2.5 Flash'
  return id
}

function modelModeLabel(mode: string): string {
  if (mode === 'only20') return '只用 2.0'
  if (mode === 'only25') return '只等 2.5'
  return '智能切换'
}

function modelChipText(msg: any): string {
  if (msg.model_id) return modelLabel(msg.model_id)
  return modelModeLabel(msg.model_mode || 'smart')
}

function waitedText(msg: any): string {
  const sec = Math.max(0, Math.floor((clock.value - (msg.started_at || Date.now())) / 1000))
  if (sec < 60) return `${sec} 秒`
  const m = Math.floor(sec / 60)
  const s = sec % 60
  if (m < 60) return `${m} 分 ${s} 秒`
  return `${Math.floor(m / 60)} 小时 ${m % 60} 分`
}

function canSwitchModel(msg: any): boolean {
  if (!msg.task_id || msg.done || msg.failed || msg.paused) return false
  if (msg.result_type === 'image') return false
  if (msg.video_id) return false
  // 第三方付费模型不走 Agnes 2.0/2.5 排队切换
  if (msg.model_id && !String(msg.model_id).startsWith('agnes-')) return false
  return true
}

async function copyText(text: string) {
  if (!text) return
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
    } else {
      const ta = document.createElement('textarea')
      ta.value = text
      ta.style.position = 'fixed'
      ta.style.opacity = '0'
      document.body.appendChild(ta)
      ta.select()
      document.execCommand('copy')
      document.body.removeChild(ta)
    }
    showToast('已复制', 1200)
  } catch {
    showToast('复制失败，请手动选择文字', 1500)
  }
}

function getChosenVideoModel(): { model: string; mode: string } {
  const rawMode = localStorage.getItem('yc_video_model_mode') || 'smart'
  const mode = ['smart', 'only25', 'only20'].includes(rawMode) ? rawMode : 'smart'
  const savedModel = localStorage.getItem('yc_video_model') || 'agnes-video-2.5-flash'
  // 付费 / 自定义网关模型：直接使用选中的模型，不参与 Agnes 2.0/2.5 调度
  if (savedModel && !savedModel.startsWith('agnes-')) return { model: savedModel, mode: 'smart' }
  if (mode === 'only20') return { model: 'agnes-video-v2.0', mode }
  if (mode === 'smart' && savedModel.includes('2.0')) return { model: 'agnes-video-v2.0', mode }
  return { model: 'agnes-video-2.5-flash', mode }
}

/** 日常对话：不推入用户气泡，只负责发请求并落 assistant 回复 */
async function runDailyChat(text: string) {
  isThinking.value = true
  try {
    const history = messages.value.slice(-10).map(m => ({ role: m.role, content: m.content }))
    const data = await api.sendChat(text, history)
    if (data.ok && data.reply) {
      messages.value.push({
        id: `ai_${Date.now()}`,
        role: 'assistant',
        type: 'text',
        content: data.reply,
        created_at: Date.now(),
        regenerable: true,
      })
      if (voiceOn.value) speak(data.reply, { emotion: 'gentle' })
    } else {
      messages.value.push({
        id: `ai_${Date.now()}`,
        role: 'assistant',
        type: 'error',
        content: data.detail || '消息发送失败，请稍后重试',
        created_at: Date.now(),
        retry_text: text,
        retry_mode: 'daily',
      })
    }
  } catch (e: any) {
    messages.value.push({
      id: `ai_${Date.now()}`,
      role: 'assistant',
      type: 'error',
      content: getErrorMessage(e),
      created_at: Date.now(),
      retry_text: text,
      retry_mode: 'daily',
    })
  } finally {
    isThinking.value = false
    saveSession()
    scrollToBottom(true)
  }
}

async function handleSend() {
  const text = inputText.value.trim()
  if (!text || isComposing.value || isThinking.value) return

  messages.value.push({ id: `user_${Date.now()}`, role: 'user', content: text, created_at: Date.now() })
  inputText.value = ''
  nextTick(() => { autoResize(); scrollToBottom(true) })
  saveSession()

  if (chatMode.value === 'daily') {
    await runDailyChat(text)
    return
  }

  isThinking.value = true
  let progressMsg: any = null

  try {
    let taskId = ''
    const allowed = await usage.checkBeforeSubmit()
    if (!allowed) {
      window.dispatchEvent(new CustomEvent('yc-usage-limit'))
      isThinking.value = false
      return
    }
    const finalPrompt = buildProfessionalPrompt({
      subject: text,
      styleKey: '',
      shotTypeKey: undefined,
      cameraMovementKey: undefined,
      lensKey: undefined,
      lightingKey: undefined,
      colorPaletteKey: undefined,
      characterConsistency: false,
      type: createType.value === 'image' ? 'image' : 'video',
    })
    // 分层负面提示词
    const negativePrompt = getNegativePrompt(createType.value === 'image' ? 'base' : 'video')

    const typeLabel = createType.value === 'image' ? '图片' : '视频'
    messages.value.push({
      id: `ai_${Date.now()}`,
      role: 'assistant',
      type: 'text',
      content: `好的，我来为你生成${typeLabel}，稍等一下～`,
      created_at: Date.now(),
    })
    saveSession()
    scrollToBottom(true)

    const chosen = getChosenVideoModel()
    progressMsg = {
      id: `ai_p_${Date.now()}`,
      role: 'assistant',
      type: 'progress',
      content: '准备中...',
      created_at: Date.now(),
      started_at: Date.now(),
      task_id: '',
      done: false,
      failed: false,
      paused: false,
      user_text: text,
      retry_text: text,
      retry_mode: 'create',
      retry_create_type: createType.value,
      model_mode: chosen.mode,
      model_id: createType.value === 'video' ? chosen.model : '',
    }
    messages.value.push(progressMsg)
    saveSession()
    scrollToBottom(true)

    if (createType.value === 'image') {
      const form = new FormData()
      form.append('prompt', finalPrompt)
      form.append('creative_name', text.slice(0, 5))
      form.append('size', '1K')
      form.append('ratio', '1:1')
      form.append('negative_prompt', negativePrompt)
      const d = await api.submitImage(form)
      if (d.ok) taskId = d.task_id
      else if (d.detail) throw new Error(d.detail)
    } else {
      const form = new FormData()
      form.append('prompt', finalPrompt)
      form.append('creative_name', text.slice(0, 5))
      form.append('duration', '5')
      form.append('video_width', '768')
      form.append('video_height', '1152')
      form.append('model', chosen.model)
      form.append('model_mode', chosen.mode)
      form.append('mode', 'text')
      form.append('seconds', '5')
      form.append('aspect_ratio', '9:16')
      form.append('negative_prompt', negativePrompt)

      const d = await api.submitSimple(form)
      if (d.ok) taskId = d.task_id
      else if (d.detail) throw new Error(d.detail)
    }

    if (taskId) {
      await usage.afterSubmitSuccess()
      progressMsg.task_id = taskId
      if (createType.value === 'image') {
        // 图片接口是同步的，返回时已生成完成
        progressMsg.content = '图片已生成'
        progressMsg.done = true
        progressMsg.failed = false
        progressMsg.result_type = 'image'
        progressMsg.result_url = api.resolveApiUrl(`/api/image/${taskId}`)
      } else {
        progressMsg.content = '已提交，正在连接模型…'
      }
      showToast('任务已提交', 2000)
      saveSession()
      scrollToBottom(true)
      if (createType.value !== 'image') {
        startProgressPolling(taskId, progressMsg.id)
      }
    } else {
      messages.value = messages.value.filter(m => m.id !== progressMsg.id)
      messages.value.push({
        id: `ai_${Date.now()}`,
        role: 'assistant',
        type: 'error',
        content: '任务创建失败，请稍后重试',
        created_at: Date.now(),
        retry_text: text,
        retry_mode: 'create',
        retry_create_type: createType.value,
      })
      saveSession()
    }
  } catch (e: any) {
    if (progressMsg) {
      messages.value = messages.value.filter(m => m.id !== progressMsg.id)
    }
    messages.value.push({
      id: `ai_${Date.now()}`,
      role: 'assistant',
      type: 'error',
      content: getErrorMessage(e),
      created_at: Date.now(),
      retry_text: text,
      retry_mode: 'create',
      retry_create_type: createType.value,
    })
    saveSession()
    scrollToBottom(true)
  } finally {
    isThinking.value = false
    saveSession()
    scrollToBottom(true)
  }
}

function startProgressPolling(taskId: string, msgId: string) {
  if (progressTimers[msgId]) clearInterval(progressTimers[msgId])

  let netErrors = 0
  const poll = async () => {
    try {
      const state = await api.getTask(taskId)
      netErrors = 0
      const msg = messages.value.find((m: any) => m.id === msgId)
      if (!msg) {
        clearInterval(progressTimers[msgId])
        return
      }

      // 任务已被删除（404 返回 {"detail": "Task not found"}）
      if (state.detail || state.error === 'not_found' || (!state.status && !state.final_video_file && !state.task_id)) {
        msg.content = '任务已删除'
        msg.done = true
        msg.failed = false
        msg.deleted = true
        clearInterval(progressTimers[msgId])
        saveSession()
        return
      }

      const isImage = state.task_type === 'image'
      const typeLabel = isImage ? '图片' : '视频'
      if (state.video_model) msg.model_id = state.video_model
      if (state.video_model_mode) msg.model_mode = state.video_model_mode
      if (state.video_id) msg.video_id = state.video_id

      if (state.final_video_file || state.status === 'completed') {
        msg.content = isImage ? '图片已生成' : '视频已生成'
        msg.done = true
        msg.failed = false
        msg.paused = false
        msg.result_type = isImage ? 'image' : 'video'
        msg.result_url = api.resolveApiUrl(`/api/${isImage ? 'image' : 'video'}/${taskId}`)
        clearInterval(progressTimers[msgId])
        saveSession()
        scrollToBottom()
      } else if (state.status === 'failed') {
        msg.content = typeLabel + '生成失败'
        msg.done = false
        msg.failed = true
        msg.fail_detail = state.error_message || state.current_message || ''
        clearInterval(progressTimers[msgId])
        saveSession()
        scrollToBottom()
      } else if (state.status === 'running') {
        const p = typeof state.current_progress === 'number' && state.current_progress > 0
          ? ` ${Math.round(state.current_progress * 100)}%`
          : ''
        msg.content = typeLabel + '生成中…' + p
        saveSession()
      } else if (state.status === 'queued') {
        msg.content = '排队中，等待官方队列…'
        saveSession()
      } else if (state.status === 'pending' && state.active === false && msg.started_at && Date.now() - msg.started_at > 15000) {
        // 服务重启后遗留任务：pipeline 不在运行，需要用户去详情页续传
        msg.content = '任务已中断，等待续传'
        msg.paused = true
        clearInterval(progressTimers[msgId])
        saveSession()
      } else if (state.current_message) {
        msg.content = state.current_message.length > 80
          ? state.current_message.slice(0, 80) + '…'
          : state.current_message
      }
    } catch {
      netErrors++
      // 连续 6 次网络错误（约 30s）自动停止，避免断网后无限轮询
      if (netErrors >= 6) {
        const m = messages.value.find((x: any) => x.id === msgId)
        if (m && !m.done) {
          m.content = '网络中断，已暂停查询，回到此页可继续'
          m.paused = true
          clearInterval(progressTimers[msgId])
          saveSession()
        }
      }
    }
  }

  poll()
  progressTimers[msgId] = setInterval(poll, 5000)
}

function resumeProgressPolling() {
  Object.keys(progressTimers).forEach(key => clearInterval(progressTimers[key]))
  progressTimers = {}

  for (const msg of messages.value) {
    if (msg.type === 'progress' && msg.task_id && !msg.done && !msg.failed && !msg.paused) {
      startProgressPolling(msg.task_id, msg.id)
    }
  }
}

function cancelTask(msg: any) {
  if (!msg.task_id) return
  api.stopTask(msg.task_id).then(() => {
    msg.content = '已取消，任务已停止'
    msg.done = true
    msg.failed = false
    msg.paused = false
    if (progressTimers[msg.id]) {
      clearInterval(progressTimers[msg.id])
      delete progressTimers[msg.id]
    }
    saveSession()
    showToast('任务已取消', 1500)
  }).catch(() => {
    showToast('取消失败，请稍后重试', 1500)
  })
}

async function switchModel(msg: any, mode: string) {
  if (!msg.task_id || msg.switching) return
  msg.switching = true
  try {
    const res = await api.switchVideoModel(msg.task_id, mode)
    if (res && res.ok) {
      msg.model_mode = mode
      msg.model_id = mode === 'only20' ? 'agnes-video-v2.0' : 'agnes-video-2.5-flash'
      msg.content = mode === 'smart'
        ? '已切换为智能切换，正在重新选择线路…'
        : mode === 'only20'
          ? '已切换为只用 2.0，正在尝试提交…'
          : '已切换为只等 2.5，继续排队中…'
      showToast(`已切换为「${modelOptions.find(o => o.value === mode)?.label || mode}」`, 1800)
      saveSession()
      startProgressPolling(msg.task_id, msg.id)
    } else {
      showToast(res?.detail || '切换失败，任务可能已开始生成', 2000)
    }
  } catch {
    showToast('切换失败，请检查网络', 1800)
  } finally {
    msg.switching = false
  }
}

function retryError(msg: any) {
  const text = msg.retry_text
  if (!text) return
  const retryMode = msg.retry_mode || 'create'
  messages.value = messages.value.filter((m: any) => m.id !== msg.id)
  // 同时移除上一条对应的用户气泡，避免重试后出现重复消息
  const idx = [...messages.value].reverse().findIndex((m: any) => m.role === 'user' && m.content === text)
  if (idx >= 0) {
    const realIdx = messages.value.length - 1 - idx
    messages.value.splice(realIdx, 1)
  }
  chatMode.value = retryMode === 'daily' ? 'daily' : 'create'
  if (retryMode === 'create' && (msg.retry_create_type === 'image' || msg.retry_create_type === 'video')) {
    createType.value = msg.retry_create_type
  }
  inputText.value = text
  nextTick(() => {
    autoResize()
    handleSend()
  })
}

async function regenerateDaily(msg: any) {
  if (isThinking.value) return
  const idx = messages.value.findIndex((m: any) => m.id === msg.id)
  if (idx <= 0) return
  let prevText = ''
  for (let i = idx - 1; i >= 0; i--) {
    if (messages.value[i].role === 'user') {
      prevText = messages.value[i].content
      break
    }
  }
  if (!prevText) return
  messages.value.splice(idx, 1)
  chatMode.value = 'daily'
  saveSession()
  await runDailyChat(prevText)
}

function openTaskDetail(taskId: string) {
  if (!taskId) return
  location.hash = '#/progress/' + encodeURIComponent(taskId)
  window.dispatchEvent(new Event('hashchange'))
}

function fillExample(text: string) {
  inputText.value = text
  nextTick(() => {
    autoResize()
    inputRef.value?.focus()
  })
}

function autoResize() {
  const el = inputRef.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = Math.min(el.scrollHeight, 120) + 'px'
}

function onMessagesScroll() {
  const el = messageContainer.value
  if (!el) return
  atBottom.value = el.scrollHeight - el.scrollTop - el.clientHeight < 80
}

function scrollToBottom(force = false) {
  nextTick(() => {
    if (!messageContainer.value) return
    if (force || atBottom.value) {
      messageContainer.value.scrollTop = messageContainer.value.scrollHeight
      atBottom.value = true
    }
  })
}

function handleNewChatEvent() {
  createNewSession()
  saveSession()
  scrollToBottom(true)
}

function handleLoadSessionEvent(e: Event) {
  const sessionId = (e as CustomEvent).detail?.sessionId
  if (sessionId) loadSession(sessionId)
}

function handleVoiceChanged() {
  voiceOn.value = localStorage.getItem('yc_voice') !== 'false'
}

onMounted(() => {
  loadSession()
  clockTimer = setInterval(() => { clock.value = Date.now() }, 1000)
  window.addEventListener('yc-new-chat', handleNewChatEvent)
  window.addEventListener('yc-load-session', handleLoadSessionEvent)
  window.addEventListener('yc-voice-changed', handleVoiceChanged)
  scrollToBottom(true)
})

onUnmounted(() => {
  Object.values(progressTimers).forEach(t => clearInterval(t))
  progressTimers = {}
  if (clockTimer) clearInterval(clockTimer)
  window.removeEventListener('yc-new-chat', handleNewChatEvent)
  window.removeEventListener('yc-load-session', handleLoadSessionEvent)
  window.removeEventListener('yc-voice-changed', handleVoiceChanged)
})

watch(messages, () => {
  if (atBottom.value) scrollToBottom()
}, { deep: true })
</script>

<style scoped>
.yc-chat {
  display: flex;
  flex-direction: column;
  height: 100%;
  max-width: 900px;
  margin: 0 auto;
  width: 100%;
  position: relative;
}

.yc-chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 20px 20px 16px;
  display: flex;
  flex-direction: column;
  gap: 16px;
  overscroll-behavior-y: contain;
  scroll-behavior: smooth;
}

.yc-chat-messages > .yc-chat-message {
  width: 100%;
  max-width: 820px;
  margin-left: auto;
  margin-right: auto;
}

.yc-chat-messages > .yc-chat-welcome {
  width: 100%;
  max-width: 820px;
  margin-left: auto;
  margin-right: auto;
}

.yc-chat-welcome {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 62vh;
  gap: 8px;
}

.yc-chat-welcome-logo {
  position: relative;
  color: var(--yc-brand);
  display: flex;
  align-items: center;
  justify-content: center;
  width: 118px;
  height: 118px;
  margin-bottom: 4px;
}

.yc-chat-welcome-logo::before,
.yc-chat-welcome-logo::after {
  content: '';
  position: absolute;
  border-radius: 50%;
  pointer-events: none;
}

.yc-chat-welcome-logo::before {
  inset: 6px;
  background: radial-gradient(circle at 50% 48%, rgba(122, 155, 122, 0.26), rgba(122, 155, 122, 0.06) 58%, transparent 72%);
  filter: blur(4px);
  animation: yc-glow 4.2s var(--yc-ease) infinite;
}

.yc-chat-welcome-logo::after {
  inset: 0;
  border: 1px solid rgba(122, 155, 122, 0.18);
  box-shadow: inset 0 0 0 10px rgba(122, 155, 122, 0.03);
}

.yc-chat-welcome-logo img {
  position: relative;
  filter: drop-shadow(0 10px 24px rgba(0, 0, 0, 0.28));
}

.yc-chat-welcome-title {
  font-size: 28px;
  font-weight: 700;
  letter-spacing: 0.14em;
  padding-left: 0.14em;
  background: linear-gradient(120deg, var(--yc-text-primary) 30%, var(--yc-brand-light) 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  animation: yc-rise 460ms var(--yc-ease-out) 40ms both;
}

.yc-chat-welcome-subtitle {
  font-size: 12px;
  color: var(--yc-text-tertiary);
  letter-spacing: 0.34em;
  padding-left: 0.34em;
  animation: yc-rise 460ms var(--yc-ease-out) 100ms both;
}

.yc-chat-welcome-greeting {
  font-size: 14px;
  color: var(--yc-text-secondary);
  margin-top: 6px;
  animation: yc-rise 460ms var(--yc-ease-out) 160ms both;
}

.yc-chat-examples {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
  margin-top: 18px;
  width: 100%;
  max-width: 560px;
  animation: yc-rise 460ms var(--yc-ease-out) 220ms both;
}

.yc-chat-example-card {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 9px 16px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--yc-card) 78%, transparent);
  border: 1px solid var(--yc-border);
  color: var(--yc-text-secondary);
  font-size: 13px;
  cursor: pointer;
  min-height: 42px;
  text-align: center;
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  transition: border-color 220ms var(--yc-ease), color 220ms var(--yc-ease), background-color 220ms var(--yc-ease), transform 220ms var(--yc-ease-out), box-shadow 220ms var(--yc-ease);
}

.yc-chat-example-card svg {
  color: var(--yc-brand);
  flex-shrink: 0;
  transition: transform 300ms var(--yc-ease-out);
}

.yc-chat-example-card:hover {
  border-color: var(--yc-border-hover);
  color: var(--yc-text-primary);
  background: var(--yc-card);
  transform: translateY(-2px);
  box-shadow: 0 8px 22px rgba(0, 0, 0, 0.18), 0 0 0 3px rgba(122, 155, 122, 0.08);
}

.yc-chat-example-card:hover svg {
  color: var(--yc-accent-warm);
  transform: scale(1.15) rotate(8deg);
}

.yc-chat-example-card:active {
  transform: translateY(0) scale(0.98);
}

.yc-chat-message {
  display: flex;
  animation: yc-slide-up 260ms cubic-bezier(0.4, 0, 0.2, 1);
}

.yc-chat-message--user { justify-content: flex-end; }
.yc-chat-message--assistant { justify-content: flex-start; }

.yc-chat-message-user { max-width: 76%; display: flex; flex-direction: column; align-items: flex-end; }
.yc-chat-message-user-content {
  background: var(--yc-gradient-brand);
  color: #FFFFFF;
  padding: 12px 17px;
  border-radius: 18px 18px 6px 18px;
  font-size: 15px;
  line-height: 1.58;
  word-break: break-word;
  white-space: pre-wrap;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18), 0 6px 18px rgba(122, 155, 122, 0.22);
}

.yc-chat-message-actions {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-top: 4px;
  margin-left: -6px;
  opacity: 0.6;
  transition: opacity 180ms var(--yc-ease);
}

.yc-chat-message:hover .yc-chat-message-actions,
.yc-chat-message-actions:focus-within {
  opacity: 1;
}

.yc-chat-message-actions--user { justify-content: flex-end; margin-left: 0; }

.yc-chat-msg-btn {
  width: 28px;
  height: 28px;
  min-height: 28px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  color: var(--yc-text-tertiary);
}

.yc-chat-msg-btn:hover {
  color: var(--yc-brand);
  background: var(--yc-surface);
}

.yc-chat-message-assistant {
  width: 100%;
  max-width: 100%;
  display: flex;
  gap: 10px;
  align-items: flex-start;
}

.yc-chat-message-assistant-avatar {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: rgba(122, 155, 122, 0.12);
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--yc-brand);
  flex-shrink: 0;
  margin-top: 2px;
}

.yc-chat-message-assistant-content {
  flex: 1;
  min-width: 0;
  background: transparent;
  border: none;
  border-radius: 0;
  padding: 3px 0 0;
}

.yc-chat-message-assistant-text {
  font-size: 15px;
  line-height: 1.7;
  color: var(--yc-text-primary);
  word-break: break-word;
}

.yc-chat-progress-wrap {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: calc(100% - 38px);
  max-width: calc(100% - 38px);
  margin-left: 38px;
  flex: 1;
}

.yc-chat-progress-card {
  background: rgba(122, 155, 122, 0.08);
  border: 1px solid rgba(122, 155, 122, 0.2);
  border-radius: 12px;
  padding: 10px 14px;
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
  transition: border-color 180ms var(--yc-ease), background-color 180ms var(--yc-ease);
}

.yc-chat-progress-card:hover {
  border-color: var(--yc-border-hover);
}

.yc-chat-progress-card--failed {
  background: rgba(232, 146, 90, 0.08);
  border-color: rgba(232, 146, 90, 0.28);
}

.yc-chat-progress-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--yc-brand);
  animation: yc-pulse-dot 1.5s ease-in-out infinite;
  flex-shrink: 0;
}

.yc-chat-progress-dot--done { animation: none; }
.yc-chat-progress-dot--failed { animation: none; background: #E8925A; }
.yc-chat-progress-dot--paused { animation: none; background: var(--yc-warning); }

.yc-chat-progress-body { flex: 1; min-width: 0; }

.yc-chat-progress-text {
  font-size: 13px;
  color: var(--yc-text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.yc-chat-progress-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 3px;
  flex-wrap: wrap;
}

.yc-chat-model-chip {
  font-size: 11px;
  line-height: 1;
  padding: 3px 7px;
  border-radius: 999px;
  background: var(--yc-surface);
  color: var(--yc-text-secondary);
}

.yc-chat-waited {
  font-size: 11px;
  color: var(--yc-text-tertiary);
  font-variant-numeric: tabular-nums;
}

.yc-chat-progress-cancel {
  font-size: 12px;
  color: var(--yc-brand);
  flex-shrink: 0;
  cursor: pointer;
  min-height: 30px;
  padding: 4px 12px;
  border-radius: 999px;
  background: rgba(122, 155, 122, 0.12);
}

.yc-chat-progress-action {
  font-size: 12px;
  color: var(--yc-brand);
  flex-shrink: 0;
  cursor: pointer;
  padding: 4px 2px;
}

.yc-chat-model-switch {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.yc-chat-model-switch-label {
  font-size: 11px;
  color: var(--yc-text-tertiary);
}

.yc-chat-model-switch-btn {
  font-size: 12px;
  padding: 5px 12px;
  min-height: 32px;
  border-radius: 999px;
  border: 1px solid var(--yc-border);
  background: var(--yc-card);
  color: var(--yc-text-secondary);
}

.yc-chat-model-switch-btn--active {
  border-color: var(--yc-brand);
  color: var(--yc-brand);
  background: rgba(122, 155, 122, 0.1);
}

.yc-chat-result {
  border-radius: 14px;
  overflow: hidden;
  border: 1px solid var(--yc-border);
  background: var(--yc-card);
}

.yc-chat-result-image {
  display: block;
  width: 100%;
  max-height: 420px;
  object-fit: contain;
  background: var(--yc-surface);
  cursor: zoom-in;
}

.yc-chat-result-video {
  display: block;
  width: 100%;
  max-height: 460px;
  background: #000;
}

.yc-chat-result-actions {
  display: flex;
  gap: 8px;
  padding: 8px 10px;
}

.yc-chat-result-btn {
  flex: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 36px;
  padding: 6px 12px;
  border-radius: 999px;
  background: var(--yc-surface);
  border: 1px solid var(--yc-border);
  color: var(--yc-text-secondary);
  font-size: 12px;
  text-decoration: none;
  cursor: pointer;
}

.yc-chat-result-btn:hover {
  border-color: var(--yc-brand);
  color: var(--yc-brand);
}

.yc-chat-progress-fail {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 12px;
  background: rgba(232, 146, 90, 0.08);
  border: 1px solid rgba(232, 146, 90, 0.25);
}

.yc-chat-progress-fail-text {
  flex: 1;
  font-size: 13px;
  color: var(--yc-text-primary);
  word-break: break-word;
}

.yc-chat-message-error {
  max-width: 86%;
  display: flex;
  align-items: center;
  gap: 12px;
  background: rgba(232, 146, 90, 0.1);
  border: 1px solid rgba(232, 146, 90, 0.3);
  border-radius: 12px;
  padding: 12px 16px;
  margin-left: 38px;
}

.yc-chat-message-error-text { font-size: 14px; color: var(--yc-text-primary); flex: 1; word-break: break-word; }

.yc-chat-retry-btn {
  padding: 6px 16px;
  border-radius: 20px;
  background: rgba(122, 155, 122, 0.12);
  color: var(--yc-brand);
  font-size: 12px;
  min-height: 34px;
  flex-shrink: 0;
  cursor: pointer;
}

.yc-thinking-dots { display: flex; gap: 6px; padding: 4px 0; }
.yc-thinking-dots span {
  width: 8px; height: 8px; border-radius: 50%;
  background: var(--yc-text-tertiary);
  animation: yc-thinking 1.2s ease-in-out infinite;
}
.yc-thinking-dots span:nth-child(2) { animation-delay: 0.2s; }
.yc-thinking-dots span:nth-child(3) { animation-delay: 0.4s; }

.yc-chat-scroll-bottom {
  position: absolute;
  right: 18px;
  bottom: 128px;
  width: 36px;
  height: 36px;
  min-height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--yc-card);
  border: 1px solid var(--yc-border);
  color: var(--yc-text-secondary);
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.2);
  z-index: 20;
}

.yc-chat-scroll-bottom:hover {
  color: var(--yc-brand);
  border-color: var(--yc-brand);
}

.yc-chat-input-area {
  flex-shrink: 0;
  padding: 8px 20px;
  padding-bottom: max(12px, env(safe-area-inset-bottom));
  background: linear-gradient(to top, color-mix(in srgb, var(--yc-bg) 94%, transparent) 46%, transparent);
}

.yc-chat-mode-switch {
  display: flex;
  gap: 4px;
  background: color-mix(in srgb, var(--yc-card) 84%, transparent);
  border: 1px solid var(--yc-border);
  border-radius: 999px;
  padding: 4px;
  margin: 0 auto 10px;
  width: fit-content;
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  box-shadow: var(--yc-shadow-1);
}

.yc-chat-mode-switch-btn {
  padding: 5px 16px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
  color: var(--yc-text-tertiary);
  min-height: 32px;
  transition: background-color 220ms var(--yc-ease), color 220ms var(--yc-ease), box-shadow 220ms var(--yc-ease);
}

.yc-chat-mode-switch-btn:hover:not(.yc-chat-mode-switch-btn--active) {
  color: var(--yc-text-primary);
  background: var(--yc-surface);
}

.yc-chat-mode-switch-btn--active {
  background: var(--yc-gradient-brand);
  color: #FFFFFF;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.22), 0 3px 10px rgba(122, 155, 122, 0.28);
}

.yc-chat-input-wrapper {
  display: flex;
  align-items: flex-end;
  gap: 6px;
  background: color-mix(in srgb, var(--yc-card) 90%, transparent);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border: 1px solid var(--yc-border-strong);
  border-radius: 26px;
  padding: 6px 10px 6px 16px;
  max-width: 820px;
  margin: 0 auto;
  box-shadow: 0 6px 24px rgba(0, 0, 0, 0.18), inset 0 1px 0 rgba(255, 255, 255, 0.05);
  transition: border-color 200ms var(--yc-ease), box-shadow 200ms var(--yc-ease), background-color 200ms var(--yc-ease);
}

.yc-chat-input-wrapper:hover {
  border-color: var(--yc-border-hover);
}

.yc-chat-input-wrapper:focus-within {
  border-color: var(--yc-brand);
  background: var(--yc-card);
  box-shadow: 0 0 0 4px rgba(122, 155, 122, 0.14), 0 10px 30px rgba(0, 0, 0, 0.22);
}

.yc-chat-type-toggle {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 6px 10px;
  margin-bottom: 4px;
  border-radius: 999px;
  background: rgba(122, 155, 122, 0.12);
  color: var(--yc-brand);
  font-size: 12px;
  font-weight: 500;
  min-height: 32px;
  flex-shrink: 0;
  white-space: nowrap;
}

.yc-chat-input {
  flex: 1;
  background: transparent;
  border: none;
  outline: none;
  color: var(--yc-text-primary);
  font-size: 15px;
  line-height: 1.5;
  resize: none;
  max-height: 120px;
  min-height: 44px;
  padding: 8px 0;
  font-family: inherit;
}

.yc-chat-voice-toggle {
  width: 36px;
  height: 36px;
  min-height: 36px;
  margin-bottom: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  color: var(--yc-text-tertiary);
  flex-shrink: 0;
}

.yc-chat-voice-toggle--on {
  color: var(--yc-brand);
}

.yc-chat-voice-toggle:hover {
  background: var(--yc-surface);
}

.yc-chat-input:focus,
.yc-chat-input:focus-visible {
  outline: none !important;
  box-shadow: none !important;
}

.yc-chat-input-send {
  width: 40px;
  height: 40px;
  min-height: 40px !important;
  margin-bottom: 2px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  color: var(--yc-text-tertiary);
  flex-shrink: 0;
  transition: background-color 200ms var(--yc-ease), color 200ms var(--yc-ease);
}

.yc-chat-input-send--active {
  background: var(--yc-gradient-brand);
  color: #FFFFFF;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.24), 0 4px 14px rgba(122, 155, 122, 0.36);
}

.yc-chat-input-send--active:hover {
  filter: brightness(1.06);
  transform: translateY(-1px) scale(1.03);
}

.yc-chat-input-send:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.yc-chat-preview {
  position: fixed;
  inset: 0;
  z-index: 900;
  background: rgba(0, 0, 0, 0.88);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.yc-chat-preview-img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
  border-radius: 12px;
}

.yc-chat-preview-close {
  position: absolute;
  top: max(16px, env(safe-area-inset-top));
  right: 16px;
  width: 40px;
  height: 40px;
  min-height: 40px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.14);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
}

.yc-sheet-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.6);
  z-index: 400;
  display: flex;
  align-items: flex-end;
  justify-content: center;
}

.yc-sheet {
  width: 100%;
  max-width: 600px;
  max-height: 50vh;
  background: var(--yc-card);
  border-radius: 20px 20px 0 0;
  border: 1px solid var(--yc-border);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.yc-sheet-handle {
  width: 36px;
  height: 4px;
  background: var(--yc-surface);
  border-radius: 999px;
  margin: 12px auto;
  flex-shrink: 0;
}

.yc-sheet-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--yc-text-primary);
  padding: 0 20px 12px;
  flex-shrink: 0;
  text-align: center;
}

.yc-sheet-content {
  flex: 1;
  overflow-y: auto;
  padding: 0 20px 20px;
}

.yc-picker-options {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.yc-picker-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
  border-radius: 12px;
  color: var(--yc-text-primary);
  font-size: 15px;
  cursor: pointer;
  min-height: 48px;
}

.yc-picker-option:hover {
  background: var(--yc-surface);
}

.yc-picker-option--active {
  background: rgba(122, 155, 122, 0.12);
  color: var(--yc-brand);
}

.yc-picker-check {
  color: var(--yc-brand);
  flex-shrink: 0;
}

.yc-sheet-enter-active,
.yc-sheet-leave-active {
  transition: opacity 240ms var(--yc-ease), transform 240ms var(--yc-ease);
}

.yc-sheet-enter-from,
.yc-sheet-leave-to {
  opacity: 0;
}

.yc-sheet-enter-from .yc-sheet,
.yc-sheet-leave-to .yc-sheet {
  transform: translateY(100%);
}

@media (max-width: 480px) {
  .yc-chat-messages { padding: 14px 14px 12px; gap: 14px; }
  .yc-chat-input-area { padding-left: 12px; padding-right: 12px; }
  .yc-chat-progress-wrap { margin-left: 0; width: 100%; max-width: 100%; }
  .yc-chat-message-error { margin-left: 0; max-width: 100%; }
  .yc-chat-message-assistant { width: 100%; max-width: 100%; }
  .yc-chat-message-user { max-width: 82%; }
  .yc-chat-message-actions { opacity: 0.8; }
}
</style>