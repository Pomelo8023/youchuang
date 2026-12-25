<template>
  <div class="yc-comment-board">
    <h4 class="yc-comment-board-title">
      创作留言板
      <span class="yc-comment-board-count">{{ comments.length }} 条</span>
    </h4>

    <!-- 昵称输入 -->
    <div class="yc-comment-board-nickname" v-if="!nickname">
      <input
        v-model="nicknameInput"
        type="text"
        class="yc-comment-board-input"
        placeholder="给自己起个昵称..."
        maxlength="20"
        @keydown.enter.prevent="saveNickname"
      />
      <button type="button" class="yc-comment-board-send yc-comment-board-send--active" @click="saveNickname">
        确认
      </button>
    </div>

    <!-- 输入框 -->
    <div class="yc-comment-board-input-wrapper">
      <input
        v-model="newComment"
        type="text"
        class="yc-comment-board-input"
        :placeholder="replyToNickname ? `回复 @${replyToNickname}：` : '说点什么...（等待时聊聊天）'"
        maxlength="500"
        @keydown.enter.prevent="submitComment"
      />
      <button
        type="button"
        class="yc-comment-board-send"
        :class="{ 'yc-comment-board-send--active': newComment.trim().length > 0 }"
        @click="submitComment"
      >
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <line x1="12" y1="19" x2="12" y2="5"/>
          <polyline points="5 12 12 5 19 12"/>
        </svg>
      </button>
    </div>

    <!-- 留言列表（楼中楼） -->
    <div v-if="mainComments.length === 0" class="yc-comment-board-empty">
      还没有留言，来说第一句吧～
    </div>
    <div v-else class="yc-comment-board-list">
      <div v-for="comment in mainComments" :key="comment.id" class="yc-comment-board-card">
        <!-- 主评论 -->
        <div class="yc-comment-board-card-main">
          <div class="yc-comment-board-item-header">
            <span class="yc-comment-board-item-nickname">{{ comment.nickname || '匿名' }}</span>
            <span class="yc-comment-board-item-time">{{ formatTime(comment.created_at) }}</span>
          </div>
          <p class="yc-comment-board-item-content">{{ comment.content }}</p>
          <div class="yc-comment-board-item-actions">
            <button type="button" class="yc-comment-board-reply-btn" @click="setReplyTo(comment)">
              回复
            </button>
            <button
              v-if="comment.device_id === getDeviceId()"
              type="button"
              class="yc-comment-board-delete-btn"
              @click="deleteCommentById(comment.id)"
            >
              删除
            </button>
          </div>
        </div>

        <!-- 回复列表（楼中楼，用 ID 匹配） -->
        <div v-if="getReplies(comment.id).length > 0" class="yc-comment-board-replies">
          <div v-for="reply in getReplies(comment.id)" :key="reply.id" class="yc-comment-board-reply-item">
            <div class="yc-comment-board-item-header">
              <span class="yc-comment-board-item-nickname">{{ reply.nickname || '匿名' }}</span>
              <span class="yc-comment-board-item-time">{{ formatTime(reply.created_at) }}</span>
            </div>
            <p class="yc-comment-board-item-content">{{ reply.content }}</p>
            <div class="yc-comment-board-item-actions">
              <button type="button" class="yc-comment-board-reply-btn" @click="setReplyTo(comment)">
                回复
              </button>
              <button
                v-if="reply.device_id === getDeviceId()"
                type="button"
                class="yc-comment-board-delete-btn"
                @click="deleteCommentById(reply.id)"
              >
                删除
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import * as api from '@/api'
import { useToast } from '@/composables/useToast'

const { showToast } = useToast()

const comments = ref<any[]>([])
const newComment = ref('')
const nickname = ref('')
const nicknameInput = ref('')
const replyTo = ref('')
const replyToNickname = ref('')
const commentInput = ref<HTMLTextAreaElement>()
let pollTimer: ReturnType<typeof setInterval> | null = null

const mainComments = computed(() => comments.value.filter(c => !c.reply_to))
const allReplies = computed(() => comments.value.filter(c => c.reply_to))

function getReplies(commentId: string): any[] {
  return allReplies.value.filter(r => r.reply_to === commentId)
}

function getDeviceId(): string {
  let id = localStorage.getItem('yc_device_id')
  if (!id) {
    id = 'dev_' + Math.random().toString(36).substring(2, 15) + Date.now().toString(36)
    localStorage.setItem('yc_device_id', id)
  }
  return id
}

function loadNickname() {
  nickname.value = localStorage.getItem('yc_nickname') || ''
}

function saveNickname() {
  const name = nicknameInput.value.trim()
  if (!name) return
  nickname.value = name
  localStorage.setItem('yc_nickname', name)
  showToast('昵称已保存', 1500)
}

function setReplyTo(comment: any) {
  replyTo.value = comment.id
  replyToNickname.value = comment.nickname || '匿名'
  newComment.value = ''
  commentInput.value?.focus()
}

