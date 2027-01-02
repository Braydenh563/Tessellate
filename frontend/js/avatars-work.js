// avatars-work.js: work, mood and warmth, blending, wandering and waking
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NAME_MARK_BUDDY_ACTS, NMB_BOARD_WANDER, NMB_CURVE, NMB_DROWSY_MS, NMB_H, NMB_LOUD_GAP_MS, NMB_W, NMB_WANDER_FAR_IDLE_MS, NMB_WANDER_ODDS, isAtlasSeed, nameMarkBuddyAct, nameMarkBuddyActOff, nameMarkBuddyActions, nameMarkBuddyAim, nameMarkBuddyChoose, nameMarkBuddyCue, nameMarkBuddyExpress, nameMarkBuddyGetUp, nameMarkBuddyHasAtlas, nameMarkBuddyHits, nameMarkBuddyHold, nameMarkBuddyIndexReset, nameMarkBuddyMenuOpen, nameMarkBuddyMoveTo, nameMarkBuddyNear, nameMarkBuddyObstacles, nameMarkBuddyReact, nameMarkBuddyStill, nameMarkBuddyTab, nameMarkBuddyTraits, nameMarkMotionStill, nmb, nmbFollow } = K;
  // --- what the app's AI is doing -----------------------------------------------
  //: **It does what Atlas is doing** (INBOX 443, the owner: "the companion
  //: doesnt change action for related actions when things are happening like
  //: for the tag and file with atlas note function running with atlas reading
  //: the note"). A note card said "Atlas is reading…" while the companion
  //: stood idle beside it.
  //:
  //: **One hook, not a call in every feature**: every model call the app
  //: makes goes out through `fetch`, so this watches `fetch` once and knows
  //: the work by its address (`NMB_WORK`). A new model feature joins by a row
  //: here, not by a line in its own file. The request itself is untouched:
  //: the same call, the same promise, the same response; for a streamed
  //: answer the body is handed on chunk by chunk as it is read, so the end of
  //: the stream (or its cancel, or its error) is seen without reading it twice.
  //: A note being filed is seen on the save's own answer (`filing_state:
  //: "pending"`) and on the filing poll's (`/entries/<id>/filing`), whose
  //: last answer says how it went.
  //:
  //: While work runs it reads (glasses on, and its book out where it stands or
  //: sits: re-evaluate, Tag with Atlas, the tag offer, OCR, filing) or thinks
  //: (the dots: chat, Ask, Improve writing, a draft); a caption is a look. When
  //: the last piece ends it nods, pleased, or holds up the note it filed; a
  //: failure is a puzzled face and a shrug. Atlas wears the same mood on every
  //: Atlas the app draws. Under reduced motion, Avatar animation Off or a
  //: hidden companion it does nothing (the cue and act gates below).
  const NMB_WORK = [
    ["POST", /^\/entries\/[^/]+\/reevaluate$/, "read"],
    ["POST", /^\/entries\/suggest-tags$/, "read"],
    ["POST", /^\/entries\/improve$/, "think"],
    ["POST", /^\/(?:media|files)\/[^/]+\/(?:ocr|vision-ocr|ocr-range-read|ocr-page-read|region-read)$/, "read"],
    ["POST", /^\/(?:media|files)\/[^/]+\/(?:caption|page-caption)$/, "look"],
    ["POST", /^\/(?:chat|help\/ask|drafts\/compose)\/stream$/, "think", "stream"],
  ];
  //: **Things you do that it notices** (L-general-8500): the method, the address, the reaction (`NMB_REACTIONS`; the
  //: desk's names, `companion_events.DEEDS`), the face Atlas wears for it wherever he is drawn, and, where one address
  //: does many things, what the request must say. Only an answer that worked counts, and not one whose last-named field says it
  //: was so already (a file brought in twice, a reminder ticked twice).
  const NMB_DEEDS = [
    ["PUT", /^\/reminders\/[^/]+$/, "reminder_done", "proud", /^(?!.*"restore":\s*true).*"done":\s*true/s, "was_done"],
    ["POST", /^\/reminders\/[^/]+\/complete$/, "reminder_done", "proud", null, "was_done"],
    ["POST", /^\/entries\/[^/]+\/links$/, "notes_linked", "love"],
    ["POST", /^\/backups$/, "backup_made", "grateful"],
    ["POST", /^\/(?:entries|documents)\/[^/]+\/restore$/, "brought_back", "delighted"],
    ["POST", /^\/whiteboard\/boards$/, "board_made", "curious"],
    ["POST", /^\/documents$/, "document_made", "happy", /"imported":\s*true/, "already_here"],
    ["POST", /^\/documents$/, "document_made", "happy"],
  ];
  function nameMarkBuddyDeed(method, path, body) {
    return NMB_DEEDS.find(([m, pattern, , , says]) => m === method && pattern.test(path) && (!says || (typeof body === "string" && says.test(body)))) || null;
  }
  function nameMarkBuddyDid([, , kind, face]) {
    if (typeof setAtlasMood === "function") setAtlasMood(face, 2600, { quiet: true, backEaseMs: 1200 });
    nameMarkBuddyReact(kind);
  }
  function nameMarkBuddyDeedDone(deed, response) {
    const already = deed[5];
    if (!already) return nameMarkBuddyDid(deed);
    return response.clone().json().then((data) => data?.[already] || nameMarkBuddyDid(deed), () => {});
  }
  //: A chat answer that took this long to think through and write is worth a stretch after (`long_answer`).
  const NMB_LONG_WORK_MS = 20000;
  const nmbWork = new Map();
  const nmbWorkFrom = new Map();
  let nmbWorkSeq = 0;
  //: **A filing is held only while something asks after it** (L-ui-modernisation-390). Its end is a later answer to
  //: the filing poll, and nothing promises one: most saves (selection.js, entry-menu.js, media.js and others) never
  //: poll, and `watchFiling` stops at ten minutes or on a failed poll. Each held filing therefore lapses this long
  //: after its last `pending` answer, past the poll's longest gap (`FILING_POLL_STEPS`, 8 s) plus a slow answer; an
  //: unpolled filing held `nmb-reading`, 104 animations and the tail loop at idle for good.
  const NMB_FILE_LEASE_MS = 20000;
  const nmbFileLease = new Map();
  function nameMarkBuddyFiling(entryId, phase) {
    const id = `f${entryId}`;
    clearTimeout(nmbFileLease.get(id));
    nmbFileLease.delete(id);
    if (phase === "start") nmbFileLease.set(id, setTimeout(() => nameMarkBuddyFiling(entryId, "stopped"), NMB_FILE_LEASE_MS));
    nameMarkBuddyWork(id, "file", phase);
  }
  function nameMarkBuddyWorkFor(method, path) {
    for (const [m, pattern, kind, how] of NMB_WORK) if (m === method && pattern.test(path)) return { kind, how: how || "" };
    return null;
  }
  //: A piece of work begun or ended: how long it has gone on, or -1 when it was not held (its end came twice).
  function nameMarkBuddyTimed(id, kind, phase) {
    const from = nmbWorkFrom.get(id) ?? Date.now();
    if (phase === "start") {
      nmbWorkFrom.set(id, from);
      nmbWork.set(id, kind);
      return Date.now() - from;
    }
    nmbWorkFrom.delete(id);
    return nmbWork.delete(id) ? Date.now() - from : -1;
  }
  //: A long think that ended well is stretched off instead of nodded at.
  const nameMarkBuddyLongDone = (kind, phase, took) => phase === "done" && kind === "think" && took >= NMB_LONG_WORK_MS && nameMarkBuddyReact("long_answer");
  function nameMarkBuddyWork(id, kind, phase) {
    const took = nameMarkBuddyTimed(id, kind, phase);
    if (took < 0) return;
    const buddy = document.getElementById("nm-buddy");
    const atlas = !!buddy && isAtlasSeed(buddy.dataset.seed || "");
    if (nmbWork.size) {
      const kinds = new Set(nmbWork.values());
      if (atlas && typeof setAtlasMood === "function") setAtlasMood("thinking", 0, { quiet: true });
      if (!buddy) return;
      if (kinds.has("think")) nameMarkBuddyCue("think");
      if (kinds.has("read") || kinds.has("file")) {
        buddy.classList.add("nmb-reading");
        nameMarkBuddyHold("serious");
        //: Its book out, for as long as the reading takes (ended below).
        if (!nmb.workAct && !nmb.act && !nmb.visit && !nameMarkBuddyStill() && !nameMarkBuddyAsleep(buddy)
          && NAME_MARK_BUDDY_ACTS.read.poses.includes(nmb.pose) && !nameMarkBuddyActOff("read")) {
          nameMarkBuddyAct("read", 10 * 60 * 1000);
          nmb.workAct = "read";
        }
      } else if (kinds.has("look") && !nmb.act) nameMarkBuddyAct("look");
      return;
    }
    //: The last piece of work ended: back from reading, then a reaction.
    if (atlas && typeof setAtlasMood === "function") setAtlasMood(phase === "done" ? "happy" : phase === "failed" ? "confused" : "calm", 4000, { quiet: true });
    if (!buddy) return void (nmb.workAct = "");
    //: "rest" takes the thinking dots, the glasses and a reading errand off
    //: and gives its face back (`nameMarkBuddyCue`).
    nameMarkBuddyCue("rest");
    if (nmb.workAct && nmb.act === nmb.workAct) nameMarkBuddyAct("");
    nmb.workAct = "";
    if (nameMarkBuddyLongDone(kind, phase, took)) return;
    if (phase === "done") nameMarkBuddyCue(kind === "file" ? "carry" : "nod");
    else if (phase === "failed") nameMarkBuddyCue("shrug");
  }
  if (typeof window.fetch === "function") {
    const send = window.fetch.bind(window);
    window.fetch = (input, init = {}) => {
      const url = typeof input === "string" ? input : input?.url || "";
      let path = "";
      try {
        path = new URL(url, location.href).pathname;
      } catch (e) {
        return send(input, init);
      }
      const method = String(init?.method || input?.method || "GET").toUpperCase();
      const filing = method === "GET" && /^\/entries\/[^/]+\/filing$/.test(path);
      const saving = method === "POST" && path === "/entries";
      const work = filing || saving ? null : nameMarkBuddyWorkFor(method, path);
      const deed = work || filing || saving ? null : nameMarkBuddyDeed(method, path, init?.body);
      if (deed) {
        return send(input, init).then((response) => {
          //: The save it rides on has worked: a face that cannot be drawn is no failed save.
          try {
            if (response.ok) nameMarkBuddyDeedDone(deed, response);
          } catch (error) {
            console.error(error);
          }
          return response;
        });
      }
      if (!work && !filing && !saving) return send(input, init);
      const id = work ? `w${(nmbWorkSeq += 1)}` : "";
      if (work) nameMarkBuddyWork(id, work.kind, "start");
      return send(input, init).then((response) => {
        if (filing || saving) {
          //: The filing's state, from its own answer (a copy of it: the app
          //: reads the original).
          if (response.ok) {
            response.clone().json().then((data) => {
              const entryId = filing ? path.split("/")[2] : data?.id;
              const state = data?.filing_state;
              if (state === "pending") nameMarkBuddyFiling(entryId, "start");
              else if (state) nameMarkBuddyFiling(entryId, state === "failed" || data?.filed_by === "none" ? "failed" : "done");
            }, () => {});
          } else if (filing) nameMarkBuddyFiling(path.split("/")[2], "failed");
          //: A refused poll (the note deleted, the server gone) is the end `watchFiling` stops on.
          return response;
        }
        if (!response.ok) {
          nameMarkBuddyWork(id, work.kind, "failed");
          return response;
        }
        if (work.how !== "stream" || !response.body || typeof ReadableStream !== "function") {
          nameMarkBuddyWork(id, work.kind, "done");
          return response;
        }
        //: The stream handed on as it is read: its end, error or cancel is
        //: the work's end. The app's own reader sees the same chunks.
        const reader = response.body.getReader();
        const body = new ReadableStream({
          async pull(controller) {
            try {
              const { done, value } = await reader.read();
              if (done) {
                controller.close();
                nameMarkBuddyWork(id, work.kind, "done");
              } else controller.enqueue(value);
            } catch (error) {
              nameMarkBuddyWork(id, work.kind, error?.name === "AbortError" ? "stopped" : "failed");
              controller.error(error);
            }
          },
          //: A reader that gives up on an error (the server's `error` line, ndjson-read.js) is a failure; Stop or a stall is not.
          cancel(reason) {
            nameMarkBuddyWork(id, work.kind, reason?.message && reason.name !== "AbortError" ? "failed" : "stopped");
            return reader.cancel(reason);
          },
        });
        Object.defineProperty(response, "body", { value: body });
        return response;
      }, (error) => {
        if (work) nameMarkBuddyWork(id, work.kind, error?.name === "AbortError" ? "stopped" : "failed");
        else if (filing) nameMarkBuddyFiling(path.split("/")[2], "failed");
        throw error;
      });
    };
  }

  //: Input keeps the idle clock at zero (a click it may notice is avatars-notice.js's own listener).
  for (const type of ["pointerdown", "keydown"]) {
    document.addEventListener(type, (event) => {
      nameMarkBuddyAwake();
      //: Chat's Send: a press on it, or Enter in its box with something typed (bt-compcomp-1109 19: no answer to a send
      //: unless the model ran). Here, not in companion-menu.js: that file loads at its first use.
      const sent = type === "keydown" ? event.key === "Enter" && !event.shiftKey && event.target?.id === "chat-input" && event.target.value.trim() : event.target?.closest?.("#chat-send");
      if (sent) nameMarkBuddyReact("sent");
    }, { passive: true, capture: true });
  }

  //: Any input starts the idle clock again and lifts drowsiness. It does not
  //: wake a sleeper: only something close and sudden might
  //: (`nameMarkBuddyStir`), or being picked up or poked.
  function nameMarkBuddyAwake() {
    const now = Date.now();
    const away = now - nmb.lastInput;
    nmb.lastInput = now;
    //: You are back: its small moves start again (avatars-micro.js; nothing when their clock already runs).
    nmb.micro?.wake();
    nmb.tempoWake();
    const buddy = document.getElementById("nm-buddy");
    if (!buddy) return;
    if (buddy.classList.contains("nmb-drowsy")) buddy.classList.remove("nmb-drowsy");
    if (buddy.classList.contains("nmb-sleep")) return;
    if (nmb.exprHold === "sleepy") nameMarkBuddyHold("");
    //: **You are back** (INBOX 426 x: "wave at the user after a long idle"):
    //: after three minutes or more with nothing from you, awake, it waves.
    if (away > NMB_DROWSY_MS && !nameMarkBuddyStill() && !document.hidden && !nmb.act && nameMarkBuddyCalmAllows(now, nmb.loudAt || 0, nmb.loudGap || NMB_LOUD_GAP_MS, 0, nameMarkBuddyScrollAgo())) {
      nameMarkBuddyExpress("happy", 2200);
      nameMarkBuddyAct("wave");
    }
  }

  //: **How it takes what you do: onset, hold, decay** (the owner: "the on
  //: hover move of atlas doesnt really do anything and if I click it, it will
  //: change expressions for a sec then instantly go back to doing what it was
  //: doing like sleeping, it needs to be more natural and gradual, unless it
  //: is startled or smth. it has moods and needs organic interactions"). The
  //: choices are these pure functions, so each transition is tested on its own
  //: (tests/test_companion_motion.py); the doing is in the handlers, and every
  //: face they put on comes down gradually (`nameMarkBuddyExpress`).
  //:
  //: Warmth (-1 to 1) is what you have been to it lately: a pet or a hello
  //: raises it, being poked too often lowers it, and it relaxes towards 0 with
  //: a half-life of four minutes, read when needed (no timer). A warm
  //: companion picks friendlier acts; a cold one hides more.
  const NMB_WARMTH_HALF_MS = 4 * 60 * 1000;
  function nameMarkBuddyWarmthAt(feel, now) {
    if (!feel) return 0;
    return feel.v * Math.pow(0.5, Math.max(0, now - feel.at) / NMB_WARMTH_HALF_MS);
  }
  function nameMarkBuddyFeel(delta, now = Date.now()) {
    nmb.feel = { v: Math.max(-1, Math.min(1, nameMarkBuddyWarmthAt(nmb.feel, now) + delta)), at: now };
  }
  //: A click (the owner, 2026-09-27: "when atlas is sleeping and i click it,
  //: it opens its eyes and mouth for a sec like it is startled but then
  //: falls back asleep a second later making it feel like the sleep is fake
  //: ... maybe a pout or getting a temporarily a little mad if it happens
  //: multiple times consecutively"). Asleep, it always wakes slowly, never
  //: with a start; poked again while still waking (`groggy`, the first 10s),
  //: it pouts.
  //:
  //: **Awake, a poke is one of six answers, never the same twice running**
  //: (INBOX 705, the owner: "they get annoyed every time I tap them multiple
  //: times, can they alternate how they respond a little more"). It used to
  //: climb: hello, play, play, then grumpy at the fourth poke in twenty
  //: seconds, so anyone tapping a few times met the sulk every time. Now a
  //: first poke picks among the gentle three; from the second, from all six
  //: (pleased, playful, curious, a wave, a spin, a laugh); and annoyed is a
  //: rare answer, only from the fifth poke inside twenty seconds, then one
  //: time in four, and never straight after it. The poke count decays by
  //: itself (`nmb.pokes` keeps twenty seconds), so after a pause it is a
  //: hello again. `last` is the previous answer, `rand` the draw (a function,
  //: so a test fixes it).
  //: A sulk is brief (INBOX 1402): a scowl only while the poke that called
  //: for it is fresh.
  const NMB_GRUMPY_MS = 8000;
  const NMB_POUT_MS = 3000;
  const NMB_POKE_GENTLE = ["pleased", "curious", "wave"];
  const NMB_POKE_POOL = ["pleased", "playful", "curious", "wave", "spin", "laugh"];
  function nameMarkBuddyClickReaction(asleep, pokes, sinceLast, groggy = false, last = "", rand = Math.random) {
    if (asleep) return "wake";
    if (groggy && pokes < 3) return "pout";
    if (pokes >= 5 && last !== "grumpy" && rand() < 0.25) return "grumpy";
    const pool = (pokes >= 2 ? NMB_POKE_POOL : NMB_POKE_GENTLE).filter((how) => how !== last);
    return pool[Math.min(pool.length - 1, Math.floor(rand() * pool.length))];
  }

  //: **The calm budget** (the owner: "make sure that random sudden movements
  //: dont happen too frequently or randomly. it cant be distracting for the
  //: user"). A sudden or large act (`NMB_LOUD_ACTS`) that you did not ask for
  //: plays at most once in `gap` (60 to 90s, drawn each time), and never
  //: within 4s of a key typed in a field or 2s of a scroll. Pure, for the
  //: tests; `nameMarkBuddyLoud` stamps it.
  function nameMarkBuddyCalmAllows(now, loudAt, gap, keyAt, scrollAgoMs) {
    if (now - loudAt < gap) return false;
    if (now - keyAt < 4000) return false;
    return !(scrollAgoMs < 2000);
  }
  function nameMarkBuddyLoud() {
    nmb.loudAt = Date.now();
    nmb.loudGap = 60000 + Math.random() * 30000;
  }
  function nameMarkBuddyScrollAgo() {
    return nmbFollow.scrollAt ? performance.now() - nmbFollow.scrollAt : Infinity;
  }
  //: Asleep: its own sleep, or a nap or a lie-down.
  function nameMarkBuddyAsleep(buddy) {
    return !!buddy && (buddy.classList.contains("nmb-sleep") || nmb.act === "nap" || nmb.act === "lie");
  }
  //: Its face eased for `ms` (the CSS's `nmb-easing`: eyes, lids and mouth
  //: cross over 1.8s), so a wake or a doze is seen happening.
  //: **Let go of a move, never drop it** (INBOX 497, the owner: "make the
  //: atlas behaviour more smooth and less sudden beginning and stopping of
  //: actions"). An act's or a walk's motion is a CSS animation keyed on a
  //: class; taking the class off mid-way put every part back at rest in one
  //: frame (companionblend.js: 7 to 22px in a frame, against at most 4px a
  //: frame while the act ran), and a CSS transition cannot ease it, because a
  //: value an animation drove never starts one. So before `change` takes a
  //: class off, the parts it moves are read where they are; afterwards each
  //: animation that went is replaced by a short one from there back to rest
  //: (an implicit end keyframe: the rest the CSS now gives), eased in and
  //: out, so it neither lurches off nor stops dead. Only
  //: when something was moving, and never under reduced motion, where the
  //: change is made as it was.
  //: `buddy` may be a list of roots, and `ms` a longer hand-over: Atlas's
  //: mood loops (a giggle, a hop, a wag) going back to its idle use both
  //: (atlas.js, `setAtlasMood`, INBOX 600: "it might sway or do something for
  //: a couple seconds but will then snap still").
  //: **A hand-over does not read a page written to this instant** (INBOX 1766, the owner's lag log: `avatars.js
  //: TimerHandler:setTimeout 715ms (forced layout 685ms)`, typing in a document with a diagram): its reads before
  //: and after `change` (`getAnimations`, the parts' styles) are 15 to 64ms each at 4x on a page a keystroke and a
  //: redraw keep dirty. Within 100ms of a write the change is made as it is under reduced motion, without the
  //: ease: a jolt at most, on a page that is busy in any case.
  const NMB_BLEND_MS = 480;
  const NMB_BLEND_PROPS = ["transform", "translate", "rotate", "scale", "opacity"];
  const NMB_BLEND_PARTS = ".nm-buddy-char, .nm-buddy-head, .nm-figure, .nmb-leg-l, .nmb-leg-r, :is(.nmb-arm-l, .nmb-arm-r):not(.atl-rigged, .atl-arm-probe)";
  function nameMarkBuddyBlend(buddy, change, ms = NMB_BLEND_MS) {
    const roots = (Array.isArray(buddy) ? buddy : [buddy]).filter((el) => el && typeof el.getAnimations === "function");
    if (!roots.length || nameMarkMotionStill() || nmb.written() || nmb.goWrote) {
      change();
      return;
    }
    const held = [];
    for (const anim of roots.flatMap((el) => el.getAnimations({ subtree: true }))) {
      //: Running, or held by the pacer (`nameMarkBuddyTempo` pauses what
      //: animates inside a drawing and steps it by hand).
      if (!(typeof CSSAnimation === "function" && anim instanceof CSSAnimation) || anim.playState === "finished" || anim.playState === "idle") continue;
      const el = anim.effect && anim.effect.target;
      //: Not the rings' planets (audit HR1: a third of the animations read
      //: here): their loops run through every mood and act, never handed back.
      //: The rings' own box is eased: a spell turns it back by the figure's
      //: lean, which is eased here too (L-world-class-957).
      if (!el || el.matches(".atl-orbits *")) continue;
      const props = new Set();
      for (const frame of anim.effect.getKeyframes()) for (const key of Object.keys(frame)) if (NMB_BLEND_PROPS.includes(key)) props.add(key);
      if (!props.size) continue;
      const style = getComputedStyle(el);
      const from = {};
      for (const key of props) from[key] = style[key];
      //: And the point it turns about (INBOX 669): an act that turns the
      //: body about its own point (hanging by one hand turns 16 degrees about
      //: the hand, `nmb-act-onehand`) took that point away with its class,
      //: and the turn eased back about the new one, 44px off in the large
      //: view, in one frame (atlas669-clicks.js, a poke cutting it short).
      if (props.has("rotate") || props.has("transform")) from.transformOrigin = style.transformOrigin;
      held.push({ anim, el, from });
    }
    //: **And the body's held pose** (INBOX 669, the owner: "when I click
    //: atlas, it often starts tilting to the left then just snaps back").
    //: An act that leans the body by a plain rule (a facepalm tips it 3
    //: degrees, a read, a shrug, a seat) also stops its idle bob while it
    //: lasts; at its end the bob's animation came back and covered the rule's
    //: transition, so the lean went in one frame (atlas669-clicks.js: the
    //: head 9px in a frame). The body's box is read before and after; if it
    //: moved and nothing above eased it, it is eased from where it was.
    //: **And its limbs, as a move starts** (the owner, 2026-10-11: "make
    //: sure no jolts to start or stop various movemements"). A walk's own
    //: loops begin where their keyframes do, not where the body is: the
    //: back leg's step starts half a beat in, folded to 0.7 of its length,
    //: and the bob's lean turns the body 3 degrees, all in one frame
    //: (jolts.js: a leg 5.5px, the head 4.8px). Legs, the head, the figure
    //: and the drawn arms are read too; Atlas's rigged arms ease on their
    //: own springs and are left to them.
    const BODY = ["transform", "rotate", "translate", "transformOrigin"];
    const bodies = roots.flatMap((el) => (el.id === "nm-buddy" ? [...el.querySelectorAll(NMB_BLEND_PARTS)] : [])).map((el) => {
      const style = getComputedStyle(el);
      return { el, from: Object.fromEntries(BODY.map((key) => [key, style[key]])) };
    });
    //: Read every part, then ease them: `animate` dirties style, so a read
    //: between two eases flushed it each time (INBOX 1446). Keys the held pass
    //: eases are skipped in the second.
    const eases = [];
    const eased = new Map();
    //: A transform in a transition's delay reads as the identity matrix where it was "none": the same
    //: pose, so not a move (else a lie-down's 240ms delay was bridged by a 300ms ease to its end pose,
    //: then snapped back to start, 20px in one frame: companionacts.js).
    const same = (x, y) => x === y || ((x === "none" || x === "matrix(1, 0, 0, 1, 0, 0)") && (y === "none" || y === "matrix(1, 0, 0, 1, 0, 0)"));
    //: **A long turn is a longer hand-over** (L-world-class-924): a hang by one hand cut short by a facepalm turned
    //: the body back 18 degrees in the 480ms ease, 6px a frame at its head in the large view (atlas669-clicks.js
    //: acts-float-f). Each part's ease lasts `ms` for every 6 degrees it turns back, up to three times `ms`.
    const deg = (v) => {
      if (!v || v === "none") return 0;
      const m = /^matrix\(([^,]+),\s*([^,]+)/.exec(v);
      if (m) return (Math.atan2(+m[2], +m[1]) * 180) / Math.PI;
      const d = /(-?[\d.]+)deg\s*$/.exec(v);
      return d ? +d[1] : 0;
    };
    //: And for every 7px it travels back (a hop cut short at its top by a hang, 14px: 4px a frame at 2.2x).
    const at = (v) => {
      const m = /^matrix\((?:[^,]+,){4}\s*([^,]+),\s*([^)]+)\)/.exec(v || "");
      if (m) return [+m[1], +m[2]];
      const t = /^(-?[\d.]+)px(?:\s+(-?[\d.]+)px)?/.exec(v || "");
      return t ? [+t[1], +(t[2] || 0)] : [0, 0];
    };
    const span = (style, moved) => {
      const turn = Math.max(0, ...["rotate", "transform"].filter((k) => k in moved).map((k) => Math.abs(((deg(style[k]) - deg(moved[k]) + 540) % 360) - 180)));
      const path = Math.max(0, ...["translate", "transform"].filter((k) => k in moved).map((k) => Math.hypot(...at(style[k]).map((v, i) => v - at(moved[k])[i]))));
      return Math.min(3 * ms, Math.max(ms, (ms * turn) / 6, (ms * path) / 7));
    };
    //: **The read after `change()` cannot be made cheaper** (lag 1111, 4x CPU, Documents with 30k nodes): it pays
    //: the act's own restyle (20ms median, 95 for a cheer or a read, whose custom properties restyle the whole
    //: figure). `document.getAnimations()`, one element's `getAnimations()` and `getComputedStyle` cost the same,
    //: containment on the companion does not shrink it, and with no hand-over the restyle lands in the next frame
    //: (62.9 against 65.4ms), where the jolt this hand-over prevents would be painted. What it owns is what is
    //: dirty before its first read: a caller writes nothing ahead of `change` (`nameMarkBuddyAct`'s `leave`, `into`).
    let alive;
    change();
    for (const { anim, el, from } of held) {
      if ((alive ||= new Set(document.getAnimations())).has(anim)) continue;
      //: Only what moved (the body's note below says why).
      const style = getComputedStyle(el);
      const done = eased.get(el) || new Set();
      const moved = Object.fromEntries(Object.keys(from).filter((key) => !done.has(key) && !same(style[key], from[key])).map((key) => [key, from[key]]));
      if (!Object.keys(moved).length) continue;
      for (const key of Object.keys(moved)) done.add(key);
      eased.set(el, done);
      eases.push({ el, moved, ms: span(style, moved) });
    }
    //: A part eased above is read again, not passed over: what that loop
    //: eased now reads as it was, and anything else it moved is eased here
    //: (jolts.js: a move out of a landing eased the landing's squash and
    //: left the walk's lean, 3.2 degrees, to go in a frame).
    for (const { el, from } of bodies) {
      const style = getComputedStyle(el);
      const done = eased.get(el);
      //: Only what moved: a key held at its old value that the next act
      //: animates from the same value (a hang's turn starting at 0) was
      //: pinned there for the whole blend and then jumped (atlas669-blendcheck.js).
      const moved = Object.fromEntries(BODY.filter((key) => !same(style[key], from[key])).filter((key) => !done?.has(key)).map((key) => [key, from[key]]));
      if (!Object.keys(moved).length) continue;
      eases.push({ el, moved, ms: span(style, moved) });
    }
    //: A spell's lean is the wrapper's `rotate` over its `transform`, and the rings' and the tail's boxes turn back by
    //: both (L-world-class-957): eased over spans of their own, the rings swung 4 degrees off upright and back.
    const turning = eases.filter((e) => e.el.matches(".nm-buddy-char, .atl-figure-box > .atl-orbits, .atl-lw-unturn"));
    const longest = Math.max(0, ...turning.map((e) => e.ms));
    for (const e of turning) e.ms = longest;
    for (const { el, moved, ms: duration } of eases) {
      //: `offset: 0`: a lone keyframe with none is the end, not the start.
      el.animate([{ ...moved, offset: 0 }], { duration, easing: NMB_CURVE.settle, id: "nmb-blend" });
    }
  }

  function nameMarkBuddyEase(buddy, ms) {
    const until = Date.now() + ms;
    //: A longer ease already running (a wake's) is not cut short.
    if (until <= (nmb.easeUntil || 0) && buddy.classList.contains("nmb-easing")) return;
    nmb.easeUntil = until;
    buddy.classList.add("nmb-easing");
    clearTimeout(nmb.easeTimer);
    nmb.easeTimer = setTimeout(() => buddy.classList.remove("nmb-easing"), ms);
  }
  //: Sleepy-annoyed: a pout and a small huff for `ms`, then its face eases
  //: back. Generated faces wear their own unimpressed face.
  function nameMarkBuddyPout(buddy, ms) {
    nameMarkBuddyEase(buddy, ms + 2400);
    buddy.classList.add("nmb-pout");
    nameMarkBuddyExpress("unimpressed", ms);
    clearTimeout(nmb.poutTimer);
    nmb.poutTimer = setTimeout(() => buddy.classList.remove("nmb-pout"), ms);
  }
  //: The pointer resting on it, by how long: awake, it brightens at once
  //: (unless it is sulking or you have been unkind); asleep, it stirs, and
  //: after 1.8s of you staying it wakes.
  function nameMarkBuddyHoverReaction(asleep, dwellMs, warmth, grumpy) {
    if (asleep) return dwellMs >= 1800 ? "wake" : "stir";
    if (grumpy || warmth < -0.3) return "none";
    return "brighten";
  }
  //: Bored of a perch: how long it has been on it, over four minutes, less
  //: for a tired or unsociable companion and for a shy or sleepy face.
  const NMB_BORED_MS = 4 * 60 * 1000;
  function nameMarkBuddyBoredom(msOnPerch, energy, sociability, mood) {
    let b = (msOnPerch / NMB_BORED_MS) * (0.4 + energy) * (0.6 + sociability * 0.6);
    if (["nervous", "sad", "sleepy", "uwu"].includes(mood)) b *= 0.6;
    return b;
  }

  //: **Bored of one spot** (the owner: "maybe it might get bored of one
  //: specific spot and move a little over or wander off then come back"). At
  //: its tick, bored enough, and one time in three: a few steps along the
  //: same edge, or off to a nearby perch for half a minute and back (on foot,
  //: or by a poof if far: `nameMarkBuddyGo`). Never while you type or read
  //: near it, never pinned, on an errand or with its menu open, never with
  //: Calm or Still, and never when switched off (What it does).
  function nameMarkBuddyWander(now, decided = false) {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || nmb.pinned || nmb.away || nmb.visit || nmb.perch === "errand" || nmb.act || nameMarkBuddyMenuOpen()) return false;
    if (["calm", "off"].includes(nameMarkBuddyActions()) || nameMarkBuddyActOff("wander")) return false;
    if (now - (nmb.keyAt || 0) < 20000 || nmb.readingErrand) return false;
    const near = nmb.pointer && Math.hypot(nmb.pointer[0] - (nmb.x + NMB_W / 2), nmb.pointer[1] - (nmb.y + NMB_H / 2)) < 260;
    if (near && now - nmb.lastInput < 20000) return false;
    //: Back from a wander after half a minute: home again, if still free.
    if (nmb.home && now - nmb.home.at > 30000) {
      const home = nmb.home;
      nmb.home = null;
      const tab = nameMarkBuddyTab();
      nameMarkBuddyIndexReset();
      if (home.tab === tab && !nameMarkBuddyHits(home.x, home.y, home.pose, nameMarkBuddyNear(home.x, home.y, home.pose, home.legs, tab), home.legs)) {
        nmb.moveWhy = "back from a wander";
        nameMarkBuddyMoveTo(buddy, home);
        return true;
      }
    }
    if (nmb.home) return false;
    //: Off somewhere is a large move: within the calm budget.
    if (!nameMarkBuddyCalmAllows(now, nmb.loudAt || 0, nmb.loudGap || NMB_LOUD_GAP_MS, nmb.keyAt || 0, nameMarkBuddyScrollAgo())) return false;
    //: Rarer on an open board (INBOX 1300 C20, the owner: "the companion
    //: jumping around my whiteboard a lot was a little annoying").
    //: Whether it strolls is its mind's (`NMB_MIND.move`: a want past its threshold, the 3 minute floor, a roll); the board's and the face's odds still thin it.
    if (!decided || Math.random() > (nmb.onBoard ? NMB_BOARD_WANDER / NMB_WANDER_ODDS : 1) * Math.min(1, nameMarkBuddyTraits().wander)) return false;
    const tab = nameMarkBuddyTab();
    nameMarkBuddyIndexReset();
    const obstacles = nameMarkBuddyObstacles(tab);
    const spot = nmb.spot || {};
    if (Math.random() < 0.65) {
      //: A few steps over, along the same edge, staying on what it stands on.
      const size = NMB_W * Math.max(0.7, nmb.scale || 1);
      const dx = (Math.random() < 0.5 ? -1 : 1) * Math.round(size * (0.4 + Math.random() * 0.5));
      const x = Math.round(nmb.x + dx);
      const on = spot.anchor?.isConnected ? spot.anchor.getBoundingClientRect() : null;
      const inside = x >= 0 && x <= innerWidth - NMB_W && (!on || (x + NMB_W / 2 > on.left && x + NMB_W / 2 < on.right));
      if (inside && !nameMarkBuddyHits(x, nmb.y, nmb.pose, obstacles, nmb.legs)) {
        nmb.moveWhy = "bored: a few steps over";
        nameMarkBuddyMoveTo(buddy, { ...spot, x, y: nmb.y, pose: nmb.pose, legs: nmb.legs });
        return true;
      }
    }
    //: **Off across the page only while you are away from it** (INBOX 1463):
    //: with you at work it keeps to a few steps along its own edge.
    if (now - nmb.lastInput < NMB_WANDER_FAR_IDLE_MS) return false;
    //: Somewhere a few of its own widths off, towards the middle of the
    //: window: asked near where it is, its own perch won every time.
    const off = NMB_W * Math.max(0.7, nmb.scale || 1) * 4 * (nmb.x > innerWidth / 2 ? -1 : 1);
    //: A visit: the tab's own docks and cards lead, for half a minute, then home (`nmb.home`).
    const away = nameMarkBuddyChoose(tab, obstacles, [nmb.x + off, nmb.y], 4, true);
    if (!away || (Math.abs(away.x - nmb.x) < 24 && Math.abs(away.y - nmb.y) < 24)) return false;
    nmb.home = { ...spot, x: nmb.x, y: nmb.y, pose: nmb.pose, legs: nmb.legs, tab, at: now };
    nmb.moveWhy = "bored: wandering off";
    nameMarkBuddyMoveTo(buddy, away);
    return true;
  }

  //: Woken: slowly (a yawn, then a stretch, then a look at you) unless
  //: startled, and awake for the next 45s at least: drowsiness comes back only
  //: after that, never at once.
  const NMB_AWAKE_MS = 45000;
  function nameMarkBuddyWake(gently = false, startled = false) {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy) return;
    const slept = gently || buddy.classList.contains("nmb-sleep") || nmb.act === "nap";
    //: Awake now, so its next quiet spell starts from here.
    if (gently) nmb.lastInput = Date.now();
    nmb.awakeUntil = Date.now() + NMB_AWAKE_MS;
    //: Its eyes open over seconds (`nmb-easing`), not in a frame.
    if (slept) nameMarkBuddyEase(buddy, 7000);
    buddy.classList.remove("nmb-sleep", "nmb-drowsy");
    if (slept) nameMarkBuddyGetUp(buddy);
    //: Atlas's face is its own mood (atlas.js): woken here, it wakes there
    //: too, slowly. A click on the companion lands on its face's box, not
    //: on `.nm-atlas`, so atlas.js's own poke never saw it, and the
    //: companion stood up with its eyes still shut (atlassleepinput.js).
    if (slept && nameMarkBuddyHasAtlas(buddy) && typeof atlasWake === "function") atlasWake();
    if (!slept) return;
    //: Groggy for a few seconds: slower to look, heavier lids.
    nmb.groggyUntil = Date.now() + 5000;
    nmb.wokeAt = Date.now();
    nmb.exprHold = "";
    buddy.classList.add("nmb-groggy");
    setTimeout(() => buddy.classList.remove("nmb-groggy"), 5000);
    if (nameMarkBuddyStill() || document.hidden) return;
    if (startled) {
      nameMarkBuddyExpress("surprised", 1400);
      nameMarkBuddyAct("startle");
      return;
    }
    nameMarkBuddyExpress("sleepy", 4200);
    nameMarkBuddyAct("yawn", 1700);
    for (const t of nmb.wakeSteps || []) clearTimeout(t);
    nmb.wakeSteps = [
      setTimeout(() => nameMarkBuddyAct("wake"), 1800),
      setTimeout(() => nmb.pointer && nameMarkBuddyAim(nmb.pointer), 3300),
    ];
  }

  //: **Stirred in its sleep** by a fast flick or a click close by: most of the
  //: time an ear twitch and a mumble, and back to sleep; sometimes it wakes.
  function nameMarkBuddyStir() {
    const now = Date.now();
    if (now - nmb.stirAt < 4000) return;
    nmb.stirAt = now;
    const buddy = document.getElementById("nm-buddy");
    if (!buddy) return;
    //: Never woken by it (the owner: "whenever I click near the companion
    //: when it is sleeping, not even on it just near it, it startles for
    //: about a second then goes instantly back to sleep"): a twitch, its eyes
    //: staying shut. Only a click on it, a pet or a pointer kept close wakes
    //: it.
    buddy.classList.add("nmb-stir");
    setTimeout(() => buddy.classList.remove("nmb-stir"), 700);
  }
  Object.assign(K, { NMB_GRUMPY_MS, NMB_POUT_MS, nameMarkBuddyAwake, nameMarkBuddyBoredom, nameMarkBuddyClickReaction, nameMarkBuddyEase, nameMarkBuddyFeel, nameMarkBuddyHoverReaction, nameMarkBuddyLoud, nameMarkBuddyPout, nameMarkBuddyStir, nameMarkBuddyWake, nameMarkBuddyWander, nameMarkBuddyWarmthAt });
  Object.assign(window, { nameMarkBuddyAsleep, nameMarkBuddyBlend, nameMarkBuddyCalmAllows, nameMarkBuddyScrollAgo, nameMarkBuddyWake });
})();
