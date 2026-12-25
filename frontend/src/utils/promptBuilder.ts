/**
 * promptBuilder — 专业级AI提示词构建器（全网最优解整合版）
 * 六段式公式：[风格] + [景别+构图] + [运镜] + [主体+动作] + [环境+光影] + [氛围+细节]
 */

// ═══════════════════════════════════════════════════════════════
// 一、视频风格库（18种，保留你的原有风格）
// ═══════════════════════════════════════════════════════════════

import { API_ORIGIN, apiFetch } from '@/api'

export const VIDEO_STYLES: Record<string, { label: string; icon: string; prompt: string }> = {
  cinematic: {
    label: '电影感',
    icon: '🎬',
    prompt: 'cinematic shot, soft natural lighting, warm color palette, gentle camera movement, high quality, detailed textures',
  },
  chinese: {
    label: '国风唯美',
    icon: '🏮',
    prompt: 'Ancient Chinese aesthetic, traditional Hanfu, red lanterns, flowing silk robes, soft diffused lighting, romantic bokeh, cinematic composition',
  },
  ink: {
    label: '水墨意境',
    icon: '🖌️',
    prompt: 'Traditional Chinese ink wash painting style, flowing brushstrokes, negative space, misty atmosphere, poetic and meditative mood',
  },
  anime: {
    label: '国风二次元',
    icon: '🌸',
    prompt: 'Guofeng anime style, clean line art, soft cel shading, pastel color palette, cherry blossoms, romantic bokeh, cinematic anime composition',
  },
  ghibli: {
    label: '宫崎骏风',
    icon: '🍃',
    prompt: 'Studio Ghibli style, soft watercolor lighting, lush nature, gentle clouds, warm nostalgic atmosphere, hand-painted animation feel',
  },
  healing: {
    label: '治愈系',
    icon: '🧸',
    prompt: 'Cozy and healing atmosphere, soft pastel colors, warm gentle lighting, peaceful mood, fluffy textures, heartwarming scene',
  },
  cyberpunk: {
    label: '赛博朋克',
    icon: '🌃',
    prompt: 'Cyberpunk style, neon pink and cyan lights, rain-slicked streets, futuristic cityscape, holographic advertisements, cinematic lighting',
  },
  realistic: {
    label: '写实',
    icon: '📷',
    prompt: 'Photorealistic, natural skin texture, professional photography, documentary style, shallow depth of field, 8k ultra-sharp details',
  },
  retro_film: {
    label: '复古胶片',
    icon: '🎞️',
    prompt: 'Retro film aesthetic, grainy texture, warm faded colors, soft halation, vintage camera feel, nostalgic mood, 1970s cinematic style',
  },
  japanese_fresh: {
    label: '日系清新',
    icon: '🌿',
    prompt: 'Japanese fresh aesthetic, bright airy lighting, soft pastel tones, clean composition, gentle breeze feel, minimalistic and peaceful, natural skin tones',
  },
  gothic: {
    label: '暗黑哥特',
    icon: '🦇',
    prompt: 'Dark gothic aesthetic, moody dramatic lighting, deep shadows, victorian architecture, mysterious fog, desaturated cold tones, cinematic darkness',
  },
  minimalism: {
    label: '极简主义',
    icon: '⬜',
    prompt: 'Minimalist style, clean geometric composition, ample negative space, single focal subject, muted color palette, elegant simplicity, soft studio lighting',
  },
  three_d: {
    label: '3D 动画',
    icon: '🧊',
    prompt: '3D animated style, smooth render, soft global illumination, subsurface scattering, stylized character design, depth of field, Pixar-inspired quality',
  },
  cyber_city: {
    label: '赛博城市',
    icon: '🏙️',
    prompt: 'Cyberpunk cityscape, towering skyscrapers, neon signs in Chinese and Japanese, flying vehicles, rain reflections, blue and magenta lighting, blade runner atmosphere',
  },
  ink_animation: {
    label: '水墨动画',
    icon: '🖋️',
    prompt: 'Chinese ink animation style, dynamic brushstrokes, flowing ink diffusion, traditional landscape elements, calligraphy-inspired motion, black and white with subtle color accents',
  },
  oil_painting: {
    label: '油画风',
    icon: '🎨',
    prompt: 'Oil painting style, visible brushstrokes, rich impasto texture, classical composition, warm Rembrandt lighting, museum quality, canvas texture',
  },
  documentary: {
    label: '纪录片',
    icon: '🎥',
    prompt: 'documentary style, natural lighting, candid moment, authentic and raw, photojournalism, real life capture, handheld camera',
  },
  commercial: {
    label: '商业广告',
    icon: '💎',
    prompt: 'commercial advertising, studio lighting, crisp and clean, product focus, high end commercial look, magazine quality',
  },
}

