# 3D Avatar

Local photoreal talking avatar (Mixamo Ch21 + ARKit + Three.js) with:

- **Hear** — Whisper speech-to-text  
- **Think** — Ollama LLM reply  
- **Speak** — Piper TTS + lip sync / facial expressions  

Viewer: `http://127.0.0.1:5173/`  
API: `http://127.0.0.1:8787/`

---

## Requirements

| Piece | Notes |
|---|---|
| Windows 10/11 | Scripts are PowerShell / `.bat` |
| Node.js 18+ | For the Vite viewer |
| Python 3.10+ venv | With `faster-whisper` + `flask` |
| [Ollama](https://ollama.com/) | Local LLM (`llama3.2:1b` recommended) |
| [Piper](https://github.com/rhasspy/piper) | Offline TTS (Amy voice) |
| Whisper models | `base.en` (and optional `medium`) |

Default local layout used by `.env.example`:

```
E:\avatar-ai\
  whisper\          # venv + models
  piper\            # piper.exe + voices
  ollama\           # ollama.exe + models
```

---

## Setup

### 1. Clone

```bash
git clone https://github.com/wasiqamir/3d-avatar.git
cd 3d-avatar
```

### 2. Environment

```bash
copy .env.example .env
```

Edit `.env` if your Whisper / Piper / Ollama paths differ.

### 3. Viewer dependencies

```bash
cd viewer
npm install
cd ..
```

### 4. AI stack (outside this repo)

1. Install **Ollama** and pull a model:
   ```bash
   ollama pull llama3.2:1b
   ```
2. Install **Piper** + `en_US-amy-medium` voice; set paths in `.env`.
3. Create a Python venv with Whisper deps and point `PYTHON_EXE` / `WHISPER_*` in `.env`.

---

## Run

**Recommended (starts Ollama + API + Viewer):**

```bat
start-avatar.bat
```

Or PowerShell:

```powershell
.\start-avatar.ps1
```

Then open: **http://127.0.0.1:5173/**

**Stop viewer + API** (leaves Ollama running):

```bat
stop-avatar.bat
```

### Manual (three terminals)

```powershell
# 1) Ollama
.\start-ollama.ps1

# 2) API
cd voice
& $env:PYTHON_EXE .\transcribe_server.py

# 3) Viewer
cd viewer
npm run dev
```

---

## Project layout

```
3D Avatar/
  viewer/           # Three.js + Vite avatar UI
  voice/            # Flask API: Whisper + Ollama + Piper
  start-avatar.*    # One-click start
  stop-avatar.*     # Stop API + viewer
  .env.example      # Env template
  README.md
```

---

## Env reference

See `.env.example` for all keys. Important ones:

| Key | Purpose |
|---|---|
| `PYTHON_EXE` | Whisper venv Python |
| `WHISPER_ROOT` / `WHISPER_MODELS` | Whisper install + models |
| `PIPER_EXE` / `PIPER_VOICE` | TTS binary + voice |
| `OLLAMA_EXE` / `OLLAMA_URL` / `OLLAMA_MODEL` | Local LLM |
| `HEARING_PORT` | API port (default `8787`) |
| `VIEWER_PORT` | Vite port (default `5173`) |

`.env` is gitignored — never commit machine-specific paths if you treat them as private.

---

## Quick commands

| Action | Command |
|---|---|
| Start everything | `start-avatar.bat` |
| Stop API + viewer | `stop-avatar.bat` |
| Viewer only | `cd viewer && npm run dev` |
| Open app | http://127.0.0.1:5173/ |

---

## License / assets

Avatar mesh is Mixamo-based (`viewer/public/Ch21_arkit.glb`). Respect Mixamo / Adobe terms for redistribution.

> Note: the GLB is ~57MB (over GitHub’s 50MB soft limit). Push works with a warning; consider Git LFS later if the file grows.
