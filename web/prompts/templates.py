"""
提示词模板库 — 全网最优解整合版
基于 Sora / 可灵 / 即梦 / Veo3 / Runway 等主流模型的最佳实践
六段式公式：[风格定义] + [景别+构图] + [运镜] + [主体+动作] + [环境+光影] + [氛围+细节]
"""

# ═══════════════════════════════════════════════════════════════
# 一、专业镜头语言库（视频生成的核心）
# ═══════════════════════════════════════════════════════════════

SHOT_TYPES = {
    "extreme_wide": "extreme wide establishing shot, aerial view, sweeping landscape, epic scale",
    "wide": "wide shot, full body in frame, environmental context, spacious composition",
    "medium_wide": "medium wide shot, from knees up, balanced subject and environment",
    "medium": "medium shot, from waist up, natural conversational framing",
    "medium_closeup": "medium close-up, from chest up, intimate and focused",
    "closeup": "close-up, face and shoulders, emotional focus, shallow depth of field",
    "extreme_closeup": "extreme close-up, detail shot, eyes or hands, macro detail, intense focus",
    "over_shoulder": "over-the-shoulder shot, conversation framing, depth and perspective",
    "low_angle": "low angle shot, looking up, heroic and powerful perspective",
    "high_angle": "high angle shot, looking down, vulnerable and observational",
    "dutch_angle": "dutch angle tilt, dynamic tension, unease and disorientation",
    "bird_eye": "bird's eye view, top-down shot, god's eye perspective, pattern and geometry",
}

CAMERA_MOVEMENTS = {
    "static": "static locked-off shot, stable and steady, no camera movement",
    "slow_push_in": "slow dolly push-in, gradual forward movement, building tension and intimacy",
    "slow_pull_out": "slow dolly pull-out, gradual backward movement, revealing context and scale",
    "pan_left": "smooth pan left, horizontal camera rotation, following action",
    "pan_right": "smooth pan right, horizontal camera rotation, following action",
    "tilt_up": "smooth tilt up, vertical camera rotation, revealing height and grandeur",
    "tilt_down": "smooth tilt down, vertical camera rotation, revealing detail below",
    "tracking": "smooth tracking shot, following subject alongside, dynamic and immersive",
    "handheld": "handheld camera, slight natural shake, documentary realism, raw and intimate",
    "crane_up": "crane boom up, rising camera movement, epic reveal and ascension",
    "crane_down": "crane boom down, descending camera movement, dramatic reveal and descent",
    "orbit": "smooth orbit around subject, 360 degree rotation, dynamic perspective shift",
    "whip_pan": "fast whip pan, rapid horizontal movement, energetic transition and motion blur",
    "zoom_in": "slow zoom in, magnifying subject, increasing focus and intensity",
    "zoom_out": "slow zoom out, widening frame, revealing context and environment",
}

LENS_TYPES = {
    "wide_24mm": "24mm wide angle lens, expansive perspective, deep depth of field, environmental focus",
    "standard_35mm": "35mm standard lens, natural perspective, balanced field of view, cinematic classic",
    "normal_50mm": "50mm normal lens, human eye perspective, natural and undistorted, versatile",
    "portrait_85mm": "85mm portrait lens, flattering compression, beautiful bokeh, subject isolation",
    "telephoto_135mm": "135mm telephoto lens, strong compression, creamy bokeh, intimate distance",
    "macro_100mm": "100mm macro lens, extreme close-up detail, tiny world, texture and precision",
    "fisheye": "fisheye lens, extreme wide angle, distorted curves, creative and surreal",
    "anamorphic": "anamorphic lens, cinematic widescreen, lens flares, oval bokeh, epic film look",
}

# ═══════════════════════════════════════════════════════════════
# 二、光影与色彩库（氛围感的关键）
# ═══════════════════════════════════════════════════════════════

LIGHTING_STYLES = {
    "golden_hour": "golden hour lighting, warm soft sunlight, long shadows, magical atmosphere, 5pm warm glow",
    "blue_hour": "blue hour lighting, cool twilight, deep blues and purples, serene and melancholic",
    "rembrandt": "Rembrandt lighting, dramatic side light, triangle of light on cheek, classic portrait",
    "butterfly": "butterfly lighting, symmetrical front light, butterfly shadow under nose, glamorous and polished",
    "split": "split lighting, half face in light half in shadow, dramatic and intense, high contrast",
    "rim": "rim lighting, backlight outlining subject, glowing edge, separation from background, ethereal",
    "neon": "neon lighting, vibrant pink and cyan glow, cyberpunk atmosphere, reflective surfaces, moody",
    "candlelight": "candlelight, warm flickering flame, intimate and cozy, deep shadows, romantic mood",
    "overcast": "overcast soft light, diffused and even, no harsh shadows, gentle and muted, natural",
    "studio": "studio lighting, controlled softboxes, clean and professional, even illumination, commercial look",
    "moonlight": "moonlight, cool blue night light, soft silver glow, mysterious and quiet, nocturnal atmosphere",
    "sunset": "sunset backlight, warm orange rim light, lens flare, silhouettes, romantic and epic",
}

