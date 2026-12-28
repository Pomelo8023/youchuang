import { createApp } from 'vue'
import App from './App.vue'
import './style.css'
import { API_ORIGIN, isAPK } from './api'
import { applyLanguage, ensureLocale, currentLang } from './i18n'
import { useTheme } from './composables/useTheme'
import { useGa } from './composables/useGa'

// 初始化语言
applyLanguage(currentLang.value)

// 初始化主题
const { themeApply, themeStored, initThemeListener } = useTheme()
themeApply(themeStored())
initThemeListener()

// 初始化 GA 与全局错误捕获
const { initGA, initErrorListeners } = useGa()
initGA()
initErrorListeners()

function bootEl() {
  return document.getElementById('yc-boot')
}

function bootTip(text: string) {
  const tip = document.getElementById('yc-boot-tip')
  if (tip) tip.textContent = text
}

// 等当前语言包加载完再挂载，避免非中文用户首屏先闪一下中文
function dismissBootSplash() {
  const boot = bootEl()
  if (!boot) return
  requestAnimationFrame(() => {
    boot.classList.add('yc-boot--done')
    window.setTimeout(() => boot.remove(), 600)
  })
}

// 仅当 APK 使用内置本机后端时需要等待后端就绪；自定义了远程后端的 APK 直接启动
const isEmbeddedBackend = isAPK && /^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?\/?$/.test(API_ORIGIN || '')

async function probeHealth(timeoutMs = 1500): Promise<boolean> {
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), timeoutMs)
  try {
    const resp = await fetch(`${API_ORIGIN}/api/health`, {
      cache: 'no-store',
      signal: controller.signal,
    })
    return resp.ok
  } catch {
    return false
  } finally {
    window.clearTimeout(timer)
  }
}

async function waitForEmbeddedBackend(): Promise<boolean> {
  bootTip('正在启动内置服务 · 首次启动约需几秒')
  const deadline = Date.now() + 90000
  let attempts = 0
  while (Date.now() < deadline) {
    if (await probeHealth()) {
      bootTip('内置服务已就绪 · 正在加载创作台')
      return true
    }
    attempts += 1
    if (attempts === 15) bootTip('正在加载运行环境 · 请稍候')
    await new Promise((resolve) => window.setTimeout(resolve, 350))
  }
  return false
}

function showBootError(detail: string) {
  const boot = bootEl()
  if (!boot) return
  boot.style.pointerEvents = 'auto'
  bootTip('内置服务启动失败')
  const nativeError = (window as any).YouChuangNative?.getBackendError?.() || ''
  const wrap = document.createElement('div')
  wrap.style.cssText = 'margin-top:18px;max-width:300px;text-align:center;font-size:12px;line-height:1.65;opacity:.82;padding:0 24px;'
  const msg = document.createElement('div')
  msg.textContent = nativeError
    ? `错误信息：${String(nativeError).slice(0, 220)}`
    : detail
  wrap.appendChild(msg)
  const btn = document.createElement('button')
  btn.type = 'button'
  btn.textContent = '重新启动'
  btn.style.cssText = 'margin-top:14px;padding:8px 22px;border-radius:999px;border:1px solid rgba(155,193,154,.65);background:rgba(155,193,154,.14);color:inherit;font-size:13px;cursor:pointer;'
  btn.onclick = () => window.location.reload()
  wrap.appendChild(btn)
  const inner = boot.querySelector('.yc-boot-inner')
  ;(inner || boot).appendChild(wrap)
  console.error('[boot]', detail, nativeError)
}

async function bootApplication() {
  if (isEmbeddedBackend) {
    // 必须等 APK 内置的 Python/FastAPI 服务就绪后再挂载页面，
    // 否则首屏各接口请求会直接连接失败，表现为黑屏或整页报错。
    const ready = await waitForEmbeddedBackend()
    if (!ready) {
      showBootError('启动超时，请点击重试；若仍失败请查看手机应用日志。')
      return
    }
  }

  try {
    await ensureLocale(currentLang.value)
  } catch (e) {
    console.warn('[boot] locale load failed', e)
  }
  try {
    createApp(App).mount('#app')
    dismissBootSplash()
  } catch (e: any) {
    showBootError(`页面加载失败：${String(e?.message || e).slice(0, 160)}`)
  }
}

bootApplication()

// 兜底：非 APK 场景下即使前端初始化异常，也不让启动屏永远挡在页面上
if (!isAPK) {
  window.setTimeout(dismissBootSplash, 12000)
}
