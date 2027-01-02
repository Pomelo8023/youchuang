"""配置类路由：API Key、模型、水印、域名。"""
from __future__ import annotations

import asyncio
import hashlib
import os
import re
import time
from typing import List, Optional

from fastapi import APIRouter, Form, HTTPException, Request
from web.security import require_local_or_admin

from core.api.youchuang_models import fetch_available_models
from core.api.key_manager import reset_key_ring
from core.api.rate_limiter import reset_rate_limiter
from core.config import (
    YOUCHUANG_DOMAIN_MAP,
    REGRESSION_WORKING_DIR_ENV,
    WATERMARK_PROMO_TEXT_EN,
    WATERMARK_PROMO_TEXT_ZH,
    delete_api_key,
    get_active_workspace,
    get_base_urls,
    get_youchuang_domain,
    get_active_key_snapshot,
    get_api_key,
    get_api_key_entries,
    get_api_key_source,
    get_api_keys,
    get_api_keys_source,
    get_api_keys_with_sources,
    get_selected_models,
    get_watermark_config,
    get_workspaces,
    load_config,
    save_config,
    remove_api_key_single,
    set_youchuang_domain,
    set_api_key,
    set_api_keys,
    update_api_key_entry,
    add_api_keys,
    set_base_urls,
    set_selected_models,
    set_watermark_config,
)

router = APIRouter(tags=["config"])



@router.get("/api/config")
async def get_config():
    key = get_api_key()
    source = get_api_key_source()
    active_ws = get_active_workspace()
    wm = get_watermark_config()
    data = {
        "api_key": key[:8] + "..." if key else "",
        "source": source,
        "can_clear": source == "config",
        "workspaces": get_workspaces(),
        "active_workspace": active_ws,
        "working_dir_source": "regression" if os.environ.get(REGRESSION_WORKING_DIR_ENV) else "config",
        "watermark": wm,
        "watermark_promo_zh": WATERMARK_PROMO_TEXT_ZH,
        "watermark_promo_en": WATERMARK_PROMO_TEXT_EN,
        "models": get_selected_models(),
        "base_urls": get_base_urls(),
        "youchuang_domain": get_youchuang_domain(),
        "youchuang_domains": list(YOUCHUANG_DOMAIN_MAP.keys()),
    }
    return data


@router.post("/api/config")
async def save_config(request: Request, api_key: str = Form(...)):
    from web.security import require_local_or_admin
    require_local_or_admin(request)
    set_api_key(api_key)
    return {"ok": True}


@router.delete("/api/config")
async def clear_config(request: Request):
    from web.security import require_local_or_admin
    require_local_or_admin(request)
    source = get_api_key_source()
    if source == "env":
        raise HTTPException(
            status_code=400,
            detail="API Key 来自环境变量，无法从界面清除",
        )
    delete_api_key()
    reset_key_ring()
    reset_rate_limiter()
    return {"ok": True}


def _mask_key(key: str) -> str:
    return f"{key[:6]}...{key[-4:]}" if len(key) > 12 else "***"


def _key_id(key: str) -> str:
    secret = os.environ.get("YOUCHUANG_CONFIG_ID_HMAC_KEY", "").encode("utf-8")
    if not secret:
        # 未配置时使用基于机器ID的派生密钥（非硬编码固定值）
        import uuid as _uuid
        secret = str(_uuid.getnode()).encode("utf-8") + b"-youchuang-config-id"
    # 必须传入被哈希的 Key 原文，否则所有 Key 会算出同一个 ID
    return hashlib.blake2b(key.encode("utf-8"), key=secret, digest_size=12).hexdigest()


_METADATA_HOSTS = {"169.254.169.254", "metadata.google.internal", "fd00:ec2::254"}


def _validate_gateway_url(raw: str) -> str:
    from urllib.parse import urlparse
    url = (raw or "").strip().rstrip("/")
    if not url:
        return ""
    if len(url) > 200:
        raise HTTPException(status_code=422, detail="接口地址过长（最多 200 字符）")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(status_code=422, detail="接口地址必须是 http:// 或 https:// 开头的合法 URL")
    host = (parsed.hostname or "").lower()
    if host in _METADATA_HOSTS or host.startswith("169.254."):
        raise HTTPException(status_code=422, detail="不允许指向云厂商元数据地址")
    return url


