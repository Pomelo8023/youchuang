"""core.api.youchuang_models — 拉取 柚创可用模型列表（v5.0）

封装 GET /v1/models?all=true，按模型 ID 前缀分组为 text/image/video 三类。
接口失败（网络/鉴权/非 200）时回退到硬编码默认列表，保证 UI 始终可用。
"""

import logging

from core.api.http_session import http_get
from core.config import (
    MODEL_CATALOG_IDS,
    get_youchuang_base_url,
)

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT = 5

# 分组失败时的兜底列表（固定目录：用户指定的 Agnes 免费模型）
_FALLBACK = MODEL_CATALOG_IDS


def _classify(model_id: str) -> str:
    """根据模型 ID 前缀判断分组。

    - ``agnes-image*`` → image
    - ``agnes-video*`` → video
    - 其余（如 ``agnes-2.0-flash`` / ``agnes-2.5-flash``）→ text
    """
    if model_id.startswith("agnes-image"):
        return "image"
    if model_id.startswith("agnes-video"):
        return "video"
    return "text"


def fetch_available_models(api_key: str) -> dict:
    """拉取并按类型分组 柚创可用模型。

    Args:
        api_key: 柚创 API Key（Bearer Token）。

    Returns:
        {"text": [model_id, ...], "image": [...], "video": [...]}
        接口失败（网络/鉴权/非 200）时返回硬编码兜底列表。
    """
    try:
        endpoint = f"{get_youchuang_base_url('text')}/models?all=true"
        resp = http_get(
            endpoint,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code != 200:
            logger.warning(
                "[YouchuangModels] /v1/models returned HTTP %s, using fallback",
                resp.status_code,
            )
            return dict(_FALLBACK)
        data = resp.json()
        available = {item.get("id") for item in data.get("data", []) if item.get("id")}
        # 过滤到固定目录，并按目录顺序补全缺失项
        grouped = {k: [m for m in _FALLBACK[k] if m in available] for k in _FALLBACK}
        for k, ids in _FALLBACK.items():
            for m in ids:
                if m not in grouped[k]:
                    grouped[k].append(m)
        return grouped
    except Exception as e:  # noqa: BLE001
        logger.warning("[YouchuangModels] fetch failed (%s), using fallback", e)
        return dict(_FALLBACK)
