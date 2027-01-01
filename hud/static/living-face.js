"use strict";

// Puts Orion's living face in the Core. It reads the state the HUD already
// shows (data-core-state, data-attention-target) and only draws. It holds no
// runtime, approval, memory or microphone authority and uses no camera.
//
// The glass orb stays underneath as the fallback. It is shown whenever 3D
// drawing is missing, software-only or lost. Add ?face=orb to the address to
// use the orb on purpose.

import { createFaceMotion, faceModeFor } from "./living-face-motion.js";
import { FACE_FRAGMENT_SHADER, FACE_VERTEX_SHADER } from "./living-face-shader.js";

const FRAME_MS = 31; // about 30 pictures a second
const QUALITY_STEPS = Object.freeze([1.35, 1, .75, .55]);
const VIEW = Object.freeze([2.72, -.13]); // units shown top to bottom, center height
const SCALARS = Object.freeze({
  uLow: "low", uFrown: "frown", uMouth: "mouth", uSmile: "smile",
  uGlow: "glow", uTime: "time", uPupil: "pupil",
});

// Names used by software stand-ins for a graphics card.
const SOFTWARE_3D = /swiftshader|software|basic render|llvmpipe/i;

const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

function multiply(a, b) {
  const out = [];
  for (let row = 0; row < 3; row += 1) {
    for (let column = 0; column < 3; column += 1) {
      out.push(a[row * 3] * b[column] + a[row * 3 + 1] * b[3 + column] + a[row * 3 + 2] * b[6 + column]);
    }
  }
  return out;
}

// Viewer space to head space, in the column order WebGL expects.
export function headRotation({ yaw, pitch, roll }) {
  const [cy, sy, cp, sp, cr, sr] = [
    Math.cos(yaw), Math.sin(yaw), Math.cos(pitch), Math.sin(pitch), Math.cos(roll), Math.sin(roll),
  ];
  const m = multiply(
    [cy, 0, -sy, 0, 1, 0, sy, 0, cy],
    multiply([1, 0, 0, 0, cp, sp, 0, -sp, cp], [cr, -sr, 0, sr, cr, 0, 0, 0, 1]),
  );
  return [m[0], m[3], m[6], m[1], m[4], m[7], m[2], m[5], m[8]];
}

function createPainter(canvas) {
  const gl = canvas.getContext("webgl", {
    premultipliedAlpha: true,
    antialias: false,
    // A computer that can only fake 3D would spend its processor on this.
    failIfMajorPerformanceCaveat: true,
  });
  if (!gl) return null;
  const info = gl.getExtension("WEBGL_debug_renderer_info");
  if (info && SOFTWARE_3D.test(String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL)))) return null;

  const compile = (type, source) => {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    return shader;
  };
  const program = gl.createProgram();
  gl.attachShader(program, compile(gl.VERTEX_SHADER, FACE_VERTEX_SHADER));
  gl.attachShader(program, compile(gl.FRAGMENT_SHADER, FACE_FRAGMENT_SHADER));
  gl.bindAttribLocation(program, 0, "a");
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return null;
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  const uniform = Object.fromEntries(
    ["uRes", "uFrame", "uRot", "uGaze", "uOpen", "uBrow", ...Object.keys(SCALARS)]
      .map((name) => [name, gl.getUniformLocation(program, name)]),
  );

  return (pose, quality) => {
    const scale = Math.min(window.devicePixelRatio || 1, quality);
    const width = Math.round(canvas.clientWidth * scale);
    const height = Math.round(canvas.clientHeight * scale);
    if (!width || !height) return;
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }
    gl.viewport(0, 0, width, height);
    gl.uniform2f(uniform.uRes, width, height);
    gl.uniform2f(uniform.uFrame, ...VIEW);
    gl.uniformMatrix3fv(uniform.uRot, false, headRotation(pose));
    gl.uniform2f(uniform.uGaze, ...pose.eye);
    gl.uniform2f(uniform.uOpen, pose.open, pose.open);
    gl.uniform2f(uniform.uBrow, ...pose.brow);
    for (const [name, key] of Object.entries(SCALARS)) gl.uniform1f(uniform[name], pose[key]);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
}

