"""Activation par mot-clé « Hey Jarvis » appliquée au texte transcrit.

Limite connue : la détection se fait sur la transcription d'une phrase complète,
et non avec un modèle dédié de détection de mot-clé. Cela coûte davantage de CPU
qu'un détecteur spécialisé, mais ne demande aucun modèle supplémentaire.
"""

from __future__ import annotations

import re

_WAKE = re.compile(r"^\s*(?:hey|hé|ok|salut|dis)?[\s,.!?'-]*jarvis\b[\s,.!?:;-]*", re.IGNORECASE)


def strip_wake_word(text: str) -> tuple[bool, str]:
    """Renvoie (activé, commande). « Hey Jarvis, quelle heure est-il ? » -> (True, « quelle heure est-il ? »)."""
    match = _WAKE.match(text)
    if match is None:
        return False, text.strip()
    return True, text[match.end():].strip()
