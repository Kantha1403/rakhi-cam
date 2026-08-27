"""
Rakhi Roast Cam — single-file version.

Flow: land -> solve a multiplication challenge (with a troll built in) ->
open camera -> align wrist in the guide circle -> capture (rakhi drawn onto
the photo via canvas) -> save.

Run:
    pip install flask
    python rakhi_cam.py

Camera access requires https:// or localhost — see the note at the
bottom of this file for getting a shareable https link.
"""

import os
from flask import Flask, render_template_string, Response

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Inlined assets. Kept as top-level constants (not f-strings) so Jinja's
# `{{ }}` / `{% %}` syntax below isn't accidentally consumed by Python.
# ---------------------------------------------------------------------------

STYLE_CSS = """
:root {
  --maroon-950:#240509; --maroon-900:#31090e; --maroon-800:#421019;
  --thread-red:#c1272d; --gold:#d4a017; --marigold:#e8871e;
  --cream:#f5e6d3; --cream-dim:#cbb49a;
  --font-display:"Cormorant Garamond",serif; --font-body:"Poppins",sans-serif;
}
* { box-sizing: border-box; }
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: 0.001ms !important; transition-duration: 0.001ms !important; }
}
body {
  margin: 0; min-height: 100vh;
  background: radial-gradient(ellipse at top, var(--maroon-900), var(--maroon-950) 70%);
  color: var(--cream); font-family: var(--font-body);
  display: flex; flex-direction: column;
}
.thread-border {
  height: 10px; flex-shrink: 0;
  background: repeating-linear-gradient(115deg, var(--thread-red) 0 10px, var(--gold) 10px 20px, var(--marigold) 20px 30px);
}
.wrap { flex: 1; max-width: 640px; width: 100%; margin: 0 auto; padding: 4rem 1.5rem 3rem; }
.wrap--center { text-align: center; display: flex; flex-direction: column; align-items: center; }
.eyebrow { font-size: 0.8rem; letter-spacing: 0.18em; text-transform: uppercase; color: var(--marigold); margin: 0 0 0.75rem; }
.hero-title { font-family: var(--font-display); font-weight: 600; font-size: clamp(2.2rem, 6vw, 3.2rem); line-height: 1.1; margin: 0 0 0.75rem; }
.hero-title--sm { font-size: clamp(1.7rem, 5vw, 2.3rem); }
.hero-sub { color: var(--cream-dim); font-size: 1.05rem; margin: 0 0 2.5rem; max-width: 40ch; }
.wrap--center .hero-sub { margin-left: auto; margin-right: auto; }
.btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 0.4rem;
  font-weight: 600; font-size: 1rem; text-decoration: none; border: none;
  border-radius: 999px; padding: 0.9rem 1.9rem; cursor: pointer;
}
.btn--primary { background: linear-gradient(120deg, var(--marigold), var(--thread-red)); color: var(--cream); }
.btn--primary:hover, .btn--primary:focus-visible { filter: brightness(1.08); outline: 2px solid var(--gold); outline-offset: 2px; }
.btn--ghost { background: transparent; color: var(--cream); border: 1px solid rgba(245,230,211,0.4); }
.btn--ghost:hover, .btn--ghost:focus-visible { border-color: var(--gold); outline: none; }
.btn-text { margin-top: 1rem; color: var(--cream-dim); font-size: 0.9rem; text-decoration: underline; }
.btn-text:hover, .btn-text:focus-visible { color: var(--gold); }
.controls { display: flex; gap: 0.8rem; margin: 1.6rem 0 0.5rem; }

/* Challenge page */
.equation { font-family: var(--font-display); font-size: clamp(2.4rem, 9vw, 3.6rem); font-weight: 600; margin: 0 0 2rem; letter-spacing: 0.02em; }
.answer-form { display: flex; gap: 0.6rem; width: 100%; max-width: 320px; }
.answer-input {
  flex: 1; font-size: 1.3rem; text-align: center; padding: 0.8rem 1rem; border-radius: 12px;
  border: 1px solid rgba(212,160,23,0.35); background: var(--maroon-800); color: var(--cream);
  font-family: var(--font-body);
}
.answer-input:focus-visible { outline: 2px solid var(--gold); outline-offset: 2px; }
.feedback { min-height: 1.6em; margin: 1.2rem 0 0; font-size: 1rem; }
.feedback--wrong { color: var(--thread-red); }
.feedback--tricked { color: var(--marigold); font-weight: 600; }
.feedback--correct { color: var(--gold); font-weight: 600; }

/* Camera page */
.camera-frame {
  position: relative; width: 100%; max-width: 380px; aspect-ratio: 3/4;
  border-radius: 20px; overflow: hidden; background: var(--maroon-800);
  border: 1px solid rgba(212,160,23,0.25); margin: 0 auto;
}
.camera-frame video, .camera-frame__canvas { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.wrist-guide {
  position: absolute; top: 55%; left: 50%; width: 32%; aspect-ratio: 1;
  transform: translate(-50%, -50%); border: 2px dashed var(--gold); border-radius: 50%;
  display: flex; align-items: center; justify-content: center; pointer-events: none;
}
.wrist-guide__label {
  font-size: 0.7rem; letter-spacing: 0.08em; text-transform: uppercase; color: var(--gold);
  background: rgba(36,5,9,0.65); padding: 0.2rem 0.5rem; border-radius: 999px;
}
.camera-frame__status { position: absolute; bottom: 0.8rem; left: 0.8rem; right: 0.8rem; margin: 0; font-size: 0.85rem; text-align: center; }
.done-message { font-family: var(--font-display); font-weight: 600; font-size: clamp(1.6rem, 5vw, 2.2rem); color: var(--gold); margin: 1.2rem 0 0; }
"""

