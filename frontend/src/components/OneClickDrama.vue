<template>
  <div class="yc-oneclick">
    <!-- 顶部提示 -->
    <div class="yc-oneclick-hero">
      <div class="yc-oneclick-hero-icon">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/></svg>
      </div>
      <div class="yc-oneclick-hero-text">
        <div class="yc-oneclick-hero-title">一键短剧</div>
        <div class="yc-oneclick-hero-desc">粘贴一个故事，AI 自动分镜、生成角色图、锁定声音、保持场景一致</div>
      </div>
    </div>

    <!-- 故事输入 -->
    <div class="yc-oneclick-story">
      <textarea
        v-model="story"
        rows="5"
        placeholder="粘贴你的故事或剧本，例如：小美在古城开了一家深夜食堂，每到午夜就会遇到不同的客人……"
        class="yc-oneclick-story-input"
      ></textarea>
      <button
        type="button"
        class="yc-oneclick-parse-btn"
        :disabled="parsing || !story.trim()"
        @click="handleParse"
      >
        <svg v-if="parsing" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="yc-oneclick-spin"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg>
        <svg v-else width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z"/></svg>
        {{ parsing ? 'AI 解析中...' : 'AI 智能解析' }}
      </button>
    </div>

    <!-- 解析失败提示 -->
    <div v-if="parseError" class="yc-oneclick-error">{{ parseError }}</div>

    <!-- 解析结果 -->
    <div v-if="parsed" class="yc-oneclick-result">
      <!-- 角色区 -->
      <div class="yc-oneclick-section">
        <div class="yc-oneclick-section-head">
          <span class="yc-oneclick-section-title">角色</span>
          <span class="yc-oneclick-section-count">{{ characters.length }} 个</span>
        </div>
        <div class="yc-oneclick-char-list">
          <div v-for="(c, ci) in characters" :key="ci" class="yc-oneclick-char-card">
            <div class="yc-oneclick-char-img">
              <button v-if="characters.length > 1" type="button" class="yc-oneclick-char-del" title="删除角色" @click="removeCharacter(ci)"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
              <img v-if="c.imgUrl" :src="c.imgUrl" alt="角色图" class="yc-oneclick-char-thumb" />
              <div v-else class="yc-oneclick-char-placeholder">
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4 4v2"/><circle cx="9" cy="7" r="4"/></svg>
                <span>待生成</span>
              </div>
            </div>
            <div class="yc-oneclick-char-info">
              <input v-model="c.name" class="yc-oneclick-input yc-oneclick-input--name" placeholder="角色名" />
              <div class="yc-oneclick-char-gender">
                <button
                  type="button"
                  class="yc-oneclick-gender-btn"
                  :class="{ 'yc-oneclick-gender-btn--active': c.gender === 'male' }"
                  @click="c.gender = 'male'"
                >男</button>
                <button
                  type="button"
                  class="yc-oneclick-gender-btn"
                  :class="{ 'yc-oneclick-gender-btn--active': c.gender === 'female' }"
                  @click="c.gender = 'female'"
                >女</button>
              </div>
            </div>
            <textarea v-model="c.appearance" rows="2" class="yc-oneclick-textarea" placeholder="外貌描述（用于生成角色图）"></textarea>
            <div class="yc-oneclick-voice">
              <span class="yc-oneclick-voice-label">声音</span>
              <div class="yc-oneclick-select-wrap" @click="openVoiceSheet(ci)">
                <span class="yc-oneclick-select-value">{{ voiceName(c.voice) }}</span>
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 场景区 -->
      <div class="yc-oneclick-section">
        <div class="yc-oneclick-section-head">
          <span class="yc-oneclick-section-title">场景</span>
          <span class="yc-oneclick-section-count">{{ scenes.length }} 个</span>
        </div>
        <div class="yc-oneclick-scene-list">
          <div v-for="(s, si) in scenes" :key="si" class="yc-oneclick-scene-card">
            <div class="yc-oneclick-scene-img">
              <button v-if="scenes.length > 1" type="button" class="yc-oneclick-char-del" title="删除场景" @click="removeSceneItem(si)"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
              <img v-if="s.imgUrl" :src="s.imgUrl" alt="场景图" class="yc-oneclick-scene-thumb" />
              <div v-else class="yc-oneclick-scene-placeholder">
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M3 9l9-7 9 7v11a2 2 0 01-2 2H5a2 2 0 01-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>
                <span>待生成</span>
              </div>
            </div>
            <div class="yc-oneclick-scene-info">
              <input v-model="s.name" class="yc-oneclick-input" placeholder="场景名" />
              <textarea v-model="s.description" rows="2" class="yc-oneclick-textarea" placeholder="场景描述（用于生成场景图）"></textarea>
            </div>
          </div>
        </div>
      </div>

      <!-- 资产生成按钮 -->
      <div class="yc-oneclick-assets-row">
        <button
          type="button"
          class="yc-oneclick-assets-btn"
          :disabled="generatingAssets"
          @click="handleGenerateAssets"
        >
          <svg v-if="generatingAssets" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="yc-oneclick-spin"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg>
          <svg v-else width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14"/><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/></svg>
          {{ generatingAssets ? '生成中（约需 1-2 分钟）...' : '自动生成角色 & 场景图' }}
        </button>
        <span class="yc-oneclick-assets-hint">生成后自动锁定角色外观和场景风格</span>
      </div>

      <!-- 分镜列表 -->
      <div class="yc-oneclick-section">
        <div class="yc-oneclick-section-head">
          <span class="yc-oneclick-section-title">分镜</span>
          <span class="yc-oneclick-section-count">{{ shots.length }} 镜</span>
        </div>
        <div v-for="(sh, i) in shots" :key="i" class="yc-oneclick-shot">
          <div class="yc-oneclick-shot-head">
            <span class="yc-oneclick-shot-num">{{ i + 1 }}</span>
            <div class="yc-oneclick-shot-controls">
              <div class="yc-oneclick-select-wrap yc-oneclick-select-wrap--small" @click="openShotCharSheet(i)">
                <span class="yc-oneclick-select-value">{{ sh.character || '角色' }}</span>
                <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg>
              </div>
              <div class="yc-oneclick-select-wrap yc-oneclick-select-wrap--small" @click="openShotSceneSheet(i)">
                <span class="yc-oneclick-select-value">{{ sh.scene || '场景' }}</span>
                <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg>
              </div>
              <input
                v-model.number="sh.duration"
                type="number"
                min="3"
                max="10"
                class="yc-oneclick-duration"
                title="时长（秒）"
              />
              <button type="button" class="yc-oneclick-shot-template" title="套用镜头模板" @click="openShotTemplate(i)">
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2l2.4 7.2H22l-6 4.6 2.3 7.2-6.3-4.5-6.3 4.5 2.3-7.2-6-4.6h7.6z"/></svg>
                模板
              </button>
            </div>
          </div>
          <textarea v-model="sh.prompt" rows="2" class="yc-oneclick-textarea" :placeholder="`分镜 ${i + 1} 画面描述`"></textarea>
          <div class="yc-oneclick-shot-dialogue">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/></svg>
            <input v-model="sh.dialogue" class="yc-oneclick-input" placeholder="台词（留空则无配音）" />
          </div>
          <button v-if="shots.length > 1" type="button" class="yc-oneclick-shot-del" @click="removeShot(i)">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg>
          </button>
        </div>
        <button type="button" class="yc-oneclick-add-shot" @click="addShot">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
          添加分镜
        </button>
      </div>

      <!-- 提交 -->
      <button
        type="button"
        class="yc-oneclick-submit"
        :disabled="submitting"
        @click="handleSubmit"
      >
        <svg v-if="submitting" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="yc-oneclick-spin"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg>
        <svg v-else width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="12" y1="18" x2="12" y2="12"/><line x1="9" y1="15" x2="15" y2="15"/></svg>
        {{ submitting ? '创建任务中...' : '开始生成短剧' }}
      </button>
    </div>

    <!-- 音色选择 Sheet -->
    <Transition name="yc-oneclick-sheet">
      <div v-if="voiceSheetOpen" class="yc-oneclick-sheet-overlay" @click="closeSheets">
        <div class="yc-oneclick-sheet" @click.stop>
          <div class="yc-oneclick-sheet-handle"></div>
          <h4 class="yc-oneclick-sheet-title">选择角色声音</h4>
          <div class="yc-oneclick-sheet-list">
            <button
              v-for="v in voiceOptions"
              :key="v.id"
              type="button"
              class="yc-oneclick-sheet-item"
              :class="{ 'yc-oneclick-sheet-item--active': voiceSheetCharIdx !== null && characters[voiceSheetCharIdx]?.voice === v.id }"
              @click="selectVoice(v.id)"
            >
              <span class="yc-oneclick-sheet-item-name">{{ v.label }}</span>
              <span class="yc-oneclick-sheet-item-desc">{{ v.gender === 'female' ? '女声' : '男声' }}</span>
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 镜头模板选择 Sheet -->
    <Transition name="yc-oneclick-sheet">
      <div v-if="shotTemplateSheetOpen" class="yc-oneclick-sheet-overlay" @click="closeSheets">
        <div class="yc-oneclick-sheet" @click.stop>
          <div class="yc-oneclick-sheet-handle"></div>
          <h4 class="yc-oneclick-sheet-title">镜头策略模板</h4>
          <div class="yc-oneclick-sheet-list">
            <button
              v-for="t in shotTemplates"
              :key="t.name"
              type="button"
              class="yc-oneclick-sheet-item"
              @click="applyShotTemplate(t)"
            >
              <span class="yc-oneclick-sheet-item-name">{{ t.name }}</span>
              <span class="yc-oneclick-sheet-item-desc">{{ t.desc }}</span>
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 分镜角色选择 Sheet -->
    <Transition name="yc-oneclick-sheet">
      <div v-if="shotCharSheetOpen" class="yc-oneclick-sheet-overlay" @click="closeSheets">
        <div class="yc-oneclick-sheet" @click.stop>
          <div class="yc-oneclick-sheet-handle"></div>
          <h4 class="yc-oneclick-sheet-title">选择说话角色</h4>
          <div class="yc-oneclick-sheet-list">
            <button
              v-for="c in characters"
              :key="c.name"
              type="button"
              class="yc-oneclick-sheet-item"
              :class="{ 'yc-oneclick-sheet-item--active': shotCharSheetIdx !== null && shots[shotCharSheetIdx]?.character === c.name }"
              @click="selectShotChar(c.name)"
            >
              <span class="yc-oneclick-sheet-item-name">{{ c.name || '未命名' }}</span>
            </button>
            <button type="button" class="yc-oneclick-sheet-item" @click="selectShotChar('旁白')">
              <span class="yc-oneclick-sheet-item-name">旁白</span>
            </button>
            <button type="button" class="yc-oneclick-sheet-item" @click="selectShotChar('')">
              <span class="yc-oneclick-sheet-item-name" style="color: var(--yc-text-tertiary);">无台词</span>
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 分镜场景选择 Sheet -->
    <Transition name="yc-oneclick-sheet">
      <div v-if="shotSceneSheetOpen" class="yc-oneclick-sheet-overlay" @click="closeSheets">
        <div class="yc-oneclick-sheet" @click.stop>
          <div class="yc-oneclick-sheet-handle"></div>
          <h4 class="yc-oneclick-sheet-title">选择场景</h4>
          <div class="yc-oneclick-sheet-list">
            <button
              v-for="s in scenes"
              :key="s.name"
              type="button"
              class="yc-oneclick-sheet-item"
              :class="{ 'yc-oneclick-sheet-item--active': shotSceneSheetIdx !== null && shots[shotSceneSheetIdx]?.scene === s.name }"
              @click="selectShotScene(s.name)"
            >
              <span class="yc-oneclick-sheet-item-name">{{ s.name || '未命名' }}</span>
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useToast } from '../composables/useToast'
import * as api from '../api'
import { API_ORIGIN, apiFetch } from '../api'