def _public_key_entry(it: dict) -> dict:
    return {
        "id": _key_id(it["key"]),
        "mask": _mask_key(it["key"]),
        "source": it.get("source", "config"),
        "types": it.get("types", ["all"]),
        "type": (it.get("types") or ["all"])[0],
        "origin": it.get("origin", "user_keys"),
        "provider": it.get("provider", ""),
    }


@router.get("/api/config/keys")
async def get_config_keys(request: Request):
    require_local_or_admin(request)
    items = get_api_key_entries()
    snap = get_active_key_snapshot()
    active = {k: (_mask_key(v) if v else "") for k, v in snap.items()}
    return {
        "ok": True,
        "key_count": len(items),
        "source": get_api_keys_source(),
        "active": active,
        "keys": [_public_key_entry(it) for it in items],
    }


@router.delete("/api/config/keys")
async def remove_config_key(request: Request, id: str = Form(""), key: str = Form("")):
    from web.security import require_local_or_admin
    require_local_or_admin(request)
    id = (id or "").strip()
    key = (key or "").strip()
    if not key and not id:
        raise HTTPException(status_code=400, detail="Key 参数缺失")

    items = get_api_keys_with_sources()
    if key:
        env_has = any(it["source"] == "env" and it["key"] == key for it in items)
        config_has = any(it["source"] == "config" and it["key"] == key for it in items)
        if not env_has and not config_has:
            raise HTTPException(status_code=404, detail="Key 不存在")
    else:
        matched = [it for it in items if _key_id(it["key"]) == id]
        if not matched:
            raise HTTPException(status_code=404, detail="Key 不存在")
        key = matched[0]["key"]
        env_has = matched[0]["source"] == "env"
        config_has = not env_has

    changed, still_active = remove_api_key_single(key)
    if not changed and env_has and not config_has:
        raise HTTPException(
            status_code=400,
            detail="该 Key 来自环境变量（含 .env），请在启动环境 / .env 中移除",
        )
    reset_key_ring()
    reset_rate_limiter()
    masked = f"{key[:6]}...{key[-4:]}" if len(key) > 12 else "***"
    return {
        "ok": True,
        "key_count": len(get_api_keys()),
        "source": get_api_keys_source(),
        "removed": masked,
        "still_active": still_active,
    }


@router.post("/api/config/keys")
async def save_config_keys(request: Request, keys_json: str = Form(""), append: bool = Form(False)):
    from web.security import require_local_or_admin
    require_local_or_admin(request)
    import json as _json

    raw = (keys_json or "").strip()
    keys = []
    if raw:
        try:
            parsed = _json.loads(raw)
            if isinstance(parsed, list):
                keys = [str(k).strip() for k in parsed]
            else:
                keys = [str(parsed).strip()]
        except _json.JSONDecodeError:
            keys = [k.strip() for k in re.split(r"[\s,，;；]+", raw)]
    keys = [k for k in keys if k]

    if not keys:
        if append:
            return {"ok": True, "key_count": len(get_api_keys()), "source": get_api_keys_source()}
        set_api_keys([])
        reset_key_ring()
        reset_rate_limiter()
        return {"ok": True, "key_count": len(get_api_keys()), "source": get_api_keys_source()}

    if append:
        config = load_config()
        existing = config.get("api_keys", []) or []
        if not existing and config.get("api_key"):
            existing = [config["api_key"]]
        set_api_keys(existing + keys)
    else:
        set_api_keys(keys)
    reset_key_ring()
    reset_rate_limiter()
    return {"ok": True, "key_count": len(get_api_keys()), "source": get_api_keys_source()}


@router.get("/api/models")
async def list_models(refresh: bool = False):
    # 固定本地目录：用户从设置页选择模型，无需联网拉取 Agnes 模型列表（避免首次加载卡 5-16 秒）
    from core.config import MODEL_CATALOG_IDS
    return {"ok": True, "models": MODEL_CATALOG_IDS, "cached": True, "local": True}


@router.post("/api/config/models")
async def save_models(
    request: Request,
    text: str = Form(None),
    image: str = Form(None),
    video: str = Form(None),
    video_chat: str = Form(None),
):
    require_local_or_admin(request)
    if text is None or text.strip() == "":
        raise HTTPException(status_code=400, detail="文本模型不能为空")
    result = set_selected_models(text=text or None, image=image, video=video, video_chat=video_chat)
    return {"ok": True, "models": result}


@router.post("/api/config/watermark")
async def save_watermark_config(request: Request, enabled: bool = Form(False)):
    require_local_or_admin(request)
    set_watermark_config(enabled=enabled)
    return {"ok": True, "enabled": enabled}


