"""P0 安全加固回归：默认回环、全局 Key 锁定、可信额度桶、Key 验证、上传治理与密码升级。"""
import asyncio
import base64
import json
import os
import time

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from web import security

def _png_bytes():
    from PIL import Image
    import io
    buf = io.BytesIO()
    Image.new("RGB", (2, 2), (120, 180, 90)).save(buf, format="PNG")
    return buf.getvalue()


PNG_1X1 = _png_bytes()


def _req(peer="203.0.113.9", headers=None, path="/"):
    hdrs = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    scope = {
        "type": "http", "http_version": "1.1", "method": "POST", "scheme": "http",
        "path": path, "raw_path": path.encode(), "query_string": b"",
        "headers": hdrs, "client": (peer, 12345), "server": ("testserver", 80),
    }
    return Request(scope)


def test_global_key_lockdown_defaults_on_for_remote(monkeypatch):
    monkeypatch.delenv("YOUCHUANG_GLOBAL_KEY_LOCKDOWN", raising=False)
    assert security.global_key_lockdown_enabled(_req()) is True
    assert security.global_key_lockdown_enabled(_req(peer="127.0.0.1")) is False
    # 经反代的本机请求同样视为远程
    proxied = _req(peer="127.0.0.1", headers={"X-Forwarded-For": "203.0.113.9"})
    assert security.global_key_lockdown_enabled(proxied) is True


def test_quota_bucket_ignores_spoofed_device_id(monkeypatch):
    monkeypatch.setattr(security, "get_request_username", lambda r: "")
    a = _req(headers={"x-device-id": "dev-1"})
    b = _req(headers={"x-device-id": "dev-2"})
    assert security.quota_bucket_key(a) == "ip:203.0.113.9"
    assert security.quota_bucket_key(a) == security.quota_bucket_key(b)


def test_quota_bucket_uses_username_when_logged_in(monkeypatch):
    monkeypatch.setattr(security, "get_request_username", lambda r: "alice")
    assert security.quota_bucket_key(_req(headers={"x-device-id": "anything"})) == "user:alice"


def test_user_key_rejects_invalid_key_without_adding(monkeypatch):
    from web.routes import config_routes
    from fastapi.routing import APIRouter
    from fastapi import FastAPI
    import core.config as config_mod

    async def _fake_validate(key, key_type):
        return False, "Key 无效或没有权限"

    added = []
    monkeypatch.setattr(config_routes, "_validate_user_key", _fake_validate)
    monkeypatch.setattr(config_mod, "add_user_key", lambda *a, **k: added.append(a) or True)
    app = FastAPI()
    app.include_router(config_routes.router)
    client = TestClient(app)
    r = client.post("/api/config/user-key", json={"type": "chat", "key": "sk-invalid"})
    assert r.status_code == 400
    assert "无效" in r.json()["detail"]
    assert added == []


def test_usage_unlock_requires_verified_bucket(monkeypatch):
    from web.routes import usage_routes
    from fastapi import FastAPI
    import core.usage as usage_mod

    monkeypatch.setattr(usage_mod, "has_verified_key", lambda key: False)
    unlocked = []
    monkeypatch.setattr(usage_routes, "unlock_usage", lambda key: unlocked.append(key))
    app = FastAPI()
    app.include_router(usage_routes.router)
    client = TestClient(app)
    r = client.post("/api/usage/unlock", json={"device_id": "spoof"},
                    headers={"x-forwarded-for": "203.0.113.9", "x-device-id": "spoof"})
    assert r.status_code == 403
    assert unlocked == []


def test_save_image_upload_validates_type_size_and_content(tmp_path):
    from web import helpers
    from fastapi import UploadFile, HTTPException
    import io

    async def _run():
        ok_path = await helpers.save_image_upload(
            UploadFile(file=io.BytesIO(PNG_1X1), filename="ok.png"), str(tmp_path), "img"
        )
        assert os.path.isfile(ok_path) and open(ok_path, "rb").read().startswith(b"\x89PNG")

        with pytest.raises(HTTPException) as e1:
            await helpers.save_image_upload(
                UploadFile(file=io.BytesIO(b"<html>"), filename="x.html"), str(tmp_path), "img"
            )
        assert e1.value.status_code == 400

        with pytest.raises(HTTPException) as e2:
            await helpers.save_image_upload(
                UploadFile(file=io.BytesIO(b"<html>"), filename="x.png"), str(tmp_path), "img"
            )
        assert e2.value.status_code == 400

        with pytest.raises(HTTPException) as e3:
            await helpers.save_image_upload(
                UploadFile(file=io.BytesIO(PNG_1X1), filename="big.png"), str(tmp_path), "img", max_size=10
            )
        assert e3.value.status_code == 413

    asyncio.run(_run())


