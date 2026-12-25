import { ref, computed } from 'vue'
import zhRaw from './locales/zh.json'

type Dict = Record<string, string>

const DEFAULT_LANG = 'zh'
const defaultDict = zhRaw as Dict

// 支持的语言列表（与 lang-selector 选项一致）
export const LANGS: { code: string; label: string }[] = [
  { code: 'zh', label: '🇨🇳 中文' },
  { code: 'en', label: '🇺🇸 English' },
  { code: 'ru', label: '🇷🇺 Русский' },
  { code: 'ja', label: '🇯🇵 日本語' },
  { code: 'ko', label: '🇰🇷 한국어' },
  { code: 'ms', label: '🇲🇾 Bahasa Melayu' },
  { code: 'id', label: '🇮🇩 Bahasa Indonesia' },
  { code: 'de', label: '🇩🇪 Deutsch' },
  { code: 'fr', label: '🇫🇷 Français' },
  { code: 'nl', label: '🇳🇱 Nederlands' },
  { code: 'es', label: '🇪🇸 Español' },
  { code: 'pt', label: '🇵🇹 Português' },
  { code: 'it', label: '🇮🇹 Italiano' },
  { code: 'tr', label: '🇹🇷 Türkçe' },
  { code: 'vi', label: '🇻🇳 Tiếng Việt' },
  { code: 'th', label: '🇹🇭 ไทย' },
  { code: 'hi', label: '🇮🇳 हिन्दी' },
  { code: 'bn', label: '🇧🇩 বাংলা' },
  { code: 'tl', label: '🇵🇭 Tagalog' },
  { code: 'ar', label: '🇸🇦 العربية' },
  { code: 'fa', label: '🇮🇷 فارسی' },
  { code: 'ur', label: '🇵🇰 اردو' },
]

const RTL_LANGS = ['ar', 'fa', 'ur']

const currentLang = ref('zh')

// ── 语言包按需加载 ──────────────────────────────────────────────
// 中文内置在主包里（兜底语言），其余 21 种语言各拆成独立 JSON，
// 只有真正切换到该语言时才下载对应 chunk，主包体积大幅下降。
// 每个 loader 显式列出，Vite 才能做静态分析与代码分割。
const loaders: Record<string, () => Promise<{ default: Dict }>> = {
  en: () => import('./locales/en.json'),
  ru: () => import('./locales/ru.json'),
  ja: () => import('./locales/ja.json'),
  ko: () => import('./locales/ko.json'),
  ms: () => import('./locales/ms.json'),
  id: () => import('./locales/id.json'),
  de: () => import('./locales/de.json'),
  fr: () => import('./locales/fr.json'),
  nl: () => import('./locales/nl.json'),
  es: () => import('./locales/es.json'),
  pt: () => import('./locales/pt.json'),
  it: () => import('./locales/it.json'),
  tr: () => import('./locales/tr.json'),
  vi: () => import('./locales/vi.json'),
  th: () => import('./locales/th.json'),
  hi: () => import('./locales/hi.json'),
  bn: () => import('./locales/bn.json'),
  tl: () => import('./locales/tl.json'),
  ar: () => import('./locales/ar.json'),
  fa: () => import('./locales/fa.json'),
  ur: () => import('./locales/ur.json'),
}

const dicts: Record<string, Dict> = { zh: defaultDict }
const pendingLoads: Record<string, Promise<void>> = {}

// 语言包加载完成时自增，t() 读取它以建立响应式依赖，加载完后自动重渲染
const localeVersion = ref(0)

/** 确保指定语言的文案已加载；加载失败时静默回退到中文，不阻塞页面。 */
export function ensureLocale(lang: string): Promise<void> {
  if (!lang || lang === DEFAULT_LANG || dicts[lang]) return Promise.resolve()
  const loader = loaders[lang]
  if (!loader) return Promise.resolve()
  if (!pendingLoads[lang]) {
    pendingLoads[lang] = loader()
      .then((mod) => {
        dicts[lang] = mod.default as Dict
        localeVersion.value++
      })
      .catch(() => {
        /* 加载失败：回退中文兜底 */
      })
      .finally(() => {
        delete pendingLoads[lang]
      })
  }
  return pendingLoads[lang]
}

function initLang(): string {
  try {
    return localStorage.getItem('lang') || DEFAULT_LANG
  } catch {
    return DEFAULT_LANG
  }
}

export function t(key: string): string {
  // 读取版本号建立响应式依赖：语言包异步到达后触发模板重新渲染
  void localeVersion.value
  const lang = currentLang.value
  const dict = dicts[lang]
  if (dict && key in dict) return dict[key]
  return defaultDict[key] ?? key
}

export function applyLanguage(lang: string) {
  const next = lang || DEFAULT_LANG
  currentLang.value = next
  try {
    localStorage.setItem('lang', currentLang.value)
  } catch {
    /* ignore */
  }
  document.documentElement.lang = currentLang.value === 'zh' ? 'zh-CN' : currentLang.value
  document.documentElement.dir = RTL_LANGS.includes(currentLang.value) ? 'rtl' : 'ltr'
  // 异步加载对应语言包（未加载完前先用中文兜底，加载完自动刷新文案）
  void ensureLocale(next)
}

// 转义动态文本，防止 innerHTML 注入（XSS 防护）
export function escapeHtml(s: unknown): string {
  if (s === null || s === undefined) return ''
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

// 判断某值是否属于某 i18n key 的默认值集合（用于语言切换时刷新默认值）
// 按 key 缓存 Set，避免每次调用都遍历全部语言重建
const defaultValueCache: Record<string, Set<string>> = {}
function isDefaultValue(value: string, i18nKey: string): boolean {
  let allDefaults = defaultValueCache[i18nKey]
  if (!allDefaults) {
    allDefaults = new Set(
      Object.values(dicts)
        .map((l) => l[i18nKey])
        .filter(Boolean),
    )
    defaultValueCache[i18nKey] = allDefaults
  }
  return allDefaults.has(value) || value === ''
}

export function useI18n() {
  const lang = computed(() => currentLang.value)

  function switchLang(l: string) {
    applyLanguage(l)
  }

  return { lang, currentLang, t, switchLang, isDefaultValue, applyLanguage }
}

// 初始化语言（模块加载后立即同步）
currentLang.value = initLang()

export { currentLang }