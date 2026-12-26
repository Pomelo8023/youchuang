<template>
  <div class="yc-profile">
    <!-- 个人卡片 -->
   <div class="yc-profile-card yc-card">
      <div class="yc-profile-avatar">
        <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="12" cy="8" r="4"/>
          <path d="M6 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2"/>
        </svg>
      </div>

      <template v-if="currentUser">
         <h2 class="yc-profile-name">
          {{ currentNickname || currentUser }}
          <button type="button" class="yc-edit-nickname-btn" @click="showNicknameSheet = true" title="修改昵称">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/>
              <path d="M14 2v4a2 2 0 0 0 2 2h4"/>
              <path d="M16 13H8"/>
              <path d="M16 17H8"/>
              <path d="M10 9H8"/>
            </svg>
          </button>
        </h2>
        <p class="yc-profile-email">欢迎回来</p>
        <button type="button" class="yc-logout-btn" @click="handleLogout">退出登录</button>

    <!-- 修改昵称弹窗 -->
    <Transition name="yc-sheet">
      <div v-if="showNicknameSheet" class="yc-sheet-overlay" @click="showNicknameSheet = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">修改昵称</h3>
          <div class="yc-sheet-content">
            <div class="yc-config-form">
              <div class="yc-config-field">
                <label>新昵称</label>
                <input v-model="newNickname" type="text" placeholder="输入新昵称">
              </div>
              <button type="button" class="yc-config-save" @click="handleUpdateNickname">保存</button>
            </div>
          </div>
        </div>
      </div>
    </Transition>

      </template>
      <template v-else>
        <h2 class="yc-profile-name">柚创用户</h2>
        <p class="yc-profile-email">和小柚一起创作吧</p>
        <div class="yc-login-btns">
          <button type="button" class="yc-login-btn yc-login-btn--solid" @click="showLoginSheet = true">登录</button>
          <button type="button" class="yc-login-btn" @click="showRegisterSheet = true">注册</button>
        </div>
      </template>

      <div class="yc-profile-stats">
        <button type="button" class="yc-profile-stat" @click="openVideoManager">
          <span class="yc-profile-stat-value">{{ completedVideos.length }}</span>
          <span class="yc-profile-stat-label">我的作品</span>
        </button>
        <button type="button" class="yc-profile-stat" @click="openTaskList">
          <span class="yc-profile-stat-value">{{ allTasks.length }}</span>
          <span class="yc-profile-stat-label">全部任务</span>
        </button>
      </div>
    </div>

    <!-- 设置 -->
    <div class="yc-profile-settings">
      <div class="yc-profile-group">
        <h3 class="yc-profile-group-title">设置</h3>
        <div class="yc-profile-grid">
          <div class="yc-profile-setting-card" @click="showApiSheet = true">
            <div class="yc-profile-setting-icon">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <path d="m21 2-2 2m-7.61 7.61a5.5 5.5 0 1 1-7.778 7.778 5.5 5.5 0 0 1 7.777-7.777zm0 0L15.5 7.5m0 0 3 3L22 7l-3-3m-3.5 3.5L19 4"/>
              <circle cx="7.5" cy="15.5" r="1.5"/>
              </svg>
            </div>
            <div class="yc-profile-setting-info">
              <span class="yc-profile-setting-name">API 配置</span>
              <span class="yc-profile-setting-desc">聊天 / 图片 / 视频密钥</span>
            </div>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="yc-profile-setting-arrow">
              <polyline points="9 18 15 12 9 6"/>
            </svg>
          </div>

          <div class="yc-profile-setting-card" @click="showModelSheet = true">
            <div class="yc-profile-setting-icon">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <rect x="4" y="4" width="16" height="16" rx="2"/>
                <rect x="9" y="9" width="6" height="6"/>
                <path d="M9 2v2M15 2v2M9 20v2M15 20v2M2 9h2M2 15h2M20 9h2M20 15h2"/>
              </svg>
            </div>
            <div class="yc-profile-setting-info">
              <span class="yc-profile-setting-name">模型选择</span>
              <span class="yc-profile-setting-desc">{{ chatModel }} 等</span>
            </div>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="yc-profile-setting-arrow">
              <polyline points="9 18 15 12 9 6"/>
            </svg>
          </div>

          <div class="yc-profile-setting-card" @click="showProviderSheet = true">
            <div class="yc-profile-setting-icon">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <path d="M21 12V7H5a2 2 0 0 1 0-4h14v4"/>
                <path d="M3 5v14a2 2 0 0 0 2 2h16v-5"/>
                <path d="M18 12a2 2 0 0 0 0 4h4v-4Z"/>
              </svg>
            </div>
            <div class="yc-profile-setting-info">
              <span class="yc-profile-setting-name">供应商与付费模型</span>
              <span class="yc-profile-setting-desc">免费 Agnes / Infistar / 自定义</span>
            </div>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="yc-profile-setting-arrow">
              <polyline points="9 18 15 12 9 6"/>
            </svg>
          </div>

          <div class="yc-profile-setting-card" @click="showUrlSheet = true">
            <div class="yc-profile-setting-icon">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="12" cy="12" r="10"/>
                <path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/>
                <path d="M2 12h20"/>
              </svg>
            </div>
            <div class="yc-profile-setting-info">
              <span class="yc-profile-setting-name">模型地址</span>
              <span class="yc-profile-setting-desc">{{ chatUrl }}</span>
            </div>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="yc-profile-setting-arrow">
              <polyline points="9 18 15 12 9 6"/>
            </svg>
          </div>

          <div class="yc-profile-setting-card" @click="openDescriptionManager">
            <div class="yc-profile-setting-icon">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/>
                <path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/>
              </svg>
            </div>
            <div class="yc-profile-setting-info">
              <span class="yc-profile-setting-name">描述管理</span>
              <span class="yc-profile-setting-desc">搜索 / 编辑 / 审核</span>
            </div>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="yc-profile-setting-arrow">
              <polyline points="9 18 15 12 9 6"/>
            </svg>
          </div>
        </div>
      </div>

      <div class="yc-profile-group">
        <h3 class="yc-profile-group-title">偏好</h3>
        <div class="yc-profile-grid">
          <div class="yc-profile-setting-card">
            <div class="yc-profile-setting-icon">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <path d="M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5C6 11.1 5 13 5 15a7 7 0 0 0 7 7z"/>
              </svg>
            </div>
            <div class="yc-profile-setting-info">
              <span class="yc-profile-setting-name">水印</span>
              <span class="yc-profile-setting-desc">{{ watermarkEnabled ? '已开启' : '已关闭' }}</span>
            </div>
            <label class="yc-switch" @click.stop>
              <input v-model="watermarkEnabled" type="checkbox" @change="toggleWatermarkHandler">
              <span class="yc-switch-track"></span>
            </label>
          </div>

        </div>
      </div>
    </div>

    <div class="yc-profile-version">柚创 v1.1.0 · Pomelo</div>

    <!-- 我的作品弹窗 -->
    <Transition name="yc-fade">
      <div v-if="showVideoManager" class="yc-video-manager-overlay">
        <div class="yc-video-manager">
          <div class="yc-video-manager-header">
            <button type="button" class="yc-video-manager-back" aria-label="返回" @click="showVideoManager = false">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="15 18 9 12 15 6"/>
              </svg>
            </button>
            <h3 class="yc-video-manager-title">我的作品</h3>
            <span class="yc-video-manager-count">{{ completedVideos.length }} 个</span>
          </div>

          <div class="yc-video-filter">
            <button
              v-for="filter in filters"
              :key="filter.value"
              type="button"
              class="yc-video-filter-btn"
              :class="{ 'yc-video-filter-btn--active': activeFilter === filter.value }"
              @click="activeFilter = filter.value"
            >
              {{ filter.label }}
            </button>
          </div>

          <div class="yc-video-manager-content">
            <div v-if="filteredVideos.length === 0" class="yc-video-manager-empty">
              <p>暂无作品</p>
              <button type="button" class="yc-video-manager-empty-btn" @click="goCreate">去创作</button>
            </div>
            <div v-else class="yc-video-manager-grid">
              <div v-for="task in filteredVideos" :key="task.task_id" class="yc-video-manager-card">
                <div class="yc-video-manager-preview" @click="previewMedia(task)">
                  <video v-if="task.task_type !== 'image'" :src="mediaUrl(task)" class="yc-video-manager-thumb" preload="metadata" muted></video>
                  <img v-else :src="mediaUrl(task)" class="yc-video-manager-thumb" alt="生成图片" loading="lazy"  @error="hideBrokenImage" />
                </div>
                <div class="yc-video-manager-info">
                  <span class="yc-video-manager-name">{{ getFriendlyTaskName(task) }}</span>
                  <span class="yc-video-manager-meta">{{ getTaskTypeLabel(task.task_type, task.mode) }}</span>
                </div>
                <div class="yc-video-manager-actions">
                  <a :href="mediaUrl(task)" download class="yc-video-manager-btn yc-video-manager-btn--solid">下载</a>
                  <button type="button" class="yc-video-manager-btn yc-video-manager-btn--green" @click="copyMediaUrl(task)">复制</button>
                  <button type="button" class="yc-video-manager-btn yc-video-manager-btn--orange" @click="deleteTaskDirect(task)">删除</button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 全部任务弹窗 -->
    <Transition name="yc-fade">
      <div v-if="showTaskList" class="yc-video-manager-overlay">
        <div class="yc-video-manager">
          <div class="yc-video-manager-header">
            <button type="button" class="yc-video-manager-back" aria-label="返回" @click="showTaskList = false">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="15 18 9 12 15 6"/>
              </svg>
            </button>
            <h3 class="yc-video-manager-title">全部任务</h3>
            <span class="yc-video-manager-count">{{ allTasks.length }} 个</span>
          </div>

          <div class="yc-video-manager-content">
            <div v-if="allTasks.length === 0" class="yc-video-manager-empty">
              <p>暂无任务</p>
              <button type="button" class="yc-video-manager-empty-btn" @click="goCreate">去创作</button>
            </div>
            <div v-else class="yc-task-list">
              <div v-for="task in allTasks" :key="task.task_id" class="yc-task-list-item" @click="openTaskDetail(task.task_id)">
                <div class="yc-task-list-info">
                  <span class="yc-task-list-name">{{ getFriendlyTaskName(task) }}</span>
                  <span class="yc-task-list-meta">{{ getTaskTypeLabel(task.task_type, task.mode) }}</span>
                </div>
                <span class="yc-task-list-status" :class="`yc-task-list-status--${task.status}`">{{ getStatusLabel(task.status) }}</span>
                <button type="button" class="yc-task-list-delete" @click.stop="deleteTaskDirect(task)">删除</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- API 配置 Sheet -->
    <Transition name="yc-sheet">
      <div v-if="showApiSheet" class="yc-sheet-overlay" @click="showApiSheet = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">API 配置</h3>
          <div class="yc-sheet-content">
            <div class="yc-config-form">
              <div class="yc-config-field">
                <label>聊天 Key</label>
                <div class="yc-key-input-wrapper">
                  <input v-model="chatKey" :type="showChatKey ? 'text' : 'password'" placeholder="聊天专用 API Key">
                  <button type="button" class="yc-key-toggle" @click="showChatKey = !showChatKey">
                    <svg v-if="!showChatKey" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
                      <circle cx="12" cy="12" r="3"/>
                    </svg>
                    <svg v-else width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                      <path d="M17.94 17.94A10.07 10.07 0 0112 20c-7 0-11-8-11-8a18.45 18.45 0 015.06-5.94M9.9 4.24A9.12 9.12 0 0112 4c7 0 11 8 11 8a18.5 18.5 0 01-2.16 3.19m-6.72-1.07a3 3 0 11-4.24-4.24"/>
                      <line x1="1" y1="1" x2="23" y2="23"/>
                    </svg>
                  </button>
                </div>
              </div>
              <div class="yc-config-field">
                <label>图片 Key</label>
                <div class="yc-key-input-wrapper">
                  <input v-model="imageKey" :type="showImageKey ? 'text' : 'password'" placeholder="图片专用 API Key">
                  <button type="button" class="yc-key-toggle" @click="showImageKey = !showImageKey">
                    <svg v-if="!showImageKey" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
                      <circle cx="12" cy="12" r="3"/>
                    </svg>
                    <svg v-else width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                      <path d="M17.94 17.94A10.07 10.07 0 0112 20c-7 0-11-8-11-8a18.45 18.45 0 015.06-5.94M9.9 4.24A9.12 9.12 0 0112 4c7 0 11 8 11 8a18.5 18.5 0 01-2.16 3.19m-6.72-1.07a3 3 0 11-4.24-4.24"/>
                      <line x1="1" y1="1" x2="23" y2="23"/>
                    </svg>
                  </button>
                </div>
              </div>
              <div class="yc-config-field">
                <label>视频 Key</label>
                <div class="yc-key-input-wrapper">
                  <input v-model="videoKey" :type="showVideoKey ? 'text' : 'password'" placeholder="视频专用 API Key">
                  <button type="button" class="yc-key-toggle" @click="showVideoKey = !showVideoKey">
                    <svg v-if="!showVideoKey" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
                      <circle cx="12" cy="12" r="3"/>
                    </svg>
                    <svg v-else width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                      <path d="M17.94 17.94A10.07 10.07 0 0112 20c-7 0-11-8-11-8a18.45 18.45 0 015.06-5.94M9.9 4.24A9.12 9.12 0 0112 4c7 0 11 8 11 8a18.5 18.5 0 01-2.16 3.19m-6.72-1.07a3 3 0 11-4.24-4.24"/>
                      <line x1="1" y1="1" x2="23" y2="23"/>
                    </svg>
                  </button>
                </div>
              </div>
              <button type="button" class="yc-config-save" @click="saveApiConfig">保存</button>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 模型选择 Sheet -->
    <Transition name="yc-sheet">
      <div v-if="showModelSheet" class="yc-sheet-overlay" @click="showModelSheet = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">模型选择</h3>
          <div class="yc-sheet-content">
            <div class="yc-config-form">
              <div class="yc-config-field">
                <label>聊天模型（可自由填写任意 OpenAI 兼容模型名）</label>
                <input v-model="chatModel" type="text" placeholder="如 agnes-3.0-flash / gpt-4o / deepseek-chat" class="yc-config-input" />
                <div class="yc-model-chips">
                  <button v-for="m in CHAT_MODEL_OPTIONS" :key="m.value" type="button" class="yc-model-chip" :class="{ active: chatModel === m.value }" @click="chatModel = m.value">{{ m.label }}</button>
                </div>
              </div>
              <div class="yc-config-field">
                <label>图片模型</label>
                <input v-model="imageModel" type="text" placeholder="如 agnes-image-2.5-flash / dall-e-3" class="yc-config-input" />
                <div class="yc-model-chips">
                  <button v-for="m in IMAGE_MODEL_OPTIONS" :key="m.value" type="button" class="yc-model-chip" :class="{ active: imageModel === m.value }" @click="imageModel = m.value">{{ m.label }}</button>
                </div>
              </div>
              <div class="yc-config-field">
                <label>视频模型（官方模型或第三方网关模型名，如 kling-v2.5）</label>
                <input v-model="videoModel" type="text" placeholder="如 agnes-video-2.5-flash / kling-v2.5" class="yc-config-input" />
                <div class="yc-model-chips">
                  <button v-for="m in VIDEO_MODEL_OPTIONS" :key="m.value" type="button" class="yc-model-chip" :class="{ active: videoModel === m.value }" @click="videoModel = m.value">{{ m.label }}</button>
                </div>
              </div>
              <button type="button" class="yc-config-save" @click="saveModelConfig">保存</button>
              <div class="yc-config-field" style="margin-top:12px">
                <label>排队等待上限（分钟；0 = 无限排队，5–480 = 超时停止）</label>
                <input v-model.number="queueBudget" type="number" min="0" max="480" class="yc-config-input" />
                <p style="font-size:12px;color:var(--yc-text-secondary,#888);margin:4px 0 0">
                  智能模式下 2.0 可用会优先用 2.0；只有进入 2.5 排队时才按这个时间计算等待上限。
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 供应商与付费模型 Sheet -->
    <Transition name="yc-sheet">
      <div v-if="showProviderSheet" class="yc-sheet-overlay" @click="showProviderSheet = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">供应商与付费模型</h3>
          <div class="yc-sheet-content">
            <ProviderSettings @changed="onProviderChanged" />
          </div>
        </div>
      </div>
    </Transition>

    <!-- 模型地址 Sheet -->
    <Transition name="yc-sheet">
      <div v-if="showUrlSheet" class="yc-sheet-overlay" @click="showUrlSheet = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">模型地址</h3>
          <div class="yc-sheet-content">
            <div class="yc-config-form">
              <div class="yc-config-field">
                <label>聊天地址</label>
                <input v-model="chatUrl" type="text" placeholder="https://apihub.agnes-ai.cn/v1">
              </div>
              <div class="yc-config-field">
                <label>图片地址</label>
                <input v-model="imageUrl" type="text" placeholder="https://apihub.agnes-ai.cn/v1">
              </div>
              <div class="yc-config-field">
                <label>视频地址</label>
                <input v-model="videoUrl" type="text" placeholder="https://apihub.agnes-ai.cn/v1">
              </div>
              <button type="button" class="yc-config-save" @click="saveUrlConfig">保存</button>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 语音设置 Sheet -->
    <Transition name="yc-sheet">
      <div v-if="showVoiceSheet" class="yc-sheet-overlay" @click="showVoiceSheet = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">语音设置</h3>
          <div class="yc-sheet-content">
            <div class="yc-config-form">
              <div class="yc-config-field">
                <label>音色</label>
                <button type="button" class="yc-picker-trigger" @click="voicePickerOpen = true">
                  <span>{{ getVoiceLabel(voiceName) }}</span>
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg>
                </button>
              </div>

              <div class="yc-config-field">
                <label>音量：{{ voiceVolume }}%</label>
                <input v-model.number="voiceVolume" type="range" min="0" max="100" step="5" class="yc-range-slider">
              </div>

              <div class="yc-config-field">
                <label>语速</label>
                <button type="button" class="yc-picker-trigger" @click="ratePickerOpen = true">
                  <span>{{ getRateLabel(voiceRate) }}</span>
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg>
                </button>
              </div>

              <div class="yc-config-field">
                <label>音调</label>
                <button type="button" class="yc-picker-trigger" @click="pitchPickerOpen = true">
                  <span>{{ getPitchLabel(voicePitch) }}</span>
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg>
                </button>
              </div>

              <button type="button" class="yc-config-save" @click="saveVoiceConfig">保存</button>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 音色选择弹窗 -->
    <Transition name="yc-sheet">
      <div v-if="voicePickerOpen" class="yc-sheet-overlay" @click="voicePickerOpen = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">选择音色</h3>
          <div class="yc-sheet-content">
            <div class="yc-picker-options">
              <button
                v-for="voice in voiceOptions"
                :key="voice.id"
                type="button"
                class="yc-picker-option"
                :class="{ 'yc-picker-option--active': voiceName === voice.id }"
                @click="selectVoice(voice.id)"
              >
                <span>{{ voice.label }}</span>
                <svg v-if="voiceName === voice.id" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="yc-picker-check"><polyline points="20 6 9 17 4 12"/></svg>
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 语速选择弹窗 -->
    <Transition name="yc-sheet">
      <div v-if="ratePickerOpen" class="yc-sheet-overlay" @click="ratePickerOpen = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">选择语速</h3>
          <div class="yc-sheet-content">
            <div class="yc-picker-options">
              <button
                v-for="rate in rateOptions"
                :key="rate.value"
                type="button"
                class="yc-picker-option"
                :class="{ 'yc-picker-option--active': voiceRate === rate.value }"
                @click="selectRate(rate.value)"
              >
                <span>{{ rate.label }}</span>
                <svg v-if="voiceRate === rate.value" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="yc-picker-check"><polyline points="20 6 9 17 4 12"/></svg>
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 音调选择弹窗 -->
    <Transition name="yc-sheet">
      <div v-if="pitchPickerOpen" class="yc-sheet-overlay" @click="pitchPickerOpen = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">选择音调</h3>
          <div class="yc-sheet-content">
            <div class="yc-picker-options">
              <button
                v-for="pitch in pitchOptions"
                :key="pitch.value"
                type="button"
                class="yc-picker-option"
                :class="{ 'yc-picker-option--active': voicePitch === pitch.value }"
                @click="selectPitch(pitch.value)"
              >
                <span>{{ pitch.label }}</span>
                <svg v-if="voicePitch === pitch.value" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="yc-picker-check"><polyline points="20 6 9 17 4 12"/></svg>
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 描述管理密码弹窗 -->
    <Transition name="yc-sheet">
      <div v-if="showDescPassword" class="yc-sheet-overlay" @click="showDescPassword = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">管理员密码</h3>
          <div class="yc-sheet-content">
            <div class="yc-config-form">
              <div class="yc-config-field">
                <input v-model="descPassword" type="password" placeholder="输入管理员密码" autocomplete="current-password" @keyup.enter="confirmDescPassword">
              </div>
              <button type="button" class="yc-config-save" :disabled="descUnlocking" @click="confirmDescPassword">{{ descUnlocking ? '验证中...' : '确认' }}</button>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 描述管理面板 -->
    <Transition name="yc-sheet">
      <div v-if="showDescriptionManager" class="yc-sheet-overlay" @click="showDescriptionManager = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">描述管理</h3>
          <div class="yc-sheet-content">
            <!-- 搜索框 -->
            <div class="yc-search-wrapper">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="11" cy="11" r="8"/>
                <path d="M21 21l-4.35-4.35"/>
              </svg>
              <input v-model="descWord" type="text" placeholder="搜索物体名称..." @input="searchDescriptions">
            </div>

            <!-- 添加新词按钮 -->
            <button type="button" class="yc-add-desc-btn" @click="showAddDescSheet = true">
              + 添加新词
            </button>

            <!-- 搜索结果滑动列表 -->
            <div v-if="searchResults.length > 0" class="yc-search-results" style="margin-top: 8px;">
              <div
                v-for="item in searchResults"
                :key="item.word"
                class="yc-search-result-item"
                @click="selectSearchResult(item)"
              >
                <span style="flex: 1;">{{ item.word }}</span>
                <button
                  type="button"
                  class="yc-search-result-delete"
                  @click.stop="deleteDescriptionByWord(item.word)"
                >
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round">
                    <path d="M18 6L6 18M6 6l12 12"/>
                  </svg>
                </button>
              </div>
            </div>

            <!-- 编辑区域 -->
            <div v-if="descWord" class="yc-config-form" style="margin-top: 12px;">
              <div class="yc-config-field">
                <label>「{{ descWord }}」的描述</label>
                <textarea v-model="descText" rows="4" placeholder="输入完整描述"></textarea>
              </div>
              <button type="button" class="yc-config-save" @click="saveDescription">保存描述</button>
            </div>

            <!-- 分隔线 -->
            <div style="border-top: 1px solid var(--yc-border); margin: 20px 0;"></div>

            <!-- 被踩列表 -->
            <label style="font-size: 13px; font-weight: 500; color: var(--yc-text-secondary);">被踩的问题</label>
            <div v-if="reviewItems.length === 0" class="yc-video-manager-empty">
              <p>暂无被踩词条</p>
            </div>
            <div v-else class="yc-review-list" style="margin-top: 8px;">
              <div v-for="item in reviewItems" :key="item.word" class="yc-review-item">
                <div class="yc-review-item-header">
                  <span class="yc-review-item-word">{{ item.word }}</span>
                  <span class="yc-review-item-count">被踩 {{ item.downvotes }} 次</span>
                </div>
                <div class="yc-review-item-prompt">
                  <p v-for="(issue, idx) in item.issues" :key="idx" class="yc-review-issue">
                    <span class="yc-review-issue-label">问题 {{ idx + 1 }}：</span>{{ issue.chinese }}
                  </p>
                </div>
                <div class="yc-review-item-actions">
                  <button type="button" class="yc-review-btn yc-review-btn--green" @click="fillDescFromReview(item)">填入</button>
                  <button type="button" class="yc-review-btn yc-review-btn--orange" @click="handleReviewDelete(item)">删除</button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Transition>

            <!-- 登录弹窗 -->
    <Transition name="yc-sheet">
      <div v-if="showLoginSheet" class="yc-sheet-overlay" @click="showLoginSheet = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">登录</h3>
          <div class="yc-sheet-content">
            <div class="yc-config-form">
              <div class="yc-config-field">
                <label>用户名</label>
                <input v-model="loginUsername" type="text" placeholder="输入用户名">
              </div>
              <div class="yc-config-field">
                <label>密码</label>
                <input v-model="loginPassword" type="password" placeholder="输入密码">
              </div>
              <button type="button" class="yc-config-save" @click="handleLogin">登录</button>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 注册弹窗 -->
    <Transition name="yc-sheet">
      <div v-if="showRegisterSheet" class="yc-sheet-overlay" @click="showRegisterSheet = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">注册</h3>
          <div class="yc-sheet-content">
            <div class="yc-config-form">
              <div class="yc-config-field">
                <label>昵称</label>
                <input v-model="registerNickname" type="text" placeholder="显示名称（可留空）">
              </div>
              <div class="yc-config-field">
                <label>用户名</label>
                <input v-model="registerUsername" type="text" placeholder="至少 2 个字符">
              </div>
              <div class="yc-config-field">
                <label>密码</label>
                <input v-model="registerPassword" type="password" placeholder="至少 4 位">
              </div>
              <button type="button" class="yc-config-save" @click="handleRegister">注册</button>
            </div>
          </div>
        </div>
      </div>
    </Transition>
    
    
    <!-- 添加新词弹窗 -->
    <Transition name="yc-sheet">
      <div v-if="showAddDescSheet" class="yc-sheet-overlay" @click="showAddDescSheet = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">添加新词</h3>
          <div class="yc-sheet-content">
            <div class="yc-config-form">
              <div class="yc-config-field">
                <label>词名</label>
                <input v-model="newDescWord" type="text" placeholder="如：葡萄柚">
              </div>
              <div class="yc-config-field">
                <label>描述</label>
                <textarea v-model="newDescText" rows="4" placeholder="完整描述"></textarea>
              </div>
              <button type="button" class="yc-config-save" @click="confirmAddDescription">确认添加</button>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'

