"""一键短剧路由：故事解析 + 角色/场景资产生成。

流程：
1. POST /api/creative/parse-story   故事文本 → AI 解析出角色/场景/分镜（含台词）
2. POST /api/creative/generate-assets  角色/场景 → 自动生成参考图（锁定一致性）
"""
from __future__ import annotations
import hashlib

import asyncio
import json
import logging
import os
import re
import shutil
import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Request

from core.api.youchuang_chat import YouchuangChatAPI
from core.config import API_KEY_MISSING_MSG, get_api_key, get_selected_models
from core.audio.voices import get_voice_catalog
from web import helpers

logger = logging.getLogger(__name__)

router = APIRouter(tags=["creative-oneclick"])

# AI 解析超时/字符限制
_MAX_STORY_LEN = 8000
_MAX_RETRIES = 2

# 中文音色池（男/女分组，用于角色自动分配音色；含普通话/粤语/台湾全量 edge-tts 音色）
_MALE_VOICES = [
    "zh-CN-YunyangNeural", "zh-CN-YunxiNeural", "zh-CN-YunjianNeural",
    "zh-CN-YunhaoNeural", "zh-CN-YunfengNeural", "zh-CN-YunxiaNeural",
    "zh-CN-YunzeNeural", "zh-CN-YunfanNeural", "zh-CN-YunchenNeural",
    "zh-CN-YunmuNeural", "zh-CN-YunyeNeural", "zh-CN-YunqiuNeural",
    "zh-CN-YunjingNeural", "zh-CN-YunengNeural", "zh-CN-YunanNeural",
    "zh-CN-YunqiNeural", "zh-CN-YunchuanNeural", "zh-CN-YunhongNeural",
    "zh-CN-YunmingNeural", "zh-HK-WanLungNeural", "zh-TW-YunJheNeural",
]
_FEMALE_VOICES = [
    "zh-CN-XiaoxiaoNeural", "zh-CN-XiaoyiNeural", "zh-CN-XiaochenNeural",
    "zh-CN-XiaohanNeural", "zh-CN-XiaomengNeural", "zh-CN-XiaomoNeural",
    "zh-CN-XiaoqiuNeural", "zh-CN-XiaoruiNeural", "zh-CN-XiaoshuangNeural",
    "zh-CN-XiaoxuanNeural", "zh-CN-XiaoyanNeural", "zh-CN-XiaoyouNeural",
    "zh-CN-XiaozhenNeural", "zh-CN-XiaozhiNeural", "zh-CN-XiaoniNeural",
    "zh-CN-XiaoxueNeural", "zh-CN-XiaoyuNeural", "zh-CN-XiaoyueNeural",
    "zh-CN-XiaodanNeural", "zh-CN-XiaolianNeural",
    "zh-HK-HiuMaanNeural", "zh-HK-HiuGaaiNeural",
    "zh-TW-HsiaoChenNeural", "zh-TW-HsiaoYuNeural",
]

_PARSE_SYSTEM_PROMPT = """你是专业的短剧编剧和 AI 导演。把用户提供的故事情节，解析成可以直接用于 AI 视频生成的完整短剧结构。

要求：
1. 提取主要角色（最多6个）：给出角色名、性别（male/female）、年龄、外貌描述（用于生成角色参考图，要具体：发型、服装、五官特征）
2. 提取场景（最多8个）：给出场景名、场景描述（用于生成场景参考图，要具体：地点、环境、光线、色调）
3. 拆分成分镜（最多20个）：每个分镜包含——
   - prompt: 画面描述（直接用英文或中英混合的 AI 视频提示词，包含角色、动作、场景、镜头语言）
   - dialogue: 该分镜的台词（若无台词用空字符串）
   - character: 说话的角色名（旁白用 "旁白"，无说话人用空字符串）
   - scene: 场景名
   - duration: 时长秒数（3-10，台词长的适当加长）

只返回 JSON，格式严格如下：
{"characters":[{"name":"角色名","gender":"male","age":"20","appearance":"具体外貌描述"}],"scenes":[{"name":"场景名","description":"具体场景描述"}],"shots":[{"prompt":"画面描述","dialogue":"台词","character":"角色名","scene":"场景名","duration":5}]}"""


