"""日常对话路由 — 基于 柚创 Chat API。"""
from __future__ import annotations

import asyncio
import os
import logging
import random
import datetime
import json

# 仅在 Linux 服务器证书包存在时才覆盖（本地 Windows 由 certifi/系统证书托管），
# 否则写死 Linux 路径会导致 HTTPS 请求报 "Could not find a suitable TLS CA certificate bundle"。
_CA_BUNDLE = "/etc/ssl/certs/ca-certificates.crt"
if os.path.exists(_CA_BUNDLE):
    os.environ.setdefault("SSL_CERT_FILE", _CA_BUNDLE)
    os.environ.setdefault("REQUESTS_CA_BUNDLE", _CA_BUNDLE)

from fastapi import APIRouter, Form, HTTPException, Request, BackgroundTasks

from core.api.youchuang_chat import YouchuangChatAPI as 柚创ChatAPI
from core.config import API_KEY_MISSING_MSG, get_api_key, get_selected_models
from web.prompts.templates import VIDEO_PROMPT_SYSTEM, IMAGE_PROMPT_SYSTEM

logger = logging.getLogger(__name__)

router = APIRouter(tags=["chat"])


CHINESE_STYLE_KEYWORDS = [
    "古风", "国风", "汉服", "水墨", "诗词", "山水",
    "园林", "灯笼", "唐", "宋", "故宫", "长城",
]

CHINESE_STYLE_TEMPLATES = {
    "诗词": "ink wash painting aesthetic, misty mountains, poetic composition, serene river, solitary figure, contemplative atmosphere, warm golden lighting",
    "古风": "ancient Chinese aesthetic, traditional architecture with curved roofs, red lanterns, flowing silk robes, soft diffused lighting, romantic bokeh, cinematic composition",
    "水墨": "traditional Chinese ink wash painting style, flowing brushstrokes, negative space, misty atmosphere, poetic and meditative mood",
    "山水": "Chinese landscape painting, towering misty mountains, cascading waterfall, pine trees, small pavilion, serene atmosphere, golden hour lighting, epic cinematic composition",
    "园林": "classical Chinese garden, koi pond, moon gate, bamboo grove, stone pathway, soft dappled sunlight, peaceful and contemplative mood, detailed textures",
    "汉服": "elegant traditional Hanfu dress, flowing silk fabric, ancient Chinese palace garden background, soft golden lighting, graceful movement, cinematic composition",
    "国风": "modern Chinese aesthetic, traditional elements with contemporary elegance, warm golden and red accents, refined composition, cinematic lighting",
    "灯笼": "traditional Chinese red lanterns, warm glowing light, festive atmosphere, ancient street background, soft bokeh, cinematic night scene",
    "唐": "Tang dynasty aesthetic, grand palace architecture, flowing silk robes, warm candlelight, golden ornaments, epic cinematic composition",
    "宋": "Song dynasty aesthetic, elegant minimalism, ink wash painting influence, soft natural lighting, poetic atmosphere, refined composition",
    "故宫": "Forbidden City architecture, red walls and golden roofs, symmetrical composition, warm afternoon light, majestic atmosphere, cinematic wide shot",
    "长城": "Great Wall of China, majestic mountain landscape, golden hour lighting, epic scale, cinematic aerial view, misty atmosphere",
}

DEFAULT_STYLE_PROMPT = (
    "cinematic cozy atmosphere, soft natural lighting, warm color palette, "
    "gentle camera movement, high quality, detailed textures"
)


def _detect_chinese_style(text: str) -> str:
    for keyword in CHINESE_STYLE_KEYWORDS:
        if keyword in text:
            return CHINESE_STYLE_TEMPLATES.get(keyword, "")
    return ""