export const IMAGE_STYLES: Record<string, { label: string; icon: string; prompt: string }> = {
  cinematic: {
    label: '电影感',
    icon: '🎬',
    prompt: 'cinematic photography, soft natural lighting, warm color palette, high quality, detailed textures',
  },
  chinese: {
    label: '国风唯美',
    icon: '🏮',
    prompt: 'traditional Chinese painting style, elegant Hanfu, red lanterns, willow trees, soft golden light',
  },
  ink: {
    label: '水墨意境',
    icon: '🖌️',
    prompt: 'Chinese ink wash painting, flowing brushstrokes, misty mountains, negative space, poetic atmosphere',
  },
  anime: {
    label: '国风二次元',
    icon: '🌸',
    prompt: 'guofeng anime illustration, clean line art, soft cel shading, pastel colors, cherry blossoms',
  },
  ghibli: {
    label: '宫崎骏风',
    icon: '🍃',
    prompt: 'Studio Ghibli illustration, soft watercolor, lush nature, warm nostalgic lighting, hand-painted feel',
  },
  healing: {
    label: '治愈系',
    icon: '🧸',
    prompt: 'cozy illustration, soft pastel colors, warm lighting, peaceful mood, fluffy textures, heartwarming',
  },
  cyberpunk: {
    label: '赛博朋克',
    icon: '🌃',
    prompt: 'cyberpunk digital art, neon lights, futuristic city, holographic elements, high contrast',
  },
  realistic: {
    label: '写实',
    icon: '📷',
    prompt: 'photorealistic, professional photography, natural lighting, 8k ultra-sharp, detailed textures',
  },
  documentary: {
    label: '纪录片',
    icon: '🎥',
    prompt: 'documentary photography, natural lighting, candid moment, authentic and raw, photojournalism',
  },
}

// ═══════════════════════════════════════════════════════════════
// 二、专业镜头语言库（新增）
// ═══════════════════════════════════════════════════════════════

export const SHOT_TYPES: Record<string, { label: string; prompt: string }> = {
  extreme_wide: { label: '大远景', prompt: 'extreme wide establishing shot, aerial view, sweeping landscape, epic scale' },
  wide: { label: '远景', prompt: 'wide shot, full body in frame, environmental context, spacious composition' },
  medium_wide: { label: '中远景', prompt: 'medium wide shot, from knees up, balanced subject and environment' },
  medium: { label: '中景', prompt: 'medium shot, from waist up, natural conversational framing' },
  medium_closeup: { label: '中近景', prompt: 'medium close-up, from chest up, intimate and focused' },
  closeup: { label: '近景', prompt: 'close-up, face and shoulders, emotional focus, shallow depth of field' },
  extreme_closeup: { label: '特写', prompt: 'extreme close-up, detail shot, eyes or hands, macro detail, intense focus' },
  over_shoulder: { label: '过肩镜头', prompt: 'over-the-shoulder shot, conversation framing, depth and perspective' },
  low_angle: { label: '低角度', prompt: 'low angle shot, looking up, heroic and powerful perspective' },
  high_angle: { label: '高角度', prompt: 'high angle shot, looking down, vulnerable and observational' },
  dutch_angle: { label: '荷兰角', prompt: 'dutch angle tilt, dynamic tension, unease and disorientation' },
  bird_eye: { label: '鸟瞰', prompt: "bird's eye view, top-down shot, god's eye perspective, pattern and geometry" },
}

