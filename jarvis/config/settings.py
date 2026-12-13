"""Chargement de la configuration depuis .env et les variables d'environnement."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from jarvis.paths import app_dir

PROVIDERS = ("openrouter", "llamacpp")


class ConfigError(ValueError):
    """Configuration invalide."""


@dataclass(frozen=True)
class ProviderSettings:
    name: str
    base_url: str
    api_key: str
    model: str


@dataclass(frozen=True)
class VoiceSettings:
    enabled: bool
    stt_model: str
    model_dir: Path
    tts_speed: float
    barge_in_threshold: float


@dataclass(frozen=True)
class Settings:
    provider: ProviderSettings
    system_prompt: str
    timeout_seconds: float
    db_path: Path
    history_turns: int
    voice: VoiceSettings

    @classmethod
    def load(cls, env_file: Path | None = None) -> "Settings":
        """Charge la configuration. Les variables déjà présentes priment sur le fichier .env."""
        base = app_dir()
        load_dotenv(env_file or base / ".env", override=False)
        # Chemins par défaut relatifs au dossier de l'application (utile une fois l'exe figé).
        os.environ.setdefault("JARVIS_DB_PATH", str(base / "data" / "jarvis.db"))
        os.environ.setdefault("JARVIS_MODEL_DIR", str(base / "data" / "models"))
        return cls.from_mapping(os.environ)

    @classmethod
    def from_mapping(cls, env) -> "Settings":
        name = env.get("JARVIS_PROVIDER", "openrouter").strip().lower()
        if name not in PROVIDERS:
            raise ConfigError(f"JARVIS_PROVIDER doit valoir {' ou '.join(PROVIDERS)}, pas « {name} ».")

        if name == "openrouter":
            base_url = env.get("JARVIS_OPENROUTER_URL", "https://openrouter.ai/api/v1")
            api_key = env.get("JARVIS_OPENROUTER_API_KEY", "").strip()
            model = env.get("JARVIS_OPENROUTER_MODEL", "openai/gpt-4o-mini").strip()
            if not api_key or api_key.startswith("sk-or-REMPLACER"):
                raise ConfigError("Clé OpenRouter absente : renseigner JARVIS_OPENROUTER_API_KEY dans .env.")
        else:
            base_url = env.get("JARVIS_LLAMACPP_URL", "http://127.0.0.1:8080/v1")
            api_key = env.get("JARVIS_LLAMACPP_API_KEY", "").strip()
            model = env.get("JARVIS_LLAMACPP_MODEL", "local").strip()

        if not base_url.startswith(("http://", "https://")):
            raise ConfigError("L'URL du fournisseur doit commencer par http:// ou https://.")

        try:
            timeout = float(env.get("JARVIS_TIMEOUT_SECONDS", "60"))
            history_turns = int(env.get("JARVIS_HISTORY_TURNS", "20"))
        except ValueError as exc:
            raise ConfigError("JARVIS_TIMEOUT_SECONDS et JARVIS_HISTORY_TURNS doivent être numériques.") from exc
        if timeout <= 0 or history_turns < 1:
            raise ConfigError("Timeout strictement positif et au moins un tour d'historique requis.")

        try:
            tts_speed = float(env.get("JARVIS_TTS_SPEED", "1.0"))
            barge_in_threshold = float(env.get("JARVIS_BARGE_IN_THRESHOLD", "0.08"))
        except ValueError as exc:
            raise ConfigError("JARVIS_TTS_SPEED et JARVIS_BARGE_IN_THRESHOLD doivent être numériques.") from exc
        if not 0.5 <= tts_speed <= 2.0:
            raise ConfigError("JARVIS_TTS_SPEED doit être compris entre 0.5 et 2.0.")

        return cls(
            provider=ProviderSettings(name=name, base_url=base_url.rstrip("/"), api_key=api_key, model=model),
            system_prompt=env.get("JARVIS_SYSTEM_PROMPT", "Tu es JARVIS, un assistant poli et concis."),
            timeout_seconds=timeout,
            db_path=Path(env.get("JARVIS_DB_PATH", "data/jarvis.db")),
            history_turns=history_turns,
            voice=VoiceSettings(
                enabled=env.get("JARVIS_VOICE_ENABLED", "0").strip() in ("1", "true", "oui"),
                stt_model=env.get("JARVIS_STT_MODEL", "base").strip(),
                model_dir=Path(env.get("JARVIS_MODEL_DIR", "data/models")),
                tts_speed=tts_speed,
                barge_in_threshold=barge_in_threshold,
            ),
        )
