// 统一 API 封装：与后端端点一一对应

// APK版本使用远程后端，网站版本使用相对路径
export const isAPK = typeof window !== 'undefined' && (window.location.protocol === 'file:' || window.location.hostname === 'localhost' && window.location.port === '')
// APK 默认连接本机后端；真机部署请在控制台执行 localStorage.setItem('yc_api_origin', 'https://你的服务器域名') 后刷新
const DEFAULT_LOCAL_ORIGIN = 'http://127.0.0.1:8765'
const APK_ORIGIN = typeof localStorage !== 'undefined' ? (localStorage.getItem('yc_api_origin') || DEFAULT_LOCAL_ORIGIN) : DEFAULT_LOCAL_ORIGIN
export const API_BASE = isAPK ? APK_ORIGIN + '/api' : '/api'
export const API_ORIGIN = isAPK ? APK_ORIGIN : ''

let cachedApiToken = ''
/** APK 每次启动由原生层生成随机本机令牌；桌面/网站环境为空。 */
export function getApiToken(): string {
  if (cachedApiToken) return cachedApiToken
  try {
    const native = (window as any).YouChuangNative
    cachedApiToken = String(native?.getApiToken?.() || '')
  } catch { cachedApiToken = '' }
  return cachedApiToken
}

function withApiToken(url: string): string {
  const token = getApiToken()
  if (!token) return url
  return url + (url.includes('?') ? '&' : '?') + 'yc_token=' + encodeURIComponent(token)
}

// 统一将相对路径拼后台域名：APK 内页面以 http://localhost 打开，相对路径会指向手机本地，必须补上向外地址
export function resolveApiUrl(path: string): string {
  if (!path) return ''
  if (/^(https?:|data:)/.test(path)) return path
  const url = (isAPK ? APK_ORIGIN : '') + path
  return isAPK ? withApiToken(url) : url
}

// 媒体标签（<img>/<video>/<a download>）无法携带 Authorization 请求头；
// 后端在任务列表/详情/画廊 JSON 中下发短时只读凭据 media_token，这里统一拼成 ?mt= 查询参数。
export function withMediaToken(path: string, mediaToken?: string): string {
  const url = resolveApiUrl(path)
  if (!url || !mediaToken) return url
  return url + (url.includes('?') ? '&' : '?') + 'mt=' + encodeURIComponent(mediaToken)
}

// 任务的成片/图片媒体地址（自动附带短时签名）
export function taskMediaUrl(taskId: string, taskType?: string, mediaToken?: string): string {
  if (!taskId) return ''
  const path = taskType === 'image' ? `/api/image/${encodeURIComponent(taskId)}` : `/api/video/${encodeURIComponent(taskId)}`
  return withMediaToken(path, mediaToken)
}

function getErrorMessage(e: any): string {
  const msg = String(e?.message || e?.detail || e || '')
  const low = msg.toLowerCase()
  if (msg.includes('429') || /\brate[ -]?limit\b|\btoo many requests\b/.test(low)) return '使用人数较多，请稍等 1-2 分钟再试'
  if (low.includes('retries') || low.includes('max retries')) return '生成超时，请稍后重试'
  if (low.includes('api key') || low.includes('api_key') || msg.includes('401') || msg.includes('鉴权')) return 'API Key 无效，请到「我的 → 密钥管理」检查'
  if (low.includes('network') || low.includes('timeout') || low.includes('timed out')) return '网络不稳定，请检查网络后重试'
  if (msg.includes('额度') || msg.includes('quota')) return '额度已用完，请更换 Key 或稍后再试'
  if (msg.includes('被拒绝') || msg.includes('rejected')) return '内容被拒绝，请换个说法试试'
  if (msg.includes('排队') || msg.includes('queued')) return '排队中，请耐心等待'
  return '生成失败，请稍后重试'
}
 