def _detect_intent(text: str) -> dict:
    chat_keywords = ["你好", "谢谢", "你是谁", "在吗", "嗨", "哈喽", "hello", "hi"]
    if any(k in text.lower() for k in chat_keywords) and len(text) < 10:
        return {"intent": "chat", "video_mode": None, "style": ""}

    image_keywords = ["画", "图片", "照片", "插画", "海报", "封面", "壁纸", "头像"]
    if any(k in text for k in image_keywords):
        chinese_style = _detect_chinese_style(text)
        return {"intent": "image", "video_mode": None, "style": chinese_style or DEFAULT_STYLE_PROMPT}

    poetry_keywords = ["诗", "古诗", "诗词", "宋词", "唐诗"]
    if any(k in text for k in poetry_keywords):
        return {"intent": "video", "video_mode": "poetry", "style": CHINESE_STYLE_TEMPLATES.get("诗词", "")}

    anchor_keywords = ["口播", "数字人", "主播", "出镜"]
    if any(k in text for k in anchor_keywords):
        return {"intent": "video", "video_mode": "anchor", "style": "professional studio lighting, clean background, natural skin texture, high quality"}

    manuscript_keywords = ["文稿", "文章", "解说", "纪录片"]
    if any(k in text for k in manuscript_keywords):
        return {"intent": "video", "video_mode": "manuscript", "style": "documentary style, soft natural lighting, cinematic composition, high quality"}

    chinese_style = _detect_chinese_style(text)
    return {"intent": "video", "video_mode": "simple", "style": chinese_style or DEFAULT_STYLE_PROMPT}


@router.post("/api/chat/auto-create")
async def chat_auto_create(request: Request):
    from web.security import client_ip, require_rate_limit, require_global_key_access
    require_global_key_access(request)
    require_rate_limit("chat_auto_create", client_ip(request), 30, 300, "操作过于频繁，请稍后再试")
    api_key = get_api_key()
    if not api_key:
        raise HTTPException(status_code=400, detail=API_KEY_MISSING_MSG)

    content_type = request.headers.get('content-type', '')

    if 'application/json' in content_type:
        try:
            data = await request.json()
            message = data.get('message', '').strip()
        except:
            message = ''
    else:
        form = await request.form()
        message = form.get('message', '').strip()

    if not message:
        raise HTTPException(status_code=422, detail="消息不能为空")
    if len(message) > 2000:
        raise HTTPException(status_code=422, detail="消息最多 2000 字符")

    intent_info = _detect_intent(message)

    if intent_info["intent"] == "chat":
        return {"ok": True, "intent": "chat", "reply": None, "video_mode": None,
                "optimized_prompt": None, "params": None}

    models = get_selected_models()
    header_model = request.headers.get("x-chat-model", "").strip()
    chat_model = models.get("text") or header_model or "agnes-3.0-flash"
    chat_api = 柚创ChatAPI(api_key=api_key, model=chat_model)

    try:
        if intent_info["intent"] == "image":
            reply = await asyncio.to_thread(
                chat_api.chat, system_prompt=IMAGE_PROMPT_SYSTEM, user_prompt=message, max_tokens=512
            )
        else:
            reply = await asyncio.to_thread(
                chat_api.chat, system_prompt=VIDEO_PROMPT_SYSTEM, user_prompt=message, max_tokens=512
            )
        optimized_prompt = reply.strip()
    except Exception as e:
        logger.error(f"[AutoCreate] Prompt optimization failed: {e}")
        optimized_prompt = f"{message}, {intent_info['style']}"

    if intent_info["style"] and intent_info["style"] not in optimized_prompt:
        optimized_prompt = f"{optimized_prompt}, {intent_info['style']}"

    params = {"seconds": 5, "frame_rate": 24, "num_frames": 121, "width": 768, "height": 1152, "ratio": "9:16"}

    if intent_info["intent"] == "image":
        reply_text = "好的，我来为你画一幅画，稍等一下～"
    elif intent_info["video_mode"] == "poetry":
        reply_text = "这首诗很有意境，我来为它配上画面，稍等一下～"
    elif intent_info["video_mode"] == "anchor":
        reply_text = "好的，我来让数字人为你播报，稍等一下～"
    elif intent_info["video_mode"] == "manuscript":
        reply_text = "好的，我来把文稿变成视频，稍等一下～"
    else:
        reply_text = "好的，我来为你生成视频，稍等一下～"

    return {"ok": True, "intent": intent_info["intent"], "video_mode": intent_info["video_mode"],
            "optimized_prompt": optimized_prompt, "params": params, "reply": reply_text}


