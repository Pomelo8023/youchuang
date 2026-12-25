import { reactive, ref } from 'vue'
import * as api from '@/api'
import type { GalleryItem } from '@/types'

export type GalleryFilter = 'all' | 'video' | 'image'
export type GalleryStatus = 'all' | 'completed' | 'running' | 'failed' | 'pending'

export function useGallery() {
  const items = ref<GalleryItem[]>([])
  const loading = ref(false)
  const error = ref('')
  const filter = ref<GalleryFilter>('all')
  const status = ref<GalleryStatus>('all')

  async function load() {
    loading.value = true
    error.value = ''
    try {
      const res: any = await api.getGallery({ filter: filter.value, status: status.value })
      items.value = Array.isArray(res.items) ? res.items : []
    } catch (e: any) {
      error.value = String(e?.message || e)
    } finally {
      loading.value = false
    }
  }

  function setFilter(f: GalleryFilter) {
    filter.value = f
    load()
  }

  function setStatus(s: GalleryStatus) {
    status.value = s
    load()
  }

  // reactive 包裹：模板中 gallery.items / gallery.filter 自动解包，避免 Ref 不解包问题
  return reactive({ items, loading, error, filter, status, load, setFilter, setStatus })
}
