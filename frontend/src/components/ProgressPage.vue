<template>
  <div class="yc-progress-page">
    <div class="yc-progress-page-header">
      <button type="button" class="yc-progress-page-back" aria-label="返回" @click="handleBack">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="15 18 9 12 15 6"/>
        </svg>
      </button>
      <h3 class="yc-progress-page-title">任务详情</h3>
      <div class="yc-progress-page-head-spacer" aria-hidden="true"></div>
    </div>

    <div v-if="taskNotFound" class="yc-progress-page-loading">
      <p>任务不存在或已被删除</p>
      <button type="button" class="yc-progress-page-back-btn" @click="handleBack">返回</button>
    </div>

    <div v-else-if="task" class="yc-progress-page-content">
      <div class="yc-progress-page-info">
        <div class="yc-progress-page-type">{{ getTaskTypeLabel(task.task_type, task.mode) }}</div>
        <h4 class="yc-progress-page-name">{{ getFriendlyName(task) }}</h4>
        <div class="yc-progress-page-meta">
          <span v-if="task.created_at">{{ formatTime(task.created_at) }}</span>
        </div>
      </div>

      <!-- 云端后台运行提示（仅未完成时显示） -->
      <div
        v-if="task.status === 'running' || task.status === 'queued' || task.status === 'retrying'"
        class="yc-progress-cloud-hint"
      >
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z"/>
        </svg>
        <span>任务正在云端后台生成，退出页面不会中断，可稍后回来查看</span>
      </div>

      <!-- 任务操作按钮 -->
      <div class="yc-progress-page-actions">
        <button
          v-if="task.status === 'running' || task.status === 'queued' || task.status === 'retrying' || (task.task_type === 'image' && task.status === 'pending')"
          type="button"
          class="yc-progress-action-btn yc-progress-action-btn--neutral"
          @click="handleStop"
        >
          停止任务
        </button>
        <button
          v-if="(task.status === 'pending' || task.status === 'failed') && task.task_type !== 'image'"
          type="button"
          class="yc-progress-action-btn yc-progress-action-btn--green"
          @click="handleResume"
        >
          {{ task.status === 'failed' ? '重试' : '续传' }}
        </button>
        <button
          type="button"
          class="yc-progress-action-btn yc-progress-action-btn--danger"
          @click="handleDelete"
        >
          删除
        </button>
      </div>

      <!-- 视频排队中：切换模型（尚未真正提交生成时可切换） -->
      <div v-if="canSwitchVideoModel" class="yc-video-switch-card">
        <div class="yc-video-switch-label">排队模型策略</div>
        <div class="yc-video-switch-btns">
          <button type="button" class="yc-video-switch-btn" @click="handleSwitchModel('smart')">智能切换</button>
          <button type="button" class="yc-video-switch-btn" @click="handleSwitchModel('only25')">只等 2.5</button>
          <button type="button" class="yc-video-switch-btn" @click="handleSwitchModel('only20')">改用 2.0</button>
        </div>
      </div>

      <!-- 排队/重试：橙色提示条 -->
      <div v-if="task.status === 'queued' || task.status === 'retrying'" class="yc-progress-queue-info">
        <span class="yc-progress-queue-dot"></span>
        <span v-html="progressMessage || (task.status === 'retrying' ? '线路繁忙，自动重试中...' : '排队中，请耐心等待...')"></span>
      </div>

      <!-- 图片任务 -->
      <div v-if="task.task_type === 'image'" class="yc-progress-page-image-result">
        <img
          v-if="task.final_video_file"
          :src="imageResultUrl"
          class="yc-progress-page-image"
          alt="生成图片"
         loading="lazy" @error="hideBrokenImage" />
        <div v-else class="yc-progress-page-loading">
          <div v-if="!taskFailed && !needsResume" class="yc-progress-page-spinner"></div>
          <p v-if="taskFailed" style="color:#f87171;max-width:520px;word-break:break-all">{{ failedMessage }}</p>
          <p v-else-if="needsResume">任务已停止或未在运行，请删除后重新生成</p>
          <p v-else>{{ progressPct > 0 ? progressPct + '% · ' : '' }}图片生成中...</p>
        </div>

        <div v-if="task.final_video_file" class="yc-progress-page-download">
          <a :href="imageResultUrl" download class="yc-progress-download-btn">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/>
              <polyline points="7 10 12 15 17 10"/>
              <line x1="12" y1="15" x2="12" y2="3"/>
            </svg>
            下载图片
          </a>
          <button type="button" class="yc-progress-delete-btn" @click="handleDelete">
            删除作品
          </button>
        </div>

        <div v-if="task.final_video_file" class="yc-progress-page-feedback">
          <span class="yc-progress-page-feedback-label">{{ feedbackText }}</span>
          <button
            type="button"
            class="yc-progress-feedback-btn"
            :class="{ 'yc-progress-feedback-btn--active': feedbackValue === true }"
            @click="submitFeedback(true)"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
              <path d="M14 9V5a3 3 0 00-3-3l-4 9v11h11.28a2 2 0 002-1.7l1.38-9a2 2 0 00-2-2.3H14z"/>
              <path d="M7 22H4a2 2 0 01-2-2v-7a2 2 0 012-2h3"/>
            </svg>
          </button>
          <button
            type="button"
            class="yc-progress-feedback-btn"
            :class="{ 'yc-progress-feedback-btn--active': feedbackValue === false }"
            @click="submitFeedback(false)"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
              <path d="M10 15v4a3 3 0 003 3l4-9V2H5.72a2 2 0 00-2 1.7l-1.38 9a2 2 0 002 2.3H10z"/>
              <path d="M17 2h3a2 2 0 012 2v7a2 2 0 01-2 2h-3"/>
            </svg>
          </button>
        </div>
      </div>

      <!-- 视频任务 -->
      <template v-else>
        <div v-if="!resultVideoVisible && !taskFailed" class="yc-progress-page-bar-section">
          <div class="yc-progress-page-bar-wrapper">
            <div class="yc-progress-page-bar">
              <div
                class="yc-progress-page-bar-fill"
                :style="{ width: (progressPct || 0) + '%', background: getProgressColor() }"
              ></div>
            </div>
            <span class="yc-progress-page-bar-text">{{ progressPct || 0 }}%</span>
          </div>
          <p v-if="task.status !== 'queued'" class="yc-progress-page-bar-status">{{ getStatusMessage() }}</p>
        </div>

        <div v-if="taskFailed" class="yc-progress-page-error">
          <div class="yc-progress-page-error-icon">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
              <path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/>
              <line x1="12" y1="9" x2="12" y2="13"/>
              <line x1="12" y1="17" x2="12.01" y2="17"/>
            </svg>
          </div>
          <div class="yc-progress-page-error-content">
            <h4 class="yc-progress-page-error-title">任务执行失败</h4>
            <p class="yc-progress-page-error-message">{{ failedMessage }}</p>
            <button type="button" class="yc-progress-delete-btn" @click="handleResume">
              重试失败步骤
            </button>
            <button type="button" class="yc-progress-delete-btn" @click="goBack">
              返回重新生成
            </button>
          </div>
        </div>

        <div v-if="resultVideoVisible" class="yc-progress-page-result">
          <h4 class="yc-progress-page-result-title">生成结果</h4>
          <div v-if="!videoLoaded" class="yc-video-loading">
            <div class="yc-progress-page-spinner"></div>
            <p>视频加载中...</p>
          </div>
          <video
            :src="resultVideoSrc"
            controls
            class="yc-progress-page-result-video"
            :class="{ 'yc-video-loaded': videoLoaded }"
            @loadeddata="videoLoaded = true"
          ></video>

          <div class="yc-progress-page-download">
            <a :href="resultVideoSrc" download class="yc-progress-download-btn">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/>
                <polyline points="7 10 12 15 17 10"/>
                <line x1="12" y1="15" x2="12" y2="3"/>
              </svg>
              下载视频
            </a>
          </div>

          <div class="yc-progress-page-feedback">

            <span class="yc-progress-page-feedback-label">{{ feedbackText }}</span>
            <button
              type="button"
              class="yc-progress-feedback-btn"
              :class="{ 'yc-progress-feedback-btn--active': feedbackValue === true }"
              @click="submitFeedback(true)"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <path d="M14 9V5a3 3 0 00-3-3l-4 9v11h11.28a2 2 0 002-1.7l1.38-9a2 2 0 00-2-2.3H14z"/>
                <path d="M7 22H4a2 2 0 01-2-2v-7a2 2 0 012-2h3"/>
              </svg>
            </button>
            <button
              type="button"
              class="yc-progress-feedback-btn"
              :class="{ 'yc-progress-feedback-btn--active': feedbackValue === false }"
              @click="submitFeedback(false)"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <path d="M10 15v4a3 3 0 003 3l4-9V2H5.72a2 2 0 00-2 1.7l-1.38 9a2 2 0 002 2.3H10z"/>
                <path d="M17 2h3a2 2 0 012 2v7a2 2 0 01-2 2h-3"/>
              </svg>
            </button>
          </div>
        </div>

        <!-- 分镜列表（短剧/创意视频） -->
        <div v-if="isCreativeVideo && sceneList.length > 0" class="yc-scene-list">
          <h4 class="yc-scene-list-title">分镜详情</h4>
          <div class="yc-scene-list-grid">
            <div v-for="(scene, idx) in sceneList" :key="idx" class="yc-scene-item">
              <div class="yc-scene-item-thumb">
                <img v-if="scene.thumb" :src="scene.thumb" alt="`分镜${idx+1}`" class="yc-scene-thumb-img" loading="lazy" />
                <div v-else class="yc-scene-thumb-placeholder">
                  <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><rect x="2" y="4" width="20" height="16" rx="2"/><line x1="7" y1="4" x2="7" y2="20"/><line x1="17" y1="4" x2="17" y2="20"/></svg>
                </div>
                <span class="yc-scene-item-num">{{ idx + 1 }}</span>
              </div>
              <div class="yc-scene-item-info">
                <p class="yc-scene-item-prompt">{{ scene.prompt || '分镜 ' + (idx+1) }}</p>
                <div class="yc-scene-item-actions">
                  <button type="button" class="yc-scene-regen-btn" @click="openSceneEditor(idx)">
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>
                    编辑
                  </button>
                  <button type="button" class="yc-scene-regen-btn" @click="openSceneHistory(idx)">
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><polyline points="3 3 3 8 8 8"/><polyline points="12 7 12 12 15 14"/></svg>
                    历史
                  </button>
                  <button v-if="task.status === 'completed'" type="button" class="yc-scene-regen-btn" @click="regenerateScene(idx)" :disabled="regenerating">
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
                    重生成
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </template>

      <!-- 留言板 -->
      <CommentBoard v-if="task.status === 'running' || task.status === 'queued'" />
    </div>

    <div v-else class="yc-progress-page-loading">
      <div class="yc-progress-page-spinner"></div>
      <p>加载中...</p>
    </div>

    <!-- 分镜编辑弹窗 -->
    <Transition name="yc-sheet">
      <div v-if="sceneEditOpen" class="yc-sheet-overlay" @click="sceneEditOpen = false">
        <div class="yc-sheet yc-scene-modal" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">编辑分镜 {{ sceneEditIdx + 1 }}</h3>
          <div class="yc-sheet-content">
            <div class="yc-config-form">
              <div class="yc-config-field">
                <label>画面提示词（修改后会重生成该分镜视频并重新合成）</label>
                <textarea v-model="sceneEditPrompt" rows="4" maxlength="5000" placeholder="描述该分镜的画面、动作、镜头运动..."></textarea>
              </div>
              <div class="yc-config-field">
                <label>尾帧提示词（可选，用于链式下一镜衔接）</label>
                <textarea v-model="sceneEditEndPrompt" rows="2" maxlength="3000" placeholder="尾帧画面描述..."></textarea>
              </div>
              <div class="yc-config-field">
                <label>对白（修改后会重新配音、重做字幕并重新合成）</label>
                <textarea v-model="sceneEditDialogue" rows="2" maxlength="2000" placeholder="该分镜角色台词..."></textarea>
              </div>
              <div class="yc-config-field">
                <label>旁白（修改后会重新配音、重做字幕并重新合成）</label>
                <textarea v-model="sceneEditNarration" rows="2" maxlength="3000" placeholder="该分镜旁白..."></textarea>
              </div>
              <p class="yc-scene-modal-hint">保存前会自动把当前版本存入历史，可随时对比或回滚。仅修改对白/旁白不会重新生成画面；仅修改画面提示词不会重配已有音频。</p>
              <button type="button" class="yc-config-save" :disabled="sceneEditSaving" @click="saveSceneEdit">
                {{ sceneEditSaving ? '保存中...' : '保存并重跑受影响步骤' }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 分镜历史版本弹窗 -->
    <Transition name="yc-sheet">
      <div v-if="sceneHistoryOpen" class="yc-sheet-overlay" @click="sceneHistoryOpen = false">
        <div class="yc-sheet yc-scene-modal" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">分镜 {{ sceneHistoryIdx + 1 }} 历史版本</h3>
          <div class="yc-sheet-content">
            <div v-if="sceneCurrent" class="yc-scene-version-card yc-scene-version-current">
              <div class="yc-scene-version-head">
                <strong>当前版本</strong>
                <span class="yc-scene-version-reason">正在使用</span>
              </div>
              <p class="yc-scene-version-prompt">{{ sceneCurrent.prompt || '（无提示词）' }}</p>
              <p v-if="sceneCurrent.dialogue || sceneCurrent.narration_text" class="yc-scene-version-sub">对白：{{ sceneCurrent.dialogue || '—' }} · 旁白：{{ sceneCurrent.narration_text || '—' }}</p>
            </div>
            <p v-if="sceneVersionsLoading" class="yc-scene-modal-hint">加载中...</p>
            <p v-else-if="sceneVersions.length === 0" class="yc-scene-modal-hint">还没有历史版本。每次编辑分镜或重生成时会自动保存旧版本。</p>
            <div v-for="v in sceneVersions" :key="v.version_id" class="yc-scene-version-card">
              <div class="yc-scene-version-head">
                <strong>{{ formatVersionTime(v.created_at) }}</strong>
                <span class="yc-scene-version-reason">{{ versionReasonLabel(v.reason) }}</span>
              </div>
              <p class="yc-scene-version-prompt">{{ v.prompt || '（无提示词）' }}</p>
              <p v-if="v.dialogue || v.narration_text" class="yc-scene-version-sub">对白：{{ v.dialogue || '—' }} · 旁白：{{ v.narration_text || '—' }}</p>
              <button type="button" class="yc-scene-regen-btn" :disabled="!!sceneRestoringId" @click="restoreScene(v.version_id)">
                {{ sceneRestoringId === v.version_id ? '回滚中...' : '回滚到此版本' }}
              </button>
            </div>
            <button type="button" class="yc-scene-modal-close" @click="sceneHistoryOpen = false">关闭</button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 点踩反馈弹窗 -->
    <Transition name="yc-sheet">
      <div v-if="showNegativeSheet" class="yc-sheet-overlay" @click="showNegativeSheet = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">哪里不好？</h3>
          <div class="yc-sheet-content">
            <div class="yc-config-form">
              <div class="yc-config-field">
                <label>用中文描述问题</label>
                <textarea v-model="negativeIssue" rows="3" placeholder="比如：颜色太红、像葡萄柚、皮太光滑..."></textarea>
              </div>
              <button type="button" class="yc-config-save" @click="confirmNegativeFeedback">提交</button>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'

function hideBrokenImage(e: Event) {
  const el = e.target as HTMLImageElement | null
  if (el) el.style.display = 'none'
}
import { useProgress } from '@/composables/useProgress'
import { useToast } from '@/composables/useToast'
import { useNavigation } from '@/composables/useNavigation'
import { appState } from '@/store'
import type { TaskState } from '@/types'
import * as api from '@/api'
import CommentBoard from '@/components/CommentBoard.vue'
import { getFriendlyTaskName } from '@/utils/taskNames'

const props = defineProps<{ taskId: string }>()
const emit = defineEmits<{ (e: 'close'): void }>()

const { showToast } = useToast()
const { goBack } = useNavigation()

const {
  progressPct,
  progressMessage,
  resultVideoVisible,
  resultVideoSrc,
  taskFailed,
  failedMessage,
  needsResume,
  latestTaskState,
  mountProgressPage,
  unmountProgressPage,
  resumeTask,
} = useProgress()

const task = ref<TaskState | null>(null)
// 同步轮询拉到的最新任务状态（status、final_video_file 等），避免完成后按钮与结果卡不刷新
watch(latestTaskState, (s) => {
  if (s && s.task_id === props.taskId) {
    task.value = { ...s }
  }
})
const imageResultUrl = computed(() => {
  return task.value && task.value.task_id
    ? api.taskMediaUrl(task.value.task_id, 'image', task.value.media_token)
    : ''
})
const taskNotFound = ref(false)
const feedbackValue = ref<boolean | null>(null)
const videoLoaded = ref(false)
const regenerating = ref(false)
const sceneEditOpen = ref(false)
const sceneEditIdx = ref(0)
const sceneEditPrompt = ref('')
const sceneEditEndPrompt = ref('')
const sceneEditDialogue = ref('')
const sceneEditNarration = ref('')
const sceneEditSaving = ref(false)
const sceneHistoryOpen = ref(false)
const sceneHistoryIdx = ref(0)
const sceneVersions = ref<any[]>([])
const sceneCurrent = ref<any>(null)
const sceneVersionsLoading = ref(false)
const sceneRestoringId = ref('')
const showNegativeSheet = ref(false)
const negativeIssue = ref('')
const queuePosition = ref<number | null>(null)
let queuePollTimer: ReturnType<typeof setInterval> | null = null

const feedbackText = computed(() => {
  if (feedbackValue.value === true) return '感谢反馈，我们会持续改进～'
  if (feedbackValue.value === false) return '已记录，我们会改进'
  return '这个结果怎么样？'
})

const canSwitchVideoModel = computed(() => {
  const t: any = task.value
  if (!t) return false
  if (t.task_type === 'image') return false
  if (!['running', 'queued', 'retrying'].includes(t.status)) return false
  // 已拿到 video_id（真正开始生成）后不允许切换模型
  return !t.video_id
})

async function handleSwitchModel(mode: string) {
  try {
    const res = await api.switchVideoModel(props.taskId, mode)
    if (res && res.ok) {
      showToast(`已切换为「${res.label || mode}」`, 2000)
      await init()
    } else {
      showToast(res?.detail || '切换失败', 2500)
    }
  } catch {
    showToast('切换失败，请稍后重试', 2500)
  }
}

const isCreativeVideo = computed(() => {
  return task.value && (task.value.task_type === 'creative' || task.value.mode === 'short_drama')
})

const sceneList = computed(() => {
  const t = task.value
  if (!t) return []
  const prompts = (t as any).scene_prompts || []
  const thumbs = (t as any).scene_thumbnails || []
  return prompts.map((p: string, i: number) => ({
    prompt: p,
    thumb: thumbs[i] ? api.withMediaToken(`/api/tasks/${t.task_id}/scene/${i}/thumb`, (t as any).media_token) : null,
  }))
})

async function fetchQueuePosition() {
  try {
    const res = await api.getConcurrency()
    if (res && res.queued_tasks) {
      const idx = res.queued_tasks.findIndex((t: any) => t.task_id === props.taskId)
      queuePosition.value = idx >= 0 ? idx + 1 : null
    }
  } catch {
    queuePosition.value = null
  }
}

function startQueuePolling() {
  stopQueuePolling()
  fetchQueuePosition()
  queuePollTimer = setInterval(fetchQueuePosition, 5000)
}

function stopQueuePolling() {
  if (queuePollTimer) {
    clearInterval(queuePollTimer)
    queuePollTimer = null
  }
}

async function init() {
  try {
    const state = await mountProgressPage(props.taskId)
    if (!state) {
      taskNotFound.value = true
      return
    }
    task.value = state
    if (state && state.task_type !== 'image') {
      appState.currentArtifactsTaskId = props.taskId
    }
    if (state && state.status === 'queued') {
      startQueuePolling()
    }
  } catch {
    taskNotFound.value = true
  }
}

function handleBack() {
  location.hash = ''
  emit('close')
}

function getFriendlyName(task: any): string {
  return getFriendlyTaskName(task)
}

function getTaskTypeLabel(type?: string, mode?: string): string {
  const labels: Record<string, string> = {
    simple: '简单视频',
    creative: '创意长视频',
    manuscript: '文稿视频',
    poetry: '诗词视频',
    anchor: '数字人',
    image: '图片生成',
  }
  if (type === 'simple' && mode) {
    const m = String(mode).toLowerCase()
    if (m === 'reference' || m === 'i2v' || m === 'ti2vid') return '图生视频'
    if (m === 'keyframe' || m === 'keyframes') return '关键帧动画'
  }
  return labels[type || ''] || type || '未知'
}

function getStatusMessage(): string {
  const pct = progressPct.value || 0
  if (taskFailed.value) return '生成失败'
  if (resultVideoVisible.value) return '已完成'
  if (pct >= 100) return '已完成'
  // 排队中只显示"排队中"，详细信息看顶部橙色条，避免重复
  if (task.value?.status === 'queued') return '排队中'
  if (task.value?.status === 'retrying') return '自动重试中'
  // 其他阶段有真实消息就显示
  if (progressMessage.value) {
    return progressMessage.value.replace(/<[^>]+>/g, '').trim()
  }
  if (pct === 0) return '正在提交任务...'
  if (pct < 20) return '排队中'
  if (pct < 40) return '正在生成画面...'
  if (pct < 60) return '正在渲染视频...'
  if (pct < 80) return '正在后期优化...'
  if (pct < 95) return '即将完成...'
  return '即将完成...'
}

function formatTime(date: string | number): string {
  if (!date) return ''
  const d = new Date(date)
  if (isNaN(d.getTime())) return ''
  return d.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

function getProgressColor(): string {
  const step = task.value?.current_step || ''
  const colors: Record<string, string> = {
    script: '#7A9B7A',
    character: '#7A9B7A',
    storyboard: '#7A9B7A',
    video: '#E8925A',
    audio: '#E8925A',
    final: '#7A9B7A',
  }
  return colors[step] || '#7A9B7A'
}

async function submitFeedback(good: boolean) {
  if (feedbackValue.value !== null) {
    showToast('已经反馈过了', 1500)
    return
  }

  if (good) {
    feedbackValue.value = true
    showToast('感谢反馈！', 2000)
    const word = task.value?.creative_name || ''
    if (word) {
      try {
        await api.submitFeedback(word, true)
      } catch {
        // 静默失败
      }
    }
  } else {
    // 点踩：打开弹窗
    showNegativeSheet.value = true
  }
}

async function confirmNegativeFeedback() {
  const issue = negativeIssue.value.trim() || '画面有问题'
  const word = task.value?.creative_name || ''

  showNegativeSheet.value = false
  feedbackValue.value = false
  showToast('已记录，我们会改进', 2000)

  if (word) {
    try {
      await api.submitNegativeFeedback(word, issue, '')
    } catch {
      // 静默失败
    }
  }
  negativeIssue.value = ''
}

async function handleStop() {
  try {
    const res = await api.stopTask(props.taskId)
    if (res.ok) {
      showToast('已停止', 1500)
      await init()
    }
  } catch {
    showToast('停止失败', 1500)
  }
}

async function handleResume() {
  try {
    const res = await api.resumeTask(props.taskId)
    if (res.ok) {
      showToast('已恢复执行', 1500)
      await init()
    }
  } catch {
    showToast('续传失败', 1500)
  }
}

async function regenerateScene(idx: number) {
  if (regenerating.value) return
  if (!task.value) return
  regenerating.value = true
  try {
    const res = await api.apiFetch(`${api.API_BASE}/tasks/${task.value.task_id}/regenerate_scene/${idx}`, { method: 'POST' })
    const data = await res.json()
    if (data.ok) {
      showToast('分镜已重新生成', 2000)
      // 刷新任务状态
      await init()
    } else {
      showToast(data.detail || '重生成失败', 3000)
    }
  } catch (e: any) {
    showToast(e.message || '重生成失败', 3000)
  } finally {
    regenerating.value = false
  }
}

function formatVersionTime(ts: number): string {
  if (!ts) return '未知时间'
  const d = new Date(ts * 1000)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}

function versionReasonLabel(reason?: string): string {
  const map: Record<string, string> = {
    edit: '编辑前备份',
    regenerate: '重生成前备份',
    'before-restore': '回滚前备份',
    manual: '手动备份',
  }
  return map[reason || ''] || '历史版本'
}

async function openSceneEditor(idx: number) {
  if (!task.value) return
  if (task.value.status === 'running' || task.value.status === 'queued') {
    showToast('任务运行中，请等待完成或先停止再编辑分镜', 2500)
    return
  }
  sceneEditIdx.value = idx
  try {
    const data = await api.getSceneVersions(task.value.task_id, idx)
    if (data && data.current) {
      sceneEditPrompt.value = data.current.prompt || ''
      sceneEditEndPrompt.value = data.current.end_frame_prompt || ''
      sceneEditDialogue.value = data.current.dialogue || ''
      sceneEditNarration.value = data.current.narration_text || ''
    } else {
      sceneEditPrompt.value = sceneList.value[idx]?.prompt || ''
      sceneEditEndPrompt.value = ''
      sceneEditDialogue.value = ''
      sceneEditNarration.value = ''
    }
    sceneEditOpen.value = true
  } catch {
    showToast('读取分镜信息失败', 2500)
  }
}

async function saveSceneEdit() {
  if (!task.value || sceneEditSaving.value) return
  sceneEditSaving.value = true
  try {
    const data = await api.editScene(task.value.task_id, sceneEditIdx.value, {
      prompt: sceneEditPrompt.value,
      end_frame_prompt: sceneEditEndPrompt.value,
      dialogue: sceneEditDialogue.value,
      narration_text: sceneEditNarration.value,
      regenerate: true,
    })
    if (data && data.ok) {
      sceneEditOpen.value = false
      showToast(data.changed === false ? '内容未变化' : '已保存，正在重跑受影响步骤', 2500)
      await init()
    } else {
      showToast(data?.detail || '保存失败', 3000)
    }
  } catch (e: any) {
    showToast(e?.message || '保存失败', 3000)
  } finally {
    sceneEditSaving.value = false
  }
}

async function loadSceneVersions() {
  if (!task.value) return
  sceneVersionsLoading.value = true
  try {
    const data = await api.getSceneVersions(task.value.task_id, sceneHistoryIdx.value)
    sceneVersions.value = data?.versions || []
    sceneCurrent.value = data?.current || null
  } catch {
    sceneVersions.value = []
    sceneCurrent.value = null
    showToast('读取历史版本失败', 2500)
  } finally {
    sceneVersionsLoading.value = false
  }
}

async function openSceneHistory(idx: number) {
  if (!task.value) return
  sceneHistoryIdx.value = idx
  sceneVersions.value = []
  sceneCurrent.value = null
  sceneHistoryOpen.value = true
  await loadSceneVersions()
}

async function restoreScene(versionId: string) {
  if (!task.value || sceneRestoringId.value) return
  if (!window.confirm('确定回滚到该历史版本？当前版本会先自动备份，回滚后会重新配音和合成成片。')) return
  sceneRestoringId.value = versionId
  try {
    const data = await api.restoreSceneVersion(task.value.task_id, sceneHistoryIdx.value, versionId, true)
    if (data && data.ok) {
      showToast('已回滚，正在重新合成', 2500)
      sceneHistoryOpen.value = false
      await init()
    } else {
      showToast(data?.detail || '回滚失败', 3000)
    }
  } catch (e: any) {
    showToast(e?.message || '回滚失败', 3000)
  } finally {
    sceneRestoringId.value = ''
  }
}

async function handleDelete() {
  try {
    const res = await api.deleteTask(props.taskId)
    if (res.ok) {
      showToast('已删除', 1500)
      handleBack()
    }
  } catch {
    showToast('删除失败', 1500)
  }
}

onMounted(() => { init() })
onUnmounted(() => { stopQueuePolling(); unmountProgressPage() })
</script>

<style scoped>
.yc-progress-page {
  display: flex;
  flex-direction: column;
  height: 100%;
  max-height: 100vh;
  background: var(--yc-bg);
}

.yc-progress-page-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--yc-border);
  flex-shrink: 0;
  background: var(--yc-card);
}

