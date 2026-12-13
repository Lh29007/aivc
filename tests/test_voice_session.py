
import numpy as np


from jarvis.voice.session import VoiceSession


class FakeAssistant:
    def __init__(self, chunks, delay=0.0):
        self.chunks = chunks
        self.delay = delay

    def ask(self, text):
        for c in self.chunks:
            if self.delay:
                import time
                time.sleep(self.delay)
            yield c


class FakeSTT:
    def __init__(self, texts):
        self.texts = list(texts)

    def transcribe(self, audio, language="fr"):
        return self.texts.pop(0) if self.texts else ""


class FakeTTS:
    sample_rate = 22050

    def synthesize(self, text):
        return np.full(len(text), 0.1, dtype=np.float32)


class FakeRecorder:
    def __init__(self, count):
        self.count = count

    def record(self, stop_event, threshold=0.02):
        self.count -= 1
        return np.zeros(16000, dtype=np.float32) if self.count >= 0 else None


class FakePlayer:
    def __init__(self):
        self.played = []
        self.stopped = 0

    def play(self, samples, sample_rate):
        self.played.append(len(samples))

    def stop(self):
        self.stopped += 1


class ImmediateMonitor:
    """Simule une interruption immédiate de l'utilisateur."""

    def __init__(self, on_barge):
        self.on_barge = on_barge

    def start(self):
        self.on_barge()

    def stop(self):
        pass


class SilentMonitor:
    def __init__(self, on_barge):
        pass

    def start(self):
        pass

    def stop(self):
        pass


def make_session(assistant, monitor_cls, stt_texts=(), player=None, events=None):
    events = events if events is not None else []
    session = VoiceSession(
        assistant=assistant,
        stt=FakeSTT(stt_texts),
        tts=FakeTTS(),
        recorder=FakeRecorder(count=10),
        player=player or FakePlayer(),
        monitor_factory=monitor_cls,
        on_event=lambda k, v: events.append((k, v)),
    )
    return session, events


def test_each_sentence_is_spoken_in_order_without_interruption():
    player = FakePlayer()
    session, events = make_session(FakeAssistant(["Bonjour monsieur. ", "Comment allez-vous aujourd'hui ?"]),
                                   SilentMonitor, player=player)
    interrupted = session.handle_turn("salut")

    assert interrupted is False
    assert len(player.played) == 2
    assert ("answer_done", "Bonjour monsieur. Comment allez-vous aujourd'hui ?") in events


def test_barge_in_stops_playback_and_reports_interruption():
    player = FakePlayer()
    session, events = make_session(FakeAssistant(["Première phrase très longue. ", "Deuxième phrase encore. "], delay=0.05),
                                   ImmediateMonitor, player=player)
    interrupted = session.handle_turn("raconte-moi quelque chose")

    assert interrupted is True
    assert player.stopped >= 1
    assert any(kind == "interrupted" for kind, _ in events)
    assert not any(kind == "answer_done" for kind, _ in events)


def test_hands_free_requires_wake_word():
    player = FakePlayer()
    session, events = make_session(FakeAssistant(["Il est midi. "]), SilentMonitor,
                                   stt_texts=["bonjour tout le monde", "Hey Jarvis, quelle heure est-il ?"],
                                   player=player)
    turns = {"n": 0}
    original = session.handle_turn

    def counting(text):
        turns["n"] += 1
        return original(text)

    session.handle_turn = counting
    stop_after = iter([False, False, True])
    session.run_hands_free(lambda: next(stop_after))

    assert turns["n"] == 1
    assert ("user", "Hey Jarvis, quelle heure est-il ?") in events
