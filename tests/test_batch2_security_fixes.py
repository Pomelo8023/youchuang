"""第二批安全与健壮性回归测试。

覆盖：
1. OriginGuard 精确同源校验、拒绝沙盒跨站 Origin: null；
2. /api/config/keys 与预设写操作需要本机/管理员权限；
3. 留言接口字段类型/长度校验、控制字符清理与唯一临时文件原子写。
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from web import security
from web.routes import comment_routes, config_routes, preset_routes


def _remote_headers(**extra):
    headers = {"x-forwarded-for": "203.0.113.9"}
    headers.update(extra)
    return headers


# ── 1. 来源校验中间件 ───────────────────────────────────────


def _origin_app():
    from fastapi.responses import JSONResponse
    from server import OriginGuardMiddleware

    app = FastAPI()
    app.add_middleware(OriginGuardMiddleware)

    @app.post("/write")
    async def write():
        return JSONResponse({"ok": True})

    return app


class TestOriginGuard:
    def test_same_origin_with_port_allowed(self):
        client = TestClient(_origin_app())
        r = client.post("/write", headers={"Origin": "http://192.168.1.9:8766", "Host": "192.168.1.9:8766"})
        assert r.status_code == 200

    def test_localhost_other_port_rejected(self):
        client = TestClient(_origin_app())
        r = client.post("/write", headers={"Origin": "http://localhost:9999", "Host": "192.168.1.9:8766"})
        assert r.status_code == 403

    def test_sandboxed_null_origin_cross_site_rejected(self):
        client = TestClient(_origin_app())
        r = client.post(
            "/write",
            headers={"Origin": "null", "Host": "192.168.1.9:8766", "Sec-Fetch-Site": "cross-site"},
        )
        assert r.status_code == 403

    def test_cross_site_origin_rejected(self):
        client = TestClient(_origin_app())
        r = client.post("/write", headers={"Origin": "https://evil.example", "Host": "192.168.1.9:8766"})
        assert r.status_code == 403


# ── 2. 接口权限 ─────────────────────────────────────────────


class TestSensitiveEndpointAuth:
    def test_config_keys_requires_local_or_admin(self, monkeypatch):
        app = FastAPI()
        app.include_router(config_routes.router)
        client = TestClient(app)
        monkeypatch.setattr(config_routes, "get_api_keys_with_sources", lambda: [])
        r = client.get("/api/config/keys", headers=_remote_headers())
        assert r.status_code == 401

    def test_preset_writes_require_local_or_admin(self):
        app = FastAPI()
        app.include_router(preset_routes.router)
        client = TestClient(app)
        r = client.post(
            "/api/presets",
            headers=_remote_headers(),
            data={"name": "x", "prompt": "hello"},
        )
        assert r.status_code == 401
        r = client.delete("/api/presets/demo", headers=_remote_headers())
        assert r.status_code == 401


# ── 3. 留言接口 ─────────────────────────────────────────────


class TestCommentHardening:
    @pytest.fixture(autouse=True)
    def isolated_comments(self, tmp_path, monkeypatch):
        monkeypatch.setattr(comment_routes, "COMMENTS_DIR", str(tmp_path))
        monkeypatch.setattr(comment_routes, "RATE_LIMIT_SECONDS", 0)
        self.tmp_path = tmp_path
        self.client = TestClient(self._app())

    @staticmethod
    def _app():
        app = FastAPI()
        app.include_router(comment_routes.router)
        return app

    def test_non_string_fields_do_not_500(self):
        r = self.client.post(
            "/api/comments",
            json={"content": 123, "device_id": ["a"], "nickname": {"x": 1}, "reply_to": 9},
        )
        assert r.status_code == 422

    def test_invalid_json_body_returns_422(self):
        r = self.client.post(
            "/api/comments",
            content="not-json",
            headers={"content-type": "application/json"},
        )
        assert r.status_code == 422

    def test_field_limits_and_control_chars(self):
        r = self.client.post(
            "/api/comments",
            json={
                "content": "你好\x00世界",
                "device_id": "d" * 200,
                "nickname": " nick\x00name " + "x" * 40,
                "reply_to": "r" * 100,
            },
        )
        assert r.status_code == 200
        c = r.json()["comment"]
        assert "\x00" not in c["content"]
        assert len(c["device_id"]) == 128
        assert len(c["nickname"]) == 30
        assert len(c["reply_to"]) == 64

    def test_atomic_write_leaves_no_temp_files(self):
        r = self.client.post("/api/comments", json={"content": "hello", "device_id": "dev1"})
        assert r.status_code == 200
        files = sorted(p.name for p in self.tmp_path.iterdir())
        assert all(not f.endswith(".tmp") and not f.startswith(".comments-") for f in files)
        day = next(f for f in files if f.endswith(".json"))
        data = json.loads((self.tmp_path / day).read_text(encoding="utf-8"))
        assert data[-1]["content"] == "hello"

    def test_delete_non_string_device_id_is_403_not_500(self):
        r = self.client.request(
            "DELETE",
            "/api/comments/none",
            json={"device_id": 123},
        )
        assert r.status_code == 403