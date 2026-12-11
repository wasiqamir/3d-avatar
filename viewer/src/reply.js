/**
 * Heard → Ollama reply → Piper speak → lip-sync play → reply caption after audio.
 */

import {
  bindLipSyncAudio,
  clearLipSync,
  prepareLipSync,
} from "./lipSync.js";
import { resetMood, setMoodFromConversation } from "./mood.js";

export const reply = {
  state: "idle", // idle | thinking | speaking | error
  heard: "",
  text: "",
  error: "",
  listeners: new Set(),
};

let requestId = 0;
let currentAudio = null;
let currentObjectUrl = null;

function emit() {
  for (const fn of reply.listeners) fn(reply);
}

export function onReplyChange(fn) {
  reply.listeners.add(fn);
  fn(reply);
  return () => reply.listeners.delete(fn);
}

function setReply(partial) {
  Object.assign(reply, partial);
  emit();
}

function stopAudio(clearLips = true) {
  if (clearLips) clearLipSync();
  if (currentAudio) {
    try {
      currentAudio.pause();
      currentAudio.src = "";
    } catch {
      /* ignore */
    }
    currentAudio = null;
  }
  if (currentObjectUrl) {
    URL.revokeObjectURL(currentObjectUrl);
    currentObjectUrl = null;
  }
}

export function cancelReply() {
  requestId += 1;
  stopAudio(true);
  resetMood();
  setReply({ state: "idle", error: "" });
}

async function fetchReply(text) {
  const res = await fetch("/api/reply", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Reply failed (${res.status})`);
  const answer = (data.reply || "").trim();
  if (!answer) throw new Error("Empty reply from Ollama");
  return answer;
}

async function fetchSpeech(text) {
  const res = await fetch("/api/speak", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  if (!res.ok) {
    let message = `Speak failed (${res.status})`;
    try {
      const data = await res.json();
      if (data.error) message = data.error;
    } catch {
      /* ignore */
    }
    throw new Error(message);
  }
  return res.blob();
}

function playWavBlob(blob) {
  return new Promise((resolve, reject) => {
    // Keep prepared envelope; only replace the previous audio element.
    stopAudio(false);
    currentObjectUrl = URL.createObjectURL(blob);
    const audio = new Audio(currentObjectUrl);
    currentAudio = audio;
    bindLipSyncAudio(audio);
    audio.onended = () => {
      clearLipSync();
      resolve();
    };
    audio.onerror = () => {
      clearLipSync();
      reject(new Error("Audio playback failed"));
    };
    const playPromise = audio.play();
    if (playPromise && typeof playPromise.then === "function") {
      playPromise.catch((err) => {
        clearLipSync();
        reject(err);
      });
    }
  });
}

/** Run reply pipeline: speak with lip sync, then show reply caption. */
export async function runReplyPipeline(heardText) {
  const text = (heardText || "").trim();
  if (!text) return;

  const id = ++requestId;
  stopAudio();
  // React early to what the user said (smile / concern) while she thinks.
  setMoodFromConversation(text, "");
  setReply({
    state: "thinking",
    heard: text,
    text: "",
    error: "",
  });

  try {
    const answer = await fetchReply(text);
    if (id !== requestId) return;

    // Final mood from her reply + what she heard (good → smile, bad → angry).
    setMoodFromConversation(text, answer);

    setReply({
      state: "speaking",
      heard: text,
      text: "",
      error: "",
    });

    const wav = await fetchSpeech(answer);
    if (id !== requestId) return;

    await prepareLipSync(wav, answer);
    if (id !== requestId) return;

    await playWavBlob(wav);
    if (id !== requestId) return;

    setReply({
      state: "idle",
      heard: text,
      text: answer,
      error: "",
    });
    window.dispatchEvent(
      new CustomEvent("avatar-replied", { detail: { heard: text, reply: answer } }),
    );
  } catch (err) {
    if (id !== requestId) return;
    stopAudio();
    setReply({
      state: "error",
      error: err?.message || String(err),
    });
  }
}
