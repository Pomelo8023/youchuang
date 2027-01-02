<template>
  <div class="yc-studio">
    <div class="yc-studio-header">
      <div class="yc-studio-header-left">
        <h2 class="yc-studio-title">创作台</h2>
        <p class="yc-studio-subtitle">选择模式，开始创作</p>
      </div>
      <button type="button" class="yc-studio-drama-btn" @click="openDramaPage">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
          <path d="M20.2 6 3 11l-.9-2.4c-.3-1.1.3-2.2 1.3-2.5l13.5-4c1.1-.3 2.2.3 2.5 1.3Z"/>
          <path d="m6.2 5.3 3.1 3.9"/>
          <path d="m12.4 3.4 3.1 4"/>
          <path d="M3 11h18v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>
        </svg>
        短剧
      </button>
    </div>

    <div class="yc-studio-content">
    <div class="yc-studio-quick-actions">
      <button type="button" class="yc-studio-task-list-btn" @click="openTaskList">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/>
          <path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/>
          <path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/>
        </svg>
        任务列表
        <span v-if="runningTasks.length > 0" class="yc-studio-task-badge">{{ runningTasks.length }}</span>
      </button>

      <button type="button" class="yc-studio-task-list-btn" @click="presetOpen = true">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z"/>
          <circle cx="13.5" cy="6.5" r="0.8" fill="currentColor"/>
          <circle cx="17.5" cy="10.5" r="0.8" fill="currentColor"/>
          <circle cx="8.5" cy="7.5" r="0.8" fill="currentColor"/>
          <circle cx="6.5" cy="12.5" r="0.8" fill="currentColor"/>
        </svg>
        风格预设
      </button>

      <button type="button" class="yc-studio-task-list-btn" @click="showGallery = true">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="3" width="18" height="18" rx="3"/>
          <circle cx="9" cy="9" r="2"/>
          <path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>
        </svg>
        画廊
      </button>
    </div>

    <div v-if="hotTags.length > 0" class="yc-studio-hot-tags">
      <button v-for="tag in hotTags" :key="tag" type="button" class="yc-studio-hot-tag" @click="fillTag(tag)">{{ tag }}</button>
    </div>

    <div class="yc-studio-mode-tabs">
      <button v-for="mode in modes" :key="mode.type" type="button" class="yc-studio-mode-tab" :class="{ 'yc-studio-mode-tab--active': activeMode === mode.type }" @click="activeMode = mode.type">{{ mode.label }}</button>
    </div>

    <!-- 视频模型选择（仅视频模式显示） -->
    <div v-if="isVideoMode" class="yc-video-model-box">
      <template v-if="paidVideoModel">
        <div class="yc-video-model-head">
          <span class="yc-video-model-title">视频模型</span>
          <span class="yc-video-model-badge is-available">付费模型</span>
        </div>
        <div class="yc-video-model-paid">
          <span class="yc-video-model-name">{{ videoCaps.display_name || paidVideoModel }}</span>
          <span class="yc-video-model-desc">当前使用设置页选择的第三方模型（{{ paidVideoModel }}），直接提交到付费网关，不参与 Agnes 2.0 / 2.5 排队调度。</span>
        </div>
        <p class="yc-video-model-note">{{ videoCaps.notes || '按当前模型能力显示可用参数，可随时在「设置 → 供应商与付费模型」切换回免费模型。' }}</p>
        <p v-if="videoCaps.price_per_second !== null && videoCaps.price_per_second !== undefined" class="yc-video-model-note">
          参考价：{{ videoCaps.price_per_second > 0 ? `¥${videoCaps.price_per_second}/秒` : '免费' }}（仅估算，实际以供应商账单为准）
        </p>
      </template>
      <template v-else>
      <div class="yc-video-model-head">
        <span class="yc-video-model-title">视频模型</span>
        <button type="button" class="yc-video-model-refresh" :disabled="videoModelProbing" @click="probeVideoModels">
          {{ videoModelProbing ? '检测中…' : '重新检测' }}
        </button>
      </div>
      <div class="yc-video-model-options">
        <button type="button" class="yc-video-model-option" :class="{ active: videoModelMode === 'smart' }" @click="selectVideoModelMode('smart')">
          <span class="yc-video-model-name">智能（推荐）</span>
          <span class="yc-video-model-desc">先探测 2.0，可用就直接出片；不可用则进入 2.5 排队，排队期间约每 3 分钟自动检测 2.0，恢复后自动切换</span>
        </button>
        <button type="button" class="yc-video-model-option" :class="{ active: videoModelMode === 'only25' }" @click="selectVideoModelMode('only25')">
          <span class="yc-video-model-name">
            Agnes Video 2.5 Flash
            <span class="yc-video-model-badge" :class="'is-' + getModelState('agnes-video-2.5-flash')">{{ getModelStateLabel('agnes-video-2.5-flash') }}</span>
          </span>
          <span class="yc-video-model-desc">免费主力通道；官方队列满时会一直挂着等（每 30~60 秒自动重试），可关闭页面稍后回来查看，也可随时在任务详情切换模型或取消</span>
        </button>
        <button type="button" class="yc-video-model-option" :class="{ active: videoModelMode === 'only20' }" @click="selectVideoModelMode('only20')">
          <span class="yc-video-model-name">
            Agnes Video 2.0
            <span class="yc-video-model-badge" :class="'is-' + getModelState('agnes-video-v2.0')">{{ getModelStateLabel('agnes-video-v2.0') }}</span>
          </span>
          <span class="yc-video-model-desc">老通道，时好时坏；可用时出片快，当前不可用时提交后会自动短重试，仍失败会提示改用 2.5 排队</span>
        </button>
      </div>
      <p class="yc-video-model-note">{{ videoModelNotice }}</p>
      </template>
    </div>

    <div class="yc-studio-mode-panel">
      <!-- 图片生成 -->
      <template v-if="activeMode === 'image'">
        <div class="yc-studio-form-content">
          <div class="yc-studio-form-field">
            <label>图片描述</label>
            <textarea v-model="imageForm.prompt" rows="4" placeholder="描述你想生成的图片"></textarea>
          </div>
          <div class="yc-studio-form-row">
            <div class="yc-studio-form-field" @click="openPicker('imageSize')">
              <label>尺寸档位</label>
              <div class="yc-picker-trigger"><span>{{ imageForm.size }}</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
            <div class="yc-studio-form-field" @click="openPicker('imageRatio')">
              <label>比例</label>
              <div class="yc-picker-trigger"><span>{{ imageForm.ratio }}</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
          </div>
          <div class="yc-studio-form-row">
            <div class="yc-studio-form-field" @click="openPicker('imageCount')">
              <label>生成数量</label>
              <div class="yc-picker-trigger"><span>{{ imageForm.count }} 张</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
            <div class="yc-studio-form-field" @click="openStylePicker('image')">
              <label>风格</label>
              <div class="yc-picker-trigger"><span>{{ getStyleLabel(imageForm.style) }}</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
          </div>
          <div class="yc-studio-form-field">
            <label>参考图（可选）</label>
            <button type="button" class="yc-upload-btn" @click="openImagePicker('image')">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
              上传图片
            </button>
            <div v-if="imageForm.refs.length > 0" class="yc-image-preview-list">
              <div v-for="(img, idx) in imageForm.refs" :key="idx" class="yc-image-preview-item">
                <img :src="getImagePreviewUrl(img)" class="yc-image-preview-thumb" alt="参考图" loading="lazy" @error="hideBrokenImage" /><button type="button" class="yc-image-preview-remove" aria-label="移除图片" title="移除图片" @click="removeImageRef(idx)"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
              </div>
            </div>
            <input ref="imageFileInput" type="file" accept="image/*" multiple class="yc-hidden-input" @change="handleImageRefs">
          </div>
          <button type="button" class="yc-studio-form-submit" :disabled="!imageForm.prompt.trim() || submitting" @click="submitImage"><span v-if="submitting" class="yc-spinner"></span>{{ submitting ? '生成中...' : '开始生成' }}</button>
        </div>
      </template>

      <!-- 简单视频 -->
      <template v-else-if="activeMode === 'simple'">
        <div class="yc-studio-form-content">
          <div class="yc-studio-form-field">
            <label>视频描述</label>
            <textarea v-model="simpleForm.prompt" rows="4" placeholder="用文字描述你想创作的视频"></textarea>
          </div>
          <div class="yc-studio-form-row">
            <div class="yc-studio-form-field" @click="openPicker('simpleDuration')">
              <label>时长</label>
              <div class="yc-picker-trigger"><span>{{ simpleForm.duration }} 秒</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
            <div class="yc-studio-form-field" @click="openPicker('simpleResolution')">
              <label>分辨率</label>
              <div class="yc-picker-trigger"><span>{{ getResolutionLabel(simpleForm.resolution) }}</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
          </div>
          <div class="yc-studio-form-row">
            <div class="yc-studio-form-field" @click="openPicker('simpleFrameRate')">
              <label>帧率</label>
              <div class="yc-picker-trigger"><span>{{ simpleForm.frameRate }} fps</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
            <div class="yc-studio-form-field" @click="openStylePicker('video')">
              <label>风格</label>
              <div class="yc-picker-trigger"><span>{{ getStyleLabel(simpleForm.style) }}</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
          </div>
          <div class="yc-studio-form-field">
            <label>参考图（可选）</label>
            <button type="button" class="yc-upload-btn" @click="openImagePicker('simple')">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
              上传图片
            </button>
            <div v-if="simpleForm.images.length > 0" class="yc-image-preview-list">
              <div v-for="(img, idx) in simpleForm.images" :key="idx" class="yc-image-preview-item">
                <img :src="getImagePreviewUrl(img)" class="yc-image-preview-thumb" alt="参考图" loading="lazy" @error="hideBrokenImage" /><button type="button" class="yc-image-preview-remove" aria-label="移除图片" title="移除图片" @click="removeSimpleImage(idx)"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
              </div>
            </div>
            <input ref="simpleFileInput" type="file" accept="image/*" multiple class="yc-hidden-input" @change="handleSimpleImages">
          </div>
          <button type="button" class="yc-studio-form-submit" :disabled="!simpleForm.prompt.trim() || submitting" @click="submitSimple"><span v-if="submitting" class="yc-spinner"></span>{{ submitting ? '创作中...' : '开始创作' }}</button>
        </div>
      </template>

      <!-- 图生视频 -->
      <template v-else-if="activeMode === 'i2v'">
        <div class="yc-studio-form-content">
          <div class="yc-studio-form-field">
            <label>参考图（必填）</label>
            <button type="button" class="yc-upload-btn" @click="openI2vImagePicker">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
              上传图片
            </button>
            <div v-if="i2vForm.image" class="yc-image-preview-list">
              <div class="yc-image-preview-item">
                <img :src="getImagePreviewUrl(i2vForm.image)" class="yc-image-preview-thumb" alt="参考图" loading="lazy" @error="hideBrokenImage" /><button type="button" class="yc-image-preview-remove" aria-label="移除图片" title="移除图片" @click="i2vForm.image = null"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
              </div>
            </div>
            <input ref="i2vFileInput" type="file" accept="image/*" class="yc-hidden-input" @change="handleI2vImage">
          </div>
          <div class="yc-studio-form-field">
            <label>动作描述</label>
            <textarea v-model="i2vForm.prompt" rows="3" placeholder="如：头发飘动、水流动、云飘过"></textarea>
          </div>
          <div class="yc-studio-form-row">
            <div class="yc-studio-form-field" @click="openPicker('flashDuration')">
              <label>时长</label>
              <div class="yc-picker-trigger"><span>{{ i2vForm.duration }} 秒</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
            <div class="yc-studio-form-field" @click="openPicker('flashRatio')">
              <label>宽高比</label>
              <div class="yc-picker-trigger"><span>{{ i2vForm.ratio }}</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
          </div>
          <div class="yc-studio-form-field" @click="openStylePicker('video')">
            <label>风格</label>
            <div class="yc-picker-trigger"><span>{{ getStyleLabel(i2vForm.style) }}</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
          </div>
          <button type="button" class="yc-studio-form-submit" :disabled="!i2vForm.image || !i2vForm.prompt.trim() || submitting" @click="submitI2v"><span v-if="submitting" class="yc-spinner"></span>{{ submitting ? '生成中...' : '开始生成' }}</button>
        </div>
      </template>

      <!-- 关键帧动画 -->
      <template v-else-if="activeMode === 'keyframe'">
        <div class="yc-studio-form-content">
          <div class="yc-studio-form-row">
            <div class="yc-studio-form-field">
              <label>首帧图（必填）</label>
              <button type="button" class="yc-upload-btn" @click="openKeyframeFirstPicker">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
                上传首帧
              </button>
              <div v-if="keyframeForm.firstFrame" class="yc-image-preview-list">
                <div class="yc-image-preview-item">
                  <img :src="getImagePreviewUrl(keyframeForm.firstFrame)" class="yc-image-preview-thumb" alt="首帧" loading="lazy" @error="hideBrokenImage" /><button type="button" class="yc-image-preview-remove" aria-label="移除图片" title="移除图片" @click="keyframeForm.firstFrame = null"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
                </div>
              </div>
              <input ref="keyframeFirstInput" type="file" accept="image/*" class="yc-hidden-input" @change="handleKeyframeFirst">
            </div>
            <div class="yc-studio-form-field">
              <label>尾帧图（必填）</label>
              <button type="button" class="yc-upload-btn" @click="openKeyframeLastPicker">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
                上传尾帧
              </button>
              <div v-if="keyframeForm.lastFrame" class="yc-image-preview-list">
                <div class="yc-image-preview-item">
                  <img :src="getImagePreviewUrl(keyframeForm.lastFrame)" class="yc-image-preview-thumb" alt="尾帧" loading="lazy" @error="hideBrokenImage" /><button type="button" class="yc-image-preview-remove" aria-label="移除图片" title="移除图片" @click="keyframeForm.lastFrame = null"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
                </div>
              </div>
              <input ref="keyframeLastInput" type="file" accept="image/*" class="yc-hidden-input" @change="handleKeyframeLast">
            </div>
          </div>
          <div class="yc-studio-form-field">
            <label>过渡描述</label>
            <textarea v-model="keyframeForm.prompt" rows="3" placeholder="如：白天到黑夜、春到秋、人物转身"></textarea>
          </div>
          <div class="yc-studio-form-row">
            <div class="yc-studio-form-field" @click="openPicker('flashDuration')">
              <label>时长</label>
              <div class="yc-picker-trigger"><span>{{ keyframeForm.duration }} 秒</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
            <div class="yc-studio-form-field" @click="openPicker('flashRatio')">
              <label>宽高比</label>
              <div class="yc-picker-trigger"><span>{{ keyframeForm.ratio }}</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
          </div>
          <button type="button" class="yc-studio-form-submit" :disabled="!keyframeForm.firstFrame || !keyframeForm.lastFrame || !keyframeForm.prompt.trim() || submitting" @click="submitKeyframe"><span v-if="submitting" class="yc-spinner"></span>{{ submitting ? '生成中...' : '开始生成' }}</button>
        </div>
      </template>

      <!-- 多参考图视频 -->
      <template v-else-if="activeMode === 'multiref'">
        <div class="yc-studio-form-content">
          <div class="yc-studio-form-field">
            <label>参考图（2-5 张，必填）</label>
            <button type="button" class="yc-upload-btn" @click="openMultiRefPicker">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
              上传图片
            </button>
            <div v-if="multirefForm.images.length > 0" class="yc-image-preview-list">
              <div v-for="(img, idx) in multirefForm.images" :key="idx" class="yc-image-preview-item">
                <img :src="getImagePreviewUrl(img)" class="yc-image-preview-thumb" alt="参考图" loading="lazy" @error="hideBrokenImage" /><button type="button" class="yc-image-preview-remove" aria-label="移除图片" title="移除图片" @click="removeMultiRefImage(idx)"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
              </div>
            </div>
            <input ref="multirefFileInput" type="file" accept="image/*" multiple class="yc-hidden-input" @change="handleMultiRefImages">
          </div>
          <div class="yc-studio-form-field">
            <label>画面描述</label>
            <textarea v-model="multirefForm.prompt" rows="3" placeholder="结合参考图描述画面"></textarea>
          </div>
          <div class="yc-studio-form-row">
            <div class="yc-studio-form-field" @click="openPicker('flashDuration')">
              <label>时长</label>
              <div class="yc-picker-trigger"><span>{{ multirefForm.duration }} 秒</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
            <div class="yc-studio-form-field" @click="openPicker('flashRatio')">
              <label>宽高比</label>
              <div class="yc-picker-trigger"><span>{{ multirefForm.ratio }}</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
          </div>
          <div class="yc-studio-form-field" @click="openStylePicker('video')">
            <label>风格</label>
            <div class="yc-picker-trigger"><span>{{ getStyleLabel(multirefForm.style) }}</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
          </div>
          <button type="button" class="yc-studio-form-submit" :disabled="multirefForm.images.length < 2 || !multirefForm.prompt.trim() || submitting" @click="submitMultiRef"><span v-if="submitting" class="yc-spinner"></span>{{ submitting ? '生成中...' : '开始生成' }}</button>
        </div>
      </template>

      <!-- 创意长视频 -->
      <template v-else-if="activeMode === 'creative'">
        <div class="yc-studio-form-content">
          <div class="yc-studio-form-field">
            <label>场景数</label>
            <input v-model.number="creativeForm.sceneCount" type="number" min="1" max="10" @change="syncCreativeScenes">
          </div>
          <div v-for="(scene, idx) in creativeForm.scenes" :key="idx" class="yc-creative-scene-card">
            <div class="yc-creative-scene-header">
              <span class="yc-creative-scene-title">场景 {{ idx + 1 }}</span>
              <button v-if="creativeForm.scenes.length > 1" type="button" class="yc-creative-scene-remove" @click="removeCreativeScene(idx)"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
            </div>
            <textarea v-model="scene.action" rows="3" :placeholder="`描述场景 ${idx + 1} 的画面动作、主体与环境`"></textarea>
            <details class="yc-shot-card">
              <summary>分镜卡（可选：景别 / 运镜 / 台词 / 负向约束）</summary>
              <div class="yc-shot-card-grid">
                <input v-model="scene.shotSize" type="text" maxlength="40" placeholder="景别，如：中景 / 近景 / 特写">
                <input v-model="scene.camera" type="text" maxlength="60" placeholder="运镜，如：缓慢推进 / 手持跟拍">
                <input v-model="scene.dialogue" type="text" maxlength="120" placeholder="台词/对白（可选）">
                <input v-model="scene.negative" type="text" maxlength="120" placeholder="负向约束，如：不要变形、不要多余手指">
              </div>
            </details>
            <button type="button" class="yc-upload-btn yc-upload-btn--small" @click="openCreativeSceneImagePicker(idx)">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
              上传场景参考图
            </button>
            <div v-if="scene.image" class="yc-image-preview-list">
              <div class="yc-image-preview-item">
                <img :src="getImagePreviewUrl(scene.image)" class="yc-image-preview-thumb" alt="场景参考图" loading="lazy" @error="hideBrokenImage" /><button type="button" class="yc-image-preview-remove" aria-label="移除图片" title="移除图片" @click="removeCreativeSceneImage(idx)"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
              </div>
            </div>
            <input :ref="el => setCreativeFileInput(el, idx)" type="file" accept="image/*" class="yc-hidden-input" @change="handleCreativeSceneImage($event, idx)">
          </div>
          <div class="yc-studio-form-row">
            <div class="yc-studio-form-field" @click="openPicker('creativeResolution')">
              <label>分辨率</label>
              <div class="yc-picker-trigger"><span>{{ getResolutionLabel(creativeForm.resolution) }}</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
            <div class="yc-studio-form-field" @click="openPicker('creativeDuration')">
              <label>场景时长</label>
              <div class="yc-picker-trigger"><span>{{ creativeForm.duration }} 秒</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
            </div>
          </div>
          <div class="yc-studio-form-field" @click="openStylePicker('video')">
            <label>风格</label>
            <div class="yc-picker-trigger"><span>{{ getStyleLabel(creativeForm.style) }}</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></div>
          </div>
          <button type="button" class="yc-studio-form-submit" :disabled="!hasCreativePrompt() || submitting" @click="submitCreative"><span v-if="submitting" class="yc-spinner"></span>{{ submitting ? '创作中...' : '开始创作' }}</button>
        </div>
      </template>
    </div>
    </div>


    <!-- 任务列表弹窗 -->
    <Transition name="yc-fade">
      <div v-if="showTaskList" class="yc-studio-task-overlay" @click.self="showTaskList = false">
        <div class="yc-studio-task-modal">
          <div class="yc-studio-task-header">
            <h3>任务列表</h3>
            <button type="button" class="yc-studio-task-close" @click="showTaskList = false"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
          </div>
          <div class="yc-studio-task-content">
            <div v-if="tasks.length === 0" class="yc-studio-task-empty">
              <p>暂无任务</p>
              <button type="button" class="yc-studio-task-empty-btn" @click="showTaskList = false">开始创作</button>
            </div>
            <div v-else class="yc-studio-task-list">
              <div v-for="task in tasks" :key="task.task_id" class="yc-studio-task-item" @click="openTaskDetail(task.task_id)">
                <div class="yc-studio-task-info">
                  <span class="yc-studio-task-name">{{ getFriendlyTaskName(task) }}</span>
                  <span class="yc-studio-task-meta">{{ getTaskTypeLabel(task.task_type, task.mode) }}</span>
                </div>
                <span class="yc-studio-task-status" :class="`yc-studio-task-status--${task.status}`">{{ getStatusLabel(task.status) }}</span>
                <button type="button" class="yc-studio-task-delete" @click.stop="deleteTaskFromList(task)">删除</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 通用选择器 Sheet -->
    <Transition name="yc-sheet">
      <div v-if="pickerOpen" class="yc-sheet-overlay" @click="pickerOpen = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">{{ pickerTitle }}</h3>
          <div class="yc-sheet-content">
            <div class="yc-picker-options">
              <button v-for="opt in pickerOptions" :key="String(opt.value)" type="button" class="yc-picker-option" :class="{ 'yc-picker-option--active': isPickerSelected(opt.value) }" @click="selectPickerOption(opt.value)">
                <span>{{ opt.label }}</span>
                <svg v-if="isPickerSelected(opt.value)" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="yc-picker-check"><polyline points="20 6 9 17 4 12"/></svg>
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 风格选择 Sheet -->
    <Transition name="yc-sheet">
      <div v-if="stylePickerOpen" class="yc-sheet-overlay" @click="stylePickerOpen = false">
        <div class="yc-sheet" @click.stop>
          <div class="yc-sheet-handle"></div>
          <h3 class="yc-sheet-title">选择风格</h3>
          <div class="yc-sheet-content">
            <div class="yc-picker-options">
              <button v-for="(style, key) in currentStyleOptions" :key="key" type="button" class="yc-picker-option" :class="{ 'yc-picker-option--active': isStyleSelected(key) }" @click="selectStyle(key)">
                <span>{{ style.label }}</span>
                <svg v-if="isStyleSelected(key)" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="yc-picker-check"><polyline points="20 6 9 17 4 12"/></svg>
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <div v-if="showGallery" class="yc-studio-gallery-overlay">
      <GalleryPanel @close="showGallery = false" />
    </div>

    <PresetPicker
      :is-open="presetOpen"
      :current-prompt="currentPromptForActiveMode"
      @update:is-open="presetOpen = $event"
      @select="applyPreset"
      @toast="(m: string) => showToast(m)"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, onUnmounted, watch } from 'vue'