function hideBrokenImage(e: Event) {
  const el = e.target as HTMLImageElement | null
  if (el) el.style.display = 'none'
}
import YCSelect from '@/components/shared/YCSelect.vue'
import ProviderSettings from '@/components/ProviderSettings.vue'
import { useTasks } from '@/composables/useTasks'
import { useUsage } from '@/composables/useUsage'
import { useToast } from '@/composables/useToast'
import { useI18n, LANGS } from '@/i18n'
import { useTheme } from '@/composables/useTheme'
import * as api from '@/api'
import { taskMediaUrl } from '@/api'
import { getFriendlyTaskName, getTaskTypeLabel, getStatusLabel } from '@/utils/taskNames'

const { tasks, loadTaskList, deleteTaskById } = useTasks()
const { showToast } = useToast()
const { switchLang, lang } = useI18n()
const langPickerOpen = ref(false)

const currentLangLabel = computed(() => {
  const found = LANGS.find(l => l.code === lang.value)
  return found ? found.label : lang.value
})

function selectLang(code: string) {
  switchLang(code)
  langPickerOpen.value = false
}

const watermarkEnabled = ref(false)
const voiceEnabled = ref(true)
const showVideoManager = ref(false)
const showTaskList = ref(false)
const showApiSheet = ref(false)
const showModelSheet = ref(false)
const showProviderSheet = ref(false)
const showUrlSheet = ref(false)
const queueBudget = ref(0)

