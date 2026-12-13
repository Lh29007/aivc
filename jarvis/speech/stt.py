"""Reconnaissance vocale locale avec faster-whisper (CTranslate2, CPU, sans compilation)."""

from __future__ import annotations

from pathlib import Path

import numpy as np


class WhisperSTT:
    def __init__(self, model_size: str = "base", download_root: Path | None = None, threads: int = 4) -> None:
        # Import tardif : les tests et --check n'ont pas besoin du modèle.
        from faster_whisper import WhisperModel

        self._model = WhisperModel(
            model_size,
            device="cpu",
            compute_type="int8",  # rapide et économe sur un Ryzen 5 2500U
            cpu_threads=threads,
            download_root=str(download_root) if download_root else None,
        )

    def transcribe(self, audio: np.ndarray, language: str = "fr") -> str:
        """audio : float32 mono à 16 kHz."""
        if audio.size == 0:
            return ""
        segments, _info = self._model.transcribe(
            audio.astype(np.float32),
            language=language,
            beam_size=1,  # plus rapide ; la qualité reste suffisante pour des commandes
            vad_filter=True,
        )
        return " ".join(segment.text.strip() for segment in segments).strip()
