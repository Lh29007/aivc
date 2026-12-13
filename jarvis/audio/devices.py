"""Entrées et sorties audio matérielles (micro, haut-parleurs) via sounddevice.

Ce module n'est importé que lorsque la voix est activée. Il n'est pas testable
en CI sans matériel : il est couvert par les tests de la logique (voice/session.py)
qui reçoivent des faux micro et faux haut-parleurs.
"""

from __future__ import annotations

import queue
import threading

import numpy as np

from jarvis.audio.detect import FRAME_MS, BargeInDetector, UtteranceDetector

SAMPLE_RATE = 16000
BLOCK_SIZE = SAMPLE_RATE * FRAME_MS // 1000  # 512 échantillons = 32 ms


class Player:
    """Lecture d'un tableau audio, interruptible à tout moment."""

    def __init__(self) -> None:
        self._lock = threading.Lock()

    def play(self, samples: np.ndarray, sample_rate: int) -> None:
        import sounddevice as sd

        if samples.size == 0:
            return
        with self._lock:
            sd.play(samples, sample_rate)
        sd.wait()  # bloque jusqu'à la fin, ou jusqu'à stop()

    def stop(self) -> None:
        import sounddevice as sd

        sd.stop()


class Recorder:
    """Enregistre une phrase, soit jusqu'au silence détecté, soit jusqu'à stop_event."""

    def __init__(self, max_seconds: float = 20.0) -> None:
        self.max_seconds = max_seconds

    def record(self, stop_event: threading.Event, threshold: float = 0.02) -> np.ndarray | None:
        import sounddevice as sd

        frames: queue.Queue[np.ndarray] = queue.Queue()

        def callback(indata, _frames, _time, _status):
            frames.put(indata[:, 0].copy())

        detector = UtteranceDetector(threshold=threshold)
        collected: list[np.ndarray] = []
        total = 0
        max_samples = int(self.max_seconds * SAMPLE_RATE)

        with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                            blocksize=BLOCK_SIZE, callback=callback):
            while not stop_event.is_set() and total < max_samples:
                try:
                    frame = frames.get(timeout=0.2)
                except queue.Empty:
                    continue
                event = detector.feed(frame)
                if detector.active or event:
                    collected.append(frame)
                    total += frame.size
                if event == "end":
                    break

        if not collected:
            return None
        return np.concatenate(collected)


class BargeInMonitor:
    """Écoute le micro pendant la lecture. Appelle on_barge() si l'utilisateur parle."""

    def __init__(self, threshold: float, on_barge) -> None:
        self._threshold = threshold
        self._on_barge = on_barge
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="barge-in", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)

    def _run(self) -> None:
        import sounddevice as sd

        detector = BargeInDetector(threshold=self._threshold)
        try:
            with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", blocksize=BLOCK_SIZE) as stream:
                while not self._stop.is_set():
                    frame, _overflow = stream.read(BLOCK_SIZE)
                    if detector.feed(frame[:, 0]):
                        self._on_barge()
                        return
        except Exception:  # pas de micro disponible : la conversation continue sans barge-in
            return