@router.post("/api/prompt/enhance")
async def enhance_prompt(request: Request):
    from web.security import client_ip, require_rate_limit, require_global_key_access
    require_global_key_access(request)
    require_rate_limit("prompt_enhance", client_ip(request), 30, 300, "操作过于频繁，请稍后再试")
    api_key = get_api_key()
    if not api_key:
        raise HTTPException(status_code=400, detail=API_KEY_MISSING_MSG)

    content_type = request.headers.get('content-type', '')

    if 'application/json' in content_type:
        try:
            data = await request.json()
            message = data.get('message', '').strip()
        except:
            message = ''
    else:
        form = await request.form()
        message = form.get('message', '').strip()

    if not message:
        raise HTTPException(status_code=422, detail="消息不能为空")

    models = get_selected_models()
    header_model = request.headers.get("x-chat-model", "").strip()
    chat_model = models.get("text") or header_model or "agnes-3.0-flash"
    chat_api = 柚创ChatAPI(api_key=api_key, model=chat_model)

    system_prompt = (
        "You are a video prompt translation engine. "
        "Translate the user's Chinese description into ONE English video prompt. "
        "Do NOT chat, do NOT ask questions, do NOT add explanations. "
        "Output ONLY the English prompt, nothing else."
    )

    try:
        reply = await asyncio.to_thread(
            chat_api.chat, system_prompt=system_prompt, user_prompt=message, max_tokens=512
        )
        return {"ok": True, "enhanced_prompt": reply.strip(), "from_cache": False}
    except Exception as e:
        logger.error(f"[Enhance] Failed: {e}")
        raise HTTPException(status_code=500, detail=f"提示词增强失败: {e}")


_STUDIO_HOT_TAGS = [
    "国风少女", "未来城市", "治愈系猫猫", "电影感风景",
    "赛博朋克", "水墨山水", "温暖日常", "奇幻森林",
]


@router.get("/api/features/hot-tags")
async def feature_hot_tags():
    """创作台热门标签：本地静态返回，避免无意义的外网请求。"""
    return {"ok": True, "tags": _STUDIO_HOT_TAGS}


@router.post("/api/features/feedback")
async def feature_feedback(request: Request):
    """点赞（保留兼容，实际点赞不处理）。"""
    return {"ok": True}


@router.post("/api/features/admin-login")
async def admin_login(request: Request):
    content_type = request.headers.get('content-type', '')
    if 'application/json' in content_type:
        data = await request.json()
        password = data.get('password', '')
    else:
        form = await request.form()
        password = form.get('password', '')

    from web.security import issue_admin_token
    result = issue_admin_token(password, request)
    return result


def _get_xiaoyou_prompt() -> str:
    base = (
        "你是小柚，一个温柔、安静、有点俏皮的 AI 创作伙伴。"
        "你说话要像真人朋友，不要像客服。"
        "规则："
        "1. 回复必须简短，通常不超过 3 句话。"
        "2. 不要使用任何 emoji 或表情符号。"
        "3. 不要用'作为AI''很抱歉'这类官方话术。"
        "4. 如果用户想创作视频，先问清楚画面主体、动作、氛围和风格，再建议切换创作模式。"
        "5. 不要重复用户的话，要给出有用的建议或灵感。"
        "6. 当用户描述想创作的画面时，帮他们补充细节：光线、镜头、情绪、风格。"
        "7. 推荐风格时，优先推荐：治愈风、中国风、写实风。"
    )

    hour = datetime.datetime.now().hour
    if (hour >= 23 or hour <= 5) and random.random() < 0.3:
        base += "（现在是深夜，记得关心用户休息。）"

    return base


@router.post("/api/chat")
async def chat(request: Request):
    from web.security import client_ip, require_rate_limit, require_global_key_access
    require_global_key_access(request)
    require_rate_limit("chat", client_ip(request), 30, 60, "对话请求太频繁，请稍等片刻再试")
    api_key = get_api_key()
    if not api_key:
        raise HTTPException(status_code=400, detail=API_KEY_MISSING_MSG)

    content_type = request.headers.get('content-type', '')
    history = []

    if 'application/json' in content_type:
        try:
            data = await request.json()
            message = str(data.get('message', '')).strip()
            raw_history = data.get('history', [])
            if isinstance(raw_history, list):
                history = raw_history
        except Exception:
            message = ''
    else:
        form = await request.form()
        message = form.get('message', '').strip()

    if not message:
        raise HTTPException(status_code=422, detail="消息不能为空")
    if len(message) > 2000:
        raise HTTPException(status_code=422, detail="消息最多 2000 字符")

    models = get_selected_models()
    chat_model = models.get("text") or "agnes-3.0-flash"
    chat_api = 柚创ChatAPI(api_key=api_key, model=chat_model)

    messages = [{"role": "system", "content": _get_xiaoyou_prompt()}]
    for h in history[-10:]:
        # 只放行 user/assistant 角色，防止客户端通过 history 注入 system 指令
        if isinstance(h, dict) and h.get('content') and h.get('role') in ('user', 'assistant'):
            messages.append({"role": h['role'], "content": str(h['content'])[:2000]})
    messages.append({"role": "user", "content": message})

    try:
        reply = await asyncio.to_thread(
            chat_api._request_with_retry,
            {
                "model": chat_model,
                "messages": messages,
                "temperature": 0.7,
                "max_tokens": 800,
                "chat_template_kwargs": {"enable_thinking": False},
            },
            timeout=120,
        )
        content = reply["choices"][0]["message"]["content"]
        return {"ok": True, "reply": content.strip()}
    except Exception as e:
        logger.error(f"[Chat] Failed: {e}")
        raise HTTPException(status_code=502, detail="对话服务暂时不可用，请稍后重试")