.yc-progress-page-back,
.yc-progress-page-close {
  width: 48px;
  height: 48px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  color: var(--yc-text-tertiary);
  cursor: pointer;
  flex-shrink: 0;
}

.yc-progress-page-title {
  flex: 1;
  font-size: 17px;
  font-weight: 600;
  text-align: center;
  color: var(--yc-text-primary);
}

.yc-progress-page-head-spacer {
  width: 40px;
  height: 40px;
  flex-shrink: 0;
}

.yc-progress-page-content {
  flex: 1;
  overflow-y: auto;
  padding: 20px 20px 28px;
  max-width: 820px;
  margin: 0 auto;
  width: 100%;
}

.yc-progress-page-loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 32px;
  color: var(--yc-text-tertiary);
}

.yc-progress-page-back-btn {
  padding: 10px 24px;
  border-radius: 999px;
  background: var(--yc-brand);
  color: #FFFFFF;
  font-size: 14px;
  cursor: pointer;
  min-height: 44px;
}

.yc-progress-page-spinner {
  width: 32px;
  height: 32px;
  border: 2px solid var(--yc-surface);
  border-top-color: var(--yc-brand);
  border-radius: 50%;
  animation: yc-spin 1s linear infinite;
}

.yc-progress-page-actions {
  display: flex;
  gap: 10px;
  margin-bottom: 14px;
  flex-wrap: wrap;
  align-items: center;
}

