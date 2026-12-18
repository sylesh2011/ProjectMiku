"""Project Miku: scripts/miku_brain.py reads the Nemotron settings from brain/.env and writes the brain's config."""
import importlib.util
import json
import shutil
from pathlib import Path
from urllib.error import HTTPError, URLError
import socket

import pytest

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("miku_brain", ROOT / "scripts" / "miku_brain.py")
miku_brain = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(miku_brain)


@pytest.fixture
def home(tmp_path, monkeypatch):
    (tmp_path / "brain").mkdir()
    (tmp_path / "config").mkdir()
    shutil.copy(ROOT / "config" / "llm_roles.json", tmp_path / "config" / "llm_roles.json")
    monkeypatch.setattr(miku_brain, "ENV_FILE", tmp_path / "brain" / ".env")
    monkeypatch.setattr(miku_brain, "COMPAT_FILE", tmp_path / "config" / "openai_compat.json")
    monkeypatch.setattr(miku_brain, "ROLES_FILE", tmp_path / "config" / "llm_roles.json")
    monkeypatch.setattr(miku_brain, "brain_running", lambda: False)
    for name in ("NVIDIA_API_KEY", "OPENAI_COMPAT_API_KEY", "MIKU_LLM_BASE_URL", "MIKU_LLM_MODEL", "MIKU_LLM_THINKING",
                 *("MIKU_LLM_MODEL_" + r.upper() for r in miku_brain.ROLES)):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def write_env(home, text):
    (home / "brain" / ".env").write_text(text, encoding="utf-8")


def test_settings_come_from_env_file_only(home):
    write_env(home, "NVIDIA_API_KEY=nvapi-test1234\nMIKU_LLM_MODEL=vendor/model-a\nMIKU_LLM_MODEL_DEEP=vendor/model-b\n")
    cfg = miku_brain.settings()
    assert cfg["base"] == "https://integrate.api.nvidia.com/v1"
    assert cfg["key"] == "nvapi-test1234"
    assert cfg["models"] == {"surface": "vendor/model-a", "deep": "vendor/model-b", "reflection": "vendor/model-a",
                             "memory_write": "vendor/model-a"}
    assert cfg["thinking"] == "off"


def test_missing_key_and_model_say_what_to_do(home):
    write_env(home, "")
    cfg = miku_brain.settings()
    with pytest.raises(miku_brain.Problem, match="NVIDIA_API_KEY"):
        miku_brain.need_key(cfg)
    with pytest.raises(miku_brain.Problem, match="MIKU_LLM_MODEL"):
        miku_brain.need_models(cfg)


def test_plain_http_to_a_remote_server_is_refused(home):
    write_env(home, "MIKU_LLM_BASE_URL=http://example.org/v1\n")
    with pytest.raises(miku_brain.Problem, match="https"):
        miku_brain.settings()


def test_apply_writes_compat_config_key_and_selections(home):
    write_env(home, "# keep me\nNVIDIA_API_KEY=nvapi-abcd9999\nMIKU_LLM_MODEL=vendor/model-a\n")
    picks = miku_brain.apply(miku_brain.settings())
    assert picks == {r: f"{r}:compat:vendor/model-a" for r in miku_brain.ROLES}
    compat = json.loads((home / "config" / "openai_compat.json").read_text("utf-8"))
    assert compat["base_url"] == compat["key_base_url"] == "https://integrate.api.nvidia.com/v1"
    assert compat["models"] == [{"name": "vendor/model-a", "chat_template_kwargs": {"enable_thinking": False}}]
    env = (home / "brain" / ".env").read_text("utf-8")
    assert "# keep me" in env and "OPENAI_COMPAT_API_KEY=nvapi-abcd9999" in env
    roles = json.loads((home / "config" / "llm_roles.json").read_text("utf-8"))
    assert roles["selections"] == picks and roles["options"]        # the reviewed options are kept


def test_apply_refuses_while_she_runs(home, monkeypatch):
    write_env(home, "NVIDIA_API_KEY=nvapi-abcd9999\nMIKU_LLM_MODEL=vendor/model-a\n")
    monkeypatch.setattr(miku_brain, "brain_running", lambda: True)
    with pytest.raises(miku_brain.Problem, match="stop her first"):
        miku_brain.apply(miku_brain.settings())


def test_errors_are_explained_in_words():
    base = "https://integrate.api.nvidia.com/v1"
    refused = HTTPError(base, 401, "Unauthorized", {}, None)
    assert "refused the API key" in miku_brain.explain(refused, base)
    missing = HTTPError(base, 404, "Not Found", {}, None)
    assert "does not know the model" in miku_brain.explain(missing, base, "x/y")
    offline = URLError(socket.gaierror(11001, "getaddrinfo failed"))
    assert "no internet connection" in miku_brain.explain(offline, base)
