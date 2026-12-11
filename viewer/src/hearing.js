/**
 * Mic → silence stop → base.en caption (fast, shown once) → medium refine in background.
 * No live partials while speaking.
 */

const TARGET_RATE = 16000;
/** Quiet time after speech before stop — wait until user fully finishes. */
const SILENCE_MS = 1800;
const CALIBRATE_MS = 700;
const MIN_SPEECH_MS = 250;
/** Never stay in listening forever. */
const MAX_UTTERANCE_MS = 20000;
const MAX_LISTEN_MS = 28000;
const MIN_SPEECH_RMS = 0.015;
const MAX_NOISE_FLOOR = 0.04;
const SPEECH_HOLD_FRAMES = 1;
/** Need sustained quiet before we even start the silence timer. */
const QUIET_HOLD_FRAMES = 10;

export const hearing = {
  state: "idle", // idle | listening | transcribing | heard | error
  transcript: "",
  liveTranscript: "",
  refining: false,
  error: "",
  listeners: new Set(),
};

function emit() {
  for (const fn of hearing.listeners) fn(hearing);
}

export function onHearingChange(fn) {
  hearing.listeners.add(fn);
  fn(hearing);
  return () => hearing.listeners.delete(fn);
}

function setState(partial) {
  Object.assign(hearing, partial);
  emit();
}

