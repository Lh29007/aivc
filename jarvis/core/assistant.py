"""Logique de conversation indépendante de l'interface graphique."""

from __future__ import annotations

import uuid
from collections.abc import Iterator

from jarvis.ai.base import ChatMessage, ChatProvider
from jarvis.memory.store import MemoryStore


class Assistant:
    def __init__(
        self,
        provider: ChatProvider,
        memory: MemoryStore,
        system_prompt: str,
        history_turns: int = 20,
        conversation_id: str | None = None,
    ) -> None:
        self.provider = provider
        self.memory = memory
        self.system_prompt = system_prompt
        self.history_turns = history_turns
        self.conversation_id = conversation_id or str(uuid.uuid4())

    def ask(self, user_text: str) -> Iterator[str]:
        """Envoie une question et diffuse la réponse. La réponse complète est mémorisée à la fin."""
        text = user_text.strip()
        if not text:
            raise ValueError("Le message est vide.")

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