function getLocalConfig() {
  return {
    chatKey: localStorage.getItem('yc_chat_key') || '',
    chatModel: localStorage.getItem('yc_chat_model') || 'agnes-3.0-flash',
    chatUrl: localStorage.getItem('yc_chat_url') || 'https://apihub.agnes-ai.cn/v1',
    imageKey: localStorage.getItem('yc_image_key') || '',
    imageModel: localStorage.getItem('yc_image_model') || 'agnes-image-2.5-flash',
    imageUrl: localStorage.getItem('yc_image_url') || 'https://apihub.agnes-ai.cn/v1',
    videoKey: localStorage.getItem('yc_video_key') || '',
    videoModel: localStorage.getItem('yc_video_model') || 'agnes-video-2.5-flash',
    videoUrl: localStorage.getItem('yc_video_url') || 'https://apihub.agnes-ai.cn/v1',
  }
}

function getHeaders(type: 'chat' | 'image' | 'video' = 'chat'): Record<string, string> {
  const config = getLocalConfig()
  const headers: Record<string, string> = {}
  // 后端只读取 x-chat-model；不再把本地 Key 和 Base URL 放在请求头里泄露给上游代理/日志
  if (type === 'chat') headers['x-chat-model'] = config.chatModel

  const token = localStorage.getItem('yc_token')
  if (token) headers['Authorization'] = 'Bearer ' + token
  const deviceId = localStorage.getItem('yc_device_id')
  if (deviceId) headers['x-device-id'] = deviceId
  return headers
}

const ADMIN_TOKEN_KEY = 'yc_admin_token'

export function getAdminToken(): string {
  try { return sessionStorage.getItem(ADMIN_TOKEN_KEY) || '' } catch { return '' }
}
export function setAdminToken(token: string) {
  try {
    if (token) sessionStorage.setItem(ADMIN_TOKEN_KEY, token)
    else sessionStorage.removeItem(ADMIN_TOKEN_KEY)
  } catch { /* 隐私模式禁用 sessionStorage 时忽略 */ }
}
export function clearAdminToken() { setAdminToken('') }

function isInternalApiUrl(rawUrl: string): boolean {
  if (/^https?:\/\//i.test(rawUrl)) {
    if (isAPK && rawUrl.startsWith(APK_ORIGIN)) return true
    try {
      const u = new URL(rawUrl)
      return typeof window !== 'undefined' && u.host === window.location.host
    } catch { return false }
  }
  return true
}

// ── 管理员令牌失效时自动弹出密码框（由 AdminAuthModal 注册回调），获取后自动重试一次 ──
type AdminAuthPromptFn = () => Promise<boolean>
let adminAuthPromptFn: AdminAuthPromptFn | null = null
export function setAdminAuthPrompt(fn: AdminAuthPromptFn | null) {
  adminAuthPromptFn = fn
}

export function formatApiErrorDetail(detail: any, fallback = '操作失败，请稍后重试'): string {
  if (detail === null || detail === undefined || detail === '') return fallback
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const parts = detail.map((item) => {
      if (typeof item === 'string') return item
      if (item && typeof item === 'object') {
        const loc = Array.isArray(item.loc) ? item.loc.filter((x: any) => x !== 'body').join('.') : ''
        return (loc ? loc + ': ' : '') + String(item.msg || item.message || JSON.stringify(item))
      }
      return String(item)
    }).filter(Boolean)
    return parts.length ? parts.join('；') : fallback
  }
  if (typeof detail === 'object') {
    if (detail.msg) return String(detail.msg)
    if (detail.message) return String(detail.message)
    try { return JSON.stringify(detail) } catch { return fallback }
  }
  return String(detail)
}

