"""高级媒体能力占位路由：状态查询与统一提交入口（待接入外部模型适配器）。"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request

from core.advanced_media import FeatureError, check_submit, get_capabilities
from web.security import client_ip, require_rate_limit

logger = logging.getLogger(__name__)
router = APIRouter(tags=["advanced-media"])


@router.get("/api/capabilities/advanced-media")
async def advanced_media_capabilities():
    """返回原生音频 / 口型同步 / 多语言译制的开关与配置状态（不含密钥/端点）。"""
    return get_capabilities()


@router.post("/api/advanced-media/{feature}")
async def submit_advanced_media(feature: str, request: Request):
    """统一高级媒体能力提交入口（当前为占位实现，未接入适配器时返回明确状态码）。"""
    require_rate_limit("advanced_media", client_ip(request), 20, 60, "请求过于频繁，请稍后再试")
    try:
        body = await request.json()
    except Exception:
        body = None
    if body is not None and not isinstance(body, dict):
        raise HTTPException(status_code=422, detail="请求体必须为 JSON 对象")
    try:
        check_submit(feature)
    except FeatureError as e:
        logger.info(f"[AdvancedMedia] feature={feature} rejected: {e.code} ({e.status_code})")
        raise HTTPException(status_code=e.status_code, detail={"code": e.code, "message": e.message})
