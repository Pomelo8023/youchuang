"""core/usage.py — 用户每日额度管理（线程安全 + 原子落盘）"""
import json
import logging
import os
import threading
import uuid
from datetime import date

from core.config import CONFIG_DIR

logger = logging.getLogger(__name__)

USAGE_FILE = os.path.join(CONFIG_DIR, "usage.json")

DAILY_LIMIT = 7
_LOCK = threading.RLock()


def _norm_device_id(device_id: str) -> str:
    return str(device_id or "").strip()[:128]


def _ensure_file():
    os.makedirs(os.path.dirname(USAGE_FILE), exist_ok=True)
    if not os.path.exists(USAGE_FILE):
        _save_usage({})


def _load_usage() -> dict:
    _ensure_file()
    try:
        with open(USAGE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        logger.error("[Usage] usage.json 损坏，保留文件并临时返回空计数（不覆盖原文件）")
        return {}
    except OSError as e:
        logger.warning(f"[Usage] 读取 usage.json 失败: {e}")
        return {}


def _save_usage(data: dict):
    os.makedirs(os.path.dirname(USAGE_FILE), exist_ok=True)
    tmp_path = f"{USAGE_FILE}.{uuid.uuid4().hex}.tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, USAGE_FILE)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _today_entry(entry: dict, today: str) -> dict:
    if entry.get("date") != today:
        return {"date": today, "count": 0, "unlimited": bool(entry.get("unlimited", False)), "spent": 0.0}
    entry.setdefault("spent", 0.0)
    return entry


def get_usage(device_id: str) -> dict:
    """获取设备使用情况，跨天自动重置。"""
    device_id = _norm_device_id(device_id)
    if not device_id:
        return {"count": 0, "remaining": DAILY_LIMIT, "unlimited": False}
    with _LOCK:
        data = _load_usage()
        today = date.today().isoformat()
        raw_entry = data.get(device_id, {})
        entry = _today_entry(raw_entry, today)
        if entry != raw_entry:
            data[device_id] = entry
            _save_usage(data)
        return {
            "count": entry.get("count", 0),
            "remaining": max(0, DAILY_LIMIT - entry.get("count", 0)),
            "unlimited": bool(entry.get("unlimited", False)),
        }


def increment_usage(device_id: str) -> dict:
    """增加使用计数。"""
    device_id = _norm_device_id(device_id)
    if not device_id:
        return {"count": 0, "remaining": DAILY_LIMIT, "unlimited": False}
    with _LOCK:
        data = _load_usage()
        entry = _today_entry(data.get(device_id, {}), date.today().isoformat())
        entry["count"] = entry.get("count", 0) + 1
        data[device_id] = entry
        _save_usage(data)
        return {
            "count": entry["count"],
            "remaining": max(0, DAILY_LIMIT - entry["count"]),
            "unlimited": bool(entry.get("unlimited", False)),
        }


def unlock_usage(device_id: str):
    """解锁设备（服务端确认已添加个人 Key 后调用）。"""
    device_id = _norm_device_id(device_id)
    if not device_id:
        return
    with _LOCK:
        data = _load_usage()
        entry = data.get(device_id, {})
        entry["date"] = date.today().isoformat()
        entry["unlimited"] = True
        data[device_id] = entry
        _save_usage(data)


def is_allowed(device_id: str) -> bool:
    """检查设备是否可创建任务。"""
    usage = get_usage(device_id)
    return usage["unlimited"] or usage["remaining"] > 0


def consume_usage(device_id: str) -> dict:
    """原子检查并扣减一次额度（供服务端任务创建端点调用，避免并发超用）。

    unlimited 设备只计数不限制；非 unlimited 设备扣减成功后返回最新 remaining。
    """
    device_id = _norm_device_id(device_id)
    if not device_id:
        return {"allowed": True, "count": 0, "remaining": DAILY_LIMIT, "unlimited": False}
    with _LOCK:
        data = _load_usage()
        entry = dict(_today_entry(data.get(device_id, {}), date.today().isoformat()))
        unlimited = bool(entry.get("unlimited", False))
        count = int(entry.get("count", 0) or 0)
        if not unlimited and count >= DAILY_LIMIT:
            return {"allowed": False, "count": count, "remaining": 0, "unlimited": False}
        entry["count"] = count + 1
        data[device_id] = entry
        _save_usage(data)
        return {
            "allowed": True,
            "count": entry["count"],
            "remaining": max(0, DAILY_LIMIT - entry["count"]),
            "unlimited": unlimited,
        }


# 已完成 Key 验证的设备集合（内存态，防止别的设备冒用“服务器池里已有 Key”直接解锁额度）
_VERIFIED_KEY_DEVICES: set[str] = set()


def mark_key_verified(device_id: str) -> None:
    device_id = _norm_device_id(device_id)
    if not device_id:
        return
    with _LOCK:
        if len(_VERIFIED_KEY_DEVICES) >= 20000:
            _VERIFIED_KEY_DEVICES.clear()
        _VERIFIED_KEY_DEVICES.add(device_id)


def has_verified_key(device_id: str) -> bool:
    device_id = _norm_device_id(device_id)
    if not device_id:
        return False
    with _LOCK:
        return device_id in _VERIFIED_KEY_DEVICES


def add_daily_spend(device_id: str, amount: float, daily_limit: float = 0.0) -> dict:
    """原子累加当日估算花费；daily_limit<=0 表示不限额。超限时不扣减并返回 allowed=False。"""
    device_id = _norm_device_id(device_id) or "local"
    try:
        amt = max(0.0, float(amount or 0))
    except (TypeError, ValueError):
        amt = 0.0
    with _LOCK:
        data = _load_usage()
        entry = dict(_today_entry(data.get(device_id, {}), date.today().isoformat()))
        spent = float(entry.get("spent", 0.0) or 0.0)
        limit = max(0.0, float(daily_limit or 0))
        if limit > 0 and spent + amt > limit + 1e-9:
            entry["spent"] = round(spent, 4)
            data[device_id] = entry
            _save_usage(data)
            return {"allowed": False, "spent": round(spent, 4), "limit": limit}
        entry["spent"] = round(spent + amt, 4)
        data[device_id] = entry
        _save_usage(data)
        return {"allowed": True, "spent": entry["spent"], "limit": limit}
