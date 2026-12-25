"""
柚创物体描述库 — 两库系统（线程安全版）
auto: 用户审核通过的完整描述
review: 被踩的问题 + 人工审核
"""

import json as json_lib
import logging
import os as os_lib
import shutil
import threading
from datetime import datetime

logger = logging.getLogger(__name__)

_BASE_DIR = os_lib.path.dirname(os_lib.path.abspath(__file__))
AUTO_JSON = os_lib.path.join(_BASE_DIR, "features_auto.json")
REVIEW_JSON = os_lib.path.join(_BASE_DIR, "features_review.json")

_FALLBACK_ADMIN_PASSWORD = None
_ADMIN_PWD_LOCK = threading.Lock()


def _admin_config_path() -> str:
    try:
        from core.config import CONFIG_FILE
        cfg_file = str(CONFIG_FILE)
    except Exception:
        cfg_file = os_lib.path.join(
            os_lib.path.dirname(os_lib.path.dirname(os_lib.path.dirname(os_lib.path.abspath(__file__)))),
            ".youchuang_config", "config.json",
        )
    if not os_lib.path.exists(cfg_file):
        alt = os_lib.path.join(
            os_lib.path.dirname(os_lib.path.dirname(os_lib.path.dirname(os_lib.path.abspath(__file__)))),
            ".youchuang_config", "config.json",
        )
        if os_lib.path.exists(alt):
            cfg_file = alt
    return cfg_file


def _get_admin_password() -> str:
    """读取管理员密码：环境变量 YOUCHUANG_ADMIN_PASSWORD/ADMIN_PASSWORD > config.json admin_password > 首次生成并持久化到 config.json。"""
    global _FALLBACK_ADMIN_PASSWORD
    env_pwd = (os_lib.environ.get("YOUCHUANG_ADMIN_PASSWORD") or os_lib.environ.get("ADMIN_PASSWORD") or "").strip()
    if env_pwd:
        return env_pwd
    with _ADMIN_PWD_LOCK:
        cfg_file = _admin_config_path()
        try:
            if os_lib.path.exists(cfg_file):
                with open(cfg_file, "r", encoding="utf-8") as _f:
                    _cfg = json_lib.load(_f)
                _pwd = str((_cfg or {}).get("admin_password", "")).strip()
                if _pwd:
                    return _pwd
            else:
                _cfg = {}
            # 首次未配置时生成强随机密码并持久化，避免重启失效且站长可在配置文件中查看/修改
            import secrets as _secrets
            generated = _secrets.token_urlsafe(9)
            _cfg["admin_password"] = generated
            os_lib.makedirs(os_lib.path.dirname(os_lib.path.abspath(cfg_file)), exist_ok=True)
            tmp_file = cfg_file + ".admin.tmp"
            with open(tmp_file, "w", encoding="utf-8") as _f:
                json_lib.dump(_cfg, _f, ensure_ascii=False, indent=2)
            os_lib.replace(tmp_file, cfg_file)
            _FALLBACK_ADMIN_PASSWORD = generated
            logger.warning(
                "[安全] 已生成管理员密码并写入 %s 的 admin_password 字段（可直接查看或修改，也可设置环境变量 YOUCHUANG_ADMIN_PASSWORD）",
                cfg_file,
            )
            return generated
        except Exception as e:
            logger.error("[安全] 管理员密码持久化失败: %s", e)
            if not _FALLBACK_ADMIN_PASSWORD:
                import secrets as _secrets
                _FALLBACK_ADMIN_PASSWORD = _secrets.token_urlsafe(9)
                logger.warning("[安全] 管理员密码持久化失败，本次运行临时管理员密码（仅服务端日志可见）: %s", _FALLBACK_ADMIN_PASSWORD)
            return _FALLBACK_ADMIN_PASSWORD

_auto_lock = threading.Lock()
_review_lock = threading.Lock()

MAX_DESCRIPTION_LENGTH = 300
MAX_ENTRIES_PER_WORD = 10

# 手工描述库（合并正面 + 负面）
OBJECT_DESCRIPTIONS = {
    "柚子": "柚子，皮黄绿色粗糙厚实，不要像葡萄柚",
    "苹果": "苹果，红色光滑果皮",
    "香蕉": "香蕉，黄色弯曲长",
    "橙子": "橙子，橙色圆形果皮光滑",
    "西瓜": "西瓜，绿色条纹大圆形",
    "草莓": "草莓，红色心形小果实",
    "葡萄": "葡萄，紫色小圆珠成串",
    "梨": "梨，黄绿色葫芦形",
    "桃子": "桃子，粉红色圆形有绒毛",
    "芒果": "芒果，黄橙色椭圆形",
    "猕猴桃": "猕猴桃，棕色毛茸茸椭圆形",
    "羊": "羊，白色蓬松卷毛，黑色脸",
    "猫": "猫，毛茸茸圆脸大眼睛，四条腿",
    "狗": "狗，四条腿",
    "兔子": "兔子，白色长耳朵红眼睛",
    "熊猫": "熊猫，黑白相间，黑眼圈",
    "小鸡": "小鸡，黄色毛茸茸，两条腿",
}