# ---------------------------------------------------------------------------
# Challenge logic. One responsibility each: generate a problem, judge an
# answer, react to the "left the tab" signal. checkAnswer is pure (same
# inputs -> same output) so it's trivial to reason about independent of the
# DOM code that calls it.
# ---------------------------------------------------------------------------
CHALLENGE_JS = """
"use strict";

let current = { a: 0, b: 0 };
let hasBeenTricked = false;

function randomOperand() {
  const digits = Math.random() < 0.5 ? 2 : 3;
  const min = 10 ** (digits - 1);
  const max = 10 ** digits - 1;
  return Math.floor(Math.random() * (max - min + 1)) + min;
}

function generateProblem() {
  return { a: randomOperand(), b: randomOperand() };
}

function renderProblem(problem) {
  document.getElementById("equation").textContent = problem.a + " \\u00D7 " + problem.b + " = ?";
}

function newProblem() {
  current = generateProblem();
  renderProblem(current);
}

// Pure judge: 'tricked' (the answer was literally 0), 'correct', or 'wrong'.
// Kept separate from DOM handling so the rule itself is a one-line read.
function checkAnswer(rawValue, problem) {
  const trimmed = rawValue.trim();
  if (trimmed === "0") return "tricked";
  const numeric = Number(trimmed);
  if (!Number.isFinite(numeric) || trimmed === "") return "wrong";
  return numeric === problem.a * problem.b ? "correct" : "wrong";
}

function setFeedback(message, variant) {
  const el = document.getElementById("feedback");
  el.textContent = message;
  el.className = "feedback" + (variant ? " feedback--" + variant : "");
}

function handleSubmit(event) {
  event.preventDefault();
  const input = document.getElementById("answer-input");
  const result = checkAnswer(input.value, current);

  if (result === "tricked") {
    hasBeenTricked = true;
    setFeedback("Ha, tricked you! You need to give the real answer \\uD83D\\uDE02", "tricked");
    newProblem();
    input.value = "";
    input.focus();
    return;
  }

  if (result === "wrong") {
    setFeedback("Not quite — try again.", "wrong");
    input.value = "";
    input.focus();
    return;
  }

  // Only tease about the 0 trick if they never actually tried it — once
  // they've been caught, the joke's spent, so give a plain go-ahead.
  const message = hasBeenTricked
    ? "Good, now you can go to the next step!"
    : "Well done! (Though honestly, even if you'd written 0, I'd probably have been generous enough to let you through \\uD83D\\uDE0F)";
  setFeedback(message, "correct");
  document.getElementById("submit-btn").hidden = true;
  document.getElementById("next-btn").hidden = false;
}

// If they switch tabs to reach for a calculator (or hit the browser's back
// button and land here from cache), swap in a new problem so the answer
// they bring back doesn't apply.
function handleReturnToTab() {
  if (document.visibilityState === "visible") {
    newProblem();
  }
}

function wireUp() {
  newProblem();
  document.getElementById("answer-form").addEventListener("submit", handleSubmit);
  document.addEventListener("visibilitychange", handleReturnToTab);
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) newProblem();
  });
}

document.addEventListener("DOMContentLoaded", wireUp);
"""

