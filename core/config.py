"""
core/config.py — 柚创视频生成器 v2.0 配置模块
"""

import json
import logging
import os
import sys
import threading
import uuid
from datetime import datetime

_CONFIG_LOCK = threading.RLock()
# 损坏配置文件 -> 已生成的备份路径；存在时禁止 save_config 覆盖原文件，避免静默丢 Key
_CORRUPT_CONFIG_BACKUPS: dict[str, str] = {}


class ConfigCorruptError(RuntimeError):
    """配置文件损坏或无法解密；已备份原文件，禁止直接覆盖写入。"""

from core import pydantic_compat  # noqa: F401
from models.task import AudioConfig, SubtitleConfig, SubtitleStyle

logger = logging.getLogger(__name__)

_SOURCE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# PyInstaller 打包后：只读内置资源（static/resource/web prompts）在 sys._MEIPASS（即 _internal）下；
# 可写的配置/工作产物/日志必须放在 exe 同级目录，避免写进模块目录或临时目录。
_MOBILE_DATA_DIR = os.environ.get("YOUCHUANG_DATA_DIR", "").strip()
APP_ROOT_DIR = _MOBILE_DATA_DIR or (
    os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else _SOURCE_ROOT
)
_PROJECT_ROOT_DIR = APP_ROOT_DIR

# 配置目录：优先沿用旧品牌 .agnes_config（服务器/旧版本遗留），否则使用 .youchuang_config
_agnes_config_dir = os.path.join(_PROJECT_ROOT_DIR, ".agnes_config")
_youchuang_config_dir = os.path.join(_PROJECT_ROOT_DIR, ".youchuang_config")
CONFIG_DIR = _agnes_config_dir if os.path.isdir(_agnes_config_dir) else _youchuang_config_dir
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")

API_KEY_MISSING_MSG = (
    "请先配置 API Key。免费获取：https://platform.agnes-ai.com ｜ "
    "不想配置？在线体验：/demo"
)

_PROJECT_ROOT = getattr(sys, "_MEIPASS", None) if getattr(sys, "frozen", False) else _SOURCE_ROOT
if not _PROJECT_ROOT:
    _PROJECT_ROOT = _SOURCE_ROOT


def font_dir() -> str:
    return os.path.join(_PROJECT_ROOT, "resource", "fonts")


DEFAULT_CHINESE_FONT = "STHeitiMedium.ttc"
DEFAULT_ARABIC_FONT = "NotoNaskhArabicUI.ttf"
DEFAULT_THAI_FONT = "NotoSansThai-Regular.ttf"
DEFAULT_DEVANAGARI_FONT = "NotoSansDevanagari-Regular.ttf"
DEFAULT_BENGALI_FONT = "NotoSansBengali-Regular.ttf"

_NON_CJK_FONTS = frozenset({
    "arial", "arial bold", "arial italic", "arial black",
    "helvetica", "times", "times new roman", "courier",
    "courier new", "verdana", "tahoma", "georgia", "trebuchet ms",
    "impact", "comic sans ms", "lucida console",
})


def subtitle_ass_enabled() -> bool:
    """字幕 ffmpeg ASS 单链合成开关（默认开启，可用 AGNES_SUBTITLE_ASS=0 关闭回退 moviepy）。"""
    import os
    val = str(os.environ.get("AGNES_SUBTITLE_ASS") or os.environ.get("YOCHUANG_SUBTITLE_ASS") or "1").strip().lower()
    return val not in ("0", "false", "off", "no")


def resolve_font_path(font: str) -> str:
    if os.path.isabs(font) and os.path.exists(font):
        return font
    if "." in font and "/" not in font and "\\" not in font:
        candidate = os.path.join(font_dir(), font)
        if os.path.exists(candidate):
            return candidate
    if font.strip().lower() in _NON_CJK_FONTS:
        fallback = os.path.join(font_dir(), DEFAULT_CHINESE_FONT)
        if os.path.exists(fallback):
            return fallback
    return font


# ═══════════════════════════════════════════════════
# 配置模型
# ═══════════════════════════════════════════════════

from pydantic import BaseModel, ConfigDict, Field


class WorkspaceEntry(BaseModel):
    model_config = ConfigDict(strict=True)
    path: str
    name: str = ""
    is_default: bool = False


class WatermarkSettings(BaseModel):
    model_config = ConfigDict(strict=True)
    enabled: bool = False
    language: str = "auto"


class AppSettings(BaseModel):
    model_config = ConfigDict(strict=True)
    api_key: str = ""
    active_workspace: str = ""
    workspaces: list[WorkspaceEntry] = Field(default_factory=list)
    watermark: WatermarkSettings = Field(default_factory=WatermarkSettings)
    models: dict[str, str] = Field(default_factory=dict)
    base_urls: dict[str, str] = Field(default_factory=dict)
    youchuang_domain: str = "com"
    # v8.5 对齐：供应商配置（agnes 免费 / infistar 付费 / custom 自定义）
    providers: dict = Field(default_factory=dict)


def _secure_store_cls():
    """Android APK 内使用原生 Android Keystore 加解密配置文件；桌面版返回 None。"""
    if os.environ.get("YOUCHUANG_MOBILE") != "1":
        return None
    try:
        from com.xioyun.youchuang import SecureStore
        return SecureStore
    except Exception:
        return None


def load_settings() -> AppSettings:
    raw = load_config()
    try:
        return AppSettings(**raw)
    except Exception:
        return AppSettings()


# ═══════════════════════════════════════════════════
# .env 支持
# ═══════════════════════════════════════════════════

try:
    from dotenv import load_dotenv as _load_dotenv
    _dotenv_path = os.path.join(APP_ROOT_DIR, ".env")
    if os.path.exists(_dotenv_path):
        _load_dotenv(_dotenv_path)
    _HAS_DOTENV = True
except ImportError:
    _HAS_DOTENV = False