const { showToast } = useToast()

const story = ref('')
const parsing = ref(false)
const generatingAssets = ref(false)
const submitting = ref(false)
const parseError = ref('')
const parsed = ref(false)

interface CharRef {
  name: string
  gender: string
  age: string
  appearance: string
  voice: string
  imgUrl: string
  imgBlobUrl: string
}
interface SceneRef {
  name: string
  description: string
  imgUrl: string
  imgBlobUrl: string
}
interface ShotRef {
  prompt: string
  dialogue: string
  character: string
  scene: string
  duration: number
  voice: string
}

const characters = ref<CharRef[]>([])
const scenes = ref<SceneRef[]>([])
const shots = ref<ShotRef[]>([])

// 音色选项（与后端分配一致；优先从 /api/voices 动态加载全部 TTS 中文音色）
const voiceOptions = ref([
  { id: 'zh-CN-XiaoxiaoNeural', label: '晓晓', gender: 'female' },
  { id: 'zh-CN-XiaoyiNeural', label: '小艺', gender: 'female' },
  { id: 'zh-CN-XiaochenNeural', label: '晓辰', gender: 'female' },
  { id: 'zh-CN-XiaohanNeural', label: '晓涵', gender: 'female' },
  { id: 'zh-CN-XiaomengNeural', label: '晓梦', gender: 'female' },
  { id: 'zh-CN-XiaomoNeural', label: '晓墨', gender: 'female' },
  { id: 'zh-CN-XiaoqiuNeural', label: '晓秋', gender: 'female' },
  { id: 'zh-CN-XiaoruiNeural', label: '晓睿', gender: 'female' },
  { id: 'zh-CN-XiaoshuangNeural', label: '晓双', gender: 'female' },
  { id: 'zh-CN-XiaoxuanNeural', label: '晓萱', gender: 'female' },
  { id: 'zh-CN-XiaoyanNeural', label: '晓颜', gender: 'female' },
  { id: 'zh-CN-XiaoyouNeural', label: '晓悠', gender: 'female' },
  { id: 'zh-CN-XiaozhenNeural', label: '晓甄', gender: 'female' },
  { id: 'zh-CN-XiaozhiNeural', label: '晓之', gender: 'female' },
  { id: 'zh-CN-XiaoniNeural', label: '晓妮', gender: 'female' },
  { id: 'zh-CN-XiaoxueNeural', label: '晓雪', gender: 'female' },
  { id: 'zh-CN-XiaoyuNeural', label: '晓雨', gender: 'female' },
  { id: 'zh-CN-XiaoyueNeural', label: '晓悦', gender: 'female' },
  { id: 'zh-CN-XiaodanNeural', label: '晓丹', gender: 'female' },
  { id: 'zh-CN-XiaolianNeural', label: '晓莲', gender: 'female' },
  { id: 'zh-HK-HiuMaanNeural', label: '晓曼（粤语）', gender: 'female' },
  { id: 'zh-HK-HiuGaaiNeural', label: '晓佳（粤语）', gender: 'female' },
  { id: 'zh-TW-HsiaoChenNeural', label: '曉臻（台湾）', gender: 'female' },
  { id: 'zh-TW-HsiaoYuNeural', label: '曉雨（台湾）', gender: 'female' },
  { id: 'zh-CN-YunyangNeural', label: '云扬', gender: 'male' },
  { id: 'zh-CN-YunxiNeural', label: '云希', gender: 'male' },
  { id: 'zh-CN-YunjianNeural', label: '云健', gender: 'male' },
  { id: 'zh-CN-YunhaoNeural', label: '云皓', gender: 'male' },
  { id: 'zh-CN-YunfengNeural', label: '云枫', gender: 'male' },
  { id: 'zh-CN-YunxiaNeural', label: '云夏', gender: 'male' },
  { id: 'zh-CN-YunzeNeural', label: '云泽', gender: 'male' },
  { id: 'zh-CN-YunfanNeural', label: '云帆', gender: 'male' },
  { id: 'zh-CN-YunchenNeural', label: '云辰', gender: 'male' },
  { id: 'zh-CN-YunmuNeural', label: '云慕', gender: 'male' },
  { id: 'zh-CN-YunyeNeural', label: '云野', gender: 'male' },
  { id: 'zh-CN-YunqiuNeural', label: '云秋', gender: 'male' },
  { id: 'zh-CN-YunjingNeural', label: '云景', gender: 'male' },
  { id: 'zh-CN-YunengNeural', label: '云恩', gender: 'male' },
  { id: 'zh-CN-YunanNeural', label: '云安', gender: 'male' },
  { id: 'zh-CN-YunqiNeural', label: '云起', gender: 'male' },
  { id: 'zh-CN-YunchuanNeural', label: '云川', gender: 'male' },
  { id: 'zh-CN-YunhongNeural', label: '云弘', gender: 'male' },
  { id: 'zh-CN-YunmingNeural', label: '云明', gender: 'male' },
  { id: 'zh-HK-WanLungNeural', label: '云龙（粤语）', gender: 'male' },
  { id: 'zh-TW-YunJheNeural', label: '雲哲（台湾）', gender: 'male' },
])