function hideBrokenImage(e: Event) {
  const el = e.target as HTMLImageElement | null
  if (el) el.style.display = 'none'
}
import { appState } from '@/store'
import * as api from '@/api'
import { useToast } from '@/composables/useToast'
import { useTasks } from '@/composables/useTasks'
import { useUsage } from '@/composables/useUsage'

function openDramaPage() {
  window.dispatchEvent(new CustomEvent('yc-open-drama'))
}

const currentPromptForActiveMode = computed<string>(() => {
  switch (activeMode.value) {
    case 'image': return imageForm.prompt
    case 'simple': return simpleForm.prompt
    case 'i2v': return i2vForm.prompt
    case 'keyframe': return keyframeForm.prompt
    case 'multiref': return multirefForm.prompt
    case 'creative': return creativeForm.scenes[0] ? scenePromptText(creativeForm.scenes[0]) : ''
    default: return ''
  }
})

function applyPreset(preset: any) {
  const prompt = preset.prompt || ''
  switch (activeMode.value) {
    case 'image': imageForm.prompt = prompt; break
    case 'simple': simpleForm.prompt = prompt; break
    case 'i2v': i2vForm.prompt = prompt; break
    case 'keyframe': keyframeForm.prompt = prompt; break
    case 'multiref': multirefForm.prompt = prompt; break
    case 'creative': if (creativeForm.scenes[0]) creativeForm.scenes[0].action = prompt; break
  }
  showToast('已应用风格预设：' + (preset.name || preset.id))
}
import { VIDEO_STYLES, IMAGE_STYLES } from '@/utils/promptBuilder'
import { getFriendlyTaskName, getTaskTypeLabel, getStatusLabel } from '@/utils/taskNames'
import PresetPicker from '@/components/presets/PresetPicker.vue'
import GalleryPanel from '@/components/GalleryPanel.vue'

