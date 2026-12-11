/**
 * Clean speaking lip sync for Piper WAV.
 * Amplitude-first (matches audio). Light shape variety — not a pile of morphs.
 * Chin-safe jaw; no tongue; no constant grin.
 */

const ENV_FPS = 60;

/** Live speaking mouth targets for the face loop. */
export const speechMouth = {
  active: false,
  energy: 0,
  jaw: 0,
  upper: 0,
  lower: 0,
  smile: 0,
  stretch: 0,
  funnel: 0,
  pucker: 0,
  press: 0,
  close: 0,
  shrugUpper: 0,
  dimple: 0,
  left: 0,
  right: 0,
  cheek: 0,
  brow: 0,
  tongue: 0,
};

let ampEnv = null;
let brightEnv = null;
let audioEl = null;

let ampSmooth = 0;
let brightSmooth = 0;
let speakBlend = 0;
let holdOpen = 0;
let prevAmp = 0;

// One dominant mouth family at a time
let vOpen = 0;
let vWide = 0;
let vRound = 0;
let vClosed = 0;

function rmsChunk(data, start, end) {
  let sum = 0;
  const n = Math.max(1, end - start);
  for (let i = start; i < end; i += 1) sum += data[i] * data[i];
  return Math.sqrt(sum / n);
}

function brightChunk(data, start, end) {
  if (end - start < 2) return 0;
  let sum = 0;
  for (let i = start + 1; i < end; i += 1) {
    const d = data[i] - data[i - 1];
    sum += d * d;
  }
  return Math.sqrt(sum / (end - start - 1));
}

function normalizeGate(values, gate = 0.04, boost = 1.35) {
  let peak = 0.0001;
  for (let i = 0; i < values.length; i += 1) {
    if (values[i] > peak) peak = values[i];
  }
  for (let i = 0; i < values.length; i += 1) {
    let v = values[i] / peak;
    if (v < gate) v = 0;
    values[i] = Math.min(1, v * boost);
  }
}

function approach(cur, target, up, down) {
  const rate = target > cur ? up : down;
  return cur + (target - cur) * rate;
}

function softMax4(a, b, c, d, temp = 0.42) {
  const vals = [a, b, c, d].map((v) => Math.exp(Math.max(0, v) / temp));
  const sum = vals.reduce((s, v) => s + v, 0) || 1;
  return vals.map((v) => v / sum);
}

/**
 * @param {Blob} blob
 * @param {string} [_spokenText] kept for API compat; audio drives the mouth
 */
export async function prepareLipSync(blob, _spokenText = "") {
  const ctx = new AudioContext();
  try {
    const buffer = await ctx.decodeAudioData(await blob.arrayBuffer());
    const data = buffer.getChannelData(0);
    const hop = Math.max(1, Math.floor(buffer.sampleRate / ENV_FPS));
    const n = Math.ceil(data.length / hop);
    const amp = new Float32Array(n);
    const bright = new Float32Array(n);
    for (let i = 0, o = 0; i < data.length; i += hop, o += 1) {
      const end = Math.min(i + hop, data.length);
      amp[o] = rmsChunk(data, i, end);
      bright[o] = brightChunk(data, i, end);
    }
    normalizeGate(amp, 0.03, 1.4);
    normalizeGate(bright, 0.035, 1.3);
    for (let i = 1; i < n - 1; i += 1) {
      amp[i] = amp[i - 1] * 0.12 + amp[i] * 0.76 + amp[i + 1] * 0.12;
      bright[i] = bright[i - 1] * 0.1 + bright[i] * 0.8 + bright[i + 1] * 0.1;
    }
    ampEnv = amp;
    brightEnv = bright;
  } finally {
    await ctx.close().catch(() => {});
  }
}

export function bindLipSyncAudio(audio) {
  audioEl = audio;
}

function resetMouth() {
  speechMouth.active = false;
  speechMouth.energy = 0;
  speechMouth.jaw = 0;
  speechMouth.upper = 0;
  speechMouth.lower = 0;
  speechMouth.smile = 0;
  speechMouth.stretch = 0;
  speechMouth.funnel = 0;
  speechMouth.pucker = 0;
  speechMouth.press = 0;
  speechMouth.close = 0;
  speechMouth.shrugUpper = 0;
  speechMouth.dimple = 0;
  speechMouth.left = 0;
  speechMouth.right = 0;
  speechMouth.cheek = 0;
  speechMouth.brow = 0;
  speechMouth.tongue = 0;
}

export function clearLipSync() {
  ampEnv = null;
  brightEnv = null;
  audioEl = null;
  ampSmooth = 0;
  brightSmooth = 0;
  speakBlend = 0;
  holdOpen = 0;
  prevAmp = 0;
  vOpen = vWide = vRound = vClosed = 0;
  resetMouth();
}