def _extract_json(text: str) -> dict:
    """健壮解析 LLM 返回的 JSON。"""
    text = text.strip()
    # 去代码围栏
    if text.startswith("```"):
        first_nl = text.index("\n") if "\n" in text else len(text)
        text = text[first_nl + 1:]
        if text.endswith("```"):
            text = text[:-3]
    text = text.strip()
    # 直接解析
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        pass
    # 正则提取首个 {…} 块
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group())
        except (json.JSONDecodeError, ValueError):
            pass
    raise ValueError("无法解析 AI 返回的 JSON")


def _normalize_parse_result(raw: dict) -> dict:
    """规范化解析结果，保证字段存在且类型正确。"""
    characters = []
    seen_names = set()
    for c in raw.get("characters") or []:
        if not isinstance(c, dict):
            continue
        name = str(c.get("name") or "").strip()
        if not name or name in seen_names:
            continue
        seen_names.add(name)
        characters.append({
            "name": name,
            "gender": "female" if str(c.get("gender", "male")).lower().startswith("f") else "male",
            "age": str(c.get("age") or "青年"),
            "appearance": str(c.get("appearance") or "").strip(),
        })

    scenes = []
    seen_scenes = set()
    for s in raw.get("scenes") or []:
        if not isinstance(s, dict):
            continue
        name = str(s.get("name") or "").strip()
        if not name or name in seen_scenes:
            continue
        seen_scenes.add(name)
        scenes.append({
            "name": name,
            "description": str(s.get("description") or "").strip(),
        })

    shots = []
    for sh in raw.get("shots") or []:
        if not isinstance(sh, dict):
            continue
        prompt = str(sh.get("prompt") or "").strip()
        if not prompt:
            continue
        shots.append({
            "prompt": prompt,
            "dialogue": str(sh.get("dialogue") or "").strip(),
            "character": str(sh.get("character") or "").strip(),
            "scene": str(sh.get("scene") or "").strip(),
            "duration": int(sh.get("duration") or 5),
        })
        if len(shots) >= 20:
            break

    if not shots:
        raise ValueError("解析结果中没有有效分镜")

    return {"characters": characters, "scenes": scenes, "shots": shots}


def _assign_voices(characters: list) -> dict:
    """为每个角色自动分配音色（性别优先，循环避免重复）。

    用 fallback 目录保证离线可用；完整目录存在时优先用其中的中文音色。
    """
    try:
        catalog = get_voice_catalog()
        zh_voices = []
        for lang_group in catalog.get("languages") or []:
            if lang_group.get("code") == "zh":
                zh_voices = lang_group.get("voices") or []
                break
        males = [v["id"] for v in zh_voices if v.get("gender") == "male"]
        females = [v["id"] for v in zh_voices if v.get("gender") == "female"]
        if not males:
            males = _MALE_VOICES
        if not females:
            females = _FEMALE_VOICES
    except Exception:
        males, females = _MALE_VOICES, _FEMALE_VOICES

    voice_map: dict = {}
    male_idx = female_idx = 0
    for c in characters:
        gender = c.get("gender", "male")
        pool = females if gender == "female" else males
        voice = pool[male_idx if gender != "female" else female_idx % len(pool)]
        if gender == "female":
            female_idx += 1
        else:
            male_idx += 1
        voice_map[c["name"]] = voice
    # 旁白固定用云扬（沉稳）
    voice_map.setdefault("旁白", "zh-CN-YunyangNeural")
    return voice_map