.yc-progress-action-btn {
  padding: 9px 18px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  min-height: 40px;
  border: 1px solid transparent;
  transition: all 180ms var(--yc-ease);
}

.yc-progress-action-btn--green {
  background: linear-gradient(135deg, var(--yc-brand-light), var(--yc-brand));
  color: #FFFFFF;
  box-shadow: 0 4px 12px rgba(122, 155, 122, 0.24);
}

.yc-progress-action-btn--neutral {
  background: var(--yc-surface);
  color: var(--yc-text-primary);
  border-color: var(--yc-border);
}
.yc-progress-action-btn--neutral:hover { border-color: var(--yc-border-hover); }

.yc-progress-action-btn--danger {
  background: transparent;
  color: var(--yc-danger);
  border-color: rgba(232, 108, 96, 0.25);
  margin-left: auto;
}
.yc-progress-action-btn--danger:hover { background: rgba(232, 108, 96, 0.08); }

.yc-video-switch-card {
  background: var(--yc-card);
  border: 1px solid var(--yc-border);
  border-radius: 14px;
  padding: 12px 14px;
  margin-bottom: 16px;
}
.yc-video-switch-label {
  font-size: 12px;
  color: var(--yc-text-tertiary);
  margin-bottom: 8px;
}
.yc-video-switch-btns {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}
.yc-video-switch-btn {
  padding: 8px 6px;
  min-height: 38px;
  border-radius: 10px;
  background: var(--yc-surface);
  border: 1px solid var(--yc-border);
  color: var(--yc-text-secondary);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: all 180ms var(--yc-ease);
}
.yc-video-switch-btn:hover {
  border-color: var(--yc-brand);
  color: var(--yc-brand);
}

