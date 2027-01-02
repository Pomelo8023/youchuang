"""P2 分镜版本/局部编辑/回滚回归测试。"""
import contextlib
import os

from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.scene_versions import list_versions, snapshot_scene
from models.task import CreativeVideoTask, SceneTask, StepStatus
from web.routes import task_routes


def _make_state(tmp_path):
    scene_dir = tmp_path / "scene_0"
    scene_dir.mkdir()
    (scene_dir / "video.mp4").write_bytes(b"old-video")
    (scene_dir / "thumb.jpg").write_bytes(b"old-thumb")
    scene = SceneTask(
        index=0, scene_prompt="原始画面", dialogue="旧对白", narration_text="旧旁白",
        video_status=StepStatus.COMPLETED, video_file=str(scene_dir / "video.mp4"),
        status=StepStatus.COMPLETED,
    )
    state = CreativeVideoTask(
        task_id="t_scene", scene_prompts=["原始画面"], scene_dialogues=["旧对白"],
        scenes=[scene], status=StepStatus.COMPLETED,
        step_video_generation=StepStatus.COMPLETED,
        step_audio=StepStatus.COMPLETED, step_subtitle=StepStatus.COMPLETED,
        step_concatenation=StepStatus.COMPLETED,
    )
    (tmp_path / "combined_narration.mp3").write_bytes(b"audio")
    return state


class _StubTM:
    def __init__(self, task_id, dir_name=None):
        self.task_dir = str(_CURRENT_TMP)
        self.state = _STATE

    def load(self):
        return self.state

    def update_state(self, **kwargs):
        for k, v in kwargs.items():
            if hasattr(self.state, k):
                setattr(self.state, k, v)


_STATE = None
_CURRENT_TMP = None


def _client(monkeypatch, tmp_path):
    global _STATE, _CURRENT_TMP
    _CURRENT_TMP = tmp_path
    _STATE = _make_state(tmp_path)
    monkeypatch.setattr(task_routes, "TaskManager", _StubTM)
    monkeypatch.setattr(task_routes.helpers, "find_dir_name", lambda tid: "d")
    monkeypatch.setattr(task_routes, "ensure_task_access", lambda state, request: None)
    monkeypatch.setattr(task_routes, "resume_task", lambda task_id, request: _async_ok(task_id))
    monkeypatch.setattr(task_routes.app_state, "active_pipelines", {})

    @contextlib.asynccontextmanager
    async def _lock(_tid):
        yield
    monkeypatch.setattr(task_routes.app_state, "get_pipeline_lock", _lock)
    app = FastAPI()
    app.include_router(task_routes.router)
    return TestClient(app)


async def _async_ok(task_id):
    return {"ok": True, "task_id": task_id}


def test_snapshot_and_prune(tmp_path):
    state = _make_state(tmp_path)
    ids = []
    for i in range(12):
        m = snapshot_scene(str(tmp_path), state, 0, reason="manual")
        ids.append(m["version_id"])
    versions = list_versions(str(tmp_path), 0)
    assert len(versions) == 10
    assert versions[0]["version_id"] == ids[-1]
    assert versions[0]["has_video"] is True


def test_edit_prompt_preserves_version_and_invalidates_video(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    r = client.patch("/api/tasks/t_scene/scenes/0", json={"prompt": "新画面", "regenerate": False})
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True and data["changed"] is True
    assert data["version_created"]
    assert not (tmp_path / "scene_0" / "video.mp4").exists()
    assert _STATE.scenes[0].scene_prompt == "新画面"
    assert _STATE.scene_prompts[0] == "新画面"
    assert _STATE.step_video_generation == StepStatus.PENDING
    assert _STATE.step_concatenation == StepStatus.PENDING
    # 仅改画面：音频不应被重置
    assert _STATE.step_audio == StepStatus.COMPLETED
    assert (tmp_path / "combined_narration.mp3").exists()

    v = client.get("/api/tasks/t_scene/scenes/0/versions").json()
    assert len(v["versions"]) == 1
    assert v["versions"][0]["prompt"] == "原始画面"
    assert v["versions"][0]["has_video"] is True


def test_edit_dialogue_resets_audio_only(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    r = client.patch("/api/tasks/t_scene/scenes/0", json={"dialogue": "新对白", "regenerate": False})
    assert r.status_code == 200
    assert _STATE.scenes[0].dialogue == "新对白"
    assert _STATE.step_audio == StepStatus.PENDING
    assert _STATE.step_subtitle == StepStatus.PENDING
    assert _STATE.step_video_generation == StepStatus.COMPLETED
    assert not (tmp_path / "combined_narration.mp3").exists()
    assert (tmp_path / "scene_0" / "video.mp4").exists()


def test_edit_validation_and_noop(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    r = client.patch("/api/tasks/t_scene/scenes/0", json={"prompt": "原始画面"})
    assert r.json()["changed"] is False
    r = client.patch("/api/tasks/t_scene/scenes/0", json={"dialogue": "x" * 2001})
    assert r.status_code == 422
    r = client.patch("/api/tasks/t_scene/scenes/5", json={"prompt": "x"})
    assert r.status_code == 422


def test_restore_brings_back_video_and_prompt(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    first = client.patch("/api/tasks/t_scene/scenes/0", json={"prompt": "新画面"}).json()
    vid = first["version_created"]
    r = client.post(f"/api/tasks/t_scene/scenes/0/versions/{vid}/restore", json={"rerun": False})
    assert r.status_code == 200 and r.json()["ok"] is True
    assert _STATE.scenes[0].scene_prompt == "原始画面"
    assert _STATE.scene_prompts[0] == "原始画面"
    assert _STATE.scenes[0].video_status == StepStatus.COMPLETED
    assert (tmp_path / "scene_0" / "video.mp4").read_bytes() == b"old-video"
    # 回滚前当前状态也已备份
    versions = list_versions(str(tmp_path), 0)
    assert len(versions) == 2
    assert any(v["reason"] == "before-restore" for v in versions)

def test_restore_does_not_corrupt_snapshot_and_twice_works(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    first = client.patch("/api/tasks/t_scene/scenes/0", json={"prompt": "新画面"}).json()
    vid = first["version_created"]
    for _ in range(2):
        r = client.post(f"/api/tasks/t_scene/scenes/0/versions/{vid}/restore", json={"rerun": False})
        assert r.status_code == 200
        assert (tmp_path / "scene_0" / "video.mp4").read_bytes() == b"old-video"
    # 快照源文件不应被恢复操作污染
    snap = next((tmp_path / "scene_versions" / "scene_0").glob(f"{vid}_video.mp4"))
    assert snap.read_bytes() == b"old-video"


def test_edit_dialogue_pads_short_scene_lists(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    _STATE.scene_prompts = []
    _STATE.scene_dialogues = []
    r = client.patch("/api/tasks/t_scene/scenes/0", json={"prompt": "补齐画面", "dialogue": "补齐对白"})
    assert r.status_code == 200 and r.json()["ok"] is True
    assert _STATE.scene_prompts == ["补齐画面"]
    assert _STATE.scene_dialogues == ["补齐对白"]