@router.post("/api/config/domain")
async def save_youchuang_domain(request: Request, domain: str = Form(...)):
    require_local_or_admin(request)
    domain = domain.strip().lower()
    if domain not in YOUCHUANG_DOMAIN_MAP:
        raise HTTPException(
            status_code=422,
            detail=f"域名后缀必须为 {list(YOUCHUANG_DOMAIN_MAP.keys())} 之一",
        )
    set_youchuang_domain(domain)
    return {"ok": True, "youchuang_domain": domain}


@router.post("/api/config/base-url")
async def save_custom_base_url(request: Request):
    """保存 API Base URL（通用配置：text/image/video 三类可独立指向不同服务商）。

    兼容旧格式：仅传 ``base_url`` 时作为三类共用地址（已废弃，建议传三类）。
    """
    from web.security import require_local_or_admin
    require_local_or_admin(request)
    content_type = request.headers.get("content-type", "")
    text = image = video = None
    if "application/json" in content_type:
        data = await request.json()
        text = (data.get("text") or "").strip() or None
        image = (data.get("image") or "").strip() or None
        video = (data.get("video") or "").strip() or None
        legacy = (data.get("base_url") or "").strip()
        if legacy:
            if text is None:
                text = legacy
            if image is None:
                image = legacy
            if video is None:
                video = legacy
    else:
        form = await request.form()
        text = (form.get("text") or "").strip() or None
        image = (form.get("image") or "").strip() or None
        video = (form.get("video") or "").strip() or None
        legacy = (form.get("base_url") or "").strip()
        if legacy:
            if text is None:
                text = legacy
            if image is None:
                image = legacy
            if video is None:
                video = legacy
    if not any((text, image, video)):
        raise HTTPException(status_code=422, detail="地址不能为空")
    if text:
        text = _validate_gateway_url(text)
    if image:
        image = _validate_gateway_url(image)
    if video:
        video = _validate_gateway_url(video)
    urls = set_base_urls(text=text, image=image, video=video)
    return {"ok": True, "base_urls": urls}


def _split_key_values(raw) -> list:
    if isinstance(raw, (list, tuple)):
        parts = [str(x).strip() for x in raw]
    else:
        text = str(raw or "").strip()
        if not text:
            parts = []
        else:
            try:
                import json as _json
                parsed = _json.loads(text)
                if isinstance(parsed, list):
                    parts = [str(x).strip() for x in parsed]
                else:
                    parts = [str(parsed).strip()]
            except Exception:
                parts = [x.strip() for x in re.split(r"[\s,，;；]+", text)]
    return [x for x in parts if x]


async def _read_key_payload(request: Request) -> dict:
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        try:
            return await request.json()
        except Exception:
            return {}
    try:
        form = await request.form()
        return {k: v for k, v in form.items()}
    except Exception:
        return {}


@router.post("/api/config/key-pool")
async def add_key_pool_entry(request: Request):
    """向密钥池添加一把或多把 Key（聊天 / 图片 / 视频 / 通用），不做在线校验。"""
    from web.security import require_local_or_admin
    require_local_or_admin(request)
    data = await _read_key_payload(request)
    key_type = str(data.get("type") or "").strip().lower()
    if key_type == "text":
        key_type = "chat"
    if key_type not in ("chat", "image", "video", "all"):
        raise HTTPException(status_code=422, detail="type 必须为 chat / image / video / all")
    keys = _split_key_values(data.get("keys", data.get("key", "")))
    keys = [k for k in keys if k]
    if not keys:
        raise HTTPException(status_code=422, detail="请输入至少一个 API Key")
    if any(len(k) > 256 for k in keys):
        raise HTTPException(status_code=422, detail="Key 长度不合法")

    from core.config import add_user_key
    added = 0
    if key_type == "all":
        added = add_api_keys(keys)
    else:
        for k in keys:
            if add_user_key(key_type, k):
                added += 1
    reset_key_ring()
    reset_rate_limiter()
    return {
        "ok": True,
        "added": added,
        "key_count": len(get_api_keys()),
        "source": get_api_keys_source(),
    }


