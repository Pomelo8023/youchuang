"""公网高安全模式回归测试：全局 Key 消费接口可锁定为本机/管理员。"""
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from web import security


def _app():
    app = FastAPI()

    @app.post("/api/key-consuming")
    async def endpoint(request: Request):
        security.require_global_key_access(request)
        return {"ok": True}

    return app


def test_default_blocks_remote_lan(monkeypatch):
    monkeypatch.delenv("YOUCHUANG_GLOBAL_KEY_LOCKDOWN", raising=False)
    client = TestClient(_app())
    r = client.post("/api/key-consuming", headers={"x-forwarded-for": "203.0.113.9"})
    assert r.status_code == 401


def test_explicit_disable_allows_remote_lan(monkeypatch):
    monkeypatch.setenv("YOUCHUANG_GLOBAL_KEY_LOCKDOWN", "0")
    client = TestClient(_app())
    r = client.post("/api/key-consuming", headers={"x-forwarded-for": "203.0.113.9"})
    assert r.status_code == 200


def test_lockdown_blocks_remote_anonymous(monkeypatch):
    monkeypatch.setenv("YOUCHUANG_GLOBAL_KEY_LOCKDOWN", "1")
    client = TestClient(_app())
    r = client.post("/api/key-consuming", headers={"x-forwarded-for": "203.0.113.9"})
    assert r.status_code == 401


def test_lockdown_allows_local_client(monkeypatch):
    monkeypatch.setenv("YOUCHUANG_GLOBAL_KEY_LOCKDOWN", "1")
    client = TestClient(_app())
    r = client.post("/api/key-consuming")
    assert r.status_code == 200
