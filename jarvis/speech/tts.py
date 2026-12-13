"""Synthèse vocale locale avec Piper (ONNX, CPU, sans compilation)."""

from __future__ import annotations

from pathlib import Path

import numpy as np


class PiperTTS:
    def __init__(self, model_path: Path, config_path: Path, speed: float = 1.0) -> None:
        from piper_tts import PiperVoice
        from piper_tts.config import SynthesisConfig

        self._voice = PiperVoice.load(str(model_path), config_path=str(config_path))
        # length_scale est l'inverse de la vitesse : plus grand = plus lent.
        self._syn_config = SynthesisConfig(length_scale=1.0 / speed)
        self.sample_rate: int = self._voice.config.sample_rate

    def synthesize(self, text: str) -> np.ndarray:
        """Renvoie l'audio float32 mono de la phrase. Tableau vide si le texte est vide."""
        text = text.strip()
        if not text:
            return np.zeros(0, dtype=np.float32)
        parts = [
            chunk.audio_float_array.astype(np.float32)
            for chunk in self._voice.synthesize(text, syn_config=self._syn_config)
        ]
        return np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32)