COLOR_PALETTES = {
    "warm_earth": "warm earth tones, terracotta, ochre, burnt sienna, deep brown, cozy and grounded",
    "cool_ocean": "cool ocean tones, deep blue, teal, aqua, seafoam, calm and refreshing",
    "pastel_dream": "soft pastel palette, blush pink, lavender, mint, baby blue, dreamy and gentle",
    "noir_contrast": "high contrast black and white, deep blacks, bright whites, dramatic shadows, film noir",
    "vintage_faded": "vintage faded colors, warm cream, muted red, aged yellow, nostalgic and worn",
    "cyberpunk_neon": "cyberpunk neon, magenta, cyan, electric purple, deep black background, futuristic",
    "forest_green": "forest green palette, deep emerald, moss, pine, earth brown, natural and serene",
    "sunset_orange": "sunset orange, warm amber, coral, peach, soft pink, romantic and warm",
    "monochrome_grey": "monochrome grey scale, subtle tonal variations, elegant and minimalist, timeless",
    "japanese_wabi": "Japanese wabi-sabi, muted beige, grey-green, rust, natural textures, quiet and imperfect",
}

# ═══════════════════════════════════════════════════════════════
# 三、风格模板库（升级你的现有风格）
# ═══════════════════════════════════════════════════════════════

IMAGE_STYLE_TEMPLATES = {
    "chinese": {
        "style_prompt": "Chinese aesthetic, oriental elegance, traditional Chinese style, ink wash painting blended with photorealism, soft golden hour lighting, serene atmosphere, 8k ultra-detailed",
    },
    "healing": {
        "style_prompt": "healing style, soft warm lighting, pastel color palette, cozy atmosphere, peaceful and heartwarming mood, gentle bokeh, film photography aesthetic",
    },
    "realistic": {
        "style_prompt": "photorealistic, natural skin texture, professional photography, soft Rembrandt lighting, shallow depth of field, 8k ultra-sharp details",
    },
    "anime": {
        "style_prompt": "anime style illustration, vibrant colors, clean line art, detailed expressive eyes, soft cel-shading, cinematic composition, masterpiece",
    },
    "cyberpunk": {
        "style_prompt": "cyberpunk aesthetic, neon pink and cyan color scheme, blade runner style, rain-slicked streets, holographic advertisements, cinematic lighting, 8k detailed",
    },
    "cinematic": {
        "style_prompt": "cinematic film still, 35mm anamorphic lens, shallow depth of field, dramatic lighting, color graded, movie scene, high production value",
    },
    "documentary": {
        "style_prompt": "documentary photography, natural lighting, candid moment, authentic and raw, photojournalism style, real life capture",
    },
    "commercial": {
        "style_prompt": "commercial advertising photography, studio lighting, crisp and clean, product focus, high end commercial look, magazine quality",
    },
    # 前端 promptBuilder.ts 已有但后端缺失的两种风格（缺失会导致风格词被静默丢弃）
    "ink": {
        "style_prompt": "traditional Chinese ink wash painting, flowing brushstrokes, misty mountains, generous negative space, poetic and serene atmosphere, monochrome with subtle sepia accents, rice paper texture",
    },
    "ghibli": {
        "style_prompt": "hand-painted anime illustration in the style of classic Japanese animation, soft watercolor backgrounds, lush natural scenery, warm nostalgic sunlight, gentle expressive characters, delicate linework",
    },
}

# ═══════════════════════════════════════════════════════════════
# 四、分层负面提示词库（全网最优解）
# ═══════════════════════════════════════════════════════════════

# 第一层：通用质量底线（所有视频必加）
NEGATIVE_QUALITY_BASE = (
    "blurry, low resolution, grainy, noisy, pixelated, watermark, logo, text overlay, "
    "compression artifacts, jpeg artifacts, oversharpened, overexposed, underexposed, "
    "bad lighting, flat lighting, dull colors, washed out, low quality, worst quality"
)