.yc-progress-queue-info {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  background: rgba(232, 146, 90, 0.1);
  border: 1px solid rgba(232, 146, 90, 0.3);
  border-radius: 12px;
  font-size: 13px;
  color: #E8925A;
  margin-bottom: 16px;
}

.yc-progress-cloud-hint {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  background: rgba(122, 155, 122, 0.10);
  border: 1px solid rgba(122, 155, 122, 0.28);
  border-radius: 12px;
  font-size: 12.5px;
  line-height: 1.6;
  color: #5E7D5E;
  margin-bottom: 16px;
  box-sizing: border-box;
}

.yc-progress-cloud-hint svg {
  flex-shrink: 0;
  color: #5E7D5E;
}


.yc-progress-queue-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #E8925A;
  animation: yc-pulse-dot 1.5s ease-in-out infinite;
  flex-shrink: 0;
}

.yc-progress-page-image-result {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  padding: 20px 0;
}

.yc-progress-page-image {
  max-width: 100%;
  max-height: 70vh;
  border-radius: 12px;
  border: 1px solid var(--yc-border);
}

.yc-progress-page-info {
  margin-bottom: 16px;
}

.yc-progress-page-type {
  font-size: 12px;
  font-weight: 500;
  color: var(--yc-brand);
  background: rgba(122, 155, 122, 0.12);
  padding: 4px 12px;
  border-radius: 999px;
  display: inline-block;
  margin-bottom: 8px;
}

