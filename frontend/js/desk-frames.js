// desk-frames.js: the desktop companion's frames for a companion that has none shipped
// (INBOX 1684: "why cant the companion be the regular ones like the ones based off my name,
// saved or persona?"). Lazy: the desk overlay loads it with `lazyScript` when the desk
// overlay needs a look it has no pictures of, and nothing else loads it.
//
// The shipped Atlas frames come from `scripts/render_desk_frames.js`, which needs a browser
// driven from outside. This is the same capture done inside the page: the app's own figure
// (`characterFor(seed).figure()`, the `#nm-buddy` clone below) is posed by the app's own
// classes, frozen at a chosen moment, copied with its computed styles into an SVG
// `foreignObject`, drawn to a canvas and read back as a PNG. A wide, transparent picture per
// frame; `core/overlay/capture.py` crops them to one box and caches them per companion.
//
// **Not on the live figure.** The live `#nm-buddy` keeps running on its own timers, and its
// rules are keyed on that id. The page's stylesheets are copied once with `#nm-buddy` made
// `#nmb-cap` (a constructed sheet, which the CSP allows), and a deep clone with that id is
// posed off screen, so the person's companion is never touched or repainted.
//
// The pull is by polling (`deskFramesStart`, then `deskFramesNext` until it answers "done"),
// because the host's `evaluate_js` returns one value and does not wait for a promise.

