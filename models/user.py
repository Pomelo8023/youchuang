"""用户模型 — 用户名密码认证（PBKDF2 + 盐 + 线程安全原子写入）。"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import threading
import time
import uuid

from core.config import CONFIG_DIR

logger = logging.getLogger(__name__)

USER_FILE = os.path.join(CONFIG_DIR, "users.json")

USERNAME_RE = re.compile(r"^[\w\-\u4e00-\u9fff]{2,32}$")
MAX_PASSWORD_LEN = 128
MAX_NICKNAME_LEN = 40
_LOCK = threading.RLock()


def _ensure_file():
    os.makedirs(os.path.dirname(USER_FILE), exist_ok=True)
    if not os.path.exists(USER_FILE):
        _save_users({})


def _load_users() -> dict:
    _ensure_file()
    try:
        with open(USER_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        logger.error("[用户] users.json 解析失败，请检查文件完整性")
        return {}
    except OSError as e:
        logger.warning(f"[用户] 读取 users.json 失败: {e}")
        return {}


def _save_users(users: dict):
    os.makedirs(os.path.dirname(USER_FILE), exist_ok=True)
    tmp_path = f"{USER_FILE}.{uuid.uuid4().hex}.tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(users, f, ensure_ascii=False, indent=2)
        try:
            os.chmod(tmp_path, 0o600)
        except OSError:
            pass
        os.replace(tmp_path, USER_FILE)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


PBKDF2_ITERATIONS = 600_000
LEGACY_PBKDF2_ITERATIONS = 100_000


def _hash_password(password: str, salt: str = "", iterations: int = PBKDF2_ITERATIONS) -> str:
    """PBKDF2-HMAC-SHA256 密码哈希（默认 60 万次迭代 + 盐值）。

    兼容旧版无盐 SHA256 与 10 万次迭代：salt 为空时返回旧格式，验证时自动识别并升级。
    """
    if not salt:
        return hashlib.sha256(password.encode("utf-8")).hexdigest()
    dk = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), max(1, int(iterations))
    )
    return dk.hex()


def _generate_salt() -> str:
    import secrets
    return secrets.token_hex(16)


def clean_username(username: str) -> str:
    return (username or "").strip()


def is_valid_username(username: str) -> bool:
    return bool(USERNAME_RE.match(username))


def is_valid_password(password: str) -> bool:
    return bool(password) and 8 <= len(password) <= MAX_PASSWORD_LEN


def register_user(username: str, password: str, nickname: str = "") -> bool:
    """注册新用户。成功返回 True，用户名已存在或格式不合法返回 False。"""
    username = clean_username(username)
    if not is_valid_username(username) or not is_valid_password(password):
        return False
    with _LOCK:
        users = _load_users()
        if username in users:
            return False
        salt = _generate_salt()
        clean_nick = "".join(ch for ch in (nickname or "").strip() if ch.isprintable())[:MAX_NICKNAME_LEN]
        users[username] = {
            "password_hash": _hash_password(password, salt),
            "password_salt": salt,
            "hash_version": 2,
            "hash_iterations": PBKDF2_ITERATIONS,
            "nickname": clean_nick or username,
            "created_at": time.time(),
        }
        _save_users(users)
    return True


def verify_user(username: str, password: str) -> bool:
    """验证用户名密码，支持新旧哈希格式并自动升级（常量时间比对）。"""
    username = clean_username(username)
    if not username or not password or len(password) > MAX_PASSWORD_LEN:
        return False
    with _LOCK:
        users = _load_users()
        user = users.get(username)
        if not user:
            return False
        stored_hash = user.get("password_hash", "")
        salt = user.get("password_salt", "")
        version = user.get("hash_version", 1)

        if version == 2 and salt:
            try:
                iterations = int(user.get("hash_iterations") or LEGACY_PBKDF2_ITERATIONS)
            except (TypeError, ValueError):
                iterations = LEGACY_PBKDF2_ITERATIONS
            if not hmac.compare_digest(stored_hash, _hash_password(password, salt, iterations)):
                return False
            if iterations < PBKDF2_ITERATIONS:
                new_salt = _generate_salt()
                user["password_hash"] = _hash_password(password, new_salt)
                user["password_salt"] = new_salt
                user["hash_iterations"] = PBKDF2_ITERATIONS
                _save_users(users)
                logger.info(f"[安全] 用户 {username} 的密码哈希迭代次数已自动升级到 {PBKDF2_ITERATIONS}")
            return True

        if hmac.compare_digest(stored_hash, _hash_password(password)):
            new_salt = _generate_salt()
            user["password_hash"] = _hash_password(password, new_salt)
            user["password_salt"] = new_salt
            user["hash_version"] = 2
            user["hash_iterations"] = PBKDF2_ITERATIONS
            _save_users(users)
            logger.info(f"[安全] 用户 {username} 的密码哈希已自动升级为 PBKDF2")
            return True
        return False


def get_nickname(username: str) -> str:
    username = clean_username(username)
    with _LOCK:
        user = _load_users().get(username)
        if user:
            return user.get("nickname", username)
    return username


def update_nickname(username: str, nickname: str) -> bool:
    username = clean_username(username)
    nickname = "".join(ch for ch in (nickname or "").strip() if ch.isprintable())[:MAX_NICKNAME_LEN]
    if not username or not nickname:
        return False
    with _LOCK:
        users = _load_users()
        user = users.get(username)
        if not user:
            return False
        user["nickname"] = nickname
        _save_users(users)
    return True


def user_exists(username: str) -> bool:
    with _LOCK:
        return clean_username(username) in _load_users()


def get_all_users() -> dict:
    with _LOCK:
        return _load_users()