export const CAMERA_MOVEMENTS: Record<string, { label: string; prompt: string }> = {
  static: { label: '固定镜头', prompt: 'static locked-off shot, stable and steady, no camera movement' },
  slow_push_in: { label: '缓慢推近', prompt: 'slow dolly push-in, gradual forward movement, building tension and intimacy' },
  slow_pull_out: { label: '缓慢拉远', prompt: 'slow dolly pull-out, gradual backward movement, revealing context and scale' },
  pan_left: { label: '左摇', prompt: 'smooth pan left, horizontal camera rotation, following action' },
  pan_right: { label: '右摇', prompt: 'smooth pan right, horizontal camera rotation, following action' },
  tilt_up: { label: '上摇', prompt: 'smooth tilt up, vertical camera rotation, revealing height and grandeur' },
  tilt_down: { label: '下摇', prompt: 'smooth tilt down, vertical camera rotation, revealing detail below' },
  tracking: { label: '跟拍', prompt: 'smooth tracking shot, following subject alongside, dynamic and immersive' },
  handheld: { label: '手持', prompt: 'handheld camera, slight natural shake, documentary realism, raw and intimate' },
  crane_up: { label: '升降上升', prompt: 'crane boom up, rising camera movement, epic reveal and ascension' },
  crane_down: { label: '升降下降', prompt: 'crane boom down, descending camera movement, dramatic reveal and descent' },
  orbit: { label: '环绕', prompt: 'smooth orbit around subject, 360 degree rotation, dynamic perspective shift' },
  whip_pan: { label: '快速甩镜', prompt: 'fast whip pan, rapid horizontal movement, energetic transition and motion blur' },
  zoom_in: { label: '变焦放大', prompt: 'slow zoom in, magnifying subject, increasing focus and intensity' },
  zoom_out: { label: '变焦缩小', prompt: 'slow zoom out, widening frame, revealing context and environment' },
}

export const LENS_TYPES: Record<string, { label: string; prompt: string }> = {
  wide_24mm: { label: '24mm广角', prompt: '24mm wide angle lens, expansive perspective, deep depth of field, environmental focus' },
  standard_35mm: { label: '35mm标准', prompt: '35mm standard lens, natural perspective, balanced field of view, cinematic classic' },
  normal_50mm: { label: '50mm标准', prompt: '50mm normal lens, human eye perspective, natural and undistorted, versatile' },
  portrait_85mm: { label: '85mm人像', prompt: '85mm portrait lens, flattering compression, beautiful bokeh, subject isolation' },
  telephoto_135mm: { label: '135mm长焦', prompt: '135mm telephoto lens, strong compression, creamy bokeh, intimate distance' },
  macro_100mm: { label: '100mm微距', prompt: '100mm macro lens, extreme close-up detail, tiny world, texture and precision' },
  anamorphic: { label: '变形宽银幕', prompt: 'anamorphic lens, cinematic widescreen, lens flares, oval bokeh, epic film look' },
}

// ═══════════════════════════════════════════════════════════════
// 三、光影与色彩库（新增）
// ═══════════════════════════════════════════════════════════════

export const LIGHTING_STYLES: Record<string, { label: string; prompt: string }> = {
  golden_hour: { label: '黄金时刻', prompt: 'golden hour lighting, warm soft sunlight, long shadows, magical atmosphere, 5pm warm glow' },
  blue_hour: { label: '蓝调时刻', prompt: 'blue hour lighting, cool twilight, deep blues and purples, serene and melancholic' },
  rembrandt: { label: '伦勃朗光', prompt: 'Rembrandt lighting, dramatic side light, triangle of light on cheek, classic portrait' },
  butterfly: { label: '蝴蝶光', prompt: 'butterfly lighting, symmetrical front light, butterfly shadow under nose, glamorous and polished' },
  split: { label: '分割光', prompt: 'split lighting, half face in light half in shadow, dramatic and intense, high contrast' },
  rim: { label: '轮廓光', prompt: 'rim lighting, backlight outlining subject, glowing edge, separation from background, ethereal' },
  neon: { label: '霓虹光', prompt: 'neon lighting, vibrant pink and cyan glow, cyberpunk atmosphere, reflective surfaces, moody' },
  candlelight: { label: '烛光', prompt: 'candlelight, warm flickering flame, intimate and cozy, deep shadows, romantic mood' },
  overcast: { label: '阴天柔光', prompt: 'overcast soft light, diffused and even, no harsh shadows, gentle and muted, natural' },
  studio: { label: '影棚光', prompt: 'studio lighting, controlled softboxes, clean and professional, even illumination, commercial look' },
  moonlight: { label: '月光', prompt: 'moonlight, cool blue night light, soft silver glow, mysterious and quiet, nocturnal atmosphere' },
  sunset: { label: '日落逆光', prompt: 'sunset backlight, warm orange rim light, lens flare, silhouettes, romantic and epic' },
}