(() => {
const DESK_FRAME_CAP_ID = "nmb-cap";
//: The capture box in CSS pixels, and where the figure's top-left sits in it: roomy, cropped later.
const DESK_FRAME_BOX = { width: 280, height: 300, left: 110, top: 70 };
const DESK_FRAME_SCALE = 2;
const DESK_IDLE_N = 24;
const DESK_WALK_N = 12;

//: name -> pose, classes and the moment: `at` seconds into each running animation, `phase` of its cycle.
const DESK_FRAME_SPECS = [
  { name: "stand", pose: "stand", classes: [] },
  { name: "blink", pose: "stand", classes: ["nmb-act-blink"], at: 0.12 },
  { name: "look", pose: "stand", classes: ["nmb-act-look"], at: 1.1 },
  ...Array.from({ length: DESK_WALK_N }, (_, i) => ({ name: `walk${i}`, pose: "stand", classes: ["nmb-walking"], phase: i / DESK_WALK_N })),
  { name: "sit", pose: "sit", classes: [] },
  { name: "sleep", pose: "sit", classes: ["nmb-sleep"], at: 1.0 },
  { name: "wave", pose: "stand", classes: ["nmb-desk-wave"], at: 0.45, arm: "rotate(-140deg)" },
  //: The arm swung out and back about the raised one (INBOX 1696: one held frame read as a salute).
  ...[-120, -132, -148, -160, -148, -132].map((deg, i) => ({ name: `wave${i}`, pose: "stand", classes: ["nmb-desk-wave"], at: 0.45, arm: `rotate(${deg}deg)` })),
  { name: "held", pose: "stand", classes: ["nm-buddy-dragging"] },
  { name: "fall", pose: "stand", classes: ["nmb-act-startle"], at: 0.25 },
  { name: "land", pose: "stand", classes: ["nmb-act-land"], at: 0.1 },
  { name: "hop", pose: "stand", classes: ["nmb-act-hop"], at: 0.3 },
  { name: "hang", pose: "hang", classes: [] },
  { name: "tumble", pose: "stand", classes: ["nmb-act-startle"], at: 0.25, spin: 115 },
  //: One breath, a raised cosine on the figure's height about its feet, so the loop closes on itself.
  ...Array.from({ length: DESK_IDLE_N }, (_, i) => ({ name: `idle${i}`, pose: "stand", classes: [], breath: i / DESK_IDLE_N })),
];

const deskFrames = { sheet: null, job: null };

//: The page's rules that name `#nm-buddy`, as a sheet that names `#nmb-cap`. Nested rules come
//: with their parent's text, so one replace covers them.
function deskFramesSheet() {
  if (deskFrames.sheet) return deskFrames.sheet;
  const texts = [];
  const walk = (rules) => {
    for (const rule of rules) {
      let text = "";
      try { text = rule.cssText; } catch (e) { continue; }
      if (text.includes("#nm-buddy")) texts.push(text.split("#nm-buddy").join("#" + DESK_FRAME_CAP_ID));
    }
  };
  for (const sheet of document.styleSheets) {
    try { walk(sheet.cssRules); } catch (e) { /* a sheet from another origin has no readable rules */ }
  }
  const sheet = new CSSStyleSheet();
  for (const text of texts) {
    try { sheet.insertRule(text, sheet.cssRules.length); } catch (e) { /* a rule the engine would not take whole is left out */ }
  }
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
  deskFrames.sheet = sheet;
  return sheet;
}

//: What a still picture is drawn from: every computed property but the custom ones (each is already
//: resolved into the property that uses it) and the animation and transition ones (the copy is a frozen
//: moment, and the picture has no keyframes). On Windows 48 frames took 27 to 30 s, most of it here
//: (L-general-10350): 672 names, 192 of them custom, read for each of 65 elements in each frame.
function deskFramesProps() {
  if (!deskFrames.props) deskFrames.props = [...getComputedStyle(document.documentElement)].filter((p) => !/^(--|animation|transition)/.test(p));
  return deskFrames.props;
}

//: A frame's text of a pseudo-element, when it draws one.
function deskFramesPseudo(el, which) {
  const cs = getComputedStyle(el, which);
  const content = cs.content;
  if (!content || content === "none" || content === "normal") return null;
  const box = document.createElement("span");
  for (const prop of deskFramesProps()) box.style.setProperty(prop, cs.getPropertyValue(prop));
  box.style.setProperty("display", cs.display === "inline" ? "inline-block" : cs.display);
  const quoted = /^"(.*)"$/.exec(content);
  if (quoted) box.textContent = quoted[1];
  return box;
}

//: A bare element of each kind (tag and namespace), its computed values the defaults a baked copy can leave
//: out. It sits in a shadow root, where the page's own rules (a `*` box-sizing, an `svg` overflow) do not
//: reach, as they do not reach the picture. Owner 2026-12-05 ("drew 48 frames in 70.2 s"): every computed
//: value of 59 elements was written inline, about 968 KB of markup a frame to serialise, encode and parse back.
function deskFramesBare(el, host) {
  const key = el.namespaceURI + " " + el.localName;
  const bare = deskFrames.bare || (deskFrames.bare = new Map());
  if (!bare.has(key)) {
    let root = host.querySelector(":scope > .dfb-bare");
    if (!root) {
      root = host.appendChild(document.createElement("div"));
      root.className = "dfb-bare";
      root.attachShadow({ mode: "open" });
    }
    const svg = el.namespaceURI === "http://www.w3.org/2000/svg";
    let home = root.shadowRoot;
    if (svg) home = home.querySelector("svg") || home.appendChild(document.createElementNS(el.namespaceURI, "svg"));
    const node = home.appendChild(document.createElementNS(el.namespaceURI, el.localName));
    const cs = getComputedStyle(node);
    bare.set(key, deskFramesProps().map((prop) => cs.getPropertyValue(prop)));
  }
  return bare.get(key);
}

//: The element's subtree as a detached copy that carries what it looks like now, as inline
//: declarations (set through the CSSOM, which the CSP allows), pseudo-elements made real. A value is
//: left out only when it is the bare default and also the parent's, so whether the property inherits
//: or not, the copy computes the same; the root keeps every value (its parent is the picture's).
function deskFramesBake(el, withPseudo = true, parent = null, host = null) {
  const copy = el.cloneNode(false);
  if (el.nodeType !== 1) return copy;
  const cs = getComputedStyle(el);
  copy.removeAttribute("style");
  copy.removeAttribute("id");
  const bare = parent && host ? deskFramesBare(el, host) : null;
  const props = deskFramesProps();
  const mine = new Array(props.length);
  for (let i = 0; i < props.length; i += 1) {
    const value = (mine[i] = cs.getPropertyValue(props[i]));
    if (bare && bare[i] === value && parent[i] === value) continue;
    copy.style.setProperty(props[i], value);
  }
  if (withPseudo && el.namespaceURI === "http://www.w3.org/1999/xhtml") {
    const before = deskFramesPseudo(el, "::before");
    if (before) copy.appendChild(before);
  }
  for (const child of el.childNodes) {
    if (child.nodeType === 1) copy.appendChild(deskFramesBake(child, withPseudo, mine, host));
    else if (child.nodeType === 3) copy.appendChild(child.cloneNode());
  }
  if (withPseudo && el.namespaceURI === "http://www.w3.org/1999/xhtml") {
    const after = deskFramesPseudo(el, "::after");
    if (after) copy.appendChild(after);
  }
  return copy;
}

//: A clone of the live companion under the capture id, off screen, with the person's own figure in it.
function deskFramesBuild() {
  const real = document.getElementById("nm-buddy");
  if (!real) throw new Error("no #nm-buddy");
  deskFramesSheet();
  const clone = real.cloneNode(true);
  clone.id = DESK_FRAME_CAP_ID;
  for (const gone of clone.querySelectorAll(".nm-say, .nmb-size-grip, .nm-buddy-x")) gone.remove();
  const host = document.createElement("div");
  host.setAttribute("aria-hidden", "true");
  for (const [k, v] of Object.entries({ position: "fixed", left: "-10000px", top: "0", width: DESK_FRAME_BOX.width + "px", height: DESK_FRAME_BOX.height + "px", "pointer-events": "none", overflow: "hidden" })) host.style.setProperty(k, v, "important");
  host.appendChild(clone);
  document.body.appendChild(host);
  for (const k of ["left", "top", "right", "bottom", "transform", "opacity", "visibility", "display"]) clone.style.removeProperty(k);
  for (const name of clone.getAttributeNames()) if (name.startsWith("data-") && !["data-gait", "data-seed", "data-atlas-variant", "data-feel"].includes(name)) clone.removeAttribute(name);
  for (const [k, v] of Object.entries({ position: "absolute", left: DESK_FRAME_BOX.left + "px", top: DESK_FRAME_BOX.top + "px", opacity: "1", visibility: "visible", display: "block", transform: "none" })) clone.style.setProperty(k, v, "important");
  clone.classList.remove("nmb-away");
  return { host, clone };
}

//: Set the clone to a frame's pose and classes, move its animations to the frame's moment.
function deskFramesPose(clone, frame) {
  clone.className = frame.classes.join(" ");
  clone.dataset.pose = frame.pose;
  clone.dataset.feel = "calm";
  const char = clone.querySelector(".nm-buddy-char");
  //: Only what a frame before this one set (always `!important`): an arm's own origin is its shoulder, and without it a
  //: raised arm hung beside the body.
  for (const el of clone.querySelectorAll(".nm-buddy-char, .nmb-arm-r")) {
    for (const name of ["transform", "transform-origin"]) if (el.style.getPropertyPriority(name)) el.style.removeProperty(name);
  }
  for (const a of clone.getAnimations({ subtree: true })) {
    if (a.transitionProperty) { a.finish(); continue; }
    a.pause();
    if (!a.animationName || (frame.phase === undefined && frame.at === undefined)) continue;
    const t = a.effect.getComputedTiming();
    const cycle = (t.duration || 0) * (String(t.direction).startsWith("alternate") ? 2 : 1);
    const start = Math.max(0, t.delay || 0);
    a.currentTime = frame.phase !== undefined ? cycle * frame.phase + start : frame.at * 1000 + start;
  }
  if (char && frame.spin) {
    char.style.setProperty("transform", `rotate(${frame.spin}deg)`, "important");
    char.style.setProperty("transform-origin", "50% 45%", "important");
  }
  if (char && frame.breath !== undefined) {
    const k = (1 - Math.cos(frame.breath * 2 * Math.PI)) / 2;
    char.style.setProperty("transform", `scale(1, ${(1 + 0.02 * k).toFixed(4)})`, "important");
    char.style.setProperty("transform-origin", "50% 100%", "important");
  }
  const arm = frame.arm && clone.querySelector(".nmb-arm-r");
  if (arm) {
    //: A running animation outranks an inline value, so the arm's own are dropped first.
    for (const a of arm.getAnimations()) a.cancel();
    if (!arm.style.transformOrigin) arm.style.setProperty("transform-origin", "50% 8%", "important");
    arm.style.setProperty("transform", frame.arm, "important");
  }
  //: A value set just now starts a CSS transition from the old one: finished, so the frame shows where it went.
  for (const a of clone.getAnimations({ subtree: true })) if (a.transitionProperty) a.finish();
}

//: The part of one picture's wait that no earlier one has counted: the waits overlap (`DESK_FRAMES_IN_FLIGHT`), so
//: their plain sum was several times the time that passed.
function deskFramesWaited(job, asked, came) {
  const part = Math.max(0, came - Math.max(asked, job.waitedTo || 0));
  job.waitedTo = Math.max(came, job.waitedTo || 0);
  return part;
}

//: The posed clone as one transparent PNG (base64) of the capture box.
async function deskFramesShot(clone, ms = [], job = {}) {
  const { width, height } = DESK_FRAME_BOX;
  const began = performance.now();
  const baked = deskFramesBake(clone, true, null, clone.parentNode);
  baked.style.setProperty("position", "absolute", "important");
  const wrap = document.createElementNS("http://www.w3.org/1999/xhtml", "div");
  wrap.style.setProperty("position", "relative");
  wrap.style.setProperty("width", width + "px");
  wrap.style.setProperty("height", height + "px");
  wrap.appendChild(baked);
  //: The serialiser writes the namespace on the outer element itself; a second one makes the picture invalid XML.
  const xhtml = new XMLSerializer().serializeToString(wrap);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}"><foreignObject x="0" y="0" width="${width}" height="${height}">${xhtml}</foreignObject></svg>`;
  const image = new Image();
  image.decoding = "sync";
  const loaded = new Promise((ok, no) => { image.onload = ok; image.onerror = () => no(new Error("the figure would not draw")); });
  image.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
  const asked = performance.now();
  await loaded;
  const came = performance.now();
  const canvas = document.createElement("canvas");
  canvas.width = width * DESK_FRAME_SCALE;
  canvas.height = height * DESK_FRAME_SCALE;
  const ctx = canvas.getContext("2d");
  ctx.scale(DESK_FRAME_SCALE, DESK_FRAME_SCALE);
  ctx.drawImage(image, 0, 0);
  const png = canvas.toDataURL("image/png").split(",")[1];
  ms.push(Math.round(asked - began), Math.round(deskFramesWaited(job, asked, came)), Math.round(performance.now() - came));
  return png;
}

//: Start a capture of `names` (all of them when omitted). The answer is a count, or "busy".
function deskFramesStart(names) {
  if (deskFrames.job && !deskFrames.job.done) return "busy";
  const want = Array.isArray(names) && names.length ? DESK_FRAME_SPECS.filter((f) => names.includes(f.name)) : DESK_FRAME_SPECS.slice();
  const { host, clone } = deskFramesBuild();
  deskFrames.job = { host, clone, queue: want, done: false, results: [], error: "", drawing: 0, filling: false };
  return String(want.length);
}

function deskFramesEnd(job) {
  job.done = true;
  job.host.remove();
}

//: Frames one poll takes at most: about 50 KB of PNG each, so an answer stays well under a few hundred KB.
const DESK_FRAMES_PER_POLL = 8;

//: Frames being drawn at once at most. A picture's load waits on the window, and in a minimised one that wait is
//: long (Windows runner, 2026-12-27: 48 frames in 30 to 35 s, one after another): here the waits overlap.
const DESK_FRAMES_IN_FLIGHT = 8;

//: Another task for one more frame, so a click is answered between two: a message, which a hidden window does not
//: hold back the way it holds a timer.
function deskFramesLater(run) {
  const { port1, port2 } = new MessageChannel();
  port1.onmessage = () => { port1.close(); run(); };
  port2.postMessage(null);
}

function deskFramesFill(job) {
  if (job.filling || job.done || !job.queue.length || job.drawing >= DESK_FRAMES_IN_FLIGHT) return;
  job.filling = true;
  deskFramesLater(() => {
    job.filling = false;
    if (!job.done && job.queue.length) deskFramesDraw(job);
  });
}

//: Pose and draw the next queued frame; its answer waits in `job.results` for a poll. Posing and baking are one
//: task, so the next frame's pose never reaches this one's picture.
function deskFramesDraw(job) {
  const frame = job.queue.shift();
  job.drawing += 1;
  const fail = (e) => {
    job.drawing -= 1;
    if (job.error) return;
    deskFramesEnd(job);
    job.error = JSON.stringify({ error: `${frame.name}: ${e && e.message ? e.message : e}` });
  };
  try {
    deskFramesPose(job.clone, frame);
    const ms = [];
    deskFramesShot(job.clone, ms, job).then((png) => {
      job.drawing -= 1;
      const size = { width: DESK_FRAME_BOX.width * DESK_FRAME_SCALE, height: DESK_FRAME_BOX.height * DESK_FRAME_SCALE };
      job.results.push(JSON.stringify({ name: frame.name, png, ...size, ms }));
      deskFramesFill(job);
    }, fail);
    deskFramesFill(job);
  } catch (e) {
    fail(e);
  }
}

//: The frames drawn so far, by polling: `wait` while none is ready, else a JSON list of up to
//: `DESK_FRAMES_PER_POLL` `{name, png, width, height}`, then `{done: true}` at the end, or `{error}`.
//: Each call is synchronous because the host's `evaluate_js` returns one value and does not wait for a
//: promise. The page draws on without waiting for a poll, and a poll takes every frame ready (owner
//: 2026-12-05, "drew 48 frames in 70.2 s": a frame was begun only by the poll after the last was taken,
//: two host round trips or more a frame).
function deskFramesNext() {
  const job = deskFrames.job;
  if (!job) return JSON.stringify({ error: "not started" });
  if (job.results.length) return "[" + job.results.splice(0, DESK_FRAMES_PER_POLL).join(",") + "]";
  if (job.error) return job.error;
  if (job.drawing || job.filling) return "wait";
  if (job.done) return JSON.stringify({ done: true });
  if (!job.queue.length) {
    deskFramesEnd(job);
    return JSON.stringify({ done: true });
  }
  deskFramesDraw(job);
  return "wait";
}

//: Stop and clean up (the overlay was closed mid-capture).
function deskFramesStop() {
  if (deskFrames.job && !deskFrames.job.done) deskFramesEnd(deskFrames.job);
}

window.deskFramesStart = deskFramesStart;
window.deskFramesNext = deskFramesNext;
window.deskFramesStop = deskFramesStop;
})();
