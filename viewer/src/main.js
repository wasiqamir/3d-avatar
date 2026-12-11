import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { hearing, onHearingChange, toggleHearing } from "./hearing.js";
import * as lipSync from "./lipSync.js";
import { speechMouth, updateSpeechMouth } from "./lipSync.js";
import { mood, resetMood, setMoodFromConversation, updateMoodBlend } from "./mood.js";
import { cancelReply, onReplyChange, reply, runReplyPipeline } from "./reply.js";

// Same module instance the render loop uses (for live debug / tests).
window.__lip = lipSync;

const ARKIT_52 = [
  "eyeBlinkLeft", "eyeLookDownLeft", "eyeLookInLeft", "eyeLookOutLeft",
  "eyeLookUpLeft", "eyeSquintLeft", "eyeWideLeft",
  "eyeBlinkRight", "eyeLookDownRight", "eyeLookInRight", "eyeLookOutRight",
  "eyeLookUpRight", "eyeSquintRight", "eyeWideRight",
  "jawForward", "jawLeft", "jawRight", "jawOpen",
  "mouthClose", "mouthFunnel", "mouthPucker", "mouthLeft", "mouthRight",
  "mouthSmileLeft", "mouthSmileRight", "mouthFrownLeft", "mouthFrownRight",
  "mouthDimpleLeft", "mouthDimpleRight", "mouthStretchLeft", "mouthStretchRight",
  "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper",
  "mouthPressLeft", "mouthPressRight", "mouthLowerDownLeft", "mouthLowerDownRight",
  "mouthUpperUpLeft", "mouthUpperUpRight",
  "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight",
  "cheekPuff", "cheekSquintLeft", "cheekSquintRight",
  "noseSneerLeft", "noseSneerRight", "tongueOut",
];

const MOUTH = new Set([
  "jawForward", "jawLeft", "jawRight", "jawOpen",
  "mouthClose", "mouthFunnel", "mouthPucker", "mouthLeft", "mouthRight",
  "mouthSmileLeft", "mouthSmileRight", "mouthFrownLeft", "mouthFrownRight",
  "mouthDimpleLeft", "mouthDimpleRight", "mouthStretchLeft", "mouthStretchRight",
  "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper",
  "mouthPressLeft", "mouthPressRight", "mouthLowerDownLeft", "mouthLowerDownRight",
  "mouthUpperUpLeft", "mouthUpperUpRight", "tongueOut",
]);

const BODY_BONES = ["mixamorigSpine", "mixamorigSpine1", "mixamorigSpine2", "mixamorigNeck", "mixamorigHead"];
const ARM_BONES = [
  "mixamorigLeftShoulder",
  "mixamorigRightShoulder",
  "mixamorigLeftArm",
  "mixamorigRightArm",
  "mixamorigLeftForeArm",
  "mixamorigRightForeArm",
];

const line = document.getElementById("line");
const title = document.getElementById("title");
const captions = document.getElementById("captions");
const captionLabel = document.getElementById("captionLabel");
const transcriptEl = document.getElementById("transcript");
const micBtn = document.getElementById("micBtn");
const micHint = document.getElementById("micHint");

/** Latest text the avatar has heard (step 3). Reply pipeline consumes this. */
export let avatarHeardText = "";
/** Latest spoken reply from Ollama (step 5). */
export let avatarReplyText = "";

function showCaption(text, label = "Heard") {
  if (!captions || !transcriptEl) return;
  if (captionLabel) captionLabel.textContent = label;
  transcriptEl.textContent = text;
  captions.classList.add("visible");
}

function hideCaption() {
  if (!captions) return;
  captions.classList.remove("visible");
  if (transcriptEl) transcriptEl.textContent = "";
}

let lastHeardEmitted = "";
let replyBusy = false;