# 第二层：人体结构纠偏（人物相关必加）
NEGATIVE_HUMAN_ANATOMY = (
    "deformed, distorted, disfigured, ugly, extra limbs, missing limbs, fused fingers, "
    "too many fingers, missing fingers, long neck, cross-eyed, mutated eyes, bad anatomy, "
    "bad body proportions, gross proportions, missing arms, missing legs, extra arms, extra legs, "
    "malformed limbs, missing feet, floating limbs, disconnected limbs, mutated hands, "
    "poorly drawn hands, poorly drawn face, extra faces, cloned face, duplicate, morbid, mutilated"
)

# 第三层：视频稳定性（视频特有，连续帧一致性+40%）
NEGATIVE_VIDEO_STABILITY = (
    "flickering, frame drops, shaky, camera shake, sudden color change, scene change, "
    "inconsistent lighting, motion artifacts, temporal inconsistency, face distortion, identity change, "
    "fast violent movement, jerky motion, stuttering, freeze frame, black frames, white flashes, "
    "abrupt cuts, jump cuts, scene flicker, lighting flicker, color flicker"
)

# 第四层：角色一致性（多镜头/短剧必加）
NEGATIVE_CHARACTER_CONSISTENCY = (
    "face drift, clothing change, hairstyle change, age change, body proportion change, "
    "style change, color inconsistency, feature drift, eye color change, skin tone change, "
    "height change, weight change, accessory disappearance, tattoo change, scar change"
)

# 第五层：AI感去除（避免典型AI味）
NEGATIVE_AI_LOOK = (
    "plastic skin, waxy skin, uncanny valley, overly smooth, airbrushed, fake, "
    "generic, stock photo, cliché, overprocessed, artificial looking, computer generated, "
    "3d render look, cgi look, game engine look, doll like, mannequin like"
)

# 组合：通用视频负面提示词（第一层+第二层+第三层）
NEGATIVE_VIDEO_GENERAL = (
    NEGATIVE_QUALITY_BASE + ", " +
    NEGATIVE_HUMAN_ANATOMY + ", " +
    NEGATIVE_VIDEO_STABILITY
)

# 组合：短剧/多镜头负面提示词（全部五层）
NEGATIVE_SHORT_DRAMA = (
    NEGATIVE_QUALITY_BASE + ", " +
    NEGATIVE_HUMAN_ANATOMY + ", " +
    NEGATIVE_VIDEO_STABILITY + ", " +
    NEGATIVE_CHARACTER_CONSISTENCY + ", " +
    NEGATIVE_AI_LOOK
)

# 旧版兼容：视频防崩坏负面词
VIDEO_ANTI_DEGRADATION_NEGATIVE = NEGATIVE_VIDEO_GENERAL

# ═══════════════════════════════════════════════════════════════
# 五、视频防崩坏正面约束
# ═══════════════════════════════════════════════════════════════

VIDEO_STABILITY_TAGS = (
    "smooth natural motion, consistent lighting throughout, stable camera, "
    "no sudden changes, maintaining subject identity, consistent color grading, "
    "temporal coherence, fluid motion, natural movement, steady framing"
)

# ═══════════════════════════════════════════════════════════════
# 六、角色一致性正面提示词（短剧核心）
# ═══════════════════════════════════════════════════════════════

CHARACTER_CONSISTENCY_TAGS = (
    "consistent character appearance, same face, same hairstyle, same clothing, "
    "same eye color, same skin tone, stable facial features, identity preservation, "
    "character continuity, look consistency, feature stability"
)

# 面部特征锚定词（保证五官稳定）
FACE_STABILITY_TAGS = (
    "face focus sharp, facial stability, clear five senses, expressive eyes, "
    "distinct eyebrows, well-defined nose, clear lip contour, delicate skin texture, "
    "natural expression, focused gaze, layered facial lighting, consistent facial structure"
)

# ═══════════════════════════════════════════════════════════════
# 七、中国审美正面词（通用化）
# ═══════════════════════════════════════════════════════════════

CHINESE_POSITIVE = (
    "elegant oriental aesthetic, refined composition, soft natural lighting, "
    "harmonious color palette, subtle details, photorealistic, 8k ultra-detailed"
)

STYLES_NEED_CHINESE = ["中国风", "写实风", "治愈风"]

# ═══════════════════════════════════════════════════════════════
# 八、提示词翻译 System Prompt（升级为专业版）
# ═══════════════════════════════════════════════════════════════