@router.patch("/api/config/key-pool")
async def update_key_pool_entry(request: Request):
    """编辑密钥池中的一条 Key：替换明文，或将其改到其他类型。"""
    from web.security import require_local_or_admin
    require_local_or_admin(request)
    data = await _read_key_payload(request)
    entry_id = str(data.get("id") or "").strip()
    new_key = str(data.get("key") or "").strip()
    key_type = str(data.get("type") or "").strip().lower()
    if key_type == "text":
        key_type = "chat"
    if not entry_id:
        raise HTTPException(status_code=400, detail="Key 标识缺失")
    if key_type and key_type not in ("chat", "image", "video", "all"):
        raise HTTPException(status_code=422, detail="type 必须为 chat / image / video / all")
    if new_key and len(new_key) > 256:
        raise HTTPException(status_code=422, detail="Key 长度不合法")

    match = next((it for it in get_api_key_entries() if _key_id(it["key"]) == entry_id), None)
    if not match:
        raise HTTPException(status_code=404, detail="Key 不存在")
    if match.get("source") == "env":
        raise HTTPException(status_code=400, detail="该 Key 来自环境变量，无法在界面编辑")

    changed, err = update_api_key_entry(match["key"], new_key, key_type)
    if not changed:
        msg = {"not_found": "Key 不存在", "invalid_type": "类型无效"}.get(err, "保存失败")
        raise HTTPException(status_code=400 if err != "not_found" else 404, detail=msg)
    reset_key_ring()
    reset_rate_limiter()
    return {
        "ok": True,
        "key_count": len(get_api_keys()),
        "source": get_api_keys_source(),
    }


async def _validate_user_key(key: str, key_type: str) -> tuple[bool, str]:
    """向上游 /models 验证用户 Key 是否真实可用，避免假 Key 入池并解锁额度。"""
    urls = get_base_urls() or {}
    kind = "text" if key_type == "chat" else key_type
    base = (urls.get(kind) or urls.get("text") or "").strip().rstrip("/")
    if not base:
        return False, "尚未配置接口地址，无法验证 Key"
    url = base if base.endswith("/models") else base + "/models"
    from core.api.http_session import http_get
    try:
        resp = await asyncio.to_thread(
            http_get, url, headers={"Authorization": f"Bearer {key}"}, timeout=12,
        )
    except Exception as e:
        return False, "Key 验证失败：" + str(e)[:100]
    if resp.status_code == 200:
        return True, ""
    if resp.status_code in (401, 403):
        return False, "Key 无效或没有权限"
    if resp.status_code == 429:
        return False, "上游接口请求过于频繁（429），请稍后再试"
    return False, f"Key 验证失败（上游返回 HTTP {resp.status_code}）"


@router.post("/api/config/user-key")
async def add_user_key_endpoint(request: Request):
    """添加并验证用户 Key 到密钥池，仅验证成功后才允许解锁额度。"""
    from web.security import client_ip, quota_bucket_key, require_rate_limit
    require_rate_limit("add_user_key", client_ip(request), 20, 3600, "添加 Key 过于频繁，请稍后再试")
    data = await _read_key_payload(request)
    key_type = str(data.get("type") or "").strip().lower()
    key = str(data.get("key") or "").strip()

    if key_type not in ("chat", "image", "video"):
        raise HTTPException(status_code=422, detail="type 必须为 chat / image / video")
    if not key or len(key) > 256:
        raise HTTPException(status_code=422, detail="key 长度不合法")

    valid, reason = await _validate_user_key(key, key_type)
    if not valid:
        raise HTTPException(status_code=400, detail=reason)

    from core.config import add_user_key
    from core.usage import mark_key_verified
    added = add_user_key(key_type, key)
    mark_key_verified(quota_bucket_key(request))
    reset_key_ring()
    reset_rate_limiter()
    return {"ok": True, "added": added, "key_count": len(get_api_keys()), "source": get_api_keys_source()}


# ═══════════════════════════════════════════════════
# 供应商（Provider）配置：Agnes 免费 / Infistar 付费 / 自定义网关
# ═══════════════════════════════════════════════════

def _require_backup_secure_store():
    if os.environ.get("YOUCHUANG_MOBILE") != "1":
        raise HTTPException(status_code=501, detail="加密备份仅在 Android APK 内可用")
    try:
        from com.xioyun.youchuang import SecureStore
        return SecureStore
    except Exception:
        raise HTTPException(status_code=501, detail="当前设备不支持 Android Keystore 备份")


