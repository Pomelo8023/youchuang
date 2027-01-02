"""P1 回归：模型能力预设、成本估算/预算、调用记账与可观测性指标。"""
import json
import os
import time

import pytest
from fastapi import HTTPException

from core.model_capabilities import get_video_capabilities, clamp_duration
from core.cost import estimate_video_cost, estimate_task_cost, price_per_second
from models.task import SimpleVideoTask, TaskType


def test_external_model_capability_presets():
    seed = get_video_capabilities("doubao-seedance-2.0-mini")
    assert 15 in seed["durations"]
    assert seed["supports"]["max_reference_images"] >= 9
    assert clamp_duration("doubao-seedance-2.0-mini", 15) == 15

    happy = get_video_capabilities("happywan")
    assert 45 in happy["durations"]
    assert clamp_duration("happywan", 45) == 45

    generic = get_video_capabilities("some-new-model")
    assert generic["durations"] == [5, 10]
    assert generic["known_preset"] is False


def test_cost_pricing_and_env_override(monkeypatch):
    monkeypatch.delenv("YOUCHUANG_MODEL_PRICES", raising=False)
    assert price_per_second("agnes-video-2.5-flash") == 0.0
    assert price_per_second("happywan") == pytest.approx(0.41)
    assert price_per_second("unknown-model-xyz") is None
    assert estimate_video_cost("happywan", 10) == pytest.approx(4.1)
    assert estimate_video_cost("unknown-model-xyz", 10) is None

    monkeypatch.setenv("YOUCHUANG_MODEL_PRICES", '{"happywan": 1.5, "image": 0.25}')
    assert price_per_second("happywan") == pytest.approx(1.5)
    assert estimate_video_cost("happywan", 10) == pytest.approx(15.0)


def test_estimate_task_cost_for_simple_and_image():
    st = SimpleVideoTask(prompt="x", video_model="happywan", duration=10)
    assert estimate_task_cost(st) == pytest.approx(4.1)
    from models.task import SimpleImageTask
    img = SimpleImageTask(prompt="cat")
    assert estimate_task_cost(img) == pytest.approx(0.1)


def test_task_budget_limits(monkeypatch, tmp_path):
    from web import security
    from core import usage

    monkeypatch.setattr(usage, "USAGE_FILE", str(tmp_path / "usage.json"))
    monkeypatch.setenv("YOUCHUANG_MODEL_PRICES", '{"happywan": 0.01}')
    monkeypatch.delenv("YOUCHUANG_DAILY_BUDGET_CNY", raising=False)
    monkeypatch.setenv("YOUCHUANG_TASK_BUDGET_CNY", "0.01")
    scope = {
        "type": "http", "http_version": "1.1", "method": "POST", "scheme": "http",
        "path": "/", "raw_path": b"/", "query_string": b"", "headers": [],
        "client": ("127.0.0.1", 1), "server": ("t", 80),
    }
    from fastapi import Request
    req = Request(scope)
    st = SimpleVideoTask(prompt="x", video_model="happywan", duration=5)
    with pytest.raises(HTTPException) as e:
        security.enforce_task_budget(req, st)
    assert e.value.status_code == 402

    monkeypatch.setenv("YOUCHUANG_TASK_BUDGET_CNY", "1")
    monkeypatch.setenv("YOUCHUANG_DAILY_BUDGET_CNY", "0.04")
    st2 = SimpleVideoTask(prompt="x", video_model="happywan", duration=5)  # 0.05 > 0.04
    with pytest.raises(HTTPException) as e2:
        security.enforce_task_budget(req, st2)
    assert e2.value.status_code == 402

    monkeypatch.setenv("YOUCHUANG_DAILY_BUDGET_CNY", "0.10")
    st3 = SimpleVideoTask(prompt="x", video_model="happywan", duration=5)  # 0.05 允许
    security.enforce_task_budget(req, st3)
    assert st3.estimated_cost == pytest.approx(0.05)


def test_cost_events_summary(monkeypatch, tmp_path):
    from core import cost

    monkeypatch.setattr(cost, "COST_EVENTS_FILE", str(tmp_path / "cost.jsonl"))
    cost.log_cost_event("t1", "video", "happywan", 5, 2.05, 1, "failed", "HTTP 500")
    cost.log_cost_event("t1", "video", "happywan", 5, 2.05, 2, "submitted")
    cost.log_cost_event("t2", "image", "img-model", 1, 0.1, 1, "submitted")
    summary = cost.summarize_cost_events(days=7)
    assert summary["events"] == 3
    assert summary["retries"] == 1
    assert summary["failures"] == 1
    assert summary["by_model"]["happywan"]["events"] == 2
    assert summary["estimated_total_cny"] == pytest.approx(4.2)


def test_observability_collects_task_stats(tmp_path, monkeypatch):
    from core import observability

    wd = tmp_path / "wd"
    (wd / "t1").mkdir(parents=True)
    (wd / "uploads").mkdir()
    (wd / "uploads" / "a.png").write_bytes(b"123456")
    now = time.time()
    (wd / "t1" / "task_state.json").write_text(json.dumps({
        "task_id": "t1", "task_type": "simple", "status": "completed",
        "video_model": "happywan", "created_at": now - 60, "finished_at": now,
    }), encoding="utf-8")
    (wd / "t2").mkdir(parents=True)
    (wd / "t2" / "task_state.json").write_text(json.dumps({
        "task_id": "t2", "task_type": "image", "status": "failed",
        "current_message": "上游超时", "created_at": now - 10,
    }), encoding="utf-8")
    monkeypatch.setattr(observability, "get_working_dir", lambda: str(wd))
    m = observability.collect_task_metrics()
    assert m["total"] == 2
    assert m["by_status"] == {"completed": 1, "failed": 1}
    assert m["by_type"]["simple"] == 1 and m["by_type"]["image"] == 1
    assert m["avg_completed_seconds"] == pytest.approx(60.0, abs=1.0)
    assert m["top_failures"][0]["reason"] == "上游超时"
    assert m["uploads_files"] == 1 and m["uploads_bytes"] == 6


def test_task_manager_records_created_and_finished_at(tmp_path, monkeypatch):
    from core import task_manager
    from core.task_manager import TaskManager
    from models.task import SimpleImageTask, StepStatus

    monkeypatch.setattr(task_manager, "get_working_dir", lambda: str(tmp_path))
    tm = TaskManager("t1", dir_name="dir_t1")
    st = tm.create(SimpleImageTask(task_id="t1", prompt="cat"))
    assert st.created_at > 0
    tm.update_state(status=StepStatus.COMPLETED)
    tm2 = TaskManager("t1", dir_name="dir_t1")
    loaded = tm2.load()
    assert loaded.finished_at >= loaded.created_at