const { showToast } = useToast()
const { tasks, loadTaskList } = useTasks()

const activeMode = ref('image')
const submitting = ref(false)
const showTaskList = ref(false)
const presetOpen = ref(false)
const showGallery = ref(false)
const pickerOpen = ref(false)
const pickerType = ref('')
const pickerTitle = ref('')
const stylePickerOpen = ref(false)
const stylePickerType = ref<'video' | 'image'>('video')
const hotTags = ref<string[]>([])

const simpleFileInput = ref<HTMLInputElement>()
const imageFileInput = ref<HTMLInputElement>()
const i2vFileInput = ref<HTMLInputElement>()
const keyframeFirstInput = ref<HTMLInputElement>()
const keyframeLastInput = ref<HTMLInputElement>()
const multirefFileInput = ref<HTMLInputElement>()
const creativeFileInputs = ref<Record<number, HTMLInputElement>>({})

function setCreativeFileInput(el: any, idx: number) {
  if (el) creativeFileInputs.value[idx] = el
}

function getSavedStyle(): string {
  return localStorage.getItem('yc_preferred_style') || ''
}

const simpleForm = reactive({
  prompt: '',
  duration: 5,
  resolution: '9:16',
  frameRate: 24,
  style: getSavedStyle(),
  images: [] as File[],
})

const imageForm = reactive({
  prompt: '',
  size: '1K',
  ratio: '1:1',
  count: 1,
  style: getSavedStyle(),
  refs: [] as File[],
})

const i2vForm = reactive({
  image: null as File | null,
  prompt: '',
  duration: 5,
  ratio: '9:16',
  style: getSavedStyle(),
})

const keyframeForm = reactive({
  firstFrame: null as File | null,
  lastFrame: null as File | null,
  prompt: '',
  duration: 5,
  ratio: '9:16',
})

const multirefForm = reactive({
  images: [] as File[],
  prompt: '',
  duration: 5,
  ratio: '9:16',
  style: getSavedStyle(),
})

type CreativeScene = {
  action: string
  shotSize: string
  camera: string
  dialogue: string
  negative: string
  image: File | null
}

