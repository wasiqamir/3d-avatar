"""Local avatar AI API: Whisper STT + Ollama reply + Piper TTS."""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

from flask import Flask, Response, jsonify, request
from faster_whisper import WhisperModel

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader (no extra dependency). Does not override existing env."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


_load_dotenv(PROJECT_ROOT / ".env")

ROOT = Path(os.environ.get("WHISPER_ROOT", r"E:\avatar-ai\whisper"))
MODEL_DIR = Path(os.environ.get("WHISPER_MODELS", str(ROOT / "models")))
LOCAL_MEDIUM = MODEL_DIR / "medium"
LOCAL_BASE = MODEL_DIR / "base.en"
PIPER_EXE = Path(os.environ.get("PIPER_EXE", r"E:\avatar-ai\piper\piper\piper.exe"))
PIPER_VOICE = Path(
    os.environ.get(
        "PIPER_VOICE",
        r"E:\avatar-ai\piper\voices\en_US-amy-medium\en_US-amy-medium.onnx",
    )
)
PIPER_ESPEAK = Path(
    os.environ.get("PIPER_ESPEAK", r"E:\avatar-ai\piper\piper\espeak-ng-data")
)
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
# Prefer 1B when installed (much faster on CPU); fall back to 3B.
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2:1b")
OLLAMA_MODEL_FALLBACK = os.environ.get("OLLAMA_MODEL_FALLBACK", "llama3.2:3b")
HOST = os.environ.get("HEARING_HOST", "127.0.0.1")
PORT = int(os.environ.get("HEARING_PORT", "8787"))

SYSTEM_PROMPT = (
    "You are a friendly young woman avatar speaking face-to-face. "
    "Keep replies concise for speech. "
    "Simple greetings or yes/no: one short sentence. "
    "Normal chat: 1-2 sentences. "
    "Complex questions: up to 3 short sentences, still spoken and clear. "
    "No markdown, lists, stage directions, or emoji."
)
_active_ollama_model = OLLAMA_MODEL

app = Flask(__name__)
fast_model: WhisperModel | None = None
accurate_model: WhisperModel | None = None
fast_from: str | None = None
accurate_from: str | None = None


def _env():
    os.environ.setdefault("HF_HOME", str(ROOT / "hf-cache"))
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")


def resolve_fast_path() -> str:
    base_bin = LOCAL_BASE / "model.bin"
    if (
        base_bin.exists()
        and base_bin.stat().st_size > 50_000_000
        and (LOCAL_BASE / "config.json").exists()
    ):
        return str(LOCAL_BASE)
    return "base.en"


def resolve_accurate_path() -> str:
    medium_bin = LOCAL_MEDIUM / "model.bin"
    if (
        medium_bin.exists()
        and medium_bin.stat().st_size > 1_200_000_000
        and (LOCAL_MEDIUM / "config.json").exists()
    ):
        return str(LOCAL_MEDIUM)
    return "medium"


def get_fast_model() -> WhisperModel:
    global fast_model, fast_from
    if fast_model is None:
        _env()
        path = resolve_fast_path()
        fast_from = path
        fast_model = WhisperModel(
            path,
            device="cpu",
            compute_type="int8",
            download_root=str(MODEL_DIR),
            cpu_threads=max(4, (os.cpu_count() or 4) - 1),
        )
    return fast_model


def get_accurate_model() -> WhisperModel:
    global accurate_model, accurate_from
    if accurate_model is None:
        _env()
        path = resolve_accurate_path()
        try:
            accurate_model = WhisperModel(
                path,
                device="cpu",
                compute_type="int8",
                download_root=str(MODEL_DIR),
                cpu_threads=max(2, min(4, (os.cpu_count() or 4) - 2)),
            )
            accurate_from = path
        except Exception as exc:  # noqa: BLE001 - fall back if RAM is tight
            print(f"Medium Whisper load failed ({exc}); using base.en", flush=True)
            accurate_from = f"fallback:{resolve_fast_path()}"
            return get_fast_model()
    return accurate_model