def _dotenv_value(var: str) -> str:
    if not _HAS_DOTENV:
        return ""
    try:
        from dotenv import dotenv_values
        vals = dotenv_values(_dotenv_path)
        return str(vals.get(var, "") or "")
    except Exception:
        return ""


def _dedup(keys: list) -> list:
    seen = set()
    out = []
    for k in keys:
        if k and k not in seen:
            seen.add(k)
            out.append(k)
    return out


def _collect_env_keys() -> list:
    keys: list = []
    for i in range(1, 100):
        var = "YOUCHUANG_API_KEY" if i == 1 else f"YOUCHUANG_API_KEY_{i}"
        # 兼容旧品牌 AGNES_ 前缀（服务器/旧版本 .env 遗留）
        legacy_var = "AGNES_API_KEY" if i == 1 else f"AGNES_API_KEY_{i}"
        dot_val = _dotenv_value(var).strip() or _dotenv_value(legacy_var).strip()
        env_val = os.environ.get(var, "").strip() or os.environ.get(legacy_var, "").strip()
        val = env_val or dot_val
        if val:
            keys.append(val)
        elif i > 1:
            break
    return keys


# ═══════════════════════════════════════════════════
# 密钥池管理
# ═══════════════════════════════════════════════════

_key_response_cache: dict = {}
_key_rotation_index: dict = {}


def _get_official_keys() -> dict:
    config = load_config()
    official = config.get("official_keys", {})
    if official:
        return official
    env_keys = _collect_env_keys()
    return {
        "chat": env_keys[0] if len(env_keys) > 0 else "",
        "image": env_keys[1] if len(env_keys) > 1 else (env_keys[0] if env_keys else ""),
        "video": env_keys[2] if len(env_keys) > 2 else (env_keys[0] if env_keys else ""),
    }


KEY_POOL_TYPES = ("chat", "image", "video")
KEY_TYPE_ALIASES = {"chat": "chat", "text": "chat", "image": "image", "video": "video", "all": "all"}


def _kind_for_key_type(key_type: str) -> str:
    return "text" if key_type == "chat" else key_type


def _provider_key_for_kind(kind: str) -> tuple:
    """返回当前 kind 生效供应商的 (api_key, provider_id)。"""
    try:
        pid = get_kind_provider(kind)
        return (_provider_settings_raw(pid).get("api_key") or "", pid)
    except Exception:
        return ("", "")


def _raw_key_pool_for_type(key_type: str) -> list:
    """按优先级返回某种密钥类型的原始池（不轮转），每项 {key, origin, provider}。

    顺序：当前供应商 Key（Agnes/Infistar/自定义）→ 分类型 user_keys → 通用 api_keys
    → 旧版单 Key api_key → 环境变量/官方兜底。轮转只在 get_key_pool_for_type 中进行。
    """
    config = load_config()
    official_keys = _get_official_keys()
    entries = []
    seen = set()

    def add(key, origin, provider=""):
        k = str(key or "").strip()
        if not k or k in seen:
            return
        seen.add(k)
        entries.append({"key": k, "origin": origin, "provider": provider})

    pkey, pid = _provider_key_for_kind(_kind_for_key_type(key_type))
    if pkey:
        add(pkey, "provider", pid)

    user_keys = config.get("user_keys", {}) or {}
    for k in (user_keys.get(key_type) or []):
        add(k, "user_keys")
    if key_type == "chat":
        # 兼容旧配置把聊天 Key 存在 text 键下的情况
        for k in (user_keys.get("text") or []):
            add(k, "user_keys")
    for k in (config.get("api_keys") or []):
        add(k, "api_keys")
    if config.get("api_key"):
        add(config["api_key"], "api_key")
    if official_keys.get(key_type):
        add(official_keys[key_type], "env")
    return entries


def get_key_pool_for_type(key_type: str) -> list:
    pool = [e["key"] for e in _raw_key_pool_for_type(key_type)]
    if pool:
        idx = _key_rotation_index.get(key_type, 0) % len(pool)
        _key_rotation_index[key_type] = idx + 1
        if idx > 0:
            pool = pool[idx:] + pool[:idx]
    return pool


def add_user_key(key_type: str, key: str) -> bool:
    if not key or not key.strip():
        return False
    key = key.strip()
    key_type = KEY_TYPE_ALIASES.get(key_type, key_type)
    with _CONFIG_LOCK:
        config = load_config()
        user_keys = config.get("user_keys", {}) or {}
        type_keys = list(user_keys.get(key_type, []) or [])
        if key not in type_keys:
            type_keys.append(key)
            user_keys[key_type] = type_keys
            config["user_keys"] = user_keys
            save_config(config)
            return True
    return False


def add_api_keys(keys: list) -> int:
    """把通用密钥追加到 api_keys 池，返回新增数量。"""
    cleaned = _dedup([str(k or "").strip() for k in keys if str(k or "").strip()])
    if not cleaned:
        return 0
    with _CONFIG_LOCK:
        config = load_config()
        existing = list(config.get("api_keys") or [])
        added = 0
        for k in cleaned:
            if k not in existing:
                existing.append(k)
                added += 1
        if added:
            config["api_keys"] = existing
            save_config(config)
        return added


def remove_user_key(key_type: str, key: str) -> bool:
    """从密钥池删除无效 Key。"""
    with _CONFIG_LOCK:
        config = load_config()
        user_keys = config.get("user_keys", {})
        type_keys = user_keys.get(key_type, [])
        if key in type_keys:
            type_keys.remove(key)
            user_keys[key_type] = type_keys
            config["user_keys"] = user_keys
            save_config(config)
            return True
    return False


