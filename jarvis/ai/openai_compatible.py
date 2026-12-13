"""Client streaming pour toute API compatible OpenAI.

Utilisé par OpenRouter (cloud) et par llama-server de llama.cpp (local).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator

import httpx

from jarvis.ai.base import ChatMessage, ProviderError


def parse_sse_lines(lines: Iterable[str]) -> Iterator[str]:
    """Extrait le texte des événements SSE « data: {...} » d'une réponse streaming."""
    for raw in lines:
        line = raw.strip()
        if not line or not line.startswith("data:"):
            continue
        payload = line[len("data:"):].strip()
        if payload == "[DONE]":
            return
        try:
            event = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise ProviderError(f"Événement streaming illisible : {payload[:120]}") from exc
        if "error" in event:
            message = event["error"].get("message", "erreur inconnue") if isinstance(event["error"], dict) else event["error"]
            raise ProviderError(f"Erreur du fournisseur : {message}")
        for choice in event.get("choices", []):
            delta = choice.get("delta") or {}
            content = delta.get("content")
            if content:
                yield content


class OpenAICompatibleProvider:
    def __init__(
        self,
        name: str,
        base_url: str,
        model: str,
        api_key: str = "",
        timeout_seconds: float = 60.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._headers = {"Content-Type": "application/json"}
        if api_key:
            self._headers["Authorization"] = f"Bearer {api_key}"
        if name == "openrouter":
            self._headers["X-Title"] = "JARVIS"
        self._client = client or httpx.Client(timeout=timeout_seconds)

    def stream_chat(self, messages: list[ChatMessage]) -> Iterator[str]:
        body = {
            "model": self.model,
            "stream": True,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
        }
        url = f"{self.base_url}/chat/completions"
        try:
            with self._client.stream("POST", url, json=body, headers=self._headers) as response:
                if response.status_code >= 400:
                    detail = response.read().decode("utf-8", errors="replace")[:300]
                    raise ProviderError(f"{self.name} a répondu HTTP {response.status_code} : {detail}")
                yield from parse_sse_lines(response.iter_lines())
        except httpx.TimeoutException as exc:
            raise ProviderError(f"{self.name} n'a pas répondu à temps.") from exc
        except httpx.ConnectError as exc:
            raise ProviderError(
                f"Impossible de joindre {self.name} sur {self.base_url}. "
                "Vérifier la connexion, ou que llama-server (llama.cpp) est lancé."
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"Erreur réseau avec {self.name} : {exc}") from exc