// 统一请求入口：自动附带登录态、管理员令牌（仅本系统 API）与设备 ID，FormData 不手设 Content-Type
async function doApiFetch(input: RequestInfo | URL, init: RequestInit, allowAdminRetry: boolean): Promise<Response> {
  const rawUrl = typeof input === 'string' ? input : (input instanceof URL ? input.toString() : input.url)
  const headers = new Headers(init.headers || (input instanceof Request ? input.headers : undefined))
  const url = typeof input === 'string' && rawUrl.startsWith('/api/') && isAPK ? API_ORIGIN + rawUrl : rawUrl
  const internal = isInternalApiUrl(url)

  if (internal) {
    const localToken = getApiToken()
    if (localToken && !headers.has('x-yc-token')) headers.set('x-yc-token', localToken)
    if (!headers.has('Authorization')) {
      const token = localStorage.getItem('yc_token')
      if (token) headers.set('Authorization', 'Bearer ' + token)
    }
    if (!headers.has('x-admin-token')) {
      const adminToken = getAdminToken()
      if (adminToken) headers.set('x-admin-token', adminToken)
    }
    if (!headers.has('x-device-id')) {
      let deviceId = localStorage.getItem('yc_device_id')
      if (!deviceId) {
        deviceId = 'dev_' + Math.random().toString(36).slice(2, 10) + Date.now().toString(36)
        try { localStorage.setItem('yc_device_id', deviceId) } catch { /* ignore */ }
      }
      headers.set('x-device-id', deviceId)
    }
  }
  if (typeof FormData !== 'undefined' && init.body instanceof FormData) {
    headers.delete('Content-Type')
  }
  const resp = await window.fetch(url, { ...init, headers })

  // 仅针对后端明确提示「管理员权限/令牌」的 401/403 做密码续验并重试一次（不影响用户登录等普通 401）
  if (allowAdminRetry && internal && (resp.status === 401 || resp.status === 403) && adminAuthPromptFn) {
    if (!url.includes('/features/admin-login') && !url.includes('/user/')) {
      try {
        const body = await resp.clone().json()
        const detail = String(body?.detail || '')
        if (detail.includes('管理员')) {
          clearAdminToken()
          const ok = await adminAuthPromptFn()
          if (ok && !init.signal?.aborted) {
            return doApiFetch(input, init, false)
          }
        }
      } catch { /* 非 JSON 响应不触发 */ }
    }
  }
  return resp
}

export async function apiFetch(input: RequestInfo | URL, init: RequestInit = {}): Promise<Response> {
  return doApiFetch(input, init, true)
}

function parseJsonSafe(text: string, status: number): any {
  try { return text ? JSON.parse(text) : {} } catch {
    throw new Error(`服务器响应异常（HTTP ${status}）`)
  }
}

async function request<T = any>(url: string, options?: RequestInit): Promise<T> {
  try {
    const r = await apiFetch(url, options)
    const text = await r.text()
    const data = parseJsonSafe(text, r.status)
    if (!r.ok && typeof data === 'object' && data !== null && !data.detail) {
      data.detail = `请求失败（HTTP ${r.status}）`
    }
    return data as T
  } catch (e: any) {
    if (e?.name === 'AbortError') throw e
    throw e instanceof Error ? e : new Error('网络连接失败，请稍后重试')
  }
}

