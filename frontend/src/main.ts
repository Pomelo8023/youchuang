import { createApp } from 'vue'
import App from './App.vue'
import './style.css'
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

// 等当前语言包加载完再挂载，避免非中文用户首屏先闪一下中文
function dismissBootSplash() {
  const boot = document.getElementById('yc-boot')
  if (!boot) return
  requestAnimationFrame(() => {
    boot.classList.add('yc-boot--done')
    window.setTimeout(() => boot.remove(), 600)
  })
}

ensureLocale(currentLang.value).finally(() => {
  createApp(App).mount('#app')
  dismissBootSplash()
})

// 兜底：即使前端初始化异常，也不让启动屏永远挡在页面上
window.setTimeout(dismissBootSplash, 12000)
