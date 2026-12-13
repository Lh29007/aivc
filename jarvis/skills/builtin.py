"""Compétences intégrées. Toutes les cibles (applications, sites, dossiers) sont fixes ou validées."""

from __future__ import annotations

import ctypes
import os
import platform
import re
import shutil
import subprocess
import time
import webbrowser
from datetime import datetime
from pathlib import Path

from jarvis.skills.base import Skill, SkillRegistry, SkillResult

# Applications ouvrables : nom affiché -> exécutable Windows (lancé sans shell).
APPS: dict[str, str] = {
    "bloc-notes": "notepad.exe",
    "calculatrice": "calc.exe",
    "paint": "mspaint.exe",
    "explorateur": "explorer.exe",
}

# Applications fermables : nom -> image de processus. Action destructive : confirmation requise.
CLOSABLE: dict[str, str] = {
    "bloc-notes": "notepad.exe",
    "calculatrice": "CalculatorApp.exe",
    "paint": "mspaint.exe",
}

_URL = re.compile(r"^https?://[^\s]+$")
_SAFE_QUERY = re.compile(r"^[\w .'-]{1,80}$", re.UNICODE)
_DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"]
_VK_VOLUME_MUTE, _VK_VOLUME_DOWN, _VK_VOLUME_UP = 0xAD, 0xAE, 0xAF
_IS_WINDOWS = platform.system() == "Windows"


def _unavailable() -> SkillResult:
    return SkillResult(False, "Cette action n'est disponible que sous Windows.")


def time_now(now: datetime | None = None) -> SkillResult:
    now = now or datetime.now()
    return SkillResult(True, f"Nous sommes le {_DAYS[now.weekday()]} {now.day} {_MONTHS[now.month - 1]} {now.year}, "
                             f"il est {now:%H} h {now:%M}.")


def open_app(app: str) -> SkillResult:
    exe = APPS.get(app.strip().lower())
    if exe is None:
        return SkillResult(False, f"Je ne connais pas l'application « {app} ». Applications disponibles : {', '.join(APPS)}.")
    if not _IS_WINDOWS:
        return _unavailable()
    subprocess.Popen([exe])  # liste d'arguments fixe, jamais de shell
    return SkillResult(True, f"J'ouvre {app}.")


def close_app(app: str) -> SkillResult:
    image = CLOSABLE.get(app.strip().lower())
    if image is None:
        return SkillResult(False, f"Je ne peux pas fermer « {app} ». Applications disponibles : {', '.join(CLOSABLE)}.")
    if not _IS_WINDOWS:
        return _unavailable()
    result = subprocess.run(["taskkill", "/IM", image, "/T"], capture_output=True, text=True, timeout=20)
    if result.returncode != 0:
        return SkillResult(False, f"{app} ne semble pas ouvert.")
    return SkillResult(True, f"J'ai fermé {app}.")


def open_url(url: str) -> SkillResult:
    url = url.strip()
    if not _URL.match(url):
        return SkillResult(False, "Seules les adresses http:// et https:// peuvent être ouvertes.")
    webbrowser.open(url)
    return SkillResult(True, f"J'ouvre {url}.")


def search_files(query: str, root: Path | None = None, limit: int = 20, budget_seconds: float = 5.0) -> SkillResult:
    query = query.strip()
    if not _SAFE_QUERY.match(query):
        return SkillResult(False, "Nom de fichier invalide (lettres, chiffres, espaces et . _ - uniquement).")
    base = (root or Path.home()).resolve()
    needle = query.lower()
    found: list[str] = []
    deadline = time.monotonic() + budget_seconds
    for dirpath, dirnames, filenames in os.walk(base):
        if time.monotonic() > deadline or len(found) >= limit:
            break
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for name in filenames:
            if needle in name.lower():
                found.append(str(Path(dirpath, name)))
                if len(found) >= limit:
                    break
    if not found:
        return SkillResult(True, f"Aucun fichier contenant « {query} » dans {base}.")
    return SkillResult(True, f"{len(found)} résultat(s) :\n" + "\n".join(found))


def volume(direction: str) -> SkillResult:
    keys = {"monte": _VK_VOLUME_UP, "baisse": _VK_VOLUME_DOWN, "coupe": _VK_VOLUME_MUTE}
    key = keys.get(direction)
    if key is None:
        return SkillResult(False, "Direction du volume inconnue (monte, baisse, coupe).")
    if not _IS_WINDOWS:
        return _unavailable()
    # Touches multimédia simulées : aucun réglage technique, comme avec le clavier.
    ctypes.windll.user32.keybd_event(key, 0, 0, 0)
    ctypes.windll.user32.keybd_event(key, 0, 2, 0)
    labels = {"monte": "J'augmente le volume.", "baisse": "Je baisse le volume.", "coupe": "Son coupé ou rétabli."}
    return SkillResult(True, labels[direction])


def system_info() -> SkillResult:
    total, used, free = shutil.disk_usage(Path.home().anchor or "/")
    gib = 1024 ** 3
    return SkillResult(True, (
        f"Système : {platform.system()} {platform.release()} ({platform.machine()}), "
        f"{os.cpu_count()} threads. Disque : {free / gib:.0f} Go libres sur {total / gib:.0f} Go."
    ))


def build_default_registry() -> SkillRegistry:
    registry = SkillRegistry()
    registry.register(Skill("heure", "Heure et date", time_now))
    registry.register(Skill("ouvrir_app", "Ouvrir une application autorisée", open_app))
    registry.register(Skill("fermer_app", "Fermer une application autorisée", close_app, requires_confirmation=True))
    registry.register(Skill("ouvrir_url", "Ouvrir un site web (http/https)", open_url))
    registry.register(Skill("chercher_fichier", "Chercher un fichier dans le dossier personnel", search_files))
    registry.register(Skill("volume", "Monter, baisser ou couper le son", volume))
    registry.register(Skill("systeme", "Informations système", system_info))
    return registry