function newCreativeScene(): CreativeScene {
  return { action: '', shotSize: '', camera: '', dialogue: '', negative: '', image: null }
}

function scenePromptText(scene: CreativeScene): string {
  const parts: string[] = []
  if (scene.action?.trim()) parts.push(scene.action.trim())
  if (scene.shotSize?.trim()) parts.push(`景别：${scene.shotSize.trim()}`)
  if (scene.camera?.trim()) parts.push(`运镜：${scene.camera.trim()}`)
  if (scene.dialogue?.trim()) parts.push(`台词：${scene.dialogue.trim()}`)
  if (scene.negative?.trim()) parts.push(`避免出现：${scene.negative.trim()}`)
  return parts.join('；')
}

const creativeForm = reactive({
  sceneCount: 3,
  scenes: [newCreativeScene(), newCreativeScene(), newCreativeScene()],
  resolution: '9:16',
  duration: 5,
  style: getSavedStyle(),
})

const modes = [
  { type: 'image', label: '图片生成' },
  { type: 'simple', label: '简单视频' },
  { type: 'i2v', label: '图生视频' },
  { type: 'keyframe', label: '关键帧动画' },
  { type: 'multiref', label: '多参考图' },
  { type: 'creative', label: '创意长视频' },
]

// ── 视频模型选择（智能 / 只等 2.5 / 只用 2.0 / 付费第三方模型）──
const videoModelMode = ref(localStorage.getItem('yc_video_model_mode') || 'smart')
const selectedVideoModel = ref(localStorage.getItem('yc_video_model') || 'agnes-video-2.5-flash')
const videoModelStatus = ref<any[]>([])
const videoModelProbing = ref(false)
const videoModelCheckedAt = ref(0)
let videoModelProbeTimer: ReturnType<typeof setInterval> | null = null

const videoCaps = ref<any>({
  display_name: '',
  durations: [5, 10, 15, 18, 20],
  ratios: ['21:9', '16:9', '4:3', '1:1', '3:4', '9:16'],
  supports: {},
  notes: '',
  price_per_second: null as number | null,
})

const isVideoMode = computed(() => ['simple', 'i2v', 'keyframe', 'multiref', 'creative'].includes(activeMode.value))
const paidVideoModel = computed(() => (
  selectedVideoModel.value && !selectedVideoModel.value.startsWith('agnes-') ? selectedVideoModel.value : ''
))
const effectiveVideoModel = computed(() => (
  paidVideoModel.value || (videoModelMode.value === 'only20' ? 'agnes-video-v2.0' : 'agnes-video-2.5-flash')
))

function getModelState(id: string): string {
  const m = videoModelStatus.value.find((x: any) => x.id === id)
  return m?.state || 'unknown'
}
function getModelStateLabel(id: string): string {
  const st = getModelState(id)
  if (st === 'available') return '可用'
  if (st === 'queue_full') return '排队中'
  if (st === 'unavailable') return '暂不可用'
  if (st === 'busy') return '繁忙'
  return '未检测'
}
function selectVideoModelMode(mode: string) {
  videoModelMode.value = mode
  localStorage.setItem('yc_video_model_mode', mode)
}
function chosenVideoModelId(): string {
  return effectiveVideoModel.value
}
function appendVideoModel(form: FormData) {
  form.append('model', chosenVideoModelId())
  form.append('model_mode', paidVideoModel.value ? 'smart' : videoModelMode.value)
}

function nearestDuration(current: any, allowed: number[]): number {
  if (!allowed?.length) return Number(current) || 5
  const n = Number(current)
  if (Number.isNaN(n)) return allowed[0]
  if (allowed.includes(n)) return n
  return allowed.reduce((best, x) => (Math.abs(x - n) < Math.abs(best - n) ? x : best), allowed[0])
}

function allowedRatios(): string[] {
  return Array.isArray(videoCaps.value?.ratios) && videoCaps.value.ratios.length
    ? videoCaps.value.ratios
    : ['21:9', '16:9', '4:3', '1:1', '3:4', '9:16']
}

function allowedDurations(): number[] {
  return Array.isArray(videoCaps.value?.durations) && videoCaps.value.durations.length
    ? videoCaps.value.durations.map(Number).filter((n: number) => !Number.isNaN(n))
    : [5, 10]
}

function fitRatio(current: string, allowed: string[]): string {
  if (allowed.includes(current)) return current
  return allowed.includes('9:16') ? '9:16' : allowed[0]
}

// 模型能力返回后，把当前表单里不合法的时长/比例收敛到支持档位
function syncVideoParamsToCaps() {
  const ds = allowedDurations()
  const rs = allowedRatios()
  simpleForm.duration = nearestDuration(simpleForm.duration, ds)
  i2vForm.duration = nearestDuration(i2vForm.duration, ds)
  keyframeForm.duration = nearestDuration(keyframeForm.duration, ds)
  multirefForm.duration = nearestDuration(multirefForm.duration, ds)
  creativeForm.duration = nearestDuration(creativeForm.duration, ds)
  simpleForm.resolution = fitRatio(simpleForm.resolution, rs)
  i2vForm.ratio = fitRatio(i2vForm.ratio, rs)
  keyframeForm.ratio = fitRatio(keyframeForm.ratio, rs)
  multirefForm.ratio = fitRatio(multirefForm.ratio, rs)
  creativeForm.resolution = fitRatio(creativeForm.resolution, rs)
}

async function loadVideoCaps() {
  if (!isVideoMode.value) return
  try {
    const res = await api.getModelCapabilities('video', effectiveVideoModel.value)
    if (res?.ok) {
      videoCaps.value = res
      syncVideoParamsToCaps()
    }
  } catch {
    /* 能力接口失败时保留默认档位，不阻塞创作 */
  }
}

function refreshSelectedVideoModel(detail?: any) {
  selectedVideoModel.value = detail?.video || localStorage.getItem('yc_video_model') || 'agnes-video-2.5-flash'
}

function onModelsChanged(e: Event) {
  refreshSelectedVideoModel((e as CustomEvent).detail)
}

watch(effectiveVideoModel, () => {
  loadVideoCaps()
  if (!paidVideoModel.value && isVideoMode.value) probeVideoModels()
})

async function probeVideoModels() {
  if (videoModelProbing.value || paidVideoModel.value) return
  videoModelProbing.value = true
  try {
    const res = await api.getVideoModelStatus()
    if (res && res.ok) {
      videoModelStatus.value = res.models || []
      videoModelCheckedAt.value = res.checked_at || Math.floor(Date.now() / 1000)
    }
  } catch {
    /* 检测失败不打扰用户，保留上次结果 */
  } finally {
    videoModelProbing.value = false
  }
}
const videoModelNotice = computed(() => {
  if (paidVideoModel.value) {
    return `当前使用付费模型 ${paidVideoModel.value}，不走 Agnes 免费排队；可在「设置 → 供应商与付费模型」切回免费模型。`
  }
  if (videoModelMode.value === 'only25') {
    return '选 2.5：若官方队列满会一直排队重试直到生成；任务在云端后台运行，可关页面，也可在任务详情点「改用 2.0」或「停止」。'
  }
  if (videoModelMode.value === 'only20') {
    const st = getModelState('agnes-video-v2.0')
    if (st === 'unavailable') return '注意：2.0 当前渠道暂不可用，提交后大概率失败；建议改选「智能」或「只等 2.5 Flash」。'
    return '选 2.0：只使用 2.0，不会自动切到 2.5；渠道不可用时会短重试后提示你改用 2.5。'
  }
  return '智能模式：先检测 2.0 渠道，能用就直接出片；不能用就自动进入 2.5 排队，并每约 3 分钟自动检测 2.0，恢复后自动切换。'
})

watch(activeMode, (m) => {
  if (isVideoMode.value) {
    loadVideoCaps()
    probeVideoModels()
  }
})


const imagePreviewUrls = new Map<File, string>()

function getImagePreviewUrl(file: File): string {
  if (!imagePreviewUrls.has(file)) {
    imagePreviewUrls.set(file, URL.createObjectURL(file))
  }
  return imagePreviewUrls.get(file)!
}

function revokeImagePreviewUrl(file: File) {
  const url = imagePreviewUrls.get(file)
  if (url) {
    URL.revokeObjectURL(url)
    imagePreviewUrls.delete(file)
  }
}

function removeSimpleImage(idx: number) {
  const removed = simpleForm.images[idx]
  if (removed) revokeImagePreviewUrl(removed)
  simpleForm.images.splice(idx, 1)
}

function removeImageRef(idx: number) {
  const removed = imageForm.refs[idx]
  if (removed) revokeImagePreviewUrl(removed)
  imageForm.refs.splice(idx, 1)
}

function removeMultiRefImage(idx: number) {
  const removed = multirefForm.images[idx]
  if (removed) revokeImagePreviewUrl(removed)
  multirefForm.images.splice(idx, 1)
}

function syncCreativeScenes() {
  const count = Math.min(Math.max(creativeForm.sceneCount || 1, 1), 10)
  creativeForm.sceneCount = count
  while (creativeForm.scenes.length < count) {
    creativeForm.scenes.push(newCreativeScene())
  }
  while (creativeForm.scenes.length > count) {
    const removed = creativeForm.scenes.pop()
    if (removed?.image) revokeImagePreviewUrl(removed.image)
  }
}