async function loadVoices() {
  try {
    const catalog = await api.getVoices()
    const zh = (catalog.languages || []).find((g: any) => g.code === 'zh')
    const list = zh?.voices || []
    if (list.length > 0) {
      voiceOptions.value = list
        .filter((v: any) => v && v.id)
        .map((v: any) => ({ id: v.id, label: v.local_name || v.name || v.id, gender: v.gender || 'male' }))
        .sort((a: any, b: any) => (a.gender === b.gender ? a.label.localeCompare(b.label, 'zh') : (a.gender === 'female' ? -1 : 1)))
    }
  } catch (e) {
    console.error('load voices failed:', e)
  }
}
onMounted(loadVoices)

function voiceName(id: string): string {
  const v = voiceOptions.value.find(o => o.id === id)
  return v ? v.label : '自动'
}

// 镜头策略模板库
const shotTemplates = [
  { name: '开场钩子', desc: '快速建立冲突悬念', prompt: '开场镜头：快速建立冲突与悬念，画面张力拉满，节奏紧凑，直接抓住观众' },
  { name: '反转', desc: '结尾出人意料', prompt: '反转镜头：结尾处剧情意外反转，出人意料，情绪冲击强烈，铺垫自然' },
  { name: '高潮', desc: '情绪爆发大特写', prompt: '高潮镜头：情绪爆发，面部大特写加升格慢动作，光影对比强烈，画面冲击力强' },
  { name: '悬念', desc: '留白制造期待', prompt: '悬念镜头：关键信息留白，镜头缓慢推近，光线暧昧，营造不安与期待' },
  { name: '情感特写', desc: '细腻微表情', prompt: '情感特写：角色面部大特写，捕捉细腻微表情与眼神戏，浅景深虚化背景' },
  { name: '全景运镜', desc: '交代空间关系', prompt: '全景镜头：缓慢摇移或推进，交代环境空间与人物关系，电影感构图，纵深层次丰富' },
  { name: '对话过肩', desc: '双人正反打', prompt: '过肩对话：双人对话过肩镜头，自然正反打，中近景别，画面干净利落' },
  { name: '动作追逐', desc: '动态冲击强烈', prompt: '动作镜头：追逐或打斗动态强烈，镜头跟随主体快速移动，速度感与力量感十足' },
  { name: '氛围渲染', desc: '光影情绪基调', prompt: '氛围镜头：环境氛围渲染，光影与色调突出情绪基调，空镜或远景，留白呼吸感' },
  { name: '结尾钩子', desc: '悬念收尾', prompt: '结尾镜头：留下悬念钩子，画面定格或缓慢拉远，意犹未尽，期待下一集' },
]

