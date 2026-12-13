"""Découpe du texte streamé en phrases, pour lancer la synthèse dès la première phrase."""

from __future__ import annotations

import re

# Une fin de phrase est une ponctuation forte suivie d'un espace ou d'un saut de ligne.
_BOUNDARY = re.compile(r"(?<=[.!?…])\s+|\n+")


class SentenceBuffer:
    def __init__(self, min_chars: int = 12) -> None:
        self.min_chars = min_chars
        self._buffer = ""

    def push(self, text: str) -> list[str]:
        """Ajoute un fragment et renvoie les phrases complètes prêtes à être lues."""
        self._buffer += text
        sentences: list[str] = []
        while True:
            # Première frontière qui laisse un morceau assez long : une phrase trop courte
            # (« Oui. ») est fusionnée avec la suivante pour éviter une lecture hachée.
            for match in _BOUNDARY.finditer(self._buffer):
                candidate = self._buffer[: match.start()].strip()
                if len(candidate) >= self.min_chars:
                    sentences.append(candidate)
                    self._buffer = self._buffer[match.end():]
                    break
            else:
                return sentences

    def flush(self) -> str | None:
        """Renvoie le reste du texte en fin de réponse."""
        rest = self._buffer.strip()
        self._buffer = ""
        return rest or None
