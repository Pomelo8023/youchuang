/**
 * useXiaoyou — 小柚语音人格核心
 * 修复：语音开关真正生效，支持音色/语速自定义，TTS 缓存
 */
import { resolveApiUrl } from '@/api'

let audioInstance: HTMLAudioElement | null = null
const audioCache: Map<string, HTMLAudioElement> = new Map()

interface SpeakOptions {
  emotion?: 'calm' | 'happy' | 'gentle' | 'excited' | 'sorry' | 'encourage'
  rate?: string
  voice?: string
}

const emotionRateMap: Record<string, string> = {
  calm: '+0%',
  happy: '+10%',
  gentle: '-5%',
  excited: '+15%',
  sorry: '-10%',
  encourage: '+5%',
}

function isVoiceEnabled(): boolean {
  return localStorage.getItem('yc_voice') !== 'false'
}

function getVoiceConfig() {
  return {
    voice: localStorage.getItem('yc_voice_name') || 'zh-CN-XiaoxiaoNeural',
    volume: parseInt(localStorage.getItem('yc_voice_volume') || '90') / 100,
    rate: localStorage.getItem('yc_voice_rate') || '+0%',
  }
}

function buildTtsUrl(text: string, options: SpeakOptions = {}): string {
  const config = getVoiceConfig()
  const voice = options.voice || config.voice
  const rate = options.rate || emotionRateMap[options.emotion || 'calm'] || config.rate || '+0%'
  return resolveApiUrl(`/api/tts?text=${encodeURIComponent(text)}&voice=${encodeURIComponent(voice)}&rate=${encodeURIComponent(rate)}`)
}

async function speak(text: string, options: SpeakOptions = {}): Promise<void> {
  if (!isVoiceEnabled()) return
  if (!text) return

  stop()
  try {
    const url = buildTtsUrl(text, options)
    const cacheKey = url

    // 从缓存取
    let audio = audioCache.get(cacheKey)
    if (!audio) {
      audio = new Audio(url)
      audio.volume = getVoiceConfig().volume
      // 缓存最多 20 个
      if (audioCache.size >= 20) {
        const firstKey = audioCache.keys().next().value
        if (firstKey) audioCache.delete(firstKey)
      }
      audioCache.set(cacheKey, audio)
    } else {
      audio.volume = getVoiceConfig().volume
      audio.currentTime = 0
    }

    audioInstance = audio
    await audio.play()
  } catch (e) {
    console.warn('[小柚] 语音播放失败:', e)
  }
}

function stop(): void {
  if (audioInstance) {
    audioInstance.pause()
    audioInstance = null
  }
}

const voiceLibrary: Record<string, string> = {
  welcome: '你好呀，我是小柚，今天想创作什么呢？',
  creating: '好的，我马上开始画，稍等一下哦',
  completed: '做好啦！快看看是不是你心里想的样子',
  failed: '哎呀，这次没画好，我们换个说法再试一次好不好？',
  lateNight: '这么晚还在创作，注意休息呀，我陪你',
}

export function useXiaoyou() {
  return { speak, stop, voiceLibrary, isVoiceEnabled }
}