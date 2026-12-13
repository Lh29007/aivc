"""Contrat commun des fournisseurs de modèles de langage."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ChatMessage:
    role: str  # "system" | "user" | "assistant"
    content: str


class ProviderError(RuntimeError):
    """Erreur renvoyée par un fournisseur (réseau, authentification, format)."""


class ChatProvider(Protocol):
    name: str

    def stream_chat(self, messages: list[ChatMessage]) -> Iterator[str]:
        """Renvoie les fragments de texte de la réponse au fur et à mesure."""
        ...
