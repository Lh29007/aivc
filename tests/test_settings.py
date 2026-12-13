import pytest

from jarvis.config.settings import ConfigError, Settings


def test_openrouter_requires_real_key():
    with pytest.raises(ConfigError):
        Settings.from_mapping({"JARVIS_PROVIDER": "openrouter", "JARVIS_OPENROUTER_API_KEY": "sk-or-REMPLACER"})


def test_openrouter_accepts_key():
    s = Settings.from_mapping({"JARVIS_PROVIDER": "openrouter", "JARVIS_OPENROUTER_API_KEY": "sk-or-abc"})
    assert s.provider.name == "openrouter"
    assert s.provider.base_url == "https://openrouter.ai/api/v1"
    assert s.provider.api_key == "sk-or-abc"


def test_llamacpp_needs_no_key():
    s = Settings.from_mapping({"JARVIS_PROVIDER": "llamacpp"})
    assert s.provider.name == "llamacpp"
    assert s.provider.base_url == "http://127.0.0.1:8080/v1"
    assert s.provider.api_key == ""


def test_unknown_provider_rejected():
    with pytest.raises(ConfigError):
        Settings.from_mapping({"JARVIS_PROVIDER": "ollama"})


def test_bad_url_rejected():
    with pytest.raises(ConfigError):
        Settings.from_mapping({"JARVIS_PROVIDER": "llamacpp", "JARVIS_LLAMACPP_URL": "127.0.0.1:8080"})


def test_non_numeric_timeout_rejected():
    with pytest.raises(ConfigError):
        Settings.from_mapping({"JARVIS_PROVIDER": "llamacpp", "JARVIS_TIMEOUT_SECONDS": "abc"})
