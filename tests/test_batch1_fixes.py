"""第一批修复回归测试。

覆盖：
1. 真实 Bug：产物文件路由缺 request、短剧资产缓存缺 shutil、/api/metrics 调用 property 错误；
2. 同步大模型调用改 asyncio.to_thread（不再占用事件循环线程）；
3. 媒体访问权限：短时签名 mt、归属校验、WS 广播不再携带 task_id。
"""
from __future__ import annotations

import asyncio
import json
import os
import time
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.requests import Request

from web import app_state, deps, security
from web.routes import (
    chat_routes,
    creative_oneclick_routes,
    health_routes,
    image_routes,
    task_routes,
    video_routes,
    ws_routes,
)


def _make_request(query: str = "", headers: dict | None = None, peer: str = "203.0.113.9") -> Request:
    hdrs = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/",
        "raw_path": b"/",
        "query_string": query.encode(),
        "headers": hdrs,
        "client": (peer, 12345),
        "server": ("testserver", 80),
    }
    return Request(scope)


def _client(*routers) -> TestClient:
    app = FastAPI()
    for r in routers:
        app.include_router(r.router)
    return TestClient(app)


# ── 1. 媒体短时签名与归属校验 ───────────────────────────────


class TestMediaToken:
    def test_token_roundtrip_and_tamper(self):
        tok = security.create_media_token("task_abc", ttl=60)
        assert "." in tok
        assert security.verify_media_token("task_abc", tok) is True
        assert security.verify_media_token("task_other", tok) is False
        assert security.verify_media_token("task_abc", tok + "x") is False
        assert security.verify_media_token("task_abc", "bad") is False

    def test_token_expires(self, monkeypatch):
        base = time.time()
        tok = security.create_media_token("task_abc", ttl=60)
        monkeypatch.setattr(security.time, "time", lambda: base + 3600)
        assert security.verify_media_token("task_abc", tok) is False

    def test_with_media_token_appends_query(self):
        url = security.with_media_token("/api/video/t1", "t1")
        assert url.startswith("/api/video/t1?mt=")
        assert security.verify_media_token("t1", url.split("mt=", 1)[1]) is True

    def test_media_access_policy(self, monkeypatch):
        state = SimpleNamespace(user_id="alice", task_id="t1")
        tok = security.create_media_token("t1")

        # 游客不带凭据：401
        monkeypatch.setattr(security, "get_request_username", lambda r: "")
        with pytest.raises(Exception) as e:
            security.ensure_task_media_access(state, _make_request())
        assert getattr(e.value, "status_code", None) == 401

        # 其他登录用户：403
        monkeypatch.setattr(security, "get_request_username", lambda r: "bob")
        with pytest.raises(Exception) as e:
            security.ensure_task_media_access(state, _make_request())
        assert getattr(e.value, "status_code", None) == 403

        # 本人登录态：放行
        monkeypatch.setattr(security, "get_request_username", lambda r: "alice")
        security.ensure_task_media_access(state, _make_request())

        # 匿名但携带有效短时签名（<img>/<video> 场景）：放行
        monkeypatch.setattr(security, "get_request_username", lambda r: "")
        security.ensure_task_media_access(state, _make_request(query="mt=" + tok))

        # 伪造签名：拒绝
        with pytest.raises(Exception):
            security.ensure_task_media_access(state, _make_request(query="mt=1.deadbeef"))

        # 游客任务（user_id 为空）沿用原行为直接放行
        guest = SimpleNamespace(user_id="", task_id="g1")
        security.ensure_task_media_access(guest, _make_request())


# ── 2. 真实 Bug 回归 ────────────────────────────────────────


class _FakeTM:
    """带固定 state 与 task_dir 的 TaskManager 替身。"""

    state = None
    task_dir = ""

    def __init__(self, task_id, dir_name=None):
        self.task_id = task_id

    def load(self):
        return self.state