export const COLOR_PALETTES: Record<string, { label: string; prompt: string }> = {
  warm_earth: { label: '暖土地色', prompt: 'warm earth tones, terracotta, ochre, burnt sienna, deep brown, cozy and grounded' },
  cool_ocean: { label: '冷海洋色', prompt: 'cool ocean tones, deep blue, teal, aqua, seafoam, calm and refreshing' },
  pastel_dream: { label: '梦幻马卡龙', prompt: 'soft pastel palette, blush pink, lavender, mint, baby blue, dreamy and gentle' },
  noir_contrast: { label: '黑白高对比', prompt: 'high contrast black and white, deep blacks, bright whites, dramatic shadows, film noir' },
  vintage_faded: { label: '复古褪色', prompt: 'vintage faded colors, warm cream, muted red, aged yellow, nostalgic and worn' },
  cyberpunk_neon: { label: '赛博霓虹', prompt: 'cyberpunk neon, magenta, cyan, electric purple, deep black background, futuristic' },
  forest_green: { label: '森林绿', prompt: 'forest green palette, deep emerald, moss, pine, earth brown, natural and serene' },
  sunset_orange: { label: '日落橙', prompt: 'sunset orange, warm amber, coral, peach, soft pink, romantic and warm' },
}

// ═══════════════════════════════════════════════════════════════
// 四、分层负面提示词库（新增，全网最优解）
// ═══════════════════════════════════════════════════════════════

export const NEGATIVE_PROMPTS = {
  // 第一层：通用质量底线
  quality_base: 'blurry, low resolution, grainy, noisy, pixelated, watermark, logo, text overlay, compression artifacts, jpeg artifacts, oversharpened, overexposed, underexposed, bad lighting, flat lighting, dull colors, washed out, low quality, worst quality',
  
  // 第二层：人体结构纠偏
  human_anatomy: 'deformed, distorted, disfigured, ugly, extra limbs, missing limbs, fused fingers, too many fingers, missing fingers, long neck, cross-eyed, mutated eyes, bad anatomy, bad body proportions, gross proportions, missing arms, missing legs, extra arms, extra legs, malformed limbs, missing feet, floating limbs, disconnected limbs, mutated hands, poorly drawn hands, poorly drawn face, extra faces, cloned face, duplicate, morbid, mutilated',
  
  // 第三层：视频稳定性
  video_stability: 'flickering, frame drops, shaky, camera shake, sudden color change, scene change, inconsistent lighting, motion artifacts, temporal inconsistency, face distortion, identity change, fast violent movement, jerky motion, stuttering, freeze frame, black frames, white flashes, abrupt cuts, jump cuts, scene flicker, lighting flicker, color flicker',
  
  // 第四层：角色一致性
  character_consistency: 'face drift, clothing change, hairstyle change, age change, body proportion change, style change, color inconsistency, feature drift, eye color change, skin tone change, height change, weight change, accessory disappearance, tattoo change, scar change',
  
  // 第五层：AI感去除
  ai_look: 'plastic skin, waxy skin, uncanny valley, overly smooth, airbrushed, fake, generic, stock photo, cliché, overprocessed, artificial looking, computer generated, 3d render look, cgi look, game engine look, doll like, mannequin like',
  
  // 组合：通用视频负面提示词
  video_general: '', // 下面动态生成
  
  // 组合：短剧/多镜头负面提示词
  short_drama: '', // 下面动态生成
}

// 动态生成组合负面提示词
NEGATIVE_PROMPTS.video_general = `${NEGATIVE_PROMPTS.quality_base}, ${NEGATIVE_PROMPTS.human_anatomy}, ${NEGATIVE_PROMPTS.video_stability}`
NEGATIVE_PROMPTS.short_drama = `${NEGATIVE_PROMPTS.quality_base}, ${NEGATIVE_PROMPTS.human_anatomy}, ${NEGATIVE_PROMPTS.video_stability}, ${NEGATIVE_PROMPTS.character_consistency}, ${NEGATIVE_PROMPTS.ai_look}`