def sanitize_speech_text(text: str) -> str:
    """Keep Piper-friendly plain speech text."""
    cleaned = (
        text.replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2014", "-")
        .replace("\u2013", "-")
        .replace("\u2026", "...")
    )
    cleaned = re.sub(r"[^\x09\x0a\x0d\x20-\x7e]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _reply_budget(user_text: str) -> tuple[int, int, int]:
    """Return (num_predict, max_sentences, max_words) from user message."""
    words = len(user_text.split())
    lower = user_text.strip().lower()
    simple = bool(
        re.fullmatch(
            r"(hi|hello|hey|yo|sup|thanks|thank you|bye|ok|okay|yes|no|sure)[.!?]*",
            lower,
        )
    )
    if simple:
        return 36, 1, 18
    if "?" in user_text or words >= 10:
        return 80, 3, 45
    if words <= 8:
        return 48, 2, 28
    return 64, 2, 36


def _trim_spoken_reply(text: str, max_sentences: int = 3, max_words: int = 48) -> str:
    reply = sanitize_speech_text(text)
    if not reply:
        return ""
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", reply) if p.strip()]
    if not parts:
        parts = [reply]
    out = " ".join(parts[:max_sentences])
    words = out.split()
    if len(words) > max_words:
        out = " ".join(words[:max_words]).rstrip(",;:") + "."
    if out and out[-1] not in ".!?":
        out += "."
    return out


def _sentence_count(text: str) -> int:
    return len([p for p in re.split(r"(?<=[.!?])\s+", text.strip()) if p.strip()])


def _looks_incomplete(text: str) -> bool:
    t = text.strip().lower()
    if len(t.split()) < 5:
        return True
    return bool(
        re.search(
            r"\b(a|an|the|to|of|and|or|is|are|for|with|my|your|this|that)\.?$",
            t,
        )
    )


def _ollama_request(model: str, user_text: str) -> str:
    threads = max(4, (os.cpu_count() or 4) - 1)
    num_predict, max_sentences, max_words = _reply_budget(user_text)
    payload = {
        "model": model,
        "stream": True,
        "keep_alive": "60m",
        "options": {
            "temperature": 0.6,
            "num_predict": num_predict,
            "num_ctx": 512,
            "num_thread": threads,
        },
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_text},
        ],
    }
    req = urllib.request.Request(
        f"{OLLAMA_URL.rstrip('/')}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    chunks: list[str] = []
    with urllib.request.urlopen(req, timeout=120) as resp:
        for raw in resp:
            line = raw.decode("utf-8", errors="replace").strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            piece = ((data.get("message") or {}).get("content")) or data.get("response") or ""
            if piece:
                chunks.append(str(piece))
            so_far = "".join(chunks)
            # Early stop when enough complete spoken sentences are ready.
            if (
                _sentence_count(so_far) >= max_sentences
                and not _looks_incomplete(so_far)
            ):
                break
            if data.get("done"):
                break
    return _trim_spoken_reply("".join(chunks), max_sentences, max_words)


def ollama_chat(user_text: str) -> str:
    global _active_ollama_model
    models = []
    for name in (_active_ollama_model, OLLAMA_MODEL, OLLAMA_MODEL_FALLBACK):
        if name and name not in models:
            models.append(name)
    last_err: Exception | None = None
    for model in models:
        try:
            reply = _ollama_request(model, user_text)
            if not reply:
                raise RuntimeError("Ollama returned an empty reply")
            _active_ollama_model = model
            return reply
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            last_err = RuntimeError(f"Ollama error {exc.code} ({model}): {detail}")
            # Try fallback if model missing.
            if exc.code != 404 and "not found" not in detail.lower():
                break
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Ollama unreachable at {OLLAMA_URL}: {exc}") from exc
        except Exception as exc:  # noqa: BLE001
            last_err = exc
    raise RuntimeError(str(last_err) if last_err else "Ollama failed")


def warm_ollama() -> None:
    global _active_ollama_model
    try:
        # Probe which model is installed: 1b first, then 3b.
        for model in (OLLAMA_MODEL, OLLAMA_MODEL_FALLBACK):
            try:
                reply = _ollama_request(model, "Hi")
                if reply:
                    _active_ollama_model = model
                    print(f"Ollama warmed ({model}).", flush=True)
                    return
            except Exception:
                continue
        print("Ollama warm skipped: no usable model", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"Ollama warm skipped: {exc}", flush=True)


def piper_speak(text: str) -> bytes:
    if not PIPER_EXE.exists():
        raise RuntimeError(f"Piper missing: {PIPER_EXE}")
    if not PIPER_VOICE.exists():
        raise RuntimeError(f"Piper voice missing: {PIPER_VOICE}")

    speech = sanitize_speech_text(text)
    if not speech:
        raise RuntimeError("Nothing to speak")

    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
        out_path = tmp.name

    cmd = [
        str(PIPER_EXE),
        "--model",
        str(PIPER_VOICE),
        "--output_file",
        out_path,
        "--espeak_data",
        str(PIPER_ESPEAK),
        "--sentence_silence",
        "0.08",
        "--length_scale",
        "0.92",
        "--quiet",
    ]
    try:
        proc = subprocess.run(
            cmd,
            input=(speech + "\n").encode("utf-8"),
            capture_output=True,
            timeout=60,
            check=False,
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or b"").decode("utf-8", errors="replace")
            raise RuntimeError(err.strip() or f"Piper failed ({proc.returncode})")
        wav = Path(out_path).read_bytes()
        if len(wav) < 100:
            raise RuntimeError("Piper produced empty audio")
        return wav
    finally:
        try:
            os.remove(out_path)
        except OSError:
            pass


@app.get("/api/health")
def health():
    return jsonify(
        {
            "ok": True,
            "fast_model": fast_from or resolve_fast_path(),
            "accurate_model": accurate_from or resolve_accurate_path(),
            "ollama_model": _active_ollama_model,
            "piper_voice": "en_US-amy-medium",
            "web_speech": False,
        }
    )


@app.post("/api/transcribe")
def transcribe():
    upload = request.files.get("audio")
    if upload is None or upload.filename == "":
        return jsonify({"error": "missing audio"}), 400

    suffix = Path(upload.filename).suffix.lower() or ".wav"
    if suffix not in {".wav", ".webm", ".ogg", ".mp3", ".m4a", ".flac"}:
        suffix = ".wav"

    # mode=fast -> base.en ; mode=accurate (default) -> medium
    mode = (request.form.get("mode") or "accurate").strip().lower()
    if mode in {"fast", "base", "base.en", "interim", "1"}:
        mode = "fast"
    else:
        mode = "accurate"

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            upload.save(tmp.name)
            tmp_path = tmp.name

        model = get_fast_model() if mode == "fast" else get_accurate_model()
        used = fast_from if mode == "fast" else accurate_from
        # Fast path is the live hearing path — keep it snappy but a bit stronger than beam=1.
        beam = 3 if mode == "fast" else 5
        # Client already trims silence. Soft VAD pad so Whisper doesn't drop
        # the first word(s) of the utterance.
        segments, info = model.transcribe(
            tmp_path,
            language="en",
            beam_size=beam,
            best_of=1 if mode == "fast" else 5,
            temperature=0.0,
            vad_filter=True,
            vad_parameters={
                "min_silence_duration_ms": 400,
                "speech_pad_ms": 560,
                "min_speech_duration_ms": 80,
            },
            condition_on_previous_text=False,
            without_timestamps=True,
            compression_ratio_threshold=2.6,
            log_prob_threshold=-1.0,
            no_speech_threshold=0.5,
        )
        text = " ".join(seg.text.strip() for seg in segments).strip()
        return jsonify(
            {
                "text": text,
                "heard": bool(text),
                "mode": mode,
                "language": getattr(info, "language", "en"),
                "duration": getattr(info, "duration", None),
                "model": used,
            }
        )
    except Exception as exc:  # noqa: BLE001 - surface to UI
        return jsonify({"error": str(exc)}), 500
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


@app.post("/api/reply")
def reply():
    body = request.get_json(silent=True) or {}
    text = sanitize_speech_text(str(body.get("text") or ""))
    if not text:
        return jsonify({"error": "missing text"}), 400
    try:
        answer = ollama_chat(text)
        return jsonify(
            {
                "reply": answer,
                "model": _active_ollama_model,
                "heard": text,
            }
        )
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 500


@app.post("/api/speak")
def speak():
    body = request.get_json(silent=True) or {}
    text = sanitize_speech_text(str(body.get("text") or ""))
    if not text:
        return jsonify({"error": "missing text"}), 400
    try:
        wav = piper_speak(text)
        return Response(wav, mimetype="audio/wav")
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 500


@app.post("/api/respond")
def respond():
    """One-shot: Ollama reply + Piper WAV (base64) — fewer round trips."""
    import base64

    body = request.get_json(silent=True) or {}
    text = sanitize_speech_text(str(body.get("text") or ""))
    if not text:
        return jsonify({"error": "missing text"}), 400
    try:
        answer = ollama_chat(text)
        wav = piper_speak(answer)
        return jsonify(
            {
                "reply": answer,
                "heard": text,
                "model": _active_ollama_model,
                "audio_wav_base64": base64.b64encode(wav).decode("ascii"),
            }
        )
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 500


@app.after_request
def cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    resp.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
    return resp


@app.route("/api/transcribe", methods=["OPTIONS"])
@app.route("/api/reply", methods=["OPTIONS"])
@app.route("/api/speak", methods=["OPTIONS"])
@app.route("/api/respond", methods=["OPTIONS"])
def api_options():
    return ("", 204)


if __name__ == "__main__":
    print("Loading Whisper fast=base.en …", flush=True)
    get_fast_model()
    print(f"Avatar AI API on http://{HOST}:{PORT}", flush=True)
    print(f"  fast_from={fast_from}", flush=True)
    print("  accurate=medium (lazy-load on first accurate request)", flush=True)
    print(f"  ollama prefer={OLLAMA_MODEL} fallback={OLLAMA_MODEL_FALLBACK}", flush=True)
    print(f"  piper={PIPER_VOICE.name}", flush=True)
    warm_ollama()
    print(f"  ollama active={_active_ollama_model}", flush=True)
    app.run(host=HOST, port=PORT, threaded=True)
