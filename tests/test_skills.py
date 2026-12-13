from datetime import datetime
from pathlib import Path

from jarvis.core.assistant import Assistant
from jarvis.memory.store import MemoryStore
from jarvis.skills import router
from jarvis.skills.base import Skill, SkillRegistry, SkillResult
from jarvis.skills.builtin import build_default_registry, open_url, search_files, time_now


class NoLLM:
    """Fournisseur qui échoue si on l'appelle : prouve qu'une demande n'a pas atteint le modèle."""

    name = "nollm"

    def stream_chat(self, messages):
        raise AssertionError("le modèle ne doit pas être appelé pour cette demande")
        yield  # pragma: no cover


class EchoLLM:
    name = "echo"

    def __init__(self):
        self.calls = 0

    def stream_chat(self, messages):
        self.calls += 1
        yield "réponse du modèle"


def make_assistant(tmp_path, provider=None):
    memory = MemoryStore(tmp_path / "t.db")
    return Assistant(provider or NoLLM(), memory, "SYS", conversation_id="c", skills=build_default_registry()), memory


def test_router_recognises_time_and_date():
    assert router.match("quelle heure est-il ?").skill == "heure"
    assert router.match("on est quel jour aujourd'hui").skill == "heure"


def test_router_ignores_general_questions():
    assert router.match("quelle heure de cuisson pour un rôti ?") is None
    assert router.match("explique-moi la relativité") is None
    assert router.match("quelle est l'heure ?").skill == "heure"


def test_router_app_allowlist_only():
    assert router.match("ouvre le bloc-notes") == router.Route("ouvrir_app", {"app": "bloc-notes"})
    assert router.match("lance Discord") is None  # hors liste blanche : le modèle répond


def test_router_url_requires_http_scheme_in_pattern():
    assert router.match("ouvre https://example.org").skill == "ouvrir_url"
    assert router.match("ouvre example.org") is None


def test_time_message_is_french_and_deterministic():
    result = time_now(datetime(2026, 12, 13, 16, 47))
    assert result.ok
    assert "dimanche 13 décembre 2026" in result.message
    assert "16 h 47" in result.message


def test_open_url_rejects_non_http():
    result = open_url("file:///C:/Windows/system32/calc.exe")
    assert not result.ok


def test_search_files_rejects_path_tricks(tmp_path):
    assert not search_files("../../etc/passwd", root=tmp_path).ok
    assert not search_files("a/b", root=tmp_path).ok


def test_search_files_finds_names_in_root(tmp_path):
    (tmp_path / "rapport-final.txt").write_text("x")
    (tmp_path / "autre.txt").write_text("y")
    result = search_files("rapport", root=tmp_path)
    assert result.ok and "rapport-final.txt" in result.message and "autre" not in result.message


def test_time_question_answered_locally_and_journaled(tmp_path):
    assistant, memory = make_assistant(tmp_path)
    reply = "".join(assistant.ask("quelle heure est-il"))
    assert "il est" in reply
    assert memory.actions()[0][0] == "heure"


def test_close_app_needs_confirmation_then_runs_on_yes(tmp_path, monkeypatch):
    calls = []
    registry = build_default_registry()
    registry._skills["fermer_app"] = Skill(
        "fermer_app", "test", lambda app: (calls.append(app), SkillResult(True, f"{app} fermé"))[1],
        requires_confirmation=True,
    )
    memory = MemoryStore(tmp_path / "t.db")
    assistant = Assistant(NoLLM(), memory, "SYS", conversation_id="c", skills=registry)

    question = "".join(assistant.ask("ferme le bloc-notes"))
    assert "Répondez oui ou non" in question
    assert calls == []

    answer = "".join(assistant.ask("oui"))
    assert answer == "bloc-notes fermé"
    assert calls == ["bloc-notes"]


def test_close_app_cancelled_by_no(tmp_path):
    assistant, _ = make_assistant(tmp_path)
    "".join(assistant.ask("ferme le bloc-notes"))
    assert "annule" in "".join(assistant.ask("non"))


def test_unmatched_request_goes_to_model_and_is_remembered(tmp_path):
    llm = EchoLLM()
    assistant, memory = make_assistant(tmp_path, provider=llm)
    assert "".join(assistant.ask("raconte une blague")) == "réponse du modèle"
    assert llm.calls == 1
    assert [m.role for m in memory.recent("c", 10)] == ["user", "assistant"]


def test_skill_exception_does_not_crash_assistant(tmp_path):
    registry = SkillRegistry()
    registry.register(Skill("heure", "x", lambda: 1 / 0))
    memory = MemoryStore(tmp_path / "t.db")
    assistant = Assistant(NoLLM(), memory, "SYS", conversation_id="c", skills=registry)
    reply = "".join(assistant.ask("quelle heure est-il"))
    assert "Échec inattendu" in reply
