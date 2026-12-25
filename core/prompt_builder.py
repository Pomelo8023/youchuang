"""专业镜头提示词构建工具（短剧深耕模式）

将前端选择的景别、运镜、镜头、光影、色彩等选项转换为
视频生成模型可用的英文提示词后缀。"""

# 景别映射
SHOT_TYPES = {
    "extreme_wide": "extreme wide shot, vast establishing shot",
    "wide": "wide shot, full body in frame",
    "medium_wide": "medium wide shot, knees up",
    "medium": "medium shot, waist up",
    "medium_close": "medium close-up, chest up",
    "close_up": "close-up, face and shoulders",
    "extreme_close": "extreme close-up, detail shot",
    "over_shoulder": "over-the-shoulder shot",
    "low_angle": "low angle shot, looking up",
    "high_angle": "high angle shot, looking down",
    "dutch": "dutch angle, tilted camera",
    "bird_eye": "bird's eye view, top-down shot",
}

# 运镜映射
CAMERA_MOVEMENTS = {
    "static": "static camera, locked off",
    "slow_push": "slow push in, dolly in",
    "slow_pull": "slow pull out, dolly out",
    "pan_left": "pan left",
    "pan_right": "pan right",
    "tilt_up": "tilt up",
    "tilt_down": "tilt down",
    "tracking": "tracking shot, follow subject",
    "crane_up": "crane up, rising shot",
    "crane_down": "crane down, descending shot",
    "handheld": "handheld camera, slight shake",
    "orbit": "orbit around subject, 360 rotation",
}

# 镜头类型映射
LENS_TYPES = {
    "standard": "standard lens, natural perspective",
    "wide_lens": "wide angle lens, expansive view",
    "telephoto": "telephoto lens, compressed perspective",
    "macro": "macro lens, extreme close-up detail",
    "fisheye": "fisheye lens, distorted wide view",
    "prime_50": "50mm prime lens, natural bokeh",
    "prime_85": "85mm portrait lens, creamy bokeh",
    "anamorphic": "anamorphic lens, cinematic flares",
}

# 光影映射
LIGHTING_STYLES = {
    "natural": "natural lighting, soft daylight",
    "golden_hour": "golden hour lighting, warm sunset glow",
    "blue_hour": "blue hour, cool twilight",
    "studio": "studio lighting, soft box setup",
    "rim": "rim lighting, edge light, silhouette glow",
    "backlit": "backlit, halo effect",
    "low_key": "low-key lighting, dramatic shadows",
    "high_key": "high-key lighting, bright and even",
    "neon": "neon lighting, colorful glow",
    "candle": "candlelight, warm flickering",
    "moonlight": "moonlight, cool blue night",
    "volumetric": "volumetric lighting, god rays",
}

# 色彩映射
COLOR_PALETTES = {
    "warm": "warm color palette, orange and amber tones",
    "cool": "cool color palette, blue and teal tones",
    "vintage": "vintage color grading, faded film look",
    "cinematic": "cinematic teal and orange grading",
    "monochrome": "monochrome, black and white",
    "vivid": "vivid saturated colors, high contrast",
    "pastel": "pastel colors, soft muted tones",
    "noir": "film noir, high contrast black and white",
    "sunset": "sunset colors, pink and orange gradient",
    "forest": "forest greens, natural earth tones",
    "desert": "desert warm tones, sand and ochre",
    "cyberpunk": "cyberpunk neon, magenta and cyan",
}


def build_professional_suffix(pro_options: dict) -> str:
    """将专业镜头选项转换为英文提示词后缀。

    Args:
        pro_options: 包含 shotType, cameraMovement, lens, lighting,
                     colorPalette, characterConsistency 等字段的字典。

    Returns:
        英文提示词后缀字符串，空则返回 ""。
    """
    if not pro_options:
        return ""

    parts = []

    shot = pro_options.get("shotType", "")
    if shot and shot in SHOT_TYPES:
        parts.append(SHOT_TYPES[shot])

    movement = pro_options.get("cameraMovement", "")
    if movement and movement in CAMERA_MOVEMENTS:
        parts.append(CAMERA_MOVEMENTS[movement])

    lens = pro_options.get("lens", "")
    if lens and lens in LENS_TYPES:
        parts.append(LENS_TYPES[lens])

    lighting = pro_options.get("lighting", "")
    if lighting and lighting in LIGHTING_STYLES:
        parts.append(LIGHTING_STYLES[lighting])

    color = pro_options.get("colorPalette", "")
    if color and color in COLOR_PALETTES:
        parts.append(COLOR_PALETTES[color])

    if pro_options.get("characterConsistency"):
        parts.append("consistent character appearance, same face and clothing")

    return ", ".join(parts)


def merge_pro_into_prompt(base_prompt: str, pro_options: dict) -> str:
    """将专业镜头后缀合并到基础提示词中。

    Args:
        base_prompt: 原始场景描述。
        pro_options: 专业镜头选项字典。

    Returns:
        合并后的完整提示词。
    """
    suffix = build_professional_suffix(pro_options)
    if not suffix:
        return base_prompt
    # 检测语言，中文提示词加中文分隔
    has_chinese = any("\u4e00" <= c <= "\u9fff" for c in base_prompt or "")
    separator = "。镜头语言：" if has_chinese else ". "
    return f"{base_prompt}{separator}{suffix}"
