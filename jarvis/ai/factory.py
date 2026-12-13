"""Création du fournisseur actif à partir de la configuration."""

from __future__ import annotations

from jarvis.ai.base import ChatProvider
from jarvis.ai.openai_compatible import OpenAICompatibleProvider
from jarvis.config.settings import ProviderSettings


def build_provider(settings: ProviderSettings, timeout_seconds: float = 60.0) -> ChatProvider:
    # OpenRouter et llama.cpp parlent le même protocole (chat/completions + SSE).
    # Un futur fournisseur différent ajoute une branche ici sans toucher au reste.
    if settings.name in ("openrouter", "llamacpp"):
        return OpenAICompatibleProvider(
            name=settings.name,
            base_url=settings.base_url,
            model=settings.model,
            api_key=settings.api_key,
            timeout_seconds=timeout_seconds,
        )
    raise ValueError(f"Fournisseur inconnu : {settings.name}")