CAMERA_JS = """
"use strict";
let activeStream = null;

function getElements() {
  return {
    video: document.getElementById("video"),
    canvas: document.getElementById("canvas"),
    frame: document.getElementById("camera-frame"),
    guide: document.getElementById("wrist-guide"),
    status: document.getElementById("camera-status"),
    controlsIdle: document.getElementById("controls-idle"),
    controlsLive: document.getElementById("controls-live"),
    controlsDone: document.getElementById("controls-done"),
    doneMessage: document.getElementById("done-message"),
    startBtn: document.getElementById("start-btn"),
    captureBtn: document.getElementById("capture-btn"),
    retakeBtn: document.getElementById("retake-btn"),
    saveBtn: document.getElementById("save-btn"),
  };
}

function setStatus(el, message) { if (el) el.textContent = message; }

function showState(els, state) {
  const isIdle = state === "idle", isLive = state === "live", isDone = state === "done";
  els.controlsIdle.hidden = !isIdle;
  els.controlsLive.hidden = !isLive;
  els.controlsDone.hidden = !isDone;
  els.video.hidden = isDone;
  els.canvas.hidden = !isDone;
  els.guide.hidden = isDone;
  els.doneMessage.hidden = !isDone;
}

function describeCameraError(error) {
  switch (error && error.name) {
    case "NotAllowedError":
    case "PermissionDeniedError":
      return "Camera access was denied. Allow camera permission for this site in your browser settings, then reload.";
    case "NotFoundError":
    case "DevicesNotFoundError":
      return "No camera was found on this device.";
    case "NotReadableError":
      return "The camera is already in use by another app. Close it and try again.";
    default:
      return "Couldn't access the camera. Try a different browser or device.";
  }
}

async function acquireStream() {
  // Rear camera first: you hold the phone and present your wrist to it,
  // the way you'd photograph any object. Front camera forces you to
  // frame your own wrist while looking at your face, which is why it
  // kept landing on shoulders/collarbones instead. Fall back to
  // whatever camera exists (e.g. a laptop only has a front-facing one).
  const attempts = [
    { video: { facingMode: { ideal: "environment" }, width: { ideal: 1080 }, height: { ideal: 1440 } }, audio: false },
    { video: true, audio: false },
  ];
  let lastError;
  for (const constraints of attempts) {
    try {
      return await navigator.mediaDevices.getUserMedia(constraints);
    } catch (error) {
      lastError = error;
    }
  }
  throw lastError;
}

async function startCamera(els) {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    setStatus(els.status, "This browser doesn't support camera access.");
    return;
  }
  try {
    activeStream = await acquireStream();
    els.video.srcObject = activeStream;
    await els.video.play();
    setStatus(els.status, "");
    showState(els, "live");
  } catch (error) {
    setStatus(els.status, describeCameraError(error));
  }
}

function stopCamera() {
  if (!activeStream) return;
  activeStream.getTracks().forEach((track) => track.stop());
  activeStream = null;
}

function mapGuideToVideoCoords(video, guideEl, frameEl) {
  const vw = video.videoWidth, vh = video.videoHeight;
  if (!vw || !vh) return null;
  const frameRect = frameEl.getBoundingClientRect();
  const guideRect = guideEl.getBoundingClientRect();
  if (frameRect.width === 0 || frameRect.height === 0) return null;

  const frameAspect = frameRect.width / frameRect.height;
  const videoAspect = vw / vh;
  let renderedWidth, renderedHeight, offsetX, offsetY;
  if (videoAspect > frameAspect) {
    renderedHeight = frameRect.height;
    renderedWidth = renderedHeight * videoAspect;
    offsetX = (renderedWidth - frameRect.width) / 2;
    offsetY = 0;
  } else {
    renderedWidth = frameRect.width;
    renderedHeight = renderedWidth / videoAspect;
    offsetX = 0;
    offsetY = (renderedHeight - frameRect.height) / 2;
  }
  const scale = vw / renderedWidth;
  const guideCenterX = guideRect.left - frameRect.left + guideRect.width / 2 + offsetX;
  const guideCenterY = guideRect.top - frameRect.top + guideRect.height / 2 + offsetY;
  return { x: guideCenterX * scale, y: guideCenterY * scale, radius: (guideRect.width / 2) * scale };
}

// Each visual layer is its own function so the composition (band, then
// beads, then tails) reads top-to-bottom the same way the drawing builds
// up, and any one layer can be restyled without touching the others.
function drawThreadBand(ctx, x, y, radius) {
  ctx.save();
  ctx.strokeStyle = "#A81C24";
  ctx.lineWidth = radius * 0.16;
  ctx.lineCap = "round";
  ctx.beginPath();
  // Flatter, narrower ellipse than before — a tall band read as a
  // floating ring rather than something actually wrapped around a wrist.
  ctx.ellipse(x, y, radius * 0.85, radius * 0.26, 0, 0, Math.PI * 2);
  ctx.stroke();

  // Braided look: short alternating gold/cream dashes layered on top of
  // the solid red base, mimicking twisted thread instead of a flat band.
  ctx.save();
  ctx.setLineDash([radius * 0.09, radius * 0.09]);
  ctx.lineWidth = radius * 0.08;
  ctx.strokeStyle = "#E8B84B";
  ctx.beginPath();
  ctx.ellipse(x, y, radius * 0.85, radius * 0.26, 0, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();

  // Sheen: a lighter partial arc along the top edge suggests woven thread
  // catching light, rather than a flat-filled ring.
  ctx.strokeStyle = "rgba(255, 214, 170, 0.35)";
  ctx.lineWidth = radius * 0.04;
  ctx.beginPath();
  ctx.ellipse(x, y - radius * 0.06, radius * 0.8, radius * 0.22, 0, Math.PI * 1.15, Math.PI * 1.85);
  ctx.stroke();
  ctx.restore();
}

function drawBead(ctx, x, y, beadRadius, baseColor, highlightColor) {
  const gradient = ctx.createRadialGradient(
    x - beadRadius * 0.35, y - beadRadius * 0.35, beadRadius * 0.1,
    x, y, beadRadius
  );
  gradient.addColorStop(0, highlightColor);
  gradient.addColorStop(1, baseColor);

  ctx.save();
  ctx.fillStyle = gradient;
  ctx.beginPath();
  ctx.arc(x, y, beadRadius, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = "rgba(0, 0, 0, 0.18)";
  ctx.lineWidth = Math.max(1, beadRadius * 0.08);
  ctx.stroke();
  ctx.restore();
}

function drawFlowerMotif(ctx, x, y, petalRadius, petalColor) {
  // Six petals arranged around the center — this sits *behind* the focal
  // bead (drawn after) so it reads as a backing flower the bead is set
  // into, the way real rakhi centerpieces are layered.
  const petalCount = 6;
  ctx.save();
  ctx.fillStyle = petalColor;
  for (let i = 0; i < petalCount; i++) {
    const angle = (i / petalCount) * Math.PI * 2;
    const px = x + Math.cos(angle) * petalRadius * 0.7;
    const py = y + Math.sin(angle) * petalRadius * 0.7;
    ctx.beginPath();
    ctx.ellipse(px, py, petalRadius * 0.55, petalRadius * 0.32, angle, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

function drawBeadRow(ctx, x, y, radius) {
  const gold = { base: "#B8860B", highlight: "#F4D06F" };
  const maroon = { base: "#7A1520", highlight: "#D65D5D" };
  const focal = { base: "#C46A12", highlight: "#F6A94F" };

  const count = 7;
  // Narrower spread and shallower arc than before, to stay within the
  // flatter band's width instead of overflowing past its edges.
  const spread = radius * 1.1;
  const positions = [];
  for (let i = 0; i < count; i++) {
    const t = i / (count - 1); // 0..1 across the row
    const bx = x + (t - 0.5) * spread;
    const arc = Math.sqrt(Math.max(0, 1 - Math.pow((t - 0.5) * 2, 2)));
    const by = y - radius * 0.16 * arc;
    positions.push({ bx, by, isCenter: i === Math.floor(count / 2) });
  }

  // Flower backing goes down first so the focal bead sits "in" it rather
  // than the two competing as separate flat shapes.
  const centerPos = positions.find((p) => p.isCenter);
  drawFlowerMotif(ctx, centerPos.bx, centerPos.by, radius * 0.3, "#F6D28A");

  // Small gold accent rings between neighboring beads add texture without
  // competing for attention with the beads themselves.
  ctx.save();
  ctx.strokeStyle = "rgba(212, 160, 23, 0.55)";
  ctx.lineWidth = Math.max(1, radius * 0.02);
  for (let i = 0; i < positions.length - 1; i++) {
    const midX = (positions[i].bx + positions[i + 1].bx) / 2;
    const midY = (positions[i].by + positions[i + 1].by) / 2;
    ctx.beginPath();
    ctx.arc(midX, midY, radius * 0.04, 0, Math.PI * 2);
    ctx.stroke();
  }
  ctx.restore();

  positions.forEach(({ bx, by, isCenter }, i) => {
    const palette = isCenter ? focal : i % 2 === 0 ? gold : maroon;
    const beadRadius = isCenter ? radius * 0.19 : radius * 0.1;
    drawBead(ctx, bx, by, beadRadius, palette.base, palette.highlight);
  });
}

function drawTassel(ctx, x, y, length, color) {
  // A handful of slightly diverging strands reads as a tassel; a single
  // dot at the tail end (the previous version) reads as a bead, not trim.
  const strandCount = 5;
  ctx.save();
  ctx.strokeStyle = color;
  ctx.lineWidth = Math.max(1, length * 0.06);
  ctx.lineCap = "round";
  for (let i = 0; i < strandCount; i++) {
    const spreadAngle = (i - (strandCount - 1) / 2) * 0.12;
    const endX = x + Math.sin(spreadAngle) * length * 0.3;
    const endY = y + length;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(endX, endY);
    ctx.stroke();
  }
  ctx.restore();
}

function drawTails(ctx, x, y, radius) {
  ctx.save();
  ctx.strokeStyle = "#A81C24";
  ctx.lineWidth = Math.max(2, radius * 0.05);
  ctx.lineCap = "round";
  [-1, 1].forEach((dir) => {
    const startX = x + dir * radius * 0.8;
    const endX = x + dir * radius * 0.9;
    ctx.beginPath();
    ctx.moveTo(startX, y + radius * 0.1);
    ctx.quadraticCurveTo(x + dir * radius * 1.2, y + radius * 0.8, endX, y + radius * 1.5);
    ctx.stroke();
    drawBead(ctx, endX, y + radius * 1.5, radius * 0.08, "#B8860B", "#F4D06F");
    drawTassel(ctx, endX, y + radius * 1.58, radius * 0.4, "#A81C24");
  });
  ctx.restore();
}

function drawRakhi(ctx, x, y, radius) {
  ctx.save();
  ctx.shadowColor = "rgba(0, 0, 0, 0.35)";
  ctx.shadowBlur = radius * 0.2;
  ctx.shadowOffsetY = radius * 0.06;
  drawThreadBand(ctx, x, y, radius);
  ctx.restore();

  drawTails(ctx, x, y, radius);
  drawBeadRow(ctx, x, y, radius);
}

function capturePhoto(els) {
  const { video, canvas, guide, frame, status } = els;
  if (video.readyState < HTMLMediaElement.HAVE_CURRENT_DATA) {
    setStatus(status, "Camera feed isn't ready yet — wait a moment and try again.");
    return false;
  }
  const ctx = canvas.getContext("2d");
  if (!ctx) {
    setStatus(status, "Couldn't prepare the photo canvas on this browser.");
    return false;
  }
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
  const guidePosition = mapGuideToVideoCoords(video, guide, frame) || {
    x: canvas.width / 2, y: canvas.height / 2, radius: Math.min(canvas.width, canvas.height) * 0.18,
  };
  drawRakhi(ctx, guidePosition.x, guidePosition.y, guidePosition.radius);
  return true;
}

function wireUp() {
  const els = getElements();
  els.startBtn.addEventListener("click", () => startCamera(els));
  els.captureBtn.addEventListener("click", () => {
    const captured = capturePhoto(els);
    if (!captured) return;
    els.saveBtn.href = els.canvas.toDataURL("image/png");
    showState(els, "done");
  });
  els.retakeBtn.addEventListener("click", () => showState(els, "live"));
  window.addEventListener("beforeunload", stopCamera);
}

document.addEventListener("DOMContentLoaded", wireUp);
"""