class TestRealBugs:
    def test_serve_artifact_file_accepts_request_and_checks_owner(self, monkeypatch, tmp_path):
        """缺 request 参数曾导致 NameError 500；现应正常鉴权并返回文件。"""
        f = tmp_path / "hello.txt"
        f.write_text("artifact-ok", encoding="utf-8")
        _FakeTM.state = SimpleNamespace(user_id="alice", task_id="t1")
        _FakeTM.task_dir = str(tmp_path)
        monkeypatch.setattr(video_routes, "TaskManager", _FakeTM)
        monkeypatch.setattr(video_routes.helpers, "find_dir_name", lambda tid: tid)
        monkeypatch.setattr(
            video_routes,
            "resolve_artifact",
            lambda aid, state, task_dir: SimpleNamespace(
                file_relpath="hello.txt", exists=True, category="text"
            ),
        )
        client = _client(video_routes)

        monkeypatch.setattr(security, "get_request_username", lambda r: "")
        r = client.get("/api/tasks/t1/artifacts/a1/file")
        assert r.status_code == 401

        monkeypatch.setattr(security, "get_request_username", lambda r: "alice")
        r = client.get("/api/tasks/t1/artifacts/a1/file")
        assert r.status_code == 200
        assert r.text == "artifact-ok"

    def test_manifest_md_requires_task_access(self, monkeypatch, tmp_path):
        (tmp_path / "MANIFEST.md").write_text("# manifest", encoding="utf-8")
        _FakeTM.state = SimpleNamespace(user_id="alice", task_id="t1")
        _FakeTM.task_dir = str(tmp_path)
        monkeypatch.setattr(video_routes, "TaskManager", _FakeTM)
        monkeypatch.setattr(video_routes.helpers, "find_dir_name", lambda tid: tid)
        client = _client(video_routes)

        monkeypatch.setattr(security, "get_request_username", lambda r: "")
        assert client.get("/api/tasks/t1/manifest.md").status_code == 401
        monkeypatch.setattr(security, "get_request_username", lambda r: "alice")
        r = client.get("/api/tasks/t1/manifest.md")
        assert r.status_code == 200
        assert "# manifest" in r.text

    def test_serve_image_enforces_owner_and_media_token(self, monkeypatch, tmp_path):
        img = tmp_path / "final.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\nfake")
        _FakeTM.state = SimpleNamespace(user_id="alice", task_id="img1", final_video_file=str(img))
        _FakeTM.task_dir = str(tmp_path)
        monkeypatch.setattr(image_routes, "TaskManager", _FakeTM)
        monkeypatch.setattr(image_routes.helpers, "find_dir_name", lambda tid: tid)
        client = _client(image_routes)

        monkeypatch.setattr(security, "get_request_username", lambda r: "")
        assert client.get("/api/image/img1").status_code == 401

        monkeypatch.setattr(security, "get_request_username", lambda r: "bob")
        assert client.get("/api/image/img1").status_code == 403

        monkeypatch.setattr(security, "get_request_username", lambda r: "alice")
        assert client.get("/api/image/img1").status_code == 200

        # 匿名 + 短时签名（<img> 标签场景）可访问
        monkeypatch.setattr(security, "get_request_username", lambda r: "")
        tok = security.create_media_token("img1")
        assert client.get(f"/api/image/img1?mt={tok}").status_code == 200
        assert client.get("/api/image/img1?mt=1.deadbeef").status_code == 401

    def test_serve_video_enforces_owner_and_media_token(self, monkeypatch, tmp_path):
        vid = tmp_path / "final_video.mp4"
        vid.write_bytes(b"fake-mp4")
        _FakeTM.state = SimpleNamespace(user_id="alice", task_id="vid1", final_video_file=str(vid))
        _FakeTM.task_dir = str(tmp_path)
        monkeypatch.setattr(video_routes, "TaskManager", _FakeTM)
        monkeypatch.setattr(video_routes.helpers, "find_dir_name", lambda tid: tid)
        monkeypatch.setattr(video_routes, "get_working_dir", lambda: str(tmp_path.parent))
        monkeypatch.setattr(video_routes, "safe_join", lambda root, name: str(tmp_path))
        client = _client(video_routes)

        monkeypatch.setattr(security, "get_request_username", lambda r: "")
        assert client.get("/api/video/vid1").status_code == 401

        monkeypatch.setattr(security, "get_request_username", lambda r: "bob")
        assert client.get("/api/video/vid1").status_code == 403

        monkeypatch.setattr(security, "get_request_username", lambda r: "alice")
        assert client.get("/api/video/vid1").status_code == 200

        monkeypatch.setattr(security, "get_request_username", lambda r: "")
        tok = security.create_media_token("vid1")
        assert client.get(f"/api/video/vid1?mt={tok}").status_code == 200

        # 无任务状态时无法核验归属，直接 404，不泄露目录内成片
        _FakeTM.state = None
        assert client.get("/api/video/vid1").status_code == 404

    def test_health_metrics_utilization_property(self, monkeypatch):
        """/api/metrics 曾把 @property 当方法调用，异常被吞导致 usage_pct 恒为 0。"""
        class _FakeSem:
            utilization = 0.5
            max_weight = 4

        monkeypatch.setattr(health_routes.app_state, "get_semaphore", lambda: _FakeSem())
        client = _client(health_routes)
        r = client.get("/api/metrics")
        assert r.status_code == 200
        assert r.json()["concurrency"]["usage_pct"] == 0.5

    def test_creative_asset_cache_written_and_reused(self, monkeypatch, tmp_path):
        """shutil 未导入曾导致缓存永远写入失败；现应写入并在第二次请求命中缓存。"""
        calls = []

        class _FakeImgOut:
            def save(self, path):
                with open(path, "wb") as fh:
                    fh.write(b"\x89PNG\r\n\x1a\ncached")

        class _FakeImgAPI:
            def __init__(self, api_key=None):
                pass

            async def generate_single_image(self, **kwargs):
                calls.append(kwargs.get("prompt"))
                return _FakeImgOut()

        import core.api.youchuang_image as img_mod
        import core.config as config_mod
        from web import helpers as web_helpers

        config_dir = tmp_path / "config"
        upload_dir = tmp_path / "uploads"
        monkeypatch.setattr(img_mod, "YouchuangImageAPI", _FakeImgAPI)
        monkeypatch.setattr(config_mod, "CONFIG_DIR", str(config_dir))
        monkeypatch.setattr(web_helpers, "get_upload_dir", lambda: str(upload_dir))
        monkeypatch.setattr(creative_oneclick_routes, "get_api_key", lambda: "test-key")

        client = _client(creative_oneclick_routes)
        payload = {"characters": [{"name": "小明", "appearance": "黑发少年"}]}
        r1 = client.post("/api/creative/generate-assets", json=payload)
        assert r1.status_code == 200, r1.text
        url1 = r1.json()["character_images"]["小明"]
        assert url1.startswith("/api/uploads/")

        r2 = client.post("/api/creative/generate-assets", json=payload)
        assert r2.status_code == 200, r2.text
        url2 = r2.json()["character_images"]["小明"]
        assert url2.startswith("/api/uploads/")
        # 第二次命中缓存：返回文件应真实存在于上传目录，且不再调用图片生成
        from urllib.parse import urlparse
        assert (upload_dir / os.path.basename(urlparse(url2).path)).is_file()
        assert len(calls) == 1
        cached = list((config_dir / "creative_assets").glob("char_*.png"))
        assert len(cached) == 1