async function loadSelectedModelsFromServer() {
  try {
    const res = await api.apiFetch(api.API_BASE + '/config')
    const data = await res.json()
    if (data?.models) {
      chatModel.value = data.models.text || chatModel.value
      imageModel.value = data.models.image || imageModel.value
      videoModel.value = data.models.video || videoModel.value
      localStorage.setItem('yc_chat_model', chatModel.value)
      localStorage.setItem('yc_image_model', imageModel.value)
      localStorage.setItem('yc_video_model', videoModel.value)
      window.dispatchEvent(new CustomEvent('yc-models-changed', { detail: data.models }))
    }
  } catch {
    // 静默失败
  }
}

async function loadQueueBudget() {
  try {
    const res = await api.apiFetch(api.API_BASE + '/config/queue-budget')
    const data = await res.json()
    if (data?.ok) queueBudget.value = data.minutes || 0
  } catch {
    // 静默失败
  }
}

function onProviderChanged() {
  loadLocalConfig()
  loadBaseUrlsFromServer()
  loadSelectedModelsFromServer()
}
const showVoiceSheet = ref(false)
const showDescriptionManager = ref(false)
const showDescPassword = ref(false)
const showAddDescSheet = ref(false)
const showLoginSheet = ref(false)
const showRegisterSheet = ref(false)
const showNicknameSheet = ref(false)
const newNickname = ref('')
const loginUsername = ref('')
const loginPassword = ref('')
const registerUsername = ref('')
const registerPassword = ref('')
const registerNickname = ref('')
const currentUser = ref<string | null>(localStorage.getItem('yc_username'))
const currentNickname = ref<string | null>(localStorage.getItem('yc_nickname'))
const descPassword = ref('')
const descUnlocking = ref(false)
const descBusy = ref(false)
let searchDescTimer: ReturnType<typeof setTimeout> | null = null
const descWord = ref('')
const descText = ref('')
const newDescWord = ref('')
const newDescText = ref('')
const searchResults = ref<any[]>([])
const reviewItems = ref<any[]>([])

