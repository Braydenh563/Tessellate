// avatars-mind.js: deciding what to do, the tick, expressions, reactions and cues
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NAME_MARK_BUDDY_ACTS, NAME_MARK_BUDDY_COSTUMES, NAME_MARK_BUDDY_KINDS, NAME_MARK_BUDDY_MOODS, NAME_MARK_FACES, NMB_BOARD_WANDER, NMB_CURVE, NMB_DROWSY_MS, NMB_LOUD_ACTS, NMB_LOUD_GAP_MS, NMB_QUIET_ACTS, NMB_RESTING_ACTS, NMB_SLEEP_MS, NMB_STANCES, NMB_W, NMB_YAWN_MS, characterRendererFor, isAtlasSeed, nameCharacterFigure, nameMarkBuddyAct, nameMarkBuddyActOff, nameMarkBuddyActions, nameMarkBuddyActivitiesOff, nameMarkBuddyAim, nameMarkBuddyBehindCover, nameMarkBuddyCurlUp, nameMarkBuddyEmote, nameMarkBuddyHasAtlas, nameMarkBuddyLieRoom, nameMarkBuddyMenuOpen, nameMarkBuddyMind, nameMarkBuddyNoTravel, nameMarkBuddyOnBoard, nameMarkBuddyPickVariant, nameMarkBuddyRelease, nameMarkBuddySchedule, nameMarkBuddySpellFactor, nameMarkBuddyState, nameMarkBuddyStill, nameMarkBuddyToBed, nameMarkBuddyTraits, nameMarkSay, nameMood, nmb, nmbTempo, placeNameMarkBuddy, queueNameMarkBuddyCheck } = K;
  //: A nap's weight: wanted after 90s of quiet; at night after a quiet half minute, and none just after it was woken (it nodded off again at once).
  function nameMarkBuddyNapWeight(idle, night, now) {
    if (idle > 90 * 1000) return 3;
    return night && idle > 30 * 1000 && now >= (nmb.awakeUntil || 0) ? 1 : 0;
  }
  //: What you are doing, as the mind's multipliers; each pick also asks which of its own doings the figure that is out can do.
  function nameMarkBuddyDrive(now, idle) {
    nmb.doingsWake?.();
    return nmb.mind?.drive(now, idle) || {};
  }
  //: The weighted pick: every behaviour that suits where it is and is off
  //: its cooldown, weighted by the moment. No layout is read here: the pose,
  //: the perch and the times are all kept in `nmb`.
  function nameMarkBuddyDecide(now = Date.now(), hour = new Date().getHours()) {
    const idle = now - nmb.lastInput;
    const night = hour >= 22 || hour < 6;
    const reading = nmb.reading || {};
    const leans = [NAME_MARK_BUDDY_MOODS[reading.mood], NAME_MARK_BUDDY_KINDS[reading.animal], NAME_MARK_BUDDY_COSTUMES?.[reading.costume]].filter(Boolean);
    const actions = nameMarkBuddyActions();
    const off = nameMarkBuddyActivitiesOff();
    //: The calm budget (below): a sudden or large act at most once a minute
    //: or so, and none while you type or scroll.
    //: Watched in its large view, the calm budget and Fewer do not hold it
    //: back (Off still does, and every switch in What it does).
    const calm = !!nmb.visit || nameMarkBuddyCalmAllows(now, nmb.loudAt || 0, nmb.loudGap || NMB_LOUD_GAP_MS, nmb.keyAt || 0, nameMarkBuddyScrollAgo());
    //: Which Atlas it is, for its stances (none for any other companion).
    nmb.atlasLook = document.querySelector("#nm-buddy svg.atl-layer")?.dataset.atlasLook || "";
    //: What you are doing (`NMB_MIND.drive`, companion-menu.js), once loaded.
    const drive = nameMarkBuddyDrive(now, idle);
    const { loud } = nameMarkBuddyTraits();
    const pool = [];
    let total = 0;
    for (const [act, spec] of Object.entries(NAME_MARK_BUDDY_ACTS)) {
      if (!spec.poses.includes(nmb.pose)) continue;
      if (spec.lazy && !nmb.travelPlay) continue;
      if (spec.legs === "out" && nmb.legs) continue;
      //: Tucked behind the bottom bar, only what its eyes can do.
      if (nmb.legs === "peek" && !["blink", "look", "glance", "yawn", "nap"].includes(act)) continue;
      if (spec.edge && (nmb.edgeType !== spec.edge || nmb.visit)) continue;
      //: In the large view there is no bar to peek down from.
      if (nmb.visit && act === "peekdown") continue;
      if ((nmb.cool[act] || 0) > now || act === nmb.lastAct) continue;
      if (nameMarkBuddyActOff(act, off)) continue;
      if (!calm && NMB_LOUD_ACTS.includes(act)) continue;
      let w = spec.w * nameMarkBuddySpellFactor(act, hour, nmb.cat.state.mood);
      if (act === "yawn") w = idle > NMB_YAWN_MS ? 4 : night ? 2 : 0;
      //: At night a nap still wants a quiet half minute, and none just after it was woken (it nodded off again at once).
      if (act === "nap") w = nameMarkBuddyNapWeight(idle, night, now);
      if (act === "glance" && !nmb.pointer) w = 0;
      //: The wave is the pointer-idle trigger's alone (`nmb.waveRest`); the card nap needs a card under it (INBOX 1711).
      if (act === "wavepointer" || (act === "cardnap" && !nmb.cardEdge())) w = 0;
      w *= leans.reduce((by, lean) => by * (lean[act] ?? 1), 1);
      //: Its own slow mood: energy, curiosity and sociability (0 to 1).
      const { energy, curiosity, sociability } = nmb.mood;
      if (["hop", "kick", "dangle", "wave", "stretch", "swing", "onehand", "feet"].includes(act)) w *= 0.4 + energy;
      if (["yawn", "nap", "sloth", "lie", "beanbag"].includes(act)) w *= 1.6 - energy;
      //: A nap lying down wants you away a while, or the night.
      if (act === "lie" && idle < 60 * 1000 && !night) w = 0;
      if (["look", "glance", "peek", "peekdown", "scratch", "read"].includes(act)) w *= 0.5 + curiosity;
      if (["wave", "glance"].includes(act)) w *= 0.4 + sociability;
      if (["peek", "peekdown", "turn"].includes(act)) w *= 1.4 - sociability;
      if (now < nmb.grumpyUntil && ["wave", "glance", "hop", "cheer"].includes(act)) w = 0;
      const warm = K.nameMarkBuddyWarmthAt(nmb.feel, now);
      if (["wave", "hop", "tilt", "shrug", "read", "glance"].includes(act)) w *= Math.max(0.2, 1 + warm * 0.8);
      if (["peek", "peekdown"].includes(act)) w *= Math.max(0.2, 1 - warm * 0.5);
      //: Ignored for twenty minutes while you are busy: it tries for your
      //: attention with a wave.
      if (act === "wave" && now - nmb.lastPoke > 20 * 60 * 1000 && idle < 30000) w *= 4;
      if (night && ["hop", "wave", "kick"].includes(act)) w *= 0.5;
      if (act === "hop" && nmb.onBoard) w *= NMB_BOARD_WANDER / 0.35;
      if (now - nmb.lastCheer < 60000 && ["hop", "wave", "kick", "dangle"].includes(act)) w *= 2;
      if (now - nmb.lastPoke < 20000 && ["glance", "wave", "look"].includes(act)) w *= 2;
      //: A stance is Atlas's, in the look it was drawn for.
      const stance = NMB_STANCES[act];
      if (stance && (!nmb.atlasLook || nmb.atlasLook !== stance.look)) w = 0;
      if (spec.atlas && !spec.plain && !nmb.atlasLook) w = 0;
      if (spec.generated && nmb.atlasLook) w = 0;
      if (!NMB_QUIET_ACTS.includes(act)) w *= { off: 0, calm: Number(!!nmb.visit), fewer: nmb.visit ? 1 : 0.33, normal: 1 }[actions] ?? 0;
      w *= drive[act] ?? 1;
      w *= nmb.cat.weigh(act, now, hour);
      if (NMB_LOUD_ACTS.includes(act)) w *= loud;
      if (w > 0) {
        pool.push([act, w]);
        total += w;
      }
    }
    //: **Never one of the last five** while anything else suits the moment
    //: (the owner: "more varied"): a weighted pick alone repeated a heavy act
    //: two or three times a minute. Only when every suitable act is recent
    //: does the plain pick stand.
    const recent = nmb.recentActs || [];
    const fresh = pool.filter(([act]) => !recent.includes(act));
    if (fresh.length && fresh.length < pool.length) {
      pool.length = 0;
      pool.push(...fresh);
      total = fresh.reduce((sum, [, w]) => sum + w, 0);
    }
    let roll = Math.random() * total;
    for (const [act, w] of pool) {
      roll -= w;
      if (roll <= 0) return act;
    }
    return pool.length ? pool[pool.length - 1][0] : "blink";
  }

  //: The one timer: every few seconds, one decision, and a check that its
  //: perch is still clear.
  //: Resting (`nameMarkBuddyAtRest`; Still, always): no act and nothing read. It still nods off, and `nmbTick` looks once a minute.
  function nameMarkBuddyRests(buddy) {
    if (!K.nameMarkBuddyAtRest() && (nmb.visit || nameMarkBuddyActions() !== "off")) return false;
    if (buddy.classList.contains("nmb-sleep")) return true;
    if (Date.now() - nmb.lastInput > NMB_SLEEP_MS) return false;
    //: Not `nameMarkBuddySchedule`, which measures what it stands on.
    nmb.timer = setTimeout(nameMarkBuddyTick, 60000);
    return true;
  }
  //: Now and then, about one tick in twenty, it says something from your notes; Calm and Still, only when something happens.
  function nameMarkBuddyRemarks() {
    return Math.random() < 0.05 && !["calm", "off"].includes(nameMarkBuddyActions()) && !nameMarkBuddyActOff("remark") && nameMarkBuddyReact("remark");
  }
  //: True when it has set off for a ledge instead; else it drifts off over seconds, not snapping shut.
  function nameMarkBuddyDropOff(buddy) {
    if (buddy.classList.contains("nmb-sleep")) return false;
    if (nameMarkBuddyToBed(buddy)) return true;
    K.nameMarkBuddyEase(buddy, 3200);
    return false;
  }

  function nameMarkBuddySmallLife(buddy) {
    if (nmb.micro) nmb.micro.wake();
    else if (!nameMarkBuddyHasAtlas(buddy)) ensureModule("companionMicro").then((ok) => ok && nmb.micro?.wake());
  }
  function nameMarkBuddyTick(clean = false) {
    nmb.timer = 0;
    //: **On a page a frame has drawn** (INBOX 1667: `avatars.js TimerHandler:setTimeout 336ms (forced
    //: layout 193ms)`; 163ms with 134 forced at 4x in the probe): the tick reads boxes, and a timer lands
    //: between the page's writes and its frame. One look is waiting at most.
    if (clean !== true) {
      if (!nmb.tickWait) {
        nmb.tickWait = true;
        nmb.afterClean(() => {
          nmb.tickWait = false;
          nameMarkBuddyTick(true);
        });
      }
      return;
    }
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || document.hidden) return;
    //: Fades only (reduced motion): no acts, but a cat hidden with its page still comes over by its mind, in a 400ms crossfade (INBOX 1673).
    if (nameMarkBuddyStill()) {
      if (nmb.fadeComes()) {
        nameMarkBuddyMind(buddy);
        nameMarkBuddySchedule();
      }
      return;
    }
    //: Away with the tab it lives on: nothing to act out, nobody to see it.
    //: Its room is hidden, or it is out for a while: no acts, but its own mind may bring it over (INBOX 1673).
    if (nmb.away) {
      if (nmb.absent) nameMarkBuddyMind(buddy);
      nameMarkBuddySchedule();
      return;
    }
    const locked = document.getElementById("lock-overlay") && !document.getElementById("lock-overlay").classList.contains("hidden");
    if (locked || nameMarkBuddyBehindCover() || nameMarkBuddyMenuOpen() || buddy.classList.contains("nm-buddy-dragging") || buddy.classList.contains("nmb-walking") || buddy.classList.contains("nmb-think")) {
      nameMarkBuddySchedule();
      return;
    }
    if (nameMarkBuddyRests(buddy)) return;
    //: Its look for controls under it a frame on, when the layout is clean.
    queueNameMarkBuddyCheck();
    const state = nameMarkBuddyState(buddy);
    if (state === "moving" || state === "reacting") {
      nameMarkBuddySchedule();
      return;
    }
    const idle = Date.now() - nmb.lastInput;
    K.nameMarkBuddyContext(buddy);
    nmb.onBoard = nameMarkBuddyOnBoard();
    const awake = Date.now() < (nmb.awakeUntil || 0);
    if (idle > NMB_SLEEP_MS && !awake) {
      //: An act under way ends as it drops off (the owner, 2026-10-11, the
      //: large view: a wave played on under the Zs, a pose stuck half way).
      if (nmb.act && !NMB_RESTING_ACTS.has(nmb.act)) nameMarkBuddyAct("");
      //: Not in mid-air: to a ledge first, asleep on a later tick.
      if (nameMarkBuddyDropOff(buddy)) {
        nameMarkBuddySchedule();
        return;
      }
      buddy.classList.remove("nmb-drowsy");
      if (!buddy.classList.contains("nmb-sleep") && nmb.act !== "lie" && !nameMarkBuddyActOff("lie") && nameMarkBuddyLieRoom()) nameMarkBuddyAct("lie", 20 * 60 * 1000);
      buddy.classList.add("nmb-sleep");
      if (nmb.act !== "lie") nameMarkBuddyCurlUp(buddy);
      nameMarkBuddyHold("sleepy");
      nameMarkBuddyRelease();
      return;
    }
    buddy.classList.toggle("nmb-drowsy", idle > NMB_DROWSY_MS && !awake);
    //: Its own mind: over to you, a stroll when bored, out for a while (`NMB_MIND.move`).
    if ((nmb.home && K.nameMarkBuddyWander(Date.now())) || nameMarkBuddyMind(buddy)) {
      nameMarkBuddySchedule();
      return;
    }
    if (!buddy.classList.contains("nmb-think")) nameMarkBuddyHold(idle > NMB_DROWSY_MS ? "sleepy" : "");
    const hour = new Date().getHours();
    const night = hour >= 22 || hour < 6;
    //: The mood moves every tick, a yawn's included: it used to be worked out
    //: after the yawn's early return, so a tick that yawned skipped it and a
    //: night of yawns kept the day's energy (review, round 6).
    //: By the part of the day (INBOX 1581, `atlasDriftState.phase`): fullest in the morning, winding down from the afternoon.
    const energyTarget = { morning: 0.85, afternoon: 0.72, evening: 0.55, night: 0.3 }[atlasDriftState.phase(hour)] - Math.min(0.3, idle / (20 * 60 * 1000));
    const drift = (value, toward) => value + (toward - value) * 0.1;
    nmb.mood.energy = drift(nmb.mood.energy, energyTarget);
    nmb.mood.curiosity = drift(nmb.mood.curiosity, 0.6);
    nmb.mood.sociability = drift(nmb.mood.sociability, 0.7);
    //: At night it yawns now and then, whatever you are doing (once in half
    //: an hour at most, `NMB_REACTIONS.yawn`). The yawn is this tick's act and
    //: its face, so it takes the place of the drift and the pick, not the mood.
    if (night && nameMarkBuddyReact("yawn")) return;
    if (nameMarkBuddyRemarks()) return;
    if (Math.random() < 0.35) nameMarkBuddyDrift();
    //: **Its arms do not hang the whole time it stays** (the owner,
    //: 2026-10-10: "atlas's arm movements on both versions ... are basically
    //: permanently in a downward arc except for when hanging"). Atlas's
    //: three ways to hold its arms per mood (`data-atlas-variant`) changed
    //: only with a new perch, so a settled Atlas held one for as long as it
    //: stayed. Now and then a tick takes another, and the rig eases the arms
    //: there with its springs.
    else if (!nmb.act && nameMarkBuddyHasAtlas(buddy) && !/^(lie|curl)/.test(buddy.dataset.pose || "") && Math.random() < 0.45) {
      buddy.dataset.atlasVariant = String(nameMarkBuddyPickVariant(3, Number(buddy.dataset.atlasVariant ?? -1)));
    }
    //: Its mind is fetched at the first tick; once here it may lead into a big act on a beat (`NMB_MIND.lead`).
    if (!nmb.mind) ensureModule("companionMenu");
    //: A generated one's small moves between acts, and its trick (avatars-micro.js); Atlas has its own clock.
    nameMarkBuddySmallLife(buddy);
    const act = nameMarkBuddyDecide();
    if (!nmb.mind?.lead(buddy, act)) nameMarkBuddyAct(act);
  }

  //: **Its face changes with what is happening** (INBOX 426 x, the owner:
  //: "one expression only ... wants more behaviour and slight expression
  //: changes"). A face drawn from a name has one mood; the companion's own
  //: face now passes through others and comes back: glad when you say hello
  //: (laughing on the third poke), put out when poked too often, excited at a
  //: saved note or an answer, surprised by a bell or an error, intent while
  //: an answer is being written, heavy-lidded when you have been away, and
  //: now and then, at rest, a neighbouring look for a few seconds (a happy
  //: face going calm and back). Each is a face picture swapped in whole (the
  //: pictures are cached, `nameMarkCompose`), never an animation, so it costs
  //: nothing between changes. Atlas has its own moods (atlas.js) and only
  //: gets the drift, and only when it is calm. `nmb.exprHold` is the one it
  //: comes back to (sleepy while you are away, intent while it thinks).
  //: A drift is never sourer than the face it leaves (INBOX 1402, "a bored or
  //: grumpy gangster"): a friendly face wanders only among friendly ones (a
  //: calm one went sly a third of the time, arms folded with it), and a sour
  //: one only toward kinder; a scowl is for an event.
  const NMB_EXPR_NEAR = {
    happy: ["calm", "love", "cute"], calm: ["happy", "cute"], excited: ["happy", "starstruck"],
    sad: ["calm", "nervous"], angry: ["unimpressed", "serious"], serious: ["calm", "happy"],
    sly: ["calm", "cool"], cool: ["sly", "calm"], nervous: ["calm", "confused"], sleepy: ["calm"],
    love: ["happy", "cute"], laughing: ["happy", "excited"], unimpressed: ["serious", "sly"],
    confused: ["calm", "nervous"], cute: ["happy", "uwu"], uwu: ["cute", "happy"], starstruck: ["excited", "happy"],
    "": ["happy", "calm", "cute"],
  };
  const NMB_ATLAS_NEAR = ["curious", "happy", "proud", "shy"];
  //: The face it now wears; a running doing's props go onto the new figure with it.
  function nameMarkBuddyWears(buddy, face, old, next) {
    buddy.dataset.expr = face;
    nmb.doings?.dress(buddy);
    if (old) nameMarkBuddyGoesOn(old, next);
  }
  //: **A new face does not start the move over** (L-general-8500): the figure is drawn again for each face, so a wave, a
  //: beat or a step the sheet was playing began again from its first frame whenever the face changed under it (an arm
  //: 20px in one frame). Each of the new figure's moves takes up the time and the rate of the same one on the old.
  function nameMarkBuddyGoesOn(old, next) {
    const moves = (figure) => {
      const nth = {};
      return figure.getAnimations({ subtree: true }).filter((anim) => anim.animationName).map((anim) => {
        const key = `${anim.animationName} ${anim.effect.pseudoElement || ""}`;
        nth[key] = (nth[key] || 0) + 1;
        return [`${key} ${nth[key]}`, anim];
      });
    };
    if (typeof old.getAnimations !== "function") return;
    const was = new Map(moves(old));
    if (!was.size) return;
    for (const [key, anim] of moves(next)) {
      const from = was.get(key);
      if (!from) continue;
      anim.playbackRate = from.playbackRate;
      anim.currentTime = from.currentTime;
    }
  }

  function nameMarkBuddyExpress(expr, ms = 0, { drift = false } = {}) {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || nameMarkBuddyStill()) return;
    const seed = buddy.dataset.seed || "";
    if (isAtlasSeed(seed)) {
      //: The faces Atlas has no name for take the nearest it has: a pout, a grumble or a shake is miffed, a nervous one worried.
      const face = { unimpressed: "miffed", angry: "miffed", nervous: "worried", sly: "smirk", excited: "delighted" }[expr] || expr;
      //: Any face it has a mood for, not only a drift or a renamed one (L-ui-modernisation-101: a pet's happy never showed);
      //: a face it has none for is passed over, since `setAtlasMood` would read it as calm.
      const named = typeof ATLAS_MOODS !== "undefined" && ATLAS_MOODS[face];
      if (named && (ms || drift) && typeof setAtlasMood === "function" && typeof atlasMoodNow !== "undefined" && atlasMoodNow === "calm") setAtlasMood(face, ms, { quiet: true });
      return;
    }
    if (characterRendererFor(seed)) return;
    clearTimeout(nmb.exprTimer);
    const want = NAME_MARK_FACES[expr] ? expr : "";
    //: **Back down gradually** (the owner: it "will change expressions for a
    //: sec then instantly go back ... it needs to be more natural and
    //: gradual"): a big face comes down through a smaller one for a while
    //: before its own, and every change is a crossfade.
    const softer = NMB_EXPR_SOFTEN[want];
    nmb.exprTimer = ms
      ? setTimeout(() => (softer && softer !== (nmb.exprHold || "") ? nameMarkBuddyExpress(softer, 2400) : nameMarkBuddyExpress(nmb.exprHold || "")), ms)
      : 0;
    if ((nmb.expr || "") === want) return;
    const char = buddy.querySelector(".nm-buddy-char");
    const old = char?.querySelector(".nm-figure:not(.nmb-fig-leaving)");
    if (!char) return;
    nmb.expr = want;
    const next = nameCharacterFigure(seed, want);
    //: An emote with a face that has one (a lingering one, not a drift).
    const emote = ms && !drift ? NMB_EXPR_EMOTE[want] : "";
    if (emote) nameMarkBuddyEmote(emote);
    if (ms && !drift && ["happy", "excited", "laughing"].includes(want)) nameMarkBuddyJoy(buddy);
    if (old && typeof next.animate === "function" && !nameMarkBuddyNoTravel()) {
      //: The new face over the old, faded in; the old goes when it is covered.
      old.classList.add("nmb-fig-leaving");
      old.after(next);
      next.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 280, easing: NMB_CURVE.inOut }).finished.then(() => old.remove(), () => old.remove());
    } else if (old) old.replaceWith(next);
    else char.prepend(next);
    nameMarkBuddyWears(buddy, want, old, next);
    //: The mood its arms take (the CSS's `data-feel`): this face, or its own.
    buddy.dataset.feel = want || nmb.reading?.mood || "";
    nmbTempo.seen = 0;
    nmb.tempoWake();
  }
  //: Its faces drawn ahead, one per idle moment: a face drawn the first time
  //: is a 57ms task (drawn, cut up, turned into pictures), which would be a
  //: stall at the very moment it reacts; drawn in idle time, a swap is a
  //: cached picture (0.3ms).
  //: **Glad, a different way each time**: a bounce, a sway or a little
  //: spin, never the one it did last, a beat after the face changes (60 to
  //: 220ms, so it reads as a reaction) and a touch bigger or smaller.
  function nameMarkBuddyJoy(buddy) {
    const char = buddy.querySelector(".nm-buddy-char");
    if (!char || typeof char.animate !== "function" || nameMarkBuddyNoTravel() || nmb.act || buddy.classList.contains("nmb-walking")) return;
    if (!nameMarkBuddyCalmAllows(Date.now(), nmb.loudAt || 0, nmb.loudGap || NMB_LOUD_GAP_MS, nmb.keyAt || 0, nameMarkBuddyScrollAgo())) return;
    K.nameMarkBuddyLoud();
    const v = nameMarkBuddyPickVariant(3, nmb.variant?.joy ?? -1);
    nmb.variant = { ...(nmb.variant || {}), joy: v };
    const amp = 0.8 + Math.random() * 0.4;
    const delay = 60 + Math.random() * 160;
    const frames = [
      [{ translate: "0 0" }, { translate: `0 ${-8 * amp}px`, offset: 0.25 }, { translate: "0 0", offset: 0.5 }, { translate: `0 ${-5 * amp}px`, offset: 0.72 }, { translate: "0 0" }],
      [{ rotate: "0deg" }, { rotate: `${6 * amp}deg`, offset: 0.3 }, { rotate: `${-6 * amp}deg`, offset: 0.7 }, { rotate: "0deg" }],
      [{ transform: "rotateY(0deg)" }, { transform: "rotateY(180deg) translateY(-6px)", offset: 0.5 }, { transform: "rotateY(360deg)" }],
    ][v];
    char.animate(frames, { duration: Math.round((v === 2 ? 700 : 900) * (0.87 + Math.random() * 0.28)), delay, easing: NMB_CURVE.inOut });
  }

  //: The smaller face a big one eases down through, and the emote each
  //: lingering face brings.
  const NMB_EXPR_SOFTEN = { laughing: "happy", excited: "happy", starstruck: "happy", surprised: "calm", angry: "unimpressed" };
  const NMB_EXPR_EMOTE = { confused: "q", happy: "spark", excited: "spark", laughing: "spark", love: "heart", starstruck: "spark",
    nervous: "sweat", surprised: "bang", angry: "puff", sad: "tear", dizzy: "swirl" };
  const NMB_EXPR_EVENTS = ["happy", "laughing", "excited", "surprised", "serious", "sleepy", "unimpressed", "love", "dizzy"];
  function nameMarkBuddyPrewarm(seed) {
    if (!seed || isAtlasSeed(seed) || characterRendererFor(seed)) return;
    const near = NMB_EXPR_NEAR[nameMood(seed).mood || ""] || NMB_EXPR_NEAR[""];
    //: A face is two short tasks, drawn and then cut up (L-general-6460): as one, eleven in a row blocked 130 ms each at 4x CPU.
    const queue = [...new Set([...NMB_EXPR_EVENTS, ...near])].flatMap((expr) => [[expr, "draw"], [expr, "cut"]]);
    const idle = typeof requestIdleCallback === "function" ? (fn) => requestIdleCallback(fn, { timeout: 4000 }) : (fn) => setTimeout(fn, 200);
    const next = () => {
      if (!queue.length || document.getElementById("nm-buddy")?.dataset.seed !== seed) return;
      nameCharacterFigure(seed, ...queue.shift());
      idle(next);
    };
    idle(next);
  }

  function nameMarkBuddyHold(expr) {
    if ((nmb.exprHold || "") === expr) return;
    nmb.exprHold = expr;
    if (!nmb.exprTimer) nameMarkBuddyExpress(expr);
  }
  function nameMarkBuddyDrift() {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || nmb.exprTimer || nmb.exprHold) return;
    const seed = buddy.dataset.seed || "";
    const ms = 5000 + Math.random() * 5000;
    if (isAtlasSeed(seed)) {
      nameMarkBuddyExpress(NMB_ATLAS_NEAR[Math.floor(Math.random() * NMB_ATLAS_NEAR.length)], ms, { drift: true });
      return;
    }
    const near = NMB_EXPR_NEAR[nmb.reading?.mood || ""] || NMB_EXPR_NEAR[""];
    nameMarkBuddyExpress(near[Math.floor(Math.random() * near.length)], ms);
  }

  //: **What it notices in the app** (round 5: "more contextual reactions that
  //: tie into real app events", "subtle and never intrusive"). Each is a real
  //: event, each has its own cooldown and none comes within 6s of another, and
  //: none runs under reduced motion, Avatar animation Off, a hidden page, while
  //: it is carried, asleep or its menu is open:
  //:   read     a long note opened (Show more, or the phone's note page): it
  //:            puts its reading glasses on and follows along for a while;
  //:   graph    the graph laid out again: it peeks over at it;
  //:   streak   the capture streak grew (the dashboard's count): one cheer;
  //:   yawn     at night, now and then: a yawn;
  //:   private  a private note opened: it covers its eyes;
  //:   toast    something new said in a toast: it looks towards it.
  //: Called from the page's own events (`nameMarkBuddyNoticeApp` below) and
  //: from one line in dashboard.js (`nameMarkBuddyStreak`).
  const NMB_REACTIONS = {
    read: { cool: 3 * 60 * 1000, ms: 7000 },
    graph: { cool: 60 * 1000, ms: 2600 },
    streak: { cool: 20 * 60 * 60 * 1000, ms: 1300 },
    //: The note count crossed a round number (Brief 88, N10): a cheer and the number said once (`nameMarkBuddyStreak`).
    milestone: { cool: 60 * 60 * 1000, ms: 2400 },
    yawn: { cool: 30 * 60 * 1000, ms: 2200 },
    private: { cool: 45 * 1000, ms: 2400 },
    toast: { cool: 8000, ms: 2000 },
    //: Something from the notebook, in words (companion-remark.js), a few times a day at most.
    remark: { cool: 3 * 60 * 60 * 1000, ms: 0 },
    //: **Little habits and reactions** (INBOX 1581, the owner: "more behaviour
    //: and npc improvements"), played by `NMB_MIND.saw` (companion-menu.js):
    //:   nothing  a search found nothing: a head tilt, a puzzled look;
    //:   found    a search found something within 30 s of a miss: a nod;
    //:   whoosh   the pointer passed fast and close: a double take;
    //:   carried  put down after a carry of 2.5 s or more: it shakes itself off;
    //:   binned   a note moved to the bin: a small wince.
    //: Each waits for the keys to rest (1.5 s, four tries, then it is dropped),
    //: never plays over an act, never under `data-motion="reduced"`, and is off
    //: with "Little habits and reactions" in What it does.
    nothing: { cool: 45000, habit: true },
    found: { cool: 45000, habit: true },
    whoosh: { cool: 30000, habit: true },
    carried: { cool: 20000, habit: true, over: ["look"] },
    binned: { cool: 30000, habit: true },
    //: Pressed while it falls (I21, `int.catch_midair`): a clutch, wide eyes, then relief, on the landing that follows.
    caught: { cool: 20000, habit: true, over: ["land", "look"] },
    //: **What the desk companion notices on the desk, the browser's version** (INBOX 1710, the owner: "they need to be just as
    //: good as each other"; the same five rows as the desk's `REACTIONS`, with the same cooldowns): the hour struck while
    //: the page is open (a nod), the page back after ten minutes away (a wave), the battery low and not charging (a shiver of
    //: worry; `navigator.getBattery`, where the browser has it), the window made much larger or smaller, or fullscreen
    //: entered and left (`nameMarkBuddySenses`). The desk's window opened, closed and dragged have no page to happen to.
    hour_chime: { cool: 50 * 60 * 1000, ms: 1200, world: true, play: ["nod", "happy", 1500] },
    idle_return: { cool: 60 * 1000, ms: 1800, world: true, play: ["wave", "happy", 2000] },
    battery_low: { cool: 10 * 60 * 1000, ms: 1400, world: true, play: ["wiggle", "serious", 2200] },
    window_maximised: { cool: 10000, ms: 1200, world: true, play: ["glance", "surprised", 1200] },
    window_restored: { cool: 10000, ms: 1200, world: true, play: ["nod", "happy", 1200] },
    sent: { cool: 4000, ms: 1200, world: true, play: ["nod", "curious", 1200] },
    //: **What you did in the app** (L-general-8500; `NMB_DEEDS`, avatars-work.js, hears them; the desk's rows are
    //: `companion_events.DEEDS`): each its own act, face and sign by the head, so a tick is not a backup is not a link.
    reminder_done: { cool: 20000, ms: 2600, world: true, play: ["cheer", "happy", 2600, "tick"] },
    notes_linked: { cool: 60000, ms: 2400, world: true, play: ["nod", "love", 2600, "heart"] },
    backup_made: { cool: 60000, ms: 2400, world: true, play: ["carry", "cool", 2400, "tick"] },
    brought_back: { cool: 30000, ms: 2600, world: true, play: ["wave", "excited", 2400, "heart"] },
    board_made: { cool: 60000, ms: 2600, world: true, play: ["look", "starstruck", 2600, "bulb"] },
    document_made: { cool: 60000, ms: 1600, world: true, play: ["stretch", "happy", 2200, "bulb"] },
    //: A chat answer it thought about for a good while (`NMB_LONG_WORK_MS`): a stretch and a breath, not the quick nod.
    long_answer: { cool: 60000, ms: 1600, world: true, play: ["stretch", "happy", 2600, "spark"] },
  };
  const NMB_REACT_GAP = 6000;
  //: **A reaction budget per minute** (Brief 34 second part, INBOX 752): at most four reactions in any sixty seconds, on
  //: top of each row's own cool-down and the six-second gap, so a burst of different events (a toast, a note opened, a
  //: window resize, a chime) is a few reactions, not a run of them. The log is timestamps only, pruned on each ask.
  const NMB_REACT_BUDGET = 4;
  const NMB_REACT_WINDOW_MS = 60000;
  //: A reaction's row: [act, face, face ms, the sign by its head when it is not the face's own].
  function nmbPlay([act, face, ms, sign]) {
    nameMarkBuddyExpress(face, ms);
    if (sign) nameMarkBuddyEmote(sign);
    nameMarkBuddyAct(act);
  }

  function nameMarkBuddyReact(kind, target = null) {
    const buddy = document.getElementById("nm-buddy");
    const spec = NMB_REACTIONS[kind];
    if (!buddy || !spec || nameMarkBuddyStill() || document.hidden || nameMarkBuddyMenuOpen()) return false;
    if (buddy.classList.contains("nm-buddy-dragging") || buddy.classList.contains("nmb-sleep")) return false;
    if (spec.world && (document.documentElement.dataset.motion === "reduced" || nameMarkBuddyActOff("habits"))) return false;
    const now = Date.now();
    nmb.reactCool = nmb.reactCool || {};
    if ((nmb.reactCool[kind] || 0) > now || now - (nmb.reactAt || 0) < NMB_REACT_GAP) return false;
    if (spec.habit) {
      if (document.documentElement.dataset.motion === "reduced" || nameMarkBuddyActOff("habits") || (nmb.act && !spec.over?.includes(nmb.act))) return false;
      //: The mind comes at the first tick; one sooner than that fetches it and plays once it is in.
      if (!nmb.mind) {
        if (!target?.retry) ensureModule("companionMenu").then((ok) => ok && nmb.mind && nameMarkBuddyReact(kind, { retry: true }));
        return false;
      }
      if (target?.retry) target = null;
      if (kind === "found" && !(now - (nmb.missAt || 0) < 30000)) return false;
      const wait = (nmb.habitWait ||= {});
      const typed = now - (nmb.keyAt || 0);
      if (typed < 1500) {
        wait[kind] = (wait[kind] || 0) + 1;
        if (wait[kind] <= 4) setTimeout(() => nameMarkBuddyReact(kind, target), 1600 - typed);
        else wait[kind] = 0;
        return false;
      }
      wait[kind] = 0;
    }
    nmb.reactLog = (nmb.reactLog || []).filter((at) => now - at < NMB_REACT_WINDOW_MS);
    if (nmb.reactLog.length >= NMB_REACT_BUDGET) return false;
    nmb.reactLog.push(now);
    nmb.reactCool[kind] = now + spec.cool;
    nmb.reactAt = now;
    nmb.reacted = kind;
    const look = () => {
      const box = target?.isConnected ? target.getBoundingClientRect() : null;
      if (box && box.width) nameMarkBuddyAim([box.left + box.width / 2, box.top + Math.min(box.height / 2, 120)]);
    };
    if (kind === "toast") {
      look();
      clearTimeout(nmb.releaseTimer);
      nmb.releaseTimer = setTimeout(nameMarkBuddyRelease, spec.ms);
    } else if (kind === "read") {
      look();
      buddy.classList.add("nmb-reading");
      nameMarkBuddyExpress("serious", spec.ms);
      clearTimeout(nmb.readTimer);
      nmb.readTimer = setTimeout(() => {
        buddy.classList.remove("nmb-reading");
        nameMarkBuddyRelease();
      }, spec.ms);
    } else if (kind === "graph") {
      look();
      const side = target?.isConnected && target.getBoundingClientRect().left + target.getBoundingClientRect().width / 2 < nmb.x + NMB_W / 2 ? "l" : "r";
      buddy.dataset.turn = side;
      nameMarkBuddyExpress("surprised", 900);
      nameMarkBuddyAct(NAME_MARK_BUDDY_ACTS.peek.poses.includes(nmb.pose) && nmb.edgeType === "top" ? "look" : "glance", spec.ms);
    } else if (kind === "streak" || kind === "milestone") {
      nameMarkBuddyExpress("excited", 2400);
      nameMarkBuddyAct("cheer");
      if (kind === "milestone" && target?.say) nameMarkSay(buddy, target.say, 3200);
    } else if (kind === "yawn") {
      nameMarkBuddyExpress("sleepy", spec.ms);
      nameMarkBuddyAct("yawn");
    } else if (kind === "private") {
      nameMarkBuddyAct("hide", spec.ms);
    } else if (kind === "remark") {
      nameMarkBuddyRemark();
    } else if (spec.world) {
      nmbPlay(spec.play);
    } else if (spec.habit) {
      nmb.mind.saw(kind, buddy, now);
    }
    return true;
  }

  //: The capture streak, from the dashboard each time it counts: a cheer the first time it is seen longer than before
  //: (kept on this computer), never for the count the page merely loads with. A streak is kept only once its cheer has
  //: played, and one render plays one cheer: the milestone first, the streak on the next render.
  function nameMarkBuddyStreak(days, total) {
    if (nameMarkBuddyStreak.milestone(total) || !(days >= 2)) return;
    let seen = 0;
    try {
      seen = Number(prefs.get("nm-buddy-streak", null)) || 0;
      if (seen && days > seen && !nameMarkBuddyReact("streak")) return;
      prefs.set("nm-buddy-streak", String(days));
    } catch (e) {
      return;
    }
  }
  //: **A round number of notes** (Brief 88, N10): 10, 25, 50, 100, 250, 500, then every thousand. The highest one already
  //: seen is kept on this computer, only once its cheer has played (a refused one is tried at the next render); the count
  //: the page merely loads with is only recorded (a notebook under ten stores "0"), so the cheer is for the note that crossed it.
  const NMB_MILESTONES = [10, 25, 50, 100, 250, 500];
  nameMarkBuddyStreak.milestone = function nameMarkBuddyMilestone(total) {
    if (!(total >= 0)) return 0;
    const reached = total >= 1000 ? Math.floor(total / 1000) * 1000 : Math.max(0, ...NMB_MILESTONES.filter((m) => m <= total));
    try {
      const kept = prefs.get("nm-buddy-milestone", null);
      if (kept === null) {
        prefs.set("nm-buddy-milestone", String(reached));
        return 0;
      }
      if (reached <= (Number(kept) || 0) || !nameMarkBuddyReact("milestone", { say: `${reached} notes. That is a lot of thinking.` })) return 0;
      prefs.set("nm-buddy-milestone", String(reached));
    } catch (e) {
      return 0;
    }
    return reached;
  };

  //: The page's own events, watched here rather than hooked into each
  //: surface: a note opened (by its Show more, its row in the rows view, or
  //: the phone's note page), the graph's layout changed.
  function nameMarkBuddyNoteOpened(id) {
    const entry = typeof allEntries !== "undefined" ? allEntries.find((e) => String(e.id) === String(id)) : null;
    if (!entry) return;
    const row = document.querySelector(`.note-page-list li[data-id="${CSS.escape(String(id))}"]`)
      || (typeof noteRowFor === "function" ? noteRowFor(id) : null) || document.querySelector(`li[data-id="${CSS.escape(String(id))}"]`);
    if (entry.is_private) nameMarkBuddyReact("private", row);
    //: A list row holds the first 300 characters (`content_truncated`), so its length says nothing: the server's word count does (about six characters a word).
    else if ((entry.content_truncated ? (entry.word_count || 0) * 6 : String(entry.content || "").length) > 1200) nameMarkBuddyReact("read", row);
  }
  function nameMarkBuddyNoteOpen(id) {
    const inSet = (set) => set && (set.has(id) || set.has(Number(id)) || set.has(String(id)));
    return (typeof expandedNotes !== "undefined" && inSet(expandedNotes)) || (typeof expandedRows !== "undefined" && inSet(expandedRows))
      || (typeof notePageOpenId !== "undefined" && String(notePageOpenId) === String(id));
  }
  document.addEventListener("click", (event) => {
    if (!document.getElementById("nm-buddy")) return;
    const li = event.target.closest?.("li[data-id]");
    if (!li || event.target.closest("#nm-buddy")) return;
    const id = li.dataset.id;
    const was = nameMarkBuddyNoteOpen(id);
    //: After the page's own handler has opened it (or not).
    setTimeout(() => {
      if (!was && nameMarkBuddyNoteOpen(id)) nameMarkBuddyNoteOpened(id);
    }, 0);
  }, true);
  document.addEventListener("change", (event) => {
    if (event.target?.closest?.("#graph-layout")) {
      setTimeout(() => nameMarkBuddyReact("graph", document.querySelector("#tab-graph svg, #tab-graph canvas")), 400);
    }
  });

  //: The world beyond the page (`NMB_REACTIONS.hour_chime` and its four): one set of listeners, none while the companion is off
  //: (`nameMarkBuddyReact` refuses then). The hour is a timer to the next one; the battery is read once and on its events.
  function nameMarkBuddySenses() {
    if (nmb.sensesOn) return;
    nmb.sensesOn = true;
    const hour = () => {
      const now = new Date();
      const wait = 3600000 - (now.getMinutes() * 60 + now.getSeconds()) * 1000 - now.getMilliseconds() + 500;
      setTimeout(() => {
        nameMarkBuddyReact("hour_chime");
        hour();
      }, wait);
    };
    hour();
    //: Away is a hidden page or a window that lost focus; coming back after ten minutes is a welcome.
    let away = 0;
    const left = () => (away ||= Date.now());
    const back = () => {
      if (away && Date.now() - away >= 600000) nameMarkBuddyReact("idle_return");
      away = 0;
    };
    document.addEventListener("visibilitychange", () => (document.hidden ? left() : back()));
    window.addEventListener("blur", left);
    window.addEventListener("focus", back);
    let area = window.innerWidth * window.innerHeight;
    let timer = 0;
    onViewportResize({ // the one resize phase (prefs.js): the size is read there, the debounce is its own
      read: () => window.innerWidth * window.innerHeight,
      write: (now) => {
        clearTimeout(timer);
        //: The act starts on a page just laid out (L-general-439: the hand-over's first read settled the resized
        //: page in the timer, 97.8ms forced at 4x).
        timer = setTimeout(() => nmb.afterClean(() => {
          if (now > area * 1.3) nameMarkBuddyReact("window_maximised");
          else if (now < area / 1.3) nameMarkBuddyReact("window_restored");
          area = now;
        }), 300);
      },
    });
    document.addEventListener("fullscreenchange", () => nameMarkBuddyReact(document.fullscreenElement ? "window_maximised" : "window_restored"));
    if (typeof navigator.getBattery === "function") {
      navigator.getBattery().then((bat) => {
        const check = () => bat.level <= 0.2 && !bat.charging && nameMarkBuddyReact("battery_low");
        bat.addEventListener("levelchange", check);
        bat.addEventListener("chargingchange", check);
        setTimeout(check, 20000);
      }).catch(() => {});
    }
  }
  nameMarkBuddySenses();

  //: The app's own events, for the companion to react to: `think` while a
  //: chat turn runs, `cheer` when a note is saved or an answer lands,
  //: `startle` when one fails.
  function nameMarkBuddyCue(cue, from = "") {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy) return;
    buddy.classList.toggle("nmb-think", cue === "think");
    nameMarkBuddyHold(cue === "think" ? "serious" : buddy.classList.contains("nmb-drowsy") ? "sleepy" : "");
    //: A long answer: after a few seconds of thinking it puts on its reading
    //: glasses and follows along until the answer lands.
    clearTimeout(nmb.readTimer);
    if (cue === "think" && K.NMB_PROPS_DRAWN) {
      nmb.readTimer = setTimeout(() => {
        buddy.classList.add("nmb-reading");
        if (K.nameMarkBuddyChatErrand()) nmb.readingErrand = true;
      }, 4000);
    } else {
      buddy.classList.remove("nmb-reading");
      if (nmb.readingErrand) {
        nmb.readingErrand = false;
        clearTimeout(nmb.errandTimer);
        nmb.errandTimer = setTimeout(() => placeNameMarkBuddy(undefined, false, [nmb.x, nmb.y]), 4000);
      }
    }
    if (cue === "cheer" || cue === "carry") nmb.lastCheer = Date.now();
    if ((cue === "bell" || cue === "lantern") && !K.NMB_PROPS_DRAWN) return;
    if (cue === "think" || cue === "rest" || nameMarkBuddyStill() || document.hidden) return;
    //: **A start only for a real error, and rarely** (the owner: "atlas
    //: startles a lot and it's kinda distracting ... because I navigate
    //: through the notebook so fast"): only an error toast may startle it,
    //: and at most once in two minutes; Atlas's own surprised face does not.
    if (cue === "startle" && (from !== "error" || Date.now() - nmb.startledAt < 120000)) return;
    //: **Reactions wait a moment** and the latest wins: an event is acted on
    //: 1.5s after it, unless another has come since, so a burst of them
    //: (moving fast through the notebook) is one reaction or none.
    clearTimeout(nmb.cueTimer);
    nmb.cueTimer = setTimeout(() => {
      nmb.cueTimer = 0;
      if (!buddy.isConnected || nameMarkBuddyStill() || document.hidden || buddy.classList.contains("nm-buddy-dragging")) return;
      //: **Asleep, the app's news keeps** (the owner: "make sure that random
      //: sudden movements dont happen too frequently or randomly"): a saved
      //: note or an answer used to pull it upright mid-sleep. Only a
      //: reminder's bell wakes it, and gently.
      if (nameMarkBuddyAsleep(buddy)) {
        if (cue === "bell") nameMarkBuddyWake(true);
        return;
      }
      if (cue === "startle") nmb.startledAt = Date.now();
      buddy.classList.remove("nmb-drowsy");
      const face = { cheer: ["excited", 2400], carry: ["happy", 2400], startle: ["surprised", 1600], bell: ["surprised", 1200], wave: ["happy", 2000], nod: ["happy", 2000], shrug: ["confused", 2400] }[cue];
      if (face) nameMarkBuddyExpress(face[0], face[1]);
      if (cue === "bell" && K.nameMarkBuddyBellErrand()) return;
      const calm = cue === "bell" || nameMarkBuddyCalmAllows(Date.now(), nmb.loudAt || 0, nmb.loudGap || NMB_LOUD_GAP_MS, nmb.keyAt || 0, nameMarkBuddyScrollAgo());
      if (NAME_MARK_BUDDY_ACTS[cue] && (calm || !NMB_LOUD_ACTS.includes(cue))) nameMarkBuddyAct(cue);
    }, 1500);
  }
  Object.assign(K, { NMB_EXPR_EVENTS, nameMarkBuddyCue, nameMarkBuddyDrift, nameMarkBuddyExpress, nameMarkBuddyHold, nameMarkBuddyPrewarm, nameMarkBuddyReact, nameMarkBuddyTick });
  Object.assign(window, { NMB_EXPR_NEAR, NMB_REACTIONS, nameMarkBuddyCue, nameMarkBuddyExpress, nameMarkBuddyNoteOpened, nameMarkBuddyReact, nameMarkBuddyStreak });
})();