def update_api_key_entry(old_key: str, new_key: str = "", key_type: str = "") -> tuple:
    """编辑密钥池中的一条记录：替换 Key 原文，并可移动到指定类型。

    Returns (changed, error_code). error_code: "" / "not_found" / "invalid_type" / "empty_key".
    """
    old_key = str(old_key or "").strip()
    new_key = str(new_key or "").strip()
    if not old_key:
        return False, "not_found"
    kt = str(key_type or "").strip().lower()
    if kt:
        kt = KEY_TYPE_ALIASES.get(kt, "")
        if not kt:
            return False, "invalid_type"
    if new_key and len(new_key) > 256:
        return False, "empty_key"
    target_key = new_key or old_key

    with _CONFIG_LOCK:
        config = load_config()
        changed = False
        provider_hit = False
        found_types = []
        shared = old_key in (config.get("api_keys") or [])
        single = config.get("api_key") == old_key

        providers_store = config.get("providers") or {}
        for pid, p in providers_store.items():
            if isinstance(p, dict) and str(p.get("api_key") or "").strip() == old_key:
                p["api_key"] = target_key
                provider_hit = True
                changed = True

        user_keys = config.get("user_keys") or {}
        for t in ("chat", "image", "video", "text"):
            arr = user_keys.get(t) or []
            if old_key in arr:
                found_types.append("chat" if t == "text" else t)
                user_keys[t] = [k for k in arr if k != old_key]
                changed = True

        if shared:
            config["api_keys"] = [k for k in (config.get("api_keys") or []) if k != old_key]
            changed = True
        if single:
            config.pop("api_key", None)
            changed = True

        if not changed:
            return False, "not_found"

        non_provider_found = bool(found_types or shared or single)
        # 只有在用户显式指定类型、或该 Key 原先就在普通池中时才重新归类；
        # 纯供应商 Key 留空类型时只改值，不额外塞进通用池。
        if kt == "all" or (kt == "" and (shared or single)):
            arr = list(config.get("api_keys") or [])
            if target_key not in arr:
                arr.append(target_key)
            config["api_keys"] = arr
        elif kt in ("chat", "image", "video"):
            user_keys.setdefault(kt, [])
            if target_key not in user_keys[kt]:
                user_keys[kt].append(target_key)
        elif non_provider_found:
            for t in (found_types or ["chat"]):
                user_keys.setdefault(t, [])
                if target_key not in user_keys[t]:
                    user_keys[t].append(target_key)

        config["user_keys"] = user_keys
        if provider_hit:
            config["providers"] = providers_store
        save_config(config)
        return True, ""


def get_api_key_entries() -> list:
    """给密钥管理页用的完整列表（含明文 key，由路由层负责脱敏），按 Key 去重。"""
    env_keys = set(_collect_env_keys())
    merged = {}
    order = []
    for key_type in KEY_POOL_TYPES:
        for e in _raw_key_pool_for_type(key_type):
            k = e["key"]
            if k not in merged:
                merged[k] = {
                    "key": k,
                    "types": [],
                    "origin": e["origin"],
                    "provider": e.get("provider", ""),
                    "source": "env" if k in env_keys else "config",
                }
                order.append(k)
            if key_type not in merged[k]["types"]:
                merged[k]["types"].append(key_type)
            # 优先级更高的来源保留（供应商/手动优先于 env）
            if e["origin"] in ("provider", "user_keys", "api_keys", "api_key"):
                merged[k]["origin"] = e["origin"]
                if e.get("provider"):
                    merged[k]["provider"] = e["provider"]
    out = []
    for k in order:
        item = merged[k]
        if len(item["types"]) >= 3:
            item["types"] = ["all"]
        out.append(item)
    return out


def record_key_response(key: str, response_time: float):
    _key_response_cache[key] = response_time


def _prefer_user_key_for_external(kind: str) -> str:
    """非 Agnes 供应商（Infistar / custom）优先使用该供应商配置的 Key。"""
    mk = "text" if kind == "chat" else kind
    try:
        provider = get_kind_provider(mk)
    except Exception:
        provider = DEFAULT_PROVIDER
    if provider != DEFAULT_PROVIDER:
        return _provider_settings_raw(provider)["api_key"]
    try:
        base = get_base_urls().get(mk, "")
    except Exception:
        return ""
    if "agnes-ai" in base:
        return ""
    keys = (load_config().get("user_keys", {}) or {}).get(mk, [])
    for key in keys:
        if key:
            return key
    return ""


def get_api_key() -> str:
    preferred = _prefer_user_key_for_external("chat")
    if preferred:
        return preferred
    pool = get_key_pool_for_type("chat") or get_key_pool_for_type("video") or get_key_pool_for_type("image")
    return pool[0] if pool else ""


def get_video_api_key() -> str:
    preferred = _prefer_user_key_for_external("video")
    if preferred:
        return preferred
    pool = get_key_pool_for_type("video")
    return pool[0] if pool else ""


def get_image_api_key() -> str:
    preferred = _prefer_user_key_for_external("image")
    if preferred:
        return preferred
    pool = get_key_pool_for_type("image")
    return pool[0] if pool else ""


def get_active_key_snapshot() -> dict:
    """返回聊天/图片/视频当前优先使用的 Key（只读，不推进轮换计数）。"""
    def first_of(kind: str) -> str:
        pool = _raw_key_pool_for_type(kind)
        return pool[0]["key"] if pool else ""

    chat = first_of("chat") or first_of("video") or first_of("image")
    image = first_of("image") or chat
    video = first_of("video") or chat
    return {"chat": chat, "image": image, "video": video}


def get_api_keys() -> list:
    pool = []
    pool.extend(get_key_pool_for_type("chat"))
    pool.extend(get_key_pool_for_type("image"))
    pool.extend(get_key_pool_for_type("video"))
    return _dedup(pool)


def get_api_keys_with_sources() -> list:
    env_keys = set(_collect_env_keys())
    out = []
    for item in get_api_key_entries():
        out.append({
            "key": item["key"],
            "source": item["source"],
            "types": item["types"],
            "origin": item["origin"],
            "provider": item["provider"],
        })
    return out