// ── 配置 ──
export function getConfig() {
  return request(API_BASE + '/config')
}
export function saveApiKey(apiKey: string) {
  const form = new FormData()
  form.append('api_key', apiKey)
  return apiFetch(API_BASE + '/config', { method: 'POST', body: form })
}
export function clearApiKey() {
  return apiFetch(API_BASE + '/config', { method: 'DELETE' })
}
export function getConfigKeys() {
  return request(API_BASE + '/config/keys')
}
export function saveConfigKeys(keys: string[], append = false) {
  const form = new FormData()
  form.append('keys_json', JSON.stringify(keys))
  if (append) form.append('append', 'true')
  return apiFetch(API_BASE + '/config/keys', { method: 'POST', body: form }).then((r) => r.json())
}
export function addKeyPoolKey(type: 'chat' | 'image' | 'video' | 'all', key: string) {
  const form = new FormData()
  form.append('type', type)
  form.append('key', key)
  return apiFetch(API_BASE + '/config/key-pool', { method: 'POST', body: form }).then((r) => r.json())
}
export function updateKeyPoolKey(id: string, type: string, key: string) {
  const form = new FormData()
  form.append('id', id)
  form.append('type', type)
  form.append('key', key)
  return apiFetch(API_BASE + '/config/key-pool', { method: 'PATCH', body: form }).then((r) => r.json())
}
export function removeConfigKey(id: string) {
  const form = new FormData()
  form.append('id', id)
  return apiFetch(API_BASE + '/config/keys', { method: 'DELETE', body: form }).then((r) => r.json())
}
export function saveDomain(domain: string) {
  const form = new FormData()
  form.append('domain', domain)
  return apiFetch(API_BASE + '/config/domain', { method: 'POST', body: form })
}
export function saveModels(models: { text?: string; image?: string; video?: string; video_chat?: string }) {
  const form = new FormData()
  if (models.text) form.append('text', models.text)
  if (models.image) form.append('image', models.image)
  if (models.video) form.append('video', models.video)
  if (models.video_chat) form.append('video_chat', models.video_chat)
  return apiFetch(API_BASE + '/config/models', { method: 'POST', body: form })
}
export function setWatermark(enabled: boolean) {
  const form = new FormData()
  form.append('enabled', String(enabled))
  return apiFetch(API_BASE + '/config/watermark', { method: 'POST', body: form })
}
export function testKeyPoolKey(id: string) {
  const form = new FormData()
  form.append('id', id)
  return apiFetch(API_BASE + '/config/key-pool/test', { method: 'POST', body: form }).then((r) => r.json())
}
export function exportKeyBackup(password: string) {
  const form = new FormData()
  form.append('password', password)
  return apiFetch(API_BASE + '/config/backup/export', { method: 'POST', body: form }).then((r) => r.json())
}
export function importKeyBackup(password: string, backup: string) {
  const form = new FormData()
  form.append('password', password)
  form.append('backup', backup)
  return apiFetch(API_BASE + '/config/backup/import', { method: 'POST', body: form }).then((r) => r.json())
}
export function addUserKey(type: 'chat' | 'image' | 'video', key: string) {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/config/user-key', {
    method: 'POST',
    headers,
    body: JSON.stringify({ type, key }),
  }).then((r) => r.json())
}

export function getModelCapabilities(kind: 'video' | 'image' | 'text' = 'video', model = '') {
  const q = new URLSearchParams({ kind })
  if (model) q.set('model', model)
  return request(API_BASE + '/model-capabilities?' + q.toString())
}

// ── 模型 ──
export function getModels(refresh = false) {
  return request(API_BASE + '/models' + (refresh ? '?refresh=1' : ''))
}

// ── 音色 ──
export function getVoices() {
  return request(API_BASE + '/voices')
}

// ── 工作区 ──
export function getWorkspaces() {
  return request(API_BASE + '/workspaces')
}
export function activateWorkspace(path: string) {
  const form = new FormData()
  form.append('path', path)
  return apiFetch(API_BASE + '/workspaces/active', { method: 'POST', body: form })
}
export function addWorkspace(path: string, name: string) {
  const form = new FormData()
  form.append('path', path)
  form.append('name', name)
  return apiFetch(API_BASE + '/workspaces', { method: 'POST', body: form })
}
export function removeWorkspace(path: string) {
  const form = new FormData()
  form.append('path', path)
  return apiFetch(API_BASE + '/workspaces', { method: 'DELETE', body: form })
}
export function pickDirectory() {
  return request(API_BASE + '/workspaces/pick-directory')
}