VIDEO_PROMPT_SYSTEM = (
    "You are a professional AI video prompt engineer for Sora, Kling, Jimeng, and Veo3. "
    "Translate the user's Chinese description into ONE professional English video prompt. "
    "Use the six-part formula: [Style] + [Shot Type+Framing] + [Camera Movement] + "
    "[Subject+Action Sequence] + [Environment+Lighting] + [Atmosphere+Details]. "
    "Be specific and visual, use cinematic terminology, describe actions in beats not vague adjectives. "
    "Do NOT chat, do NOT ask questions, do NOT add explanations. "
    "Output ONLY the English prompt, nothing else."
)

IMAGE_PROMPT_SYSTEM = (
    "You are a professional AI image prompt engineer for Midjourney, DALL-E, and Stable Diffusion. "
    "Translate the user's Chinese description into ONE professional English image prompt. "
    "Preserve the user's intent exactly — do not add or remove subjects, objects, or scenes. "
    "Include lighting, composition, lens type, and style keywords for professional quality. "
    "Do NOT chat, do NOT ask questions, do NOT add explanations. "
    "Output ONLY the English prompt, nothing else."
)

# 编剧/分镜 System Prompt（短剧核心）
SCREENWRITER_SYSTEM = (
    "You are a professional screenwriter and storyboard artist for AI short drama production. "
    "Break down the user's story into individual shots (5-15 seconds each). "
    "For each shot provide: [Shot Number], [Duration], [Shot Type], [Camera Movement], "
    "[Character Appearance (EXACT same description every shot for consistency)], "
    "[Action Sequence], [Dialogue], [Environment+Lighting], [Atmosphere]. "
    "Maintain strict character consistency — repeat the exact same appearance description in every shot. "
    "Use three-act structure: Setup (25%) → Confrontation (50%) → Resolution (25%). "
    "Output in structured JSON format, no extra commentary."
)

# 角色设定 System Prompt
CHARACTER_DESIGN_SYSTEM = (
    "You are a professional character designer for AI video production. "
    "Create a detailed character profile that ensures consistency across multiple shots. "
    "Include: [Basic Features: gender, age, hair color/style, eye color, body type], "
    "[Signature Outfit: complete outfit description with colors, style, materials], "
    "[Distinctive Features: tattoos, scars, accessories, glasses], "
    "[Personality: expressed through posture and expression], "
    "[Visual Anchor Phrase: a single sentence that captures the character's look, to be repeated in every shot]. "
    "Be specific and visual, avoid vague descriptions. "
    "Output in structured format, no extra commentary."
)

# ═══════════════════════════════════════════════════════════════
# 九、专业视频提示词模板（直接可用）
# ═══════════════════════════════════════════════════════════════

PROFESSIONAL_VIDEO_TEMPLATES = {
    "cinematic_person": (
        "{subject}, {action}, {environment}, "
        "cinematic film still, 35mm anamorphic lens, {shot_type}, {camera_movement}, "
        "{lighting}, shallow depth of field, color graded, high production value, 8k ultra-detailed"
    ),
    "documentary": (
        "{subject}, {action}, {environment}, "
        "documentary style, natural lighting, candid moment, {shot_type}, handheld camera, "
        "authentic and raw, photojournalism, real life capture, 4k detailed"
    ),
    "music_video": (
        "{subject}, {action}, {environment}, "
        "music video style, dynamic lighting, {shot_type}, {camera_movement}, "
        "rhythmic editing, vibrant colors, artistic composition, high energy, 8k"
    ),
    "commercial": (
        "{subject}, {action}, {environment}, "
        "commercial advertising, studio lighting, {shot_type}, smooth {camera_movement}, "
        "crisp and clean, product focus, high end commercial look, magazine quality, 8k"
    ),
    "short_drama": (
        "{character_appearance}, {action}, {dialogue}, {environment}, "
        "{shot_type}, {camera_movement}, {lighting}, "
        "consistent character appearance, same face, same clothing, identity preservation, "
        "cinematic short drama, emotional performance, film grade, 8k ultra-detailed"
    ),
}

# ═══════════════════════════════════════════════════════════════
# 十、提示词质量自检清单（生成后检查）
# ═══════════════════════════════════════════════════════════════

PROMPT_QUALITY_CHECKLIST = [
    "是否包含具体的景别（特写/中景/远景等）？",
    "是否包含镜头运动（推/拉/摇/移/跟等）？",
    "是否包含具体的光影描述（黄金时刻/伦勃朗光/霓虹等）？",
    "动作描述是否具体（用beats描述，不是模糊形容词）？",
    "是否包含环境和氛围细节？",
    "人物描述是否完整（外貌/服装/表情/动作）？",
    "是否包含风格和画质标签？",
    "负面提示词是否针对具体问题（不是堆砌）？",
    "多镜头时角色描述是否完全一致？",
    "空间坐标是否用camera-left/right（避免歧义）？",
]
