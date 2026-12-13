"""Assemblage des composants à partir de la configuration."""

from __future__ import annotations

from collections.abc import Callable

from jarvis.ai.factory import build_provider
from jarvis.config.settings import Settings
from jarvis.core.assistant import Assistant
from jarvis.memory.store import MemoryStore
from jarvis.skills.builtin import build_default_registry


def build_assistant(settings: Settings) -> Assistant:
    memory = MemoryStore(settings.db_path)
    provider = build_provider(settings.provider, timeout_seconds=settings.timeout_seconds)
    return Assistant(
        provider=provider,
        memory=memory,
        system_prompt=settings.system_prompt,
        history_turns=settings.history_turns,
        skills=build_default_registry(),
    )


def build_voice_factory(settings: Settings, assistant: Assistant) -> Callable | None:
    """Renvoie une fabrique de session vocale, ou None si la voix est désactivée.

    La fabrique charge les modèles (téléchargement au premier usage) : elle doit être
    appelée hors du thread graphique.
    """
    if not settings.voice.enabled:
        return None

    def factory(on_event):
        from jarvis.audio.devices import BargeInMonitor, Player, Recorder
        from jarvis.speech.models import ensure_piper_voice
        from jarvis.speech.stt import WhisperSTT
        from jarvis.speech.tts import PiperTTS
        from jarvis.voice.session import VoiceSession

        model_path, config_path = ensure_piper_voice(settings.voice.model_dir)
        stt = WhisperSTT(settings.voice.stt_model, download_root=settings.voice.model_dir / "whisper")
        tts = PiperTTS(model_path, config_path, speed=settings.voice.tts_speed)
        threshold = settings.voice.barge_in_threshold
        return VoiceSession(
            assistant=assistant,
            stt=stt,
            tts=tts,
            recorder=Recorder(),
            player=Player(),
            monitor_factory=lambda on_barge: BargeInMonitor(threshold, on_barge),
            on_event=on_event,
        )

    return factory
