import os
import subprocess
import sys
from pathlib import Path

from jarvis.config.settings import Settings

ROOT = Path(__file__).resolve().parents[1]


def test_voice_defaults_are_off():
    s = Settings.from_mapping({"JARVIS_PROVIDER": "llamacpp"})
    assert s.voice.enabled is False
    assert s.voice.stt_model == "base"


def test_voice_flags_parsed():
    s = Settings.from_mapping({"JARVIS_PROVIDER": "llamacpp", "JARVIS_VOICE_ENABLED": "1", "JARVIS_TTS_SPEED": "1.2"})
    assert s.voice.enabled is True
    assert s.voice.tts_speed == 1.2


def test_speed_out_of_range_rejected():
    import pytest
    from jarvis.config.settings import ConfigError

    with pytest.raises(ConfigError):
        Settings.from_mapping({"JARVIS_PROVIDER": "llamacpp", "JARVIS_TTS_SPEED": "5"})


def test_cli_check_runs_without_network_or_audio(tmp_path):
    env = {
        **os.environ,
        "JARVIS_PROVIDER": "llamacpp",
        "JARVIS_DB_PATH": str(tmp_path / "jarvis.db"),
        "PYTHONPATH": str(ROOT),
    }
    result = subprocess.run(
        [sys.executable, "-m", "jarvis", "--check"],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert "Configuration OK" in result.stdout
    assert (tmp_path / "jarvis.db").exists()
