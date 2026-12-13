"""Détection de parole par énergie (RMS). Module pur : aucune dépendance audio.

- UtteranceDetector : détecte le début et la fin d'une phrase de l'utilisateur.
- BargeInDetector   : détecte une voix qui interrompt Jarvis pendant qu'il parle.

Les deux exigent plusieurs trames consécutives au-dessus du seuil, ce qui évite
la plupart des faux positifs (bruit ponctuel, clic de souris).
"""

from __future__ import annotations

import numpy as np

FRAME_MS = 32  # durée d'une trame en millisecondes (512 échantillons à 16 kHz)


def rms(frame: np.ndarray) -> float:
    if frame.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(frame.astype(np.float32)))))


class UtteranceDetector:
    """Renvoie "start", "end" ou "" pour chaque trame."""

    def __init__(self, threshold: float = 0.02, min_speech_frames: int = 3, end_silence_frames: int = 25) -> None:
        self.threshold = threshold
        self.min_speech_frames = min_speech_frames
        self.end_silence_frames = end_silence_frames
        self._speech_run = 0
        self._silence_run = 0
        self._active = False

    @property
    def active(self) -> bool:
        return self._active

    def feed(self, frame: np.ndarray) -> str:
        loud = rms(frame) >= self.threshold
        if not self._active:
            self._speech_run = self._speech_run + 1 if loud else 0
            if self._speech_run >= self.min_speech_frames:
                self._active = True
                self._silence_run = 0
                return "start"
            return ""

        self._silence_run = 0 if loud else self._silence_run + 1
        if self._silence_run >= self.end_silence_frames:
            self.reset()
            return "end"
        return ""

    def reset(self) -> None:
        self._speech_run = 0
        self._silence_run = 0
        self._active = False


class BargeInDetector:
    """Renvoie True dès qu'une voix suffisamment forte dure assez longtemps."""

    def __init__(self, threshold: float = 0.08, min_frames: int = 6) -> None:
        self.threshold = threshold
        self.min_frames = min_frames
        self._run = 0

    def feed(self, frame: np.ndarray) -> bool:
        self._run = self._run + 1 if rms(frame) >= self.threshold else 0
        return self._run >= self.min_frames

    def reset(self) -> None:
        self._run = 0
