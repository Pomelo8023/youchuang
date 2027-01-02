"""模型能力表：前端按模型动态渲染表单，后端按模型裁剪参数。

原则：
- Agnes 2.5 / 2.0 使用已验证的能力与参数范围；
- 第三方网关模型（Infistar / 自定义）先按通用视频网关协议给出一组稳妥能力，
  具体是否支持首尾帧、参考音频等以网关实际实现为准，前端会显示提示；
- 所有时长/比例都会落到能力表允许的最近档位，避免把不支持的参数发给上游。
"""

from __future__ import annotations

from typing import Iterable, Optional

MODEL_25 = "agnes-video-2.5-flash"
MODEL_20 = "agnes-video-v2.0"

# 第三方常见预设：展示名 + 公开资料能力模板（具体是否生效仍取决于网关实现）
_EXTERNAL_DISPLAY_NAMES = {
    "doubao-seedance-2.0-mini": "豆包 Seedance 2.0 Mini",
    "wan3.0-video": "Wan 3.0 Video",
    "happywan": "HappyWan",
    "jimeng-video-3.0": "即梦 Video 3.0",
    "minimax-h3": "MiniMax H3",
}

_EXTERNAL_MODEL_PRESETS = {
    "doubao-seedance-2.0-mini": {
        "durations": [5, 10, 15],
        "supports": {"max_reference_images": 9, "max_reference_audios": 3},
        "notes": "公开资料支持最长约 15 秒、最多 9 张参考图；实际可用参数以当前网关/模型版本为准。",
    },
    "wan3.0-video": {
        "durations": [5, 10, 15],
        "supports": {"max_reference_images": 4, "max_reference_audios": 3},
        "notes": "公开资料支持最长约 15 秒；Wan 3.0 在部分网关仅 480p，实际以网关为准。",
    },
    "happywan": {
        "durations": [5, 10, 15, 20, 30, 45],
        "supports": {"max_reference_images": 9, "max_reference_audios": 3},
        "notes": "公开资料支持最长约 45 秒与多组参考素材；实际可用时长/参考图数量以网关为准。",
    },
    "jimeng-video-3.0": {
        "durations": [5, 10, 15],
        "supports": {"max_reference_images": 4, "max_reference_audios": 3},
        "notes": "即梦 Video 3.0 预设支持最长约 15 秒；具体能力以网关返回为准。",
    },
    "minimax-h3": {
        "durations": [5, 10, 15],
        "supports": {"max_reference_images": 4, "max_reference_audios": 3},
        "notes": "MiniMax H3 预设支持最长约 15 秒与 768p/1080p；实际能力以网关为准。",
    },
}

_RATIO_VALUES = {
    "21:9": 21 / 9,
    "16:9": 16 / 9,
    "3:2": 3 / 2,
    "4:3": 4 / 3,
    "1:1": 1.0,
    "3:4": 3 / 4,
    "2:3": 2 / 3,
    "9:16": 9 / 16,
}

_AGNES_25 = {
    "provider": "agnes",
    "display_name": "Agnes Video 2.5 Flash",
    "known_preset": True,
    "modes": [
        {"value": "text", "label": "文生视频"},
        {"value": "reference", "label": "图生 / 多参考图"},
        {"value": "keyframe", "label": "首尾帧"},
    ],
    "durations": [5, 10, 15, 18, 20],
    "ratios": ["21:9", "16:9", "4:3", "1:1", "3:4", "9:16"],
    "default_duration": 5,
    "default_ratio": "9:16",
    "supports": {
        "reference_images": True,
        "max_reference_images": 5,
        "first_frame": True,
        "last_frame": True,
        "reference_audio": True,
        "max_reference_audios": 3,
        "seed": True,
        "negative_prompt": False,
        "resolution_level": True,
    },
    "notes": "首尾帧使用 keyframe 模式；多参考图最多 5 张；排队满时会挂着重试。",
}

_AGNES_20 = {
    "provider": "agnes",
    "display_name": "Agnes Video 2.0",
    "known_preset": True,
    "modes": [
        {"value": "text", "label": "文生视频"},
        {"value": "reference", "label": "图生视频"},
        {"value": "keyframe", "label": "首尾帧"},
    ],
    "durations": [5, 10],
    "ratios": ["16:9", "1:1", "9:16"],
    "default_duration": 5,
    "default_ratio": "9:16",
    "supports": {
        "reference_images": True,
        "max_reference_images": 1,
        "first_frame": True,
        "last_frame": True,
        "reference_audio": False,
        "max_reference_audios": 0,
        "seed": True,
        "negative_prompt": True,
        "resolution_level": False,
    },
    "notes": "老通道，支持 5/10 秒与文生/图生/首尾帧；不可用时会在智能模式下切换到 2.5。",
}

_EXTERNAL_GENERIC = {
    "provider": "external",
    "display_name": "",
    "known_preset": False,
    "modes": [
        {"value": "text", "label": "文生视频"},
        {"value": "reference", "label": "图生 / 多参考图"},
        {"value": "keyframe", "label": "首尾帧"},
    ],
    "durations": [5, 10],
    "ratios": ["21:9", "16:9", "4:3", "1:1", "3:4", "9:16"],
    "default_duration": 5,
    "default_ratio": "9:16",
    "supports": {
        "reference_images": True,
        "max_reference_images": 4,
        "first_frame": True,
        "last_frame": True,
        "reference_audio": True,
        "max_reference_audios": 3,
        "seed": True,
        "negative_prompt": False,
        "resolution_level": True,
    },
    "notes": "第三方网关按通用协议提交参数；首尾帧/参考音频等是否生效取决于该模型网关，建议先小成本测试。",
}


