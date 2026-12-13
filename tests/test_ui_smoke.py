import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from jarvis.ui.main_window import MainWindow  # noqa: E402


class FakeAssistant:
    def ask(self, text):
        yield "Bonjour "
        yield "monsieur."


@pytest.fixture(scope="module")
def qt():
    return QApplication.instance() or QApplication([])


def pump_until(qt, predicate, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        qt.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_window_builds_and_voice_button_disabled_without_voice(qt):
    window = MainWindow(FakeAssistant(), voice_factory=None)
    assert window.windowTitle() == "JARVIS"
    assert not window.mic_button.isEnabled()
    window.close()


def test_text_message_is_streamed_into_history(qt):
    window = MainWindow(FakeAssistant(), voice_factory=None)
    window.input.setText("salut")
    window.send_text()
    assert pump_until(qt, lambda: window._chat_worker is None)
    qt.processEvents()
    text = window.history.toPlainText()
    assert "salut" in text
    assert "Bonjour monsieur." in text
    window.close()


def test_error_is_shown_without_crashing(qt):
    class Broken:
        def ask(self, text):
            raise RuntimeError("serveur absent")
            yield  # pragma: no cover

    window = MainWindow(Broken(), voice_factory=None)
    window.input.setText("question")
    window.send_text()
    assert pump_until(qt, lambda: window._chat_worker is None)
    qt.processEvents()
    assert "serveur absent" in window.history.toPlainText()
    window.close()