async def _call_chat_with_retry(system_prompt: str, user_prompt: str, max_tokens: int = 4096) -> str:
    """调用 Chat API，失败重试一次。"""
    api_key = get_api_key()
    if not api_key:
        raise HTTPException(status_code=400, detail=API_KEY_MISSING_MSG)
    models = get_selected_models()
    chat_model = models.get("text") or "agnes-3.0-flash"
    chat_api = YouchuangChatAPI(api_key=api_key, model=chat_model)

    last_err: Exception | None = None
    for attempt in range(_MAX_RETRIES):
        try:
            return await asyncio.to_thread(
                chat_api.chat,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                max_tokens=max_tokens,
            )
        except Exception as e:
            last_err = e
            logger.warning(f"[OneClick] Chat attempt {attempt+1} failed: {e}")
            if attempt < _MAX_RETRIES - 1:
                await asyncio.sleep(3)
    raise HTTPException(status_code=502, detail=f"AI 解析服务暂时不可用: {last_err}")


@router.post("/api/creative/parse-story")
async def parse_story(request: Request):
    """故事 → 角色/场景/分镜 解析。"""
    from web.security import client_ip, require_rate_limit, require_global_key_access
    require_global_key_access(request)
    require_rate_limit("creative_parse_story", client_ip(request), 30, 300, "解析过于频繁，请稍后再试")
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=422, detail="请求体必须是 JSON")
    story = str(data.get("story") or "").strip()
    if not story:
        raise HTTPException(status_code=422, detail="请输入故事内容")
    if len(story) > _MAX_STORY_LEN:
        raise HTTPException(status_code=422, detail=f"故事最多 {_MAX_STORY_LEN} 字符")

    try:
        content = await _call_chat_with_retry(_PARSE_SYSTEM_PROMPT, story)
        raw = _extract_json(content)
        parsed = _normalize_parse_result(raw)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[OneClick] Parse story failed: {e}")
        raise HTTPException(status_code=502, detail=f"故事解析失败: {e}")

    voice_map = _assign_voices(parsed["characters"])

    # 给分镜补上音色
    shots = parsed["shots"]
    for sh in shots:
        ch = sh["character"]
        sh["voice"] = voice_map.get(ch, "zh-CN-YunyangNeural" if ch != "旁白" else "zh-CN-XiaoxiaoNeural")

    return {
        "ok": True,
        "characters": parsed["characters"],
        "scenes": parsed["scenes"],
        "shots": shots,
        "voice_map": voice_map,
    }