def normalize_video_model(model: Optional[str]) -> str:
    m = (model or "").strip()
    if m == "agnes-video-2.0":
        return MODEL_20
    return m or MODEL_25


def is_external_video_model(model: Optional[str]) -> bool:
    return not normalize_video_model(model).startswith("agnes-")


def get_video_capabilities(model: Optional[str] = None) -> dict:
    """返回视频模型能力描述（供 /api/model-capabilities 和提交时裁剪使用）。"""
    m = normalize_video_model(model)
    if m == MODEL_25:
        caps = dict(_AGNES_25)
    elif m == MODEL_20:
        caps = dict(_AGNES_20)
    else:
        caps = dict(_EXTERNAL_GENERIC)
        caps["display_name"] = _EXTERNAL_DISPLAY_NAMES.get(m, m)
        caps["known_preset"] = m in _EXTERNAL_DISPLAY_NAMES
        preset = _EXTERNAL_MODEL_PRESETS.get(m)
        if preset:
            if preset.get("durations"):
                caps["durations"] = list(preset["durations"])
            if preset.get("supports"):
                merged = dict(caps["supports"])
                merged.update(preset["supports"])
                caps["supports"] = merged
            if preset.get("notes"):
                caps["notes"] = preset["notes"]
    caps["model"] = m
    # 深拷贝，避免调用方改动模块级常量
    caps["modes"] = [dict(x) for x in caps["modes"]]
    caps["durations"] = list(caps["durations"])
    caps["ratios"] = list(caps["ratios"])
    caps["supports"] = dict(caps["supports"])
    return caps


def _nearest(value: float, allowed: Iterable[float]) -> float:
    return min(allowed, key=lambda x: abs(x - value))


def clamp_duration(model: Optional[str], duration: Optional[int]) -> int:
    caps = get_video_capabilities(model)
    allowed = caps["durations"]
    try:
        val = int(duration) if duration else int(caps["default_duration"])
    except (TypeError, ValueError):
        val = int(caps["default_duration"])
    if val in allowed:
        return val
    if val <= allowed[0]:
        return int(allowed[0])
    if val >= allowed[-1]:
        return int(allowed[-1])
    # 选择更接近的档位，避免 5 秒变 10 秒导致成本翻倍
    return int(_nearest(float(val), [float(x) for x in allowed]))


def ratio_from_size(model: Optional[str], width: Optional[int], height: Optional[int]) -> str:
    """按模型允许的比例，把宽高归到最接近的标准比例。

    注意：竖屏 768x1152 是 2:3，但在视频接口里应归到 9:16（而不是 3:4），
    所以按常见的视频比例分档，而不是单纯取相对误差最小。
    """
    caps = get_video_capabilities(model)
    allowed = caps["ratios"]
    try:
        w = float(width or 0)
        h = float(height or 0)
    except (TypeError, ValueError):
        w = h = 0
    if w <= 0 or h <= 0:
        return caps["default_ratio"]
    target = w / h
    if target >= 1.9 and "21:9" in allowed:
        preferred = "21:9"
    elif target >= 1.45:
        preferred = "16:9"
    elif target >= 1.15:
        preferred = "4:3"
    elif target >= 0.85:
        preferred = "1:1"
    elif target > 0.7:
        preferred = "3:4"
    else:
        preferred = "9:16"
    if preferred in allowed:
        return preferred
    # 当前模型没有这个比例时，按宽/竖方向找最接近的可用比例
    if target >= 1.0:
        landscape = [r for r in allowed if _RATIO_VALUES.get(r, 1.0) >= 1.0]
        pool = landscape or allowed
    else:
        portrait = [r for r in allowed if _RATIO_VALUES.get(r, 1.0) <= 1.0]
        pool = portrait or allowed
    return min(pool, key=lambda r: abs(_RATIO_VALUES.get(r, 1.0) - target) / max(target, 0.01))


def normalize_ratio(model: Optional[str], ratio: Optional[str]) -> str:
    caps = get_video_capabilities(model)
    allowed = caps["ratios"]
    r = (ratio or "").strip()
    if r in allowed:
        return r
    if r in _RATIO_VALUES:
        target = _RATIO_VALUES[r]
        return min(allowed, key=lambda x: abs(_RATIO_VALUES.get(x, 1.0) - target))
    return caps["default_ratio"]


def clamp_mode(model: Optional[str], mode: Optional[str]) -> str:
    """把各种旧模式名归到能力表中的 text / reference / keyframe。"""
    caps = get_video_capabilities(model)
    allowed = [m["value"] for m in caps["modes"]]
    raw = (mode or "").strip().lower()
    mapping = {
        "t2v": "text",
        "text": "text",
        "i2v": "reference",
        "ti2vid": "reference",
        "reference": "reference",
        "keyframes": "keyframe",
        "keyframe": "keyframe",
    }
    val = mapping.get(raw, "text")
    return val if val in allowed else allowed[0]