function removeCreativeScene(idx: number) {
  const removed = creativeForm.scenes[idx]
  if (removed?.image) revokeImagePreviewUrl(removed.image)
  creativeForm.scenes.splice(idx, 1)
  creativeForm.sceneCount = creativeForm.scenes.length
}

function removeCreativeSceneImage(idx: number) {
  const scene = creativeForm.scenes[idx]
  if (scene?.image) {
    revokeImagePreviewUrl(scene.image)
    scene.image = null
  }
}

function openCreativeSceneImagePicker(idx: number) {
  creativeFileInputs.value[idx]?.click()
}

function handleCreativeSceneImage(event: Event, idx: number) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0] || null
  if (file) {
    if (file.size > 20 * 1024 * 1024) {
      showToast('图片过大，请压缩后上传', 3000)
      return
    }
    creativeForm.scenes[idx].image = file
  }
}

function hasCreativePrompt(): boolean {
  return creativeForm.scenes.some(s => scenePromptText(s).length > 0)
}

const runningTasks = computed(() => (tasks.value || []).filter(t => t.status === 'running' || t.status === 'queued'))

const currentStyleOptions = computed(() => {
  return stylePickerType.value === 'video' ? VIDEO_STYLES : IMAGE_STYLES
})

const RATIO_SHORT_LABELS: Record<string, string> = {
  '21:9': '21:9 超宽', '16:9': '16:9 横屏', '4:3': '4:3 传统',
  '1:1': '1:1 方形', '3:4': '3:4 肖像', '9:16': '9:16 竖屏',
}
function videoDurationOptions() {
  return allowedDurations().map((v) => ({ value: v, label: `${v} 秒` }))
}
function videoRatioOptions() {
  return allowedRatios().map((v) => ({ value: v, label: RATIO_SHORT_LABELS[v] || v }))
}

const pickerOptions = computed(() => {
  const map: Record<string, { value: any; label: string }[]> = {
    simpleDuration: videoDurationOptions(),
    simpleResolution: videoRatioOptions(),
    simpleFrameRate: [
      { value: 24, label: '24 fps（电影感）' },
      { value: 30, label: '30 fps（流畅）' },
    ],
    flashDuration: videoDurationOptions(),
    flashRatio: videoRatioOptions(),
    creativeDuration: videoDurationOptions(),
    creativeResolution: videoRatioOptions(),
    imageSize: [
      { value: '1K', label: '1K（1024px）' },
      { value: '2K', label: '2K（2048px）' },
      { value: '3K', label: '3K（3072px）' },
      { value: '4K', label: '4K（4096px）' },
    ],
    imageRatio: [
      { value: '1:1', label: '1:1 方形' },
      { value: '3:4', label: '3:4 肖像' },
      { value: '4:3', label: '4:3 传统' },
      { value: '16:9', label: '16:9 横屏' },
      { value: '9:16', label: '9:16 竖屏' },
      { value: '2:3', label: '2:3 肖像' },
      { value: '3:2', label: '3:2 传统' },
      { value: '21:9', label: '21:9 超宽' },
    ],
    imageCount: [
      { value: 1, label: '1 张' },
      { value: 2, label: '2 张' },
      { value: 3, label: '3 张' },
      { value: 4, label: '4 张' },
    ],
  }
  return map[pickerType.value] || []
})

function getResolutionLabel(ratio: string): string {
  const map: Record<string, string> = {
    '21:9': '超宽 21:9',
    '16:9': '横屏 16:9',
    '9:16': '竖屏 9:16',
    '1:1': '方形 1:1',
    '4:3': '传统 4:3',
    '3:4': '肖像 3:4',
    '3:2': '传统 3:2',
    '2:3': '肖像 2:3',
  }
  return map[ratio] || ratio
}

function getStyleLabel(styleKey: string): string {
  if (!styleKey) return '风格'
  const styles = { ...VIDEO_STYLES, ...IMAGE_STYLES }
  const style = styles[styleKey]
  return style ? style.label : '风格'
}

function openPicker(type: string) {
  pickerType.value = type
  const titles: Record<string, string> = {
    simpleDuration: '选择时长',
    simpleResolution: '选择分辨率',
    simpleFrameRate: '选择帧率',
    flashDuration: '选择时长',
    flashRatio: '选择宽高比',
    creativeDuration: '选择场景时长',
    creativeResolution: '选择分辨率',
    imageSize: '选择尺寸档位',
    imageRatio: '选择比例',
    imageCount: '选择生成数量',
  }
  pickerTitle.value = titles[type] || '选择'
  pickerOpen.value = true
}

function isPickerSelected(value: any): boolean {
  if (pickerType.value === 'simpleDuration') return simpleForm.duration === value
  if (pickerType.value === 'simpleResolution') return simpleForm.resolution === value
  if (pickerType.value === 'simpleFrameRate') return simpleForm.frameRate === value
  if (pickerType.value === 'flashDuration') {
    return i2vForm.duration === value || keyframeForm.duration === value || multirefForm.duration === value
  }
  if (pickerType.value === 'flashRatio') {
    return i2vForm.ratio === value || keyframeForm.ratio === value || multirefForm.ratio === value
  }
  if (pickerType.value === 'creativeDuration') return creativeForm.duration === value
  if (pickerType.value === 'creativeResolution') return creativeForm.resolution === value
  if (pickerType.value === 'imageSize') return imageForm.size === value
  if (pickerType.value === 'imageRatio') return imageForm.ratio === value
  if (pickerType.value === 'imageCount') return imageForm.count === value
  return false
}

function selectPickerOption(value: any) {
  if (pickerType.value === 'simpleDuration') simpleForm.duration = value
  else if (pickerType.value === 'simpleResolution') simpleForm.resolution = value
  else if (pickerType.value === 'simpleFrameRate') simpleForm.frameRate = value
  else if (pickerType.value === 'flashDuration') {
    i2vForm.duration = value
    keyframeForm.duration = value
    multirefForm.duration = value
  }
  else if (pickerType.value === 'flashRatio') {
    i2vForm.ratio = value
    keyframeForm.ratio = value
    multirefForm.ratio = value
  }
  else if (pickerType.value === 'creativeDuration') creativeForm.duration = value
  else if (pickerType.value === 'creativeResolution') creativeForm.resolution = value
  else if (pickerType.value === 'imageSize') imageForm.size = value
  else if (pickerType.value === 'imageRatio') imageForm.ratio = value
  else if (pickerType.value === 'imageCount') imageForm.count = value
  pickerOpen.value = false
}

function openStylePicker(type: 'video' | 'image') {
  stylePickerType.value = type
  stylePickerOpen.value = true
}

function isStyleSelected(key: string): boolean {
  if (stylePickerType.value === 'video') {
    return simpleForm.style === key || creativeForm.style === key || i2vForm.style === key || multirefForm.style === key
  }
  return imageForm.style === key
}

function selectStyle(key: string) {
  if (stylePickerType.value === 'video') {
    simpleForm.style = key
    creativeForm.style = key
    i2vForm.style = key
    multirefForm.style = key
  } else {
    imageForm.style = key
  }
  localStorage.setItem('yc_preferred_style', key)
  stylePickerOpen.value = false
}

function getResolutionSize(ratio: string): { width: number; height: number } {
  const map: Record<string, { width: number; height: number }> = {
    '21:9': { width: 1680, height: 720 },
    '16:9': { width: 1152, height: 768 },
    '9:16': { width: 768, height: 1152 },
    '1:1': { width: 1024, height: 1024 },
    '4:3': { width: 1024, height: 768 },
    '3:4': { width: 768, height: 1024 },
    '3:2': { width: 1152, height: 768 },
    '2:3': { width: 768, height: 1152 },
  }
  return map[ratio] || { width: 768, height: 1152 }
}

function openImagePicker(type: string) {
  if (type === 'simple') simpleFileInput.value?.click()
  else if (type === 'image') imageFileInput.value?.click()
}

function openI2vImagePicker() {
  i2vFileInput.value?.click()
}

function openKeyframeFirstPicker() {
  keyframeFirstInput.value?.click()
}

function openKeyframeLastPicker() {
  keyframeLastInput.value?.click()
}

function openMultiRefPicker() {
  multirefFileInput.value?.click()
}

function handleSimpleImages(event: Event) {
  const input = event.target as HTMLInputElement
  const files = input.files ? Array.from(input.files) : []
  simpleForm.images = files.slice(0, 2).filter(f => {
    if (f.size > 20 * 1024 * 1024) {
      showToast('图片过大，请压缩后上传', 3000)
      return false
    }
    return true
  })
  if (files.length > 2) showToast('最多上传 2 张参考图', 2000)
  input.value = ''
}

function handleImageRefs(event: Event) {
  const input = event.target as HTMLInputElement
  const files = input.files ? Array.from(input.files) : []
  imageForm.refs = files.filter(f => {
    if (f.size > 20 * 1024 * 1024) {
      showToast('图片过大，请压缩后上传', 3000)
      return false
    }
    return true
  })
  input.value = ''
}

function handleI2vImage(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0] || null
  if (file && file.size > 20 * 1024 * 1024) {
    showToast('图片过大，请压缩后上传', 3000)
    i2vForm.image = null
    return
  }
  i2vForm.image = file
  input.value = ''
}

