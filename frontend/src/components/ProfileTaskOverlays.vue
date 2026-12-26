<script setup lang="ts">
import { taskMediaUrl } from '@/api'
import { getFriendlyTaskName, getTaskTypeLabel, getStatusLabel } from '@/utils/taskNames'

interface ProfileTask {
  task_id: string
  task_type?: string
  mode?: string
  status?: string
  media_token?: string
}

defineProps<{
  showVideoManager: boolean
  showTaskList: boolean
  completedVideos: ProfileTask[]
  filteredVideos: ProfileTask[]
  allTasks: ProfileTask[]
  filters: { label: string; value: string }[]
  activeFilter: string
}>()

const emit = defineEmits<{
  (e: 'close-video'): void
  (e: 'close-tasks'): void
  (e: 'update:active-filter', value: string): void
  (e: 'go-create'): void
  (e: 'preview', task: ProfileTask): void
  (e: 'copy', task: ProfileTask): void
  (e: 'delete', task: ProfileTask): void
  (e: 'open-detail', taskId: string): void
}>()

function hideBrokenImage(e: Event) {
  const el = e.target as HTMLImageElement | null
  if (el) el.style.display = 'none'
}

function mediaUrl(task: ProfileTask): string {
  return taskMediaUrl(task?.task_id || '', task?.task_type, task?.media_token)
}
</script>

<template>
    <!-- 我的作品弹窗 -->
    <Transition name="yc-fade">
      <div v-if="showVideoManager" class="yc-video-manager-overlay">
        <div class="yc-video-manager">
          <div class="yc-video-manager-header">
            <button type="button" class="yc-video-manager-back" aria-label="返回" @click="emit('close-video')">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="15 18 9 12 15 6"/>
              </svg>
            </button>
            <h3 class="yc-video-manager-title">我的作品</h3>
            <span class="yc-video-manager-count">{{ completedVideos.length }} 个</span>
          </div>

          <div class="yc-video-filter">
            <button
              v-for="filter in filters"
              :key="filter.value"
              type="button"
              class="yc-video-filter-btn"
              :class="{ 'yc-video-filter-btn--active': activeFilter === filter.value }"
              @click="emit('update:active-filter', filter.value)"
            >
              {{ filter.label }}
            </button>
          </div>

          <div class="yc-video-manager-content">
            <div v-if="filteredVideos.length === 0" class="yc-video-manager-empty">
              <p>暂无作品</p>
              <button type="button" class="yc-video-manager-empty-btn" @click="emit('go-create')">去创作</button>
            </div>
            <div v-else class="yc-video-manager-grid">
              <div v-for="task in filteredVideos" :key="task.task_id" class="yc-video-manager-card">
                <div class="yc-video-manager-preview" @click="emit('preview', task)">
                  <video v-if="task.task_type !== 'image'" :src="mediaUrl(task)" class="yc-video-manager-thumb" preload="metadata" muted></video>
                  <img v-else :src="mediaUrl(task)" class="yc-video-manager-thumb" alt="生成图片" loading="lazy"  @error="hideBrokenImage" />
                </div>
                <div class="yc-video-manager-info">
                  <span class="yc-video-manager-name">{{ getFriendlyTaskName(task) }}</span>
                  <span class="yc-video-manager-meta">{{ getTaskTypeLabel(task.task_type, task.mode) }}</span>
                </div>
                <div class="yc-video-manager-actions">
                  <a :href="mediaUrl(task)" download class="yc-video-manager-btn yc-video-manager-btn--solid">下载</a>
                  <button type="button" class="yc-video-manager-btn yc-video-manager-btn--green" @click="emit('copy', task)">复制</button>
                  <button type="button" class="yc-video-manager-btn yc-video-manager-btn--orange" @click="emit('delete', task)">删除</button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 全部任务弹窗 -->
    <Transition name="yc-fade">
      <div v-if="showTaskList" class="yc-video-manager-overlay">
        <div class="yc-video-manager">
          <div class="yc-video-manager-header">
            <button type="button" class="yc-video-manager-back" aria-label="返回" @click="emit('close-tasks')">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="15 18 9 12 15 6"/>
              </svg>
            </button>
            <h3 class="yc-video-manager-title">全部任务</h3>
            <span class="yc-video-manager-count">{{ allTasks.length }} 个</span>
          </div>

          <div class="yc-video-manager-content">
            <div v-if="allTasks.length === 0" class="yc-video-manager-empty">
              <p>暂无任务</p>
              <button type="button" class="yc-video-manager-empty-btn" @click="emit('go-create')">去创作</button>
            </div>
            <div v-else class="yc-task-list">
              <div v-for="task in allTasks" :key="task.task_id" class="yc-task-list-item" @click="emit('open-detail', task.task_id)">
                <div class="yc-task-list-info">
                  <span class="yc-task-list-name">{{ getFriendlyTaskName(task) }}</span>
                  <span class="yc-task-list-meta">{{ getTaskTypeLabel(task.task_type, task.mode) }}</span>
                </div>
                <span class="yc-task-list-status" :class="`yc-task-list-status--${task.status}`">{{ getStatusLabel(task.status) }}</span>
                <button type="button" class="yc-task-list-delete" @click.stop="emit('delete', task)">删除</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Transition>
