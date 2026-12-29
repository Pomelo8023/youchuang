import { ref } from 'vue'
import { appState } from '@/store'
import * as api from '@/api'
import { getApiToken, API_ORIGIN } from '@/api'
import { t } from '@/i18n'
import { useToast } from './useToast'
import { useGa } from './useGa'
import { useArtifacts } from './useArtifacts'
import { useNavigation } from './useNavigation'
import type { TaskListItem, TaskState } from '@/types'

const { showToast } = useToast()
const { trackEvent } = useGa()
const { loadArtifacts } = useArtifacts()
const { goProgress } = useNavigation()

const tasks = ref<TaskListItem[]>([])
const loading = ref(false)
let taskListTimer: ReturnType<typeof setInterval> | null = null
let wsConnection: WebSocket | null = null
let wsPingTimer: ReturnType<typeof setInterval> | null = null
let wsReconnectTimer: ReturnType<typeof setTimeout> | null = null
let wsBackoff = 5000
let taskListActive = false
let visibilityBound = false
const LIST_POLL_FAST = 3000
const LIST_POLL_SLOW = 15000

function currentPollMs() {
  return wsConnection && wsConnection.readyState === WebSocket.OPEN ? LIST_POLL_SLOW : LIST_POLL_FAST
}

function setTaskListInterval(ms: number) {
  if (taskListTimer) clearInterval(taskListTimer)
  taskListTimer = setInterval(() => {
    if (!document.hidden) void loadTaskList()
  }, ms)
}

function getWsUrl(): string {
  // 优先使用 API_ORIGIN（APK 远程源），否则用当前页面 origin（Vite 开发时由 /ws 代理转发到 8765）
  const base = (API_ORIGIN || location.origin || '').replace(/\/$/, '')
  const token = getApiToken()
  const qs = token ? '?yc_token=' + encodeURIComponent(token) : ''
  return base.replace(/^http/i, 'ws') + '/ws/tasks' + qs
}

function clearWsTimers() {
  if (wsPingTimer) { clearInterval(wsPingTimer); wsPingTimer = null }
  if (wsReconnectTimer) { clearTimeout(wsReconnectTimer); wsReconnectTimer = null }
}

function scheduleWsReconnect() {
  if (!taskListActive || wsReconnectTimer) return
  wsReconnectTimer = setTimeout(() => {
    wsReconnectTimer = null
    if (taskListActive) connectWebSocket()
  }, wsBackoff)
  wsBackoff = Math.min(wsBackoff * 2, 60000)
}

function connectWebSocket() {
  if (!taskListActive) return
  if (wsConnection && (wsConnection.readyState === WebSocket.OPEN || wsConnection.readyState === WebSocket.CONNECTING)) return
  try {
    const ws = new WebSocket(getWsUrl())
    wsConnection = ws
    ws.onmessage = (event) => {
      if (event.data === 'pong') return
      try {
        const data = JSON.parse(event.data)
        if (data.type === 'task_updated') loadTaskList()
      } catch {
        /* ignore */
      }
    }
    ws.onopen = () => {
      if (wsConnection !== ws) return
      wsBackoff = 5000
      if (wsPingTimer) clearInterval(wsPingTimer)
      wsPingTimer = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          try { ws.send('ping') } catch { /* ignore */ }
        }
      }, 25000)
      if (!document.hidden) setTaskListInterval(LIST_POLL_SLOW)
    }
    ws.onclose = () => {
      if (wsConnection !== ws) return
      wsConnection = null
      if (wsPingTimer) { clearInterval(wsPingTimer); wsPingTimer = null }
      if (taskListActive && !document.hidden) setTaskListInterval(LIST_POLL_FAST)
      scheduleWsReconnect()
    }
    ws.onerror = () => {
      try { ws.close() } catch { /* ignore */ }
    }
  } catch {
    wsConnection = null
    scheduleWsReconnect()
  }
}

async function loadTaskList() {
  loading.value = true
  try {
    const d = await api.getTasks()
    tasks.value = d.tasks || []
  } catch (e) {
    console.error('loadTaskList error:', e)
  } finally {
    loading.value = false
  }
}

