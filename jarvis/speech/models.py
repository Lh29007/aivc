"""Téléchargement des modèles vocaux Piper (synthèse française).

Le modèle Whisper est téléchargé automatiquement par faster-whisper au premier usage.
"""

from __future__ import annotations

from pathlib import Path

import httpx

PIPER_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/fr/fr_FR/siwis/medium"
PIPER_NAME = "fr_FR-siwis-medium"


def piper_paths(model_dir: Path) -> tuple[Path, Path]:
    base = Path(model_dir) / "piper"
    return base / f"{PIPER_NAME}.onnx", base / f"{PIPER_NAME}.onnx.json"


def ensure_piper_voice(model_dir: Path, client: httpx.Client | None = None) -> tuple[Path, Path]:
    """Télécharge la voix Piper si elle est absente. Renvoie (modèle, configuration)."""
    model_path, config_path = piper_paths(model_dir)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    owns_client = client is None
    client = client or httpx.Client(timeout=300, follow_redirects=True)
    try:
        for url, target in (
            (f"{PIPER_BASE}/{PIPER_NAME}.onnx", model_path),
            (f"{PIPER_BASE}/{PIPER_NAME}.onnx.json", config_path),
        ):
            if target.exists() and target.stat().st_size > 0:
                continue
            tmp = target.with_suffix(target.suffix + ".part")
            with client.stream("GET", url) as response:
                response.raise_for_status()
                with open(tmp, "wb") as fh:
                    for chunk in response.iter_bytes():
                        fh.write(chunk)
            tmp.replace(target)
    finally:
        if owns_client:
            client.close()
    return model_path, config_path