.yc-progress-page-name {
  font-size: 20px;
  font-weight: 600;
  color: var(--yc-text-primary);
  margin-bottom: 4px;
}

.yc-progress-page-meta {
  font-size: 13px;
  color: var(--yc-text-tertiary);
  display: flex;
  gap: 8px;
}

.yc-progress-page-bar-section {
  margin-bottom: 20px;
  padding: 20px;
  background: var(--yc-card);
  border: 1px solid var(--yc-border);
  border-radius: 16px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.05);
}

.yc-progress-page-bar-wrapper {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 8px;
}

.yc-progress-page-bar {
  flex: 1;
  height: 8px;
  background: var(--yc-surface);
  border-radius: 999px;
  overflow: hidden;
}

.yc-progress-page-bar-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 0.3s cubic-bezier(0.32, 0.72, 0, 1);
}

.yc-progress-page-bar-text {
  font-size: 14px;
  font-weight: 600;
  color: var(--yc-text-secondary);
  min-width: 40px;
  text-align: right;
}

.yc-progress-page-bar-status {
  font-size: 13px;
  color: var(--yc-text-tertiary);
  line-height: 1.6;
}

.yc-progress-page-error {
  display: flex;
  gap: 12px;
  padding: 16px;
  background: rgba(232, 146, 90, 0.1);
  border: 1px solid rgba(232, 146, 90, 0.3);
  border-radius: 12px;
}