def get_api_keys_source() -> str:
    keys = get_api_keys()
    if not keys:
        return "none"
    return f"config:{len(keys)}"


def get_api_key_source() -> str:
    key = get_api_key()
    if not key:
        return "none"
    return "env" if key in set(_collect_env_keys()) else "config"


# ═══════════════════════════════════════════════════
# 配置读写
# ═══════════════════════════════════════════════════

def _ensure_config_dir():
    os.makedirs(CONFIG_DIR, exist_ok=True)
    try:
        os.chmod(CONFIG_DIR, 0o700)
    except OSError:
        pass


def _config_path_key() -> str:
    return os.path.abspath(CONFIG_FILE)


def _mark_config_corrupt(reason: str) -> str:
    """备份损坏配置并记住状态；同一进程内不会重复备份同一路径。"""
    key = _config_path_key()
    if key in _CORRUPT_CONFIG_BACKUPS:
        return _CORRUPT_CONFIG_BACKUPS[key]
    backup_path = ""
    try:
        if os.path.exists(CONFIG_FILE):
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            backup_path = f"{CONFIG_FILE}.corrupt-{stamp}-{uuid.uuid4().hex[:6]}.bak"
            with open(CONFIG_FILE, "rb") as src, open(backup_path, "wb") as dst:
                dst.write(src.read())
            try:
                os.chmod(backup_path, 0o600)
            except OSError:
                pass
    except Exception as e:
        logger.error(f"[配置] 备份损坏配置失败: {e}")
    _CORRUPT_CONFIG_BACKUPS[key] = backup_path
    logger.error(
        f"[配置] config.json {reason}，已按空配置运行并锁定写入；"
        f"原文件保留，备份: {backup_path or '备份失败'}。修复或删除原文件后可恢复写入。"
    )
    return backup_path


def _clear_corrupt_flag_if_healthy():
    """如果损坏文件已被用户修复/删除，解除写入锁定。"""
    key = _config_path_key()
    if key in _CORRUPT_CONFIG_BACKUPS and not os.path.exists(CONFIG_FILE):
        _CORRUPT_CONFIG_BACKUPS.pop(key, None)


def load_config() -> dict:
    _ensure_config_dir()
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("配置根节点不是 JSON 对象")
            if data.get("__yc_enc__"):
                cls = _secure_store_cls()
                if cls is None:
                    raise RuntimeError("当前环境无法解密 Android 加密配置")
                plain = str(cls.decrypt(str(data.get("data", ""))))
                decoded = json.loads(plain)
                if not isinstance(decoded, dict):
                    raise ValueError("加密配置内容不是 JSON 对象")
                _CORRUPT_CONFIG_BACKUPS.pop(_config_path_key(), None)
                return decoded
            _CORRUPT_CONFIG_BACKUPS.pop(_config_path_key(), None)
            return data
        except json.JSONDecodeError as e:
            _mark_config_corrupt(f"JSON 格式损坏（{e.msg}）")
            return {}
        except Exception as e:
            _mark_config_corrupt(f"读取/解密失败（{e}）")
            return {}
    _clear_corrupt_flag_if_healthy()
    return {}


def save_config(config: dict):
    with _CONFIG_LOCK:
        _ensure_config_dir()
        corrupt_key = _config_path_key()
        if corrupt_key in _CORRUPT_CONFIG_BACKUPS:
            if os.path.exists(CONFIG_FILE):
                backup = _CORRUPT_CONFIG_BACKUPS.get(corrupt_key) or "未生成备份"
                raise ConfigCorruptError(
                    "配置文件损坏或无法解密，已阻止覆盖以防丢失密钥。"
                    f"请修复或删除原文件后重试（备份：{backup}）。"
                )
            _CORRUPT_CONFIG_BACKUPS.pop(corrupt_key, None)
        tmp_path = f"{CONFIG_FILE}.{uuid.uuid4().hex}.tmp"
        try:
            payload = config
            cls = _secure_store_cls()
            if cls is not None:
                plain = json.dumps(config, ensure_ascii=False)
                payload = {"__yc_enc__": 1, "data": str(cls.encrypt(plain))}
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)
            try:
                os.chmod(tmp_path, 0o600)
            except OSError:
                pass
            os.replace(tmp_path, CONFIG_FILE)
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass


def set_api_key(key: str):
    key = (key or "").strip()
    with _CONFIG_LOCK:
        config = load_config()
        if not key:
            config.pop("api_key", None)
        else:
            config["api_key"] = key
        save_config(config)


def delete_api_key() -> bool:
    with _CONFIG_LOCK:
        config = load_config()
        removed = any(k in config for k in ("api_key", "api_keys", "user_keys"))
        config.pop("api_key", None)
        config.pop("api_keys", None)
        if config.get("user_keys"):
            config["user_keys"] = {}
        if removed:
            save_config(config)
    return removed


def set_api_keys(keys: list) -> None:
    cleaned = _dedup([(k or "").strip() for k in keys if (k or "").strip()])
    with _CONFIG_LOCK:
        config = load_config()
        config["api_keys"] = cleaned
        config.pop("api_key", None)
        save_config(config)


def remove_api_key_single(key: str) -> tuple:
    with _CONFIG_LOCK:
        config = load_config()
        changed = False
        if config.get("api_key") == key:
            config.pop("api_key", None)
            changed = True
        if key in (config.get("api_keys") or []):
            config["api_keys"] = [k for k in config["api_keys"] if k != key]
            changed = True
        user_keys_all = config.get("user_keys", {}) or {}
        for key_type in ["chat", "image", "video", "text"]:
            user_keys = user_keys_all.get(key_type, []) or []
            if key in user_keys:
                user_keys_all[key_type] = [k for k in user_keys if k != key]
                changed = True
        if user_keys_all:
            config["user_keys"] = user_keys_all
        providers_store = config.get("providers", {}) or {}
        for pid, p in providers_store.items():
            if isinstance(p, dict) and str(p.get("api_key") or "").strip() == key:
                p["api_key"] = ""
                changed = True
        if changed:
            if providers_store:
                config["providers"] = providers_store
            save_config(config)
    env_keys = set(_collect_env_keys()) | set((config.get("official_keys") or {}).values())
    still_active = key in env_keys
    return changed, still_active