function syncHearingUI(state) {
  micBtn.classList.remove("listening", "transcribing", "heard", "thinking", "speaking", "error");
  if (state.state === "listening") {
    cancelReply();
    replyBusy = false;
    lastHeardEmitted = "";
    title.textContent = "Listening";
    line.textContent = "Listening until you finish — waits ~1.8s of silence, then captions.";
    micHint.textContent = "Speak… waits until you stop";
    micBtn.classList.add("listening");
    hideCaption();
  } else if (state.state === "transcribing") {
    title.textContent = "Hearing";
    line.textContent = "Captioning…";
    micHint.textContent = "Hearing…";
    micBtn.classList.add("transcribing");
    hideCaption();
  } else if (state.state === "heard") {
    avatarHeardText = state.transcript;
    showCaption(state.transcript, "Heard");
    if (!replyBusy) {
      title.textContent = "Heard";
      line.textContent = "Replying…";
      micHint.textContent = "Thinking…";
      micBtn.classList.add("heard");
    }
    // Reply as soon as fast caption is ready.
    if (state.transcript && state.transcript !== lastHeardEmitted) {
      lastHeardEmitted = state.transcript;
      window.dispatchEvent(new CustomEvent("avatar-heard", { detail: { text: state.transcript } }));
      replyBusy = true;
      runReplyPipeline(state.transcript);
    }
  } else if (state.state === "error") {
    cancelReply();
    replyBusy = false;
    title.textContent = "Mic";
    line.textContent = state.error || "Hearing failed.";
    micHint.textContent = "Tap mic to retry";
    micBtn.classList.add("error");
    hideCaption();
  } else if (!replyBusy) {
    title.textContent = "Idle";
    line.textContent = "Blinks, eye drift, breathing, and a small sway. Mouth weights stay at 0.";
    micHint.textContent = "Tap mic to speak";
    micBtn.classList.remove("listening", "transcribing", "heard", "thinking", "speaking", "error");
    hideCaption();
  }
}

function syncReplyUI(state) {
  if (hearing.state === "listening" || hearing.state === "transcribing") return;

  micBtn.classList.remove("listening", "transcribing", "heard", "thinking", "speaking", "error");
  if (state.state === "thinking") {
    replyBusy = true;
    title.textContent = "Thinking";
    line.textContent = "Writing a short reply…";
    micHint.textContent = "Thinking…";
    micBtn.classList.add("thinking");
    if (state.heard) showCaption(state.heard, "Heard");
  } else if (state.state === "speaking") {
    replyBusy = true;
    title.textContent = "Speaking";
    line.textContent = "Speaking with lip sync…";
    micHint.textContent = "Speaking…";
    micBtn.classList.add("speaking");
    // Keep heard caption while she talks; reply caption appears after audio ends.
    if (state.heard) showCaption(state.heard, "Heard");
  } else if (state.state === "error") {
    replyBusy = false;
    title.textContent = "Reply";
    line.textContent = state.error || "Reply failed.";
    micHint.textContent = "Tap mic to try again";
    micBtn.classList.add("error");
  } else if (state.text) {
    replyBusy = false;
    avatarReplyText = state.text;
    title.textContent = "Replied";
    line.textContent = "Reply finished. Tap mic to speak again.";
    micHint.textContent = "Tap mic to speak again";
    micBtn.classList.add("heard");
    showCaption(state.text, "Reply");
  }
}

line.textContent = "Starting WebGL…";
let renderer;
try {
  renderer = new THREE.WebGLRenderer({
    antialias: true,
    powerPreference: "high-performance",
    failIfMajorPerformanceCaveat: false,
  });
} catch (err) {
  title.textContent = "WebGL error";
  line.textContent = `WebGL failed (${err?.message || err}). Close other 3D/avatar tabs, then hard-refresh this page (Ctrl+Shift+R).`;
  throw err;
}
const stage = document.getElementById("stage");
function stageSize() {
  const w = Math.max(1, stage?.clientWidth || innerWidth);
  const h = Math.max(1, stage?.clientHeight || innerHeight);
  return { w, h };
}