.yc-progress-page-error-icon {
  color: #E8925A;
  flex-shrink: 0;
}

.yc-progress-page-error-content {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.yc-progress-page-error-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--yc-text-primary);
}

.yc-progress-page-error-message {
  font-size: 13px;
  color: var(--yc-text-tertiary);
  line-height: 1.5;
}

.yc-progress-page-result {
  margin-bottom: 20px;
}

.yc-progress-page-result-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--yc-text-primary);
  margin-bottom: 12px;
}

.yc-video-loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 40px 0;
  color: var(--yc-text-tertiary);
}

.yc-progress-page-result-video {
  width: 100%;
  border-radius: 12px;
  background: #000;
  opacity: 0;
  transition: opacity 500ms cubic-bezier(0.4, 0, 0.2, 1);
}

.yc-progress-page-result-video.yc-video-loaded {
  opacity: 1;
}

.yc-progress-page-feedback {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 16px;
  padding: 12px 16px;
  background: var(--yc-card);
  border: 1px solid var(--yc-border);
  border-radius: 12px;
}

.yc-progress-page-feedback-label {
  font-size: 13px;
  color: var(--yc-text-secondary);
  flex: 1;
}

.yc-progress-feedback-btn {
  width: 40px;
  height: 40px;
  min-height: 40px !important;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: var(--yc-surface);
  color: var(--yc-text-tertiary);
  cursor: pointer;
  transition: all 260ms cubic-bezier(0.4, 0, 0.2, 1);
  flex-shrink: 0;
}

