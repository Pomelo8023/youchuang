"""高级媒体能力占位开关（P2）：原生音频 / 口型同步 / 多语言译制。

当前版本只提供统一的独立接口、环境变量开关与状态探测，不包含具体外部模型适配器。
配置方式（.env 或环境变量）：
    YOUCHUANG_<FEATURE>_ENABLED=1
    YOUCHUANG_<FEATURE>_ENDPOINT=https://...
    YOUCHUANG_<FEATURE>_API_KEY=...
FEATURE 取 NATIVE_AUDIO / LIPSYNC / DUBBING。

安全约定：状态接口只返回布尔值，不回显端点地址或密钥。
"""
from __future__ import annotations

import os
from typing import Any

_TRUTHY = {"1", "true", "yes", "on"}

FEATURES: dict[str, dict[str, str]] = {
    "native_audio": {
        "label": "原生音频生成",
        "description": "由视频/语音模型直接生成与画面同步的原生音频，替代后期 TTS 拼接。",
        "env_prefix": "YOUCHUANG_NATIVE_AUDIO",
        "requires": "支持音频输出的外部视频/语音模型接口",
    },
    "lip_sync": {
        "label": "口型同步",
        "description": "根据台词音频驱动人物口型，用于数字人、短剧对白与口播场景。",
        "env_prefix": "YOUCHUANG_LIPSYNC",
        "requires": "外部口型同步模型接口与人物视频输入",
    },
    "multilingual_dubbing": {
        "label": "多语言译制",
        "description": "把台词/旁白翻译为目标语言并生成对应配音与字幕。",
        "env_prefix": "YOUCHUANG_DUBBING",
        "requires": "翻译 + 多语言语音合成外部接口",
    },
}


def _env_bool(name: str) -> bool:
    return (os.environ.get(name) or "").strip().lower() in _TRUTHY


def _env(name: str) -> str:
    return (os.environ.get(name) or "").strip()


def feature_status(feature: str) -> dict[str, Any] | None:
    meta = FEATURES.get(feature)
    if not meta:
        return None
    prefix = meta["env_prefix"]
    enabled = _env_bool(f"{prefix}_ENABLED")
    endpoint_configured = bool(_env(f"{prefix}_ENDPOINT"))
    key_configured = bool(_env(f"{prefix}_API_KEY"))
    if not enabled:
        state = "disabled"
        message = f"未开启；设置 {prefix}_ENABLED=1 后可配置"
    elif not (endpoint_configured and key_configured):
        missing = []
        if not endpoint_configured:
            missing.append(f"{prefix}_ENDPOINT")
        if not key_configured:
            missing.append(f"{prefix}_API_KEY")
        state = "enabled_unconfigured"
        message = "已开启但缺少配置：" + "、".join(missing)
    else:
        state = "adapter_pending"
        message = "开关与外部配置已就绪；当前版本尚未接入具体模型适配器"
    return {
        "feature": feature,
        "label": meta["label"],
        "description": meta["description"],
        "requires": meta["requires"],
        "enabled": enabled,
        "endpoint_configured": endpoint_configured,
        "key_configured": key_configured,
        "configured": enabled and endpoint_configured and key_configured,
        "available": False,
        "state": state,
        "message": message,
    }


def get_capabilities() -> dict[str, Any]:
    return {
        "ok": True,
        "stage": "placeholder",
        "features": [feature_status(k) for k in FEATURES],
    }


class FeatureError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def check_submit(feature: str) -> dict[str, Any]:
    """校验能力开关；当前仅占位，校验通过后仍抛 501 提示需接入适配器。"""
    status = feature_status(feature)
    if status is None:
        raise FeatureError(404, "unknown_feature", "未知的高级媒体能力")
    if not status["enabled"]:
        raise FeatureError(403, "feature_disabled", status["message"])
    if not status["configured"]:
        raise FeatureError(503, "feature_unconfigured", status["message"])
    raise FeatureError(501, "adapter_not_implemented", status["message"])
