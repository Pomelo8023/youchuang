"""
单元测试：core.config 类型化配置（v5.0 Batch 5 / 5.2）。

守护 AppSettings / load_settings 契约：
- 构造期类型校验（类型错误抛 ValidationError）；
- 缺省字段取默认值、未知键忽略（旧配置文件兼容）；
- load_settings 与访问函数（get_api_key / get_working_dir /
  get_watermark_config / get_selected_models / get_youchuang_domain /
  get_workspaces）行为等价于旧 dict 路径；
- 写函数（set_*）仍走 dict 流，与类型化读一致。
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from pydantic import ValidationError

import core.config as config
from core.config import AppSettings, WatermarkSettings, WorkspaceEntry


# ═══════════════════════════════════════════════
# 1. 模型默认值与构造期校验
# ═══════════════════════════════════════════════

def test_app_settings_defaults():
    s = AppSettings()
    assert s.api_key == ""
    assert s.active_workspace == ""
    assert s.workspaces == []
    assert s.watermark.enabled is False
    assert s.watermark.language == "auto"
    assert s.models == {}
    assert s.youchuang_domain == "cn"


def test_app_settings_type_errors_raise_at_construction():
    """配置类型错误在构造期抛错（验收标准）。"""
    with pytest.raises(ValidationError):
        AppSettings(watermark={"enabled": "yes"})  # 非 bool
    with pytest.raises(ValidationError):
        AppSettings(api_key=123)  # 非 str
    with pytest.raises(ValidationError):
        AppSettings(workspaces=[{"path": 42}])  # path 非 str


def test_app_settings_ignores_unknown_keys():
    """未知键自动忽略（旧配置文件含多余字段不报错）。"""
    s = AppSettings(api_key="k", legacy_field="x", watermark={"enabled": True})
    assert s.api_key == "k"
    assert s.watermark.enabled is True


def test_workspace_entry_and_watermark_models():
    ws = WorkspaceEntry(path="/tmp/a", is_default=True)
    assert ws.name == ""
    assert ws.is_default is True
    wm = WatermarkSettings()
    assert wm.enabled is False
    assert wm.language == "auto"


# ═══════════════════════════════════════════════
# 2. load_settings 与访问函数行为等价
# ═══════════════════════════════════════════════

@pytest.fixture
def conf_file(tmp_path, monkeypatch):
    """将 CONFIG_FILE 指向临时目录，返回写配置辅助函数。"""
    monkeypatch.setattr(config, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(config, "CONFIG_FILE", str(tmp_path / "config.json"))

    def write(payload: dict):
        (tmp_path / "config.json").write_text(
            json.dumps(payload), encoding="utf-8")

    return write


def test_load_settings_reads_file(conf_file):
    conf_file({"api_key": "abc", "watermark": {"enabled": True, "language": "en"},
               "models": {"text": "m1"}, "youchuang_domain": "cn",
               "active_workspace": "/tmp/w"})
    s = config.load_settings()
    assert s.api_key == "abc"
    assert s.watermark.enabled is True
    assert s.models == {"text": "m1"}
    assert s.youchuang_domain == "cn"
    assert s.active_workspace == "/tmp/w"


def test_load_settings_missing_file_returns_defaults(conf_file):
    s = config.load_settings()
    assert s == AppSettings()


def test_load_settings_corrupt_json_backs_up_and_locks_writes(conf_file, tmp_path):
    """配置损坏时只读回退，但必须备份原文件并禁止覆盖写入。"""
    (tmp_path / "config.json").write_text("{broken", encoding="utf-8")

    assert config.load_config() == {}
    assert config.load_settings() == AppSettings()

    backups = list(tmp_path.glob("config.json.corrupt-*.bak"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == "{broken"

    with pytest.raises(config.ConfigCorruptError):
        config.save_config({"api_key": "new-key"})
    assert (tmp_path / "config.json").read_text(encoding="utf-8") == "{broken"


def test_load_settings_non_object_json_is_treated_as_corrupt(conf_file, tmp_path):
    (tmp_path / "config.json").write_text("[1, 2, 3]", encoding="utf-8")
    assert config.load_config() == {}
    backups = list(tmp_path.glob("config.json.corrupt-*.bak"))
    assert len(backups) == 1
    with pytest.raises(config.ConfigCorruptError):
        config.save_config({"api_key": "x"})


def test_load_settings_recovers_after_corrupt_file_removed(conf_file, tmp_path):
    (tmp_path / "config.json").write_text("{broken", encoding="utf-8")
    assert config.load_config() == {}
    (tmp_path / "config.json").unlink()
    config.save_config({"api_key": "recovered"})
    assert config.load_settings().api_key == "recovered"


def test_get_api_key_uses_settings(conf_file, monkeypatch):
    # 隔离真实环境：删除主变量及 _N 系列（本地/服务器可能注入真实密钥）
    monkeypatch.delenv("YOUCHUANG_API_KEY", raising=False)
    monkeypatch.delenv("AGNES_API_KEY", raising=False)
    for i in range(2, 100):
        monkeypatch.delenv(f"YOUCHUANG_API_KEY_{i}", raising=False)
        monkeypatch.delenv(f"AGNES_API_KEY_{i}", raising=False)
    # 屏蔽 .env 文件（本地/服务器可能残留真实密钥，测试必须隔离）
    monkeypatch.setattr(config, "_dotenv_value", lambda var: "")
    assert config.get_api_key() == ""
    # 密钥池时代：chat 类型 user_keys 生效
    conf_file({"user_keys": {"chat": ["k1"]}})
    assert config.get_api_key() == "k1"


def test_get_working_dir_uses_settings(conf_file, monkeypatch):
    monkeypatch.delenv(config.REGRESSION_WORKING_DIR_ENV, raising=False)
    assert config.get_working_dir() == config._default_working_dir()
    conf_file({"active_workspace": "/tmp/custom"})
    assert config.get_working_dir() == "/tmp/custom"


def test_get_watermark_config_uses_settings(conf_file):
    assert config.get_watermark_config() == {
        "enabled": False, "language": "auto"}
    conf_file({"watermark": {"enabled": True, "language": "zh"}})
    assert config.get_watermark_config() == {
        "enabled": True, "language": "zh"}


def test_get_selected_models_uses_settings(conf_file):
    assert config.get_selected_models() == {
        "text": config.DEFAULT_TEXT_MODEL,
        "image": config.DEFAULT_IMAGE_MODEL,
        "video": config.DEFAULT_VIDEO_MODEL,
        "video_chat": config.DEFAULT_VIDEO_MODEL,
    }
    conf_file({"models": {"video": "custom-v"}})
    result = config.get_selected_models()
    assert result["video"] == "custom-v"
    assert result["text"] == config.DEFAULT_TEXT_MODEL


def test_get_youchuang_domain_uses_settings(conf_file):
    assert config.get_youchuang_domain() == "cn"
    conf_file({"youchuang_domain": "com"})
    assert config.get_youchuang_domain() == "com"


def test_get_workspaces_uses_settings(conf_file, monkeypatch):
    conf_file({"workspaces": [{"path": "/tmp/ws1", "name": "空间一"},
                              {"path": "/tmp/ws2"}]})
    workspaces = config.get_workspaces()
    assert workspaces[0]["is_default"] is True  # 默认空间恒在首位
    assert len(workspaces) == 3
    assert workspaces[1] == {"path": "/tmp/ws1", "name": "空间一",
                             "is_default": False}


# ═══════════════════════════════════════════════
# 3. 写函数与类型化读一致
# ═══════════════════════════════════════════════

def test_set_then_read_roundtrip(conf_file, monkeypatch):
    """set_* 写 dict 流后，load_settings 能正确读回。"""
    monkeypatch.delenv("YOUCHUANG_API_KEY", raising=False)
    config.set_api_key("roundtrip-key")
    assert config.load_settings().api_key == "roundtrip-key"
    config.set_watermark_config(enabled=True, language="zh")
    s = config.load_settings()
    assert s.watermark.enabled is True
    assert s.watermark.language == "zh"
    config.set_youchuang_domain("cn")
    assert config.load_settings().youchuang_domain == "cn"
    config.delete_api_key()
    assert config.load_settings().api_key == ""