BASE_HEAD = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{{ title }}</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600;700&family=Poppins:wght@400;500;600&display=swap" rel="stylesheet" />
<link rel="stylesheet" href="/style.css" />
</head>
<body>
<div class="thread-border"></div>
"""

BASE_TAIL = """
<div class="thread-border thread-border--bottom"></div>
</body>
</html>"""

INDEX_HTML = BASE_HEAD + """
<main class="wrap wrap--center">
  <p class="eyebrow">Rakshabandhan special</p>
  <h1 class="hero-title">Before the rakhi goes on,<br />you've got to earn it</h1>
  <p class="hero-sub">One quick challenge, then we tie the thread — on camera.</p>
  <a class="btn btn--primary" href="{{ url_for('challenge') }}">Bring it on &#8594;</a>
</main>""" + BASE_TAIL

CHALLENGE_HTML = BASE_HEAD + """
<main class="wrap wrap--center">
  <p class="eyebrow">Prove yourself</p>
  <h1 class="hero-title hero-title--sm">Solve this to proceed</h1>
  <p class="equation" id="equation">&hellip;</p>
  <form class="answer-form" id="answer-form">
    <input class="answer-input" id="answer-input" type="text" inputmode="numeric" autocomplete="off" placeholder="Your answer" aria-label="Your answer" />
    <button class="btn btn--primary" id="submit-btn" type="submit">Submit</button>
  </form>
  <p class="feedback" id="feedback" aria-live="polite"></p>
  <a class="btn btn--primary" id="next-btn" href="{{ url_for('camera') }}" hidden>Next &#8594;</a>