async function deleteCommentById(commentId: string) {
  try {
    const deviceId = getDeviceId()
    const res = await api.deleteComment(commentId, deviceId)
    if (res.ok) {
      showToast('已删除', 1500)
      await loadComments()
    } else {
      showToast(res.detail || '删除失败', 2000)
    }
  } catch {
    showToast('删除失败', 2000)
  }
}

function formatTime(iso: string): string {
  if (!iso) return ''
  try {
    const d = new Date(iso)
    const now = new Date()
    const diffMs = now.getTime() - d.getTime()
    const diffMin = Math.floor(diffMs / 60000)
    if (diffMin < 1) return '刚刚'
    if (diffMin < 60) return diffMin + ' 分钟前'
    const diffHour = Math.floor(diffMin / 60)
    if (diffHour < 24) return diffHour + ' 小时前'
    return d.toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit' })
  } catch {
    return ''
  }
}

async function loadComments() {
  try {
    const data = await api.getComments(100)
    if (data.ok) {
      comments.value = data.comments || []
    }
  } catch {
    // 静默失败
  }
}

async function submitComment() {
  const content = newComment.value.trim()
  if (!content) return

  try {
    const deviceId = getDeviceId()
    const res = await api.postComment(content, deviceId, nickname.value, replyTo.value)
    if (res.ok) {
      newComment.value = ''
      replyTo.value = ''
      replyToNickname.value = ''
      await loadComments()
      showToast('留言成功', 1500)
    }
  } catch (e: any) {
    const msg = String(e?.message || '')
    if (msg.includes('429')) {
      showToast('发言太快了，休息一下～', 2000)
    } else {
      showToast('留言失败，请重试', 1500)
    }
  }
}

onMounted(() => {
  loadNickname()
  loadComments()
  pollTimer = setInterval(loadComments, 10000)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})
</script>

<style scoped>
.yc-comment-board {
  margin-top: 20px;
  padding: 16px;
  background: var(--yc-card);
  border: 1px solid var(--yc-border);
  border-radius: 12px;
}

.yc-comment-board-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--yc-text-primary);
  margin-bottom: 12px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.yc-comment-board-count {
  font-size: 12px;
  color: var(--yc-text-tertiary);
  font-weight: 400;
}

.yc-comment-board-nickname {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.yc-comment-board-input-wrapper {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.yc-comment-board-input {
  flex: 1;
  padding: 10px 14px;
  border-radius: 20px;
  background: var(--yc-input-bg);
  border: 1px solid var(--yc-border);
  color: var(--yc-text-primary);
  font-size: 13px;
  font-family: inherit;
  min-height: 40px;
  outline: none;
}

.yc-comment-board-input:focus {
  border-color: var(--yc-brand);
}

.yc-comment-board-send {
  padding: 8px 16px;
  border-radius: 999px;
  background: rgba(122, 155, 122, 0.12);
  color: var(--yc-brand);
  font-size: 13px;
  min-height: 40px;
  flex-shrink: 0;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
}

.yc-comment-board-send--active {
  background: var(--yc-brand);
  color: #FFFFFF;
}

.yc-comment-board-empty {
  text-align: center;
  color: var(--yc-text-tertiary);
  font-size: 13px;
  padding: 16px 0;
}

.yc-comment-board-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 400px;
  overflow-y: auto;
}

.yc-comment-board-card {
  background: var(--yc-surface);
  border-radius: 10px;
  padding: 10px 12px;
}

.yc-comment-board-card-main {
  /* 主评论 */
}

.yc-comment-board-replies {
  margin-top: 8px;
  padding-left: 16px;
  border-left: 2px solid var(--yc-brand);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.yc-comment-board-reply-item {
  background: var(--yc-input-bg);
  border-radius: 8px;
  padding: 8px 10px;
}

.yc-comment-board-item-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 4px;
}

.yc-comment-board-item-nickname {
  font-size: 12px;
  color: var(--yc-brand);
  font-weight: 500;
}

.yc-comment-board-item-time {
  font-size: 11px;
  color: var(--yc-text-tertiary);
}

.yc-comment-board-item-content {
  font-size: 13px;
  color: var(--yc-text-primary);
  line-height: 1.5;
  word-break: break-word;
}

.yc-comment-board-item-actions {
  display: flex;
  gap: 8px;
  margin-top: 6px;
}

.yc-comment-board-reply-btn {
  font-size: 11px;
  color: var(--yc-brand);
  background: rgba(122, 155, 122, 0.12);
  padding: 2px 10px;
  border-radius: 999px;
  min-height: 24px;
  cursor: pointer;
}

.yc-comment-board-delete-btn {
  font-size: 11px;
  color: #E8925A;
  background: rgba(232, 146, 90, 0.12);
  padding: 2px 10px;
  border-radius: 999px;
  cursor: pointer;
  min-height: 24px;
}
</style>