.yc-progress-feedback-btn--active {
  background: #7A9B7A !important;
  color: #FFFFFF !important;
}

/* 点踩弹窗 */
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
  max-height: 70vh;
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
  font-size: 18px;
  font-weight: 600;
  color: var(--yc-text-primary);
  padding: 0 20px 12px;
  flex-shrink: 0;
}

.yc-sheet-content {
  flex: 1;
  overflow-y: auto;
  padding: 0 20px 20px;
}

.yc-config-form { display: flex; flex-direction: column; gap: 16px; }
.yc-config-field { display: flex; flex-direction: column; gap: 8px; }
.yc-config-field label { font-size: 13px; font-weight: 500; color: var(--yc-text-secondary); }
.yc-config-field textarea {
  padding: 12px;
  border-radius: 12px;
  background: var(--yc-input-bg);
  border: 1px solid var(--yc-border);
  color: var(--yc-text-primary);
  font-size: 14px;
  font-family: inherit;
  min-height: 80px;
  outline: none;
  width: 100%;
  resize: vertical;
}

.yc-config-save {
  padding: 12px;
  border-radius: 999px;
  background: var(--yc-brand);
  color: #FFFFFF;
  font-weight: 600;
  min-height: 48px;
}
.yc-progress-page-download {
  display: flex;
  justify-content: center;
  gap: 12px;
  margin: 12px 0;
}
.yc-progress-download-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 10px 24px;
  border-radius: 999px;
  background: var(--yc-brand);
  color: #FFFFFF;
  font-size: 14px;
  font-weight: 500;
  text-decoration: none;
  min-height: 44px;
  min-width: 140px;
  cursor: pointer;
  border: none;
}