const voicePickerOpen = ref(false)
const ratePickerOpen = ref(false)
const pitchPickerOpen = ref(false)

const showChatKey = ref(false)
const showImageKey = ref(false)
const showVideoKey = ref(false)

const chatKey = ref('')
const imageKey = ref('')
const videoKey = ref('')
const chatModel = ref('agnes-3.0-flash')
const imageModel = ref('agnes-image-2.5-flash')
// 模型选择选项（与后端 core/config.py MODEL_CATALOG 一致；双模型并存，渠道自动降级）
const CHAT_MODEL_OPTIONS = [
  { label: 'Agnes 2.5 Flash', value: 'agnes-2.5-flash' },
  { label: 'Agnes 3.0 Flash', value: 'agnes-3.0-flash' },
]
const IMAGE_MODEL_OPTIONS = [
  { label: 'Agnes Image 2.0 Flash', value: 'agnes-image-2.0-flash' },
  { label: 'Agnes Image 2.1 Flash', value: 'agnes-image-2.1-flash' },
  { label: 'Agnes Image 2.5 Flash', value: 'agnes-image-2.5-flash' },
]
const VIDEO_MODEL_OPTIONS = [
  { label: 'Agnes Video 2.0', value: 'agnes-video-v2.0' },
  { label: 'Agnes Video 2.5 Flash', value: 'agnes-video-2.5-flash' },
]
const videoModel = ref('agnes-video-2.5-flash')
const videoChatModel = ref('agnes-video-2.5-flash')
const chatUrl = ref('https://apihub.agnes-ai.cn/v1')
const imageUrl = ref('https://apihub.agnes-ai.cn/v1')
const videoUrl = ref('https://apihub.agnes-ai.cn/v1')

const voiceName = ref('zh-CN-XiaoxiaoNeural')
const voiceVolume = ref(90)
const voiceRate = ref('+0%')
const voicePitch = ref('+0Hz')

const voiceOptions = [
  { id: 'zh-CN-XiaoxiaoNeural', label: '晓晓 · 温暖女声' },
  { id: 'zh-CN-XiaoyiNeural', label: '小艺 · 活泼女声' },
  { id: 'zh-CN-YunxiNeural', label: '云希 · 阳光男声' },
  { id: 'zh-CN-YunyangNeural', label: '云扬 · 专业播音' },
  { id: 'zh-CN-XiaochenNeural', label: '晓辰 · 温柔女声' },
  { id: 'zh-CN-XiaohanNeural', label: '晓涵 · 甜美女声' },
  { id: 'zh-CN-XiaomoNeural', label: '晓墨 · 知性女声' },
  { id: 'zh-CN-XiaoqiuNeural', label: '晓秋 · 成熟女声' },
  { id: 'zh-CN-XiaoruiNeural', label: '晓睿 · 清脆女声' },
  { id: 'zh-CN-XiaoshuangNeural', label: '晓双 · 童声' },
  { id: 'zh-CN-XiaoyanNeural', label: '晓颜 · 温柔女声' },
  { id: 'zh-CN-XiaoyouNeural', label: '晓悠 · 慵懒女声' },
  { id: 'zh-CN-YunfengNeural', label: '云枫 · 沉稳男声' },
  { id: 'zh-CN-YunhaoNeural', label: '云皓 · 磁性男声' },
  { id: 'zh-CN-YunjianNeural', label: '云健 · 活力男声' },
  { id: 'zh-CN-YunxiaNeural', label: '云夏 · 少年音' },
  { id: 'zh-CN-YunyeNeural', label: '云野 · 成熟男声' },
  { id: 'zh-CN-YunzeNeural', label: '云泽 · 温润男声' },
  { id: 'zh-CN-liaoning-XiaobeiNeural', label: '晓北 · 东北话女声' },
  { id: 'zh-CN-shaanxi-XiaoniNeural', label: '晓妮 · 陕西话女声' },
]

const rateOptions = [
  { value: '-20%', label: '很慢' },
  { value: '-10%', label: '慢' },
  { value: '+0%', label: '正常' },
  { value: '+10%', label: '快' },
  { value: '+20%', label: '很快' },
]

const pitchOptions = [
  { value: '-10Hz', label: '低沉' },
  { value: '+0Hz', label: '正常' },
  { value: '+10Hz', label: '明亮' },
]

function getVoiceLabel(id: string): string {
  const voice = voiceOptions.find(v => v.id === id)
  return voice?.label || id
}

function getRateLabel(value: string): string {
  const rate = rateOptions.find(r => r.value === value)
  return rate?.label || value
}

function getPitchLabel(value: string): string {
  const pitch = pitchOptions.find(p => p.value === value)
  return pitch?.label || value
}

function selectVoice(id: string) {
  voiceName.value = id
  voicePickerOpen.value = false
}