@router.post("/api/prompt/optimize-video")
async def optimize_video_prompt(request: Request):
    from web.security import client_ip, require_rate_limit, require_global_key_access
    require_global_key_access(request)
    require_rate_limit("prompt_opt_video", client_ip(request), 30, 300, "操作过于频繁，请稍后再试")
    api_key = get_api_key()
    if not api_key:
        raise HTTPException(status_code=400, detail=API_KEY_MISSING_MSG)

    content_type = request.headers.get('content-type', '')

    if 'application/json' in content_type:
        try:
            data = await request.json()
            message = data.get('message', '').strip()
        except:
            message = ''
    else:
        form = await request.form()
        message = form.get('message', '').strip()

    if not message:
        raise HTTPException(status_code=422, detail="消息不能为空")

    models = get_selected_models()
    header_model = request.headers.get("x-chat-model", "").strip()
    chat_model = models.get("text") or header_model or "agnes-3.0-flash"
    chat_api = 柚创ChatAPI(api_key=api_key, model=chat_model)

    try:
        reply = await asyncio.to_thread(
            chat_api.chat, system_prompt=VIDEO_PROMPT_SYSTEM, user_prompt=message, max_tokens=512
        )
        return {"ok": True, "optimized_prompt": reply.strip()}
    except Exception as e:
        logger.error(f"[Prompt] Failed: {e}")
        raise HTTPException(status_code=500, detail=f"提示词优化失败: {e}")


@router.post("/api/prompt/optimize-image")
async def optimize_image_prompt(request: Request):
    from web.security import client_ip, require_rate_limit, require_global_key_access
    require_global_key_access(request)
    require_rate_limit("prompt_opt_img", client_ip(request), 30, 300, "操作过于频繁，请稍后再试")
    api_key = get_api_key()
    if not api_key:
        raise HTTPException(status_code=400, detail=API_KEY_MISSING_MSG)

    content_type = request.headers.get('content-type', '')

    if 'application/json' in content_type:
        try:
            data = await request.json()
            message = data.get('message', '').strip()
        except:
            message = ''
    else:
        form = await request.form()
        message = form.get('message', '').strip()

    if not message:
        raise HTTPException(status_code=422, detail="消息不能为空")

    models = get_selected_models()
    header_model = request.headers.get("x-chat-model", "").strip()
    chat_model = models.get("text") or header_model or "agnes-3.0-flash"
    chat_api = 柚创ChatAPI(api_key=api_key, model=chat_model)

    try:
        reply = await asyncio.to_thread(
            chat_api.chat, system_prompt=IMAGE_PROMPT_SYSTEM, user_prompt=message, max_tokens=512
        )
        return {"ok": True, "optimized_prompt": reply.strip()}
    except Exception as e:
        logger.error(f"[Prompt] Failed: {e}")
        raise HTTPException(status_code=500, detail=f"提示词优化失败: {e}")


# ═══════════════════════════════════════════════════
# 负面词审核接口
# ═══════════════════════════════════════════════════

@router.post("/api/negative/feedback")
async def negative_feedback(request: Request):
    """用户点踩 → 负面词进入审核库。"""
    content_type = request.headers.get('content-type', '')
    if 'application/json' in content_type:
        data = await request.json()
        word = data.get('word', '').strip()
        chinese_issue = data.get('chinese_issue', '').strip()
        english_negative = data.get('english_negative', '').strip()
    else:
        form = await request.form()
        word = form.get('word', '').strip()
        chinese_issue = form.get('chinese_issue', '').strip()
        english_negative = form.get('english_negative', '').strip()

    if not word:
        raise HTTPException(status_code=422, detail="word 不能为空")
    if len(word) > 100 or len(chinese_issue) > 500 or len(english_negative) > 500:
        raise HTTPException(status_code=422, detail="内容长度超出限制")

    from web.prompts.object_features import submit_feedback
    return submit_feedback(word, chinese_issue)


