// avatars-notice.js: noticing, leaning, errands, sound, context, the pointer and the room
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NAME_MARK_BUDDY_NEVER_COVER, NMB_DROP, NMB_FEET, NMB_GRIP, NMB_GUTTER, NMB_H, NMB_HEAD, NMB_SEAT, NMB_W, nameMarkBuddyAct, nameMarkBuddyActOff, nameMarkBuddyAim, nameMarkBuddyAwake, nameMarkBuddyCue, nameMarkBuddyHasAtlas, nameMarkBuddyHits, nameMarkBuddyLedges, nameMarkBuddyMenuOpen, nameMarkBuddyMoveTo, nameMarkBuddyObstacles, nameMarkBuddyQueuePlace, nameMarkBuddyReact, nameMarkBuddyRelease, nameMarkBuddyShown, nameMarkBuddyState, nameMarkBuddyStepAside, nameMarkBuddyStill, nameMarkBuddyStir, nameMarkBuddyTab, nameMarkBuddyTilt, nameMarkBuddyTraits, nameMarkBuddyWake, nmb, placeNameMarkBuddy } = K;
  //: **Attention, not pointer-follow** (the owner: "if the companion is
  //: sleeping they dont move with every mouse movement ... so their body isnt
  //: constantly twitching ... like realistic npcs"). Called at most ten times
  //: a second from the pointer, and on a click. Asleep, it only notices
  //: something fast or a click within 120px (and then may only stir). Drowsy,
  //: only the sudden. Awake, it notices the pointer within 220px, or
  //: anything fast or clicked within 300 to 400px; it picks a look target and
  //: holds it, choosing again only when the pointer has gone 80px from it
  //: (and not sooner than about 0.7s, slower when groggy) or something
  //: louder happens. Out of range for a moment, it lets go. A target held
  //: well to one side for 1.5s turns its body that way.
  const NMB_EYES_NEAR = 160;
  //: Where its head is drawn, and how big it is drawn: its perch on the page,
  //: or the box it takes in its large view (`nameMarkBuddyVisit`), where the
  //: perch's numbers are a page it is not on.
  function nameMarkBuddyHeadAt() {
    if (nmb.visit) {
      //: **Never read in the pointer's event** (L-ui-modernisation-367): the face's box read there laid out the page
      //: the last act dirtied (494 ms inclusive at 4x on a chip, 108 ms forced on a move). It is read after the
      //: frame's layout (`nmb.afterLayout`) and held; one older than 250 ms is asked again, the held one answering meanwhile.
      const held = nmb.headBox;
      if ((!held || performance.now() - held.at >= 250) && !nmb.headAsked) {
        nmb.headAsked = true;
        nmb.afterLayout(function nameMarkBuddyHeadRead() {
          nmb.headAsked = false;
          const box = document.querySelector("#nm-buddy .nm-buddy-face")?.getBoundingClientRect();
          if (!box?.width) return;
          const k = box.height / NMB_H;
          const head = [box.left + box.width / 2, box.top + (NMB_HEAD / 2) * k, k];
          nmb.headBox = { at: performance.now(), head };
          //: The first move of a visit was measured from the perch (nothing held yet), so a pointer that then stopped
          //: was never looked at; one more look from the box just read.
          if (nmb.pointer && (!held || Math.hypot(head[0] - held.head[0], head[1] - held.head[1]) > 40)) nameMarkBuddyPointer(Date.now());
        });
      }
      if (held) return held.head;
    }
    return [nmb.x + NMB_W / 2, nmb.y + NMB_HEAD / 2 + (nmb.pose === "hang" ? NMB_DROP : 0), Math.max(0.7, nmb.scale || 1)];
  }
  //: A wave when the pointer rests near (INBOX 1711 b, the desk's WAVE_*); on `nmb` to keep the name count down.
  //: **Begun on a page a frame has drawn** (L-general-439, the owner's lag log: `bundle.js setTimeout 234ms (forced
  //: layout 218)` on Notes as the wave began): the act's hand-over reads every part, and the bare timer landed
  //: between the page's writes and its frame. `afterCalm` starts it inside a frame's own update, never on a dirty page.
  nmb.waveRest = (x, y) => {
    const NMB_WAVE_IDLE = 8000, NMB_WAVE_NEAR = 420, NMB_WAVE_GAP = 150000;
    clearTimeout(nmb.waveRestTimer);
    const own = (nmb.waveRestSerial = (nmb.waveRestSerial || 0) + 1);
    nmb.waveRestTimer = setTimeout(() => nmb.afterCalm(() => {
      if (own !== nmb.waveRestSerial) return;
      const buddy = document.getElementById("nm-buddy");
      const now = Date.now();
      if (!buddy || nmb.act || nmb.pose !== "stand" || nameMarkBuddyStill() || document.hidden || nameMarkBuddyActOff("wavepointer")) return;
      if (buddy.classList.contains("nmb-sleep") || buddy.classList.contains("nm-buddy-dragging") || now - (nmb.waveAt || 0) < NMB_WAVE_GAP) return;
      const [cx, cy, size] = nameMarkBuddyHeadAt();
      if (Math.hypot(x - cx, y - cy) > NMB_WAVE_NEAR * Math.max(0.7, size)) return;
      nmb.waveAt = now;
      nameMarkBuddyAct("wavepointer", 2400);
    }), NMB_WAVE_IDLE);
  };
  //: The visible card it sits on the top edge of, or null: a nap curls on a real edge, never on nothing.
  nmb.cardEdge = () => {
    const el = nmb.perch === "card" && nmb.pose === "sit" && !nmb.visit ? nmb.spot?.edge?.el : null;
    const r = el?.isConnected && el.getBoundingClientRect();
    return r && r.top > 0 && r.top < innerHeight - 40 && r.width > 0 ? r : null;
  };
  function nameMarkBuddyNotice(x, y, now, salient = "", rest = false) {
    const buddy = document.getElementById("nm-buddy");
    //: A pan's pointer is the board's (`nameMarkBuddyBoardMoves`): each sample aimed and leaned it, and the eased looks repainted the figure through the gesture.
    if (!buddy || nameMarkBuddyStill() || document.hidden || buddy.classList.contains("nm-buddy-dragging") || buddy.hasAttribute("data-board-moving")) return;
    const [cx, cy, size] = nameMarkBuddyHeadAt();
    const dist = Math.hypot(x - cx, y - cy);
    const last = nmb.lastMove;
    const speed = last && now > last[2] ? (Math.hypot(x - last[0], y - last[1]) / (now - last[2])) * 1000 : 0;
    nmb.lastMove = [x, y, now];
    if (buddy.classList.contains("nmb-sleep") || nmb.act === "nap" || nmb.act === "lie") {
      if ((speed > 2500 && dist < 120) || (salient === "click" && dist < 120)) nameMarkBuddyStir();
      //: **Woken gently by you coming close** (the owner: a close pointer
      //: "wakes a dozing companion gently: a blink, a stretch, then it looks at
      //: you"): the pointer kept within 100px for 0.7s, it wakes (groggy, a
      //: stretch, `nameMarkBuddyWake`) and a moment later looks your way.
      if (dist < 100 && document.documentElement.dataset.avatarFollow !== "off") {
        if (!nmb.nearSince) nmb.nearSince = now;
        else if (now - nmb.nearSince > 700) {
          nmb.nearSince = 0;
          if (nmb.act === "lie") nameMarkBuddyAct("");
          nameMarkBuddyWake(true);
          setTimeout(() => nmb.pointer && nameMarkBuddyAim(nmb.pointer), 1400);
        }
      } else nmb.nearSince = 0;
      return;
    }
    nmb.nearSince = 0;
    nmb.waveRest(x, y);
    const loud = (speed > 1800 && dist < 400) || (salient && dist < 300);
    //: Fast and close, past it: a double take a moment later (INBOX 1581).
    //: Close is the nearest point of the path since the last sample, since a
    //: flick crosses the head between two samples (100 ms apart).
    if (!salient && speed > 2200 && last && !buddy.classList.contains("nmb-drowsy")) {
      const [dx, dy] = [x - last[0], y - last[1]];
      const t = Math.max(0, Math.min(1, ((cx - last[0]) * dx + (cy - last[1]) * dy) / (dx * dx + dy * dy || 1)));
      if (Math.hypot(last[0] + t * dx - cx, last[1] + t * dy - cy) < 160) nameMarkBuddyReact("whoosh");
    }
    if (buddy.classList.contains("nmb-drowsy") && !loud) return;
    //: **Its eyes on the pointer, as Appearance says** (round 5): with Faces
    //: follow the pointer off, a pointer merely passing is not followed (a
    //: click or something sudden still catches its eye). Near it (160px),
    //: its eyes stay on the pointer as it moves rather than holding a look.
    const follows = document.documentElement.dataset.avatarFollow !== "off";
    if (!follows && !loud) {
      if (buddy.classList.contains("nmb-attend") && !nmb.releaseTimer) nmb.releaseTimer = setTimeout(nameMarkBuddyRelease, 800);
      return;
    }
    //: Its reach grows with it: a Large companion notices you from further,
    //: and in its large view it watches the whole card.
    const reach = size;
    const near = follows && dist < NMB_EYES_NEAR * reach;
    if (dist > 220 * reach && !loud) {
      if (buddy.classList.contains("nmb-attend") && !nmb.releaseTimer) nmb.releaseTimer = setTimeout(nameMarkBuddyRelease, 1200 + Math.random() * 1200);
      return;
    }
    clearTimeout(nmb.releaseTimer);
    nmb.releaseTimer = 0;
    if (nmb.grumpyUntil > now) return;
    const t = nmb.target;
    const wait = (now < nmb.groggyUntil ? 1500 : 700) * (0.75 + Math.random() * 0.5);
    //: A pointer that has come to rest is looked at whatever the last look was (L-chat-1381): the 80px and wait rules
    //: keep a moving pointer from re-aiming every sample, and left a resting one outside 160px read stale.
    if (!loud && !near && !rest && t && (Math.hypot(x - t[0], y - t[1]) < 80 || now - nmb.targetAt < wait)) return;
    nmb.target = [x, y];
    nmb.targetAt = now;
    nameMarkBuddyAim([x, y], near);
    nameMarkBuddyLean(nmb.ex, now, speed);
  }

  //: **Leaning toward you, steadily** (the owner: "sometimes the companion
  //: leans or tilts to the left and right a bit back and forth too fast
  //: because of my mouse movement"). The gaze was the lean: every pass of
  //: the pointer flipped it. Now the gaze is smoothed first (about 250ms),
  //: the lean is a side it is on (in past 0.7, out only under 0.3, nothing in
  //: between), it keeps a side at least 1.3s before it may change, a flick of
  //: the pointer (over 1500px a second) moves nothing, and the lean itself
  //: eases over 400ms (the CSS). Held 1.5s, the head turns that way too.
  function nameMarkBuddyLeanSide(state, smooth, heldMs) {
    const want = smooth > 0.7 ? 1 : smooth < -0.7 ? -1 : Math.abs(smooth) < 0.3 ? 0 : state;
    if (want !== state && heldMs < 1300) return state;
    return want;
  }
  function nameMarkBuddyLean(ex, now, speed = 0) {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy) return;
    const dt = Math.min(1000, Math.max(0, now - (nmb.leanSmoothAt || now)));
    nmb.leanSmoothAt = now;
    nmb.leanSmooth = (nmb.leanSmooth || 0) + (ex - (nmb.leanSmooth || 0)) * (1 - Math.exp(-dt / 250));
    //: The pointer stops sending moves when it stops: looked at again a
    //: moment later until the smoothed gaze has caught up, so a pointer that
    //: flicked over and stayed is leaned to.
    clearTimeout(nmb.leanTimer);
    if (speed > 1500 || Math.abs(ex - nmb.leanSmooth) > 0.05) nmb.leanTimer = setTimeout(() => nameMarkBuddyLean(nmb.ex, Date.now(), 0), 150);
    if (speed > 1500) return;
    const was = nmb.leanState || 0;
    const side = nameMarkBuddyLeanSide(was, nmb.leanSmooth, now - (nmb.leanChangedAt || 0));
    if (side !== was) {
      nmb.leanState = side;
      nmb.leanChangedAt = now;
      //: Atlas leans with its own drawing (the CSS's `data-lean`: the body
      //: a few degrees about its feet, the face sliding that way, the tail
      //: and nebula lagging); anything else tips its whole figure.
      if (nameMarkBuddyHasAtlas(buddy)) {
        if (side) buddy.dataset.lean = side < 0 ? "l" : "r";
        else delete buddy.dataset.lean;
      } else if (nmb.act !== "tilt") nameMarkBuddyTilt(side * 0.6);
      if (!side && !buddy.classList.contains("nmb-walking") && nmb.act !== "turn") delete buddy.dataset.turn;
    } else if (side && now - nmb.leanChangedAt > 1500 && !buddy.classList.contains("nmb-walking")) {
      buddy.dataset.turn = side < 0 ? "l" : "r";
    }
  }

  //: A scroll counts as being here, at most once a second.
  document.addEventListener("scroll", () => {
    if (Date.now() - nmb.lastInput > 1000) nameMarkBuddyAwake();
  }, { passive: true, capture: true });

  // --- errands ------------------------------------------------------------------------
  //: **Things it does with a purpose** (the owner: "atlas and the companions
  //: need better ai and behaviour and abilities"), each rare, calm and tied to
  //: what the app is doing. A reminder falling due: it goes to the Reminders
  //: tab's button (or the notifications bell), hangs by it, looks at it and
  //: holds up its bell, then goes back. A chat answer being written while the
  //: chat is open: it sits on the composer's edge and reads along, and goes
  //: back when the answer has landed. A saved note: it holds up a tiny note.
  //: Something new on screen (a toast): it looks at it. None of them moves a
  //: companion you put somewhere in the last thirty seconds.
  function nameMarkBuddyErrand(spot, act, forMs, look) {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || nmb.pinned || nmb.visit || nameMarkBuddyStill() || document.hidden || buddy.classList.contains("nm-buddy-dragging") || nameMarkBuddyMenuOpen()) return false;
    if (Date.now() - (nmb.placedAt || 0) < 30000) return false;
    const obstacles = nameMarkBuddyObstacles(nameMarkBuddyTab());
    const free = nameMarkBuddyHits(spot.x, spot.y, spot.pose, obstacles, spot.legs) ? nameMarkBuddyStepAside({ ...spot }, obstacles) : spot;
    if (nameMarkBuddyHits(free.x, free.y, free.pose, obstacles, free.legs)) return false;
    clearTimeout(nmb.errandTimer);
    nameMarkBuddyMoveTo(buddy, { kind: "errand", ...free });
    const arrive = nmb.anim && nmb.anim.playState === "running" ? nmb.anim.finished.catch(() => null) : Promise.resolve();
    arrive.then(() => {
      if (look) nameMarkBuddyAim(look);
      if (act) nameMarkBuddyAct(act);
    });
    if (forMs) nmb.errandTimer = setTimeout(() => placeNameMarkBuddy(undefined, false, [nmb.x, nmb.y]), forMs);
    return true;
  }

  function nameMarkBuddyBellErrand() {
    const target = document.querySelector("#tab-bar button[data-tab='reminders']") || document.getElementById("notif-btn");
    const box = target && nameMarkBuddyShown(target);
    const { top } = nameMarkBuddyLedges();
    if (!box || !top) return false;
    const cx = box.left + box.width / 2;
    const x = Math.min(Math.max(NMB_GUTTER, cx - NMB_W / 2 + 40), innerWidth - NMB_W - NMB_GUTTER);
    return nameMarkBuddyErrand({ pose: "hang", legs: "", x, y: top.bottom - NMB_GRIP }, "bell", 14000, [cx, box.top + box.height / 2]);
  }

  function nameMarkBuddyChatErrand() {
    if (nameMarkBuddyTab() !== "chat") return false;
    //: Only a cat already in view is pulled to the composer (INBOX 1674, design 9): one in another room is not fetched by a stream.
    if (nmb.away || nmb.absent || nmb.afield || nmb.outOfSight) return false;
    const input = document.getElementById("chat-input");
    const dock = input?.closest(".chat-dock") || input?.closest("form, .chat-composer, .card") || input;
    const box = dock && nameMarkBuddyShown(dock);
    if (!box) return false;
    //: **A clean place on the dock's top edge** (INBOX 443): it was a fixed
    //: x 72px in from the right, which put Atlas's tail over Stop (29px,
    //: companionchat.js). Now the edge is searched from its right-hand end,
    //: sitting tucked first and standing second, and the first place that
    //: covers no control (Stop, Send, the input, the jump-to-latest pill)
    //: and none of the latest message is taken; none, and it stays put.
    const obstacles = nameMarkBuddyObstacles("chat");
    const look = [box.left + box.width / 2, box.top + 20];
    for (const [pose, legs, y] of [["sit", "tuck", box.top - NMB_SEAT], ["stand", "", box.top - NMB_FEET + 1]]) {
      for (let x = box.right - NMB_W - 8; x >= box.left + 8; x -= 24) {
        if (nameMarkBuddyHits(x, y, pose, obstacles, legs)) continue;
        //: Held to the dock while it reads, like any perch on a panel.
        return nameMarkBuddyErrand({ pose, legs, x, y, anchor: dock, edge: { type: "top", y: box.top, left: box.left, right: box.right } }, "", 0, look);
      }
    }
    return false;
  }

  // --- what is going on around it ---------------------------------------------
  //: **Context, from events only** (the owner: "go to sleep if the user goes
  //: afk for too long, or putting on headphones if music or sound is playing
  //: ... or other things like that"). Each is a class on `#nm-buddy` that
  //: shows a prop the figure carries (`.nmp-*`, see the character interface)
  //: or changes a pose; nothing here polls.
  //:
  //: Sound: a page can only hear itself. What is detected is sound this app
  //: plays: an <audio> or <video> element (a recording, a voice note) through
  //: its play and pause events, and read aloud (`speakText`). Other apps'
  //: audio, the system mixer and the microphone are not reachable, and no
  //: permission is asked for.
  const nmbSounds = new Set();
  //: The props these show are drawn by the figure (`drawCharacter`'s prop
  //: slots); a renderer without them simply shows nothing for them.
  const NMB_PROPS_DRAWN = true;
  //: **A prop says what it is** (Brief 88 a, the owner: "what is this on
  //: the atlas companion??"). Hovered, the companion's tooltip names what it
  //: has on and why, read from the classes that show each one; with none,
  //: no tooltip (its name and what a click does are its label already).
  const NMB_PROP_WORDS = [
    ["nmb-music", "headphones on: something is playing"],
    ["nmb-reading", "reading glasses on: you are reading"],
    ["nmb-act-read", "reading a book"],
    ["nmb-act-bell", "ringing a bell: a reminder"],
    ["nmb-act-lantern", "holding up a star: it got dark"],
    ["nmb-act-carry", "carrying a note it just filed"],
    ["nmb-act-juggle", "juggling stars"],
    ["nmb-act-map", "reading its star map"],
    ["nmb-act-pushups", "doing push-ups on a mat"],
    ["nmb-act-weights", "lifting dumbbells"],
    ["nmb-act-tea", "sipping a cup of tea"],
    ["nmb-act-snack", "nibbling a biscuit"],
    ["nmb-act-fish", "fishing with a rod"],
    ["nmb-act-journal", "writing in a journal"],
    ["nmb-act-stars", "watching the stars"],
    ["nmb-act-blanket", "dozing under a blanket"],
    ["nmb-act-plant", "watering a plant"],
    ["nmb-act-puzzle", "working on a puzzle"],
    ["nmb-act-agree", "nodding along"],
    ["nmb-act-dance", "dancing a little"],
    ["nmb-act-proud", "posing proud"],
    ["nmb-act-lookdown", "peering down"],
    ["nmb-act-tiptoe", "tiptoeing"],
    ["nmb-act-sneeze", "sneezing"],
    ["nmb-act-hiccup", "hiccuping"],
    ["nmb-act-hug", "hugging itself"],
    ["nmb-act-tap", "tapping a foot"],
    ["nmb-act-shudder", "shuddering"],
    ["nmb-act-rubeyes", "rubbing its eyes"],
    ["nmb-act-nodoff", "nodding off"],
    ["nmb-act-firefly", "chasing a firefly"],
    ["nmb-act-starpile", "counting a pile of stars"],
    ["nmb-act-cardnap", "napping on a note card"],
    ["nmb-act-wavepointer", "waving at the pointer"],
    ["nmb-act-dinner", "eating dinner from a bowl"],
    ["nmb-act-bubbles", "blowing bubbles from a wand"],
    ["nmb-act-knit", "knitting a strand of starlight"],
    ["nmb-act-cloudpillow", "resting its chin on a cloud"],
    ["nmb-act-plane", "throwing a paper plane"],
    ["nmb-act-conduct", "conducting a tune"],
    ["nmb-act-sketch", "sketching the view"],
    ["nmb-act-kneel", "kneeling to look at something small"],
    ["nmb-act-leanedge", "leaning on the edge"],
    ["nmb-act-tailchase", "chasing its tail"],
    ["nmb-act-tailstretch", "stretching its tail"],
    ["nmb-act-balance", "balancing with its arms out"],
    ["nmb-act-skyfloat", "floating on its back"],
    ["nmb-act-daydream", "daydreaming"],
    ["nmb-act-pace", "pacing"],
    ["nmb-act-game", "making up a game"],
    ["nmb-act-tinker", "tinkering with a gear"],
    ["nmb-act-dust", "brushing itself off"],
    ["nmb-offline", "holding a broken link: you are offline"],
  ];
  function nameMarkBuddyNameProps(buddy, face) {
    const words = NMB_PROP_WORDS.filter(([cls]) => buddy.classList.contains(cls)).map(([, said]) => said);
    //: Asked of the classes that show the cap (characters-lazy.css, `.nmp-nightcap`), not of its computed
    //: opacity: that read settled the whole figure's pending style (INBOX 1667: `BUTTON.onpointerenter`
    //: 99ms of forced layout; 210ms at 4x CPU in the probe).
    const capShown = '.nmb-night:is([data-pose="sit"], [data-pose^="curl"], .nmb-act-lie), :is(.nmb-act-lie, :is([data-pose="sit"], [data-pose^="curl"]):is(.nmb-sleep, .nmb-act-nap)):not(.nmb-cap-off)';
    if (buddy.querySelector(".nmp-nightcap") && buddy.matches(capShown)) words.push(nameMarkBuddyHasAtlas(buddy) ? "a moon on its ear: it is resting" : "a night cap: it is resting");
    if (words.length) face.title = `${buddy.dataset.seed || "Your companion"}: ${words.join("; ")}`;
    else face.title = face.getAttribute("aria-label");
  }
  function nameMarkBuddySound(source, playing) {
    if (playing) nmbSounds.add(source);
    else nmbSounds.delete(source);
    for (const media of [...nmbSounds]) {
      if (media instanceof HTMLMediaElement && (media.paused || media.muted || !media.isConnected)) nmbSounds.delete(media);
    }
    if (NMB_PROPS_DRAWN) document.getElementById("nm-buddy")?.classList.toggle("nmb-music", nmbSounds.size > 0);
  }
  for (const type of ["play", "playing"]) {
    document.addEventListener(type, (event) => {
      if (event.target instanceof HTMLMediaElement) nameMarkBuddySound(event.target, !event.target.muted);
    }, true);
  }
  for (const type of ["pause", "ended", "emptied"]) {
    document.addEventListener(type, (event) => {
      if (event.target instanceof HTMLMediaElement) nameMarkBuddySound(event.target, false);
    }, true);
  }

  //: The hour (a nightcap and heavier eyes from 23:00 to 05:00) and whether
  //: the machine is online (unplugged, it holds its cable), checked on each
  //: decision and when the network changes.
  function nameMarkBuddyContext(buddy = document.getElementById("nm-buddy")) {
    if (!buddy || !NMB_PROPS_DRAWN) return;
    const hour = new Date().getHours();
    buddy.classList.toggle("nmb-night", hour >= 23 || hour < 5);
    buddy.classList.toggle("nmb-offline", navigator.onLine === false);
  }
  window.addEventListener("online", () => nameMarkBuddyContext());
  window.addEventListener("offline", () => nameMarkBuddyContext());

  //: Back to the window after five minutes away: a wave.
  let nameMarkBuddyBlurAt = 0;
  window.addEventListener("blur", () => {
    nameMarkBuddyBlurAt = Date.now();
  });
  window.addEventListener("focus", () => {
    if (nameMarkBuddyBlurAt && Date.now() - nameMarkBuddyBlurAt > 5 * 60 * 1000) nameMarkBuddyCue("wave");
    nameMarkBuddyBlurAt = 0;
  });

  //: The theme turned dark: it lights a little lantern for a moment.
  if (typeof MutationObserver === "function") {
    let darkBefore = document.documentElement.dataset.theme === "dark";
    new MutationObserver(() => {
      const dark = document.documentElement.dataset.theme === "dark";
      if (dark && !darkBefore) nameMarkBuddyCue("lantern");
      darkBefore = dark;
    }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  }

  //: The pointer's place is kept for a glance; while it peeks, at most five
  //: times a second (the owner, 2026-12-20: the gaze follows at half the rate it did, L-ui-modernisation-641), a pointer within reach sends it ducking behind its
  //: panel, and a moment after the pointer leaves it peeks out again. No
  //: layout is read: its own place is in `nmb`.
  document.addEventListener("pointermove", (event) => {
    nmb.pointer = [event.clientX, event.clientY];
    nmb.mouse = event.pointerType === "mouse";
    const now = Date.now();
    clearTimeout(nmb.restTimer);
    nmb.restTimer = setTimeout(() => nmb.pointer && nameMarkBuddyNotice(nmb.pointer[0], nmb.pointer[1], Date.now(), "", true), 350);
    if (now - nmb.lastInput > 1000) nameMarkBuddyAwake();
    if (!document.getElementById("nm-buddy")) return;
    nameMarkBuddyPointer.mark();
    //: At most five a second (`gapMs`), and the last move of a burst is never lost: a
    //: pointer that stops inside the burst is looked at a moment later.
    if (now - nmb.shyAt < nameMarkBuddyPointer.gapMs) {
      if (!nmb.trail) {
        nmb.trail = setTimeout(() => {
          nmb.trail = 0;
          nameMarkBuddyPointer(Date.now());
        }, nameMarkBuddyPointer.gapMs - (now - nmb.shyAt));
      }
      return;
    }
    nameMarkBuddyPointer(now);
  }, { passive: true });

  //: A click is something it may notice, if it is near. Here, beside the noticing, not in avatars-work.js:
  //: the pack loads in order, and a click between the two files threw (E2E pageerror on #333).
  document.addEventListener("pointerdown", (event) => {
    if (!event.target?.closest?.("#nm-buddy")) nameMarkBuddyNotice(event.clientX, event.clientY, Date.now(), "click");
  }, { passive: true, capture: true });

  function nameMarkBuddyPointer(now) {
    if (!nmb.pointer) return;
    const [px, py] = nmb.pointer;
    nmb.shyAt = now;
    nameMarkBuddyNotice(px, py, now);
    K.nameMarkBuddyShy(now);
    nameMarkBuddyRoomSoon(px, py);
  }

  //: **Out of hit testing while the mouse is far** (L-ui-modernisation-201).
  //: After each frame that lays out, the browser hit-tests the page at the
  //: pointer for hover and the cursor, and a wheel hit-tests its target; over
  //: the companion's hundred layers that cost 16 ms/s idle and 1.7 ms a wheel
  //: step (A/B, pointer still on the page). A mouse further than `farPx` from
  //: its box marks it `data-nmb-far` (characters-lazy.css: no pointer events),
  //: looked at on each move (the browser sends a mouse's moves once a frame)
  //: from `nmb` alone, written only when it changes, so the mouse is near and
  //: it answers again before it can be reached. Never while it rides a
  //: scroll area (its place there goes stale), with its menu open, or for a
  //: touch or a pen, which hit-test where they land.
  nameMarkBuddyPointer.farPx = 24;
  nameMarkBuddyPointer.gapMs = 200;
  //: Not while it is going somewhere: `nmb.x` and `nmb.y` are where it is going, not where it is drawn, so a mouse on the
  //: walking figure read as far from it and the right-click went through to the page behind (companionmenu.js,
  //: "right-click mid-walk" and "mid-poof": the face answered 'pointer-events: none').
  nameMarkBuddyPointer.moving = () => [nmb.anim, nmb.hopAnim, nmb.glideAnim].some((a) => a && (a.playState === "running" || a.playState === "paused"));
  nameMarkBuddyPointer.away = (px, py) => {
    if (!Number.isFinite(nmb.x) || !Number.isFinite(nmb.y) || nmb.ride || nameMarkBuddyMenuOpen() || nameMarkBuddyPointer.moving()) return false;
    const s = nmb.scale || 1;
    const m = nameMarkBuddyPointer.farPx;
    return px < nmb.x - m || py < nmb.y - m || px > nmb.x + NMB_W * s + m || py > nmb.y + NMB_H * s + m;
  };
  nameMarkBuddyPointer.mark = () => {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy) return;
    const far = !!nmb.pointer && nmb.mouse === true && nameMarkBuddyPointer.away(nmb.pointer[0], nmb.pointer[1]);
    if (buddy.hasAttribute("data-nmb-far") !== far) buddy.toggleAttribute("data-nmb-far", far);
  };
  document.addEventListener("pointerdown", (event) => {
    if (event.pointerType !== "mouse") {
      nmb.mouse = false;
      nameMarkBuddyPointer.mark();
    }
  }, { passive: true, capture: true });
  //: End of the far hit test.

  //: **Room for what you reach for** (INBOX 1463, the owner: "a non intrusive
  //: companion"). The pointer within its trait's `room` of it, not on it (on
  //: it is reaching for it: a pet, a drag), and resting there `NMB_ROOM_MS`:
  //: one hit test at the pointer, and if what is under it is a control the
  //: companion covers or touches, it steps aside along its edge, once in
  //: `NMB_ROOM_COOL_MS` at most. Nothing is read while the pointer moves: its
  //: own place is in `nmb`.
  const NMB_ROOM_MS = 350;
  const NMB_ROOM_COOL_MS = 6000;
  function nameMarkBuddyRoomSoon(px, py) {
    clearTimeout(nmb.roomTimer);
    if (!Number.isFinite(nmb.x) || nmb.pinned || nmb.away || nmb.visit) return;
    const scale = nmb.scale || 1;
    const dx = Math.max(nmb.x - px, 0, px - (nmb.x + NMB_W * scale));
    const dy = Math.max(nmb.y - py, 0, py - (nmb.y + NMB_H * scale));
    const d = Math.hypot(dx, dy);
    if (d === 0 || d > nameMarkBuddyTraits().room) return;
    //: Its hit test and box read after the frame's layout (`nmb.afterLayout`, L-ui-modernisation-367), not in the timer.
    nmb.roomTimer = setTimeout(() => nmb.afterLayout(() => nameMarkBuddyRoom(px, py)), NMB_ROOM_MS);
  }
  function nameMarkBuddyRoom(px, py) {
    const buddy = document.getElementById("nm-buddy");
    const now = Date.now();
    if (!buddy || now - (nmb.roomAt || 0) < NMB_ROOM_COOL_MS || nameMarkBuddyMenuOpen()) return;
    if (["moving", "reacting"].includes(nameMarkBuddyState(buddy))) return;
    const el = document.elementFromPoint(px, py);
    const control = el && !el.closest("#nm-buddy-band, #nm-buddy") ? el.closest(NAME_MARK_BUDDY_NEVER_COVER) : null;
    const box = control ? nameMarkBuddyShown(control) : null;
    if (!box) return;
    const reach = { left: box.left - 8, right: box.right + 8, top: box.top - 8, bottom: box.bottom + 8 };
    if (!nameMarkBuddyHits(nmb.x, nmb.y, nmb.pose, [reach], nmb.legs)) return;
    nmb.roomAt = now;
    const here = { ...(nmb.spot || {}), x: nmb.x, y: nmb.y, pose: nmb.pose, legs: nmb.legs };
    const aside = nameMarkBuddyStepAside(here, [...nameMarkBuddyObstacles(nameMarkBuddyTab()), reach]);
    nmb.moves = (nmb.moves || 0) + 1;
    nmb.moveWhy = "making room for the pointer";
    if (aside.x !== here.x || aside.y !== here.y) nameMarkBuddyMoveTo(buddy, aside);
    else nameMarkBuddyQueuePlace();
  }
  Object.assign(K, { NMB_PROPS_DRAWN, nameMarkBuddyBellErrand, nameMarkBuddyChatErrand, nameMarkBuddyContext, nameMarkBuddyErrand, nameMarkBuddyHeadAt, nameMarkBuddyNameProps, nameMarkBuddyNotice, nameMarkBuddyPointer });
  Object.assign(window, { nameMarkBuddySound });
})();