def test_upload_token_signature_and_expiry():
    tok = security.create_upload_token("a.png")
    assert security.verify_upload_token("a.png", tok) is True
    assert security.verify_upload_token("b.png", tok) is False
    assert security.verify_upload_token("a.png", "1.bad") is False
    # 过期校验：伪造一个很早的过期时间并带上错误签名，必须拒绝
    assert security.verify_upload_token("a.png", "1.deadbeef") is False


def test_uploads_endpoint_requires_token_for_remote(tmp_path, monkeypatch):
    from web.routes import creative_oneclick_routes
    from web import helpers
    from fastapi import FastAPI

    (tmp_path / "pic.png").write_bytes(PNG_1X1)
    monkeypatch.setattr(helpers, "get_upload_dir", lambda: str(tmp_path))
    app = FastAPI()
    app.include_router(creative_oneclick_routes.router)
    client = TestClient(app)
    remote_headers = {"x-forwarded-for": "203.0.113.9"}
    r1 = client.get("/api/uploads/pic.png", headers=remote_headers)
    assert r1.status_code == 403
    tok = security.create_upload_token("pic.png")
    r2 = client.get(f"/api/uploads/pic.png?st={tok}", headers=remote_headers)
    assert r2.status_code == 200
    assert r2.content.startswith(b"\x89PNG")


def test_sweep_stale_uploads_removes_old_keeps_new(tmp_path, monkeypatch):
    from core import artifacts

    uploads = tmp_path / "uploads"
    uploads.mkdir()
    old = uploads / "old.png"; old.write_bytes(PNG_1X1)
    new = uploads / "new.png"; new.write_bytes(PNG_1X1)
    ts_old = time.time() - 40 * 86400
    os.utime(old, (ts_old, ts_old))
    monkeypatch.setattr(artifacts, "get_working_dir", lambda: str(tmp_path))
    res = artifacts.sweep_stale_uploads(age_days=30)
    assert res["swept"] == ["old.png"]
    assert res["kept"] == 1
    assert new.exists() and not old.exists()


def test_sweep_pending_grace_eventually_cleans(tmp_path, monkeypatch):
    from core import artifacts

    def make(name, status, days):
        d = tmp_path / name; d.mkdir()
        f = d / "task_state.json"
        f.write_text(json.dumps({"status": status, "task_id": name}), encoding="utf-8")
        ts = time.time() - days * 86400
        os.utime(f, (ts, ts))

    make("pending_30", "pending", 30)
    make("pending_60", "pending", 60)
    monkeypatch.setattr(artifacts, "get_working_dir", lambda: str(tmp_path))
    res = artifacts.sweep_stale_tasks(age_days=7)
    assert res["swept"] == ["pending_60"]
    assert "pending_30" in res["protected"]


def test_user_password_migrates_from_100k_to_600k(tmp_path, monkeypatch):
    from models import user as user_mod

    users_file = tmp_path / "users.json"
    monkeypatch.setattr(user_mod, "USER_FILE", str(users_file))
    salt = "legacy-salt-1234"
    legacy_hash = user_mod._hash_password("correct-horse", salt, 100_000)
    users_file.write_text(json.dumps({
        "alice": {
            "password_hash": legacy_hash, "password_salt": salt,
            "hash_version": 2, "nickname": "alice", "created_at": time.time(),
        }
    }), encoding="utf-8")
    assert user_mod.verify_user("alice", "wrong-password") is False
    assert user_mod.verify_user("alice", "correct-horse") is True
    saved = json.loads(users_file.read_text(encoding="utf-8"))["alice"]
    assert saved["hash_iterations"] == user_mod.PBKDF2_ITERATIONS == 600_000
    assert saved["password_hash"] != legacy_hash