function bindVisibilityListener() {
  if (visibilityBound || typeof document === 'undefined') return
  visibilityBound = true
  document.addEventListener('visibilitychange', () => {
    if (!taskListActive) return
    if (document.hidden) {
      if (taskListTimer) { clearInterval(taskListTimer); taskListTimer = null }
    } else {
      void loadTaskList()
      setTaskListInterval(currentPollMs())
      if (!wsConnection || wsConnection.readyState !== WebSocket.OPEN) connectWebSocket()
    }
  })
}

function startTaskListTimer() {
  taskListActive = true
  bindVisibilityListener()
  if (!taskListTimer && !document.hidden) setTaskListInterval(currentPollMs())
  connectWebSocket()
}

function stopTaskListTimer() {
  taskListActive = false
  if (taskListTimer) {
    clearInterval(taskListTimer)
    taskListTimer = null
  }
  clearWsTimers()
  const ws = wsConnection
  wsConnection = null
  if (ws) {
    try { ws.close() } catch { /* ignore */ }
  }
}

async function viewTask(taskId: string) {
  try {
    const state = await api.getTask(taskId)
    appState.currentTaskType = state.task_type || 'creative'
    appState.currentDirName = state.dir_name || taskId
    location.hash = '#/progress/' + encodeURIComponent(taskId)
    window.dispatchEvent(new Event('hashchange'))
    return state
  } catch (e: any) {
    showToast('加载任务失败', 3000)
    return null
  }
}

async function resumeTask(taskId: string) {
  try {
    const d = await api.resumeTask(taskId)
    if (!d.ok) throw new Error(d.detail || '续传失败')
    let taskType = 'creative'
    try {
      const st = await api.getTask(taskId)
      taskType = st.task_type || 'creative'
    } catch {
      /* ignore */
    }
    appState.currentTaskType = taskType
    appState.currentDirName = d.dir_name || taskId
    location.hash = '#/progress/' + encodeURIComponent(taskId)
    window.dispatchEvent(new Event('hashchange'))
    showToast('已恢复执行', 3000)
    return true
  } catch (e: any) {
    showToast('续传失败: ' + e.message, 3000)
    return false
  }
}

async function stopTaskById(taskId: string) {
  try {
    const d = await api.stopTask(taskId)
    if (!d.ok) throw new Error(d.detail || '停止失败')
    trackEvent('task_stopped', { task_type: appState.currentTaskType || '', source: 'list' })
    showToast('已停止', 2000)
    loadTaskList()
    return true
  } catch (e: any) {
    showToast('停止失败: ' + e.message, 3000)
    return false
  }
}

async function deleteTaskById(taskId: string) {
  try {
    const d = await api.deleteTask(taskId)
    if (!d.ok) throw new Error(d.detail || '删除失败')
    trackEvent('task_deleted', { task_type: appState.currentTaskType || '', source: 'list' })
    loadTaskList()
    return true
  } catch (e: any) {
    showToast('删除失败: ' + e.message, 3000)
    return false
  }
}

async function switchMode(taskId: string, mode: 'auto' | 'manual') {
  try {
    const d = await api.switchTaskMode(taskId, mode)
    if (!d.ok) throw new Error(d.detail || '切换失败')
    showToast('模式已切换', 2000)
    loadTaskList()
    if (appState.currentTaskId === taskId) {
      await loadArtifactsFor(taskId)
    }
    return d
  } catch (e: any) {
    showToast('切换失败: ' + e.message, 3000)
    return null
  }
}

async function loadArtifactsFor(taskId: string) {
  try {
    appState.currentArtifactsTaskId = taskId
    loadArtifacts()
  } catch {
    /* ignore */
  }
}

export function useTasks() {
  return {
    tasks,
    loading,
    loadTaskList,
    startTaskListTimer,
    stopTaskListTimer,
    viewTask,
    resumeTask,
    stopTaskById,
    deleteTaskById,
    switchMode,
  }
}