# ═══════════════════════════════════════════════════
# 工作目录管理
# ═══════════════════════════════════════════════════

REGRESSION_WORKING_DIR_ENV = "YOUCHUANG_REGRESSION_WORKING_DIR"
DEFAULT_WORKSPACE_NAME = "默认空间"


def _default_working_dir() -> str:
    return os.path.join(APP_ROOT_DIR, ".working_dir")


def _default_workspace_entry() -> dict:
    return {"path": _default_working_dir(), "name": DEFAULT_WORKSPACE_NAME, "is_default": True}


def get_working_dir() -> str:
    env_dir = os.environ.get(REGRESSION_WORKING_DIR_ENV, "")
    if env_dir:
        return env_dir
    active = load_settings().active_workspace
    if active:
        return active
    return _default_working_dir()


def get_workspace_root() -> str:
    return "/"


def get_workspaces() -> list:
    settings = load_settings()
    user_workspaces = [ws.model_dump() for ws in settings.workspaces]
    default_path = _default_working_dir()
    filtered = [ws for ws in user_workspaces if os.path.abspath(ws.get("path", "")) != default_path]
    return [_default_workspace_entry()] + filtered


def add_workspace(path: str, name: str = "") -> dict:
    path = os.path.abspath(path)
    config = load_config()
    workspaces = config.get("workspaces", [])
    for ws in workspaces:
        if os.path.abspath(ws.get("path", "")) == path:
            if name:
                ws["name"] = name
            save_config(config)
            return ws
    entry = {"path": path, "name": name or os.path.basename(path) or path}
    workspaces.append(entry)
    config["workspaces"] = workspaces
    if not config.get("active_workspace"):
        config["active_workspace"] = path
    save_config(config)
    return entry


def remove_workspace(path: str) -> bool:
    path = os.path.abspath(path)
    if path == _default_working_dir():
        return False
    config = load_config()
    workspaces = config.get("workspaces", [])
    new_list = [ws for ws in workspaces if os.path.abspath(ws.get("path", "")) != path]
    if len(new_list) == len(workspaces):
        return False
    config["workspaces"] = new_list
    if os.path.abspath(config.get("active_workspace", "")) == path:
        config.pop("active_workspace", None)
    save_config(config)
    return True


def get_active_workspace() -> str:
    return get_working_dir()


def set_active_workspace(path: str) -> str:
    path = os.path.abspath(path)
    valid_paths = [os.path.abspath(ws.get("path", "")) for ws in get_workspaces()]
    if path not in valid_paths:
        raise ValueError(f"工作目录未配置: {path}")
    config = load_config()
    if path == _default_working_dir():
        config.pop("active_workspace", None)
    else:
        config["active_workspace"] = path
    save_config(config)
    return path


# ═══════════════════════════════════════════════════
# 音频 / 字幕默认配置
# ═══════════════════════════════════════════════════

DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"

from core.audio.voices import (
    get_voice_catalog,
    get_voice_by_id,
    get_voice_lang,
    is_voice_compatible,
    is_voice_compatible_with_text,
    load_voice_catalog,
    VOICE_PREVIEW_TEXTS,
    LANG_COMPAT,
    PROJECT_LANGUAGES,
)


def AVAILABLE_VOICES() -> list:
    cat = get_voice_catalog()
    result = []
    for group in cat.get("languages", []):
        for v in group.get("voices", []):
            result.append({"id": v["id"], "label": f"{v['name']}（{v['region']}）"})
    return result


def get_default_subtitle_style() -> SubtitleStyle:
    return SubtitleStyle(
        font=DEFAULT_CHINESE_FONT,
        color="white",
        position=("center", "bottom-80"),
        fontsize=48,
        stroke_color="black",
        stroke_width=2,
        bg_color=(0, 0, 0, 128),
    )


def get_default_subtitle_config() -> SubtitleConfig:
    return SubtitleConfig(
        enabled=True,
        style=get_default_subtitle_style(),
    )


def get_default_audio_config() -> AudioConfig:
    return AudioConfig(
        enabled=True,
        voice=DEFAULT_VOICE,
        rate="+0%",
    )


# ═══════════════════════════════════════════════════
# 水印配置
# ═══════════════════════════════════════════════════

DEFAULT_WATERMARK_ENABLED = False
DEFAULT_WATERMARK_LANGUAGE = "auto"

WATERMARK_PROMO_TEXT_ZH = "为视频添加 柚创视频生成器 水印，分享时让更多人发现这个工具"
WATERMARK_PROMO_TEXT_EN = "Add an 柚创视频生成器 watermark to help more creators discover this tool"


def get_watermark_config() -> dict:
    settings = load_settings()
    wm = settings.watermark
    return {
        "enabled": wm.enabled if wm.enabled is not None else DEFAULT_WATERMARK_ENABLED,
        "language": wm.language or DEFAULT_WATERMARK_LANGUAGE,
    }


def set_watermark_config(enabled: bool = None, language: str = None):
    config = load_config()
    wm = config.get("watermark", {})
    if enabled is not None:
        wm["enabled"] = enabled
    if language is not None:
        wm["language"] = language
    config["watermark"] = wm
    save_config(config)


# ═══════════════════════════════════════════════════
# 视频参数预设
# ═══════════════════════════════════════════════════

VIDEO_RESOLUTION_PRESETS = {
    "portrait": {"width": 768, "height": 1152, "label": "竖屏 9:16"},
    "landscape": {"width": 1152, "height": 768, "label": "横屏 16:9"},
    "square": {"width": 1024, "height": 1024, "label": "方形 1:1"},
}

