"""Session vocale : écoute, compréhension, réponse lue, interruption (barge-in).

Tous les composants audio (micro, lecteur, moniteur d'interruption, STT, TTS)
sont injectés : la logique est ainsi testable sans matériel.
"""

from __future__ import annotations

import queue
import threading
from collections.abc import Callable
from typing import Protocol

import numpy as np

from jarvis.audio.sentences import SentenceBuffer
from jarvis.audio.wake import strip_wake_word

Event = Callable[[str, str], None]  # (type, valeur)


class Transcriber(Protocol):
    def transcribe(self, audio: np.ndarray, language: str = "fr") -> str: ...


class Speaker(Protocol):
    sample_rate: int

    def synthesize(self, text: str) -> np.ndarray: ...


class Recorder(Protocol):
    def record(self, stop_event: threading.Event, threshold: float = 0.02) -> np.ndarray | None: ...


class Player(Protocol):
    def play(self, samples: np.ndarray, sample_rate: int) -> None: ...
    def stop(self) -> None: ...


class Monitor(Protocol):
    def start(self) -> None: ...
    def stop(self) -> None: ...


class VoiceSession:
    def __init__(
        self,
        assistant,
        stt: Transcriber,
        tts: Speaker,
        recorder: Recorder,
        player: Player,
        monitor_factory: Callable[[Callable[[], None]], Monitor],
        on_event: Event | None = None,
    ) -> None:
        self.assistant = assistant
        self.stt = stt
        self.tts = tts
        self.recorder = recorder
        self.player = player
        self.monitor_factory = monitor_factory
        self._emit = on_event or (lambda _kind, _value: None)
        self._stop_listening = threading.Event()

    # --- écoute -------------------------------------------------------------

    def listen_once(self) -> str:
        """Enregistre une phrase et la transcrit. Chaîne vide si rien de compréhensible."""
        self._emit("state", "listening")
        audio = self.recorder.record(self._stop_listening)
        if audio is None:
            return ""
        self._emit("state", "transcribing")
        text = self.stt.transcribe(audio)
        if text:
            self._emit("user", text)
        return text

    def run_hands_free(self, should_stop: Callable[[], bool]) -> None:
        """Boucle mains libres : attend « Hey Jarvis », puis répond.

        Après une interruption (barge-in), la phrase suivante est prise sans mot-clé,
        car l'utilisateur est déjà dans la conversation.
        """
        conversation_open = False
        while not should_stop():
            text = self.listen_once()
            if not text:
                continue
            if conversation_open:
                command = text
            else:
                activated, command = strip_wake_word(text)
                if not activated:
                    continue
                if not command:
                    command = self.listen_once()
                    if not command:
                        continue
            interrupted = self.handle_turn(command)
            conversation_open = interrupted
            if should_stop():
                break
        self._emit("state", "idle")

    def stop_listening(self) -> None:
        self._stop_listening.set()

    # --- réponse ------------------------------------------------------------

    def handle_turn(self, user_text: str) -> bool:
        """Répond à la question et la lit. Renvoie True si l'utilisateur a interrompu."""
        barged = threading.Event()
        cancel = threading.Event()
        speech_queue: queue.Queue[str | None] = queue.Queue()

        def on_barge() -> None:
            barged.set()
            cancel.set()
            self._drain(speech_queue)
            self.player.stop()

        monitor = self.monitor_factory(on_barge)
        speaker = threading.Thread(
            target=self._speaker_loop, args=(speech_queue, cancel), name="speaker", daemon=True
        )

        self._emit("state", "thinking")
        buffer = SentenceBuffer()
        answer_parts: list[str] = []
        monitor.start()
        speaker.start()
        try:
            for chunk in self.assistant.ask(user_text):
                if cancel.is_set():
                    break
                answer_parts.append(chunk)
                self._emit("chunk", chunk)
                for sentence in buffer.push(chunk):
                    speech_queue.put(sentence)
            if not cancel.is_set():
                tail = buffer.flush()
                if tail:
                    speech_queue.put(tail)
        finally:
            speech_queue.put(None)
            monitor.stop()
            if barged.is_set():
                self.player.stop()
            speaker.join(timeout=30)

        if barged.is_set():
            self._emit("interrupted", "".join(answer_parts))
        else:
            self._emit("answer_done", "".join(answer_parts))
        return barged.is_set()

    def _speaker_loop(self, speech_queue: queue.Queue, cancel: threading.Event) -> None:
        while True:
            sentence = speech_queue.get()
            if sentence is None:
                return
            if cancel.is_set():
                continue
            self._emit("state", "speaking")
            audio = self.tts.synthesize(sentence)
            if cancel.is_set():
                continue
            self.player.play(audio, self.tts.sample_rate)

    @staticmethod
    def _drain(q: queue.Queue) -> None:
        while True:
            try:
                q.get_nowait()
            except queue.Empty:
                return
