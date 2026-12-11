/**
 * Simple local mood from conversation text.
 * Default = warm/smile. Angry only on clearly harsh language.
 * valence: -1 (angry) … 0 … +1 (happy)
 */

const POSITIVE = [
  "good", "great", "happy", "love", "lovely", "nice", "awesome", "amazing",
  "wonderful", "excellent", "thanks", "thank", "please", "hello", "hi", "hey",
  "beautiful", "glad", "joy", "smile", "fun", "cool", "best", "fine",
  "yes", "yeah", "yay", "congrats", "congratulations", "proud", "sweet",
  "kind", "friend", "appreciate", "helpful", "perfect", "wow", "okay", "ok",
];

// Only clear insults / hostility — not everyday words like "no" / "never".
const NEGATIVE = [
  "hate", "hateful", "angry", "mad at", "idiot", "stupid", "dumb", "ugly",
  "shut up", "kill you", "hate you", "disgust", "gross", "go away", "leave me",
  "useless", "terrible", "awful", "worst", "sucks", "rude", "moron", "damn you",
];

export const mood = {
  /** Default warm so she smiles unless talk is clearly hostile. */
  valence: 0.45,
  blend: 0.45,
};

/**
 * Score text → valence in [-1, 1].
 */
export function scoreSentiment(text) {
  const raw = (text || "").toLowerCase();
  if (!raw.trim()) return 0.35; // neutral chat still slightly warm
  let pos = 0;
  let neg = 0;
  for (const w of POSITIVE) {
    if (raw.includes(w)) pos += w.includes(" ") ? 1.4 : 1;
  }
  for (const w of NEGATIVE) {
    if (raw.includes(w)) neg += w.includes(" ") ? 1.8 : 1.2;
  }
  if (/!+/.test(raw) && pos >= neg) pos += 0.35;
  if (/\b(not|n't)\b.{0,12}\b(good|great|happy|love|nice)\b/.test(raw)) {
    pos = Math.max(0, pos - 1);
    neg += 0.5;
  }
  // Strong default warmth when nothing matches.
  if (pos < 0.2 && neg < 0.2) return 0.4;
  // Need clear negativity to go angry.
  if (neg > pos && neg >= 1.5) {
    return Math.max(-1, Math.min(-0.35, (pos - neg) / Math.max(2, pos + neg)));
  }
  const v = 0.25 + (pos - neg * 0.5) / Math.max(2.5, pos + neg);
  return Math.max(-0.2, Math.min(1, v));
}

/**
 * Update mood from heard + reply. Biased toward smile.
 */
export function setMoodFromConversation(heardText, replyText = "") {
  const heard = scoreSentiment(heardText);
  const reply = replyText && replyText.trim() ? scoreSentiment(replyText) : null;
  let v = reply == null ? heard : reply * 0.65 + heard * 0.35;
  // Floor: stay in smile territory unless strongly negative.
  if (v > -0.35) v = Math.max(0.35, v);
  mood.valence = Math.max(-1, Math.min(1, v));
  return mood.valence;
}

export function resetMood() {
  mood.valence = 0.45;
}

/**
 * Call once per frame — ease blend toward valence.
 * @param {{ decay?: boolean }} [opts] ease toward warm neutral when idle
 */
export function updateMoodBlend(opts = {}) {
  if (opts.decay) {
    mood.valence += (0.4 - mood.valence) * 0.015;
  }
  mood.blend += (mood.valence - mood.blend) * 0.1;
  return mood.blend;
}