// Sheet 状态
const voiceSheetOpen = ref(false)
const voiceSheetCharIdx = ref<number | null>(null)
const shotCharSheetOpen = ref(false)
const shotCharSheetIdx = ref<number | null>(null)
const shotSceneSheetOpen = ref(false)
const shotSceneSheetIdx = ref<number | null>(null)
const shotTemplateSheetOpen = ref(false)
const shotTemplateIdx = ref<number | null>(null)

function openVoiceSheet(ci: number) {
  voiceSheetCharIdx.value = ci
  voiceSheetOpen.value = true
}
function openShotCharSheet(i: number) {
  shotCharSheetIdx.value = i
  shotCharSheetOpen.value = true
}
function openShotSceneSheet(i: number) {
  shotSceneSheetIdx.value = i
  shotSceneSheetOpen.value = true
}
function openShotTemplate(i: number) {
  shotTemplateIdx.value = i
  shotTemplateSheetOpen.value = true
}
function applyShotTemplate(t: { name: string; prompt: string }) {
  if (shotTemplateIdx.value === null) return
  const sh = shots.value[shotTemplateIdx.value]
  if (!sh) return
  const suffix = `【镜头策略：${t.name}】${t.prompt}`
  sh.prompt = sh.prompt.trim()
    ? `${sh.prompt}。${suffix}`
    : suffix
  closeSheets()
  showToast(`已套用模板「${t.name}」`, 1800)
}
function closeSheets() {
  voiceSheetOpen.value = false
  shotCharSheetOpen.value = false
  shotSceneSheetOpen.value = false
  shotTemplateSheetOpen.value = false
}
function selectVoice(id: string) {
  if (voiceSheetCharIdx.value !== null) {
    characters.value[voiceSheetCharIdx.value].voice = id
  }
  closeSheets()
}
function selectShotChar(name: string) {
  if (shotCharSheetIdx.value !== null) {
    shots.value[shotCharSheetIdx.value].character = name
  }
  closeSheets()
}
function selectShotScene(name: string) {
  if (shotSceneSheetIdx.value !== null) {
    shots.value[shotSceneSheetIdx.value].scene = name
  }
  closeSheets()
}