DURATION_FRAME_MAP = {
    5: (121, 24),
    10: (241, 24),
    15: (361, 24),
    18: (441, 24),
    20: (441, 22),
}


# ═══════════════════════════════════════════════════
# 模型选择配置
# ═══════════════════════════════════════════════════

DEFAULT_TEXT_MODEL = "agnes-3.0-flash"
DEFAULT_IMAGE_MODEL = "agnes-image-2.5-flash"
DEFAULT_VIDEO_MODEL = "agnes-video-2.5-flash"

DEFAULT_MODELS = {
    "text": DEFAULT_TEXT_MODEL,
    "image": DEFAULT_IMAGE_MODEL,
    "video": DEFAULT_VIDEO_MODEL,
}

# 前台可选模型目录（与前端 ConfigPanel 展示一致，用户指定的 Agnes 免费模型）
MODEL_CATALOG = {
    "text": [
        {"id": "agnes-2.5-flash", "name": "Agnes 2.5 Flash"},
        {"id": "agnes-3.0-flash", "name": "Agnes 3.0 Flash"},
    ],
    "image": [
        {"id": "agnes-image-2.0-flash", "name": "Agnes Image 2.0 Flash"},
        {"id": "agnes-image-2.1-flash", "name": "Agnes Image 2.1 Flash"},
        {"id": "agnes-image-2.5-flash", "name": "Agnes Image 2.5 Flash"},
    ],
    "video": [
        # 双模型并存：官方渠道动态波动（2.0 可能 model_not_found、2.5 可能 queue_full），
        # 由用户在前端选择 + 后端渠道感知自动降级兜底
        {"id": "agnes-video-v2.0", "name": "Agnes Video 2.0"},
        {"id": "agnes-video-2.5-flash", "name": "Agnes Video 2.5 Flash"},
    ],
}

MODEL_CATALOG_IDS = {k: [m["id"] for m in v] for k, v in MODEL_CATALOG.items()}


# ═══════════════════════════════════════════════════
# 供应商（Provider）系统： Agnes 免费 / Infistar 付费 / 自定义网关
# ═══════════════════════════════════════════════════

PROVIDER_AGNES = "agnes"
PROVIDER_INFISTAR = "infistar"
PROVIDER_CUSTOM = "custom"
PROVIDER_IDS = (PROVIDER_AGNES, PROVIDER_INFISTAR, PROVIDER_CUSTOM)
DEFAULT_PROVIDER = PROVIDER_AGNES
MODEL_KINDS = ("text", "image", "video")

INFISTAR_BASE_URL_OPTIONS = (
    "https://infistar.ai/v1",
    "https://infistar.cc/v1",
)
DEFAULT_INFISTAR_BASE_URL = INFISTAR_BASE_URL_OPTIONS[0]
DEFAULT_CUSTOM_BASE_URL = ""

INFISTAR_DEFAULT_MODELS = {
    "text": "deepseek-v4.1-flash",
    "image": "gpt-image-2.5-flare",
    "video": "doubao-seedance-2.0-mini",
}
INFISTAR_MODEL_PRESETS = {
    "text": [
        "deepseek-v4.1-flash", "gemini-3.6-flash", "gpt-5-mini",
        "claude-sonnet-5", "gemini-3-flash",
    ],
    "image": [
        "gpt-image-2.5-flare", "gpt-image-2.5-sunburst",
        "gemini-3.1-flash-lite-image", "gpt-image-2",
        "doubao-seedream-5-0-flash",
    ],
    "video": [
        "doubao-seedance-2.0-mini", "wan3.0-video", "happywan",
        "jimeng-video-3.0", "minimax-h3",
    ],
}


def _default_provider_store() -> dict:
    return {
        PROVIDER_AGNES: {
            "base_url": "",
            "api_key": "",
            "models": {k: DEFAULT_MODELS[k] for k in MODEL_KINDS},
        },
        PROVIDER_INFISTAR: {
            "base_url": DEFAULT_INFISTAR_BASE_URL,
            "api_key": "",
            "models": dict(INFISTAR_DEFAULT_MODELS),
        },
        PROVIDER_CUSTOM: {
            "base_url": "",
            "api_key": "",
            "models": {"text": "", "image": "", "video": ""},
        },
    }


def get_kind_provider(kind: str) -> str:
    """返回 text / image / video 当前选中的供应商 id。"""
    if kind not in MODEL_KINDS:
        raise ValueError(f"unknown model kind: {kind!r}")
    raw = str((load_config().get("models", {}) or {}).get(f"{kind}_provider") or "").strip().lower()
    return raw if raw in PROVIDER_IDS else DEFAULT_PROVIDER


def _provider_settings_raw(pid: str) -> dict:
    defaults = _default_provider_store().get(pid, {"base_url": "", "api_key": "", "models": {}})
    raw = ((load_config().get("providers") or {}).get(pid) or {}) if pid in PROVIDER_IDS else {}
    models_raw = raw.get("models") if isinstance(raw.get("models"), dict) else {}
    return {
        "base_url": str(raw.get("base_url") or defaults.get("base_url") or "").strip(),
        "api_key": str(raw.get("api_key") or "").strip(),
        "models": {
            k: str(models_raw.get(k) or (defaults.get("models") or {}).get(k) or "")
            for k in MODEL_KINDS
        },
    }


def get_provider_settings(pid: str, mask_key: bool = True) -> dict:
    """返回某供应商的配置；api_key 默认掩码。"""
    s = _provider_settings_raw(pid)
    key = s["api_key"]
    masked = bool(key)
    if mask_key and key:
        masked_key = ("****" + key[-4:]) if len(key) >= 4 else "****"
    else:
        masked_key = key
    presets = INFISTAR_MODEL_PRESETS if pid == PROVIDER_INFISTAR else {}
    return {
        "id": pid,
        "base_url": s["base_url"],
        "api_key": masked_key,
        "api_key_configured": bool(key),
        "models": s["models"],
        "presets": presets,
        "base_url_options": list(INFISTAR_BASE_URL_OPTIONS) if pid == PROVIDER_INFISTAR else [],
        "configured": bool(key and s["base_url"]) if pid != PROVIDER_AGNES else True,
    }