# ── 3. 事件循环非阻塞 ───────────────────────────────────────


class _FakeChatAPI:
    """在同步方法里检测当前线程是否存在运行中的事件循环。

    若路由直接同步调用，``get_running_loop()`` 会成功（True）；
    经 ``asyncio.to_thread`` 后在工作线程执行，应为 False。
    """

    on_loop: list[bool] = []
    prompts: list[str] = []

    def __init__(self, api_key=None, model=None):
        pass

    @classmethod
    def _probe(cls, prompt: str = ""):
        try:
            asyncio.get_running_loop()
            cls.on_loop.append(True)
        except RuntimeError:
            cls.on_loop.append(False)
        cls.prompts.append(prompt)

    def chat(self, system_prompt="", user_prompt="", max_tokens=512):
        self._probe(user_prompt)
        return "优化后的提示词"

    def _request_with_retry(self, payload, timeout=120):
        self._probe(str(payload.get("messages", [{}])[-1].get("content", "")))
        return {"choices": [{"message": {"content": "你好呀"}}]}


class TestNonBlockingChat:
    @pytest.mark.parametrize(
        "path,body",
        [
            ("/api/chat", {"message": "你好"}),
            ("/api/prompt/enhance", {"message": "一只猫"}),
            ("/api/prompt/optimize-video", {"message": "一只猫"}),
            ("/api/prompt/optimize-image", {"message": "一只猫"}),
            ("/api/chat/auto-create", {"message": "画一只猫"}),
        ],
    )
    def test_chat_routes_offload_sync_model_call(self, monkeypatch, path, body):
        _FakeChatAPI.on_loop = []
        _FakeChatAPI.prompts = []
        monkeypatch.setattr(chat_routes, "柚创ChatAPI", _FakeChatAPI)
        monkeypatch.setattr(chat_routes, "get_api_key", lambda: "test-key")
        monkeypatch.setattr(chat_routes, "get_selected_models", lambda: {"text": "test-model"})
        client = _client(chat_routes)
        r = client.post(path, json=body)
        assert r.status_code == 200, r.text
        assert _FakeChatAPI.on_loop == [False], f"{path} 仍在事件循环线程里同步调用模型"

    def test_oneclick_chat_retry_offloads_sync_model_call(self, monkeypatch):
        _FakeChatAPI.on_loop = []
        _FakeChatAPI.prompts = []
        monkeypatch.setattr(creative_oneclick_routes, "YouchuangChatAPI", _FakeChatAPI)
        monkeypatch.setattr(creative_oneclick_routes, "get_api_key", lambda: "test-key")
        monkeypatch.setattr(creative_oneclick_routes, "get_selected_models", lambda: {"text": "m"})
        out = asyncio.run(creative_oneclick_routes._call_chat_with_retry("sys", "user"))
        assert out == "优化后的提示词"
        assert _FakeChatAPI.on_loop == [False]