function handleKeyframeFirst(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0] || null
  if (file && file.size > 20 * 1024 * 1024) {
    showToast('图片过大，请压缩后上传', 3000)
    keyframeForm.firstFrame = null
    return
  }
  keyframeForm.firstFrame = file
  input.value = ''
}

function handleKeyframeLast(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0] || null
  if (file && file.size > 20 * 1024 * 1024) {
    showToast('图片过大，请压缩后上传', 3000)
    keyframeForm.lastFrame = null
    return
  }
  keyframeForm.lastFrame = file
  input.value = ''
}

const maxMultiRefImages = computed(() => {
  const n = Number(videoCaps.value?.supports?.max_reference_images ?? 5)
  return Math.min(Math.max(Number.isFinite(n) ? n : 5, 2), 10)
})

function handleMultiRefImages(event: Event) {
  const input = event.target as HTMLInputElement
  const files = input.files ? Array.from(input.files) : []
  const validFiles = files.filter(f => {
    if (f.size > 20 * 1024 * 1024) {
      showToast('图片过大，请压缩后上传', 3000)
      return false
    }
    return true
  })
  const limit = maxMultiRefImages.value
  const combined = [...multirefForm.images, ...validFiles]
  multirefForm.images = combined.slice(0, limit)
  if (combined.length > limit) showToast(`当前模型最多上传 ${limit} 张参考图`, 2000)
  input.value = ''
}

function fillTag(tag: string) {
  if (activeMode.value === 'simple') simpleForm.prompt = simpleForm.prompt ? simpleForm.prompt + ' ' + tag : tag
  else if (activeMode.value === 'image') imageForm.prompt = imageForm.prompt ? imageForm.prompt + ' ' + tag : tag
  else if (activeMode.value === 'i2v') i2vForm.prompt = i2vForm.prompt ? i2vForm.prompt + ' ' + tag : tag
  else if (activeMode.value === 'multiref') multirefForm.prompt = multirefForm.prompt ? multirefForm.prompt + ' ' + tag : tag
  else if (activeMode.value === 'keyframe') keyframeForm.prompt = keyframeForm.prompt ? keyframeForm.prompt + ' ' + tag : tag
  else if (activeMode.value === 'creative') {
    if (creativeForm.scenes.length > 0) {
      const lastIdx = creativeForm.scenes.length - 1
      creativeForm.scenes[lastIdx].action = creativeForm.scenes[lastIdx].action ? creativeForm.scenes[lastIdx].action + ' ' + tag : tag
    }
  }
}

async function loadHotTags() {
  try {
    const data = await api.getHotTags()
    if (data.ok) hotTags.value = data.tags || []
  } catch { /* 静默失败 */ }
}

function openTaskList() {
  showTaskList.value = true
  loadTaskList()
}

function openTaskDetail(taskId: string) {
  showTaskList.value = false
  location.hash = '#/progress/' + encodeURIComponent(taskId)
  window.dispatchEvent(new Event('hashchange'))
}

async function deleteTaskFromList(task: any) {
  const res = await api.deleteTask(task.task_id)
  if (res.ok) showToast('已删除', 1500)
  else showToast('删除失败', 1500)
  loadTaskList()
}

async function submitSimple() {
      const usage = useUsage()
  const allowed = await usage.checkBeforeSubmit()
  if (!allowed) {
        window.dispatchEvent(new CustomEvent('yc-usage-limit'))
    return
  }
  if (!simpleForm.prompt.trim() || submitting.value) return
  submitting.value = true
  try {
    const size = getResolutionSize(simpleForm.resolution)
    const form = new FormData()
    form.append('prompt', simpleForm.prompt)
    form.append('duration', String(simpleForm.duration))
    form.append('frame_rate', String(simpleForm.frameRate))
    form.append('video_width', String(size.width))
    form.append('video_height', String(size.height))
    appendVideoModel(form)
    // 带参考图时必须走 reference 模式；否则 2.5 / 外部网关会忽略参考图
    form.append('mode', simpleForm.images.length > 0 ? 'reference' : 'text')
    if (simpleForm.style) form.append('style', simpleForm.style)
    simpleForm.images.forEach((img) => form.append('images', img))
    const d = await api.submitSimple(form)
    if (d.ok) {
      await usage.afterSubmitSuccess()
      showToast('任务已创建', 2000)
      openTaskDetail(d.task_id)
    } else showToast(api.formatApiErrorDetail(d?.detail, '创建失败，请重试'), 3000)
  } catch (e: any) {
    showToast(e.message || '创建失败', 3000)
  } finally { submitting.value = false }
}

async function submitImage() {
  if (!imageForm.prompt.trim() || submitting.value) return
  const usage = useUsage()
  const allowed = await usage.checkBeforeSubmit()
  if (!allowed) {
    window.dispatchEvent(new CustomEvent('yc-usage-limit'))
    return
  }
  submitting.value = true
  try {
    let firstTaskId = ''
    let successCount = 0
    let lastErr = ''
    for (let i = 0; i < imageForm.count; i++) {
      const form = new FormData()
      form.append('prompt', imageForm.prompt)
      form.append('size', imageForm.size)
      form.append('ratio', imageForm.ratio)
      if (imageForm.style) form.append('style', imageForm.style)
      imageForm.refs.forEach(img => form.append('reference_image', img))
      const d = await api.submitImage(form)
      if (d.ok) {
        successCount++
        if (i === 0) firstTaskId = d.task_id
        await usage.afterSubmitSuccess()
      } else {
        lastErr = d.detail || d.message || ''
        break
      }
    }
    if (successCount > 0) {
      showToast(imageForm.count > 1 ? `已创建 ${successCount} 个图片任务` : '图片生成中', 2000)
      if (firstTaskId) openTaskDetail(firstTaskId)
    } else showToast(lastErr || '创建失败，请重试', 3000)
  } catch (e: any) {
    showToast(e.message || '生成失败', 3000)
  } finally { submitting.value = false }
}

async function submitI2v() {
  if (!i2vForm.image || !i2vForm.prompt.trim() || submitting.value) return
  const usage = useUsage()
  const allowed = await usage.checkBeforeSubmit()
  if (!allowed) {
    window.dispatchEvent(new CustomEvent('yc-usage-limit'))
    return
  }
  submitting.value = true
  try {
    const form = new FormData()
    appendVideoModel(form)
    form.append('mode', 'reference')
    form.append('prompt', i2vForm.prompt)
    form.append('seconds', String(i2vForm.duration))
    form.append('aspect_ratio', i2vForm.ratio)
    if (i2vForm.style) form.append('style', i2vForm.style)
    form.append('images', i2vForm.image)
    const d = await api.submitSimple(form)
    if (d.ok) {
      await usage.afterSubmitSuccess()
      showToast('任务已创建', 2000)
      openTaskDetail(d.task_id)
    } else showToast(api.formatApiErrorDetail(d?.detail, '创建失败，请重试'), 3000)
  } catch (e: any) {
    showToast(e.message || '创建失败', 3000)
  } finally { submitting.value = false }
}

async function submitKeyframe() {
  if (!keyframeForm.firstFrame || !keyframeForm.lastFrame || !keyframeForm.prompt.trim() || submitting.value) return
  const usage = useUsage()
  const allowed = await usage.checkBeforeSubmit()
  if (!allowed) {
    window.dispatchEvent(new CustomEvent('yc-usage-limit'))
    return
  }
  submitting.value = true
  try {
    const form = new FormData()
    appendVideoModel(form)
    form.append('mode', 'keyframe')
    form.append('prompt', keyframeForm.prompt)
    form.append('seconds', String(keyframeForm.duration))
    form.append('aspect_ratio', keyframeForm.ratio)
    form.append('first_frame', keyframeForm.firstFrame)
    form.append('last_frame', keyframeForm.lastFrame)
    const d = await api.submitSimple(form)
    if (d.ok) {
      await usage.afterSubmitSuccess()
      showToast('任务已创建', 2000)
      openTaskDetail(d.task_id)
    } else showToast(api.formatApiErrorDetail(d?.detail, '创建失败，请重试'), 3000)
  } catch (e: any) {
    showToast(e.message || '创建失败', 3000)
  } finally { submitting.value = false }
}

async function submitMultiRef() {
  if (multirefForm.images.length < 2 || !multirefForm.prompt.trim() || submitting.value) return
  const usage = useUsage()
  const allowed = await usage.checkBeforeSubmit()
  if (!allowed) {
    window.dispatchEvent(new CustomEvent('yc-usage-limit'))
    return
  }
  submitting.value = true
  try {
    const form = new FormData()
    appendVideoModel(form)
    form.append('mode', 'reference')
    form.append('prompt', multirefForm.prompt)
    form.append('seconds', String(multirefForm.duration))
    form.append('aspect_ratio', multirefForm.ratio)
    if (multirefForm.style) form.append('style', multirefForm.style)
    multirefForm.images.forEach(img => form.append('images', img))
    const d = await api.submitSimple(form)
    if (d.ok) {
      await usage.afterSubmitSuccess()
      showToast('任务已创建', 2000)
      openTaskDetail(d.task_id)
    } else showToast(api.formatApiErrorDetail(d?.detail, '创建失败，请重试'), 3000)
  } catch (e: any) {
    showToast(e.message || '创建失败', 3000)
  } finally { submitting.value = false }
}

