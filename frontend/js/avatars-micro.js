// avatars-micro.js: the small life of a generated companion, and the trick each figure has of its own (L-general-8500)
// Lazy (`LAZY_MODULES.companionMicro`), asked for at a generated companion's first tick. Atlas has its own (atlas-micro.js).
//
//: **One randomised clock.** Every 1 to 6.5 seconds it does one small thing: a dart of the eyes with the face turning a little after them,
//: a tilt, a breath let out, a slow or a double blink, a look at what it holds, a flick of the tail, a tap of the foot, a passing face.
//: Which one leans with its mood, its kind, the hour and whether you are typing, and never the same twice. Each is one Web Animation of
//: `transform`, `rotate`, `translate` or `scale` on parts that are pictures already, so it runs on the compositor with no frame loop here.
//: The first and last frames are left out, so a move starts from wherever the part is and returns to wherever it should be by then.
//: It stops with the companion's own rest (`nameMarkBuddyAtRest`: Calm and nobody about), so an untouched page has no timer of it.
//:
//: **A trick of its own.** What a figure is decides it: a costume first, then its kind, then what it holds. A few glyphs, drawn when the
//: trick starts and gone when it ends.
(() => {
  const K = window.AvatarKit;
  const { NMB_CURVE } = K;
  const still = () => K.nameMarkBuddyAtRest() || nameMarkBuddyStill() || document.hidden || nameMarkBuddyActions() === "off";
  const between = (a, b) => a + Math.random() * (b - a);

  // --- the small moves -----------------------------------------------------------
  const BASE = { dart: 4, tilt: 1.8, breath: 1.3, slowblink: 1.4, doubleblink: 1.6, admire: 1, tail: 2, tap: 0.7, face: 1.8, around: 0.4, perk: 0.8 };
  const LEAN = {
    sleepy: { slowblink: 3, breath: 2, dart: 0.4, tap: 0, perk: 0.2 }, sick: { breath: 2, slowblink: 2, tap: 0 }, sad: { breath: 2.5, dart: 0.6, tap: 0, perk: 0.2 },
    excited: { tap: 3, perk: 3, dart: 1.4, breath: 0.4 }, happy: { tilt: 1.5, perk: 1.6 }, laughing: { perk: 2, tilt: 1.5 }, nervous: { dart: 2.2, doubleblink: 2.5, tap: 2, around: 3 },
    confused: { tilt: 3, dart: 1.5, around: 2 }, serious: { dart: 0.7, tilt: 0.4, tap: 0.4 }, unimpressed: { slowblink: 2.5, tap: 2.5, perk: 0 }, angry: { tap: 3, slowblink: 0.3, perk: 0 },
    cool: { slowblink: 1.8, tilt: 1.4 }, sly: { dart: 1.6, slowblink: 1.6 }, cute: { tilt: 2, doubleblink: 1.6 }, uwu: { tilt: 2.2 }, love: { tilt: 1.8, slowblink: 1.5 }, calm: { breath: 1.6, slowblink: 1.4 },
  };
  const KIND = {
    owl: { tilt: 3, slowblink: 2, dart: 0.6 }, cat: { slowblink: 3, tail: 2 }, dog: { tilt: 2.5, tail: 3 }, fox: { tail: 1.8, dart: 1.3 }, mouse: { dart: 2, perk: 2 }, sloth: { slowblink: 3, dart: 0.3, tap: 0 },
    robot: { dart: 1.8, tilt: 1.6, breath: 0, slowblink: 0.3 }, parrot: { tilt: 3, perk: 2 }, squirrel: { tail: 3, dart: 2 }, golem: { breath: 0.5, slowblink: 2, dart: 0.4 }, bunny: { perk: 2.5 }, fennec: { perk: 2.5, tilt: 1.6 },
  };
  //: How big and how quick: a sleepy one is slow, an excited one brisk, a round build unhurried.
  const TEMPO = { sleepy: 1.5, sick: 1.4, sad: 1.35, calm: 1.15, serious: 1.1, excited: 0.75, laughing: 0.8, nervous: 0.7, angry: 0.8 };

  const micro = { timer: 0, last: "", faceAt: 0, aroundAt: 0 };

  function weights({ mood = "", kind = "", typing = false, night = false, held = false, tail = false, feet = false, sinceFace = 1e9, sinceAround = 1e9 }) {
    const w = { ...BASE };
    for (const lean of [LEAN[mood], KIND[kind]]) for (const [k, f] of Object.entries(lean || {})) w[k] *= f;
    if (typing) Object.assign(w, { dart: w.dart * 0.5, tap: 0, around: 0, perk: 0, tilt: w.tilt * 0.6 });
    if (night) Object.assign(w, { slowblink: w.slowblink * 2.5, tap: w.tap * 0.3, perk: w.perk * 0.3 });
    if (!held) w.admire = 0;
    if (!tail) w.tail = 0;
    if (!feet) w.tap = 0;
    if (sinceFace < 14000) w.face = 0;
    if (sinceAround < 90000) w.around = 0;
    return w;
  }
  function choose(w, last, roll = Math.random()) {
    const rows = Object.entries(w).filter(([k, v]) => v > 0 && k !== last);
    let r = roll * rows.reduce((sum, [, v]) => sum + v, 0);
    for (const [k, v] of rows) {
      r -= v;
      if (r <= 0) return k;
    }
    return "doubleblink";
  }

  const play = (el, frames, duration, more) => el?.animate?.(frames, { duration, easing: NMB_CURVE.inOut, ...more });
  //: Out to a pose, held, and back: the one shape most of them have.
  const hold = (el, to, ms, out = 0.18, back = 0.72) => play(el, [{ ...to, offset: out }, { ...to, offset: back }], ms);
  const eyesOf = (fig) => fig.querySelector(".nm-eyes");
  const faceOf = (fig) => fig.querySelector(".nm-buddy-head");
  //: Every group of lids, not the first: a figure may draw one for each eye (INBOX 1644).
  const lidsOf = (fig) => { const lids = [...fig.querySelectorAll(".nm-blinks")]; return lids.length ? lids : [eyesOf(fig)]; };

  //: The eyes go first and fast, the face follows a beat after and less far: a head with two flat layers that reads as turning.
  function look(fig, x, y, ms) {
    hold(eyesOf(fig), { transform: `translate(${(x * 2.2).toFixed(2)}px, ${(y * 1.6).toFixed(2)}px)` }, ms, 0.06, 0.86);
    hold(faceOf(fig), { translate: `${(x * 1.5).toFixed(2)}px ${(y * 0.8).toFixed(2)}px` }, ms, 0.2, 0.8);
  }
  const DO = {
    dart(fig, t) {
      const x = (Math.random() < 0.5 ? -1 : 1) * between(0.5, 1);
      look(fig, x, between(-0.7, 0.5), between(900, 2100) * t);
    },
    around(fig, t) {
      micro.aroundAt = Date.now();
      const s = Math.random() < 0.5 ? -1 : 1;
      play(eyesOf(fig), [{ transform: `translateX(${2.2 * s}px)`, offset: 0.08 }, { transform: `translateX(${2.2 * s}px)`, offset: 0.4 }, { transform: `translateX(${-2.2 * s}px)`, offset: 0.5 }, { transform: `translateX(${-2.2 * s}px)`, offset: 0.88 }], 3000 * t);
      play(faceOf(fig), [{ translate: `${1.6 * s}px`, offset: 0.16 }, { translate: `${1.6 * s}px`, offset: 0.4 }, { translate: `${-1.6 * s}px`, offset: 0.6 }, { translate: `${-1.6 * s}px`, offset: 0.86 }], 3000 * t);
    },
    tilt(fig, t) { hold(fig, { rotate: `${(Math.random() < 0.5 ? -1 : 1) * between(2.5, 5)}deg` }, between(1600, 3000) * t, 0.22, 0.75); },
    breath(fig, t) { play(fig, [{ scale: "0.992 1.022", offset: 0.35 }, { scale: "1.014 0.982", offset: 0.62 }], 2600 * t); },
    slowblink(fig, t) { for (const lid of lidsOf(fig)) play(lid, [{ scale: "1 0.08", offset: 0.38 }, { scale: "1 0.08", offset: 0.56 }], 900 * t); },
    doubleblink(fig) { for (const lid of lidsOf(fig)) play(lid, [{ scale: "1 0.08", offset: 0.2 }, { scale: "1 1", offset: 0.45 }, { scale: "1 0.08", offset: 0.7 }], 420, { easing: "linear" }); },
    admire(fig, t) {
      look(fig, 1, 0.9, 2000 * t);
      const arm = fig.querySelector(".nmb-arm-r:not(.nmc-raised)");
      hold(arm, { rotate: "-14deg" }, 2000 * t, 0.25, 0.7);
    },
    tail(fig, t) {
      const tail = fig.querySelector(".nm-tail, .nm-tails");
      play(tail, [{ rotate: "-9deg", offset: 0.2 }, { rotate: "7deg", offset: 0.5 }, { rotate: "-4deg", offset: 0.78 }], 900 * t);
    },
    tap(fig) { play(fig.querySelector(".nmb-leg-r"), [0.12, 0.36, 0.6].flatMap((at) => [{ translate: "0 -5%", offset: at }, { translate: "0 0", offset: at + 0.12 }]), 1100, { easing: "linear" }); },
    perk(fig) { play(fig, [{ scale: "1.03 0.95", offset: 0.22 }, { scale: "0.975 1.04", translate: "0 -2px", offset: 0.5 }, { scale: "1.01 0.99", translate: "0 0", offset: 0.76 }], 620); },
    face() {
      micro.faceAt = Date.now();
      const { NMB_EXPR_NEAR: beside } = window;
      const near = beside[nmb.reading?.mood || ""] || beside[""];
      nameMarkBuddyExpress(near[Math.floor(Math.random() * near.length)], between(2200, 4200), { drift: true });
    },
  };

  //: Nothing else has it: not asleep, moving, acting, dragged, with its menu open or hidden.
  function mayMove(buddy) {
    if (still() || !buddy || nmb.act || nmb.flight || nmb.away || nmb.exprHold || nameMarkBuddyMenuOpen()) return false;
    if (/^(lie|curl)/.test(buddy.dataset.pose || "")) return false;
    return !["nmb-sleep", "nmb-walking", "nm-buddy-dragging", "nmb-think"].some((c) => buddy.classList.contains(c));
  }
  const figureOf = (buddy) => buddy?.querySelector(".nm-figure:not(.nmb-fig-leaving)");

  function step() {
    micro.timer = 0;
    const buddy = document.getElementById("nm-buddy");
    //: At rest the clock ends; the companion's next tick starts it (`wake`).
    if (still() || !buddy || isAtlasSeed(buddy.dataset.seed || "")) return;
    const fig = figureOf(buddy);
    const reading = nmb.reading || {};
    if (fig && mayMove(buddy)) {
      const hour = new Date().getHours();
      const now = Date.now();
      const what = choose(weights({
        mood: reading.mood, kind: reading.animal, typing: now - (nmb.keyAt || 0) < 2500, night: hour >= 22 || hour < 6, held: !!reading.hand && nmb.pose === "stand",
        tail: !!fig.querySelector(".nm-tail, .nm-tails"), feet: nmb.pose === "stand", sinceFace: now - micro.faceAt, sinceAround: now - micro.aroundAt,
      }), micro.last);
      micro.last = what;
      //: On a page a frame has drawn, like the acts (INBOX 1667).
      nmb.afterClean(() => mayMove(buddy) && fig.isConnected && DO[what](fig, TEMPO[reading.mood] || 1));
    }
    wake();
  }
  function wake() {
    if (micro.timer || nmb.atlasLook || still()) return;
    micro.timer = setTimeout(step, 1100 + Math.random() ** 1.6 * 5400 * (TEMPO[nmb.reading?.mood] || 1));
  }

  // --- the tricks -------------------------------------------------------------------
  //: In a box of ten by ten, drawn from its middle.
  const GLYPH = {
    star: "M0-5 1.3-1.5 5-1.3 2.1 1 3.1 4.6 0 2.5-3.1 4.6-2.1 1-5-1.3-1.3-1.5Z", glint: "M0-5C.5-1.2 1.2-.5 5 0 1.2.5.5 1.2 0 5-.5 1.2-1.2.5-5 0-1.2-.5-.5-1.2 0-5Z",
    bolt: "M1.5-5-3.2.8H-.3L-1.5 5 3.4-1.4H.4Z", drop: "M0-5C2.6-1.4 3.4.2 3.4 1.7a3.4 3.4 0 0 1-6.8 0C-3.4.2-2.6-1.4 0-5Z", heart: "M0 4.4C-6 .4-4.6-4.2-1.8-4.2-.8-4.2 0-3.4 0-2.6 0-3.4.8-4.2 1.8-4.2 4.6-4.2 6 .4 0 4.4Z",
    flame: "M0-5C3-2 3.6 0 3.2 2 2.8 4 1.4 5 0 5S-2.8 4-3.2 2C-3.5.4-2.4-.6-2-2-.8-1.4-.4-2.8 0-5Z", note: "M-1-4.6 3.6-5.2V2.2A1.9 1.6 0 1 1 2.4.8V-2.8L.2-2.5V3.4A1.9 1.6 0 1 1-1 2Z",
    leaf: "M-4 4C-5-2-1-5 4.6-4.6 5 1 2 5-2.6 3.4L-4.2 5Z", puff: "M-3.4 3.2A2.4 2.4 0 0 1-3.2-1.4 3 3 0 0 1 2-2.6 2.8 2.8 0 0 1 3.4 3.2Z", ring: "M0-5A5 5 0 1 1 0 5 5 5 0 0 1 0-5ZM0-3.6A3.6 3.6 0 1 0 0 3.6 3.6 3.6 0 0 0 0-3.6Z",
    flake: "M-.6-5H.6V-1L4-3 4.6-2 1.2 0 4.6 2 4 3 .6 1V5H-.6V1L-4 3-4.6 2-1.2 0-4.6-2-4-3-.6-1Z", petal: "M0-5C4-3 4 2 0 5-4 2-4-3 0-5Z", coin: "M0-4.4A4.4 4.4 0 1 1 0 4.4 4.4 4.4 0 0 1 0-4.4Z", moon: "M1.6-4.8A5 5 0 1 0 4.6 2.4 4.2 4.2 0 0 1 1.6-4.8Z",
    key: "M-2.4-3A2.6 2.6 0 0 1 .2-.4L4.6 4 3.2 5 2 3.8 1.2 4.6 0 3.4.8 2.6-.8 1A2.6 2.6 0 1 1-2.4-3Z", page: "M-3.4-4.6H2L3.6-3V4.6H-3.4ZM-2-2V-1.2H2V-2ZM-2 .2V1H2V.2ZM-2 2.4V3.2H1V2.4Z",
  };
  //: The place a glyph starts, in parts of the figure's own box.
  const FROM = { hand: [0.86, 0.6], top: [0.5, 0.02], mouth: [0.5, 0.47], chest: [0.5, 0.68], feet: [0.5, 0.96], round: [0.5, 0.42] };
  //: One trick a row: what it is called when you ask for it, the glyph, its colour, where from, how it moves, and what the body does.
  const row = (name, glyph, colour, from, move, body, n = 5) => ({ name, glyph, colour, from, move, body, n });
  const SPARKS = row("Cast a spell", "glint", "#c9a2ff", "hand", "burst", "sway", 6);
  const TRICKS = {
    costume: {
      wizardpupil: row("Cast a spell", "glint", "#f2a65a", "hand", "burst", "sway", 6), oldwizard: SPARKS, merlin: row("Cast a spell", "star", "#8fb4ff", "hand", "orbit", "sway", 5), monstertrainer: row("Throw the ball", "glint", "#6fd0c4", "hand", "arc", "pop", 5),
      villageninja: row("Vanish in smoke", "puff", "#b9bec9", "feet", "burst", "vanish", 7), strawhatpirate: row("Follow the map", "page", "#e9d3a0", "hand", "rise", "hop", 2), moonguardian: row("Call the moon", "moon", "#f7c66b", "round", "orbit", "spin", 4),
      goldenfighter: row("Power up", "flame", "#f5c542", "feet", "rise", "shake", 8), starknight: row("Move a thing by thinking", "coin", "#9fd8ff", "chest", "orbit", "float", 3), starpilot: row("Fire the jets", "flame", "#ff9a4d", "feet", "fall", "float", 6),
      timetraveller: row("Skip a second", "ring", "#7cc4e8", "round", "grow", "vanish", 3), wallscout: row("Salute", "glint", "#d7dee8", "hand", "burst", "hop", 3), detective: row("Find a clue", "glint", "#ffd98a", "hand", "pop", "tilt", 3), maskedhero: row("Strike a pose", "bolt", "#ffd447", "round", "burst", "pop", 6),
      smalltraveller: row("Light the way", "glint", "#ffd98a", "hand", "rise", "sway", 5), spiritcleaner: row("Greet the spirits", "puff", "#dfe8f5", "round", "orbit", "bow", 4), vampirecount: row("Turn to bats", "leaf", "#6b5a80", "round", "burst", "vanish", 6), snowqueen: row("Make it snow", "flake", "#a9d8f5", "top", "fall", "sway", 8),
      zeus: row("Call lightning", "bolt", "#ffd447", "hand", "pop", "shake", 4), athena: row("Raise the shield", "ring", "#ffd98a", "hand", "grow", "bow", 3), poseidon: row("Call the tide", "drop", "#5fb6e8", "feet", "burst", "sway", 8), aphrodite: row("Send love", "heart", "#f58aa8", "hand", "rise", "sway", 6), thor: row("Call lightning", "bolt", "#9fd4ff", "top", "pop", "shake", 5),
      odin: row("Read the runes", "ring", "#9fb7d9", "round", "orbit", "sway", 3), loki: row("Play a trick", "glint", "#8fd98a", "round", "burst", "vanish", 7), valkyrie: row("Spread the wings", "petal", "#eef2f8", "top", "fall", "float", 6), anubisgod: row("Weigh a heart", "heart", "#e2b84c", "hand", "rise", "bow", 2), pharaoh: row("Raise the sun", "coin", "#f2c14e", "top", "rise", "bow", 1),
      medusagorgon: row("Turn things to stone", "ring", "#9aa39a", "round", "grow", "tilt", 3), monkeyking: row("Ride a cloud", "puff", "#f3f0e6", "feet", "burst", "float", 5), foxspirit: row("Light foxfire", "flame", "#7cc7ff", "round", "orbit", "sway", 5), samurai: row("Bow", "petal", "#f5a8bd", "top", "fall", "bow", 6), kingarthur: row("Raise the sword", "glint", "#ffe08a", "hand", "pop", "hop", 4),
      robinhood: row("Loose an arrow", "leaf", "#74b86a", "hand", "arc", "tilt", 3), cleopatra: row("Scatter petals", "petal", "#f2a0b5", "hand", "fall", "sway", 6), genielamp: row("Grant a wish", "star", "#f7d774", "hand", "burst", "spin", 7), astronaut: row("Float a while", "star", "#ffe9a8", "round", "orbit", "float", 4), scientist: row("Mix something up", "ring", "#7fd6a8", "hand", "rise", "shake", 6),
      chef: row("Season to taste", "glint", "#fff1c9", "hand", "fall", "tilt", 6), gardener: row("Help it grow", "leaf", "#7cc46b", "hand", "rise", "sway", 5), painter: row("Add some colour", "drop", "rainbow", "hand", "burst", "sway", 7), builder: row("Hammer away", "glint", "#ffcf5a", "hand", "burst", "hop", 4), graduate: row("Celebrate", "star", "rainbow", "top", "burst", "hop", 8),
      rainyday: row("Splash", "drop", "#7cc0ee", "feet", "burst", "hop", 8), footballer: row("Show some footwork", "glint", "#ffffff", "feet", "arc", "hop", 3), rockstar: row("Play a riff", "note", "rainbow", "hand", "rise", "shake", 6),
    },
    kind: {
      ghost: row("Fade away", "puff", "#e6eaf5", "round", "rise", "vanish", 3), dragon: row("Breathe fire", "flame", "#ff8a3d", "mouth", "burst", "pop", 6), emberling: row("Glow like a coal", "flame", "#ff9a4d", "top", "rise", "pop", 5), phoenix: row("Flare up", "flame", "#ffb03b", "feet", "rise", "float", 8), voltling: row("Let off a spark", "bolt", "#ffd447", "round", "burst", "shake", 6),
      leafling: row("Sway in the breeze", "leaf", "#8fcf62", "top", "fall", "sway", 5), tideling: row("Make a splash", "drop", "#6cb8f0", "top", "burst", "hop", 7), mushroom: row("Puff out spores", "coin", "#f2dcb0", "top", "burst", "pop", 8), cloud: row("Rain a little", "drop", "#8ec5ee", "feet", "fall", "wobble", 7), slime: row("Wobble", "drop", "#8fe0bb", "top", "rise", "wobble", 3),
      snowman: row("Make it snow", "flake", "#bfe0f5", "top", "fall", "wobble", 7), robot: row("Run a scan", "ring", "#6fe3f0", "round", "grow", "tilt", 3), jellyfish: row("Pulse", "ring", "#c9b2f5", "chest", "grow", "float", 3), cactus: row("Bloom", "petal", "#f28ab0", "top", "pop", "wobble", 5), pumpkin: row("Glow inside", "glint", "#ffb84d", "round", "pop", "wobble", 5),
      unicorn: row("Leave a rainbow", "star", "rainbow", "top", "burst", "hop", 7), pegasus: row("Shake out a feather", "petal", "#e6effa", "top", "fall", "float", 5), kitsune: row("Light foxfire", "flame", "#7cc7ff", "round", "orbit", "sway", 5), moonrabbit: row("Hop to the moon", "moon", "#f7d98a", "top", "pop", "hop", 3), forestspirit: row("Wake the forest", "leaf", "#8cc98a", "feet", "rise", "sway", 6),
      golem: row("Rumble", "puff", "#c2bbac", "feet", "burst", "shake", 5), genie: row("Grant a wish", "star", "#f7d774", "hand", "burst", "spin", 6), alien: row("Send a signal", "ring", "#9cf0a0", "top", "grow", "tilt", 3), mermaid: row("Blow bubbles", "ring", "#a5dff0", "mouth", "rise", "sway", 6), kraken: row("Squirt ink", "drop", "#5a4766", "mouth", "burst", "pop", 7), octopus: row("Squirt ink", "drop", "#5a4766", "mouth", "burst", "pop", 6),
      sheep: row("Count to sleep", "puff", "#ffffff", "top", "arc", "hop", 3), bee: row("Do the honey dance", "coin", "#f7c23c", "round", "orbit", "sway", 3), bat: row("Listen to the echo", "ring", "#b7a3d1", "mouth", "grow", "tilt", 3), oni: row("Stamp", "puff", "#e0c0b0", "feet", "burst", "shake", 6), yeti: row("Shake off the snow", "flake", "#c4e2f5", "round", "burst", "shake", 7),
    },
    hand: {
      wand: SPARKS, wandmoon: row("Call the moon", "moon", "#f7c66b", "hand", "burst", "spin", 4), staff: SPARKS, thunderbolt: row("Call lightning", "bolt", "#ffd447", "hand", "pop", "shake", 4), guitar: row("Play a tune", "note", "rainbow", "hand", "rise", "sway", 5), lute: row("Play a tune", "note", "#b58be0", "hand", "rise", "sway", 5), drum: row("Play a beat", "note", "#e07a5f", "hand", "rise", "hop", 5), mic: row("Sing a line", "note", "#f58aa8", "mouth", "rise", "sway", 5),
      lamp: row("Light the way", "glint", "#ffd98a", "hand", "rise", "sway", 5), flower: row("Pull off the petals", "petal", "#f5a8bd", "hand", "fall", "tilt", 5), plant: row("Help it grow", "leaf", "#7cc46b", "hand", "rise", "sway", 4), kitten: row("Cuddle the cat", "heart", "#f58aa8", "hand", "rise", "sway", 4), teddy: row("Cuddle the bear", "heart", "#f58aa8", "hand", "rise", "sway", 4), camera: row("Take a picture", "glint", "#ffffff", "hand", "pop", "tilt", 2),
      cards: row("Pick a card", "heart", "#e5484d", "hand", "arc", "tilt", 4), umbrella: row("Splash", "drop", "#7cc0ee", "feet", "burst", "hop", 7), paintbrush: row("Add some colour", "drop", "rainbow", "hand", "burst", "sway", 6), key: row("Try the key", "key", "#f2c14e", "hand", "pop", "tilt", 2), letter: row("Send a letter", "page", "#f6efe0", "hand", "arc", "tilt", 1), trophy: row("Celebrate", "star", "rainbow", "top", "burst", "hop", 7),
    },
  };
  //: Every other figure: what its mood would do.
  const PLAIN = row("Do a little spin", "glint", "#f7d774", "round", "burst", "spin", 5);
  const trickOf = (reading) => TRICKS.costume[reading?.costume] || TRICKS.kind[reading?.animal] || TRICKS.hand[reading?.hand] || PLAIN;

  const RAINBOW = ["#ef6f6c", "#f5b14c", "#f3dc5c", "#6cc08b", "#5fa8e8", "#a47fe0"];
  //: Where the glyph `i` of `n` goes, as frames of `transform` and `opacity`; `u` is the figure's width in px.
  const PATH = {
    burst: (i, n, u) => { const a = -Math.PI / 2 + ((i + 0.5) / n - 0.5) * Math.PI * 1.7; return [[0, 0, 0.3, 0], [Math.cos(a) * u * 0.42, Math.sin(a) * u * 0.42, 1, 1, 0.45], [Math.cos(a) * u * 0.56, Math.sin(a) * u * 0.5, 0.5, 0]]; },
    rise: (i, n, u) => { const x = ((i % 3) - 1) * u * 0.13; return [[x * 0.4, 0, 0.4, 0], [x + u * 0.05, -u * 0.3, 1, 1, 0.35], [x - u * 0.05, -u * 0.62, 0.9, 0.8, 0.7], [x, -u * 0.85, 0.6, 0]]; },
    fall: (i, n, u) => { const x = ((i + 0.5) / n - 0.5) * u * 1.05; return [[x, -u * 0.12, 0.5, 0], [x + u * 0.06, u * 0.2, 1, 1, 0.25], [x - u * 0.05, u * 0.65, 1, 0.9, 0.75], [x, u * 0.95, 0.7, 0]]; },
    arc: (i, n, u) => { const f = 1 - i * 0.12; return [[0, 0, 0.6, 0], [u * 0.2 * f, -u * 0.45 * f, 1, 1, 0.4], [u * 0.45 * f, -u * 0.25 * f, 1, 1, 0.7], [u * 0.58 * f, u * 0.2, 0.7, 0]]; },
    pop: (i, n, u) => { const a = -Math.PI / 2 + (i - (n - 1) / 2) * 0.7; return [[Math.cos(a) * u * 0.12, Math.sin(a) * u * 0.12, 0.2, 0], [Math.cos(a) * u * 0.3, Math.sin(a) * u * 0.3, 1.5, 1, 0.22], [Math.cos(a) * u * 0.3, Math.sin(a) * u * 0.3, 1.2, 1, 0.6], [Math.cos(a) * u * 0.34, Math.sin(a) * u * 0.34, 0.9, 0]]; },
    orbit: (i, n, u) => Array.from({ length: 9 }, (_, k) => { const a = (i / n + k / 8) * Math.PI * 2; return [Math.cos(a) * u * 0.62, Math.sin(a) * u * 0.2, 0.75 + (Math.sin(a) + 1) * 0.25, k === 0 || k === 8 ? 0 : 0.55 + (Math.sin(a) + 1) * 0.22]; }),
    grow: (i, n, u) => [[0, 0, 0.4, 0], [0, 0, 1.6, 0.9, 0.2], [0, 0, 0.1 * u, 0]],
  };
  const BODY = {
    sway: [{ rotate: "-5deg", offset: 0.22 }, { rotate: "5deg", offset: 0.52 }, { rotate: "-2deg", offset: 0.8 }], pop: [{ scale: "1.07 0.9", offset: 0.14 }, { scale: "0.95 1.08", offset: 0.3 }, { scale: "1.02 0.98", offset: 0.48 }, { scale: "1 1", offset: 0.62 }],
    hop: [{ scale: "1.06 0.92", translate: "0 0", offset: 0.12 }, { scale: "0.97 1.05", translate: "0 -14%", offset: 0.3 }, { scale: "1.05 0.94", translate: "0 0", offset: 0.46 }, { scale: "0.99 1.02", translate: "0 -5%", offset: 0.6 }, { scale: "1 1", translate: "0 0", offset: 0.72 }],
    spin: [{ transform: "rotateY(0deg)", offset: 0.08 }, { transform: "rotateY(360deg)", offset: 0.55 }], tilt: [{ rotate: "7deg", offset: 0.2 }, { rotate: "7deg", offset: 0.75 }], bow: [{ rotate: "0deg", offset: 0.05 }, { rotate: "11deg", translate: "2% 2%", offset: 0.3 }, { rotate: "11deg", translate: "2% 2%", offset: 0.55 }],
    shake: Array.from({ length: 9 }, (_, k) => ({ translate: `${k % 2 ? 1.4 : -1.4}px 0`, offset: 0.1 + k * 0.07 })), float: [{ translate: "0 -10%", offset: 0.35 }, { translate: "0 -7%", offset: 0.55 }, { translate: "0 -10%", offset: 0.75 }],
    vanish: [{ opacity: 1, scale: "1 1", offset: 0.12 }, { opacity: 0.08, scale: "0.9 1.04", offset: 0.34 }, { opacity: 0.08, scale: "0.9 1.04", offset: 0.55 }, { opacity: 1, scale: "1.04 0.97", offset: 0.76 }],
    wobble: [{ scale: "1.1 0.88", offset: 0.15 }, { scale: "0.92 1.09", offset: 0.32 }, { scale: "1.06 0.95", offset: 0.49 }, { scale: "0.97 1.03", offset: 0.66 }],
  };
  const TRICK_MS = 2600;
  //: What falls or rises sets off at its own time, so it is weather and not a row.
  const SCATTER = { fall: 750, rise: 700 };
  const SVG_NS = "http://www.w3.org/2000/svg";
  function glyph(d, colour, size) {
    const svg = document.createElementNS(SVG_NS, "svg");
    for (const [k, v] of Object.entries({ viewBox: "-6 -6 12 12", width: size, height: size, "aria-hidden": "true", class: "nmb-trick" })) svg.setAttribute(k, v);
    const path = document.createElementNS(SVG_NS, "path");
    //: The figure's own ink around it, so a pale glyph reads on a light page.
    for (const [k, v] of Object.entries({ d, fill: colour, stroke: K.nmMix(colour, "#000000", 0.45), "stroke-width": 0.8, "stroke-linejoin": "round", "fill-rule": "evenodd" })) path.setAttribute(k, v);
    svg.append(path);
    return svg;
  }
  function trick(buddy = document.getElementById("nm-buddy"), reading = nmb.reading) {
    const char = buddy?.querySelector(".nm-buddy-char");
    const fig = figureOf(buddy);
    if (!char || !fig || typeof fig.animate !== "function" || nameMarkBuddyStill() || char.querySelector(".nmb-trick")) return null;
    const one = trickOf(reading);
    const u = char.offsetWidth || 64;
    play(fig, BODY[one.body], TRICK_MS);
    if (one.from === "hand") look(fig, 1, 0.5, TRICK_MS * 0.8);
    const [fx, fy] = FROM[one.from];
    for (let i = 0; i < one.n; i += 1) {
      const svg = glyph(GLYPH[one.glyph], one.colour === "rainbow" ? RAINBOW[i % RAINBOW.length] : one.colour, Math.round(u * between(0.15, 0.2)));
      svg.style.left = `${fx * 100}%`;
      svg.style.top = `${fy * 100}%`;
      const frames = PATH[one.move](i, one.n, u).map(([x, y, s, opacity, offset]) => ({ transform: `translate(-50%, -50%) translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) scale(${s.toFixed(2)})`, opacity, ...(offset ? { offset } : {}) }));
      char.append(svg);
      const run = svg.animate(frames, { duration: TRICK_MS * 0.72, delay: 160 + (SCATTER[one.move] ? between(0, SCATTER[one.move]) : i * (one.move === "grow" ? 320 : 70)), easing: one.move === "orbit" ? "linear" : NMB_CURVE.out, fill: "both" });
      run.finished.then(() => svg.remove(), () => svg.remove());
    }
    return one;
  }
  nmb.micro = { wake, play: (kind) => DO[kind](figureOf(document.getElementById("nm-buddy")), 1), trick, trickOf, weights, choose, TRICKS, PLAIN, GLYPH, FROM, RAINBOW, PATH, BODY };
})();