</template>

<style scoped>
/* 弹窗 */
.yc-video-manager-overlay {
  position: fixed;
  inset: 0;
  background: var(--yc-bg);
  z-index: 300;
  display: flex;
  flex-direction: column;
}

.yc-video-manager {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.yc-video-manager-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--yc-border);
  flex-shrink: 0;
}

.yc-video-manager-back {
  width: 44px;
  height: 44px;
  min-height: 0;
  padding: 0;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  color: var(--yc-text-tertiary);
}

.yc-video-manager-title { flex: 1; font-size: 18px; font-weight: 600; color: var(--yc-text-primary); }
.yc-video-manager-count { font-size: 13px; color: var(--yc-text-tertiary); }

.yc-video-filter {
  display: flex;
  gap: 8px;
  padding: 12px 16px;
  flex-shrink: 0;
  border-bottom: 1px solid var(--yc-border);
}

.yc-video-filter-btn {
  padding: 6px 16px;
  border-radius: 20px;
  background: var(--yc-surface);
  border: 1px solid var(--yc-border);
  color: var(--yc-text-tertiary);
  font-size: 13px;
  cursor: pointer;
  min-height: 44px;
}

.yc-video-filter-btn--active {
  background: var(--yc-brand);
  color: #FFFFFF;
  border-color: var(--yc-brand);
}

.yc-video-manager-content { flex: 1; overflow-y: auto; padding: 16px; }

.yc-video-manager-empty {
  text-align: center;
  color: var(--yc-text-tertiary);
  padding: 40px 0;
  font-size: 14px;
}

.yc-video-manager-empty-btn {
  margin-top: 16px;
  padding: 10px 24px;
  border-radius: 999px;
  background: var(--yc-brand);
  color: #FFFFFF;
  font-size: 14px;
  cursor: pointer;
  min-height: 44px;
}

.yc-video-manager-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
}

.yc-video-manager-card {
  background: var(--yc-card);
  border: 1px solid var(--yc-border);
  border-radius: 12px;
  overflow: hidden;
}

.yc-video-manager-preview {
  position: relative;
  aspect-ratio: 16 / 9;
  background: #000;
  cursor: pointer;
}

.yc-video-manager-thumb {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.yc-video-manager-info {
  padding: 8px 12px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.yc-video-manager-name {
  font-size: 13px;
  font-weight: 500;
  color: var(--yc-text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.yc-video-manager-meta { font-size: 11px; color: var(--yc-text-tertiary); }

.yc-video-manager-actions {
  display: flex;
  gap: 8px;
  padding: 0 12px 12px;
  flex-wrap: wrap;
}

.yc-video-manager-btn {
  padding: 6px 14px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
  text-decoration: none;
  min-height: 36px;
  display: inline-flex;
  align-items: center;
  cursor: pointer;
}

.yc-video-manager-btn--solid {
  background: var(--yc-brand);
  color: #FFFFFF;
}

.yc-video-manager-btn--green {
  background: rgba(122, 155, 122, 0.12);
  color: var(--yc-brand);
}

.yc-video-manager-btn--orange {
  background: rgba(232, 146, 90, 0.12);
  color: #E8925A;
}

/* 任务列表 */
.yc-task-list { display: flex; flex-direction: column; gap: 8px; }

.yc-task-list-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  background: var(--yc-card);
  border: 1px solid var(--yc-border);
  border-radius: 12px;
  cursor: pointer;
}

.yc-task-list-info { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }

.yc-task-list-name {
  font-size: 14px;
  font-weight: 500;
  color: var(--yc-text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.yc-task-list-meta { font-size: 12px; color: var(--yc-text-tertiary); }

.yc-task-list-status {
  font-size: 12px;
  font-weight: 500;
  padding: 4px 12px;
  border-radius: 999px;
  flex-shrink: 0;
}

.yc-task-list-delete {
  padding: 6px 14px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
  background: rgba(232, 146, 90, 0.12);
  color: #E8925A;
  min-height: 36px;
  flex-shrink: 0;
  cursor: pointer;
}

.yc-task-list-status--completed { background: rgba(122, 155, 122, 0.15); color: var(--yc-brand); }
.yc-task-list-status--running { background: rgba(122, 155, 122, 0.15); color: var(--yc-brand); }
.yc-task-list-status--queued { background: rgba(232, 146, 90, 0.12); color: #E8925A; }
.yc-task-list-status--failed { background: rgba(232, 146, 90, 0.12); color: #E8925A; }
.yc-task-list-status--pending { background: rgba(232, 146, 90, 0.12); color: #E8925A; }
</style>