# ── 4. 任务接口下发媒体凭据 / WS 广播不泄露 task_id ─────────


class TestTaskTokenAndWsPrivacy:
    def test_task_list_and_detail_include_media_token(self, monkeypatch):
        class _ListTM:
            def __init__(self, task_id=None, dir_name=None):
                pass

            def list_task_overviews(self, user_id="", limit=200):
                return [{"task_id": "t_list"}]

            def load(self):
                return SimpleNamespace(
                    user_id="",
                    task_id="t_detail",
                    model_dump=lambda: {"task_id": "t_detail"},
                )

        monkeypatch.setattr(task_routes, "TaskManager", _ListTM)
        monkeypatch.setattr(task_routes.helpers, "find_dir_name", lambda tid: tid)
        monkeypatch.setattr(security, "get_request_username", lambda r: "")
        monkeypatch.setattr(task_routes, "create_media_token", lambda tid: security.create_media_token(tid))

        client = _client(task_routes)
        r = client.get("/api/tasks")
        assert r.status_code == 200
        item = r.json()["tasks"][0]
        assert security.verify_media_token("t_list", item["media_token"]) is True

        r2 = client.get("/api/tasks/t_detail")
        assert r2.status_code == 200
        assert security.verify_media_token("t_detail", r2.json()["media_token"]) is True

    def test_ws_broadcast_payload_has_no_task_id(self, monkeypatch):
        captured = []

        async def fake_broadcast(payload):
            captured.append(payload)

        monkeypatch.setattr(ws_routes, "broadcast_task_update", fake_broadcast)
        monkeypatch.setattr(deps, "_refresh_task_manifests", lambda *a, **k: None)

        class _FakePipeline:
            task_id = "secret_task_id_123"

            async def run(self, state):
                return None

        state = SimpleNamespace(task_type="simple")
        pipeline = _FakePipeline()
        app_state.active_pipelines[pipeline.task_id] = pipeline
        try:
            asyncio.run(deps.run_pipeline(pipeline, state))
        finally:
            app_state.active_pipelines.pop(pipeline.task_id, None)

        assert captured, "run_pipeline 应触发一次 WS 广播"
        assert captured[0] == {"type": "task_updated"}
        assert "secret_task_id_123" not in json.dumps(captured)