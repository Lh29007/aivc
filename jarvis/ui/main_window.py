"""Interface graphique JARVIS (PySide6) : fenêtre sombre, orbe d'état, historique, saisie."""

from __future__ import annotations

from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QRadialGradient
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

STATE_COLORS = {
    "idle": "#1d6fa3",
    "listening": "#00e5ff",
    "transcribing": "#33c3ff",
    "thinking": "#7a8cff",
    "speaking": "#00ffd0",
    "error": "#ff5470",
}

STYLE = """
QMainWindow, QWidget#root { background: #050914; }
QLabel { color: #9fd8ff; font-family: 'Segoe UI', sans-serif; }
QLabel#title { color: #00e5ff; font-size: 22px; letter-spacing: 6px; font-weight: 600; }
QTextEdit { background: #0b1427; color: #d8f1ff; border: 1px solid #13335a;
            border-radius: 8px; padding: 10px; font-size: 14px; }
QLineEdit { background: #0b1427; color: #d8f1ff; border: 1px solid #13335a;
            border-radius: 8px; padding: 8px; font-size: 14px; }
QPushButton { background: #0f2544; color: #00e5ff; border: 1px solid #1d4f80;
              border-radius: 8px; padding: 8px 14px; }
QPushButton:hover { background: #163764; }
QPushButton:checked { background: #00606e; color: #e0ffff; }
QLabel#indicator { color: #557799; font-size: 12px; }
"""


