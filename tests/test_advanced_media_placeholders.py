"""P2 高级媒体能力占位接口回归：开关、状态、无密钥泄露。"""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from web.routes import advanced_media_routes


def _client():
    app = FastAPI()
    app.include_router(advanced_media_routes.router)
    return TestClient(app)


def test_capabilities_default_disabled_and_no_secrets(monkeypatch):
    for prefix in ("YOUCHUANG_NATIVE_AUDIO", "YOUCHUANG_LIPSYNC", "YOUCHUANG_DUBBING"):
        for suffix in ("_ENABLED", "_ENDPOINT", "_API_KEY"):
            monkeypatch.delenv(prefix + suffix, raising=False)
    monkeypatch.setenv("YOUCHUANG_LIPSYNC_API_KEY", "secret-should-not-leak")
    data = _client().get("/api/capabilities/advanced-media").json()
    assert data["ok"] is True and data["stage"] == "placeholder"
    assert {f["feature"] for f in data["features"]} == {"native_audio", "lip_sync", "multilingual_dubbing"}
    assert all(f["enabled"] is False and f["available"] is False for f in data["features"])
    raw = str(data)
    assert "secret-should-not-leak" not in raw


def test_submit_disabled_unconfigured_and_adapter_pending(monkeypatch):
    for suffix in ("_ENABLED", "_ENDPOINT", "_API_KEY"):
        monkeypatch.delenv("YOUCHUANG_NATIVE_AUDIO" + suffix, raising=False)
        monkeypatch.delenv("YOUCHUANG_LIPSYNC" + suffix, raising=False)
    c = _client()
    r = c.post("/api/advanced-media/native_audio", json={})
    assert r.status_code == 403
    assert r.json()["detail"]["code"] == "feature_disabled"

    monkeypatch.setenv("YOUCHUANG_NATIVE_AUDIO_ENABLED", "1")
    r = c.post("/api/advanced-media/native_audio", json={})
    assert r.status_code == 503
    assert r.json()["detail"]["code"] == "feature_unconfigured"

    monkeypatch.setenv("YOUCHUANG_NATIVE_AUDIO_ENDPOINT", "https://example.invalid/api")
    monkeypatch.setenv("YOUCHUANG_NATIVE_AUDIO_API_KEY", "k-secret")
    r = c.post("/api/advanced-media/native_audio", json={})
    assert r.status_code == 501
    assert r.json()["detail"]["code"] == "adapter_not_implemented"
    assert "k-secret" not in r.text

    r = c.post("/api/advanced-media/unknown", json={})
    assert r.status_code == 404


def test_capabilities_toggle_state(monkeypatch):
    for suffix in ("_ENABLED", "_ENDPOINT", "_API_KEY"):
        monkeypatch.setenv("YOUCHUANG_DUBBING" + suffix, "1" if suffix == "_ENABLED" else "x")
    data = _client().get("/api/capabilities/advanced-media").json()
    f = next(x for x in data["features"] if x["feature"] == "multilingual_dubbing")
    assert f["enabled"] is True and f["configured"] is True
    assert f["state"] == "adapter_pending" and f["available"] is False