def set_provider_settings(
    pid: str,
    base_url: str = None,
    api_key: str = None,
    text_model: str = None,
    image_model: str = None,
    video_model: str = None,
) -> dict:
    """保存供应商配置。api_key 传 '****' 开头的掩码时保留原 Key。"""
    if pid not in PROVIDER_IDS or pid == PROVIDER_AGNES:
        raise ValueError("只能配置 infistar 或 custom 供应商")
    config = load_config()
    store = config.get("providers") or {}
    cur = _provider_settings_raw(pid)
    if base_url is not None:
        cur["base_url"] = base_url.strip().rstrip("/")
    if api_key is not None and not api_key.startswith("****"):
        cur["api_key"] = api_key.strip()
    for kind, val in (("text", text_model), ("image", image_model), ("video", video_model)):
        if val is not None and val.strip():
            cur["models"][kind] = val.strip()
    store[pid] = cur
    config["providers"] = store
    save_config(config)
    return get_provider_settings(pid)


def set_kind_provider(kind: str, provider: str) -> str:
    """选择某一类型的供应商（agnes / infistar / custom）。"""
    if kind not in MODEL_KINDS:
        raise ValueError(f"unknown model kind: {kind!r}")
    value = (provider or "").strip().lower() or DEFAULT_PROVIDER
    if value not in PROVIDER_IDS:
        raise ValueError(f"未知供应商: {provider!r}")
    config = load_config()
    m = config.get("models", {}) or {}
    m[f"{kind}_provider"] = "" if value == DEFAULT_PROVIDER else value
    # 切到付费/自定义时，若模型名仍为空则填该供应商默认模型
    if value != DEFAULT_PROVIDER:
        cur = _provider_settings_raw(value)
        if not cur["models"].get(kind):
            cur["models"][kind] = INFISTAR_DEFAULT_MODELS.get(kind, "") if value == PROVIDER_INFISTAR else ""
            store = config.get("providers") or {}
            store[value] = cur
            config["providers"] = store
    config["models"] = m
    save_config(config)
    return value


def reset_all_providers_to_agnes() -> dict:
    """一键切回 Agnes 免费供应商（保留已填写的付费 Key，方便再次切换）。"""
    config = load_config()
    m = config.get("models", {}) or {}
    for kind in MODEL_KINDS:
        m[f"{kind}_provider"] = ""
        m[kind] = DEFAULT_MODELS[kind]
    config["models"] = m
    save_config(config)
    return get_selected_models()


def providers_snapshot() -> dict:
    """给前端设置页用的完整供应商快照（Key 已掩码）。"""
    return {
        "active": {k: get_kind_provider(k) for k in MODEL_KINDS},
        "selected_models": get_selected_models(),
        "providers": {
            "agnes": {
                "id": "agnes",
                "configured": True,
                "base_url": "",
                "api_key_configured": True,
                "api_key": "",
                "models": {k: DEFAULT_MODELS[k] for k in MODEL_KINDS},
                "presets": {k: MODEL_CATALOG_IDS.get(k, []) for k in MODEL_KINDS},
                "base_url_options": [],
            },
            "infistar": get_provider_settings(PROVIDER_INFISTAR),
            "custom": get_provider_settings(PROVIDER_CUSTOM),
        },
    }


def get_selected_models() -> dict:
    config = load_config()
    m = config.get("models", {}) or {}
    defaults = {"text": DEFAULT_TEXT_MODEL, "image": DEFAULT_IMAGE_MODEL, "video": DEFAULT_VIDEO_MODEL}
    result = {}
    for kind in MODEL_KINDS:
        provider = get_kind_provider(kind)
        if provider != DEFAULT_PROVIDER:
            val = (_provider_settings_raw(provider)["models"].get(kind) or "").strip()
            result[kind] = val or INFISTAR_DEFAULT_MODELS.get(kind, defaults[kind]) if provider == PROVIDER_INFISTAR else (val or defaults[kind])
        else:
            result[kind] = m.get(kind) or defaults[kind]
    result["video_chat"] = result["video"] if not m.get("video_chat") or get_kind_provider("video") != DEFAULT_PROVIDER else m.get("video_chat")
    return result


def set_selected_models(text: str = None, image: str = None, video: str = None, video_chat: str = None) -> dict:
    config = load_config()
    m = config.get("models", {}) or {}
    store = config.get("providers") or {}
    for kind, val in (("text", text), ("image", image), ("video", video)):
        if val is None:
            continue
        m[kind] = val
        provider = get_kind_provider(kind)
        if provider != DEFAULT_PROVIDER:
            cur = _provider_settings_raw(provider)
            cur["models"][kind] = val.strip()
            store[provider] = cur
    if video_chat is not None:
        m["video_chat"] = video_chat
    config["models"] = m
    config["providers"] = store
    save_config(config)
    return get_selected_models()


# ═══════════════════════════════════════════════════
# 柚创 API 域名配置
# ═══════════════════════════════════════════════════

YOUCHUANG_DOMAIN_MAP = {
    "com": "https://apihub.agnes-ai.com",
    "cn": "https://apihub.agnes-ai.cn",
}

# 2026-12 官方国际站入口 apihub.agnes-ai.com 出现连接超时/网关 503（上游连接失败），
# 中国站镜像 apihub.agnes-ai.cn 与现有平台 Key 完全兼容且可正常出图/提交视频任务，
# 因此默认切到 cn；旧配置里显式写了 com 的仍可继续使用（http_session 会做自动兜底）。
_DEFAULT_DOMAIN = "cn"