class Orb(QWidget):
    """Cercle central animé dont la couleur reflète l'état de JARVIS."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumSize(220, 220)
        self._state = "idle"
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(40)

    def set_state(self, state: str) -> None:
        self._state = state if state in STATE_COLORS else "idle"
        self.update()

    def _tick(self) -> None:
        self._phase = (self._phase + 0.06) % 6.283
        self.update()

    def paintEvent(self, _event) -> None:
        import math

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height())
        cx, cy = self.width() / 2, self.height() / 2
        pulse = 1.0 + 0.04 * math.sin(self._phase * (3 if self._state != "idle" else 1))
        radius = side * 0.36 * pulse

        color = QColor(STATE_COLORS[self._state])
        gradient = QRadialGradient(cx, cy, radius * 1.4)
        glow = QColor(color)
        glow.setAlpha(70)
        gradient.setColorAt(0.0, color)
        gradient.setColorAt(0.6, glow)
        gradient.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawEllipse(cx - radius * 1.4, cy - radius * 1.4, radius * 2.8, radius * 2.8)
        painter.setBrush(color)
        painter.drawEllipse(cx - radius, cy - radius, radius * 2, radius * 2)
        painter.end()


class ChatWorker(QThread):
    chunk = Signal(str)
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, assistant, text: str) -> None:
        super().__init__()
        self._assistant = assistant
        self._text = text

    def run(self) -> None:
        parts: list[str] = []
        try:
            for piece in self._assistant.ask(self._text):
                parts.append(piece)
                self.chunk.emit(piece)
            self.finished_ok.emit("".join(parts))
        except Exception as exc:  # toute erreur réseau ou fournisseur reste affichée, sans fermer l'app
            self.failed.emit(str(exc))


class VoiceWorker(QThread):
    """Fait tourner la boucle vocale hors du thread graphique.

    Les événements de la session passent par le signal `event` : Qt les livre
    automatiquement dans le thread de l'interface, ce qui est le seul accès sûr.
    """

    event = Signal(str, str)
    failed = Signal(str)

    def __init__(self, factory) -> None:
        super().__init__()
        self._factory = factory  # charge les modèles ici, pas dans le thread graphique
        self._session = None
        self._running = True

    def run(self) -> None:
        try:
            self.event.emit("state", "loading")
            self._session = self._factory(self.event.emit)
            if self._running:
                self._session.run_hands_free(lambda: not self._running)
        except Exception as exc:  # modèle absent, périphérique manquant…
            self.failed.emit(str(exc))
        finally:
            self.event.emit("state", "idle")

    def stop(self) -> None:
        self._running = False
        if self._session is not None:
            self._session.stop_listening()


class MainWindow(QMainWindow):
    def __init__(self, assistant, voice_factory=None) -> None:
        super().__init__()
        self.setWindowTitle("JARVIS")
        self.resize(900, 680)
        self._assistant = assistant
        self._voice_factory = voice_factory
        self._voice_worker: VoiceWorker | None = None
        self._chat_worker: ChatWorker | None = None
        self._answer_open = False

        root = QWidget()
        root.setObjectName("root")
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 20, 24, 20)

        title = QLabel("JARVIS")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        self.orb = Orb()
        layout.addWidget(self.orb, alignment=Qt.AlignmentFlag.AlignCenter)

        indicators = QHBoxLayout()
        self.mic_label = QLabel("Micro : désactivé")
        self.ai_label = QLabel("IA : prête")
        self.tts_label = QLabel("Voix : inactive")
        for label in (self.mic_label, self.ai_label, self.tts_label):
            label.setObjectName("indicator")
            indicators.addWidget(label)
        layout.addLayout(indicators)

        self.history = QTextEdit()
        self.history.setReadOnly(True)
        layout.addWidget(self.history, stretch=1)

        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Écrire à JARVIS…")
        self.input.returnPressed.connect(self.send_text)
        self.send_button = QPushButton("Envoyer")
        self.send_button.clicked.connect(self.send_text)
        self.mic_button = QPushButton("Mains libres")
        self.mic_button.setCheckable(True)
        self.mic_button.toggled.connect(self.toggle_voice)
        self.mic_button.setEnabled(voice_factory is not None)
        if voice_factory is None:
            self.mic_button.setToolTip("Voix désactivée : JARVIS_VOICE_ENABLED=1 dans .env")
        for widget in (self.input, self.send_button, self.mic_button):
            row.addWidget(widget)
        layout.addLayout(row)

        self.setCentralWidget(root)
        self.setStyleSheet(STYLE)
        self.set_state("idle")

    # --- état -----------------------------------------------------------------

    def set_state(self, state: str) -> None:
        self.orb.set_state(state)
        self.mic_label.setText(f"Micro : {'actif' if self._voice_worker else 'désactivé'}")
        self.tts_label.setText(f"Voix : {'en lecture' if state == 'speaking' else 'inactive' if not self._voice_worker else 'en attente'}")
        self.ai_label.setText("IA : en réflexion" if state == "thinking" else "IA : prête")

    def _append(self, who: str, text: str) -> None:
        self.history.append(f"<b style='color:#00e5ff'>{who}</b> : {text}")

    # --- texte ------------------------------------------------------------------

    def send_text(self) -> None:
        text = self.input.text().strip()
        if not text or self._chat_worker is not None:
            return
        self.input.clear()
        self._append("Vous", text.replace("<", "&lt;"))
        self._append("JARVIS", "")
        self.set_state("thinking")
        self._chat_worker = ChatWorker(self._assistant, text)
        self._chat_worker.chunk.connect(self._on_chunk)
        self._chat_worker.finished_ok.connect(self._on_chat_done)
        self._chat_worker.failed.connect(self._on_chat_failed)
        self._chat_worker.start()

    def _on_chunk(self, piece: str) -> None:
        cursor = self.history.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(piece)
        self.history.ensureCursorVisible()

    def _on_chat_done(self, _answer: str) -> None:
        self._chat_worker = None
        self.set_state("idle")

    def _on_chat_failed(self, message: str) -> None:
        self._chat_worker = None
        self._append("Erreur", message.replace("<", "&lt;"))
        self.set_state("error")

    # --- voix -------------------------------------------------------------------

    def toggle_voice(self, enabled: bool) -> None:
        if enabled and self._voice_worker is None and self._voice_factory is not None:
            worker = VoiceWorker(self._voice_factory)
            worker.event.connect(self._on_voice_event)
            worker.failed.connect(self._on_voice_failed)
            self._voice_worker = worker
            worker.start()
        elif not enabled and self._voice_worker is not None:
            self._voice_worker.stop()
            self._voice_worker.wait(5000)
            self._voice_worker = None
        self.set_state("idle")

    def _on_voice_failed(self, message: str) -> None:
        self._append("Erreur", f"Voix indisponible : {message}")
        self.mic_button.setChecked(False)
        self._voice_worker = None
        self.set_state("error")

    def _on_voice_event(self, kind: str, value: str) -> None:
        if kind == "state":
            self.set_state(value)
        elif kind == "user":
            self._answer_open = False
            self._append("Vous", value.replace("<", "&lt;"))
        elif kind == "chunk":
            if not self._answer_open:
                self._answer_open = True
                self._append("JARVIS", "")
            self._on_chunk(value)
        elif kind in ("answer_done", "interrupted"):
            self._answer_open = False
            self.set_state("idle")

    def closeEvent(self, event) -> None:
        if self._voice_worker is not None:
            self._voice_worker.stop()
            self._voice_worker.wait(5000)
        super().closeEvent(event)