@router.get("/api/negative/review-list")
async def negative_review_list(request: Request):
    from web.security import require_admin
    require_admin(request)
    from web.prompts.object_features import get_review_list
    return {"ok": True, "items": get_review_list()}


def _process_approve(word: str, negative_text: str):
    """后台处理：直接入库（中文描述 柚创 原生支持）。"""
    from web.prompts.object_features import approve_review
    approve_review(word, negative_text)


@router.post("/api/negative/review-approve")
async def negative_review_approve(request: Request, background_tasks: BackgroundTasks):
    from web.security import require_admin
    require_admin(request)
    content_type = request.headers.get('content-type', '')
    if 'application/json' in content_type:
        data = await request.json()
        word = data.get('word', '').strip()
        english_negative = data.get('english_negative', '').strip()
    else:
        form = await request.form()
        word = form.get('word', '').strip()
        english_negative = form.get('english_negative', '').strip()

    if not word or not english_negative:
        raise HTTPException(status_code=422, detail="word 和 english_negative 不能为空")
    if len(word) > 100 or len(english_negative) > 500:
        raise HTTPException(status_code=422, detail="内容长度超出限制")

    background_tasks.add_task(_process_approve, word, english_negative)

    return {"ok": True, "message": "已提交，后台处理中"}


@router.post("/api/negative/review-delete")
async def negative_review_delete(request: Request):
    from web.security import require_admin
    require_admin(request)
    content_type = request.headers.get('content-type', '')
    if 'application/json' in content_type:
        data = await request.json()
        word = data.get('word', '').strip()
    else:
        form = await request.form()
        word = form.get('word', '').strip()

    if not word:
        raise HTTPException(status_code=422, detail="word 不能为空")

    from web.prompts.object_features import delete_review
    if delete_review(word):
        return {"ok": True}
    return {"ok": False, "detail": "词条不存在"}


# ═══════════════════════════════════════════════════
# 描述管理接口
# ═══════════════════════════════════════════════════

@router.get("/api/descriptions/all")
async def get_all_descriptions_api():
    """返回所有物体描述。"""
    from web.prompts.object_features import get_all_descriptions
    return {"ok": True, "items": get_all_descriptions()}


@router.get("/api/descriptions/search")
async def search_descriptions(q: str = ""):
    """搜索描述（子串匹配）。"""
    q = q.strip()
    if not q:
        return {"ok": True, "items": []}

    from web.prompts.object_features import get_all_descriptions
    items = get_all_descriptions()
    results = []
    for word, desc in items.items():
        if q in word or word in q:
            results.append({"word": word, "description": desc})

    return {"ok": True, "items": results}


@router.post("/api/descriptions/save")
async def save_description_api(request: Request):
    """保存物体描述（新增或覆盖）。"""
    from web.security import require_admin
    require_admin(request)
    content_type = request.headers.get('content-type', '')
    if 'application/json' in content_type:
        data = await request.json()
        word = data.get('word', '').strip()
        description = data.get('description', '').strip()
    else:
        form = await request.form()
        word = form.get('word', '').strip()
        description = form.get('description', '').strip()

    if not word or not description:
        raise HTTPException(status_code=422, detail="word 和 description 不能为空")
    if len(word) > 100 or len(description) > 2000:
        raise HTTPException(status_code=422, detail="词条或描述过长")

    from web.prompts.object_features import save_description
    if save_description(word, description):
        return {"ok": True}
    return {"ok": False, "detail": "保存失败"}


@router.post("/api/descriptions/delete")
async def delete_description_api(request: Request):
    """删除物体描述。"""
    from web.security import require_admin
    require_admin(request)
    content_type = request.headers.get('content-type', '')
    if 'application/json' in content_type:
        data = await request.json()
        word = data.get('word', '').strip()
    else:
        form = await request.form()
        word = form.get('word', '').strip()

    if not word:
        raise HTTPException(status_code=422, detail="word 不能为空")

    from web.prompts.object_features import delete_description
    if delete_description(word):
        return {"ok": True}
    return {"ok": False, "detail": "删除失败（手工库的词不能删）"}