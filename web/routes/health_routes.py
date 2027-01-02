"""可观测性路由：/api/health（轻量探活）+ /api/metrics（运行指标）。

- GET /api/health：不触碰任何外部依赖，供宝塔/监控探活。
- GET /api/metrics：限流器统计 + 并发利用率 + 活跃/排队任务分布，
  用于排查"后端重启频繁""任务卡住""上游限流"等运维问题。
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Request

from web import app_state

logger = logging.getLogger(__name__)

router = APIRouter()


# 说明：GET /api/health 统一在 server.py 注册（含版本与时间戳），此处不再重复注册。


@router.get("/api/metrics")
async def metrics(request: Request):
    from web.security import require_local_or_admin
    require_local_or_admin(request)
    """运行指标：限流器统计 + 并发利用率 + 活跃/排队任务分布。"""
    limiter_stats: dict = {}
    video_limiter_stats: dict = {}
    try:
        from core.api.rate_limiter import get_rate_limiter, get_video_submit_limiter
        limiter_stats = get_rate_limiter().stats
        video_limiter_stats = get_video_submit_limiter().stats
    except Exception as e:  # 限流模块不可用时降级，不影响主流程
        logger.warning(f"[Metrics] limiter stats unavailable: {e}")

    sem = app_state.get_semaphore()
    try:
        usage_pct = sem.utilization
    except Exception:
        usage_pct = 0.0

    observability: dict = {}
    try:
        from core.observability import collect_observability_snapshot
        observability = collect_observability_snapshot()
    except Exception as e:
        logger.warning(f"[Metrics] observability snapshot unavailable: {e}")

    return {
        "ok": True,
        "rate_limiter": limiter_stats,
        "video_limiter": video_limiter_stats,
        "concurrency": {
            "usage_pct": usage_pct,
            "max_weight": getattr(sem, "max_weight", None),
        },
        "tasks": {
            "active": len(app_state.active_pipelines),
            "queued": len(app_state._queued_tasks),
            "active_ids": sorted(app_state.active_pipelines.keys()),
        },
        **observability,
    }