function selectRate(value: string) {
  voiceRate.value = value
  ratePickerOpen.value = false
}

function selectPitch(value: string) {
  voicePitch.value = value
  pitchPickerOpen.value = false
}

const activeFilter = ref('all')

const filters = [
  { value: 'all', label: '全部' },
  { value: 'video', label: '视频' },
  { value: 'image', label: '图片' },
]

const allTasks = computed(() => tasks.value || [])
const completedVideos = computed(() => allTasks.value.filter(t => t.status === 'completed'))

const filteredVideos = computed(() => {
  if (activeFilter.value === 'video') return completedVideos.value.filter(t => t.task_type !== 'image')
  if (activeFilter.value === 'image') return completedVideos.value.filter(t => t.task_type === 'image')
  return completedVideos.value
})

function loadLocalConfig() {
  chatKey.value = localStorage.getItem('yc_chat_key') || ''
  imageKey.value = localStorage.getItem('yc_image_key') || ''
  videoKey.value = localStorage.getItem('yc_video_key') || ''
  chatModel.value = localStorage.getItem('yc_chat_model') || 'agnes-3.0-flash'
  imageModel.value = localStorage.getItem('yc_image_model') || 'agnes-image-2.5-flash'
  videoModel.value = localStorage.getItem('yc_video_model') || 'agnes-video-2.5-flash'
  videoChatModel.value = localStorage.getItem('yc_video_chat_model') || 'agnes-video-2.5-flash'
  chatUrl.value = localStorage.getItem('yc_chat_url') || 'https://apihub.agnes-ai.cn/v1'
  imageUrl.value = localStorage.getItem('yc_image_url') || 'https://apihub.agnes-ai.cn/v1'
  videoUrl.value = localStorage.getItem('yc_video_url') || 'https://apihub.agnes-ai.cn/v1'
  watermarkEnabled.value = localStorage.getItem('yc_watermark') === 'true'
  voiceEnabled.value = localStorage.getItem('yc_voice') !== 'false'
  voiceName.value = localStorage.getItem('yc_voice_name') || 'zh-CN-XiaoxiaoNeural'
  voiceVolume.value = parseInt(localStorage.getItem('yc_voice_volume') || '90')
  voiceRate.value = localStorage.getItem('yc_voice_rate') || '+0%'
  voicePitch.value = localStorage.getItem('yc_voice_pitch') || '+0Hz'
}

async function saveApiConfig() {
  const keys = [
    { type: 'chat' as const, key: chatKey.value.trim() },
    { type: 'image' as const, key: imageKey.value.trim() },
    { type: 'video' as const, key: videoKey.value.trim() },
  ].filter(k => k.key)

  if (!keys.length) {
    showToast('请输入至少一个 API Key', 2000)
    return
  }
  showToast('保存中...', 60000)

  let savedCount = 0
  let lastErr = ''
  try {
    for (const { type, key } of keys) {
      const res = await api.addUserKey(type, key)
      if (res?.ok) {
        savedCount++
        // 服务端已加密/保存到配置，清掉本地明文 Key 缓存（避免 XSS 读取与冗余）
        localStorage.removeItem('yc_' + type + '_key')
      } else {
        lastErr = formatDetail(res?.detail, '保存失败')
      }
    }
  } catch (e: any) {
    lastErr = e?.message || '网络连接失败'
  }

  if (savedCount > 0) {
    try {
      const usage = useUsage()
      await usage.unlock()
    } catch {
      // 静默失败
    }
    // 同步清理历史遗留明文 Key
    for (const t of ['chat', 'image', 'video']) localStorage.removeItem('yc_' + t + '_key')
    showApiSheet.value = false
    showToast(savedCount === keys.length ? '已保存' : `部分保存成功（${savedCount}/${keys.length}）`, 2000)
  } else {
    showToast(lastErr || '保存失败，请检查 Key', 3000)
  }
}

async function saveModelConfig() {
  let res: any
  try {
    res = await api.saveModels({
      text: chatModel.value.trim(),
      image: imageModel.value.trim(),
      video: videoModel.value.trim(),
      video_chat: videoModel.value.trim(),
    })
  } catch (e: any) {
    showToast(e?.message || '模型配置保存失败，请检查网络', 2500)
    return
  }
  try {
    const form = new FormData()
    form.append('minutes', String(queueBudget.value || 0))
    await api.apiFetch(api.API_BASE + '/config/queue-budget', { method: 'POST', body: form })
  } catch {
    // 静默失败，不影响模型保存
  }
  if (res.ok) {
    localStorage.setItem('yc_chat_model', chatModel.value.trim())
    localStorage.setItem('yc_image_model', imageModel.value.trim())
    localStorage.setItem('yc_video_model', videoModel.value.trim())
    localStorage.setItem('yc_video_chat_model', videoModel.value.trim())
    window.dispatchEvent(new CustomEvent('yc-models-changed', {
      detail: {
        text: chatModel.value.trim(),
        image: imageModel.value.trim(),
        video: videoModel.value.trim(),
      },
    }))
    showToast('模型配置已保存', 2000)
    showModelSheet.value = false
  } else {
    showToast(formatDetail(res?.detail, '模型配置保存失败'), 2500)
  }
}

function formatDetail(d: any, fallback: string): string {
  if (!d) return fallback
  if (typeof d === 'string') return d
  if (Array.isArray(d)) return d.map((x) => (typeof x === 'object' && x?.msg ? x.msg : String(x))).join('；') || fallback
  try { return JSON.stringify(d) } catch { return fallback }
}

async function saveUrlConfig() {
  // 保存到后端配置（三类独立 Base URL，通用 OpenAI 兼容 API）；后端校验失败时给出具体原因
  try {
    const res = await api.apiFetch(api.API_BASE + '/config/base-url', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        text: chatUrl.value.trim(),
        image: imageUrl.value.trim(),
        video: videoUrl.value.trim(),
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok || data?.ok === false) {
      showToast(formatDetail(data?.detail, '地址配置无效，请检查 URL'), 3000)
      return
    }
    if (data?.base_urls) {
      chatUrl.value = data.base_urls.text || chatUrl.value
      imageUrl.value = data.base_urls.image || imageUrl.value
      videoUrl.value = data.base_urls.video || videoUrl.value
    }
    localStorage.setItem('yc_chat_url', chatUrl.value)
    localStorage.setItem('yc_image_url', imageUrl.value)
    localStorage.setItem('yc_video_url', videoUrl.value)
    showUrlSheet.value = false
    showToast('地址配置已保存', 2000)
  } catch {
    showToast('网络异常，地址保存失败', 2500)
  }
}

async function loadBaseUrlsFromServer() {
  try {
    const res = await api.apiFetch(api.API_BASE + '/config')
    const data = await res.json()
    if (data?.base_urls) {
      const b = data.base_urls
      if (b.text) {
        chatUrl.value = b.text
        localStorage.setItem('yc_chat_url', b.text)
      }
      if (b.image) {
        imageUrl.value = b.image
        localStorage.setItem('yc_image_url', b.image)
      }
      if (b.video) {
        videoUrl.value = b.video
        localStorage.setItem('yc_video_url', b.video)
      }
    }
  } catch {
    // 后端不可用时保留本地配置
  }
}

function saveVoiceConfig() {
  localStorage.setItem('yc_voice_name', voiceName.value)
  localStorage.setItem('yc_voice_volume', String(voiceVolume.value))
  localStorage.setItem('yc_voice_rate', voiceRate.value)
  localStorage.setItem('yc_voice_pitch', voicePitch.value)
  showVoiceSheet.value = false
  showToast('语音设置已保存', 2000)
}

async function toggleWatermarkHandler() {
  localStorage.setItem('yc_watermark', String(watermarkEnabled.value))
  try {
    await api.setWatermark(watermarkEnabled.value)
  } catch {
    // 静默失败
  }
  showToast(watermarkEnabled.value ? '水印已开启' : '水印已关闭', 1500)
}

function toggleVoice() {
  localStorage.setItem('yc_voice', String(voiceEnabled.value))
  showToast(voiceEnabled.value ? '语音已开启' : '语音已关闭', 1500)
}

function openVideoManager() {
  showVideoManager.value = true
  loadTaskList()
}

function openTaskList() {
  showTaskList.value = true
  loadTaskList()
}

function goCreate() {
  showVideoManager.value = false
  showTaskList.value = false
  window.dispatchEvent(new CustomEvent('yc-switch-tab', { detail: { tab: 'studio' } }))
}

function openTaskDetail(taskId: string) {
  showTaskList.value = false
  location.hash = '#/progress/' + encodeURIComponent(taskId)
  window.dispatchEvent(new Event('hashchange'))
}

