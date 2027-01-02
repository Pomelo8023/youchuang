"""用户体验回归：任务标题不再截成半句话、热门标签接口存在、默认域名为 cn。"""
from fastapi.testclient import TestClient

from web import helpers
import server


def test_task_display_name_keeps_sentence_readable():
    assert helpers.make_task_display_name("一只橘猫在窗边晒太阳") == "一只橘猫在窗边晒太阳"
    assert helpers.make_task_display_name("  多行\n提示\t词  ") == "多行 提示 词"
    long_name = helpers.make_task_display_name("一" * 40)
    assert len(long_name) <= 24 and long_name.endswith("…")
    assert helpers.make_task_display_name("", fallback="image_x") == "image_x"


def test_hot_tags_endpoint_returns_curated_tags():
    client = TestClient(server.app)
    r = client.get("/api/features/hot-tags")
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True and len(data["tags"]) >= 4


def test_default_domain_is_cn_in_config_api(monkeypatch, tmp_path):
    from core import config
    monkeypatch.setattr(config, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(config, "CONFIG_FILE", str(tmp_path / "config.json"))
    client = TestClient(server.app)
    r = client.get("/api/config")
    assert r.status_code == 200
    assert r.json()["youchuang_domain"] == "cn"
    assert "agnes-ai.cn" in r.json()["base_urls"]["text"]
