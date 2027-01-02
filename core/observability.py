"""core/observability.py — 本地任务/磁盘/成本聚合指标（供 /api/metrics 使用）。"""
from __future__ import annotations

import json
import os
import time
from collections import Counter

from core.config import get_working_dir
from core.cost import summarize_cost_events


def _dir_size(path: str) -> tuple[int, int]:
    total = 0
    files = 0
    try:
        for root, _dirs, names in os.walk(path):
            for n in names:
                fp = os.path.join(root, n)
                try:
                    st = os.stat(fp)
                except OSError:
                    continue
                total += st.st_size
                files += 1
    except OSError:
        pass
    return total, files


def collect_task_metrics(max_tasks: int = 1000) -> dict:
    """扫描工作区 task_state.json，聚合状态、模型、失败原因与耗时。"""
    wd = get_working_dir()
    status_counts: Counter = Counter()
    type_counts: Counter = Counter()
    model_counts: Counter = Counter()
    failure_reasons: Counter = Counter()
    durations: list[float] = []
    total_tasks = 0
    pending_ages: list[float] = []
    tasks_dir_bytes = 0
    if not os.path.isdir(wd):
        return {
            "total": 0, "by_status": {}, "by_type": {}, "by_model": {},
            "top_failures": [], "avg_completed_seconds": None,
            "max_pending_age_hours": 0, "disk_bytes": 0,
        }
    try:
        entries = list(os.scandir(wd))
    except OSError:
        entries = []
    task_dirs = []
    for e in entries:
        if not e.is_dir(follow_symlinks=False) or e.name == "uploads":
            continue
        state_path = os.path.join(e.path, "task_state.json")
        if os.path.isfile(state_path):
            try:
                task_dirs.append((os.path.getmtime(state_path), e.path, state_path))
            except OSError:
                continue
    task_dirs.sort(reverse=True)
    now = time.time()
    for mtime, dir_path, state_path in task_dirs[:max(1, int(max_tasks))]:
        try:
            with open(state_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue
        total_tasks += 1
        status = str(data.get("status") or "unknown")
        ttype = str(data.get("task_type") or "unknown")
        model = str(data.get("video_model") or ("image" if ttype == "image" else "agnes-default"))
        status_counts[status] += 1
        type_counts[ttype] += 1
        model_counts[model] += 1
        if status == "failed":
            reason = str(data.get("current_message") or data.get("error") or "未知错误").strip()
            failure_reasons[reason[:80] or "未知错误"] += 1
        if status == "pending":
            pending_ages.append(max(0.0, now - mtime))
        created = float(data.get("created_at") or 0)
        finished = float(data.get("finished_at") or 0)
        if created > 0 and finished > created:
            durations.append(finished - created)
        try:
            tasks_dir_bytes += _dir_size(dir_path)[0]
        except Exception:
            pass
    uploads_dir = os.path.join(wd, "uploads")
    uploads_bytes, uploads_files = _dir_size(uploads_dir) if os.path.isdir(uploads_dir) else (0, 0)
    return {
        "total": total_tasks,
        "by_status": dict(status_counts),
        "by_type": dict(type_counts),
        "by_model": dict(model_counts),
        "top_failures": [{"reason": r, "count": c} for r, c in failure_reasons.most_common(10)],
        "avg_completed_seconds": round(sum(durations) / len(durations), 1) if durations else None,
        "max_pending_age_hours": round(max(pending_ages) / 3600, 1) if pending_ages else 0,
        "disk_bytes": tasks_dir_bytes,
        "uploads_bytes": uploads_bytes,
        "uploads_files": uploads_files,
    }


def collect_observability_snapshot() -> dict:
    tasks = collect_task_metrics()
    try:
        costs_7d = summarize_cost_events(days=7)
        costs_30d = summarize_cost_events(days=30)
    except Exception:
        costs_7d = costs_30d = {}
    return {
        "tasks_snapshot": tasks,
        "storage": {
            "tasks_bytes": tasks.get("disk_bytes", 0),
            "uploads_bytes": tasks.get("uploads_bytes", 0),
            "uploads_files": tasks.get("uploads_files", 0),
        },
        "costs_7d": costs_7d,
        "costs_30d": costs_30d,
    }