const { w: startW, h: startH } = stageSize();
renderer.setSize(startW, startH, false);
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
if (stage) stage.insertBefore(renderer.domElement, stage.firstChild);
else document.body.appendChild(renderer.domElement);
renderer.domElement.addEventListener("webglcontextlost", (event) => {
  event.preventDefault();
  title.textContent = "WebGL lost";
  line.textContent = "Graphics context lost — close other 3D tabs and refresh.";
});

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x1a1d24);
const camera = new THREE.PerspectiveCamera(24, startW / startH, 0.01, 100);
const controls = new OrbitControls(camera, renderer.domElement);
// Fixed portrait framing — no pointer drag/zoom/pan.
controls.enabled = false;
controls.enableRotate = false;
controls.enableZoom = false;
controls.enablePan = false;
controls.enableDamping = false;

scene.add(new THREE.HemisphereLight(0xfff4ea, 0x445566, 1.15));
const key = new THREE.DirectionalLight(0xffffff, 2.1);
key.position.set(0.6, 1.8, 1.4);
scene.add(key);
const fill = new THREE.DirectionalLight(0xc5d4e8, 0.7);
fill.position.set(-1.2, 1.2, 0.4);
scene.add(fill);

const weights = Object.fromEntries(ARKIT_52.map((name) => [name, 0]));
const axisX = new THREE.Vector3(1, 0, 0);
const axisZ = new THREE.Vector3(0, 0, 1);
const delta = new THREE.Quaternion();

line.textContent = "Loading Ch21 GLB…";
let gltf;
try {
  gltf = await new GLTFLoader().loadAsync("/Ch21_arkit.glb?v=12");
} catch (err) {
  line.textContent = `Failed to load GLB: ${err}`;
  throw err;
}
const root = gltf.scene;
scene.add(root);
line.textContent = "Posing and framing…";

const meshes = [];
const bones = {};
const teethMeshes = [];
root.traverse((obj) => {
  if (obj.isMesh && obj.morphTargetDictionary) meshes.push(obj);
  if (obj.isBone) bones[obj.name] = obj;
  if (obj.isMesh && /teeth/i.test(obj.name || "")) teethMeshes.push(obj);
});

// Keep teeth in original mouth place — only brighten (no geometry move; that put teeth on the face).
for (const mesh of teethMeshes) {
  mesh.visible = true;
  mesh.renderOrder = 2;
  mesh.frustumCulled = false;
  const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
  for (const mat of mats) {
    if (!mat) continue;
    mat.color?.setRGB(1, 0.99, 0.96);
    if (mat.emissive) mat.emissive.setRGB(0.12, 0.11, 0.1);
    mat.roughness = 0.42;
    mat.metalness = 0.04;
    mat.needsUpdate = true;
  }
}

window.__avatar = { root, scene, meshes, teethMeshes, weights, bones };

const needed = [...BODY_BONES, ...ARM_BONES];
const found = Object.keys(bones);
const missingBones = needed.filter((name) => !bones[name]);
if (missingBones.length) {
  const sample = found.filter((name) => /spine|neck|head|arm|shoulder/i.test(name)).join(", ") || found.slice(0, 8).join(", ");
  line.textContent = `Missing bones: ${missingBones.join(", ")}. Found ${found.length}: ${sample}`;
  throw new Error(line.textContent);
}

function poseFromRest(name, axis, angle) {
  delta.setFromAxisAngle(axis, angle);
  bones[name].quaternion.multiply(delta);
}

try {
  // Drop the Mixamo T-pose into a straight standing pose with arms at her sides.
  poseFromRest("mixamorigLeftShoulder", axisZ, THREE.MathUtils.degToRad(6));
  poseFromRest("mixamorigRightShoulder", axisZ, THREE.MathUtils.degToRad(-6));
  poseFromRest("mixamorigLeftArm", axisX, THREE.MathUtils.degToRad(86));
  poseFromRest("mixamorigRightArm", axisX, THREE.MathUtils.degToRad(86));
  poseFromRest("mixamorigLeftForeArm", axisX, THREE.MathUtils.degToRad(4));
  poseFromRest("mixamorigRightForeArm", axisX, THREE.MathUtils.degToRad(4));
  root.updateMatrixWorld(true);
  root.traverse((obj) => {
    if (obj.isSkinnedMesh) obj.skeleton.update();
  });
} catch (err) {
  line.textContent = `Pose failed: ${err}`;
  throw err;
}

