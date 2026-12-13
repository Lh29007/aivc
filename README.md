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
| 6 | Compétences Windows : heure, ouvrir/fermer une application (liste blanche), ouvrir un site, chercher un fichier, volume, infos système | Fait, testé ; le volume et les applications ne sont testés que sur Windows |
| 7 | Packaging PyInstaller (dossier `dist\JARVIS\`, `.env` externe, job CI) | Fait ; binaire figé vérifié sous Linux, build Windows à confirmer en CI |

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
  skills/base.py            Contrat des compétences et registre
  skills/builtin.py         Compétences Windows (listes blanches, sans shell)
  skills/router.py          Routage local des demandes vers une compétence (sans modèle)
  paths.py                  Dossier de l'application (dev ou exécutable figé)
  packaging/jarvis.spec     Spec PyInstaller
  scripts/build_windows.ps1 Construction de l'exécutable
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

### Compétences

Certaines demandes sont traitées localement, sans appel au modèle :

- « quelle heure est-il », « on est quel jour »
- « ouvre le bloc-notes », « lance la calculatrice » (liste blanche : bloc-notes, calculatrice, paint, explorateur)
- « ferme le bloc-notes » : demande une confirmation avant d'agir
- « ouvre https://… » (seuls http et https)
- « cherche le fichier rapport » (dans le dossier personnel, 20 résultats au maximum)
- « augmente / baisse le volume », « coupe le son » (Windows)
- « infos système »

Toute autre demande part vers le modèle. Le modèle ne déclenche jamais une action : les compétences sont des fonctions fixes, et chaque action est journalisée dans la table `actions` de SQLite.

### Exécutable Windows

```powershell
.\scripts\build_windows.ps1
# Éditer dist\JARVIS\.env, puis :
.\dist\JARVIS\JARVIS.exe --check
.\dist\JARVIS\JARVIS.exe
```

Le build crée un dossier `dist\JARVIS\` (exécutable et dépendances). Le `.env` et les données (`data\`) sont à côté de `JARVIS.exe`.

**Mise à jour** : remplacer le dossier `dist\JARVIS\` par la nouvelle version, en conservant `.env` et `data\`.

## Tests

```powershell
python -m pytest -q --ignore=tests/smoke      # unitaires, compétences et interface
$env:JARVIS_RUN_VOICE_SMOKE="1"; python -m pytest -q tests/smoke   # voix (télécharge les modèles)
```

## Prochaines étapes

Validation sur la machine cible (micro, haut-parleurs, barge-in, compétences Windows). Puis mécanisme de mise à jour de l'exécutable.