async function submitCreative() {
  if (!hasCreativePrompt() || submitting.value) return
  const usage = useUsage()
  const allowed = await usage.checkBeforeSubmit()
  if (!allowed) {
    window.dispatchEvent(new CustomEvent('yc-usage-limit'))
    return
  }
  submitting.value = true
  try {
    const size = getResolutionSize(creativeForm.resolution)
    const form = new FormData()
    const scenePrompts = creativeForm.scenes.map(s => scenePromptText(s)).filter(p => p.length > 0)
    const ideaText = scenePrompts.join('\n\n')
    form.append('idea', ideaText)
    form.append('scene_count', String(creativeForm.sceneCount))
    form.append('scene_prompts_json', JSON.stringify(scenePrompts))
    form.append('scene_durations_json', JSON.stringify(scenePrompts.map(() => creativeForm.duration)))
    form.append('video_width', String(size.width))
    form.append('video_height', String(size.height))
    if (creativeForm.style) form.append('style', creativeForm.style)
    creativeForm.scenes.forEach((scene) => {
      if (scene.image) form.append('scene_reference_images', scene.image)
    })
    const d = await api.submitCreative(form)
    if (d.ok) {
      await usage.afterSubmitSuccess()
      showToast('任务已创建', 2000)
      openTaskDetail(d.task_id)
    } else showToast(api.formatApiErrorDetail(d?.detail, '创建失败，请重试'), 3000)
  } catch (e: any) {
    showToast(e.message || '创建失败', 3000)
  } finally { submitting.value = false }
}

onMounted(async () => {
  loadTaskList()
  loadHotTags()
  window.addEventListener('yc-models-changed', onModelsChanged)
  // 进页面先同步一次服务端当前模型，避免本地缓存还停留在旧免费模型
  try {
    const cd = await api.getConfig()
    if (cd?.models?.video) refreshSelectedVideoModel(cd.models)
  } catch { /* 离线时继续用本地缓存 */ }
  if (isVideoMode.value) {
    loadVideoCaps()
    probeVideoModels()
  }
  videoModelProbeTimer = setInterval(() => {
    if (document.visibilityState === 'visible' && isVideoMode.value) probeVideoModels()
  }, 120000)
})

onUnmounted(() => {
  if (videoModelProbeTimer) clearInterval(videoModelProbeTimer)
  window.removeEventListener('yc-models-changed', onModelsChanged)
})
</script>

<style scoped>
.yc-studio { height: 100%; overflow-y: auto; padding: 18px 16px 24px; max-width: 980px; margin: 0 auto; }
.yc-studio-header { margin-bottom: 18px; }
.yc-studio-title { font-size: 26px; font-weight: 700; color: var(--yc-text-primary); margin-bottom: 4px; letter-spacing: 0.02em; line-height: 1.3; }
.yc-studio-subtitle { font-size: 13px; color: var(--yc-text-tertiary); letter-spacing: 0.08em; }

.yc-studio-task-list-btn {
  display: flex; align-items: center; justify-content: center; gap: 6px;
  width: 100%; padding: 10px 12px; border-radius: 999px;
  background: var(--yc-surface); border: 1px solid var(--yc-border);
  color: var(--yc-text-secondary); font-size: 14px; font-weight: 500;
  cursor: pointer; margin-bottom: 12px; min-height: 48px;
  transition: all 220ms var(--yc-ease);
}
.yc-studio-task-list-btn:hover {
  border-color: var(--yc-border-hover); color: var(--yc-brand-light);
  background: var(--yc-brand-soft);
  transform: translateY(-1px);
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.12);
}

.yc-studio-quick-actions {
  display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px; margin-bottom: 16px;
}
.yc-studio-quick-actions .yc-studio-task-list-btn {
  position: relative; margin-bottom: 0; border-radius: 16px;
  padding: 10px 8px; min-height: 48px; font-size: 13px;
  background: color-mix(in srgb, var(--yc-card) 86%, transparent);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  white-space: nowrap;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
}
.yc-studio-quick-actions .yc-studio-task-list-btn svg {
  color: var(--yc-brand);
  flex-shrink: 0;
}
.yc-studio-quick-actions .yc-studio-task-badge {
  position: absolute; top: -6px; right: -4px;
  font-size: 10px; padding: 1px 6px; min-width: 18px; line-height: 1.4;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.25);
}

.yc-studio-task-badge {
  background: var(--yc-accent); color: #FFFFFF;
  font-size: 11px; font-weight: 600; padding: 2px 8px;
  border-radius: 999px; min-width: 20px; text-align: center;
}

.yc-studio-hot-tags {
  display: flex; gap: 8px; overflow-x: auto; padding-bottom: 8px;
  margin-bottom: 12px; -webkit-overflow-scrolling: touch; scrollbar-width: none;
}
.yc-studio-hot-tags::-webkit-scrollbar { display: none; }
.yc-studio-hot-tag {
  flex-shrink: 0; padding: 6px 14px; border-radius: 999px;
  background: var(--yc-card); border: 1px solid var(--yc-border);
  color: var(--yc-text-secondary); font-size: 12px; cursor: pointer;
  min-height: 32px; white-space: nowrap;
  transition: all 260ms cubic-bezier(0.4, 0, 0.2, 1);
}
.yc-studio-hot-tag:hover { border-color: var(--yc-brand); color: var(--yc-brand); }

.yc-studio-mode-tabs {
  display: flex; gap: 8px; overflow-x: auto; padding-bottom: 8px; margin-bottom: 16px;
  -webkit-overflow-scrolling: touch; scrollbar-width: none; -ms-overflow-style: none;
}
.yc-studio-mode-tabs::-webkit-scrollbar { display: none; }
.yc-studio-mode-tab {
  flex-shrink: 0; padding: 8px 18px; border-radius: 20px;
  background: color-mix(in srgb, var(--yc-card) 84%, transparent);
  border: 1px solid var(--yc-border);
  color: var(--yc-text-tertiary); font-size: 13px; cursor: pointer;
  min-height: 44px; white-space: nowrap;
  transition: background-color 200ms var(--yc-ease), color 200ms var(--yc-ease), border-color 200ms var(--yc-ease), box-shadow 200ms var(--yc-ease), transform 200ms var(--yc-ease-out);
}
.yc-studio-mode-tab:hover:not(.yc-studio-mode-tab--active) {
  border-color: var(--yc-border-hover); color: var(--yc-text-primary);
  background: var(--yc-surface);
  transform: translateY(-1px);
}
.yc-studio-mode-tab--active {
  background: var(--yc-gradient-brand);
  color: #FFFFFF; border-color: transparent;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.24), 0 6px 18px rgba(122, 155, 122, 0.32);
  transform: translateY(-1px);
}

.yc-studio-mode-panel {
  background: color-mix(in srgb, var(--yc-card) 92%, transparent);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  border: 1px solid var(--yc-border);
  border-radius: 22px; overflow: hidden;
  box-shadow: var(--yc-shadow-1), inset 0 1px 0 rgba(255, 255, 255, 0.04);
}
.yc-studio-form-content { padding: 20px; display: flex; flex-direction: column; gap: 16px; }
.yc-studio-form-field { display: flex; flex-direction: column; gap: 8px; }
.yc-studio-form-field label { font-size: 13px; font-weight: 500; color: var(--yc-text-secondary); }
.yc-studio-form-field textarea,
.yc-studio-form-field input {
  padding: 12px; border-radius: 12px; background: var(--yc-input-bg);
  border: 1px solid var(--yc-border); color: var(--yc-text-primary);
  font-size: 14px; font-family: inherit; min-height: 48px; width: 100%;
  outline: none; -webkit-appearance: none; appearance: none;
}
.yc-studio-form-field textarea:focus,
.yc-studio-form-field input:focus {
  border-color: var(--yc-brand);
  box-shadow: 0 0 0 3px rgba(122, 155, 122, 0.14);
}
.yc-studio-form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.yc-studio-file-hint { font-size: 12px; color: var(--yc-brand); }

.yc-picker-trigger {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  padding: 12px 16px; border-radius: 12px; background: var(--yc-input-bg);
  border: 1px solid var(--yc-border); color: var(--yc-text-primary);
  font-size: 14px; cursor: pointer; min-height: 48px;
  transition: border-color 180ms var(--yc-ease);
}
.yc-picker-trigger:hover { border-color: var(--yc-border-hover); }

.yc-upload-btn {
  display: flex; align-items: center; justify-content: center; gap: 8px;
  padding: 12px; border-radius: 12px; background: var(--yc-surface);
  border: 1px dashed var(--yc-border); color: var(--yc-text-secondary);
  font-size: 14px; cursor: pointer; min-height: 48px;
}
.yc-upload-btn--small { min-height: 40px; padding: 8px 12px; font-size: 13px; }
.yc-hidden-input { display: none; }

.yc-spinner {
  width: 16px; height: 16px;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top-color: #FFFFFF;
  border-radius: 50%;
  animation: yc-spin 0.8s linear infinite;
  display: inline-block;
  margin-right: 8px;
  vertical-align: middle;
}