</main>
<script>""" + CHALLENGE_JS + """</script>""" + BASE_TAIL

CAMERA_HTML = BASE_HEAD + """
<main class="wrap wrap--center">
  <p class="eyebrow">Final step</p>
  <h1 class="hero-title hero-title--sm">Line up your wrist in the circle</h1>
  <p class="hero-sub" id="camera-hint">This uses your back camera. Hold your wrist out and line it up inside the dashed circle, then capture.</p>
  <div class="camera-frame" id="camera-frame">
    <video id="video" autoplay playsinline muted></video>
    <div class="wrist-guide" id="wrist-guide"><span class="wrist-guide__label">wrist here</span></div>
    <canvas id="canvas" class="camera-frame__canvas" hidden></canvas>
    <p class="camera-frame__status" id="camera-status">Camera is off</p>
  </div>
  <p class="done-message" id="done-message" hidden>Happy Rakhi!! &#127881;</p>
  <div class="controls" id="controls-idle">
    <button class="btn btn--primary" id="start-btn" type="button">Turn on camera</button>
  </div>
  <div class="controls" id="controls-live" hidden>
    <button class="btn btn--primary" id="capture-btn" type="button">Tie &amp; capture</button>
  </div>
  <div class="controls" id="controls-done" hidden>
    <button class="btn btn--ghost" id="retake-btn" type="button">Retake</button>
    <a class="btn btn--primary" id="save-btn" download="rakshabandhan.png">Save photo</a>
  </div>
  <a class="btn-text" href="{{ url_for('index') }}">Start over</a>
