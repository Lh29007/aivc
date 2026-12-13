"""Point d'entrée : python -m jarvis [--check | --download-voice | (défaut) interface graphique]."""

from __future__ import annotations

import argparse
import sys

from jarvis.config.settings import ConfigError, Settings


def check(settings: Settings) -> int:
    """Vérifie la configuration et les imports, sans réseau ni matériel audio."""
    from jarvis.app import build_assistant

    assistant = build_assistant(settings)
    print(f"Configuration OK : fournisseur={settings.provider.name} modèle={settings.provider.model}")
    print(f"Mémoire : {settings.db_path}")
    if settings.voice.enabled:
        import faster_whisper  # noqa: F401
        import piper_tts  # noqa: F401
        import sounddevice  # noqa: F401

        print("Voix : dépendances présentes (modèles chargés au premier usage)")
    assistant.memory.close()
    return 0


def download_voice(settings: Settings) -> int:
    from jarvis.speech.models import ensure_piper_voice

    model, config = ensure_piper_voice(settings.voice.model_dir)
    print(f"Voix Piper prête : {model}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jarvis", description="Assistant personnel JARVIS")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="vérifier la configuration et sortir")
    group.add_argument("--download-voice", action="store_true", help="télécharger la voix française Piper")
    args = parser.parse_args(argv)

    try:
        settings = Settings.load()
    except ConfigError as exc:
        print(f"Erreur de configuration : {exc}", file=sys.stderr)
        return 2

    if args.check:
        return check(settings)
    if args.download_voice:
        return download_voice(settings)

    from PySide6.QtWidgets import QApplication

    from jarvis.app import build_assistant, build_voice_factory
    from jarvis.ui.main_window import MainWindow

    qt_app = QApplication.instance() or QApplication(sys.argv)
    assistant = build_assistant(settings)
    window = MainWindow(assistant, voice_factory=build_voice_factory(settings, assistant))
    window.show()
    return qt_app.exec()


if __name__ == "__main__":
    sys.exit(main())
