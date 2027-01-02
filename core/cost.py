"""core/cost.py — 生成成本参考估算、上游调用记账与预算辅助。

价格是「参考价」，不是供应商账单：默认值来自公开市场区间，可通过环境变量
``YOUCHUANG_MODEL_PRICES`` 覆盖（JSON：{"模型名": 元/秒, "image": 元/张}）。
未知模型返回 None（页面显示未配置参考价，不参与预算拦截）。
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from datetime import datetime, timedelta

from core.config import CONFIG_DIR

logger = logging.getLogger(__name__)

COST_EVENTS_FILE = os.path.join(CONFIG_DIR, "cost_events.jsonl")
_COST_LOCK = threading.RLock()

# 参考价（人民币）：agnes 官方免费通道为 0；外部模型为公开市场大致区间，可按实际网关改。
DEFAULT_VIDEO_PRICES_PER_SECOND = {
    "agnes-video-2.5-flash": 0.0,
    "agnes-video-v2.0": 0.0,
    "doubao-seedance-2.0-mini": 0.41,
    "happywan": 0.41,
    "wan3.0-video": 0.50,
    "jimeng-video-3.0": 0.50,
    "minimax-h3": 0.50,
}
DEFAULT_IMAGE_PRICES = {
    "image": 0.10,
}


def _load_custom_prices() -> dict:
    raw = (os.environ.get("YOUCHUANG_MODEL_PRICES") or "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except Exception as e:
        logger.warning(f"[Cost] YOUCHUANG_MODEL_PRICES 不是合法 JSON，已忽略: {e}")
        return {}


def price_per_second(model: str | None) -> float | None:
    m = (model or "").strip() or "agnes-video-2.5-flash"
    custom = _load_custom_prices()
    if m in custom:
        try:
            return max(0.0, float(custom[m]))
        except (TypeError, ValueError):
            pass
    if m in DEFAULT_VIDEO_PRICES_PER_SECOND:
        return float(DEFAULT_VIDEO_PRICES_PER_SECOND[m])
    return None


def price_per_image(model: str | None = None) -> float | None:
    custom = _load_custom_prices()
    key = (model or "image").strip() or "image"
    if key in custom:
        try:
            return max(0.0, float(custom[key]))
        except (TypeError, ValueError):
            pass
    if "image" in custom:
        try:
            return max(0.0, float(custom["image"]))
        except (TypeError, ValueError):
            pass
    return float(DEFAULT_IMAGE_PRICES["image"])


def estimate_video_cost(model: str | None, duration_seconds: float | int,
                        scenes: int = 1) -> float | None:
    price = price_per_second(model)
    if price is None:
        return None
    try:
        sec = max(0.0, float(duration_seconds or 0))
    except (TypeError, ValueError):
        sec = 0.0
    return round(price * sec * max(1, int(scenes or 1)), 4)


def estimate_task_cost(state) -> float | None:
    """按任务状态估算参考成本（元）。图片任务按张估算；视频按总秒数估算。"""
    task_type = getattr(state, "task_type", None)
    task_type_val = getattr(task_type, "value", str(task_type or ""))
    try:
        if task_type_val == "image":
            return price_per_image(getattr(state, "image_model", None))
        model = getattr(state, "video_model", "") or ""
        scenes = getattr(state, "scenes", None) or []
        if scenes:
            total = 0.0
            for s in scenes:
                try:
                    total += float(getattr(s, "duration", 5) or 5)
                except (TypeError, ValueError):
                    total += 5.0
            return estimate_video_cost(model, total)
        if task_type_val == "creative":
            durations = getattr(state, "scene_durations", None) or []
            if durations:
                total = sum(float(x) for x in durations)
                return estimate_video_cost(model, total)
            count = int(getattr(state, "scene_count", 3) or 3)
            dur = float(getattr(state, "video_duration", 5) or 5)
            return estimate_video_cost(model, dur * max(1, count))
        if task_type_val == "manuscript":
            paragraphs = getattr(state, "paragraphs", None) or []
            dur = float(getattr(state, "video_duration", 10) or 10)
            count = max(1, len(paragraphs))
            return estimate_video_cost(model, dur, count)
        if task_type_val == "poetry":
            durations = getattr(state, "scene_durations", None) or []
            total = sum(float(x) for x in durations) if durations else float(getattr(state, "video_duration", 30) or 30)
            return estimate_video_cost(model, total)
        if task_type_val == "anchor":
            paragraphs = getattr(state, "paragraphs", None) or []
            count = max(1, len(paragraphs))
            return estimate_video_cost(model, 5, count)
        dur = float(getattr(state, "duration", 5) or 5)
        return estimate_video_cost(model, dur)
    except Exception as e:
        logger.debug(f"[Cost] estimate_task_cost failed: {e}")
        return None


def task_budget_limit() -> float:
    try:
        return max(0.0, float((os.environ.get("YOUCHUANG_TASK_BUDGET_CNY") or "0").strip() or 0))
    except (TypeError, ValueError):
        return 0.0


def daily_budget_limit() -> float:
    try:
        return max(0.0, float((os.environ.get("YOUCHUANG_DAILY_BUDGET_CNY") or "0").strip() or 0))
    except (TypeError, ValueError):
        return 0.0


def log_cost_event(task_id: str, kind: str, model: str, duration: float = 0,
                   estimated_cost: float | None = None, attempt: int = 1,
                   status: str = "submitted", error: str = "") -> None:
    """追加一条上游调用记录（JSONL），用于统计重试次数与失败成本。"""
    event = {
        "ts": time.time(),
        "task_id": task_id or "",
        "kind": kind,
        "model": model or "",
        "duration": duration or 0,
        "attempt": int(attempt or 1),
        "status": status,
        "estimated_cost": estimated_cost,
        "error": (error or "")[:200],
    }
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with _COST_LOCK:
            with open(COST_EVENTS_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
            try:
                os.chmod(COST_EVENTS_FILE, 0o600)
            except OSError:
                pass
    except Exception as e:
        logger.debug(f"[Cost] log_cost_event failed: {e}")


def summarize_cost_events(days: int = 30) -> dict:
    """汇总最近 N 天的调用记账：事件数、重试、失败、估算总花费与按模型明细。"""
    since = datetime.now() - timedelta(days=max(1, int(days)))
    cutoff = since.timestamp()
    total = 0
    retries = 0
    failures = 0
    estimated_total = 0.0
    by_model: dict[str, dict] = {}
    if not os.path.isfile(COST_EVENTS_FILE):
        return {"days": days, "events": 0, "retries": 0, "failures": 0,
                "estimated_total_cny": 0.0, "by_model": {}}
    try:
        with open(COST_EVENTS_FILE, "r", encoding="utf-8") as f:
            lines = f.readlines()[-5000:]
    except OSError:
        lines = []
    for line in lines:
        try:
            ev = json.loads(line)
        except Exception:
            continue
        if float(ev.get("ts") or 0) < cutoff:
            continue
        total += 1
        if int(ev.get("attempt") or 1) > 1:
            retries += 1
        if ev.get("status") in ("failed", "error"):
            failures += 1
        cost = ev.get("estimated_cost")
        model = str(ev.get("model") or "unknown")
        bucket = by_model.setdefault(model, {"events": 0, "failures": 0, "estimated_cny": 0.0})
        bucket["events"] += 1
        if ev.get("status") in ("failed", "error"):
            bucket["failures"] += 1
        if isinstance(cost, (int, float)):
            estimated_total += float(cost)
            bucket["estimated_cny"] += float(cost)
    for bucket in by_model.values():
        bucket["estimated_cny"] = round(bucket["estimated_cny"], 4)
    return {
        "days": days,
        "events": total,
        "retries": retries,
        "failures": failures,
        "estimated_total_cny": round(estimated_total, 4),
        "by_model": by_model,
    }
