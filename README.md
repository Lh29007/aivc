# JARVIS

Assistant personnel vocal pour Windows 11, inspiré de J.A.R.V.I.S.

## État d'avancement

| Étape | Contenu | État |
|---|---|---|
| 1 | Configuration, fournisseur compatible OpenAI (OpenRouter et llama.cpp), streaming, mémoire SQLite, tests | **Fait** |
| 2 | Interface PySide6 (fenêtre sombre, historique, saisie, indicateurs) | À faire |
| 3 | Reconnaissance vocale locale (Whisper via faster-whisper, « Hey Jarvis », push-to-talk) | À faire |
| 4 | Synthèse vocale locale (Piper, voix française) | À faire |
| 5 | Barge-in (interruption vocale) | À faire |
| 6 | Compétences Windows (applications, fichiers, volume, système) | À faire |
| 7 | Packaging PyInstaller `.exe` | À faire |

Les étapes « À faire » ne sont pas implémentées. Rien dans ce dépôt ne les simule.

## Architecture

```
jarvis/
  config/settings.py        Chargement .env, validation, choix du fournisseur
  ai/base.py                Contrat ChatProvider (streaming)
  ai/openai_compatible.py   Client chat/completions + SSE (OpenRouter et llama.cpp)
  ai/factory.py             Construction du fournisseur actif
  memory/store.py           Historique persistant SQLite
  core/assistant.py         Orchestration : historique, prompt système, streaming
tests/                      Tests unitaires (sans réseau réel)
```

Choix principaux :

- **Un seul protocole** : OpenRouter et `llama-server` (llama.cpp) exposent tous deux `POST /v1/chat/completions` avec streaming SSE. Un seul client suffit ; passer de l'un à l'autre se fait dans `.env`.
- **Pas de dépendance native compilée** : httpx, SQLite (inclus dans Python), PySide6 (wheels Windows).
- **Persistance après complétion** : un échange n'est enregistré que si la réponse arrive au bout, pour éviter une mémoire incohérente après une coupure.
- **Clé API** : uniquement dans `.env`, jamais dans le code.

## Installation (PowerShell, Windows)

```powershell
cd aivc
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Éditer .env : soit la clé OpenRouter, soit JARVIS_PROVIDER=llamacpp
```

### Utiliser llama.cpp en local

Télécharger `llama-server` (binaires Windows fournis par le projet llama.cpp, sans compilation) et un modèle GGUF léger, puis :

```powershell
.\llama-server.exe -m .\modele.gguf --port 8080
```

Dans `.env` : `JARVIS_PROVIDER=llamacpp`.

## Tests

```powershell
python -m pytest -q
```

## Prochaine étape

Interface PySide6 (étape 2), puis voix locale. Les modèles vocaux seront ceux listés à l'étape 3 et 4 ; ils seront choisis et téléchargés avec votre accord, car ils pèsent plusieurs centaines de Mo.