ALIASES = {
    "文旦": "柚子",
    "蜜柚": "柚子",
    "水饺": "饺子",
    "锅贴": "饺子",
    "小笼包": "包子",
}

EN_TO_CN = {
    "pomelo": "柚子",
    "apple": "苹果",
    "banana": "香蕉",
    "orange": "橙子",
    "watermelon": "西瓜",
    "strawberry": "草莓",
    "grape": "葡萄",
    "pear": "梨",
    "peach": "桃子",
    "mango": "芒果",
    "kiwi": "猕猴桃",
    "sheep": "羊",
    "cat": "猫",
    "dog": "狗",
    "rabbit": "兔子",
    "panda": "熊猫",
    "chick": "小鸡",
}


def _load(path: str) -> dict:
    if os_lib.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json_lib.load(f)
        except Exception:
            return {}
    return {}


def _save_with_lock(path: str, data: dict, lock: threading.Lock):
    with lock:
        if os_lib.path.exists(path):
            backup = path + ".bak"
            try:
                shutil.copy2(path, backup)
            except Exception:
                pass
        tmp_path = path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json_lib.dump(data, f, ensure_ascii=False, indent=2)
        os_lib.replace(tmp_path, path)


def get_description(word: str) -> str:
    """根据物体返回完整描述（含正面+负面）。"""
    word = word.strip()
    word = ALIASES.get(word, word)

    word_lower = word.lower()
    for en, cn in EN_TO_CN.items():
        if en in word_lower:
            word = cn
            break

    # auto 库
    auto_data = _load(AUTO_JSON)
    entry = auto_data.get(word, {})
    description = entry.get("description", "")

    # 手工库子串匹配
    if not description:
        for key, val in OBJECT_DESCRIPTIONS.items():
            if key in word:
                description = val
                break

    return description


def save_auto_description(word: str, description: str) -> bool:
    """保存完整描述到 auto 库（覆盖）。"""
    word = word.strip()
    description = description.strip()[:MAX_DESCRIPTION_LENGTH]
    if not description:
        return False

    data = _load(AUTO_JSON)
    data[word] = {
        "description": description,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "downvotes": 0,
    }
    _save_with_lock(AUTO_JSON, data, _auto_lock)
    return True


def submit_feedback(word: str, chinese_issue: str) -> dict:
    """用户点踩 → 进入 review 库。"""
    word = word.strip()
    word = ALIASES.get(word, word)

    if not chinese_issue.strip():
        chinese_issue = "画面有问题"

    review_data = _load(REVIEW_JSON)
    if word not in review_data:
        review_data[word] = {
            "issues": [],
            "downvotes": 0,
            "reported_at": datetime.now().isoformat(),
        }

    if len(review_data[word]["issues"]) >= MAX_ENTRIES_PER_WORD:
        review_data[word]["issues"] = review_data[word]["issues"][-(MAX_ENTRIES_PER_WORD - 1):]

    review_data[word]["issues"].append({
        "chinese": chinese_issue.strip()[:100],
        "created_at": datetime.now().isoformat(),
    })
    review_data[word]["downvotes"] += 1

    _save_with_lock(REVIEW_JSON, review_data, _review_lock)
    return {"ok": True}


def get_review_list() -> list:
    data = _load(REVIEW_JSON)
    result = []
    for word, entry in data.items():
        result.append({
            "word": word,
            "downvotes": entry.get("downvotes", 0),
            "issues": entry.get("issues", []),
        })
    return sorted(result, key=lambda x: x["downvotes"], reverse=True)


def approve_review(word: str, description: str) -> bool:
    """审核通过 → 保存完整描述到 auto 库。"""
    word = word.strip()

    review_data = _load(REVIEW_JSON)
    if word in review_data:
        review_data.pop(word)
        _save_with_lock(REVIEW_JSON, review_data, _review_lock)

    return save_auto_description(word, description)


def delete_review(word: str) -> bool:
    word = word.strip()
    review_data = _load(REVIEW_JSON)
    if word not in review_data:
        return False
    review_data.pop(word)
    _save_with_lock(REVIEW_JSON, review_data, _review_lock)
    return True


def verify_admin(password: str) -> bool:
    import hmac
    if not password or not isinstance(password, str) or len(password) > 128:
        return False
    return hmac.compare_digest(password, _get_admin_password())


def get_all_descriptions() -> dict:
    """返回所有描述（手工库 + auto 库）。"""
    result = {}
    result.update(OBJECT_DESCRIPTIONS)
    auto_data = _load(AUTO_JSON)
    for word, entry in auto_data.items():
        result[word] = entry.get("description", "")
    return result


def save_description(word: str, description: str) -> bool:
    """保存描述（覆盖）。"""
    return save_auto_description(word, description)


def delete_description(word: str) -> bool:
    """删除描述（手工库的词不能删，auto 库的可以删）。"""
    word = word.strip()
    if word in OBJECT_DESCRIPTIONS:
        return False
    data = _load(AUTO_JSON)
    if word not in data:
        return False
    data.pop(word)
    _save_with_lock(AUTO_JSON, data, _auto_lock)
    return True