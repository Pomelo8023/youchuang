import * as api from '@/api'

function getDeviceId(): string {
  let id = localStorage.getItem('yc_device_id')
  if (!id) {
    id = 'dev_' + Math.random().toString(36).substring(2, 15) + Date.now().toString(36)
    localStorage.setItem('yc_device_id', id)
  }
  return id
}

export function useUsage() {
  async function checkBeforeSubmit(): Promise<boolean> {
    const deviceId = getDeviceId()
    const res = await api.checkUsage(deviceId)
    return res.allowed
  }

  // 后端在创建任务时已原子扣减额度（enforce_task_creation_policy -> consume_usage），
  // 前端成功后只刷新额度显示，不再重复 increment（否则一次任务扣两次）。
  async function afterSubmitSuccess() {
    const deviceId = getDeviceId()
    try {
      return await api.checkUsage(deviceId)
    } catch {
      return null
    }
  }

  async function unlock() {
    const deviceId = getDeviceId()
    await api.unlockUsage(deviceId)
  }

  return { checkBeforeSubmit, afterSubmitSuccess, unlock, getDeviceId }
}