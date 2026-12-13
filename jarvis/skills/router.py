"""Routage local des demandes vers les compétences, sans appel au modèle.

Seules des phrases reconnues par ces règles déclenchent une compétence. Le reste
part vers le modèle de langage. Aucun texte généré par le modèle n'est exécuté.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Route:
    skill: str
    kwargs: dict[str, Any] = field(default_factory=dict)


CONFIRM = {"oui", "ok", "d'accord", "confirme", "confirmer"}
DENY = {"non", "annule", "annuler"}

_RULES: list[tuple[re.Pattern[str], str, dict[str, Any]]] = [
    # Ancrées : une question libre (« quelle heure de cuisson… ») reste pour le modèle.
    (re.compile(r"^(?:jarvis[,\s]+)?(?:quelle heure(?: est-il| il est)?|quelle est l'heure|il est quelle heure|"
                r"quelle date(?: sommes-nous)?|on est quel jour(?: aujourd'hui)?|quel jour sommes-nous)\s*\??$", re.I),
     "heure", {}),
    (re.compile(r"^(?:jarvis[,\s]+)?(?:infos? syst[eè]me|[eé]tat du syst[eè]me)\s*\??$", re.I), "systeme", {}),
    (re.compile(r"^(?:augmente|monte) le volume$", re.I), "volume", {"direction": "monte"}),
    (re.compile(r"^(?:baisse) le volume$", re.I), "volume", {"direction": "baisse"}),
    (re.compile(r"^(?:coupe|rétablis) le son$", re.I), "volume", {"direction": "coupe"}),
]
_OPEN_APP = re.compile(r"^(?:ouvre|lance|démarre)\s+(?:le |la |l')?(?P<app>.+?)\s*$", re.I)
_CLOSE_APP = re.compile(r"^ferme\s+(?:le |la |l')?(?P<app>.+?)\s*$", re.I)
_OPEN_URL = re.compile(r"^(?:ouvre|va sur)\s+(?:le site\s+)?(?P<url>https?://\S+)\s*$", re.I)
_SEARCH = re.compile(r"^cherche\s+(?:le |les )?(?:fichier|fichiers)\s+(?P<q>.+?)\s*$", re.I)

APP_NAMES = {"bloc-notes": "bloc-notes", "bloc notes": "bloc-notes", "notepad": "bloc-notes",
             "calculatrice": "calculatrice", "calc": "calculatrice",
             "paint": "paint", "explorateur": "explorateur"}


def match(text: str) -> Route | None:
    text = text.strip()
    for pattern, skill, kwargs in _RULES:
        if pattern.search(text):
            return Route(skill, dict(kwargs))

    if (m := _OPEN_URL.match(text)):
        return Route("ouvrir_url", {"url": m.group("url")})
    if (m := _SEARCH.match(text)):
        return Route("chercher_fichier", {"query": m.group("q")})
    if (m := _CLOSE_APP.match(text)):
        app = APP_NAMES.get(m.group("app").strip().lower())
        return Route("fermer_app", {"app": app}) if app else None
    if (m := _OPEN_APP.match(text)):
        app = APP_NAMES.get(m.group("app").strip().lower())
        return Route("ouvrir_app", {"app": app}) if app else None
    return None


def is_confirmation(text: str) -> bool | None:
    word = text.strip().lower().rstrip(".!")
    if word in CONFIRM:
        return True
    if word in DENY:
        return False
    return None