def get_youchuang_domain() -> str:
    return load_settings().youchuang_domain or _DEFAULT_DOMAIN


def set_youchuang_domain(domain: str):
    config = load_config()
    config["youchuang_domain"] = domain
    save_config(config)


def get_base_urls() -> dict:
    """返回三类（text/image/video）各自的 API Base URL。

    优先级：非 agnes 供应商的 base_url → 用户配置 base_urls[kind] →
    旧版 custom_base_url → 域名默认。任意 OpenAI 兼容服务均可通过前端填写接入。
    """
    config = load_config()
    bu = config.get("base_urls", {}) or {}
    custom = (config.get("custom_base_url") or "").strip()
    domain = get_youchuang_domain()
    root = YOUCHUANG_DOMAIN_MAP.get(domain, YOUCHUANG_DOMAIN_MAP[_DEFAULT_DOMAIN])
    default = f"{root}/v1"

    def resolve(kind: str) -> str:
        provider = get_kind_provider(kind)
        if provider != DEFAULT_PROVIDER:
            p = _provider_settings_raw(provider)
            if p["base_url"]:
                return p["base_url"].rstrip("/")
        v = (bu.get(kind) or "").strip()
        if v:
            return v.rstrip("/")
        if custom:
            return custom.rstrip("/")
        return default

    return {
        "text": resolve("text"),
        "image": resolve("image"),
        "video": resolve("video"),
    }


def get_youchuang_base_url(kind: str = "text") -> str:
    """按类型获取 API Base URL（兼容旧版无参调用，默认文本类型）。"""
    urls = get_base_urls()
    return urls.get(kind, urls["text"])


def get_external_base_url(kind: str = "video", model: str = "") -> str:
    """解析第三方模型对应的网关 Base URL。

    优先使用当前 kind 配置的非 Agnes 供应商地址；若供应商仍是 agnes 但模型是
    第三方模型，且恰好只有一个外部网关（custom/infistar）配置了完整地址与 Key，
    则自动指向该网关，避免把外部模型误发到 Agnes 官方域名。
    """
    mk = "text" if kind == "chat" else kind
    try:
        provider = get_kind_provider(mk)
    except Exception:
        provider = DEFAULT_PROVIDER
    if provider != DEFAULT_PROVIDER:
        p = _provider_settings_raw(provider)
        if p.get("base_url"):
            return p["base_url"].rstrip("/")
    base = get_youchuang_base_url(mk)
    if "agnes-ai" in base and model and not str(model).startswith("agnes-"):
        candidates = []
        for pid in ("custom", "infistar"):
            try:
                ps = _provider_settings_raw(pid)
            except Exception:
                continue
            if ps.get("base_url") and ps.get("api_key"):
                candidates.append(ps["base_url"].rstrip("/"))
        if len(candidates) == 1:
            return candidates[0]
    return base.rstrip("/")


def resolve_external_api_key(kind: str, model: str, fallback_key: str = "") -> str:
    """为第三方模型找到与目标网关地址匹配的 Key。"""
    mk = "text" if kind == "chat" else kind
    target = get_external_base_url(kind, model).rstrip("/")
    for pid in (get_kind_provider(mk), "custom", "infistar"):
        if pid == DEFAULT_PROVIDER:
            continue
        try:
            ps = _provider_settings_raw(pid)
        except Exception:
            continue
        if ps.get("base_url") and ps.get("api_key") and ps["base_url"].rstrip("/") == target:
            return ps["api_key"]
    return fallback_key


def get_youchuang_api_root(kind: str = "video") -> str:
    """从类型 Base URL 推导域名根（去掉尾部 /v1），用于视频任务轮询端点。"""
    base = get_youchuang_base_url(kind)
    if base.endswith("/v1"):
        return base[:-3].rstrip("/")
    return base


def set_base_urls(text: str = None, image: str = None, video: str = None) -> dict:
    """保存三类独立的 API Base URL；text/image/video 可分别指向不同服务商。"""
    config = load_config()
    bu = config.get("base_urls", {}) or {}
    if text is not None:
        bu["text"] = text.strip().rstrip("/")
    if image is not None:
        bu["image"] = image.strip().rstrip("/")
    if video is not None:
        bu["video"] = video.strip().rstrip("/")
    config["base_urls"] = bu
    # 旧版全类型共用字段不再单独保留（读取端已兼容）
    if "custom_base_url" in config:
        del config["custom_base_url"]
    save_config(config)
    return get_base_urls()


# ═══════════════════════════════════════════════════
# 排队预算（移植自竞品「长任务模式」）
# ═══════════════════════════════════════════════════

# 0 表示沿用柚创原有策略：无限排队，直到排上、用户取消或切换模型。
# 配置为 5–480（分钟）时，超过预算会自动停止等待并给出明确提示。
DEFAULT_VIDEO_QUEUE_BUDGET_MINUTES = 0


def get_video_queue_budget_minutes() -> int:
    """读取视频排队预算（分钟）；0 = 不限时。非法值回落为 0。"""
    raw = (load_config() or {}).get("video_queue_budget_minutes", 0)
    try:
        minutes = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_VIDEO_QUEUE_BUDGET_MINUTES
    if minutes <= 0:
        return DEFAULT_VIDEO_QUEUE_BUDGET_MINUTES
    from core.api.long_task import clamp_timeout_minutes

    return clamp_timeout_minutes(minutes)


def set_video_queue_budget_minutes(minutes: int) -> int:
    """保存排队预算；0 表示不限时，其余收敛到 5–480 分钟。"""
    try:
        value = int(minutes)
    except (TypeError, ValueError):
        value = 0
    if value > 0:
        from core.api.long_task import clamp_timeout_minutes

        value = clamp_timeout_minutes(value)
    config = load_config()
    config["video_queue_budget_minutes"] = value
    save_config(config)
    return value