// ── 任务列表与详情 ──
export function getTasks() {
  const headers = getHeaders('video')
  return apiFetch(API_BASE + '/tasks', { headers }).then((r) => r.json())
}
export function getTask(taskId: string) {
  const headers = getHeaders('video')
  return apiFetch(API_BASE + '/tasks/' + taskId, { headers }).then((r) => r.json())
}
export function resumeTask(taskId: string) {
  return apiFetch(API_BASE + '/tasks/' + taskId + '/resume', { method: 'POST' }).then((r) => r.json())
}
export function stopTask(taskId: string) {
  return apiFetch(API_BASE + '/tasks/' + taskId + '/stop', { method: 'POST' }).then((r) => r.json())
}
export function deleteTask(taskId: string) {
  return apiFetch(API_BASE + '/tasks/' + taskId, { method: 'DELETE' }).then((r) => r.json())
}
export function getSceneVersions(taskId: string, sceneIdx: number) {
  return request(API_BASE + '/tasks/' + taskId + '/scenes/' + sceneIdx + '/versions')
}
export function editScene(taskId: string, sceneIdx: number, payload: {
  prompt?: string
  end_frame_prompt?: string
  dialogue?: string
  narration_text?: string
  regenerate?: boolean
}) {
  return request(API_BASE + '/tasks/' + taskId + '/scenes/' + sceneIdx, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}
export function restoreSceneVersion(taskId: string, sceneIdx: number, versionId: string, rerun = true) {
  return request(API_BASE + '/tasks/' + taskId + '/scenes/' + sceneIdx + '/versions/' + encodeURIComponent(versionId) + '/restore', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ rerun }),
  })
}

// ── 产物 ──
export function getArtifacts(taskId: string) {
  return request(API_BASE + '/tasks/' + taskId + '/artifacts')
}
export function getArtifactFileUrl(taskId: string, artifactId: string) {
  return resolveApiUrl('/api/tasks/' + taskId + '/artifacts/' + encodeURIComponent(artifactId) + '/file')
}
export function getArtifactCascadePreview(taskId: string, artifactId: string) {
  return request(API_BASE + '/tasks/' + taskId + '/artifacts/' + encodeURIComponent(artifactId) + '/cascade-preview')
}
export function deleteArtifact(taskId: string, artifactId: string) {
  return apiFetch(API_BASE + '/tasks/' + taskId + '/artifacts/' + encodeURIComponent(artifactId), { method: 'DELETE' }).then((r) => r.json())
}

// ── 诗词场景提示词 ──
export function getPoetryScenePrompt(params: Record<string, string>) {
  const qs = new URLSearchParams(params)
  return request(API_BASE + '/poetry-scene-prompt?' + qs.toString())
}

// ── 任务提交 ──
async function postFormJson(path: string, form: FormData, timeoutMs = 60000): Promise<any> {
  try {
    const r = await apiFetch(API_BASE + path, {
      method: 'POST',
      body: form,
      signal: AbortSignal.timeout(timeoutMs),
    })
    const text = await r.text()
    let data: any = {}
    try {
      data = text ? JSON.parse(text) : {}
    } catch {
      return { ok: false, detail: `服务器响应异常（HTTP ${r.status}）${r.status === 502 || r.status === 504 ? '，网关繁忙或代理超时' : ''}` }
    }
    if (!r.ok || data?.ok === false) {
      return { ...data, ok: false, detail: formatApiErrorDetail(data?.detail, `创建失败（HTTP ${r.status}）`) }
    }
    return data
  } catch (e: any) {
    if (e?.name === 'TimeoutError' || e?.name === 'AbortError') {
      return { ok: false, detail: '请求超时，请到「任务列表」确认任务是否已创建，避免重复提交' }
    }
    return { ok: false, detail: e?.message || '网络连接失败，请检查网络后重试' }
  }
}

export function submitSimple(form: FormData) {
  return postFormJson('/tasks/simple', form)
}
export function submitCreative(form: FormData) {
  return postFormJson('/tasks/creative', form)
}
export function submitManuscript(form: FormData) {
  return postFormJson('/tasks/manuscript', form)
}
export function submitAnchor(form: FormData) {
  return postFormJson('/tasks/anchor', form)
}
export function submitPoetry(form: FormData) {
  return postFormJson('/tasks/poetry', form)
}
export function submitImage(form: FormData) {
  // 后端图片任务已改为后台队列异步执行，POST 仅上传参考图并立即返回 task_id
  return postFormJson('/image/generate', form, 60000)
}

// ── 视频模型状态 / 排队中切换模型 ──
export function getVideoModelStatus() {
  return apiFetch(API_BASE + '/video/models/status', { headers: getHeaders('video') }).then((r) => r.json())
}
export function switchVideoModel(taskId: string, mode: string) {
  const headers = getHeaders('video')
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + `/tasks/${taskId}/video-model`, {
    method: 'POST',
    headers,
    body: JSON.stringify({ mode }),
  }).then((r) => r.json())
}