// 任务列表接口已下发短时媒体凭据 media_token（归属本人的任务必需）
function mediaUrl(task: any): string {
  return taskMediaUrl(task?.task_id || '', task?.task_type, task?.media_token)
}

function previewMedia(task: any) {
  const url = mediaUrl(task)
  window.open(url, '_blank')
}

function copyMediaUrl(task: any) {
  const url = mediaUrl(task)
  navigator.clipboard.writeText(url).then(() => showToast('链接已复制', 1500)).catch(() => showToast('复制失败', 1500))
}

async function deleteTaskDirect(task: any) {
  const ok = await deleteTaskById(task.task_id)
  if (ok) {
    showToast('已删除', 1500)
  }
  await loadTaskList()
}

function openDescriptionManager() {
  showDescPassword.value = true
  descPassword.value = ''
}

function isAdminAuthError(detail: any): boolean {
  const text = String(detail || '')
  return text.includes('管理员权限') || text.includes('管理员令牌') || text.includes('未授权') || text.includes('管理员登录已过期')
}

async function confirmDescPassword() {
  const pwd = descPassword.value
  if (!pwd) {
    showToast('请输入管理员密码', 1500)
    return
  }
  if (descUnlocking.value) return
  descUnlocking.value = true
  try {
    const res = await api.adminLogin(pwd)
    if (res.ok) {
      showDescPassword.value = false
      showDescriptionManager.value = true
      descPassword.value = ''
      loadReviewItems()
    } else {
      showToast(res.detail || '密码错误', 2500)
    }
  } finally {
    descUnlocking.value = false
  }
}

async function loadReviewItems() {
  try {
    const listRes = await api.getNegativeReviewList()
    if (listRes?.items) {
      reviewItems.value = listRes.items
    } else if (isAdminAuthError(listRes?.detail)) {
      showDescriptionManager.value = false
      showToast('管理员会话已过期，请重新验证密码', 2500)
    } else if (listRes?.detail) {
      showToast(formatDetail(listRes.detail, '加载失败'), 2500)
    }
  } catch {
    showToast('网络异常，被踩列表加载失败', 2000)
  }
}

function loadDescription() {
  const word = descWord.value.trim()
  if (!word) return
  api.getAllDescriptions().then((res: any) => {
    if (res?.ok && res.items) {
      descText.value = res.items[word] || ''
    }
  }).catch(() => { /* 忽略读取失败 */ })
}

function searchDescriptions() {
  if (searchDescTimer) clearTimeout(searchDescTimer)
  const q = descWord.value.trim()
  if (!q) {
    searchResults.value = []
    return
  }
  searchDescTimer = setTimeout(() => {
    api.searchDescriptions(q)
      .then((res: any) => {
        if (res?.ok && descWord.value.trim() === q) {
          searchResults.value = res.items || []
        }
      })
      .catch(() => { /* 忽略网络抖动 */ })
  }, 220)
}

function selectSearchResult(item: any) {
  descWord.value = item.word
  descText.value = item.description || ''
  searchResults.value = []
}

async function saveDescription() {
  const word = descWord.value.trim()
  const desc = descText.value.trim()
  if (!word || !desc) {
    showToast('请填写完整', 1500)
    return
  }
  if (descBusy.value) return
  descBusy.value = true
  try {
    const res = await api.saveDescription(word, desc)
    if (res?.ok) {
      showToast('已保存', 2000)
      searchDescriptions()
    } else {
      if (isAdminAuthError(res?.detail)) showDescriptionManager.value = false
      showToast(formatDetail(res?.detail, '保存失败'), 2500)
    }
  } catch {
    showToast('网络异常，保存失败', 2000)
  } finally {
    descBusy.value = false
  }
}

async function confirmAddDescription() {
  const word = newDescWord.value.trim()
  const desc = newDescText.value.trim()
  if (!word || !desc) {
    showToast('请填写完整', 1500)
    return
  }
  if (descBusy.value) return
  descBusy.value = true
  try {
    const res = await api.saveDescription(word, desc)
    if (res?.ok) {
      showToast('添加成功', 2000)
      showAddDescSheet.value = false
      newDescWord.value = ''
      newDescText.value = ''
      searchDescriptions()
    } else {
      if (isAdminAuthError(res?.detail)) {
        showAddDescSheet.value = false
        showDescriptionManager.value = false
      }
      showToast(formatDetail(res?.detail, '添加失败'), 2500)
    }
  } catch {
    showToast('网络异常，添加失败', 2000)
  } finally {
    descBusy.value = false
  }
}

async function deleteDescriptionByWord(word: string) {
  if (descBusy.value) return
  descBusy.value = true
  try {
    const res = await api.deleteDescription(word)
    if (res?.ok) {
      showToast('已删除', 2000)
      if (descWord.value.trim() === word) descText.value = ''
      searchDescriptions()
    } else {
      if (isAdminAuthError(res?.detail)) showDescriptionManager.value = false
      showToast(formatDetail(res?.detail, '删除失败'), 2500)
    }
  } catch {
    showToast('网络异常，删除失败', 2000)
  } finally {
    descBusy.value = false
  }
}

function fillDescFromReview(item: any) {
  descWord.value = item.word
  descText.value = item.issues?.[0]?.english || ''
  searchResults.value = []
  loadDescription()
}

async function handleReviewDelete(item: any) {
  try {
    const res = await api.negativeReviewDelete(item.word)
    if (res?.ok) {
      showToast('已删除', 1500)
      loadReviewItems()
    } else {
      if (isAdminAuthError(res?.detail)) showDescriptionManager.value = false
      showToast(formatDetail(res?.detail, '删除失败'), 2000)
    }
  } catch {
    showToast('网络异常，删除失败', 2000)
  }
}

async function handleLogin() {
  if (!loginUsername.value.trim() || !loginPassword.value) {
    showToast('请输入用户名和密码', 2000)
    return
  }
  try {
    const res = await api.login(loginUsername.value.trim(), loginPassword.value)
    if (res.ok) {
      localStorage.setItem('yc_token', res.token)
      localStorage.setItem('yc_username', res.username)
      localStorage.setItem('yc_nickname', res.nickname || res.username)
      currentUser.value = res.username
      currentNickname.value = res.nickname || res.username
      showLoginSheet.value = false
      showToast('登录成功', 2000)
    } else {
      showToast(formatDetail(res.detail, '登录失败'), 2500)
    }
  } catch {
    showToast('登录失败', 2000)
  }
}

async function handleRegister() {
  if (!registerUsername.value.trim() || !registerPassword.value) {
    showToast('请输入用户名和密码', 2000)
    return
  }
  const pwdLen = registerPassword.value.length
  if (pwdLen < 8 || pwdLen > 128) {
    showToast('密码长度需为 8-128 位', 2000)
    return
  }
  if (!/^[\w\-\u4e00-\u9fff]{2,32}$/.test(registerUsername.value.trim())) {
    showToast('用户名需为 2-32 位字母、数字、中文、下划线或短横线', 2500)
    return
  }
  try {
    const res = await api.register(registerUsername.value.trim(), registerPassword.value, registerNickname.value.trim())
    if (res?.ok) {
      showRegisterSheet.value = false
      if (res.token) {
        // 后端注册成功直接签发 token，自动完成登录
        localStorage.setItem('yc_token', res.token)
        localStorage.setItem('yc_username', res.username)
        localStorage.setItem('yc_nickname', res.nickname || res.username)
        currentUser.value = res.username
        currentNickname.value = res.nickname || res.username
        registerPassword.value = ''
        showToast('注册成功，已自动登录', 2000)
      } else {
        showToast('注册成功，请登录', 2000)
        loginUsername.value = registerUsername.value
        showLoginSheet.value = true
      }
    } else {
      showToast(formatDetail(res?.detail, '注册失败'), 3000)
    }
  } catch {
    showToast('网络异常，注册失败', 2000)
  }
}

async function handleUpdateNickname() {
  if (!newNickname.value.trim()) {
    showToast('请输入昵称', 2000)
    return
  }
  try {
    const res = await api.updateNickname(newNickname.value.trim())
    if (res.ok) {
      localStorage.setItem('yc_nickname', res.nickname)
      currentNickname.value = res.nickname
      showNicknameSheet.value = false
      showToast('昵称已更新', 2000)
    } else {
      showToast(res.detail || '修改失败', 2000)
    }
  } catch {
    showToast('修改失败', 2000)
  }
}

async function handleLogout() {
  try { await api.logout() } catch { /* 网络异常也继续清理本地登录态 */ }
  localStorage.removeItem('yc_token')
  localStorage.removeItem('yc_username')
  localStorage.removeItem('yc_nickname')
  api.clearAdminToken()
  currentUser.value = null
  currentNickname.value = null
  showToast('已退出', 1500)
}