.yc-progress-delete-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 10px 24px;
  border-radius: 999px;
  background: rgba(232, 146, 90, 0.12);
  color: #E8925A;
  font-size: 14px;
  font-weight: 500;
  min-height: 44px;
  min-width: 140px;
  cursor: pointer;
  border: none;
}

/* 分镜列表 */
.yc-scene-list {
  margin-top: 16px;
  padding: 12px;
  background: var(--yc-surface);
  border-radius: 12px;
}
.yc-scene-list-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--yc-text);
  margin: 0 0 12px 0;
}
.yc-scene-list-grid {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.yc-scene-item {
  display: flex;
  gap: 10px;
  padding: 8px;
  background: var(--yc-bg);
  border-radius: 10px;
}
.yc-scene-item-thumb {
  position: relative;
  width: 72px;
  height: 48px;
  border-radius: 6px;
  overflow: hidden;
  flex-shrink: 0;
  background: var(--yc-surface);
}
.yc-scene-thumb-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.yc-scene-thumb-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--yc-text-tertiary);
}
.yc-scene-item-num {
  position: absolute;
  top: 2px;
  left: 4px;
  font-size: 10px;
  font-weight: 600;
  color: #fff;
  text-shadow: 0 1px 2px rgba(0,0,0,0.5);
}
.yc-scene-item-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.yc-scene-item-prompt {
  font-size: 12px;
  color: var(--yc-text-secondary);
  margin: 0;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.yc-scene-regen-btn {
  align-self: flex-start;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  font-size: 11px;
  color: var(--yc-accent);
  background: rgba(232, 146, 90, 0.1);
  border: none;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s;
}
.yc-scene-regen-btn:hover {
  background: rgba(232, 146, 90, 0.2);
}
.yc-scene-regen-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.yc-video-switch-actions { flex-wrap: wrap; }

.yc-scene-item-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 6px;
}
.yc-scene-modal {
  max-height: 82vh;
  overflow-y: auto;
}
.yc-scene-modal-hint {
  font-size: 12px;
  color: #6b7280;
  line-height: 1.5;
  margin: 4px 0 8px;
}
.yc-scene-version-card {
  border: 1px solid rgba(0, 0, 0, 0.08);
  border-radius: 10px;
  padding: 10px 12px;
  margin-bottom: 10px;
  background: rgba(255, 255, 255, 0.6);
}
.yc-scene-version-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
  font-size: 13px;
}
.yc-scene-version-reason {
  font-size: 11px;
  color: #6b7280;
}
.yc-scene-version-current {
  border-color: rgba(52, 120, 70, 0.35);
  background: rgba(235, 248, 238, 0.75);
}
.yc-scene-version-prompt {
  font-size: 13px;
  line-height: 1.5;
  white-space: pre-wrap;
  margin: 0 0 6px;
}
.yc-scene-version-sub {
  font-size: 12px;
  color: #6b7280;
  line-height: 1.45;
  margin: 0 0 8px;
}
.yc-scene-modal-close {
  width: 100%;
  padding: 10px;
  border-radius: 10px;
  border: 1px solid rgba(0, 0, 0, 0.12);
  background: transparent;
  font-size: 14px;
  cursor: pointer;
}

</style>