// ── 聊天 ──
export function sendChat(message: string, history: any[] = []) {
  const headers = getHeaders('chat')
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/chat', {
    method: 'POST',
    headers,
    body: JSON.stringify({ message, history }),
  }).then((r) => r.json())
}

export function autoCreate(message: string) {
  const headers = getHeaders('chat')
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/chat/auto-create', {
    method: 'POST',
    headers,
    body: JSON.stringify({ message }),
  }).then((r) => r.json())
}

export function optimizeVideoPrompt(message: string) {
  const headers = getHeaders('chat')
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/prompt/optimize-video', {
    method: 'POST',
    headers,
    body: JSON.stringify({ message }),
  }).then((r) => r.json())
}

export function optimizeImagePrompt(message: string) {
  const headers = getHeaders('chat')
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/prompt/optimize-image', {
    method: 'POST',
    headers,
    body: JSON.stringify({ message }),
  }).then((r) => r.json())
}

export function enhancePrompt(message: string) {
  const headers = getHeaders('chat')
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/prompt/enhance', {
    method: 'POST',
    headers,
    body: JSON.stringify({ message }),
  }).then((r) => r.json())
}

// ── 一键短剧 ──
export function parseStory(story: string) {
  const headers = getHeaders('chat')
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/creative/parse-story', {
    method: 'POST',
    headers,
    body: JSON.stringify({ story }),
    signal: AbortSignal.timeout(120000),
  }).then((r) => r.json())
}

export function generateAssets(characters: any[], scenes: any[]) {
  const headers = getHeaders('chat')
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/creative/generate-assets', {
    method: 'POST',
    headers,
    body: JSON.stringify({ characters, scenes }),
    signal: AbortSignal.timeout(600000),
  }).then((r) => r.json())
}

// ── 反馈 ──
export function submitFeedback(word: string, good: boolean) {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/features/feedback', {
    method: 'POST',
    headers,
    body: JSON.stringify({ word, good }),
  }).then((r) => r.json())
}
export async function adminLogin(password: string): Promise<{ ok: boolean; detail?: string }> {
  try {
    const r = await apiFetch(API_BASE + '/features/admin-login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ password }),
    })
    const text = await r.text()
    let d: any = {}
    try { d = text ? JSON.parse(text) : {} } catch { return { ok: false, detail: `服务器响应异常（HTTP ${r.status}）` } }
    if (r.ok && d.ok && d.token) {
      setAdminToken(d.token)
      return { ok: true }
    }
    return { ok: false, detail: d.detail || (r.status === 401 ? '管理员密码错误' : `登录失败（HTTP ${r.status}）`) }
  } catch (e: any) {
    return { ok: false, detail: e?.message || '网络连接失败' }
  }
}

// ── 快捷标签 ──
export function getHotTags() {
  return request(API_BASE + '/features/hot-tags')
}

// ── 留言板 ──
export function getComments(limit: number = 100) {
  return request(API_BASE + '/comments?limit=' + limit)
}

export function postComment(content: string, deviceId: string, nickname: string = '', replyTo: string = '') {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/comments', {
    method: 'POST',
    headers,
    body: JSON.stringify({ content, device_id: deviceId, nickname, reply_to: replyTo }),
  }).then((r) => r.json())
}

export function deleteComment(commentId: string, deviceId: string) {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/comments/' + commentId, {
    method: 'DELETE',
    headers,
    body: JSON.stringify({ device_id: deviceId }),
  }).then((r) => r.json())
}

// ── 错误处理导出 ──
export { getErrorMessage }

