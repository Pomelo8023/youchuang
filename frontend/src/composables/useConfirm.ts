import { ref } from 'vue'

export interface ConfirmOptions {
  title?: string
  message?: string
  confirmText?: string
  cancelText?: string
  danger?: boolean
}

export function useConfirm() {
  const isOpen = ref(false)
  const options = ref<ConfirmOptions>({})
  let resolveFn: ((v: boolean) => void) | null = null

  function confirm(opts: ConfirmOptions = {}): Promise<boolean> {
    options.value = {
      title: '确认操作',
      message: '',
      confirmText: '确认',
      cancelText: '取消',
      danger: false,
      ...opts,
    }
    isOpen.value = true
    return new Promise((res) => {
      resolveFn = res
    })
  }

  function resolve(v: boolean) {
    isOpen.value = false
    if (resolveFn) resolveFn(v)
    resolveFn = null
  }

  return { isOpen, options, confirm, resolve }
}
