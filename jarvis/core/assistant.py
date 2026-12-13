"""Logique de conversation indépendante de l'interface graphique.

Ordre de traitement d'un message :
1. confirmation en attente (action destructive) ;
2. routage local vers une compétence Windows ;
3. sinon, le modèle de langage (streaming).
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator

from jarvis.ai.base import ChatMessage, ChatProvider
from jarvis.memory.store import MemoryStore
from jarvis.skills import router
from jarvis.skills.base import SkillRegistry, SkillResult


class Assistant:
    def __init__(
        self,
        provider: ChatProvider,
        memory: MemoryStore,
        system_prompt: str,
        history_turns: int = 20,
        conversation_id: str | None = None,
        skills: SkillRegistry | None = None,
    ) -> None:
        self.provider = provider
        self.memory = memory
        self.system_prompt = system_prompt
        self.history_turns = history_turns
        self.conversation_id = conversation_id or str(uuid.uuid4())
        self.skills = skills
        self._pending: router.Route | None = None

    def ask(self, user_text: str) -> Iterator[str]:
        """Envoie une demande et diffuse la réponse. La réponse complète est mémorisée à la fin."""
        text = user_text.strip()
        if not text:
            raise ValueError("Le message est vide.")

        reply = self._handle_skill(text) if self.skills is not None else None
        if reply is not None:
            self.memory.add(self.conversation_id, "user", text)
            self.memory.add(self.conversation_id, "assistant", reply)
            yield reply
            return

        history = self.memory.recent(self.conversation_id, self.history_turns)
        messages = [ChatMessage("system", self.system_prompt), *history, ChatMessage("user", text)]

        chunks: list[str] = []
        for chunk in self.provider.stream_chat(messages):
            chunks.append(chunk)
            yield chunk

        # La question et la réponse ne sont enregistrées que si le flux est allé à son terme.
        answer = "".join(chunks)
        self.memory.add(self.conversation_id, "user", text)
        if answer:
            self.memory.add(self.conversation_id, "assistant", answer)

    # --- compétences --------------------------------------------------------

    def _handle_skill(self, text: str) -> str | None:
        if self._pending is not None:
            decision = router.is_confirmation(text)
            route, self._pending = self._pending, None
            if decision is True:
                return self._execute(route)
            if decision is False:
                return "D'accord, j'annule."
            # Autre demande : la confirmation en attente est abandonnée, on traite le nouveau message.

        route = router.match(text)
        if route is None:
            return None
        if self.skills.get(route.skill).requires_confirmation:
            self._pending = route
            target = route.kwargs.get("app", "")
            return f"Voulez-vous vraiment fermer {target} ? Répondez oui ou non."
        return self._execute(route)

    def _execute(self, route: router.Route) -> str:
        try:
            result: SkillResult = self.skills.run(route.skill, **route.kwargs)
        except Exception as exc:  # une compétence ne doit jamais faire tomber l'assistant
            result = SkillResult(False, f"Échec inattendu : {exc}")
        self.memory.log_action(route.skill, route.kwargs, result.ok, result.message)
        return result.message
