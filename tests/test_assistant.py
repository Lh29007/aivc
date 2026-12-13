from jarvis.ai.base import ChatMessage
from jarvis.core.assistant import Assistant
from jarvis.memory.store import MemoryStore


class FakeProvider:
    name = "fake"

    def __init__(self, chunks, fail=False):
        self.chunks = chunks
        self.fail = fail
        self.received = []

    def stream_chat(self, messages):
        self.received.append(messages)
        for c in self.chunks:
            yield c
        if self.fail:
            raise RuntimeError("coupure")


def test_answer_is_streamed_and_persisted(tmp_path):
    memory = MemoryStore(tmp_path / "t.db")
    provider = FakeProvider(["Oui", " monsieur"])
    assistant = Assistant(provider, memory, system_prompt="SYS", history_turns=10, conversation_id="c1")

    assert "".join(assistant.ask("Bonjour")) == "Oui monsieur"

    stored = memory.recent("c1", 10)
    assert [(m.role, m.content) for m in stored] == [("user", "Bonjour"), ("assistant", "Oui monsieur")]


def test_history_is_sent_with_system_prompt(tmp_path):
    memory = MemoryStore(tmp_path / "t.db")
    memory.add("c1", "user", "premier")
    memory.add("c1", "assistant", "réponse")
    provider = FakeProvider(["ok"])
    assistant = Assistant(provider, memory, system_prompt="SYS", history_turns=10, conversation_id="c1")

    list(assistant.ask("deuxième"))

    sent = provider.received[0]
    assert sent[0] == ChatMessage("system", "SYS")
    assert [m.content for m in sent[1:]] == ["premier", "réponse", "deuxième"]


def test_interrupted_stream_is_not_persisted(tmp_path):
    memory = MemoryStore(tmp_path / "t.db")
    assistant = Assistant(FakeProvider(["partiel"], fail=True), memory, "SYS", conversation_id="c1")

    try:
        list(assistant.ask("question"))
    except RuntimeError:
        pass

    assert memory.recent("c1", 10) == []


def test_empty_message_rejected(tmp_path):
    memory = MemoryStore(tmp_path / "t.db")
    assistant = Assistant(FakeProvider(["x"]), memory, "SYS", conversation_id="c1")
    try:
        list(assistant.ask("   "))
    except ValueError:
        return
    raise AssertionError("Un message vide doit être refusé")
