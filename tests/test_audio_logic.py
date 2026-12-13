import numpy as np

from jarvis.audio.detect import BargeInDetector, UtteranceDetector, rms
from jarvis.audio.sentences import SentenceBuffer
from jarvis.audio.wake import strip_wake_word

LOUD = np.full(512, 0.3, dtype=np.float32)
QUIET = np.zeros(512, dtype=np.float32)


def test_rms_of_silence_is_zero():
    assert rms(QUIET) == 0.0
    assert abs(rms(LOUD) - 0.3) < 1e-6


def test_utterance_starts_then_ends_after_silence():
    d = UtteranceDetector(threshold=0.1, min_speech_frames=3, end_silence_frames=4)
    events = [d.feed(LOUD) for _ in range(3)]
    assert events == ["", "", "start"]
    assert [d.feed(QUIET) for _ in range(3)] == ["", "", ""]
    assert d.feed(QUIET) == "end"
    assert not d.active


def test_single_click_does_not_start_utterance():
    d = UtteranceDetector(threshold=0.1, min_speech_frames=3)
    assert [d.feed(LOUD), d.feed(QUIET), d.feed(LOUD)] == ["", "", ""]


def test_barge_in_needs_consecutive_frames():
    b = BargeInDetector(threshold=0.1, min_frames=3)
    assert [b.feed(LOUD), b.feed(LOUD), b.feed(QUIET), b.feed(LOUD)] == [False, False, False, False]
    b.reset()
    assert [b.feed(LOUD), b.feed(LOUD), b.feed(LOUD)] == [False, False, True]


def test_sentence_buffer_emits_complete_sentences_only():
    sb = SentenceBuffer(min_chars=5)
    out = []
    for piece in ["Bonjour à tous. Je", " suis Jarvis", ", votre assistant. Co", "mment"]:
        out += sb.push(piece)
    assert out == ["Bonjour à tous.", "Je suis Jarvis, votre assistant."]
    assert sb.flush() == "Comment"


def test_sentence_buffer_waits_for_short_fragment():
    sb = SentenceBuffer(min_chars=12)
    assert sb.push("Oui. Très bien") == []
    assert sb.push(" merci. ") == ["Oui. Très bien merci."]


def test_wake_word_variants():
    assert strip_wake_word("Hey Jarvis, quelle heure est-il ?") == (True, "quelle heure est-il ?")
    assert strip_wake_word("jarvis ouvre le bloc-notes") == (True, "ouvre le bloc-notes")
    assert strip_wake_word("Jarvis") == (True, "")
    assert strip_wake_word("bonjour tout le monde") == (False, "bonjour tout le monde")