async function handleParse() {
  if (!story.value.trim() || parsing.value) return
  parsing.value = true
  parseError.value = ''
  try {
    const d = await api.parseStory(story.value.trim())
    if (!d.ok) {
      parseError.value = d.detail || '解析失败，请重试'
      return
    }
    characters.value = (d.characters || []).map((c: any) => ({
      name: c.name,
      gender: c.gender,
      age: c.age,
      appearance: c.appearance,
      voice: (d.voice_map && d.voice_map[c.name]) || 'zh-CN-YunyangNeural',
      imgUrl: '',
      imgBlobUrl: '',
    }))
    scenes.value = (d.scenes || []).map((s: any) => ({
      name: s.name,
      description: s.description,
      imgUrl: '',
      imgBlobUrl: '',
    }))
    shots.value = (d.shots || []).map((sh: any) => ({
      prompt: sh.prompt,
      dialogue: sh.dialogue,
      character: sh.character,
      scene: sh.scene,
      duration: Math.min(Math.max(sh.duration || 5, 3), 10),
      voice: sh.voice || '',
    }))
    parsed.value = true
    showToast(`解析完成：${characters.value.length} 角色 · ${scenes.value.length} 场景 · ${shots.value.length} 分镜`, 2500)
  } catch (e: any) {
    parseError.value = e.message || '网络异常，请重试'
  } finally {
    parsing.value = false
  }
}

async function handleGenerateAssets() {
  if (generatingAssets.value) return
  generatingAssets.value = true
  try {
    const d = await api.generateAssets(
      characters.value.map(c => ({ name: c.name, gender: c.gender, age: c.age, appearance: c.appearance })),
      scenes.value.map(s => ({ name: s.name, description: s.description })),
    )
    if (!d.ok) {
      showToast(d.detail || '生成失败，请重试', 3000)
      return
    }
    // 更新角色图
    for (const c of characters.value) {
      const url = d.character_images?.[c.name]
      if (url) {
        c.imgUrl = url
        c.imgBlobUrl = await urlToBlobUrl(url)
      }
    }
    // 更新场景图
    for (const s of scenes.value) {
      const url = d.scene_images?.[s.name]
      if (url) {
        s.imgUrl = url
        s.imgBlobUrl = await urlToBlobUrl(url)
      }
    }
    showToast('角色与场景图生成完成', 2500)
  } catch (e: any) {
    showToast(e.message || '生成失败，请重试', 3000)
  } finally {
    generatingAssets.value = false
  }
}

async function urlToBlobUrl(url: string): Promise<string> {
  try {
    const full = url.startsWith('http') ? url : API_ORIGIN + url
    const res = await apiFetch(full)
    const blob = await res.blob()
    return URL.createObjectURL(blob)
  } catch {
    return url
  }
}

