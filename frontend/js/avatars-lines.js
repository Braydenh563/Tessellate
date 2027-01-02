// avatars-lines.js: what a mark says, its idle acts, the pointer and the companion's seed
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NAME_MARK_EYEWEAR_KINDS, NAME_MARK_HAIR_KINDS, NAME_MARK_HAIR_TONE_KINDS, NAME_MARK_HAT_KINDS, NAME_MARK_SKIN_KINDS, NMB_CURVE, nameMark, nameMarkBuddyCustom, nameMarkOnScreen, nameMood, ownNameMarkStyle } = K;
  //: What a face says when it is poked, by mood. No exclamation marks: the
  //: app's copy rule holds for the faces too.
  const NAME_MARK_LINES = {
    happy: ["Hi there.", "Good to see you."], excited: ["Let's go.", "Ooh, what are we doing?"],
    sad: ["It's fine. I'm fine.", "..."], angry: ["Hmph.", "What now?"], dramatic: ["Alas.", "The drama of it all."],
    surprised: ["Oh.", "You startled me."], sleepy: ["Five more minutes.", "zzz…"], nervous: ["Is it the deadline?", "Um. Hi."],
    sly: ["I know things.", "Heh."], calm: ["Breathe.", "All is well."], serious: ["Focus.", "Back to work."],
    confused: ["Wait, what?", "Which tab was I on?"], hungry: ["Is it lunch yet?", "Snack break?"], cool: ["Sup.", "Stay cool."],
    love: ["You're doing great.", "Proud of you."], laughing: ["Ha. Good one.", "Stop, I can't."], unimpressed: ["Meh.", "Sure."],
    dizzy: ["Everything is spinning.", "Whoa."], uwu: ["Hewwo.", "Hi hi."], evil: ["Muahaha.", "All according to plan."],
    sick: ["I need soup.", "Achoo."], dead: ["Tell my notes I loved them.", "x_x"], starstruck: ["Wow.", "Amazing."],
    cute: ["Hi.", "Boop."], drunk: ["Heyyy.", "Who moved the floor."], greedy: ["Time is money.", "Stonks."],
  };

  //: Lines any mood may say beside its own, about the work rather than the weather (L-chat-781): with them
  //: every mood has ten or more to draw from, and a poke is not the same two for ever.
  const NAME_MARK_COMMON = [
    "Anything to jot down?", "Your notes are all here.", "Ask me where something went.", "A quick note keeps a thought.",
    "Try searching for it.", "Tags find things later.", `${keysOr("findAnything", "Find")} finds anything.`, "Nothing is lost while it is written down.",
  ];
  let lastNameMarkLine = "";

  function nameMarkLine(seed) {
    const reading = nameMood(seed);
    const lines = [...(NAME_MARK_LINES[reading.mood] || ["Hello.", "Need anything?", "Still here."]), ...NAME_MARK_COMMON];
    //: Never the line just said: with two lines a mood, a plain random pick repeated one a poke in two (audit G8).
    const fresh = lines.filter((line) => line !== lastNameMarkLine);
    const pool = fresh.length ? fresh : lines;
    lastNameMarkLine = pool[Math.floor(Math.random() * pool.length)];
    return lastNameMarkLine;
  }

  //: A face drawn to always move (the viewer, the companion, the dashboard):
  //: its wrapper is what the CSS reads, not the Avatar animation setting,
  //: which is for the faces that sit in lists. Off and reduced motion still win.
  function nameMarkLive(seed, size) {
    const holder = document.createElement("span");
    holder.className = "nm-live";
    holder.appendChild(nameMark(seed, size));
    return holder;
  }

  //: A poke: a hop and a spin. The class comes off when the animation ends.
  function nameMarkReact(svg) {
    if (!svg) return;
    //: The class is taken off and a layout forced only to restart a hop that is still playing (a second poke
    //: inside 800ms); on a face at rest it is one class add with no read (INBOX 1716: a poke's forced layout).
    if (svg.classList.contains("nm-react")) {
      svg.classList.remove("nm-react");
      void svg.getBoundingClientRect();
    }
    svg.classList.add("nm-react");
    setTimeout(() => svg.classList.remove("nm-react"), 800);
  }

  //: **The bubble never sits over text** (L-general-877): it opens above the face; when that lands on card text or a
  //: control, it is tried below, then left, then right of the face, and the place with the fewest covered samples wins, a sample off screen counting as covered
  //: (the first, on a tie). Samples are a 5 by 3 grid of the bubble's box; the topmost element at each (the bubble and
  //: the figure ignore the pointer, so they are skipped) counts when it holds a text node of its own or is a control.
  function nameMarkSayCovered(bubble) {
    const box = bubble.getBoundingClientRect();
    let hits = 0;
    for (let i = 0; i < 5; i += 1) {
      for (let j = 0; j < 3; j += 1) {
        const x = box.left + (box.width * (i + 0.5)) / 5;
        const y = box.top + (box.height * (j + 0.5)) / 3;
        if (x < 0 || y < 0 || x > innerWidth || y > innerHeight) {
          hits += 1;
          continue;
        }
        const hit = document.elementsFromPoint(x, y).find((el) => !el.closest("#nm-buddy, .nm-say"));
        if (!hit) continue;
        const own = [...hit.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
        if (own || hit.matches("button, a, input, textarea, select, [role=button]")) hits += 1;
      }
    }
    return hits;
  }
  function nameMarkSayPlace(bubble) {
    let best = nameMarkSayCovered(bubble);
    if (!best || bubble.closest(".nm-viewer-stage")) return;
    let bestSide = "";
    for (const side of ["below", "left", "right"]) {
      bubble.dataset.side = side;
      //: Beside the face there is no shifting it back in: a side that would cut the words off is no side.
      const at = side === "below" ? null : bubble.getBoundingClientRect();
      if (at && (at.left < 8 || at.right > innerWidth - 8)) continue;
      const hits = nameMarkSayCovered(bubble);
      if (hits < best) {
        best = hits;
        bestSide = side;
      }
      if (!best) break;
    }
    if (bestSide) bubble.dataset.side = bestSide;
    else delete bubble.dataset.side;
  }

  //: A speech bubble beside a face, for a moment.
  function nameMarkSay(anchor, text, ms = 2600) {
    //: In the enlarged view the card clips what leaves it (L-chat-1655: a bubble with a "Set a reminder" button ran
    //: 35px past the card's right edge), so the bubble is kept inside the card, not just the window. It hangs from the
    //: figure's corner (left auto), so it is moved by `translate`, which the card's rule leaves free; the last shift
    //: is taken off before it is measured, so a second call re-fits rather than stacks.
    const fitInCard = (bubble, card) => {
      bubble.style.translate = "none";
      const box = bubble.getBoundingClientRect();
      const edge = card.getBoundingClientRect();
      const gap = 8;
      const over = Math.max(0, box.right - (edge.right - gap)) || -Math.max(0, edge.left + gap - box.left);
      if (over) bubble.style.translate = `${-Math.ceil(over)}px 0`;
      else bubble.style.removeProperty("translate");
    };
    if (!anchor) return;
    anchor.querySelector(".nm-say")?.remove();
    const bubble = document.createElement("span");
    bubble.className = "nm-say";
    bubble.setAttribute("role", "status");
    bubble.textContent = text;
    anchor.appendChild(bubble);
    //: Kept inside the window: a face at the edge (the companion at the
    //: right) used to say half its line off screen. Measured at the next frame's start, before it is drawn
    //: (the bubble is never painted unshifted), not here: a rect read in the poke's own task billed the
    //: page's whole pending restyle to it (INBOX 1716: release 239ms, 106 of them layout).
    afterFrames(() => {
      if (!bubble.isConnected) return;
      nameMarkSayPlace(bubble);
      const card = bubble.closest(".nm-viewer-card");
      if (card) {
        fitInCard(bubble, card);
        //: The figure's own fit runs over its first frames and moves the face under the bubble, so it is kept in
        //: again once that has settled (measured: the corner moved 33px between the first frame and 500ms).
        setTimeout(() => bubble.isConnected && fitInCard(bubble, card), 800);
        return;
      }
      const box = bubble.getBoundingClientRect();
      const shift = Math.max(0, box.right - (innerWidth - 8)) || -Math.max(0, 8 - box.left);
      if (shift && /^(below)?$/.test(bubble.dataset.side || "")) bubble.style.left = `calc(50% - ${Math.ceil(shift)}px)`;
    }, 1);
    setTimeout(() => bubble.remove(), ms);
  }

  //: How long after it arrives in the view a pointer it landed under is not
  //: yet a hover (the view's fit runs over its first two frames).
  const NMB_VISIT_SETTLE_MS = 700;

  //: **The larger faces have a life of their own too** (the owner: "my popup
  //: character doesnt really have much expression, same with when it is a
  //: profile avatar and only gets it if it is an active companion"). One
  //: shared timer, every 5 to 10 seconds, picks one face that is on screen
  //: and at least `NM_IDLE_MIN` px (the large view, the profile head, persona
  //: cards, the preview; never a list's small marks) and plays one small act
  //: on it: a glance, a double blink, a hop, a wave in the large view. The
  //: timer stops when there is nothing to animate and is started again when
  //: a large face comes into view or the large view opens. Each act is a
  //: short Web Animation on a part the face already has (its eyes, its
  //: blinks, its arm), so nothing restyles the page. Off with Avatar
  //: animation off, reduced motion, the companion's Behaviour set to Still,
  //: or the matching switch in What it does.
  const NM_IDLE_MIN = 48;
  let nameMarkIdleTimer = 0;
  function nameMarkIdleWake() {
    if (!nameMarkIdleTimer) nameMarkIdleTimer = setTimeout(nameMarkIdleTick, 3000 + Math.random() * 3000);
  }
  //: Motion still: what stops the loops. A hand-over asks only this (L184: with "What it does" off the giggle
  //: still runs, and its end went in one frame, 3.21 px).
  function nameMarkMotionStill() {
    const root = document.documentElement;
    return root.dataset.avatarMotion === "off" || root.dataset.motion === "reduced" || reducedMotionWanted();
  }
  function nameMarkIdleQuiet() {
    return nameMarkMotionStill() || nameMarkBuddyActions() === "off";
  }
  function nameMarkIdleTick() {
    nameMarkIdleTimer = 0;
    if (nameMarkIdleQuiet()) return;
    if (document.hidden) {
      document.addEventListener("visibilitychange", nameMarkIdleWake, { once: true });
      return;
    }
    const viewer = document.querySelector(".nm-viewer .nm-viewer-figure");
    const big = viewer ? [viewer] : [...nameMarkOnScreen].filter((face) => face.isConnected && !face.closest("#nm-buddy, .nm-viewer")
      && (Number(face.dataset.nmSize || face.getAttribute("width")) || 0) >= NM_IDLE_MIN);
    if (!big.length) return;
    nameMarkIdleAct(big[Math.floor(Math.random() * big.length)]);
    //: The large view is watched: its beat is twice as quick.
    nameMarkIdleTimer = setTimeout(nameMarkIdleTick, viewer ? 2500 + Math.random() * 3000 : 5000 + Math.random() * 5000);
  }
  function nameMarkIdleAct(el, pick = "") {
    if (!el?.isConnected || typeof el.animate !== "function" || nameMarkIdleQuiet()) return;
    const inViewer = !!el.closest(".nm-viewer");
    const acts = ["glance", "glance", "blink"];
    if (!nameMarkBuddyActOff("hop")) acts.push("hop");
    if (inViewer && !nameMarkBuddyActOff("wave")) acts.push("wave");
    //: In the large view it also looks about and fidgets (INBOX 443).
    if (inViewer) acts.push("look", "shift");
    const act = pick || acts[Math.floor(Math.random() * acts.length)];
    const part = (sel) => el.querySelector(sel);
    if (act === "glance") {
      const side = nameMarkPointer ? Math.sign(nameMarkPointer[0] - (innerWidth / 2)) || 1 : Math.random() < 0.5 ? -1 : 1;
      part(".nm-eyes")?.animate([
        { translate: "0 0" }, { translate: `${side * 2.4}px 0`, offset: 0.2 }, { translate: `${side * 2.4}px 0`, offset: 0.55 },
        { translate: `${-side * 1.6}px 0`, offset: 0.7 }, { translate: "0 0" },
      ], { duration: 2600, easing: NMB_CURVE.inOut });
    } else if (act === "blink") {
      //: Every `.nm-blinks` group, not the first: Atlas draws one per eye (INBOX 1644,
      //: the owner: only one eye blinks), the generated faces one group for both.
      //: Atlas closes by its lid (`.atl-lid` down), never by squashing the group: that left a sliver of open eye (L-ui-modernisation-315).
      for (const grp of el.querySelectorAll(".nm-blinks")) {
        const atl = grp.classList.contains("atl-blink"), k = atl ? "translate" : "transform", [o, c] = atl ? ["0 0", "0 8px"] : ["scaleY(1)", "scaleY(0.1)"];
        (atl ? grp.querySelector(".atl-lid") : grp)?.animate([{ [k]: o }, { [k]: c, offset: 0.12 }, { [k]: o, offset: 0.3 }, { [k]: c, offset: 0.45 }, { [k]: o, offset: 0.62 }, { [k]: o }], { duration: 800, easing: NMB_CURVE.linear });
      }
    } else if (act === "look") {
      part(".nm-eyes")?.animate([
        { translate: "0 0" }, { translate: "-2.4px 0", offset: 0.22 }, { translate: "-2.4px 0", offset: 0.4 },
        { translate: "2.4px 0", offset: 0.58 }, { translate: "2.4px 0", offset: 0.78 }, { translate: "0 0" },
      ], { duration: 2800, easing: NMB_CURVE.inOut });
    } else if (act === "shift") {
      //: `rotate`, which composes with the figure's own `scale` and loop.
      (el.querySelector(".nm-figure") || el).animate([
        { rotate: "0deg" }, { rotate: "3deg", offset: 0.35 }, { rotate: "-2deg", offset: 0.7 }, { rotate: "0deg" },
      ], { duration: 1800, easing: NMB_CURVE.inOut });
    } else if (act === "hop") {
      nameMarkReact(el.matches(".name-mark") ? el : part(".name-mark"));
    } else if (act === "wave") {
      part(".nmb-arm-r")?.animate([
        { rotate: "0deg" }, { rotate: "-120deg", offset: 0.31 }, { rotate: "-100deg", offset: 0.42 },
        { rotate: "-125deg", offset: 0.53 }, { rotate: "-105deg", offset: 0.64 }, { rotate: "0deg" },
      ], { duration: 3000, easing: NMB_CURVE.inOut });
    }
  }
  //: The pointer onto a large face: it notices (a blink), at most once in
  //: two seconds a face.
  const nameMarkNoticed = new WeakMap();
  document.addEventListener("pointerover", (event) => {
    const el = event.target.closest?.(".nm-viewer-figure, .name-mark");
    if (!el || el.closest("#nm-buddy") || (event.pointerType && event.pointerType !== "mouse")) return;
    const big = el.matches(".nm-viewer-figure") || (Number(el.dataset.nmSize || el.getAttribute("width")) || 0) >= NM_IDLE_MIN;
    const now = performance.now();
    if (!big || now - (nameMarkNoticed.get(el) || -1e9) < 2000) return;
    nameMarkNoticed.set(el, now);
    nameMarkIdleAct(el.closest(".nm-viewer-figure") || el, "blink");
  }, { passive: true });

  //: One delegated listener for every face in the app: a poke always, and the
  //: large view when the face is not inside a control (a face in the Settings
  //: head's profile button still opens the profile, and hops on the way).
  document.addEventListener("click", (event) => {
    const svg = event.target.closest?.(".name-mark");
    if (!svg || svg.closest(".nm-viewer, #nm-buddy")) return;
    nameMarkReact(svg);
    if (svg.closest("button, a, [role='button'], label, select, summary")) return;
    openNameMarkViewer(svg.dataset.nmSeed || "");
  });

  //: **Your own picture, enlarged by a double-click** (INBOX 426 w, the
  //: owner: the profile picture "cannot be enlarged like the companion"),
  //: wherever it is drawn: the profile's head, and the Settings head's
  //: button (whose single click still goes to your profile).
  document.addEventListener("dblclick", (event) => {
    const holder = event.target.closest?.("[data-user-mark]");
    if (!holder) return;
    event.preventDefault();
    openNameMarkViewer(typeof userMarkSeed === "function" ? userMarkSeed() : "You");
  });

  //: **Eyes that follow the pointer**, when Appearance says so. One listener,
  //: at most one update a frame, and only the faces on screen (the observer's
  //: `data-nm-on`), each nudged by a pair of custom properties the CSS turns
  //: into a small eye shift and head tilt. Nothing runs while it is off.
  let nameMarkFollowFrame = 0;
  let nameMarkPointer = null;
  //: On the parts that read the two numbers (they do not inherit: L-general-13000), and only when the look has moved.
  const nameMarkFollowLook = (face, look) => {
    for (const el of [face, ...face.querySelectorAll(".nm-eyes, .nm-body")]) {
      ["--nm-lx", "--nm-ly"].forEach((name, i) => el.style.getPropertyValue(name) === look[i] || el.style.setProperty(name, look[i]));
    }
  };
  document.addEventListener("pointermove", (event) => {
    if (document.documentElement.dataset.avatarFollow !== "on") return;
    nameMarkPointer = [event.clientX, event.clientY];
    if (nameMarkFollowFrame) return;
    nameMarkFollowFrame = requestAnimationFrame(() => {
      nameMarkFollowFrame = 0;
      const [px, py] = nameMarkPointer;
      const faces = [];
      for (const face of nameMarkOnScreen) {
        if (!face.isConnected) nameMarkOnScreen.delete(face);
        //: Not the companion's: it has its own attention (`nameMarkBuddyNotice`)
        //: and does not follow every move.
        else if (faces.length < 40 && !face.closest("#nm-buddy")) faces.push(face);
      }
      //: Every box read first, then every property written: a write between
      //: two reads forces a style and layout pass per face.
      const boxes = faces.map((face) => face.getBoundingClientRect());
      faces.forEach((face, i) => {
        const box = boxes[i];
        const dx = px - (box.left + box.width / 2);
        const dy = py - (box.top + box.height / 2);
        const reach = Math.max(160, box.width * 3);
        nameMarkFollowLook(face, [dx, dy].map((d) => Math.max(-1, Math.min(1, d / reach)).toFixed(2)));
      });
    });
  }, { passive: true });

  //: **The corner companion.** Off by default; Appearance chooses you, the
  //: chat's persona, or nobody. Draggable anywhere (its place is remembered),
  //: hidden by its own close button, and it says something when poked.
  function nameMarkBuddySeed() {
    if (AvatarKit.nmb?.guest) return AvatarKit.nmb.guest; // the screensaver's own choice, while it is up
    const choice = typeof appearancePref === "function" ? appearancePref("avatar-buddy", "off") : "off";
    if (choice === "me") return typeof userMarkSeed === "function" ? userMarkSeed() : "You";
    //: The chat's persona, and Atlas when the chat speaks as the default
    //: voice (an empty picker value). Falling back to the person was the old
    //: rule from before Atlas had a face, and it put you in the corner when
    //: you had asked for the persona.
    if (choice === "persona") return document.getElementById("persona-select")?.value || "Atlas";
    //: Atlas itself, whichever persona the chat is using (the owner: "I want
    //: atlas to be a companion option regardless").
    if (choice === "atlas") return "Atlas";
    if (choice === "custom") return nameMarkBuddyCustom().name;
    return null;
  }

  //: The companion follows the chat's picker when it is showing the persona.
  document.addEventListener("change", (event) => {
    if (event.target?.id === "persona-select") syncNameMarkBuddy();
  });

  //: The dashboard's mark seed (`dashboardMarkSeed`) is in dashboard.js: the dashboard asks it at boot.

  // --- the profile's "Your look" controls ------------------------------------
  //: Shuffle, back to the name's own, and the pickers (look, mood, hair,
  //: hair colour, skin, clothes, headwear, eyewear, holding), each "From your
  //: name" by default. Every
  //: change redraws your face everywhere at once and marks the profile form
  //: unsaved; Save preferences keeps it (`avatar_style`).
  //: The last word of a row is the group its picker sits in; the parts and what each may be are in avatars-costumes.js.
  const { NM_NEW_PARTS } = K;
  const newPart = (key, label, group) => [key, label, NM_NEW_PARTS[key], group];
  const PROFILE_LOOK_PARTS = [
    newPart("costume", "Costume", "Figure"),
    newPart("kind", "Kind", "Figure"),
    newPart("coat", "Creature's colour", "Figure"),
    ["look", "Look", () => ["masculine", "feminine", "neutral"], "Figure"],
    newPart("build", "Build", "Figure"),
    ["skin", "Skin", () => NAME_MARK_SKIN_KINDS, "Figure", () => Object.fromEntries(K.NM_CHAR_SKINS.map((one) => [one.name, one.skin]))],
    ["mood", "Mood", () => ["happy", "excited", "calm", "cool", "cute", "sly", "evil", "sleepy", "dramatic", "love", "laughing", "unimpressed", "surprised", "serious", "nervous", "confused", "hungry", "greedy", "sad", "angry", "starstruck", "uwu", "dizzy", "sick", "dead", "drunk"], "Face"],
    newPart("eyes", "Eyes", "Face"),
    newPart("eyetone", "Eye colour", "Face"),
    ["hair", "Hair", () => NAME_MARK_HAIR_KINDS, "Face"],
    ["hairtone", "Hair colour", () => NAME_MARK_HAIR_TONE_KINDS, "Face", () => K.NM_CHAR_HAIR_TONES],
    newPart("beard", "Facial hair", "Face"),
    newPart("marks", "Marks", "Face"),
    ["outfit", "Clothes", () => K.NM_OUTFIT_KINDS, "Clothes"],
    newPart("outfittone", "Clothes colour", "Clothes"),
    newPart("sleeves", "Sleeves", "Clothes"),
    newPart("bottoms", "Legs", "Clothes"),
    newPart("bottomtone", "Legs colour", "Clothes"),
    newPart("shoes", "Shoes", "Clothes"),
    ["hat", "Headwear", () => NAME_MARK_HAT_KINDS.concat(K.NM_HATS_KNOWN), "Extras"],
    newPart("hattone", "Headwear colour", "Extras"),
    ["eyewear", "Eyewear", () => NAME_MARK_EYEWEAR_KINDS.concat(K.NM_FACEWEAR_KNOWN), "Extras"],
    newPart("ears", "Ears", "Extras"),
    newPart("neck", "Neck", "Extras"),
    newPart("back", "On the back", "Extras"),
    ["hand", "Holding", () => K.nmHandKinds(), "Extras"],
    newPart("handtone", "Held thing's colour", "Extras"),
    newPart("extratone", "Second colour", "Extras"),
  ];

  //: Appearance's "Your own character" companion: shown only while it is
  //: the choice, its pickers built once.
  //: **Made, or read from a name?** (the owner: "I havent made a custom avatar
  //: yet but it set one randomly ... on the companion when I clicked it. but
  //: I as a user might not have even known how to make a custom avatar").
  //: Your face counts as made once you picked any part in Profile; your own
  //: character once it has a name or a part.
  function nameMarkBuddyMade(kind) {
    if (kind === "me") return Object.values(ownNameMarkStyle()).some((v) => v !== "" && v !== undefined && v !== null && v !== 0);
    if (kind === "custom") {
      try {
        return !!prefs.get("avatar-buddy-custom", null);
      } catch (e) {
        return false;
      }
    }
    return true;
  }
  Object.assign(K, { NMB_VISIT_SETTLE_MS, NM_IDLE_MIN, nameMarkBuddySeed, nameMarkIdleQuiet, nameMarkLine, nameMarkLive, nameMarkMotionStill, nameMarkReact, nameMarkSay });
  Object.assign(window, { PROFILE_LOOK_PARTS, nameMarkBuddyMade, nameMarkIdleAct, nameMarkIdleQuiet, nameMarkIdleWake, nameMarkLine, nameMarkLive, nameMarkReact, nameMarkSay });
})();