const rest = Object.fromEntries(BODY_BONES.map((name) => [name, bones[name].quaternion.clone()]));

function frameCharacter() {
  root.updateMatrixWorld(true);
  // Anam-like portrait: head + upper chest/shoulders only (expressions readable).
  const headTop = bones.mixamorigHeadTop_End || bones.mixamorigHead;
  const head = bones.mixamorigHead;
  const chest = bones.mixamorigSpine2 || bones.mixamorigSpine1 || bones.mixamorigSpine;
  const leftShoulder = bones.mixamorigLeftShoulder;
  const rightShoulder = bones.mixamorigRightShoulder;
  const points = [headTop, head, chest, leftShoulder, rightShoulder]
    .filter(Boolean)
    .map((bone) => bone.getWorldPosition(new THREE.Vector3()));
  const box = new THREE.Box3().setFromPoints(points);
  // Portrait a bit lower: safe headroom + a little more upper chest in frame.
  box.min.y -= 0.055;
  box.max.y += 0.034;
  box.expandByScalar(0.006);
  const size = box.getSize(new THREE.Vector3());
  const center = box.getCenter(new THREE.Vector3());
  // Nudge framing down slightly from the tight top crop.
  const look = new THREE.Vector3(center.x, center.y - size.y * 0.02, center.z);
  const height = Math.max(size.y * 1.0, 0.01);
  const width = Math.max(size.x * 1.02, size.z * 0.88, 0.01);
  const padding = 1.05;
  const vFov = THREE.MathUtils.degToRad(camera.fov);
  const fitH = (height * padding) / (2 * Math.tan(vFov / 2));
  const fitW = (width * padding) / (2 * Math.tan(vFov / 2) * camera.aspect);
  const distance = Math.max(fitH, fitW);
  camera.position.set(look.x, look.y, look.z + distance);
  camera.near = Math.max(distance / 100, 0.01);
  camera.far = distance * 20;
  camera.updateProjectionMatrix();
  controls.target.copy(look);
  controls.minDistance = distance * 0.85;
  controls.maxDistance = distance * 1.35;
  controls.update();
}

frameCharacter();

let nextBlink = 0.8 + Math.random() * 1.6;
let blink = null;
/** 0 = idle face, 1 = full listening face (smoothed). */
let listenBlend = 0;

function isMicListening() {
  return hearing.state === "listening";
}

