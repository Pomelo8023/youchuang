/// <reference types="vite/client" />
// 可选 GA4 统计：默认完全关闭，不加载任何第三方统计脚本。
// 如你自己 fork 后希望统计自己的站点数据，可在构建前设置环境变量 VITE_GA_MEASUREMENT_ID 后重新打包。
const GA_MEASUREMENT_ID = (import.meta.env?.VITE_GA_MEASUREMENT_ID as string | undefined) || ''
let gaEnabled = false

function initGA() {
  if (gaEnabled || !GA_MEASUREMENT_ID) return
  gaEnabled = true
  try {
    window.dataLayer = window.dataLayer || []
    window.gtag = function (...args: unknown[]) {
      window.dataLayer!.push(args)
    }
    const s = document.createElement('script')
    s.async = true
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(GA_MEASUREMENT_ID)
    document.head.appendChild(s)
    window.gtag('js', new Date())
    window.gtag('config', GA_MEASUREMENT_ID)
  } catch (e) {
    console.warn('GA init failed:', e)
    gaEnabled = false
  }
}

function trackEvent(name: string, params?: Record<string, unknown>) {
  if (!gaEnabled || typeof window.gtag !== 'function') return
  try {
    window.gtag('event', name, params || {})
  } catch {
    /* 静默 */
  }
}

const trackedTaskResults: Record<string, string> = {}
function trackTaskResultOnce(name: string, taskId: string, params?: Record<string, unknown>) {
  if (!gaEnabled) return
  if (trackedTaskResults[taskId] === name) return
  trackedTaskResults[taskId] = name
  trackEvent(name, params || {})
}

let lastErrSig = ''
let lastErrTime = 0
function reportException(description: string, fatal?: boolean) {
  if (!gaEnabled) return
  const now = Date.now()
  if (description === lastErrSig && now - lastErrTime < 10000) return
  lastErrSig = description
  lastErrTime = now
  trackEvent('exception', {
    description: (description || '').slice(0, 500),
    fatal: fatal ? '1' : '0',
  })
}

function initErrorListeners() {
  if (!GA_MEASUREMENT_ID) return
  window.addEventListener('error', (e) => {
    reportException((e.message || 'Unknown error') + ' @ ' + (e.filename || 'inline') + ':' + (e.lineno || 0), true)
  })
  window.addEventListener('unhandledrejection', (e) => {
    let msg = ''
    const r = e.reason
    if (r instanceof Error) msg = r.message
    else if (r != null) msg = String(r)
    reportException('Unhandled promise rejection: ' + (msg || 'unknown'), false)
  })
}

export function useGa() {
  return { initGA, trackEvent, trackTaskResultOnce, reportException, initErrorListeners }
}

declare global {
  interface Window {
    dataLayer?: unknown[]
    gtag?: (...args: unknown[]) => void
  }
}