@router.post("/api/config/key-pool/test")
async def test_key_pool_entry(request: Request, id: str = Form("")):
    """测试密钥池中指定 Key 是否能访问对应模型接口（不修改配置）。"""
    require_local_or_admin(request)
    id = (id or "").strip()
    if not id:
        raise HTTPException(status_code=422, detail="缺少密钥 ID")
    entries = get_api_key_entries()
    target = next((it for it in entries if _key_id(it["key"]) == id), None)
    if not target:
        raise HTTPException(status_code=404, detail="密钥不存在")
    key = target["key"]
    from core.config import get_base_urls, get_provider_settings
    base = ""
    pid = target.get("provider") or ""
    if pid:
        try:
            base = (get_provider_settings(pid, mask_key=False).get("base_url") or "").strip()
        except Exception:
            base = ""
    if not base:
        urls = get_base_urls() or {}
        base = (urls.get("text") or urls.get("image") or urls.get("video") or "").strip()
    base = base.rstrip("/")
    if not base:
        return {"ok": False, "detail": "尚未配置接口地址"}
    url = base if base.endswith("/models") else base + "/models"
    from core.api.http_session import http_get
    try:
        resp = await asyncio.to_thread(
            http_get, url, headers={"Authorization": f"Bearer {key}"}, timeout=12,
        )
        if resp.status_code == 200:
            try:
                data = resp.json()
                ids = [m.get("id") for m in (data.get("data") or []) if isinstance(m, dict)]
            except Exception:
                ids = []
            return {"ok": True, "detail": f"连接成功，可用模型 {len(ids)} 个"}
        if resp.status_code in (401, 403):
            return {"ok": False, "detail": "Key 无效或没有权限"}
        if resp.status_code == 429:
            return {"ok": False, "detail": "请求过于频繁（429），请稍后再试"}
        return {"ok": False, "detail": f"上游返回 HTTP {resp.status_code}"}
    except Exception as e:
        return {"ok": False, "detail": "连接失败：" + str(e)[:100]}


@router.post("/api/config/backup/export")
async def export_key_backup(request: Request, password: str = Form(...)):
    """导出密钥/供应商配置为密码加密备份（PBKDF2 + AES-GCM）。"""
    require_local_or_admin(request)
    if len(password or "") < 6:
        raise HTTPException(status_code=422, detail="备份密码至少 6 位")
    cls = _require_backup_secure_store()
    cfg = load_config()
    import json as _json
    fields = ("api_key", "api_keys", "user_keys", "providers", "models", "base_urls", "youchuang_domain", "watermark")
    payload = {k: cfg[k] for k in fields if k in cfg}
    try:
        blob = str(cls.encryptWithPassword(_json.dumps(payload, ensure_ascii=False), password))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"加密备份失败：{str(e)[:80]}")
    return {"ok": True, "version": 1, "backup": "YCB1:" + blob}


@router.post("/api/config/backup/import")
async def import_key_backup(request: Request, password: str = Form(...), backup: str = Form(...)):
    """导入密码加密备份，仅恢复密钥与模型/供应商配置，不覆盖本机工作区。"""
    require_local_or_admin(request)
    raw = (backup or "").strip()
    if raw.startswith("YCB1:"):
        raw = raw[5:].strip()
    if not raw:
        raise HTTPException(status_code=422, detail="请粘贴备份内容")
    cls = _require_backup_secure_store()
    import json as _json
    try:
        plain = str(cls.decryptWithPassword(raw, password or ""))
        data = _json.loads(plain)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"导入失败：{str(e)[:100]}")
    if not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="备份内容格式错误")
    cfg = load_config()
    fields = ("api_key", "api_keys", "user_keys", "providers", "models", "base_urls", "youchuang_domain", "watermark")
    for k in fields:
        if k in data:
            cfg[k] = data[k]
    save_config(cfg)
    reset_key_ring()
    reset_rate_limiter()
    return {"ok": True, "key_count": len(get_api_key_entries()), "detail": "备份已导入"}


@router.get("/api/providers")
async def get_providers():
    from core.config import providers_snapshot
    return {"ok": True, **providers_snapshot()}


@router.post("/api/providers/{kind}")
async def choose_provider(request: Request, kind: str, provider: str = Form(...)):
    from web.security import require_local_or_admin
    require_local_or_admin(request)
    from core.config import set_kind_provider, providers_snapshot
    try:
        set_kind_provider(kind, provider)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"ok": True, **providers_snapshot()}