function sampleEnv(env, t) {
  if (!env || env.length === 0) return 0;
  const idx = Math.max(0, t) * ENV_FPS;
  const i0 = Math.floor(idx);
  if (i0 >= env.length - 1) return env[env.length - 1] || 0;
  const f = idx - i0;
  return env[i0] * (1 - f) + env[i0 + 1] * f;
}

/**
 * Call once per frame from the avatar loop.
 */
export function updateSpeechMouth(time) {
  const playing = !!(
    audioEl
    && !audioEl.paused
    && !audioEl.ended
    && ampEnv
  );
  speakBlend += ((playing ? 1 : 0) - speakBlend) * (playing ? 0.5 : 0.22);

  let amp = 0;
  let bright = 0;
  if (playing) {
    const t = audioEl.currentTime || 0;
    amp = sampleEnv(ampEnv, t);
    bright = sampleEnv(brightEnv, t);
  }

  ampSmooth = approach(ampSmooth, amp, 0.65, 0.38);
  brightSmooth = approach(brightSmooth, bright, 0.55, 0.35);

  const attack = Math.max(0, ampSmooth - prevAmp);
  prevAmp = ampSmooth;

  // Hold open through gaps so teeth stay visible between syllables.
  if (ampSmooth > 0.1) holdOpen = 0.28;
  else holdOpen = Math.max(0, holdOpen - 0.04);

  const energy = Math.max(ampSmooth, holdOpen * 0.7);
  const ratio = brightSmooth / Math.max(0.08, ampSmooth + 0.08);
  const a = speakBlend;

  // Four exclusive-ish families from audio only.
  const openScore = energy * (1.2 - Math.min(0.7, ratio * 0.55)) + attack * 1.1;
  const wideScore = energy * 0.45 + (1 - Math.min(1, ratio)) * energy * 0.55;
  const roundScore = energy * Math.min(1, ratio * 0.85) * 0.7;
  const closedScore =
    (energy < 0.1 ? 1.1 : 0.05)
    + attack * 1.6 * (energy < 0.28 ? 1 : 0.15);

  const [o, w, r, c] = softMax4(openScore, wideScore, roundScore, closedScore, 0.38);
  vOpen = approach(vOpen, o, 0.55, 0.35);
  vWide = approach(vWide, w, 0.45, 0.32);
  vRound = approach(vRound, r, 0.45, 0.32);
  vClosed = approach(vClosed, c, 0.7, 0.4);

  const openAmt = vOpen * energy;
  const wideAmt = vWide * Math.max(energy, 0.15);
  const roundAmt = vRound * Math.max(energy, 0.12);
  const closedAmt = vClosed;

  speechMouth.active = a > 0.02;
  speechMouth.energy = energy * a;

  // Stronger professional jaw: clear vowels, soft consonants — smooth, not chin-puppet.
  const jawTarget = (
    0.035
    + openAmt * 0.17
    + roundAmt * 0.085
    + wideAmt * 0.055
    + attack * 0.07
  ) * a;
  speechMouth.jaw = Math.min(0.32, jawTarget);
  // Tiny upper only — still nose-safe; lower lip does most of the talk.
  speechMouth.upper = 0;
  speechMouth.lower = Math.min(0.72, (openAmt * 0.58 + wideAmt * 0.3 + roundAmt * 0.22) * a);

  // No smile drive — mouthSmile morph spreads the nose on Ch21.
  speechMouth.smile = 0;
  speechMouth.stretch = 0;
  speechMouth.funnel = 0;
  speechMouth.pucker = Math.min(0.12, roundAmt * 0.1 * a);
  speechMouth.press = Math.min(0.28, closedAmt * 0.22 * a);
  speechMouth.close = Math.min(0.18, closedAmt * 0.15 * a);
  speechMouth.shrugUpper = 0;
  speechMouth.dimple = 0;
  speechMouth.cheek = 0;
  speechMouth.brow = Math.min(0.1, energy * 0.08 * a);
  speechMouth.tongue = 0;
  speechMouth.left = 0;
  speechMouth.right = 0;

  // Consonants: jaw eases down but stays slightly alive.
  if (closedAmt > 0.55) {
    speechMouth.upper *= 0.35;
    speechMouth.lower *= 0.4;
    speechMouth.jaw = Math.max(speechMouth.jaw * 0.55, 0.04 * a);
    speechMouth.smile *= 0.65;
    speechMouth.pucker *= 0.25;
  }

  // Between syllables: residual jaw for continuous professional speech.
  if (energy < 0.08 && holdOpen < 0.08) {
    speechMouth.jaw = Math.max(speechMouth.jaw, 0.045 * a);
    speechMouth.lower = Math.max(speechMouth.lower, 0.12 * a);
  }

  return speechMouth;
}
