# JARVIS

Assistant personnel vocal pour Windows 11. Tout ce qui est possible en local
(reconnaissance vocale, synthèse, mémoire) tourne sur la machine. Seul le modèle
de langage peut être distant (OpenRouter), ou local (llama.cpp).

## État d'avancement

| Étape | Contenu | État |
|---|---|---|
| 1 | Configuration, fournisseur compatible OpenAI (OpenRouter et llama.cpp), streaming, mémoire SQLite | Fait, testé |
| 2 | Interface PySide6 : fenêtre sombre, orbe d'état, historique, saisie, indicateurs | Fait, test d'interface hors écran |
| 3 | Reconnaissance vocale locale (faster-whisper), activation « Hey Jarvis » | Fait, smoke voix en CI |
| 4 | Synthèse vocale locale (Piper, voix française siwis) | Fait, smoke voix en CI |
| 5 | Barge-in : Jarvis s'arrête quand vous parlez | Logique testée sans micro ; **non vérifié sur matériel** |
| 6 | Compétences Windows (applications, fichiers, volume, système) | **Non fait** |
| 7 | Packaging PyInstaller `.exe` | **Non fait** |

Ce qui n'a pas pu être vérifié dans l'environnement de développement :
- le téléchargement des modèles Piper et Whisper (le réseau de développement bloque Hugging Face) ;
- le micro et les haut-parleurs réels, donc le barge-in en conditions réelles ;
- l'exécution des workflows GitHub Actions.
Ces points restent à confirmer par un premier passage en CI puis sur la machine cible.

## Architecture

```
jarvis/
  __main__.py               Point d'entrée : --check, --download-voice, ou interface
  app.py                    Assemblage des composants selon la configuration
  config/settings.py        .env, validation, choix du fournisseur et des réglages vocaux
  ai/                       Contrat ChatProvider + client OpenAI-compatible (OpenRouter, llama.cpp)
  memory/store.py           Historique persistant SQLite
  core/assistant.py         Historique, prompt système, streaming
  audio/detect.py           Détection de parole par énergie (fin de phrase, barge-in) — pur, testable
  audio/sentences.py        Découpe du texte streamé en phrases à lire
  audio/wake.py             Reconnaissance du mot-clé « Hey Jarvis »
  audio/resample.py         Rééchantillonnage 22 kHz (Piper) vers 16 kHz (Whisper)
  audio/devices.py          Micro, lecteur, moniteur de barge-in (sounddevice)
  speech/models.py          Téléchargement de la voix Piper
  speech/stt.py             Reconnaissance locale faster-whisper (CPU, int8)
  speech/tts.py             Synthèse locale Piper
  voice/session.py          Boucle vocale : écoute, réponse lue, interruption
  ui/main_window.py         Interface PySide6
tests/                      Tests unitaires et d'interface (sans matériel)
tests/smoke/                Smoke voix (modèles réels, activé en CI)
.github/workflows/ci.yml    Tests Windows + Linux, smoke CLI, smoke voix
```

Choix principaux :

- **Un seul protocole de modèle** : OpenRouter et `llama-server` exposent tous deux `POST /v1/chat/completions` en SSE. Changer de fournisseur se fait dans `.env`.
- **Voix 100 % locale** : faster-whisper (CTranslate2) et Piper (ONNX) s'installent en wheels, sans compilation ni GPU.
- **Logique vocale injectable** : la session reçoit micro, lecteur et moteurs en paramètres. Les tests simulent une interruption sans matériel.
- **Barge-in** : un moniteur écoute pendant la lecture. Dès qu'une voix dépasse le seuil sur plusieurs trames, la lecture s'arrête, la file de phrases est vidée et la génération est coupée. La question suivante est prise sans mot-clé.
- **Thread graphique protégé** : la voix et le chargement des modèles tournent dans un `QThread`. Les événements remontent par signaux Qt.

Limites connues :
- Sans casque, les haut-parleurs peuvent être captés par le micro et déclencher un faux barge-in. Le seuil `JARVIS_BARGE_IN_THRESHOLD` se règle dans `.env`.
- « Hey Jarvis » est détecté sur la transcription d'une phrase, pas par un détecteur de mot-clé dédié. Cela consomme plus de CPU en écoute permanente.
- Une réponse interrompue n'est pas enregistrée dans la mémoire.

## Installation (PowerShell, Windows)

```powershell
cd aivc
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Éditer .env : soit la clé OpenRouter, soit JARVIS_PROVIDER=llamacpp
python -m jarvis --check
python -m jarvis
```

### Voix locale

Dans `.env` : `JARVIS_VOICE_ENABLED=1`. Puis :

```powershell
python -m jarvis --download-voice
```

Le modèle Whisper (`JARVIS_STT_MODEL`, `base` par défaut) est téléchargé au premier usage. Le bouton « Mains libres » active l'écoute ; dites « Hey Jarvis, … ».

### Utiliser llama.cpp en local

Télécharger `llama-server` (binaires Windows du projet llama.cpp, sans compilation) et un modèle GGUF léger :

```powershell
.\llama-server.exe -m .\modele.gguf --port 8080
```

Dans `.env` : `JARVIS_PROVIDER=llamacpp`.

## Tests

```powershell
python -m pytest -q --ignore=tests/smoke      # unitaires et interface
$env:JARVIS_RUN_VOICE_SMOKE="1"; python -m pytest -q tests/smoke   # voix (télécharge les modèles)
```

## Prochaines étapes

Compétences Windows (étape 6), puis packaging `.exe` (étape 7), puis validation du barge-in sur la machine cible.
