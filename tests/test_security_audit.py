"""本轮体检安全与稳定性回归测试（不访问外网、不污染真实任务目录）。"""
import asyncio
import io
import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException, UploadFile
from starlette.requests import Request

from web import security


def _make_request(peer="127.0.0.1", headers=None):
    hdrs = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/",
        "raw_path": b"/",
        "query_string": b"",
        "headers": hdrs,
        "client": (peer, 12345),
        "server": ("testserver", 80),
    }
    return Request(scope)


class TestProxyAndLocalTrust:
    def test_xff_header_disables_local_trust(self):
        req = _make_request(peer="127.0.0.1", headers={"X-Forwarded-For": "8.8.8.8"})
        assert security.is_local_client(req) is False
        with pytest.raises(HTTPException) as exc:
            security.require_local_or_admin(req)
        assert exc.value.status_code == 401

    def test_client_ip_takes_rightmost_valid_xff(self):
        req = _make_request(
            peer="127.0.0.1",
            headers={"X-Forwarded-For": "1.2.3.4, 203.0.113.9"},
        )
        assert security.client_ip(req) == "203.0.113.9"
        # 伪造非法 IP 时回退到合法地址
        bad = _make_request(peer="127.0.0.1", headers={"X-Forwarded-For": "not-an-ip, 198.51.100.7"})
        assert security.client_ip(bad) == "198.51.100.7"

    def test_direct_local_client_still_allowed(self):
        req = _make_request(peer="127.0.0.1")
        assert security.is_local_client(req) is True
        security.require_local_or_admin(req)


class TestTaskOwnershipAndQuota:
    def test_ensure_task_access_rejects_other_owner(self, monkeypatch):
        monkeypatch.setattr(security, "get_request_username", lambda r: "alice")
        state = SimpleNamespace(user_id="bob")
        req = _make_request(headers={"x-device-id": "dev-alice"})
        with pytest.raises(HTTPException) as exc:
            security.ensure_task_access(state, req)
        assert exc.value.status_code == 403
        # 本人可访问，游客无登录态拒绝
        monkeypatch.setattr(security, "get_request_username", lambda r: "bob")
        security.ensure_task_access(state, req)
        monkeypatch.setattr(security, "get_request_username", lambda r: "")
        with pytest.raises(HTTPException) as exc2:
            security.ensure_task_access(state, req)
        assert exc2.value.status_code == 401

    def test_task_creation_policy_local_bypasses_quota_and_rate(self, monkeypatch):
        calls = []
        monkeypatch.setattr("core.usage.consume_usage", lambda d: calls.append(d) or {"allowed": True})
        for _ in range(80):
            req = _make_request(peer="127.0.0.1")
            security.enforce_task_creation_policy(req)
        assert calls == []

    def test_task_creation_policy_remote_consumes_atomically(self, monkeypatch):
        monkeypatch.setattr("core.usage.consume_usage", lambda d: {"allowed": False})
        req = _make_request(peer="203.0.113.50", headers={"x-device-id": "dev-x"})
        with pytest.raises(HTTPException) as exc:
            security.enforce_task_creation_policy(req)
        assert exc.value.status_code == 403


class TestImageAsyncAndReferences:
    def test_image_generate_accepts_multiple_refs_and_returns_fast(self, tmp_path, monkeypatch):
        from web.routes import image_routes
        from web import app_state, helpers

        monkeypatch.setattr(image_routes, "get_image_api_key", lambda: "sk-test-key")
        monkeypatch.setattr("core.task_manager.get_working_dir", lambda: str(tmp_path))
        monkeypatch.setattr(helpers, "get_upload_dir", lambda: str(tmp_path / "uploads"))

        scheduled = []
        def _fake_launch(coro):
            # 不真正跑外部图片生成；直接关闭协程避免 RuntimeWarning
            coro.close()
        monkeypatch.setattr(app_state, "launch_background_task", _fake_launch)
        monkeypatch.setattr(app_state, "active_pipelines", dict(app_state.active_pipelines))

        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (2, 2), (10, 20, 30)).save(buf, format="PNG")
        png = buf.getvalue()
        jpg_like = png  # Pillow 按内容识别，扩展名仅做白名单
        refs = [
            UploadFile(file=io.BytesIO(png), filename="a.png"),
            UploadFile(file=io.BytesIO(jpg_like), filename="b.jpg"),
        ]
        req = _make_request(peer="127.0.0.1")
        result = asyncio.run(image_routes.generate_image(
            request=req, prompt="一只猫", creative_name="测试", size="1K", ratio="1:1",
            style="", reference_image=refs,
        ))
        tid = result["task_id"]
        try:
            assert result["ok"] is True and len(tid) == 12
            assert tid in app_state.active_pipelines
            state_files = list(tmp_path.glob(f"*_{tid}/task_state.json"))
            assert len(state_files) == 1
        finally:
            app_state.active_pipelines.pop(tid, None)
