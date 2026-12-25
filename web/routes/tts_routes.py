"""小柚语音播报路由 — 基于 Edge-TTS 生成短音频。"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import re
import tempfile
import uuid

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse

from core.audio.tts import EdgeTTSEngine

logger = logging.getLogger(__name__)

router = APIRouter(tags=["tts"])

_TTS_CACHE_DIR = os.path.join(tempfile.gettempdir(), "youchuang-tts")
os.makedirs(_TTS_CACHE_DIR, exist_ok=True)

_VOICE_RE = re.compile(r"^[A-Za-z]{2,10}-[A-Za-z0-9-]{2,60}$")
_RATE_RE = re.compile(r"^[+-]\d{1,3}%$")
_TTS_SEMAPHORE = asyncio.Semaphore(4)


@router.get("/api/tts")
async def tts(
    request: Request,
    text: str = Query(..., min_length=1, max_length=200),
    voice: str = Query("zh-CN-XiaoxiaoNeural"),
    rate: str = Query("+0%"),
):
    """生成小柚语音播报音频（音色/语速格式白名单校验 + 并发与频率限制）。"""
    text = text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="text 不能为空")
    if not _VOICE_RE.match(voice):
        raise HTTPException(status_code=422, detail="voice 格式不正确")
    if not _RATE_RE.match(rate):
        raise HTTPException(status_code=422, detail="rate 格式应为 +10% 或 -20%")

    cache_key = hashlib.md5(f"{voice}|{rate}|{text}".encode("utf-8")).hexdigest()
    cache_path = os.path.join(_TTS_CACHE_DIR, f"{cache_key}.mp3")

    if os.path.exists(cache_path) and os.path.getsize(cache_path) > 0:
        return FileResponse(cache_path, media_type="audio/mpeg")

    from web.security import client_ip, require_rate_limit
    require_rate_limit("tts", client_ip(request), 30, 60, "语音生成太频繁，请稍后再试")

    engine = EdgeTTSEngine()
    tmp_path = f"{cache_path}.{uuid.uuid4().hex}.tmp"
    try:
        async with _TTS_SEMAPHORE:
            await engine.generate(
                text=text,
                output_path=tmp_path,
                voice=voice,
                rate=rate,
            )
        os.replace(tmp_path, cache_path)
        return FileResponse(cache_path, media_type="audio/mpeg")
    except Exception as e:
        logger.error(f"[TTS] Failed: {e}")
        raise HTTPException(status_code=502, detail="语音合成失败，请稍后重试")
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