export function installLivingFace(root, {
  workspace = null,
  chat = null,
  work = null,
  question = null,
  composer = null,
  onMove = () => {},
} = {}) {
  const none = { active: () => false, speak() {}, stats: () => null };
  const stage = root?.querySelector(".core-visual");
  if (!stage || new URLSearchParams(window.location.search).get("face") === "orb") return none;

  const canvas = document.createElement("canvas");
  canvas.className = "living-face";
  canvas.setAttribute("aria-hidden", "true");
  stage.append(canvas);
  let paint = createPainter(canvas);
  if (!paint) {
    canvas.remove();
    return none;
  }

  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  const places = { chat, work, question };
  const now = () => performance.now();
  let talkUntil = 0;
  let typingUntil = 0;
  let onScreen = true;
  let quality = 0;
  let previous = 0;
  let frames = 0;
  let slowFrames = 0;
  let pointer = [0, 0];

  // Direction from his face to something visible on the page.
  function toward(x, y) {
    const box = stage.getBoundingClientRect();
    return [
      clamp((x - box.left - box.width / 2) / (window.innerWidth * .5), -1, 1),
      clamp((box.top + box.height / 2 - y) / (window.innerHeight * .5), -1, 1),
    ];
  }
  function directionTo(element) {
    if (!element?.getClientRects().length) return null;
    const box = element.getBoundingClientRect();
    if (box.bottom <= 0 || box.right <= 0 || box.top >= window.innerHeight || box.left >= window.innerWidth) {
      return null;
    }
    return toward(box.left + box.width / 2, box.top + Math.min(box.height / 2, 160));
  }

  const motion = createFaceMotion({ place: (name) => directionTo(places[name]) });

  function voiceIsListening() {
    return Boolean(document.querySelector("#voiceButton[aria-pressed='true']"));
  }

  function currentMode() {
    const mode = faceModeFor(root.dataset.coreState);
    if (mode === "think" && now() < talkUntil) return "talk";
    if (mode === "rest" && (voiceIsListening() || now() < typingUntil)) return "listen";
    return mode;
  }

  function syncMode() {
    const mode = currentMode();
    if (motion.setMode(mode)) root.dataset.faceMode = mode;
  }

  const visible = () => onScreen
    && document.visibilityState !== "hidden"
    && (!workspace || workspace.dataset.workspace === "conversation");

  function still() {
    syncMode();
    const pose = motion.settle();
    paint?.(pose, QUALITY_STEPS[0]);
    onMove(0, 0);
  }

  // If pictures arrive late for a while, draw fewer pixels. The look stays.
  function watchSpeed(gap) {
    frames += 1;
    if (gap > FRAME_MS * 1.9) slowFrames += 1;
    if (frames < 90) return;
    if (slowFrames > 40 && quality < QUALITY_STEPS.length - 1) quality += 1;
    frames = slowFrames = 0;
  }

  function frame(time) {
    window.requestAnimationFrame(frame);
    if (!paint || reduced.matches || !visible()) {
      previous = 0;
      return;
    }
    if (previous && time - previous < FRAME_MS - 2) return;
    const gap = previous ? time - previous : FRAME_MS;
    previous = time;
    watchSpeed(gap);
    syncMode();
    const dt = Math.min(.05, gap / 1000);
    motion.step(dt / 2);
    const pose = motion.step(dt / 2);
    paint(pose, QUALITY_STEPS[quality]);
    onMove(-pose.yaw * 14, -pose.pitch * 14);
  }

  function setActive(active) {
    if (active) root.dataset.face = "living";
    else delete root.dataset.face;
  }

  canvas.addEventListener("webglcontextlost", (event) => {
    event.preventDefault();
    paint = null;
    setActive(false);
  });
  canvas.addEventListener("webglcontextrestored", () => {
    paint = createPainter(canvas);
    setActive(Boolean(paint));
    if (paint && reduced.matches) still();
  });
  reduced.addEventListener("change", () => {
    previous = 0;
    if (reduced.matches) still();
  });
  new IntersectionObserver((entries) => {
    onScreen = entries[entries.length - 1].isIntersecting;
  }).observe(canvas);
  new ResizeObserver(() => {
    if (paint && reduced.matches) still();
  }).observe(canvas);

  // The HUD already decides what deserves his attention. Follow it.
  new MutationObserver(() => {
    syncMode();
    const target = root.dataset.attentionTarget;
    if (target) motion.attend(directionTo(document.getElementById(target)), 2.6);
    if (paint && reduced.matches) still();
  }).observe(root, { attributes: true, attributeFilter: ["data-core-state", "data-attention-target"] });

  window.addEventListener("pointermove", (event) => {
    if (motion.snapshot().mode !== "rest") return;
    if (Math.hypot(event.clientX - pointer[0], event.clientY - pointer[1]) < 26) return;
    pointer = [event.clientX, event.clientY];
    motion.attend(toward(event.clientX, event.clientY), 2.2);
  }, { passive: true });
  composer?.addEventListener("input", () => {
    typingUntil = now() + 2400;
    syncMode();
    const box = composer.getBoundingClientRect();
    const along = Math.min(box.width, 24 + String(composer.value || "").length * 8);
    motion.attend(toward(box.left + along, box.top + 20), 1.6);
  });
  canvas.addEventListener("click", () => motion.greet());

  root.dataset.faceMode = "rest";
  setActive(true);
  syncMode();
  if (reduced.matches) still();
  window.requestAnimationFrame(frame);

  return {
    active: () => Boolean(paint),

    // Words are arriving on screen right now.
    speak() {
      talkUntil = now() + 900;
      motion.speak();
    },

    stats: () => ({
      active: Boolean(paint),
      mode: motion.snapshot().mode,
      quality: QUALITY_STEPS[quality],
      pixels: [canvas.width, canvas.height],
    }),
  };
}
