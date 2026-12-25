import { ref } from 'vue'
import * as api from '@/api'
import type { Preset } from '@/types'

const RECENT_KEY = 'yc_preset_recent'
const MAX_RECENT = 8

export function usePresets() {
  const systemPresets = ref<Preset[]>([])
  const userPresets = ref<Preset[]>([])
  const recentIds = ref<string[]>([])
  const loading = ref(false)
  const error = ref('')

  function loadRecents() {
    try {
      const raw = localStorage.getItem(RECENT_KEY)
      recentIds.value = raw ? JSON.parse(raw) : []
    } catch {
      recentIds.value = []
    }
  }

  function persistRecents() {
    try {
      localStorage.setItem(RECENT_KEY, JSON.stringify(recentIds.value.slice(0, MAX_RECENT)))
    } catch { /* ignore */ }
  }

  async function load() {
    loading.value = true
    error.value = ''
    try {
      const res: any = await api.getPresets()
      systemPresets.value = Array.isArray(res.system) ? res.system : []
      userPresets.value = Array.isArray(res.user) ? res.user : []
      loadRecents()
    } catch (e: any) {
      error.value = String(e?.message || e)
    } finally {
      loading.value = false
    }
  }

  function touch(preset: Preset) {
    recentIds.value = [preset.id, ...recentIds.value.filter((x) => x !== preset.id)].slice(0, MAX_RECENT)
    persistRecents()
  }

  function recentPresets(): Preset[] {
    const all = [...systemPresets.value, ...userPresets.value]
    const byId = new Map(all.map((p) => [p.id, p]))
    return recentIds.value.map((id) => byId.get(id)).filter(Boolean) as Preset[]
  }

  async function save(name: string, prompt: string): Promise<boolean> {
    try {
      const res: any = await api.savePreset(name, prompt)
      if (res?.ok) {
        await load()
        return true
      }
      return false
    } catch {
      return false
    }
  }

  async function remove(id: string): Promise<boolean> {
    try {
      const res: any = await api.deletePreset(id)
      if (res?.ok) {
        await load()
        return true
      }
      return false
    } catch {
      return false
    }
  }

  return { systemPresets, userPresets, recentPresets, loading, error, load, touch, save, remove }
}