@router.post("/api/creative/generate-assets")
async def generate_assets(request: Request):
    """角色/场景 → 自动生成参考图（串行生成，避免 2G 服务器压力）。"""
    from web.security import client_ip, require_rate_limit, require_global_key_access
    require_global_key_access(request)
    require_rate_limit("creative_gen_assets", client_ip(request), 20, 300, "素材生成过于频繁，请稍后再试")
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=422, detail="请求体必须是 JSON")

    characters = data.get("characters") or []
    scenes = data.get("scenes") or []
    if not characters and not scenes:
        raise HTTPException(status_code=422, detail="缺少角色或场景")

    api_key = get_api_key()
    if not api_key:
        raise HTTPException(status_code=400, detail=API_KEY_MISSING_MSG)

    # 图片生成器（沿用管道使用的生成器）
    from core.api.youchuang_image import YouchuangImageAPI
    img_api = YouchuangImageAPI(api_key=api_key)

    upload_dir = helpers.get_upload_dir()
    os.makedirs(upload_dir, exist_ok=True)

    result = {"character_images": {}, "scene_images": {}}

    # 角色/场景资产缓存目录：跨任务复用，保证角色一致性并省图片额度
    from core.config import CONFIG_DIR
    ASSET_CACHE_DIR = os.path.join(CONFIG_DIR, "creative_assets")

    async def gen_one(prompt: str, prefix: str) -> str:
        """生成单张图并返回本地路径（命中资产缓存直接复用）。"""
        # 资产缓存：同一 prompt 直接复用，避免重复生成（省额度 + 保一致性）
        cache_key = hashlib.md5(prompt.encode("utf-8")).hexdigest()[:16]
        cache_file = os.path.join(ASSET_CACHE_DIR, f"{prefix}_{cache_key}.png")
        if os.path.exists(cache_file) and os.path.getsize(cache_file) > 0:
            # 缓存命中：缓存位于配置目录，需复制到上传目录，保证返回的 /api/uploads/... 可访问
            try:
                cached_out = os.path.join(upload_dir, f"oneclick_{prefix}_{uuid.uuid4().hex[:8]}.png")
                await asyncio.to_thread(shutil.copy2, cache_file, cached_out)
                return cached_out
            except Exception as cache_err:
                logger.warning(f"[OneClick] asset cache restore failed: {cache_err}")
                # 复制失败则回退到重新生成

        fname = f"oneclick_{prefix}_{uuid.uuid4().hex[:8]}.png"
        out_path = os.path.join(upload_dir, fname)
        try:
            out = await img_api.generate_single_image(
                prompt=prompt,
                reference_image_paths=[],
                size="2K_1:1" if "char" in prefix else "2K_9:16",
            )
            # generate_single_image 返回 ImageOutput，含 save() 或 url
            if hasattr(out, "save"):
                await asyncio.to_thread(out.save, out_path)
            elif hasattr(out, "url") and out.url:
                # 下载到本地（异步线程，避免阻塞事件循环）
                import urllib.request
                await asyncio.to_thread(urllib.request.urlretrieve, out.url, out_path)
            else:
                raise RuntimeError("无法保存生成图片")
            if os.path.exists(out_path) and os.path.getsize(out_path) > 0:
                try:
                    os.makedirs(ASSET_CACHE_DIR, exist_ok=True)
                    await asyncio.to_thread(shutil.copy2, out_path, cache_file)
                except Exception as cache_err:
                    logger.warning(f"[OneClick] asset cache write failed: {cache_err}")
                return out_path
        except Exception as e:
            logger.warning(f"[OneClick] generate {prefix} failed: {e}")
        return ""

    # 串行生成角色图
    for c in characters:
        name = str(c.get("name") or "").strip()
        if not name:
            continue
        appearance = str(c.get("appearance") or "").strip()
        if not appearance:
            appearance = f"{name}，动漫风格角色立绘，全身像"
        prompt = (
            f"动漫风格角色立绘，{appearance}，"
            "全身像，干净纯白背景，电影级光影，高清细节，角色一致性参考图"
        )
        path = await gen_one(prompt, f"char_{name[:8]}")
        if path:
            result["character_images"][name] = path

    # 串行生成场景图
    for s in scenes:
        sname = str(s.get("name") or "").strip()
        if not sname:
            continue
        desc = str(s.get("description") or "").strip()
        if not desc:
            desc = f"{sname}，电影级场景"
        prompt = (
            f"电影级场景概念图，{desc}，"
            "无人，竖屏构图，统一色调，高清细节，场景一致性参考图"
        )
        path = await gen_one(prompt, f"scene_{sname[:8]}")
        if path:
            result["scene_images"][sname] = path

    # 转为可访问 URL
    def _to_url(path: str) -> str:
        if not path:
            return ""
        from web.security import with_upload_token
        fname = os.path.basename(path)
        return with_upload_token(f"/api/uploads/{fname}", fname)

    return {
        "ok": True,
        "character_images": {k: _to_url(v) for k, v in result["character_images"].items()},
        "scene_images": {k: _to_url(v) for k, v in result["scene_images"].items()},
    }


@router.get("/api/uploads/{filename}")
async def get_uploaded_file(filename: str, request: Request):
    """按文件名访问上传目录中的文件（自动生成的角色/场景图）。

    非本机请求必须携带生成接口下发的短时签名 st，避免上传图片被匿名直链访问。
    """
    from fastapi.responses import FileResponse
    from web.security import is_admin_request, is_local_client, verify_upload_token
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="非法文件名")
    if not (is_local_client(request) or is_admin_request(request) or verify_upload_token(filename, request.query_params.get("st", ""))):
        raise HTTPException(status_code=403, detail="上传文件访问凭据无效或已过期")
    path = os.path.join(helpers.get_upload_dir(), filename)
    if not os.path.exists(path) or not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(path)