</main>
<script>""" + CAMERA_JS + """</script>""" + BASE_TAIL


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template_string(INDEX_HTML, title="Rakhi Roast")


@app.route("/challenge")
def challenge():
    return render_template_string(CHALLENGE_HTML, title="Solve this — Rakhi Roast")


@app.route("/camera")
def camera():
    return render_template_string(CAMERA_HTML, title="Tie the rakhi — Rakhi Roast")


@app.route("/style.css")
def style():
    # Served as a real route rather than a static/ file so the whole app
    # stays in one importable/runnable module.
    return Response(STYLE_CSS, mimetype="text/css")


@app.errorhandler(404)
def not_found(_error):
    return render_template_string(INDEX_HTML, title="Rakhi Roast"), 404


if __name__ == "__main__":
    # Render injects the port to bind via $PORT — hardcoding 5000 works
    # locally but silently fails on Render, since it always proxies to
    # whatever port $PORT specifies, never 5000 by default.
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)

# ---------------------------------------------------------------------------
# Getting a shareable link before tomorrow:
#   pip install flask
#   python rakhi_cam.py
#   (in another terminal) ngrok http 5000
# Send the https://*.ngrok-free.app URL — camera access requires https://
# or localhost, so a plain http://<lan-ip> link will get blocked.
#
# The multiplication answer is judged entirely client-side (JS) — there's
# no server-side state to check it against. That's fine here since this is
# a party gag, not something that needs to resist a determined cheater.
# ---------------------------------------------------------------------------