@router.post("/api/providers/{pid}/config")
async def save_provider_config(
    request: Request,
    pid: str,
    base_url: str = Form(None),
    api_key: str = Form(None),
    text_model: str = Form(None),
    image_model: str = Form(None),
    video_model: str = Form(None),
):
    from web.security import require_local_or_admin
    require_local_or_admin(request)
    from core.config import set_provider_settings, get_provider_settings
    clean_base = _validate_gateway_url(base_url) if base_url and base_url.strip() else base_url
    if api_key and len(api_key) > 256:
        raise HTTPException(status_code=422, detail="API Key 格式不正确")
    try:
        set_provider_settings(
            pid,
            base_url=clean_base,
            api_key=api_key,
            text_model=text_model,
            image_model=image_model,
            video_model=video_model,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"ok": True, "provider": get_provider_settings(pid)}


@router.post("/api/providers/{pid}/test")
async def test_provider(request: Request, pid: str, base_url: str = Form(""), api_key: str = Form("")):
    """测试第三方网关连通性：GET /models 返回 200 即通过。"""
    from web.security import client_ip, require_local_or_admin, require_rate_limit
    require_local_or_admin(request)
    require_rate_limit("provider_test", client_ip(request), 20, 60, "测试过于频繁，请稍后再试")
    from core.config import get_provider_settings
    if pid not in ("infistar", "custom"):
        raise HTTPException(status_code=422, detail="只能测试 infistar 或 custom 供应商")
    stored = get_provider_settings(pid, mask_key=False)
    base = _validate_gateway_url(base or "") if (base := (base_url or stored.get("base_url") or "").strip().rstrip("/")) else ""
    key = api_key.strip()
    if not key or key.startswith("****"):
        # 仅当测试地址与已存供应商地址一致时才复用已存 Key，避免把 Key 发到外部指定的新地址
        stored_base = (stored.get("base_url") or "").strip().rstrip("/")
        key = stored.get("api_key") if base == stored_base else ""
    if not base:
        return {"ok": False, "detail": "请先填写 Base URL"}
    if not key:
        return {"ok": False, "detail": "请先填写 API Key"}
    from core.api.http_session import http_get
    try:
        resp = await asyncio.to_thread(
            http_get,
            f"{base}/models",
            headers={"Authorization": f"Bearer {key}"},
            timeout=12,
        )
        if resp.status_code == 200:
            try:
                data = resp.json()
                ids = [m.get("id") for m in (data.get("data") or []) if isinstance(m, dict)]
            except Exception:
                ids = []
            return {"ok": True, "detail": f"连接成功，可用模型 {len(ids)} 个", "models": ids[:60]}
        if resp.status_code in (401, 403):
            return {"ok": False, "detail": "Key 无效或没有权限"}
        return {"ok": False, "detail": f"网关返回 HTTP {resp.status_code}"}
    except Exception as e:
        return {"ok": False, "detail": f"连接失败：{str(e)[:120]}"}


@router.post("/api/providers/reset")
async def reset_providers(request: Request):
    from web.security import require_local_or_admin
    require_local_or_admin(request)
    from core.config import reset_all_providers_to_agnes, providers_snapshot
    reset_all_providers_to_agnes()
    return {"ok": True, **providers_snapshot()}


@router.get("/api/model-capabilities")
async def get_model_capabilities(kind: str = "video", model: str = ""):
    """返回某模型的能力表；未传 model 时取当前选中模型。"""
    from core.config import get_selected_models
    from core.model_capabilities import get_video_capabilities
    if kind != "video":
        # 目前只有视频模型存在明显参数差异；图片/文本先返回最小能力集
        selected = get_selected_models().get(kind, "")
        return {
            "ok": True,
            "kind": kind,
            "model": model or selected,
            "capabilities": {
                "provider": "agnes" if (model or selected).startswith("agnes-") else "external",
                "modes": [{"value": "default", "label": "默认"}],
                "durations": [],
                "ratios": [],
                "supports": {},
                "notes": "",
            },
        }
    target = model.strip() or get_selected_models().get("video", "")
    caps = get_video_capabilities(target)
    return {"ok": True, "kind": "video", **caps}


@router.get("/api/config/queue-budget")
async def get_queue_budget():
    from core.config import get_video_queue_budget_minutes
    return {"ok": True, "minutes": get_video_queue_budget_minutes()}


@router.post("/api/config/queue-budget")
async def save_queue_budget(request: Request, minutes: int = Form(0)):
    require_local_or_admin(request)
    from core.config import set_video_queue_budget_minutes
    value = set_video_queue_budget_minutes(minutes)
    return {"ok": True, "minutes": value}