async function blobUrlToFile(blobUrl: string, filename: string): Promise<File | null> {
  try {
    const res = await fetch(blobUrl)
    const blob = await res.blob()
    return new File([blob], filename, { type: blob.type || 'image/png' })
  } catch {
    return null
  }
}

function removeShot(i: number) {
  shots.value.splice(i, 1)
}

function removeCharacter(ci: number) {
  characters.value.splice(ci, 1)
}

function removeSceneItem(si: number) {
  scenes.value.splice(si, 1)
}

function addShot() {
  shots.value.push({
    prompt: '',
    dialogue: '',
    character: '',
    scene: scenes.value[0]?.name || '',
    duration: 5,
    voice: '',
  })
}

async function handleSubmit() {
  if (submitting.value) return
  const valid = shots.value.filter(s => s.prompt.trim())
  if (valid.length === 0) {
    showToast('请至少填写一个分镜画面', 2000)
    return
  }
  submitting.value = true
  try {
    const form = new FormData()
    const ideaText = valid.map(s => s.prompt.trim()).join('\n\n')

    form.append('idea', ideaText)
    form.append('scene_count', String(valid.length))
    form.append('scene_prompts_json', JSON.stringify(valid.map(s => s.prompt.trim())))
    form.append('scene_durations_json', JSON.stringify(valid.map(s => s.duration || 5)))
    form.append('scene_dialogues_json', JSON.stringify(valid.map(s => s.dialogue || '')))
    form.append('video_width', '576')
    form.append('video_height', '1024')
    form.append('chain_frames', '1')
    form.append('audio_enabled', 'true')

    // 分镜音色：角色 → 锁定音色
    const voiceMap: Record<string, string> = {}
    for (const c of characters.value) {
      if (c.name) voiceMap[c.name] = c.voice
    }
    voiceMap['旁白'] = voiceMap['旁白'] || 'zh-CN-YunyangNeural'
    const sceneVoices = valid.map(s => voiceMap[s.character] || 'zh-CN-YunyangNeural')
    form.append('scene_voices_json', JSON.stringify(sceneVoices))

    // 角色参考图
    for (const c of characters.value) {
      if (c.imgBlobUrl) {
        const f = await blobUrlToFile(c.imgBlobUrl, `char_${c.name}.png`)
        if (f) form.append('character_ref_images', f)
      }
    }
    // 场景参考图（取第一个）
    const firstSceneImg = scenes.value.find(s => s.imgBlobUrl)
    if (firstSceneImg?.imgBlobUrl) {
      const f = await blobUrlToFile(firstSceneImg.imgBlobUrl, 'scene_ref.png')
      if (f) form.append('scene_ref_image', f)
    }

    const d = await api.submitCreative(form)
    if (d.ok) {
      showToast('短剧任务已创建', 2000)
      window.dispatchEvent(new CustomEvent('yc-open-task', { detail: { taskId: d.task_id } }))
    } else {
      showToast(d.detail || '创建失败，请重试', 3000)
    }
  } catch (e: any) {
    showToast(e.message || '创建失败', 3000)
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.yc-oneclick {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 2px 0 24px;
}

/* Hero */
.yc-oneclick-hero {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px;
  background: rgba(122, 155, 122, 0.10);
  border: 1px solid rgba(122, 155, 122, 0.25);
  border-radius: 14px;
}
.yc-oneclick-hero-icon {
  width: 38px;
  height: 38px;
  border-radius: 12px;
  background: var(--yc-brand, #7a9b7a);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.yc-oneclick-hero-text {
  min-width: 0;
}
.yc-oneclick-hero-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--yc-text, #2d2d2d);
}
.yc-oneclick-hero-desc {
  font-size: 12px;
  color: var(--yc-text-secondary, #666);
  margin-top: 2px;
  line-height: 1.5;
}

/* Story */
.yc-oneclick-story {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.yc-oneclick-story-input {
  width: 100%;
  box-sizing: border-box;
  min-height: 110px;
  padding: 12px;
  border: 1px solid var(--yc-border, #e4e3dd);
  border-radius: 12px;
  background: var(--yc-surface, #fff);
  color: var(--yc-text, #2d2d2d);
  font-size: 13px;
  line-height: 1.6;
  resize: vertical;
  outline: none;
}
.yc-oneclick-parse-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 11px 0;
  border: none;
  border-radius: 12px;
  background: var(--yc-brand, #7a9b7a);
  color: #fff;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: opacity 0.2s;
}
.yc-oneclick-parse-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.yc-oneclick-parse-btn:not(:disabled):hover {
  filter: brightness(0.96);
}
.yc-oneclick-spin {
  animation: yc-oneclick-rotate 1s linear infinite;
}
@keyframes yc-oneclick-rotate {
  to { transform: rotate(360deg); }
}

/* Error */
.yc-oneclick-error {
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(232, 146, 90, 0.12);
  border: 1px solid rgba(232, 146, 90, 0.35);
  color: #c05f2b;
  font-size: 12px;
  line-height: 1.5;
}

/* Sections */
.yc-oneclick-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.yc-oneclick-section-head {
  display: flex;
  align-items: center;
  gap: 8px;
}
.yc-oneclick-section-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--yc-text, #2d2d2d);
}
.yc-oneclick-section-count {
  font-size: 11px;
  color: var(--yc-brand, #7a9b7a);
  background: rgba(122, 155, 122, 0.1);
  padding: 2px 8px;
  border-radius: 20px;
}

/* Character cards */
.yc-oneclick-char-list {
  display: flex;
  gap: 10px;
  overflow-x: auto;
  padding: 2px 2px 6px;
  scrollbar-width: none;
}
.yc-oneclick-char-list::-webkit-scrollbar { display: none; }
.yc-oneclick-char-card {
  flex: 0 0 158px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 8px;
  position: relative;
  background: var(--yc-surface, #fff);
  border: 1px solid var(--yc-border, #e4e3dd);
  border-radius: 12px;
}
.yc-oneclick-char-img {
  position: relative;
  width: 100%;
  height: 112px;
  border-radius: 8px;
  overflow: hidden;
  background: rgba(122, 155, 122, 0.08);
}
.yc-oneclick-char-del {
  position: absolute;
  top: 6px;
  right: 6px;
  width: 20px;
  height: 20px;
  min-height: 0;
  border-radius: 50%;
  background: var(--yc-danger, #e05959);
  color: #fff;
  border: none;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  padding: 0;
  z-index: 2;
  opacity: 0.92;
}
.yc-oneclick-char-thumb {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.yc-oneclick-char-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  color: var(--yc-text-tertiary, #aaa);
  font-size: 11px;
}
.yc-oneclick-char-info {
  display: flex;
  align-items: center;
  gap: 6px;
}
.yc-oneclick-char-gender {
  display: flex;
  gap: 4px;
  flex-shrink: 0;
}
.yc-oneclick-gender-btn {
  padding: 3px 8px;
  font-size: 11px;
  border: 1px solid var(--yc-border, #e4e3dd);
  border-radius: 6px;
  background: transparent;
  color: var(--yc-text-secondary, #666);
  cursor: pointer;
}
.yc-oneclick-gender-btn--active {
  border-color: var(--yc-brand, #7a9b7a);
  color: var(--yc-brand, #7a9b7a);
  background: rgba(122, 155, 122, 0.1);
}

/* Inputs */
.yc-oneclick-input {
  width: 100%;
  box-sizing: border-box;
  padding: 7px 9px;
  border: 1px solid var(--yc-border, #e4e3dd);
  border-radius: 8px;
  background: var(--yc-surface, #fff);
  color: var(--yc-text, #2d2d2d);
  font-size: 12px;
  outline: none;
  min-width: 0;
}
.yc-oneclick-input--name {
  font-weight: 600;
}
.yc-oneclick-textarea {
  width: 100%;
  box-sizing: border-box;
  padding: 7px 9px;
  border: 1px solid var(--yc-border, #e4e3dd);
  border-radius: 8px;
  background: var(--yc-surface, #fff);
  color: var(--yc-text, #2d2d2d);
  font-size: 12px;
  line-height: 1.5;
  resize: vertical;
  outline: none;
}

/* Voice */
.yc-oneclick-voice {
  display: flex;
  align-items: center;
  gap: 6px;
}
.yc-oneclick-voice-label {
  font-size: 11px;
  color: var(--yc-text-tertiary, #aaa);
  flex-shrink: 0;
}
.yc-oneclick-select-wrap {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 4px;
  padding: 6px 9px;
  border: 1px solid var(--yc-border, #e4e3dd);
  border-radius: 8px;
  background: var(--yc-surface, #fff);
  color: var(--yc-text, #2d2d2d);
  font-size: 12px;
  cursor: pointer;
  min-width: 0;
}
.yc-oneclick-select-wrap--small {
  flex: 0 0 auto;
  min-width: 64px;
  padding: 5px 8px;
  font-size: 11px;
}
.yc-oneclick-select-value {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Scenes */
.yc-oneclick-scene-list {
  display: flex;
  gap: 10px;
  overflow-x: auto;
  padding: 2px 2px 6px;
  scrollbar-width: none;
}
.yc-oneclick-scene-list::-webkit-scrollbar { display: none; }
.yc-oneclick-scene-card {
  flex: 0 0 200px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 10px;
  background: var(--yc-surface, #fff);
  border: 1px solid var(--yc-border, #e4e3dd);
  border-radius: 12px;
}
.yc-oneclick-scene-img {
  position: relative;
  width: 100%;
  height: 112px;
  border-radius: 8px;
  overflow: hidden;
  background: rgba(232, 146, 90, 0.08);
}
.yc-oneclick-scene-thumb {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.yc-oneclick-scene-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  color: var(--yc-text-tertiary, #aaa);
  font-size: 11px;
}
.yc-oneclick-scene-info {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

/* Assets button */
.yc-oneclick-assets-row {
  display: flex;
  align-items: center;
  gap: 10px;
}
.yc-oneclick-assets-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 10px 14px;
  border: 1px solid var(--yc-accent, #e8925a);
  border-radius: 12px;
  background: rgba(232, 146, 90, 0.1);
  color: var(--yc-accent, #e8925a);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition: background 0.2s;
}
.yc-oneclick-assets-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.yc-oneclick-assets-hint {
  font-size: 11px;
  color: var(--yc-text-tertiary, #aaa);
  line-height: 1.4;
}

/* Shots */
.yc-oneclick-shot {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 10px;
  background: var(--yc-surface, #fff);
  border: 1px solid var(--yc-border, #e4e3dd);
  border-radius: 12px;
}
.yc-oneclick-shot-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.yc-oneclick-shot-num {
  width: 22px;
  height: 22px;
  border-radius: 7px;
  background: var(--yc-brand, #7a9b7a);
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.yc-oneclick-shot-controls {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  justify-content: flex-end;
}
.yc-oneclick-duration {
  width: 44px;
  padding: 5px 6px;
  border: 1px solid var(--yc-border, #e4e3dd);
  border-radius: 8px;
  background: var(--yc-surface, #fff);
  color: var(--yc-text, #2d2d2d);
  font-size: 11px;
  text-align: center;
  outline: none;
}

.yc-oneclick-shot-template {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  border: 1px solid rgba(122, 155, 122, 0.35);
  border-radius: 8px;
  background: rgba(122, 155, 122, 0.08);
  color: var(--yc-green, #7A9B7A);
  font-size: 12px;
  line-height: 1;
  cursor: pointer;
  transition: background 0.15s ease;
}
.yc-oneclick-shot-template:active {
  background: rgba(122, 155, 122, 0.18);
}
.yc-oneclick-shot-dialogue {
  display: flex;
  align-items: center;
  gap: 6px;
  color: var(--yc-text-tertiary, #aaa);
}
.yc-oneclick-shot-del {
  position: absolute;
  top: -6px;
  right: -6px;
  width: 22px;
  height: 22px;
  min-height: 0;
  border-radius: 50%;
  background: var(--yc-danger, #e05959);
  color: #fff;
  border: none;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  padding: 0;
}
.yc-oneclick-add-shot {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 10px;
  border: 1px dashed var(--yc-border, #e4e3dd);
  border-radius: 12px;
  background: transparent;
  color: var(--yc-text-secondary, #666);
  font-size: 13px;
  cursor: pointer;
}

/* Submit */
.yc-oneclick-submit {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 14px 0;
  border: none;
  border-radius: 14px;
  background: var(--yc-brand, #7a9b7a);
  color: #fff;
  font-size: 15px;
  font-weight: 700;
  cursor: pointer;
  transition: opacity 0.2s;
}
.yc-oneclick-submit:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.yc-oneclick-submit:not(:disabled):hover {
  filter: brightness(0.96);
}

/* Sheets */
.yc-oneclick-sheet-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.45);
  z-index: 1000;
  display: flex;
  align-items: flex-end;
  justify-content: center;
}
.yc-oneclick-sheet {
  width: 100%;
  max-width: 480px;
  background: var(--yc-bg, #f7f6f1);
  border-radius: 18px 18px 0 0;
  padding: 8px 16px 24px;
  box-sizing: border-box;
  max-height: 65vh;
  overflow-y: auto;
}
.yc-oneclick-sheet-handle {
  width: 36px;
  height: 4px;
  border-radius: 2px;
  background: rgba(0, 0, 0, 0.15);
  margin: 6px auto 12px;
}
.yc-oneclick-sheet-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--yc-text, #2d2d2d);
  margin: 0 0 12px;
  text-align: center;
}
.yc-oneclick-sheet-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.yc-oneclick-sheet-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 14px;
  border: 1px solid var(--yc-border, #e4e3dd);
  border-radius: 12px;
  background: var(--yc-surface, #fff);
  color: var(--yc-text, #2d2d2d);
  font-size: 14px;
  cursor: pointer;
}
.yc-oneclick-sheet-item--active {
  border-color: var(--yc-brand, #7a9b7a);
  background: rgba(122, 155, 122, 0.1);
  color: var(--yc-brand, #7a9b7a);
}
.yc-oneclick-sheet-item-name {
  font-weight: 500;
}
.yc-oneclick-sheet-item-desc {
  font-size: 11px;
  color: var(--yc-text-tertiary, #aaa);
}

/* Transition */
.yc-oneclick-sheet-enter-active,
.yc-oneclick-sheet-leave-active {
  transition: opacity 0.2s;
}
.yc-oneclick-sheet-enter-active .yc-oneclick-sheet,
.yc-oneclick-sheet-leave-active .yc-oneclick-sheet {
  transition: transform 0.25s ease;
}
.yc-oneclick-sheet-enter-from,
.yc-oneclick-sheet-leave-to {
  opacity: 0;
}
.yc-oneclick-sheet-enter-from .yc-oneclick-sheet,
.yc-oneclick-sheet-leave-to .yc-oneclick-sheet {
  transform: translateY(100%);
}
</style>