function updateFace(time) {
  for (const name of ARKIT_52) weights[name] = 0;

  // Ease in/out slowly so listening doesn't snap like a morph pose.
  listenBlend += ((isMicListening() ? 1 : 0) - listenBlend) * 0.06;

  if (!blink && time >= nextBlink) {
    const single = Math.random() < 0.18;
    const leftOnly = Math.random() < 0.5;
    blink = {
      t0: time,
      dur: 0.11 + Math.random() * 0.05,
      left: single && !leftOnly ? 0.25 : 1,
      right: single && leftOnly ? 0.25 : 1,
    };
  }
  if (blink) {
    const u = (time - blink.t0) / blink.dur;
    if (u >= 1) {
      blink = null;
      // Anam-like idle: slower blinks while listening.
      const gap = listenBlend > 0.5 ? 3.6 + Math.random() * 5.2 : 2.4 + Math.random() * 4.2;
      nextBlink = time + gap;
    } else {
      const amount = Math.sin(Math.min(u, 1) * Math.PI);
      weights.eyeBlinkLeft = amount * blink.left;
      weights.eyeBlinkRight = amount * blink.right;
    }
  }

  // Idle: soft eye drift. Listening: soft relaxed gaze toward camera.
  const idleYaw = Math.sin(time * 0.31) * 0.18 + Math.sin(time * 0.13 + 0.7) * 0.07;
  const idlePitch = Math.sin(time * 0.23 + 1.1) * 0.12 + Math.sin(time * 0.09) * 0.05;
  const listenYaw = Math.sin(time * 0.22) * 0.03;
  const listenPitch = Math.sin(time * 0.18 + 0.5) * 0.02;
  const yaw = idleYaw * (1 - listenBlend) + listenYaw * listenBlend;
  const pitch = idlePitch * (1 - listenBlend) + listenPitch * listenBlend;
  const lookUp = Math.max(0, pitch);
  const lookDown = Math.max(0, -pitch);
  const lookLeft = Math.max(0, yaw);
  const lookRight = Math.max(0, -yaw);
  weights.eyeLookUpLeft = lookUp;
  weights.eyeLookUpRight = lookUp;
  weights.eyeLookDownLeft = lookDown;
  weights.eyeLookDownRight = lookDown;
  weights.eyeLookOutLeft = lookLeft;
  weights.eyeLookInRight = lookLeft;
  weights.eyeLookInLeft = lookRight;
  weights.eyeLookOutRight = lookRight;

  for (const name of MOUTH) weights[name] = 0;

  const mouth = speechMouth;
  const speaking = mouth.active;
  const moodV = updateMoodBlend({
    // Ease back to warm smile after the turn.
    decay:
      !speaking
      && listenBlend < 0.15
      && reply.state !== "thinking"
      && reply.state !== "speaking",
  });
  // Smile by default while speaking; angry only if mood is clearly negative.
  const happy = Math.max(0.35, moodV);
  const angry = moodV < -0.35 ? Math.max(0, -moodV) : 0;
  const smileMode = !(angry > 0.4);

  // Listening: warm attentive smile + smiling eyes.
  if (listenBlend > 0.01 && !speaking) {
    const a = listenBlend;
    const soft = 0.96 + 0.04 * Math.sin(time * 0.7);
    // Soft mouth smile (low) + eye smile — avoid cheek/upper morphs that pull the nose.
    const listenSmile = (0.22 + happy * 0.14) * a * soft;
    weights.eyeWideLeft = 0.06 * a;
    weights.eyeWideRight = 0.06 * a;
    weights.eyeSquintLeft = (0.18 + happy * 0.14) * a * soft;
    weights.eyeSquintRight = weights.eyeSquintLeft;
    weights.browInnerUp = (0.14 + happy * 0.08) * a * soft;
    weights.browOuterUpLeft = 0.12 * a;
    weights.browOuterUpRight = 0.12 * a;
    weights.cheekSquintLeft = 0;
    weights.cheekSquintRight = 0;
    weights.mouthSmileLeft = listenSmile;
    weights.mouthSmileRight = listenSmile;
    weights.mouthDimpleLeft = 0;
    weights.mouthDimpleRight = 0;
    // No upper-lip while listening — avoids nose pull.
    weights.mouthUpperUpLeft = 0;
    weights.mouthUpperUpRight = 0;
    weights.jawOpen = 0.018 * a;
    weights.noseSneerLeft = 0;
    weights.noseSneerRight = 0;
    weights.mouthShrugUpper = 0;
    // If user already said something harsh while we're still in listen→think, slight concern.
    if (angry > 0.15) {
      weights.browDownLeft = 0.18 * angry * a;
      weights.browDownRight = 0.18 * angry * a;
      weights.browInnerUp = Math.max(weights.browInnerUp, 0.22 * angry * a);
      weights.mouthSmileLeft *= 1 - angry * 0.7;
      weights.mouthSmileRight *= 1 - angry * 0.7;
      weights.mouthFrownLeft = 0.2 * angry * a;
      weights.mouthFrownRight = 0.2 * angry * a;
    }
  }

  // Speaking: lip sync + clear brow/eye motion + mood.
  if (speaking) {
    const e = Math.max(0.15, mouth.energy || 0);
    // Stronger brow motion locked to speech energy (emphasis on louder bits).
    const browPulse = 0.5 + 0.5 * Math.sin(time * 2.6);
    const browAccent = 0.3 + 0.7 * Math.sin(time * 4.8 + e * 2.2);
    const browLift = 0.3 + 0.7 * Math.sin(time * 1.7 + 0.5);
    const browTalk = (0.18 + e * 0.32) * browPulse + e * 0.16 * browAccent + 0.06 * browLift;
    const eyePulse = 0.5 + 0.5 * Math.sin(time * 2.2 + 0.4);
    const eyeLookX = Math.sin(time * 0.9) * 0.04;
    const eyeLookY = Math.sin(time * 1.1 + 0.7) * 0.03;

    // More jaw + lower lip; smooth pulse, capped to avoid chin stretch.
    const jawPulse = 0.88 + 0.12 * Math.sin(time * 9.5 + e * 3.5);
    const jawSpeak = Math.min(0.34, Math.max(mouth.jaw, 0.07 + e * 0.18) * jawPulse);
    weights.jawOpen = jawSpeak;
    weights.jawForward = 0;
    weights.jawLeft = 0;
    weights.jawRight = 0;
    weights.mouthUpperUpLeft = 0;
    weights.mouthUpperUpRight = 0;
    weights.mouthLowerDownLeft = Math.min(0.72, Math.max(mouth.lower, 0.18 + e * 0.36));
    weights.mouthLowerDownRight = weights.mouthLowerDownLeft;
    weights.mouthStretchLeft = 0;
    weights.mouthStretchRight = 0;
    weights.mouthFunnel = 0;
    weights.mouthPucker = Math.min(0.1, mouth.pucker * 0.5);
    weights.mouthPressLeft = 0;
    weights.mouthPressRight = 0;
    weights.mouthShrugUpper = 0;
    weights.mouthShrugLower = 0;
    weights.mouthLeft = 0;
    weights.mouthRight = 0;
    weights.mouthClose = 0;
    weights.mouthRollLower = 0;
    weights.mouthRollUpper = 0;
    weights.tongueOut = 0;
    weights.cheekPuff = 0;
    weights.noseSneerLeft = 0;
    weights.noseSneerRight = 0;
    // mouthSmile / dimple / upper / stretch flare nostrils on Ch21 — keep off while speaking.
    weights.mouthSmileLeft = 0;
    weights.mouthSmileRight = 0;
    weights.mouthDimpleLeft = 0;
    weights.mouthDimpleRight = 0;
    weights.mouthFrownLeft = 0;
    weights.mouthFrownRight = 0;
    weights.mouthUpperUpLeft = 0;
    weights.mouthUpperUpRight = 0;
    weights.mouthStretchLeft = 0;
    weights.mouthStretchRight = 0;
    weights.mouthShrugUpper = 0;
    weights.mouthFunnel = 0;

    // Friendly look without nose morphs: eyes + brows (+ very light cheeks).
    const eyeSmile = smileMode
      ? Math.min(0.32, 0.16 + happy * 0.14 + e * 0.08)
      : 0.05;

    const cheekPulse = 0.8 + 0.2 * Math.sin(time * 3.1 + e * 2);
    const cheekTalk = Math.min(
      0.08,
      (0.02 + e * 0.05 + (smileMode ? 0.03 : 0)) * cheekPulse,
    );
    weights.cheekSquintLeft = cheekTalk;
    weights.cheekSquintRight = cheekTalk;

    // Soft eye drift while talking (alive gaze, not frozen).
    const lookUp = Math.max(0, eyeLookY);
    const lookDown = Math.max(0, -eyeLookY);
    const lookLeft = Math.max(0, eyeLookX);
    const lookRight = Math.max(0, -eyeLookX);
    weights.eyeLookUpLeft = Math.max(weights.eyeLookUpLeft, lookUp);
    weights.eyeLookUpRight = Math.max(weights.eyeLookUpRight, lookUp);
    weights.eyeLookDownLeft = Math.max(weights.eyeLookDownLeft, lookDown);
    weights.eyeLookDownRight = Math.max(weights.eyeLookDownRight, lookDown);
    weights.eyeLookOutLeft = Math.max(weights.eyeLookOutLeft, lookLeft);
    weights.eyeLookInRight = Math.max(weights.eyeLookInRight, lookLeft);
    weights.eyeLookInLeft = Math.max(weights.eyeLookInLeft, lookRight);
    weights.eyeLookOutRight = Math.max(weights.eyeLookOutRight, lookRight);

    if (smileMode) {
      // Smiley speaking face: clearer brow raises with speech.
      weights.browInnerUp = Math.min(0.55, 0.16 + browTalk * 1.25 + e * 0.1);
      weights.browOuterUpLeft = Math.min(0.48, 0.12 + browTalk * 1.05 + e * 0.06);
      weights.browOuterUpRight = Math.min(0.48, 0.12 + browTalk * 1.0 + e * 0.05);
      weights.browDownLeft = 0;
      weights.browDownRight = 0;
      weights.eyeWideLeft = Math.min(0.1, 0.03 + e * 0.04 * eyePulse);
      weights.eyeWideRight = weights.eyeWideLeft;
      weights.eyeSquintLeft = Math.min(0.3, eyeSmile * (0.85 + 0.15 * eyePulse));
      weights.eyeSquintRight = weights.eyeSquintLeft;
    } else {
      // Rare stern face only for clearly hostile talk.
      const stern = Math.min(1, angry);
      weights.mouthFrownLeft = 0.1 * stern;
      weights.mouthFrownRight = 0.1 * stern;
      weights.browDownLeft = Math.min(0.52, 0.28 * stern + browTalk * 0.45);
      weights.browDownRight = Math.min(0.5, 0.26 * stern + browTalk * 0.4);
      weights.browInnerUp = Math.min(0.42, 0.16 * stern + browTalk * 0.55);
      weights.browOuterUpLeft = Math.min(0.16, browTalk * 0.25);
      weights.browOuterUpRight = weights.browOuterUpLeft;
      weights.eyeSquintLeft = Math.min(0.22, 0.1 * stern + e * 0.06 * eyePulse);
      weights.eyeSquintRight = weights.eyeSquintLeft;
    }
  } else if (!speaking && (happy > 0.12 || angry > 0.12) && listenBlend < 0.2) {
    // After / between turns: keep a soft residual mood on the face.
    if (happy >= angry) {
      const h = happy * 0.85;
      weights.mouthSmileLeft = 0.22 * h;
      weights.mouthSmileRight = 0.22 * h;
      weights.mouthDimpleLeft = 0.06 * h;
      weights.mouthDimpleRight = 0.06 * h;
      weights.cheekSquintLeft = 0.1 * h;
      weights.cheekSquintRight = 0.1 * h;
      weights.eyeSquintLeft = 0.14 * h;
      weights.eyeSquintRight = 0.14 * h;
      weights.browOuterUpLeft = 0.06 * h;
      weights.browOuterUpRight = 0.06 * h;
    } else {
      const ang = angry * 0.85;
      weights.browDownLeft = 0.28 * ang;
      weights.browDownRight = 0.28 * ang;
      weights.browInnerUp = 0.14 * ang;
      weights.mouthFrownLeft = 0.18 * ang;
      weights.mouthFrownRight = 0.18 * ang;
      weights.eyeSquintLeft = 0.08 * ang;
      weights.eyeSquintRight = 0.08 * ang;
    }
  }

  for (const mesh of meshes) {
    const dict = mesh.morphTargetDictionary;
    const influences = mesh.morphTargetInfluences;
    for (const name of ARKIT_52) {
      const index = dict[name];
      if (index !== undefined) influences[index] = weights[name];
    }
    // Always lock nose-spreading morphs.
    for (const noseName of [
      "noseSneerLeft",
      "noseSneerRight",
      "mouthShrugUpper",
      "mouthUpperUpLeft",
      "mouthUpperUpRight",
      "mouthStretchLeft",
      "mouthStretchRight",
      "cheekPuff",
      "mouthFunnel",
    ]) {
      const index = dict[noseName];
      if (index !== undefined) influences[index] = 0;
    }
    // Speaking: also kill mouth smile/dimple (those widen the nose on Ch21).
    if (speaking) {
      for (const name of [
        "mouthSmileLeft",
        "mouthSmileRight",
        "mouthDimpleLeft",
        "mouthDimpleRight",
        "mouthShrugLower",
      ]) {
        const index = dict[name];
        if (index !== undefined) influences[index] = 0;
      }
      for (const name of ["cheekSquintLeft", "cheekSquintRight"]) {
        const index = dict[name];
        if (index !== undefined) {
          influences[index] = Math.min(0.08, influences[index] || 0);
        }
      }
    }
  }
}