// ═══════════════════════════════════════════════════════════════
// 五、角色一致性正面提示词（新增，短剧核心）
// ═══════════════════════════════════════════════════════════════

export const CHARACTER_CONSISTENCY_TAGS = (
  'consistent character appearance, same face, same hairstyle, same clothing, ' +
  'same eye color, same skin tone, stable facial features, identity preservation, ' +
  'character continuity, look consistency, feature stability'
)

export const FACE_STABILITY_TAGS = (
  'face focus sharp, facial stability, clear five senses, expressive eyes, ' +
  'distinct eyebrows, well-defined nose, clear lip contour, delicate skin texture, ' +
  'natural expression, focused gaze, layered facial lighting, consistent facial structure'
)

// ═══════════════════════════════════════════════════════════════
// 六、常用词翻译词典（保留你的原有词典，扩充）
// ═══════════════════════════════════════════════════════════════

const commonWords: Record<string, string> = {
  '猫': 'cat', '狗': 'dog', '女孩': 'girl', '男孩': 'boy',
  '樱花': 'cherry blossom', '桃花': 'peach blossom', '梅花': 'plum blossom',
  '山': 'mountain', '海': 'sea', '城市': 'city', '森林': 'forest',
  '星空': 'starry sky', '月亮': 'moon', '太阳': 'sun', '雪': 'snow',
  '雨': 'rain', '风': 'wind', '花': 'flower', '树': 'tree',
  '水': 'water', '火': 'fire', '天空': 'sky', '云': 'cloud',
  '草地': 'grass', '房子': 'house', '窗台': 'windowsill', '花园': 'garden',
  '厨房': 'kitchen', '书房': 'study room',
  '打盹': 'napping', '睡觉': 'sleeping', '跑步': 'running', '跳舞': 'dancing',
  '笑': 'smiling', '哭': 'crying', '伸懒腰': 'stretching', '打哈欠': 'yawning',
  '玩耍': 'playing', '坐着': 'sitting', '站着': 'standing', '躺着': 'lying',
  '走': 'walking', '飞': 'flying', '游': 'swimming', '看': 'looking',
  '等待': 'waiting', '思考': 'thinking',
  // 新增：专业词汇
  '转身': 'turning around', '回头': 'looking back', '奔跑': 'running fast',
  '拥抱': 'hugging', '亲吻': 'kissing', '握手': 'shaking hands',
  '喝酒': 'drinking', '吃饭': 'eating', '看书': 'reading a book',
  '看手机': 'looking at phone', '开车': 'driving a car', '骑车': 'riding a bike',
  '游泳': 'swimming', '唱歌': 'singing',
  '弹钢琴': 'playing piano', '弹吉他': 'playing guitar',
  '下雨': 'raining', '下雪': 'snowing', '刮风': 'wind blowing',
  '日出': 'sunrise', '日落': 'sunset', '黄昏': 'dusk', '黎明': 'dawn',
  '夜晚': 'night', '白天': 'daytime', '清晨': 'early morning',
  '古代': 'ancient', '现代': 'modern', '未来': 'futuristic',
  '古风': 'ancient Chinese style', '仙侠': 'xianxia fantasy',
  '武侠': 'wuxia martial arts', '都市': 'urban city',
  '校园': 'school campus', '职场': 'workplace office',
}

function translateCommonWords(text: string): string {
  let result = text
  Object.keys(commonWords).forEach(cn => {
    if (result.includes(cn)) {
      result = result.replace(new RegExp(cn, 'g'), commonWords[cn])
    }
  })
  return result
}

function cleanText(text: string): string {
  return text.replace(/[，。！？、,.!?]/g, ' ').replace(/\s+/g, ' ').trim()
}

// ═══════════════════════════════════════════════════════════════
// 七、专业提示词构建函数（六段式公式）
// ═══════════════════════════════════════════════════════════════

export interface ProfessionalPromptOptions {
  subject: string           // 主体描述（中文或英文）
  action?: string           // 动作序列
  environment?: string      // 环境描述
  styleKey?: string         // 风格key
  shotTypeKey?: string      // 景别key
  cameraMovementKey?: string // 运镜key
  lensKey?: string          // 镜头类型key
  lightingKey?: string      // 光影key
  colorPaletteKey?: string  // 色彩key
  characterConsistency?: boolean // 是否加入角色一致性标签
  type?: 'video' | 'image'  // 视频或图片
}