onMounted(() => {
  loadLocalConfig()
  loadBaseUrlsFromServer()
  loadQueueBudget()
  loadTaskList()
})
</script>

<style scoped>
.yc-profile {
  height: 100%;
  overflow-y: auto;
  padding: 20px;
  max-width: 860px;
  margin: 0 auto;
}

.yc-profile-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 30px 20px 26px;
  margin-bottom: 24px;
  border-radius: 22px;
  background:
    radial-gradient(420px 180px at 50% -20%, rgba(122, 155, 122, 0.18), transparent 70%),
    var(--yc-card);
  overflow: hidden;
}

.yc-profile-avatar {
  width: 72px;
  height: 72px;
  border-radius: 50%;
  background: linear-gradient(135deg, rgba(122, 155, 122, 0.26), rgba(122, 155, 122, 0.08));
  border: 2px solid rgba(122, 155, 122, 0.42);
  box-shadow: 0 0 0 6px rgba(122, 155, 122, 0.08), 0 10px 24px rgba(0, 0, 0, 0.18);
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--yc-brand);
}

.yc-profile-name { font-size: 21px; font-weight: 700; color: var(--yc-text-primary); letter-spacing: 0.02em; display: inline-flex; align-items: center; gap: 8px; }
.yc-edit-nickname-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  min-height: 0;
  padding: 0;
  border-radius: 9px;
  border: 1px solid var(--yc-border);
  background: var(--yc-surface);
  color: var(--yc-text-secondary);
  cursor: pointer;
  flex-shrink: 0;
}
.yc-edit-nickname-btn:hover { color: var(--yc-brand); border-color: var(--yc-brand); }
.yc-profile-email { font-size: 13px; color: var(--yc-text-tertiary); }

.yc-profile-stats {
  display: flex;
  gap: 12px;
  margin-top: 14px;
  width: 100%;
  justify-content: center;
}
.yc-login-btns { display: flex; gap: 8px; margin-top: 8px; }
.yc-login-btn {
  padding: 8px 20px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 500;
  min-height: 40px;
  cursor: pointer;
  background: var(--yc-surface);
  border: 1px solid var(--yc-border);
  color: var(--yc-text-secondary);
}
.yc-login-btn:hover { border-color: var(--yc-brand); color: var(--yc-brand-light); }
.yc-login-btn--solid {
  background: var(--yc-gradient-brand);
  color: #FFFFFF;
  border-color: transparent;
  box-shadow: 0 4px 14px rgba(122, 155, 122, 0.28);
}
.yc-logout-btn {
  padding: 6px 16px;
  border-radius: 999px;
  font-size: 12px;
  color: var(--yc-text-tertiary);
  background: var(--yc-surface);
  border: 1px solid var(--yc-border);
  cursor: pointer;
  min-height: 36px;
  margin-top: 4px;
}

.yc-profile-stat {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 12px 20px;
  background: color-mix(in srgb, var(--yc-surface) 86%, transparent);
  border: 1px solid var(--yc-border);
  border-radius: 16px;
  flex: 1;
  max-width: 160px;
  cursor: pointer;
  font-family: inherit;
  min-height: 76px;
  transition: transform 220ms var(--yc-ease-out), border-color 220ms var(--yc-ease), background-color 220ms var(--yc-ease);
}
.yc-profile-stat:hover {
  transform: translateY(-2px);
  border-color: var(--yc-border-hover);
  background: var(--yc-brand-soft);
}

.yc-profile-stat-value { font-size: 25px; font-weight: 700; color: var(--yc-brand-light); line-height: 1.2; }
[data-theme="light"] .yc-profile-stat-value { color: var(--yc-brand); }
.yc-profile-stat-label { font-size: 12px; color: var(--yc-text-tertiary); }

.yc-profile-settings { display: flex; flex-direction: column; gap: 20px; }
.yc-profile-group { display: flex; flex-direction: column; gap: 10px; margin-bottom: 4px; }
.yc-profile-group-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--yc-text-tertiary);
  letter-spacing: 0.12em;
  padding-left: 4px;
}

.yc-profile-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }

.yc-profile-setting-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 11px 14px;
  background: color-mix(in srgb, var(--yc-card) 90%, transparent);
  border: 1px solid var(--yc-border);
  border-radius: 14px;
  cursor: pointer;
  min-height: 60px;
  transition: border-color 200ms var(--yc-ease), background-color 200ms var(--yc-ease), transform 200ms var(--yc-ease-out), box-shadow 200ms var(--yc-ease);
}
.yc-profile-setting-card:hover {
  border-color: var(--yc-border-hover);
  background: var(--yc-card-hover);
  transform: translateY(-1px);
  box-shadow: var(--yc-shadow-1);
}

.yc-profile-grid .yc-profile-setting-arrow { margin-left: auto; }
.yc-profile-grid .yc-switch { margin-left: auto; }

.yc-profile-lang-arrow {
  margin-left: auto;
  color: var(--yc-text-secondary);
  flex-shrink: 0;
}

.yc-profile-setting-icon {
  width: 36px;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 10px;
  background: rgba(122, 155, 122, 0.1);
  color: var(--yc-brand);
  flex-shrink: 0;
}
.yc-profile-setting-icon svg { stroke-width: 1.75; }

.yc-profile-setting-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.yc-profile-setting-name { font-size: 14px; font-weight: 500; color: var(--yc-text-primary); }
.yc-profile-setting-desc {
  font-size: 12px;
  color: var(--yc-text-tertiary);
  line-height: 1.4;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.yc-profile-setting-arrow { color: var(--yc-text-tertiary); flex-shrink: 0; }

.yc-profile-lang-select {
  padding: 6px 10px;
  border: 1px solid var(--yc-border);
  border-radius: var(--yc-radius-sm);
  background: var(--yc-surface);
  color: var(--yc-text-primary);
  font-size: 12px;
  cursor: pointer;
  outline: none;
  transition: border-color var(--yc-dur) var(--yc-ease);
}

.yc-profile-lang-select:focus {
  border-color: var(--yc-brand);
}

.yc-profile-lang-select option {
  background: var(--yc-card);
  color: var(--yc-text-primary);
}

.yc-profile-version {
  text-align: center;
  padding: 24px 0;
  font-size: 12px;
  color: var(--yc-text-tertiary);
}

/* 弹窗 */
.yc-video-manager-overlay {
  position: fixed;
  inset: 0;
  background: var(--yc-bg);
  z-index: 300;
  display: flex;
  flex-direction: column;
}

.yc-video-manager {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.yc-video-manager-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--yc-border);
  flex-shrink: 0;
}

.yc-video-manager-back {
  width: 44px;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  color: var(--yc-text-tertiary);
}

.yc-video-manager-title { flex: 1; font-size: 18px; font-weight: 600; color: var(--yc-text-primary); }
.yc-video-manager-count { font-size: 13px; color: var(--yc-text-tertiary); }

.yc-video-filter {
  display: flex;
  gap: 8px;
  padding: 12px 16px;
  flex-shrink: 0;
  border-bottom: 1px solid var(--yc-border);
}

.yc-video-filter-btn {
  padding: 6px 16px;
  border-radius: 20px;
  background: var(--yc-surface);
  border: 1px solid var(--yc-border);
  color: var(--yc-text-tertiary);
  font-size: 13px;
  cursor: pointer;
  min-height: 44px;
}

.yc-video-filter-btn--active {
  background: var(--yc-brand);
  color: #FFFFFF;
  border-color: var(--yc-brand);
}

.yc-video-manager-content { flex: 1; overflow-y: auto; padding: 16px; }

.yc-video-manager-empty {
  text-align: center;
  color: var(--yc-text-tertiary);
  padding: 40px 0;
  font-size: 14px;
}

.yc-video-manager-empty-btn {
  margin-top: 16px;
  padding: 10px 24px;
  border-radius: 999px;
  background: var(--yc-brand);
  color: #FFFFFF;
  font-size: 14px;
  cursor: pointer;
  min-height: 44px;
}

.yc-video-manager-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
}

.yc-video-manager-card {
  background: var(--yc-card);
  border: 1px solid var(--yc-border);
  border-radius: 12px;
  overflow: hidden;
}

.yc-video-manager-preview {
  position: relative;
  aspect-ratio: 16 / 9;
  background: #000;
  cursor: pointer;
}