function tilt(name, axis, angle) {
  delta.setFromAxisAngle(axis, angle);
  bones[name].quaternion.copy(rest[name]).multiply(delta);
}

function updateBody(time) {
  const breath = Math.sin(time * Math.PI * 2 * 0.2);
  tilt("mixamorigSpine", axisX, breath * 0.02);
  tilt("mixamorigSpine1", axisX, breath * 0.016);
  tilt("mixamorigSpine2", axisX, breath * 0.012);

  const idleSway = Math.sin(time * 0.45) * 0.65 + Math.sin(time * 0.17 + 1.4) * 0.35;
  // Listening: slow attentive nods + tiny lean-in (Anam idle vibe).
  const listenNod = Math.sin(time * 0.55) * 0.7 + Math.sin(time * 0.33 + 1.1) * 0.3;
  const listenSway = Math.sin(time * 0.28 + 0.4) * 0.55 + Math.sin(time * 0.15) * 0.35;
  const speakNod = Math.sin(time * 2.4) * 0.35 + Math.sin(time * 1.3 + 0.6) * 0.25;
  const a = listenBlend;
  const s = speechMouth.active ? 1 : 0;
  // Prefer speaking head motion when audio is playing.
  const neckZ = idleSway * 0.008 * (1 - a) * (1 - s) + listenSway * 0.006 * a * (1 - s) + speakNod * 0.004 * s;
  const headZ = idleSway * 0.012 * (1 - a) * (1 - s) + listenSway * 0.01 * a * (1 - s) + speakNod * 0.007 * s;
  const neckX = listenNod * 0.01 * a * (1 - s) + 0.01 * a * (1 - s) + speakNod * 0.012 * s;
  const headX = listenNod * 0.016 * a * (1 - s) + 0.008 * a * (1 - s) + speakNod * 0.018 * s;
  tilt("mixamorigNeck", axisZ, neckZ);
  tilt("mixamorigHead", axisZ, headZ);
  delta.setFromAxisAngle(axisX, neckX);
  bones.mixamorigNeck.quaternion.multiply(delta);
  delta.setFromAxisAngle(axisX, headX);
  bones.mixamorigHead.quaternion.multiply(delta);
}

function resizeStage() {
  const { w, h } = stageSize();
  camera.aspect = w / h;
  renderer.setSize(w, h, false);
  camera.updateProjectionMatrix();
  frameCharacter();
}

addEventListener("resize", resizeStage);
if (typeof ResizeObserver !== "undefined" && stage) {
  new ResizeObserver(() => resizeStage()).observe(stage);
}

const clock = new THREE.Clock();
line.textContent = "Blinks, eye drift, breathing, and a small sway. Mouth weights stay at 0.";

micBtn.addEventListener("click", () => {
  if (replyBusy) cancelReply();
  replyBusy = false;
  toggleHearing();
});
onHearingChange(syncHearingUI);
onReplyChange(syncReplyUI);

renderer.setAnimationLoop(() => {
  const time = clock.getElapsedTime();
  updateSpeechMouth(time);
  updateFace(time);
  updateBody(time);
  controls.update();
  renderer.render(scene, camera);
});
