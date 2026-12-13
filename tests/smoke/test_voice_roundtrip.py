"""Smoke test voix : synthèse Piper puis reconnaissance Whisper, entièrement en local.

Nécessite le téléchargement des modèles (Hugging Face). Désactivé par défaut ;
activé en CI avec JARVIS_RUN_VOICE_SMOKE=1.
"""

import os
import re
import unicodedata
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("JARVIS_RUN_VOICE_SMOKE") != "1",
    reason="smoke voix désactivé (définir JARVIS_RUN_VOICE_SMOKE=1)",
)


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return re.sub(r"[^a-z ]", "", "".join(c for c in text if not unicodedata.combining(c)))


def test_piper_synthesizes_then_whisper_recognizes(tmp_path):
    model_dir = Path(os.environ.get("JARVIS_MODEL_DIR", tmp_path))
    from jarvis.audio.resample import resample
    from jarvis.speech.models import ensure_piper_voice
    from jarvis.speech.stt import WhisperSTT
    from jarvis.speech.tts import PiperTTS

    model, config = ensure_piper_voice(model_dir)
    tts = PiperTTS(model, config)
    audio = tts.synthesize("Bonjour, je suis Jarvis, votre assistant personnel.")

    assert audio.size > tts.sample_rate  # plus d'une seconde d'audio
    assert float(abs(audio).max()) > 0.01  # signal non silencieux

    stt = WhisperSTT("base", download_root=model_dir / "whisper")
    text = stt.transcribe(resample(audio, tts.sample_rate, 16000))

    assert "bonjour" in _norm(text), f"transcription inattendue : {text!r}"