.yc-video-manager-thumb {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.yc-video-manager-info {
  padding: 8px 12px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.yc-video-manager-name {
  font-size: 13px;
  font-weight: 500;
  color: var(--yc-text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.yc-video-manager-meta { font-size: 11px; color: var(--yc-text-tertiary); }

.yc-video-manager-actions {
  display: flex;
  gap: 8px;
  padding: 0 12px 12px;
  flex-wrap: wrap;
}

.yc-video-manager-btn {
  padding: 6px 14px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
  text-decoration: none;
  min-height: 36px;
  display: inline-flex;
  align-items: center;
  cursor: pointer;
}

.yc-video-manager-btn--solid {
  background: var(--yc-brand);
  color: #FFFFFF;
}

.yc-video-manager-btn--green {
  background: rgba(122, 155, 122, 0.12);
  color: var(--yc-brand);
}

.yc-video-manager-btn--orange {
  background: rgba(232, 146, 90, 0.12);
  color: #E8925A;
}

/* 任务列表 */
.yc-task-list { display: flex; flex-direction: column; gap: 8px; }

.yc-task-list-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  background: var(--yc-card);
  border: 1px solid var(--yc-border);
  border-radius: 12px;
  cursor: pointer;
}

.yc-task-list-info { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }

.yc-task-list-name {
  font-size: 14px;
  font-weight: 500;
  color: var(--yc-text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.yc-task-list-meta { font-size: 12px; color: var(--yc-text-tertiary); }

.yc-task-list-status {
  font-size: 12px;
  font-weight: 500;
  padding: 4px 12px;
  border-radius: 999px;
  flex-shrink: 0;
}

.yc-task-list-delete {
  padding: 6px 14px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
  background: rgba(232, 146, 90, 0.12);
  color: #E8925A;
  min-height: 36px;
  flex-shrink: 0;
  cursor: pointer;
}

.yc-task-list-status--completed { background: rgba(122, 155, 122, 0.15); color: var(--yc-brand); }
.yc-task-list-status--running { background: rgba(122, 155, 122, 0.15); color: var(--yc-brand); }
.yc-task-list-status--queued { background: rgba(232, 146, 90, 0.12); color: #E8925A; }
.yc-task-list-status--failed { background: rgba(232, 146, 90, 0.12); color: #E8925A; }
.yc-task-list-status--pending { background: rgba(232, 146, 90, 0.12); color: #E8925A; }

/* Sheet */
.yc-sheet-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.6);
  z-index: 400;
  display: flex;
  align-items: flex-end;
  justify-content: center;
}

.yc-sheet {
  width: 100%;
  max-width: 600px;
  max-height: 80vh;
  background: var(--yc-card);
  border-radius: 20px 20px 0 0;
  border: 1px solid var(--yc-border);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.yc-sheet-handle {
  width: 36px;
  height: 4px;
  background: var(--yc-surface);
  border-radius: 999px;
  margin: 12px auto;
  flex-shrink: 0;
}

.yc-sheet-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--yc-text-primary);
  padding: 0 20px 12px;
  flex-shrink: 0;
}

.yc-sheet-content {
  flex: 1;
  overflow-y: auto;
  padding: 0 20px 20px;
}

.yc-config-form { display: flex; flex-direction: column; gap: 16px; }
.yc-config-field { display: flex; flex-direction: column; gap: 8px; }
.yc-config-field label { font-size: 13px; font-weight: 500; color: var(--yc-text-secondary); }
.yc-config-field input,
.yc-config-field textarea {
  padding: 12px;
  border-radius: 12px;
  background: var(--yc-input-bg);
  border: 1px solid var(--yc-border);
  color: var(--yc-text-primary);
  font-size: 14px;
  font-family: inherit;
  min-height: 48px;
  outline: none;
  width: 100%;
}

/* 搜索框 */
.yc-search-wrapper {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 14px;
  background: var(--yc-input-bg);
  border: 1px solid var(--yc-border);
  border-radius: 999px;
  min-height: 48px;
  color: var(--yc-text-tertiary);
}

.yc-search-wrapper input {
  flex: 1;
  background: transparent;
  border: none;
  outline: none;
  color: var(--yc-text-primary);
  font-size: 14px;
  font-family: inherit;
  min-height: 48px;
}

/* 添加新词按钮 */
.yc-add-desc-btn {
  width: 100%;
  padding: 10px;
  border-radius: 999px;
  background: rgba(122, 155, 122, 0.12);
  color: var(--yc-brand);
  font-size: 14px;
  font-weight: 500;
  min-height: 44px;
  margin-top: 8px;
}

/* 搜索结果滑动列表 */
.yc-search-results {
  display: flex;
  flex-direction: column;
  gap: 4px;
  max-height: 200px;
  overflow-y: auto;
}

.yc-search-result-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  background: var(--yc-surface);
  border-radius: 8px;
  color: var(--yc-text-primary);
  font-size: 14px;
  cursor: pointer;
  min-height: 40px;
  text-align: left;
}

.yc-search-result-delete {
  width: 32px;
  height: 32px;
  min-height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  color: var(--yc-text-tertiary);
  flex-shrink: 0;
}

.yc-range-slider {
  -webkit-appearance: none;
  appearance: none;
  width: 100%;
  height: 6px;
  background: var(--yc-surface);
  border-radius: 999px;
  outline: none;
  min-height: 6px;
  padding: 0;
  cursor: pointer;
}

.yc-range-slider::-webkit-slider-thumb {
  -webkit-appearance: none;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: var(--yc-brand);
  cursor: pointer;
  border: 2px solid #FFFFFF;
}

.yc-picker-trigger {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 12px 16px;
  border-radius: 12px;
  background: var(--yc-input-bg);
  border: 1px solid var(--yc-border);
  color: var(--yc-text-primary);
  font-size: 14px;
  cursor: pointer;
  min-height: 48px;
  width: 100%;
  font-family: inherit;
}

.yc-key-input-wrapper { position: relative; display: flex; align-items: center; }
.yc-key-input-wrapper input { flex: 1; }
.yc-key-toggle {
  position: absolute;
  right: 8px;
  width: 44px;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: transparent;
  border: none;
  color: var(--yc-text-tertiary);
  cursor: pointer;
}

.yc-config-save {
  padding: 12px;
  border-radius: 999px;
  background: var(--yc-brand);
  color: #FFFFFF;
  font-weight: 600;
  min-height: 48px;
}

.yc-model-chips { display: flex; flex-wrap: wrap; gap: 6px; }
.yc-model-chip {
  padding: 6px 12px;
  border-radius: 999px;
  border: 1px solid var(--yc-border);
  background: transparent;
  color: var(--yc-text-secondary);
  font-size: 12.5px;
  cursor: pointer;
}
.yc-model-chip.active {
  background: var(--yc-brand);
  border-color: var(--yc-brand);
  color: #FFFFFF;
}

/* 审核列表 */
.yc-review-list { display: flex; flex-direction: column; gap: 12px; }
.yc-review-item { padding: 14px; background: var(--yc-surface); border: 1px solid var(--yc-border); border-radius: 12px; }
.yc-review-item-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
.yc-review-item-word { font-size: 15px; font-weight: 600; color: var(--yc-text-primary); }
.yc-review-item-count {
  font-size: 12px;
  color: #E8925A;
  background: rgba(232, 146, 90, 0.1);
  padding: 4px 10px;
  border-radius: 999px;
}
.yc-review-item-prompt { font-size: 13px; color: var(--yc-text-secondary); line-height: 1.5; margin-bottom: 12px; }
.yc-review-issue { margin-bottom: 4px; }
.yc-review-issue-label { font-weight: 500; color: var(--yc-text-primary); }
.yc-review-item-actions { display: flex; gap: 8px; }
.yc-review-btn { flex: 1; padding: 8px; border-radius: 999px; font-size: 13px; min-height: 40px; cursor: pointer; }
.yc-review-btn--green { background: rgba(122, 155, 122, 0.12); color: var(--yc-brand); }
.yc-review-btn--orange { background: rgba(232, 146, 90, 0.12); color: #E8925A; }

@media (max-width: 600px) {
  .yc-profile-grid { grid-template-columns: 1fr; }
  .yc-video-manager-grid { grid-template-columns: 1fr; }
}

.yc-switch {
  position: relative;
  display: inline-block;
  width: 44px;
  height: 24px;
  flex-shrink: 0;
  cursor: pointer;
}
.yc-switch input {
  opacity: 0;
  width: 0;
  height: 0;
  position: absolute;
}
.yc-switch-track {
  position: absolute;
  inset: 0;
  background: var(--yc-border);
  border-radius: 999px;
  transition: all 0.2s ease;
}
.yc-switch-track::before {
  content: "";
  position: absolute;
  width: 20px;
  height: 20px;
  left: 2px;
  top: 2px;
  background: #fff;
  border-radius: 50%;
  transition: all 0.2s ease;
  box-shadow: 0 1px 3px rgba(0,0,0,0.2);
}
.yc-switch input:checked + .yc-switch-track {
  background: var(--yc-brand);
}
.yc-switch input:checked + .yc-switch-track::before {
  transform: translateX(20px);
}
</style>