function encodeWav(float32, sampleRate) {
  const samples = float32.length;
  const buffer = new ArrayBuffer(44 + samples * 2);
  const view = new DataView(buffer);
  const writeStr = (offset, str) => {
    for (let i = 0; i < str.length; i += 1) view.setUint8(offset + i, str.charCodeAt(i));
  };
  writeStr(0, "RIFF");
  view.setUint32(4, 36 + samples * 2, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, "data");
  view.setUint32(40, samples * 2, true);
  let offset = 44;
  for (let i = 0; i < samples; i += 1) {
    const s = Math.max(-1, Math.min(1, float32[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
    offset += 2;
  }
  return new Blob([buffer], { type: "audio/wav" });
}

function downsample(buffer, fromRate, toRate) {
  if (fromRate === toRate) return buffer;
  const ratio = fromRate / toRate;
  const newLen = Math.max(1, Math.round(buffer.length / ratio));
  const result = new Float32Array(newLen);
  for (let i = 0; i < newLen; i += 1) {
    const src = i * ratio;
    const i0 = Math.floor(src);
    const i1 = Math.min(buffer.length - 1, i0 + 1);
    const f = src - i0;
    result[i] = buffer[i0] * (1 - f) + buffer[i1] * f;
  }
  return result;
}

function rms(samples) {
  let sum = 0;
  for (let i = 0; i < samples.length; i += 1) sum += samples[i] * samples[i];
  return Math.sqrt(sum / Math.max(samples.length, 1));
}

function mergeChunks(list) {
  let total = 0;
  for (const c of list) total += c.length;
  if (!total) return null;
  const merged = new Float32Array(total);
  let offset = 0;
  for (const c of list) {
    merged.set(c, offset);
    offset += c.length;
  }
  return merged;
}

function buildWavFromChunks() {
  const rate = audioCtx?.sampleRate || TARGET_RATE;
  const merged = mergeChunks(chunks);
  if (!merged) return null;
  // Lead-in silence helps Whisper keep the first word(s).
  const padSamples = Math.floor(rate * 0.25);
  const padded = new Float32Array(padSamples + merged.length);
  padded.set(merged, padSamples);
  return encodeWav(downsample(padded, rate, TARGET_RATE), TARGET_RATE);
}

let mediaStream = null;
let audioCtx = null;
let processor = null;
let sourceNode = null;
let chunks = [];
let recording = false;
let startedAt = 0;
let speechStartedAt = 0;
let lastSpeechAt = 0;
let heardSpeech = false;
let autoStopTimer = null;
let finishing = false;
let utteranceId = 0;
let noiseFloor = 0.008;
let speechOn = MIN_SPEECH_RMS;
let speechOff = 0.01;
let gateRms = 0.01;
let calibLevels = [];
let calibrated = false;
let loudFrames = 0;
let quietFrames = 0;
let peakSpeech = 0;
let forceStopTimer = null;

function clearAutoStop() {
  if (autoStopTimer) {
    clearTimeout(autoStopTimer);
    autoStopTimer = null;
  }
}

function clearForceStop() {
  if (forceStopTimer) {
    clearTimeout(forceStopTimer);
    forceStopTimer = null;
  }
}

function scheduleSilenceStop() {
  clearAutoStop();
  if (!recording || !heardSpeech || finishing) return;
  const wait = Math.max(0, SILENCE_MS - (performance.now() - lastSpeechAt));
  autoStopTimer = setTimeout(() => {
    if (!recording || finishing) return;
    if (performance.now() - lastSpeechAt >= SILENCE_MS - 20) {
      finishListening("silence");
    } else {
      scheduleSilenceStop();
    }
  }, wait + 15);
}

function scheduleForceStops() {
  clearForceStop();
  // Absolute cap so listening can never hang.
  forceStopTimer = setTimeout(() => {
    if (!recording || finishing) return;
    if (heardSpeech) finishListening("timeout");
    else {
      finishing = true;
      stopMicCapture();
      setState({
        state: "error",
        transcript: "",
        liveTranscript: "",
        refining: false,
        error: "No clear speech heard over room noise. Tap mic, pause 1s, then speak closer/louder.",
      });
      finishing = false;
    }
  }, MAX_LISTEN_MS);
}

function finishCalibration() {
  if (calibrated) return;
  calibrated = true;
  if (calibLevels.length) {
    const sorted = [...calibLevels].sort((a, b) => a - b);
    const mid = sorted[Math.floor(sorted.length / 2)];
    noiseFloor = Math.min(MAX_NOISE_FLOOR, Math.max(0.002, mid));
  } else {
    noiseFloor = 0.008;
  }
  // Hysteresis: harder to START speech than to END it — room noise won't keep mic open.
  speechOn = Math.max(MIN_SPEECH_RMS, noiseFloor * 2.4, noiseFloor + 0.01);
  speechOff = Math.max(noiseFloor * 1.35, noiseFloor + 0.004, speechOn * 0.45);
  gateRms = Math.max(noiseFloor * 1.25, noiseFloor + 0.003);
}

async function startMicCapture() {
  mediaStream = await navigator.mediaDevices.getUserMedia({
    audio: {
      channelCount: 1,
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: false,
    },
  });
  audioCtx = new AudioContext();
  sourceNode = audioCtx.createMediaStreamSource(mediaStream);
  processor = audioCtx.createScriptProcessor(4096, 1, 1);
  chunks = [];
  startedAt = performance.now();
  speechStartedAt = 0;
  lastSpeechAt = 0;
  heardSpeech = false;
  finishing = false;
  noiseFloor = 0.008;
  speechOn = MIN_SPEECH_RMS;
  speechOff = 0.01;
  gateRms = 0.01;
  calibLevels = [];
  calibrated = false;
  loudFrames = 0;
  quietFrames = 0;
  peakSpeech = 0;
  clearAutoStop();
  scheduleForceStops();

  processor.onaudioprocess = (event) => {
    if (!recording || finishing) return;
    const data = new Float32Array(event.inputBuffer.getChannelData(0));
    const level = rms(data);
    const now = performance.now();

    // Always keep raw audio — gating was zeroing the first words (e.g. "What are…").
    chunks.push(data);

    if (!calibrated) {
      calibLevels.push(level);
      if (now - startedAt >= CALIBRATE_MS) finishCalibration();
      return;
    }

    // Hard cap after speech starts.
    if (heardSpeech && now - speechStartedAt >= MAX_UTTERANCE_MS) {
      finishListening("timeout");
      return;
    }

    // Low floor so softer mid-sentence words still count as speaking.
    const continueFloor = Math.max(speechOff * 0.85, peakSpeech * 0.22);
    const isLoud = level >= speechOn;
    const isQuiet = level < continueFloor;

    if (isLoud) {
      loudFrames += 1;
      quietFrames = 0;
      clearAutoStop(); // still talking — never advance yet
      if (loudFrames >= SPEECH_HOLD_FRAMES) {
        if (!heardSpeech) {
          heardSpeech = true;
          speechStartedAt = now;
        }
        peakSpeech = Math.max(peakSpeech, level);
        lastSpeechAt = now;
      }
    } else if (!isQuiet && heardSpeech) {
      // In-between energy: treat as still speaking (pauses inside words/phrases).
      loudFrames = 0;
      quietFrames = 0;
      clearAutoStop();
      lastSpeechAt = now;
    } else if (isQuiet) {
      loudFrames = 0;
      quietFrames += 1;
      // Only after sustained quiet do we arm the end-of-utterance timer.
      if (heardSpeech && quietFrames >= QUIET_HOLD_FRAMES) {
        scheduleSilenceStop();
      }
    }
  };

  const mute = audioCtx.createGain();
  mute.gain.value = 0;
  sourceNode.connect(processor);
  processor.connect(mute);
  mute.connect(audioCtx.destination);
  recording = true;
}

function stopMicCapture() {
  recording = false;
  clearAutoStop();
  clearForceStop();
  const blob = buildWavFromChunks() || encodeWav(new Float32Array(0), TARGET_RATE);

  try {
    processor?.disconnect();
    sourceNode?.disconnect();
  } catch {
    /* ignore */
  }
  mediaStream?.getTracks().forEach((t) => t.stop());
  audioCtx?.close().catch(() => {});
  processor = null;
  sourceNode = null;
  mediaStream = null;
  audioCtx = null;
  chunks = [];
  return blob;
}

async function transcribeBlob(blob, mode = "accurate") {
  const form = new FormData();
  form.append("audio", blob, "hearing.wav");
  form.append("mode", mode);
  const res = await fetch("/api/transcribe", { method: "POST", body: form });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `transcribe failed (${res.status})`);
  return data;
}

function shouldPreferMedium(current, next) {
  const a = (current || "").trim();
  const b = (next || "").trim();
  if (!b) return false;
  if (!a) return true;
  if (b === a) return false;
  // Prefer longer / clearly more complete medium result.
  if (b.length >= a.length + 3) return true;
  if (b.length >= a.length && !a.includes(b) && b.split(/\s+/).length >= a.split(/\s+/).length) {
    return true;
  }
  return b.length > a.length;
}

async function refineWithMedium(blob, id, seedText) {
  setState({ refining: true });
  try {
    const data = await transcribeBlob(blob, "accurate");
    const text = (data.text || "").trim();
    if (id !== utteranceId) return;
    if (text && shouldPreferMedium(seedText, text)) {
      setState({
        state: "heard",
        transcript: text,
        liveTranscript: text,
        refining: false,
        error: "",
      });
    } else {
      setState({ refining: false });
    }
  } catch {
    if (id === utteranceId) setState({ refining: false });
  }
}

async function finishListening(reason) {
  if (finishing || hearing.state !== "listening") return;
  finishing = true;
  clearAutoStop();

  const spokeLongEnough = heardSpeech && (performance.now() - speechStartedAt >= MIN_SPEECH_MS);
  const blob = stopMicCapture();
  utteranceId += 1;
  const id = utteranceId;

  if (!spokeLongEnough) {
    setState({
      state: "error",
      transcript: "",
      liveTranscript: "",
      refining: false,
      error: reason === "manual"
        ? "Stopped before speech was captured. Tap mic and speak."
        : "No speech detected. Tap mic and try again.",
    });
    finishing = false;
    return;
  }

  if (blob.size < 1000) {
    setState({
      state: "error",
      transcript: "",
      liveTranscript: "",
      refining: false,
      error: "No speech detected. Tap mic and try again.",
    });
    finishing = false;
    return;
  }

  // Fast hearing only (base.en) — medium refine is too slow on this machine.
  setState({
    state: "transcribing",
    transcript: "",
    liveTranscript: "",
    refining: false,
    error: "",
  });

  try {
    const fast = await transcribeBlob(blob, "fast");
    const text = (fast.text || "").trim();
    if (id !== utteranceId) return;
    if (!text) {
      setState({
        state: "error",
        transcript: "",
        liveTranscript: "",
        refining: false,
        error: "No speech detected. Tap mic and try again.",
      });
      finishing = false;
      return;
    }

    setState({
      state: "heard",
      transcript: text,
      liveTranscript: text,
      refining: false,
      error: "",
    });
    finishing = false;
  } catch (err) {
    if (id !== utteranceId) return;
    setState({
      state: "error",
      transcript: "",
      liveTranscript: "",
      refining: false,
      error: err?.message || String(err),
    });
    finishing = false;
  }
}

export async function toggleHearing() {
  if (hearing.state === "transcribing") return hearing;

  if (hearing.state === "listening") {
    await finishListening("manual");
    return hearing;
  }

  try {
    setState({
      state: "listening",
      transcript: "",
      liveTranscript: "",
      refining: false,
      error: "",
    });
    await startMicCapture();
  } catch (err) {
    setState({
      state: "error",
      transcript: "",
      liveTranscript: "",
      refining: false,
      error: err?.name === "NotAllowedError"
        ? "Mic permission denied — allow the mic for this site."
        : (err?.message || String(err)),
    });
  }
  return hearing;
}

export function clearHeard() {
  clearAutoStop();
  clearForceStop();
  utteranceId += 1;
  setState({
    state: "idle",
    transcript: "",
    liveTranscript: "",
    refining: false,
    error: "",
  });
}