// ── v6.0 手动模式 ──
export function switchTaskMode(taskId: string, mode: 'auto' | 'manual') {
  const form = new FormData()
  form.append('mode', mode)
  return apiFetch(API_BASE + '/tasks/' + taskId + '/mode', { method: 'POST', body: form }).then((r) => r.json())
}
export function getCheckpoints(taskId: string) {
  return request(API_BASE + '/tasks/' + taskId + '/checkpoints')
}
export function getCheckpoint(taskId: string, checkpoint: string) {
  return request(API_BASE + '/tasks/' + taskId + '/checkpoints/' + encodeURIComponent(checkpoint))
}
export function getImpact(taskId: string, checkpoint: string, modifiedArtifactIds: string[], paramUpdates?: Record<string, any>) {
  const qs = new URLSearchParams({
    modified_artifact_ids: JSON.stringify(modifiedArtifactIds),
    param_updates: JSON.stringify(paramUpdates || {}),
  })
  return request(API_BASE + '/tasks/' + taskId + '/checkpoints/' + encodeURIComponent(checkpoint) + '/impact?' + qs.toString())
}
export function approveCheckpoint(taskId: string, checkpoint: string, modifiedArtifactIds: string[], paramUpdates: Record<string, any>, confirmed: boolean) {
  const form = new FormData()
  form.append('modified_artifact_ids', JSON.stringify(modifiedArtifactIds))
  form.append('param_updates', JSON.stringify(paramUpdates))
  form.append('confirmed', String(confirmed))
  return apiFetch(API_BASE + '/tasks/' + taskId + '/checkpoints/' + encodeURIComponent(checkpoint) + '/approve', {
    method: 'POST',
    body: form,
  }).then((r) => r.json())
}
export function regenCheckpoint(taskId: string, checkpoint: string) {
  return apiFetch(API_BASE + '/tasks/' + taskId + '/checkpoints/' + encodeURIComponent(checkpoint) + '/regen', {
    method: 'POST',
  }).then((r) => r.json())
}
export function uploadArtifact(taskId: string, artifactId: string, file: File) {
  const form = new FormData()
  form.append('file', file)
  return apiFetch(API_BASE + '/tasks/' + taskId + '/artifacts/' + encodeURIComponent(artifactId) + '/upload', {
    method: 'POST',
    body: form,
  }).then((r) => r.json())
}


function handleAdminResult(res: any): any {
  const detail = String(res?.detail || '')
  if (res && !res.ok && (detail.includes('管理员权限') || detail.includes('管理员令牌') || detail.includes('管理员登录已过期'))) {
    clearAdminToken()
  }
  return res
}

// ── 负面词反馈 ──
export function submitNegativeFeedback(word: string, chineseIssue: string, englishNegative: string = '') {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/negative/feedback', {
    method: 'POST',
    headers,
    body: JSON.stringify({ word, chinese_issue: chineseIssue, english_negative: englishNegative }),
  }).then((r) => r.json())
}

export function getNegativeReviewList() {
  return request(API_BASE + '/negative/review-list').then(handleAdminResult)
}

export function negativeReviewApprove(word: string, englishNegative: string) {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/negative/review-approve', {
    method: 'POST',
    headers,
    body: JSON.stringify({ word, english_negative: englishNegative }),
  }).then((r) => r.json()).then(handleAdminResult)
}

export function negativeReviewDelete(word: string) {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/negative/review-delete', {
    method: 'POST',
    headers,
    body: JSON.stringify({ word }),
  }).then((r) => r.json()).then(handleAdminResult)
}

// ── 额度管理 ──
export function checkUsage(deviceId: string) {
  return request(API_BASE + '/usage/check?device_id=' + encodeURIComponent(deviceId))
}
export function incrementUsage(deviceId: string) {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/usage/increment', {
    method: 'POST',
    headers,
    body: JSON.stringify({ device_id: deviceId }),
  }).then((r) => r.json())
}
export function unlockUsage(deviceId: string) {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/usage/unlock', {
    method: 'POST',
    headers,
    body: JSON.stringify({ device_id: deviceId }),
  }).then((r) => r.json())
}

// ── 用户系统 ──
export function register(username: string, password: string, nickname?: string) {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/user/register', {
    method: 'POST',
    headers,
    body: JSON.stringify({ username, password, nickname }),
  }).then((r) => r.json())
}