/**
 * 构建专业级提示词（六段式公式）
 */
export function buildProfessionalPrompt(options: ProfessionalPromptOptions): string {
  const {
    subject,
    action = '',
    environment = '',
    styleKey = '',
    shotTypeKey = '',
    cameraMovementKey = '',
    lensKey = '',
    lightingKey = '',
    colorPaletteKey = '',
    characterConsistency = false,
    type = 'video',
  } = options

  const parts: string[] = []

  // 第一段：主体+动作
  const cleanedSubject = cleanText(subject)
  const translatedSubject = translateCommonWords(cleanedSubject)
  const hasChinese = /[\u4e00-\u9fff]/.test(translatedSubject)
  const baseSubject = hasChinese ? subject : translatedSubject
  
  const subjectAction = action ? `${baseSubject}, ${action}` : baseSubject
  parts.push(subjectAction)

  // 第二段：环境
  if (environment) {
    parts.push(environment)
  }

  // 第三段：风格
  if (styleKey) {
    const styles = type === 'video' ? VIDEO_STYLES : IMAGE_STYLES
    const style = styles[styleKey]
    if (style) {
      parts.push(style.prompt)
    }
  }

  // 第四段：景别
  if (shotTypeKey && SHOT_TYPES[shotTypeKey]) {
    parts.push(SHOT_TYPES[shotTypeKey].prompt)
  }

  // 第五段：运镜
  if (cameraMovementKey && CAMERA_MOVEMENTS[cameraMovementKey]) {
    parts.push(CAMERA_MOVEMENTS[cameraMovementKey].prompt)
  }

  // 第六段：镜头类型
  if (lensKey && LENS_TYPES[lensKey]) {
    parts.push(LENS_TYPES[lensKey].prompt)
  }

  // 第七段：光影
  if (lightingKey && LIGHTING_STYLES[lightingKey]) {
    parts.push(LIGHTING_STYLES[lightingKey].prompt)
  }

  // 第八段：色彩
  if (colorPaletteKey && COLOR_PALETTES[colorPaletteKey]) {
    parts.push(COLOR_PALETTES[colorPaletteKey].prompt)
  }

  // 第九段：角色一致性（短剧专用）
  if (characterConsistency) {
    parts.push(CHARACTER_CONSISTENCY_TAGS)
    parts.push(FACE_STABILITY_TAGS)
  }

  return parts.filter(p => p && p.trim()).join(', ')
}

/**
 * 构建简单提示词（兼容旧版）
 */
export function buildPrompt(
  zhText: string,
  styleKey?: string,
  type: 'video' | 'image' = 'video',
): string {
  const cleaned = cleanText(zhText)
  const translated = translateCommonWords(cleaned)
  const hasChinese = /[\u4e00-\u9fff]/.test(translated)
  const base = hasChinese ? zhText : translated

  if (!styleKey) {
    return base
  }

  const styles = type === 'video' ? VIDEO_STYLES : IMAGE_STYLES
  const style = styles[styleKey]
  if (!style) return base

  return `${base}, ${style.prompt}`
}

/**
 * AI优化提示词（调用聊天API）
 */
export async function optimizePrompt(zhText: string): Promise<string> {
  try {
    const form = new FormData()
    form.append('message', `请把这句话翻译成专业的英文视频提示词，用于AI视频生成（Sora/可灵/即梦），要具体、有画面感，包含景别、运镜、光影、氛围：${zhText}`)
    const res = await apiFetch(API_ORIGIN + '/api/chat', { method: 'POST', body: form })
    const data = await res.json()
    if (data.ok && data.reply) {
      return data.reply.trim()
    }
    return buildPrompt(zhText)
  } catch (e) {
    return buildPrompt(zhText)
  }
}

/**
 * 获取负面提示词
 * @param level 'base' | 'video' | 'drama'
 */
export function getNegativePrompt(level: 'base' | 'video' | 'drama' = 'video'): string {
  switch (level) {
    case 'base':
      return NEGATIVE_PROMPTS.quality_base
    case 'drama':
      return NEGATIVE_PROMPTS.short_drama
    case 'video':
    default:
      return NEGATIVE_PROMPTS.video_general
  }
}
