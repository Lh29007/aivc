"""Emplacements de l'application, en mode développement comme en exécutable figé (PyInstaller)."""

from __future__ import annotations

import sys
from pathlib import Path


def app_dir() -> Path:
    """Dossier de l'exécutable figé, ou dossier courant en développement."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path.cwd()
