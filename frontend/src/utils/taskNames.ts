// 统一任务名/类型/状态函数（避免多处重复定义）

const TASK_TYPE_LABELS: Record<string, string> = {
  simple: '简单视频',
  creative: '创意长视频',
  manuscript: '文稿视频',
  poetry: '诗词视频',
  anchor: '数字人',
  image: '图片生成',
}

const TASK_STATUS_LABELS: Record<string, string> = {
  queued: '排队中',
  retrying: '重试中',
  running: '进行中',
  completed: '已完成',
  failed: '失败',
  pending: '等待操作',
}

const TASK_NAME_PREFIXES = ['image_', 'simple_', 'video_', 'anchor_', 'poetry_', 'manuscript_', 'creative_', ]

export function getTaskTypeLabel(type?: string, mode?: string): string {
  if (type === 'simple' && mode) {
    const m = String(mode).toLowerCase()
    if (m === 'reference' || m === 'i2v' || m === 'ti2vid') return '图生视频'
    if (m === 'keyframe' || m === 'keyframes') return '关键帧动画'
  }
  return TASK_TYPE_LABELS[type || ''] || type || '未知'
}

export function getStatusLabel(status?: string): string {
  return TASK_STATUS_LABELS[status || ''] || status || '未知'
}

export function getFriendlyTaskName(task: any): string {
  const name = task?.creative_name || ''
  if (!name) return getTaskTypeLabel(task?.task_type) + '作品'

  for (const p of TASK_NAME_PREFIXES) {
    if (name.startsWith(p)) {
      return getTaskTypeLabel(task?.task_type) + '作品'
    }
  }

  if (name.includes(',')) {
    return name.split(',')[0].trim() || getTaskTypeLabel(task?.task_type) + '作品'
  }

  return name
}