.yc-studio-form-submit {
  width: 100%; padding: 12px;
  background: linear-gradient(135deg, var(--yc-brand-light), var(--yc-brand));
  color: #FFFFFF;
  border-radius: 999px; font-size: 15px; font-weight: 600;
  min-height: 48px; display: flex; align-items: center; justify-content: center;
  box-shadow: 0 4px 14px rgba(122, 155, 122, 0.25);
}
.yc-studio-form-submit:hover:not(:disabled) {
  box-shadow: 0 6px 18px rgba(122, 155, 122, 0.35);
  transform: translateY(-1px);
}
.yc-studio-form-submit:disabled { opacity: 0.5; cursor: not-allowed; box-shadow: none; }

.yc-image-preview-list { display: flex; gap: 8px; flex-wrap: wrap; }
.yc-image-preview-item {
  position: relative; width: 64px; height: 64px;
  border-radius: 8px; overflow: hidden;
  border: 1px solid var(--yc-border); flex-shrink: 0;
}
.yc-image-preview-thumb { width: 100%; height: 100%; object-fit: cover; }
.yc-image-preview-remove {
  position: absolute; top: 2px; right: 2px;
  width: 20px; height: 20px; min-height: 20px;
  border-radius: 50%; background: rgba(0, 0, 0, 0.6);
  color: #FFFFFF; display: flex; align-items: center; justify-content: center;
  cursor: pointer; z-index: 10;
}

.yc-creative-scene-card {
  display: flex; flex-direction: column; gap: 8px;
  padding: 12px; background: var(--yc-surface);
  border: 1px solid var(--yc-border); border-radius: 12px;
}
.yc-creative-scene-header { display: flex; align-items: center; justify-content: space-between; }
.yc-creative-scene-title { font-size: 13px; font-weight: 600; color: var(--yc-text-secondary); }
.yc-creative-scene-remove {
  width: 28px; height: 28px; min-height: 28px;
  display: flex; align-items: center; justify-content: center;
  border-radius: 50%; color: var(--yc-text-tertiary); cursor: pointer;
}
.yc-creative-scene-remove:hover { color: var(--yc-danger); background: var(--yc-surface); }

.yc-studio-task-overlay {
  position: fixed; inset: 0; background: rgba(0, 0, 0, 0.6);
  z-index: 400; display: flex; align-items: center; justify-content: center;
}
.yc-studio-task-modal {
  width: 90%; max-width: 500px; max-height: 70vh;
  background: var(--yc-card); border: 1px solid var(--yc-border);
  border-radius: 16px; display: flex; flex-direction: column; overflow: hidden;
}
.yc-studio-task-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 16px; border-bottom: 1px solid var(--yc-border); flex-shrink: 0;
}
.yc-studio-task-header h3 { font-size: 18px; font-weight: 600; color: var(--yc-text-primary); }
.yc-studio-task-close {
  width: 44px; height: 44px; display: flex; align-items: center; justify-content: center;
  border-radius: 8px; color: var(--yc-text-tertiary);
}
.yc-studio-task-content { flex: 1; overflow-y: auto; padding: 16px; }
.yc-studio-task-empty { text-align: center; color: var(--yc-text-tertiary); padding: 40px 0; font-size: 14px; }
.yc-studio-task-empty-btn {
  margin-top: 16px; padding: 10px 24px; border-radius: 999px;
  background: var(--yc-brand); color: #FFFFFF; font-size: 14px;
  cursor: pointer; min-height: 44px;
}
.yc-studio-task-list { display: flex; flex-direction: column; gap: 8px; }
.yc-studio-task-item {
  display: flex; align-items: center; gap: 8px;
  padding: 12px 16px; background: var(--yc-surface);
  border: 1px solid var(--yc-border); border-radius: 12px; cursor: pointer;
}
.yc-studio-task-info { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }
.yc-studio-task-name {
  font-size: 14px; font-weight: 500; color: var(--yc-text-primary);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.yc-studio-task-meta { font-size: 12px; color: var(--yc-text-tertiary); }
.yc-studio-task-status {
  font-size: 12px; font-weight: 500; padding: 4px 12px;
  border-radius: 999px; flex-shrink: 0;
}
.yc-studio-task-delete {
  padding: 6px 14px; border-radius: 999px;
  font-size: 12px; font-weight: 500;
  background: rgba(232, 146, 90, 0.12); color: #E8925A;
  min-height: 36px; flex-shrink: 0; cursor: pointer;
}
.yc-studio-task-status--completed { background: rgba(122, 155, 122, 0.15); color: var(--yc-brand); }
.yc-studio-task-status--running { background: rgba(232, 146, 90, 0.15); color: var(--yc-accent); }
.yc-studio-task-status--queued { background: var(--yc-surface); color: var(--yc-text-secondary); }
.yc-studio-task-status--failed { background: rgba(196, 30, 36, 0.12); color: var(--yc-danger); }
.yc-studio-task-status--pending { background: rgba(232, 146, 90, 0.15); color: var(--yc-accent); }

.yc-studio-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}
.yc-studio-header-left {
  flex: 1;
  min-width: 0;
}
.yc-studio-drama-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 999px;
  background: var(--yc-surface);
  border: 1px solid var(--yc-border);
  color: var(--yc-text-secondary);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  min-height: 36px;
  flex-shrink: 0;
  transition: all var(--yc-dur) var(--yc-ease);
  white-space: nowrap;
}
.yc-studio-drama-btn:hover {
  border-color: var(--yc-brand);
  color: var(--yc-brand);
}
.yc-studio-drama-btn--active {
  background: var(--yc-brand);
  border-color: var(--yc-brand);
  color: #FFFFFF;
}

@media (max-width: 600px) {
  .yc-studio { padding: 14px; }
  .yc-studio-form-content { padding: 16px; }
  .yc-studio-form-row { grid-template-columns: 1fr; }
  .yc-studio-header { flex-direction: row; align-items: center; }
  .yc-studio-drama-btn { align-self: center; }
  .yc-studio-quick-actions { gap: 8px; }
  .yc-studio-quick-actions .yc-studio-task-list-btn { font-size: 12px; gap: 4px; }
  .yc-studio-quick-actions .yc-studio-task-list-btn svg { width: 14px; height: 14px; }
}

.yc-studio-gallery-overlay {
  position: fixed;
  inset: 0;
  z-index: 700;
  background: var(--yc-bg);
  padding: 16px 16px calc(16px + env(safe-area-inset-bottom, 0px));
  box-sizing: border-box;
}

/* ── 视频模型选择 ── */
.yc-video-model-box {
  background: var(--yc-card); border: 1px solid var(--yc-border);
  border-radius: 16px; padding: 12px 14px; margin-bottom: 14px;
}
.yc-video-model-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
.yc-video-model-title { font-size: 13px; font-weight: 600; color: var(--yc-text-secondary); }
.yc-video-model-refresh {
  background: transparent; border: 1px solid var(--yc-border); border-radius: 999px;
  color: var(--yc-text-tertiary); font-size: 12px; padding: 4px 10px; cursor: pointer;
}
.yc-video-model-refresh:disabled { opacity: 0.6; }
.yc-video-model-options { display: flex; flex-direction: column; gap: 8px; }
.yc-video-model-option {
  display: flex; flex-direction: column; gap: 4px; text-align: left;
  background: var(--yc-input-bg); border: 1px solid var(--yc-border);
  border-radius: 12px; padding: 10px 12px; cursor: pointer;
}
.yc-video-model-option.active { border-color: var(--yc-brand); background: rgba(122, 155, 122, 0.12); }
.yc-video-model-name { display: flex; align-items: center; gap: 8px; font-size: 14px; font-weight: 600; color: var(--yc-text-primary); }
.yc-video-model-desc { font-size: 12px; line-height: 1.5; color: var(--yc-text-tertiary); }
.yc-video-model-badge { font-size: 10px; font-weight: 500; padding: 1px 6px; border-radius: 999px; border: 1px solid var(--yc-border); color: var(--yc-text-tertiary); }
.yc-video-model-badge.is-available { color: #4ade80; border-color: rgba(74, 222, 128, 0.4); }
.yc-video-model-badge.is-queue_full { color: #fb923c; border-color: rgba(251, 146, 60, 0.4); }
.yc-video-model-badge.is-unavailable { color: #f87171; border-color: rgba(248, 113, 113, 0.4); }
.yc-video-model-badge.is-busy { color: #facc15; border-color: rgba(250, 204, 21, 0.4); }
.yc-video-model-paid {
  display: flex; flex-direction: column; gap: 4px;
  background: var(--yc-input-bg); border: 1px solid var(--yc-brand);
  border-radius: 12px; padding: 10px 12px;
}
.yc-video-model-note { margin: 8px 2px 0; font-size: 12px; line-height: 1.5; color: var(--yc-text-tertiary); }

/* 结构化分镜卡（创意长视频） */
.yc-shot-card {
  margin-top: 8px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 10px;
  padding: 8px 10px;
  background: rgba(255, 255, 255, 0.03);
}
.yc-shot-card > summary {
  cursor: pointer;
  font-size: 12px;
  opacity: 0.78;
  user-select: none;
}
.yc-shot-card-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
  margin-top: 8px;
}
.yc-shot-card-grid input {
  width: 100%;
  min-width: 0;
  padding: 7px 9px;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(0, 0, 0, 0.2);
  color: inherit;
  font-size: 12px;
  box-sizing: border-box;
}
@media (max-width: 420px) {
  .yc-shot-card-grid { grid-template-columns: 1fr; }
}

</style>