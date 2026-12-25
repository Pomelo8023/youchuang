<template>
  <div class="yc-loading-wrapper">
    <div class="yc-loading-spinner"></div>
    <p class="yc-loading-text">加载中...</p>
  </div>
</template>

<script setup lang="ts">
</script>

<style scoped>
.yc-loading-wrapper {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 300px;
  gap: 16px;
}

.yc-loading-spinner {
  width: 36px;
  height: 36px;
  border: 3px solid rgba(139, 120, 200, 0.2);
  border-top-color: var(--yc-brand);
  border-radius: 50%;
  animation: yc-spin 0.8s linear infinite;
}

.yc-loading-text {
  margin: 0;
  font-size: 14px;
  color: var(--yc-text-secondary, #888);
}

@keyframes yc-spin {
  to { transform: rotate(360deg); }
}
</style>