export function login(username: string, password: string) {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/user/login', {
    method: 'POST',
    headers,
    body: JSON.stringify({ username, password }),
  }).then((r) => r.json())
}

export function logout() {
  return apiFetch(API_BASE + '/user/logout', { method: 'POST' }).then((r) => r.json())
}

export function getCurrentUser() {
  return request(API_BASE + '/user/me')
}

export function updateNickname(nickname: string) {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/user/update-nickname', {
    method: 'POST',
    headers,
    body: JSON.stringify({ nickname }),
  }).then((r) => r.json())
}

// ── 描述管理 ──
export function getAllDescriptions() {
  return request(API_BASE + '/descriptions/all')
}

export function searchDescriptions(keyword: string) {
  return request(API_BASE + '/descriptions/search?q=' + encodeURIComponent(keyword))
}

export async function saveDescription(word: string, description: string) {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/descriptions/save', {
    method: 'POST',
    headers,
    body: JSON.stringify({ word, description }),
  }).then((r) => r.json()).then(handleAdminResult)
}

export async function deleteDescription(word: string) {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/descriptions/delete', {
    method: 'POST',
    headers,
    body: JSON.stringify({ word }),
  }).then((r) => r.json()).then(handleAdminResult)
}

// ── 任务清单 ──
export function getTaskManifest(taskId: string) {
  return request(API_BASE + '/tasks/' + taskId + '/manifest')
}

export function getTaskManifestMarkdown(taskId: string) {
  return request(API_BASE + '/tasks/' + taskId + '/manifest.md')
}

// ── 系统管理 ──
export function sweepTasks() {
  return apiFetch(API_BASE + '/tasks/sweep', { method: 'POST' }).then((r) => r.json())
}

export function getConcurrency() {
  return request(API_BASE + '/concurrency')
}

export function cleanupRegression() {
  return apiFetch(API_BASE + '/cleanup-regression', { method: 'POST' }).then((r) => r.json())
}

// ── 音色功能 ──
export function previewVoice(voiceId: string, text: string) {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/voices/preview', {
    method: 'POST',
    headers,
    body: JSON.stringify({ voice_id: voiceId, text }),
  }).then((r) => r.json())
}

export function getVoicesCompat() {
  return request(API_BASE + '/voices/compat')
}

// ── 配置功能 ──
export function saveBaseUrl(baseUrl: string) {
  const form = new FormData()
  form.append('base_url', baseUrl)
  return apiFetch(API_BASE + '/config/base-url', { method: 'POST', body: form }).then((r) => r.json())
}

// ── 媒体获取 ──
export function getImageTask(taskId: string) {
  return request(API_BASE + '/image/' + taskId)
}

export function getVideo(taskId: string) {
  return request(API_BASE + '/video/' + taskId)
}

// ── TTS文本转语音 ──
export function textToSpeech(text: string, voiceId?: string) {
  const headers: Record<string, string> = {}
  headers['Content-Type'] = 'application/json'
  return apiFetch(API_BASE + '/tts', {
    method: 'POST',
    headers,
    body: JSON.stringify({ text, voice_id: voiceId }),
  }).then((r) => r.json())
}

// ── 健康检查 ──
export function healthCheck() {
  return request(API_BASE + '/health')
}


// ── 风格预设库 ──
export function getPresets() {
  return request(API_BASE + '/presets')
}

export function savePreset(name: string, prompt: string) {
  const form = new FormData()
  form.append('name', name)
  form.append('prompt', prompt)
  return apiFetch(API_BASE + '/presets', { method: 'POST', body: form })
}

export function deletePreset(presetId: string) {
  return apiFetch(API_BASE + '/presets/' + encodeURIComponent(presetId), { method: 'DELETE' })
}

// ── 产物画廊 ──
export function getGallery(params?: { filter?: string; status?: string }) {
  const q = new URLSearchParams()
  if (params?.filter && params.filter !== 'all') q.set('filter', params.filter)
  if (params?.status && params.status !== 'all') q.set('status', params.status)
  const qs = q.toString()
  return request(API_BASE + '/gallery' + (qs ? '?' + qs : ''))
}
