// avatars-state.js: the companion's live state, motion mode, colours and body
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const kst = K.st;
  const { NAME_MARK_BUDDY_ACTS, NMB_DROP, NMB_GRIP, NMB_H, NMB_HEAD, NMB_W, NM_FIGURE_PARTS, drawCharacter, nameMarkCompose, nameMarkLive, nameMarkLookLean, nameMarkOwnFor } = K;
  const nmb = {
    cold: false,
    warmQueue: [],
    //: **A house cat's room and mind** (INBOX 1673): hidden with its tab (`absent`), when it last settled, since when it has been out of your view,
    //: how much it misses you (0 to 3), its own temper, and when it is out for a while (`afield`). `NMB_MIND.move` reads them.
    absent: false, settledAt: Date.now(), unseenSince: 0, lonely: 0, lonelyAt: 0, userMovedAt: 0, lastAfield: 0, afield: null, owed: "", leaving: false,
    temper: { whim: Math.random(), stay: 0.9 + Math.random() * 0.7 },
    //: **Its loneliness, kept lazily** (INBOX 1673): integrated from the last
    //: time it was asked, over the interval that has just ended (it grew while the
    //: cat was out of your view, it halves in 3 minutes while seen), and then the
    //: seen or unseen state is changed. No timer: it is asked at a page change,
    //: when it comes into or out of sight, and at the tick.
    lonelyTouch(unseen) {
      const now = Date.now();
      //: Without its mind (lazy) the time is not spent: it is integrated once the mind is here.
      if (nmb.mind?.lonelyStep) {
        const dt = Math.max(0, now - (nmb.lonelyAt || now));
        nmb.lonelyAt = now;
        nmb.lonely = nmb.mind.lonelyStep(nmb.lonely, dt, !nmb.unseenSince, nmb.mood?.sociability ?? 0.7);
      }
      if (unseen === true) nmb.unseenSince = nmb.unseenSince || now;
      else if (unseen === false) nmb.unseenSince = 0;
    },
    //: Fades only or still, and hidden with its page (else it would stay hidden on every other page): the one case a still companion still has a tick for (`nameMarkBuddyMind`).
    fadeComes() {
      return nmb.absent && nameMarkBuddyMotion().mode !== "full";
    },
    //: Far moves (companion-travel.js, lazy): the player it sets, the last move, a move to force, and what a move has out.
    travelPlay: null, menuAsked: false, poseWas: "", travelLast: "", travelForce: "", travelFx: [], travelTimers: [],
    x: NaN, y: NaN, pose: "", legs: "", perch: "", tab: "", act: "", lastAct: "", timer: 0,
    lastInput: Date.now(), lastCheer: 0, lastPoke: 0, pointer: null, watchTimer: 0, watchAt: 0,
    cueTimer: 0, startledAt: 0, errandTimer: 0, readingErrand: false, shyAt: 0, shyTimer: 0, readTimer: 0, keyAt: 0, keyRun: 0,
    trail: 0, ex: 0, ey: 0, target: null, targetAt: 0, lastMove: null, headTimer: 0, releaseTimer: 0,
    leanSide: "", leanAt: 0, stirAt: 0, groggyUntil: 0, grumpyUntil: 0, pokes: [], unlockDrop: true, lastHow: "",
    mood: { energy: 0.7, curiosity: 0.6, sociability: 0.7 }, edgeType: "", edgeLine: 72, reading: null, cool: {},
    anim: null, hopAnim: null, glue: null, placeTimer: 0, appearTimer: 0, movedAt: 0, pinned: false, menu: null, settle: [], checkFrame: 0,
    //: **A placement's budget** (INBOX 1575, `nameMarkBuddyChoose`): hit tests and milliseconds it may spend, what is
    //: left of them, and the walk's own limits (`rootWords`).
    //: **Halved** (INBOX 1778 d, the lag log: `nameMarkBuddyAfterCleanTask` 143 to 303ms, which is this budget spent):
    //: a Notes page of 200 notes took a median 302ms (max 397) at 4x CPU to place, 435 hit tests, and settled on the
    //: window's bar every time; at 100/180/50/80 the same pages settle on the same perch in a median 148ms (max 186),
    //: Library 119 to 75ms, the Graph 52 to 36ms.
    budget: { ms: 70, hits: 180, fitMs: 35, fitHits: 80, cell: 12, until: 0, left: 0, coverStop: 3, wordsEl: 1500, noWords: /^(img|picture|canvas|video|audio|iframe|style|script|template|noscript)$/ },
    wordsCache: null,
    //: **The topmost thing under a point that is not the companion** (INBOX 1575). `elementsFromPoint`
    //: builds the whole stack at the point and was most of a placement: 1,010 to 1,412 calls a Library
    //: or Timeline tab switch, 5.6 s of one at 4x CPU. `elementFromPoint` stops at the first hit
    //: (about 40% cheaper, measured); the stack is asked for only when that hit is the companion.
    under(px, py) {
      const top = document.elementFromPoint(px, py);
      if (!top || !top.closest("#nm-buddy")) return top;
      return document.elementsFromPoint(px, py).find((node) => !node.closest("#nm-buddy"));
    },
    //: **One hit test per 12px of page while a place is chosen** (L-general-4818, the owner's laptop: a look 78 to 213ms):
    //: perches 12px apart ask nearly the same points, 110 to 200 hit tests a choice. The element is the cell's; the
    //: words are still measured at the point itself, and a winner by every line of the page (`nameMarkBuddyDenseWords`).
    //: Same picks on six pages, a third fewer hit tests. Kept only as long as `wordsCache` is.
    cells: null,
    underCell(px, py) {
      if (!nmb.cells) return nmb.under(px, py);
      const key = `${Math.floor(px / nmb.budget.cell)},${Math.floor(py / nmb.budget.cell)}`;
      if (!nmb.cells.has(key)) {
        nmb.cells.set(key, nmb.under(px, py) || null);
        nmb.spent();
      }
      return nmb.cells.get(key);
    },
    //: Said after each new read of the page a choice makes: stops one made in pieces when its piece is up (`nameMarkBuddyInPieces`).
    piece: null,
    spent() {
      const piece = nmb.piece;
      if (!piece || piece.left < 1) return;
      const now = performance.now();
      if (!piece.until) piece.until = now + piece.ms;
      else if (now > piece.until) throw piece;
    },
    //: **What is under a point that is on the figure itself** (L-general-546: the face scan asks five points of the drawn face, every
    //: one answered by the companion, so each `elementFromPoint` was spent to learn that and the stack was built anyway: 16 of each
    //: per Notes view toggle at 4x): the stack is asked for at once.
    underFigure(px, py) {
      return document.elementsFromPoint(px, py).find((node) => !node.closest("#nm-buddy"));
    },
    //: **The words a page draws, and nothing inside what the browser is skipping** (`content-visibility: auto`: a row of
    //: Contents, a Library card off the window): `checkVisibility` without `contentVisibilityAuto` lays such a row out to
    //: answer, 1,200 of them one at a time, 2.5 s of one look at 4x CPU. The elements are walked so a hidden or skipped
    //: one is passed with all it holds.
    drawnWords(root) {
      const drawn = (node) => node.nodeType !== 1 || (!nmb.budget.noWords.test(node.localName) && node.checkVisibility?.({ contentVisibilityAuto: true }) !== false);
      return document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, { acceptNode: (node) => (drawn(node) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT) });
    },
    //: **A block's line boxes, read once a placement** (INBOX 1575): the perches along a ledge sit
    //: over the same few blocks, and every one of them walked the block again and read every line's
    //: rects again (37 calls and 1.3 s of one Timeline switch at 4x CPU). `nmb.wordsCache` lives for one
    //: `nameMarkBuddyChoose` (until its stack unwinds); called outside one, the block is walked each time.
    rootWords(root) {
      const known = nmb.wordsCache?.get(root);
      if (known) return known;
      const rects = [];
      nmb.wordsCache?.set(root, rects);
      const scroller = K.nameMarkBuddyScroller(root);
      const clip = scroller ? scroller.getBoundingClientRect() : { left: 0, top: 0, right: innerWidth, bottom: innerHeight };
      const range = document.createRange();
      let seen = 0;
      let looked = 0;
      //: **Only what is drawn counts toward the cap** (INBOX 812: Atlas over the
      //: Ask answer's "You asked:" line). The walk used to count every text node,
      //: and the Ask card holds hundreds that are not on screen (the closed
      //: history list, the idle suggestions) ahead of the answer's own, so the
      //: cap was spent before it got there and the words under the figure read
      //: as 0 (measured: 1986 square px with 51 hidden nodes, 0 with 501). A
      //: hidden subtree is skipped whole, and a node with no words is not one.
      //: **Elements are counted too, and a drawing has no words** (INBOX 1575): the walk asked
      //: `checkVisibility` of every element, however many, and one call over a dashboard's widgets
      //: was 2.2 s at 4x CPU. A picture, a canvas, a frame or a stylesheet holds no line boxes and
      //: is passed without the visibility check; past `nmb.budget.wordsEl` elements the walk ends.
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, {
        acceptNode: (node) => {
          if (node.nodeType !== 1) return NodeFilter.FILTER_ACCEPT;
          looked += 1;
          if (looked > nmb.budget.wordsEl || nmb.budget.noWords.test(node.localName)) return NodeFilter.FILTER_REJECT;
          return typeof node.checkVisibility === "function" && !node.checkVisibility({ contentVisibilityAuto: true }) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
        },
      });
      for (let n = walker.nextNode(); n && seen < 400 && looked <= nmb.budget.wordsEl; n = walker.nextNode()) {
        if (n.nodeType !== 3 || !n.textContent.trim()) continue;
        seen += 1;
        if (n.parentElement?.closest("#nm-buddy")) continue;
        range.selectNodeContents(n);
        for (const r of range.getClientRects()) {
          const left = Math.max(r.left, clip.left);
          const right = Math.min(r.right, clip.right);
          const top = Math.max(r.top, clip.top);
          const bottom = Math.min(r.bottom, clip.bottom);
          if (right > left && bottom > top) rects.push({ left, right, top, bottom });
        }
      }
      nmb.spent();
      return rects;
    },
    //: **Not the pages that are not shown** (INBOX 1560, the owner's lag log:
    //: `nameMarkBuddyBeat` 156 to 1838ms). A popup in a hidden tab page has no box,
    //: and a hidden page keeps its whole list drawn in the document, so the walk
    //: for popups is made over the chrome and the shown page only: the children of
    //: `body`, and of `#app-main` less the pages with `hidden`.
    liveRoots() {
      const roots = [];
      for (const child of document.body.children) {
        if (child.classList.contains("hidden")) continue;
        if (child.id !== "app-main") roots.push(child);
        else for (const page of child.children) if (!page.classList.contains("hidden")) roots.push(page);
      }
      return roots;
    },
    //: **A look reads a page left clean by the frame before it** (INBOX 1587,
    //: 1591, the owner's lag log: `avatars.js TimerHandler:setTimeout 630ms
    //: (forced layout 486ms)` on a Library sub-tab press). One frame and a
    //: timer on was clean only when nothing wrote in between; a page still
    //: filling in (a list drawn in parts, a sub-tab's rows arriving) had, and
    //: the look's first box read laid the whole page out on its own. Written to
    //: since that frame (`pageAt`, the views observer) or inside
    //: `uiSettlingUntil`, it waits one frame more, six at most.
    pageAt: 0,
    //: The same stamp for a write that can move a control: not an editor's own text, nor a count rewritten (`nmbContentWrite`).
    contentAt: 0,
    grewAt: 0, // content added to or removed from the shown page
    //: True while `nameMarkBuddyGo` ends the act it wrote over: the hand-over then makes its change without reading (L-chat-1642).
    goWrote: false,
    //: When the layout hook last ran (`nmb.afterLayout`): the frame had laid out every write before it.
    laidAt: 0,
    //: Written to within the last 100ms (a frame at 4x CPU is 50): a read now would settle it (`nameMarkBuddyBlend`, the pacer).
    //: Not a write the layout hook's frame laid out (companionblend CI flake 2026-12-07): an act ends in that hook, and
    //: a write 60ms before skipped the hop's ease on a clean page, the figure snapping 18 to 21px in one frame.
    written: () => nmb.pageAt > 0 && nmb.pageAt > nmb.laidAt && performance.now() - nmb.pageAt < 100,
    //: `snap` runs instead of `fn` when the page is still being written after the last try: a hand-over
    //: makes its change without reading rather than read a dirty page.
    //: `calm` (ms): also waits out a pointer that moved that recently, and then runs `fn` rather than `snap`
    //: (lagjj-1108: a mood's hand-over, 132 to 248ms of reads at 4x, landed inside a pointer's move and every
    //: pointerout waited behind it, 288 to 504ms).
    //: **`afterCalm` never reads a dirty page** (INBOX 1766, the owner's lag log: `avatars.js TimerHandler:setTimeout
    //: 715ms (forced layout 685ms)` with `input 552ms keydown on body`, typing in a document with a diagram). A look
    //: made after six dirty tries ran anyway (`snap` = `fn`), and a page typing and a diagram redraw keep dirty put
    //: the whole layout into its first box read. Here a dirty page after the tries asks again a quarter second on, for
    //: `rounds` rounds, and then lets this look go: the late timer or the next press asks for another.
    afterCalm(fn, rounds = 4) {
      nmb.afterClean(fn, 6, function nameMarkBuddyPostpone() {
        if (rounds > 1) setTimeout(nmb.afterCalm, 250, fn, rounds - 1);
      });
    },
    //: Read in the frame's own update, after its layout (`nmb.afterLayout`, L-ui-modernisation-367): the timer
    //: after the frame found whatever the app had written since (a list drawn, a tab's classes) and laid it out.
    afterClean(fn, tries = 6, snap = fn, calm = 0) {
      afterFrames(() => {
        //: A page still arriving (`uiSettlingUntil`) is dirty to the end of that window: one timer to its end, not a
        //: frame and two size-observer passes a try (L-chat-1643: 22 of 28 retries a 14-switch run were this).
        const settling = (window.uiSettlingUntil || 0) - performance.now();
        if (settling > 0 && tries > 1) return void setTimeout(nmb.afterClean, settling, fn, tries - 1, snap, calm);
        const frame = performance.now();
        (nmb.afterLayout || setTimeout)(function nameMarkBuddyAfterCleanTask() {
          const dirty = nmb.pageAt > frame || performance.now() < (window.uiSettlingUntil || 0);
          const moving = calm > 0 && Date.now() - nmb.lastInput < calm;
          if ((dirty || moving) && tries > 1) return void nmb.afterClean(fn, tries - 1, snap, calm);
          //: **After the paint, on the layout this hook just saw clean** (the owner's log, 2026-12-22: `ResizeObserverCallback` 498ms, a
          //: key and a press waiting on it). A whole look in the observer's report held the frame back: 1,453ms over eight Library
          //: presses at 6x CPU, 198 in one. Ahead of the app's own timers, so it is still the first to read that layout; a write
          //: that got in first (`pageAt`) asks for the next frame.
          const laid = performance.now();
          const look = function nameMarkBuddyLook() {
            const written = dirty || nmb.pageAt > laid;
            if (written && tries > 1) nmb.afterClean(fn, tries - 1, snap, calm);
            else (written ? snap : fn)();
          };
          if (globalThis.scheduler?.postTask) scheduler.postTask(look, { priority: "user-blocking" });
          else setTimeout(look);
        });
      }, 1);
    },
    //: **A resting cat chooses the window's perches** (INBOX 1674, the owner's blind run: "teleports and
    //: appears and disappears"): the top edge hang and the bottom bar/dock line are on every tab, so a
    //: tab change leaves it in view; a tab's own dock or card is for a short visit it chose
    //: (`nameMarkBuddyWander`), where the tab's own order leads. Which of the two leads is the cat's
    //: temper (`whim`), so it is not always the same one.
    restOrder: (base, whim = 0) => {
      const wide = whim < 0.5 ? ["hang", "bar"] : ["bar", "hang"];
      return [...wide, ...base.filter((kind) => !wide.includes(kind))];
    },
    //: **A tuck behind the bar keeps its whole box off the controls too** (blind test bt-compcomp-1109 20: the 64x92
    //: box sat over the status bar's Agent and Guide buttons, and on Chat over its model chip, though the eyes did not).
    //: Measured by the box, not the visible strip; a bar with no clear stretch still takes the strip's own check.
    rectHits: (x, y, obstacles) => obstacles.some((box) => box.right > x && box.left < x + NMB_W && box.bottom > y && box.top < y + NMB_H),
    //: The window's own hang or bar perch at `NMB_FIT_SCALE`, for a resting cat on a page whose controls fill the
    //: edges at full size; null when none is clear there either.
    windowFit: (tab, obstacles) => {
      const saved = nmb.scale || 1;
      if (saved <= K.NMB_FIT_SCALE + 0.05) return null;
      nmb.fitting = true;
      nmb.scale = K.NMB_FIT_SCALE;
      kst.nmbCoverCache = new Map();
      try {
        nameMarkBuddyIndexReset();
        //: **Sixty tries for each edge, not sixty in all** (perchall 1440x900, CI shard 2: graph, timeline, reminders and
        //: three Library tabs on "dock/float on nothing"): a cat whose temper puts the bar first spent all sixty on the
        //: crowded bottom bar, never reached the hang, and settled on the Chat dock, which a tab change leaves behind.
        const tried = { hang: 0, bar: 0 };
        for (const perch of K.nameMarkBuddyPerches(tab, null, false)) {
          if (perch.kind !== "hang" && perch.kind !== "bar") break;
          if (perch.x < 0 || perch.y < 0 || perch.y + NMB_H > innerHeight + 2) continue;
          if (++tried[perch.kind] > 60) continue;
          if (K.nameMarkBuddyHits(perch.x, perch.y, perch.pose, obstacles, perch.legs)) continue;
          if (K.nameMarkBuddyWordsUnder(perch.x, perch.y, perch.pose, perch.legs) <= K.NMB_WORDS_PX && K.nameMarkBuddyDenseWords(tab, perch.x, perch.y, perch.pose, perch.legs) <= K.NMB_WORDS_PX) return { ...perch, fit: K.NMB_FIT_SCALE };
        }
        return null;
      } finally {
        nmb.scale = saved;
        nmb.fitting = false;
        kst.nmbCoverCache = null;
        nameMarkBuddyIndexReset();
      }
    },
  };

  //: **The companion catalogue, read once** (atlascat-1108 A2; `frontend/companion-catalogue.json`, the one table
  //: the desk companion reads too). Fetched at the first idle decision; a missing file or a failed fetch leaves the
  //: built-in tables above exactly as they are (no retry, no error shown). A property of `nmb`, so it adds no global.
  //: catalogue-begin
  nmb.cat = (() => {
    const st = { tried: false, doc: null, byAct: {}, entry: {}, beats: {}, mood: "content", moodUntil: 0 };
    const pick = (pairs, roll) => {
      let r = roll * pairs.reduce((sum, [, w]) => sum + w, 0);
      for (const [name, w] of pairs) {
        r -= w;
        if (r < 0) return name;
      }
      return pairs[pairs.length - 1][0];
    };
    return {
      state: st,
      load() {
        if (st.tried) return;
        st.tried = true;
        //: **Read and parsed in idle slices** (perfbuddy-1108, P11): the one `answer.json()` of the 99 KB table was
        //: a single 75ms task at 4x CPU on the first idle. The fetch waits for an idle moment (3 s at most), the
        //: text is cut on its lines (one entry each) and parsed 40 entries a slice. Where the answer has no `text`
        //: or the cut does not fit, the whole file is parsed in one go as before.
        const go = () =>
          api("/companion-catalogue.json", { silent: true })
            .then((answer) => (!answer.ok ? Promise.reject(new Error(String(answer.status))) : typeof answer.text === "function" ? answer.text().then((text) => new Promise((done, fail) => nmb.cat.slice(text, done, fail))) : answer.json()))
            .then((doc) => nmb.cat.apply(doc))
            .catch(() => {});
        if (typeof requestIdleCallback === "function") requestIdleCallback(go, { timeout: 3000 });
        else go();
      },
      //: The table's text as a document, 40 entries a slice (`done(doc)`), or `fail` when it is not one.
      slice(text, done, fail) {
        try {
          const lines = text.split("\n");
          const head = lines.indexOf('  "entries": [');
          const tail = lines.lastIndexOf("  ]");
          if (head < 0 || tail < head) return done(JSON.parse(text));
          const doc = JSON.parse(lines.slice(0, head).join("\n") + '\n  "entries": []\n}');
          const entries = [];
          let at = head + 1;
          const step = () => {
            try {
              const to = Math.min(tail, at + 40);
              const part = lines.slice(at, to).join("\n").replace(/,\s*$/, "");
              if (part.trim()) entries.push(...JSON.parse("[" + part + "]"));
              at = to;
              if (at < tail) return void setTimeout(step, 0);
              doc.entries = entries;
              done(doc);
            } catch (error) {
              fail(error);
            }
          };
          step();
        } catch (error) {
          fail(error);
        }
      },
      apply(doc) {
        if (!doc || !Array.isArray(doc.entries)) return;
        st.doc = doc;
        st.byAct = {};
        st.entry = {};
        st.beats = {};
        //: A3: an act built on both sides takes its length (the middle of the desk's range) and weight from the
        //: table; an entry that covers several acts splits its weight among them. A weight of 0 (only an event
        //: starts it) stays 0. A4: the beats that shift the pose, kept for every act built here. A5: the entry itself.
        for (const e of doc.entries) {
          if (e.kind !== "idle_act" || e.app?.s !== "built") continue;
          const names = (e.app.names || []).filter((n) => n.startsWith("acts:") && NAME_MARK_BUDDY_ACTS[n.slice(5)]).map((n) => n.slice(5));
          const shift = (e.beats || []).find((b) => b.shifts);
          for (const act of names) {
            const spec = NAME_MARK_BUDDY_ACTS[act];
            st.entry[act] = e;
            if (shift) st.beats[act] = shift.every;
            if (e.desk?.s !== "built") continue;
            spec.ms = Math.round(((e.seconds[0] + e.seconds[1]) / 2) * 1000);
            if (spec.w > 0) spec.w = e.w / names.length;
            st.byAct[act] = { e, n: names.length };
          }
        }
      },
      //: A4: when, in milliseconds from an act's start, its pose shifts (every 45 to 85 s of a read, a nap's turn over),
      //: so no long act holds one pose past its budget. Empty for an act with no such beat.
      plan(act, ms, rand = Math.random) {
        const every = st.beats[act];
        const out = [];
        if (!every) return out;
        for (let t = 0; ; ) {
          t += (every[0] + rand() * (every[1] - every[0])) * 1000;
          if (t >= ms) return out;
          out.push(Math.round(t));
        }
      },
      arm(act, ms) {
        clearTimeout(nmb.beatTimer);
        nmb.beatTimer = 0;
        const offs = nmb.cat.plan(act, ms);
        let i = 0;
        let last = 0;
        const next = () => {
          if (i >= offs.length) return;
          const at = offs[i++];
          nmb.beatTimer = setTimeout(() => {
            nmb.beatTimer = 0;
            if (nmb.act !== act) return;
            nmb.cat.shift(act);
            next();
          }, at - last);
          last = at;
        };
        next();
      },
      //: The shift itself: a lie-down turns over onto the other side; any other act lifts its arms and takes another variant.
      shift(act) {
        const buddy = document.getElementById("nm-buddy");
        if (!buddy) return;
        if (act === "lie") K.nameMarkBuddyLieDown(buddy, nmb.lieSide === "right" ? "left" : "right");
        else {
          const n = K.NMB_VARIANTS[act] || 0;
          if (n) {
            const v = K.nameMarkBuddyPickVariant(n, nmb.variant?.[act] ?? -1);
            nmb.variant = { ...(nmb.variant || {}), [act]: v };
            buddy.dataset.variant = String(v);
          }
          if (!nameMarkBuddyStill()) nameMarkBuddyLimbs(buddy, "cue", 420);
        }
      },
      //: A5: the part of the day, the mood it holds for 6 to 12 minutes (drawn from the part of the day's), the energy
      //: that moves with it, and the factor an act's mood, energy and day weights make (1 when it is not catalogued).
      phase(hour) {
        for (const [name, [a, b]] of Object.entries(st.doc?.phases || {})) {
          if (a < b ? hour >= a && hour < b : hour >= a || hour < b) return name;
        }
        return "";
      },
      moodAt(phase, roll) {
        return pick(Object.entries(st.doc?.mood_by_phase?.[phase] || { content: 1 }), roll);
      },
      energyOf(mood, phase) {
        const base = st.doc?.energy_by_phase?.[phase] ?? 1;
        return mood === "sleepy" ? 0 : mood === "happy" || mood === "startled" ? Math.min(2, base + 1) : base;
      },
      factor(act, mood, phase) {
        const e = st.entry[act];
        if (!e) return 1;
        return (e.mood?.[mood] ?? 1) * (e.energy?.[nmb.cat.energyOf(mood, phase)] ?? 1) * (e.day?.[phase] ?? 1);
      },
      weigh(act, now, hour, rand = Math.random) {
        if (!st.doc || !st.entry[act]) return 1;
        const phase = nmb.cat.phase(hour);
        if (now >= st.moodUntil) {
          st.mood = nmb.cat.moodAt(phase, rand());
          st.moodUntil = now + (360 + rand() * 360) * 1000;
        }
        return nmb.cat.factor(act, st.mood, phase);
      },
    };
  })();
  //: catalogue-end

  //: The companion's own reading of reduced motion and Avatar animation Off:
  //: no travel and no behaviours, it simply appears where it is going. The
  //: system's own hint stops the travel too (a walk across the screen is the
  //: one motion here that moves something large), and leaves the small
  //: behaviours to the CSS, which calms them like every other face.
  //: **How much it moves, and why** (the owner: "when the companion is
  //: appearing from off screen, it still just appears there. is it because I
  //: have the motion on auto"). It was held still by `data-motion="reduced"`,
  //: which Performance mode's automatic setting also sets on a small machine
  //: or when the system asks for less transparency: a cheap transform-only
  //: walk was taken away with the costly glass. Now its own setting decides
  //: (Appearance > Companion movement, `avatar-buddy-motion`):
  //:   follow  (the default) less motion only when you asked for it, in the
  //:           app's Motion setting or the system's; Performance mode alone
  //:           leaves it moving;
  //:   always  walks, hops and portals whatever else asks;
  //:   fades   no travel: it fades out and in, and does nothing on its own.
  //: Avatar animation off keeps it still. `mode` is "full", "fades" or
  //: "still"; `reason` names why it is not full, for the setting's hint.
  function nameMarkBuddyMotion() {
    const root = document.documentElement;
    let choice = "follow";
    try {
      choice = prefs.get("avatar-buddy-motion", null) || "follow";
    } catch (e) {
      // The default.
    }
    if (root.dataset.avatarMotion === "off") return { mode: "still", reason: "avatar" };
    if (choice === "fades") return { mode: "fades", reason: "setting" };
    //: Why motion is reduced, from the one resolved reading (`MOTION.cause`,
    //: theme-boot.js): "off" is the Motion setting, "os" the system's request;
    //: "perf" alone leaves the companion moving, as the comment above says.
    const why = typeof MOTION === "object" ? MOTION.cause : "";
    //: Always: it moves, and the hint still says what it is overriding, so
    //: a person who forgot choosing it knows why it walks under Off.
    if (choice === "always") return { mode: "full", reason: why === "off" ? "app-ignored" : why === "os" ? "os-ignored" : root.dataset.perf === "on" ? "perf-ignored" : "" };
    if (why === "off") return { mode: "fades", reason: "app" };
    if (why === "os") return { mode: "fades", reason: "os" };
    return { mode: "full", reason: root.dataset.perf === "on" ? "perf-ignored" : "" };
  }
  const NMB_MOTION_WHY = {
    avatar: "Avatar animation is off, so it stays still.",
    setting: "Fades only, as chosen here. It stays on its page and comes over after at least 6 minutes, in a 400ms fade.",
    app: "Fades only: Motion is set to Off in Appearance.",
    os: "Fades only: your system asks for less motion.",
    "perf-ignored": "Performance mode is on, but the companion still moves: it costs very little.",
    "app-ignored": "Always animates, although Motion is set to Off in Appearance.",
    "os-ignored": "Always animates, although your system asks for less motion.",
    "": "",
  };
  //: The page's own motion switch (`data-motion`) also gates its CSS; when it
  //: is on for Performance mode only, or you chose Always, the companion's
  //: gates are lifted by `data-buddy-motion` on the root.
  function nameMarkBuddyMotionApply() {
    const root = document.documentElement;
    const { mode, reason } = nameMarkBuddyMotion();
    if (mode === "full" && root.dataset.motion === "reduced") root.dataset.buddyMotion = "full";
    else delete root.dataset.buddyMotion;
    //: **The system's hint keeps the calm loops** (ledger L741, the owner's call): the sway, breath and glow loops are
    //: `rotate` and `translate` on the compositor, 102 restyles a minute at rest against 120 with every loop stopped
    //: (1,485 with all of them going), so they run under the system's own request and stop under the app's Reduce.
    //: The hop, the giggle and the rig stay stopped; `data-atlas-calm` is read by the CSS gates in 08-consistency.css.
    const calm = root.dataset.motion === "reduced" && root.dataset.avatarMotion !== "off" && typeof MOTION === "object" && MOTION.cause === "os";
    if (calm) root.dataset.atlasCalm = "on";
    else delete root.dataset.atlasCalm;
    const why = document.getElementById("avatar-buddy-motion-why");
    if (why) why.textContent = NMB_MOTION_WHY[reason] || "";
    return mode;
  }
  function nameMarkBuddyStill() {
    return nameMarkBuddyMotion().mode !== "full";
  }
  function nameMarkBuddyNoTravel() {
    return nameMarkBuddyMotion().mode !== "full";
  }

  function nameMarkShade(hex, t) {
    const to = t > 0 ? 0 : 255;
    const k = Math.min(1, Math.abs(t));
    return `#${[1, 3, 5]
      .map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * (1 - k) + to * k).toString(16).padStart(2, "0"))
      .join("")}`;
  }

  //: The body's two colours come from the face it is drawn under: the ground
  //: for the clothes, the head for the hands. Atlas wears its accent.
  function nameMarkBuddyColours(svg) {
    const hex = (value) => (hexRgb.six(value) ? value : null);
    if (svg?.classList.contains("nm-atlas")) {
      const accent = hex(typeof currentAccentHex === "function" ? currentAccentHex() : "") || "#6d5dfc";
      return { coat: nameMarkShade(accent, 0.15), skin: nameMarkShade(accent, -0.55) };
    }
    const coat = hex(svg?.querySelector(":scope > g > rect")?.getAttribute("fill")) || "#4e79a7";
    const skin = hex(svg?.querySelector(".nm-body > :is(rect, circle, ellipse, path)")?.getAttribute("fill")) || "#f1c9a5";
    return { coat, skin };
  }

  //: The body, drawn at 1:1 in the same 64 by 92 box as the whole character,
  //: behind the head. The arms that hold on reach up either side of the head
  //: and only their hands show above it, which is what hanging from an edge
  //: looks like from the front.
  function nameMarkBuddyBody(coat, skin) {
    const ns = "http://www.w3.org/2000/svg";
    const make = (tag, attrs, parent) => {
      const el = document.createElementNS(ns, tag);
      for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, String(value));
      if (parent) parent.appendChild(el);
      return el;
    };
    const deep = nameMarkShade(coat, 0.3);
    const svg = make("svg", {
      class: "nmb-body", viewBox: `0 0 ${NMB_W} ${NMB_H}`, width: NMB_W, height: NMB_H,
      "aria-hidden": "true", focusable: "false",
    });
    const limb = (d, colour, width, parent) =>
      make("path", { d, fill: "none", stroke: colour, "stroke-width": width, "stroke-linecap": "round" }, parent);
    for (const [side, hip, foot] of [["l", 27.5, 26], ["r", 36.5, 38]]) {
      const leg = make("g", { class: `nmb-leg nmb-leg-${side}`, "data-pivot": `${hip} 68` }, svg);
      limb(`M${hip} 68 L${foot} 84.5`, deep, 5.5, leg);
      make("ellipse", { cx: foot + (side === "l" ? -1.5 : 1.5), cy: 86.5, rx: 5.2, ry: 3.2, fill: deep }, leg);
    }
    for (const [side, d, hx] of [["l", "M22 54 C 0 52, -6 16, 6 -6", 6], ["r", "M42 54 C 64 52, 70 16, 58 -6", 58]]) {
      const hold = make("g", { class: `nmb-hold nmb-hold-${side}`, "data-pivot": side === "l" ? "22 54" : "42 54" }, svg);
      limb(d, coat, 5, hold);
      make("circle", { cx: hx, cy: NMB_GRIP + 5 - NMB_DROP, r: 4.4, fill: skin, stroke: deep, "stroke-width": 0.8 }, hold);
    }
    make("rect", { class: "nmb-torso", x: 19, y: 43, width: 26, height: 31, rx: 12, fill: coat, stroke: deep, "stroke-width": 1 }, svg);
    make("ellipse", { cx: 32, cy: 63, rx: 7.5, ry: 6.5, fill: "#ffffff", "fill-opacity": 0.22 }, svg);
    for (const [side, d, hx, hy] of [["l", "M21.5 54 Q 14.5 59.5 13.8 66.5", 13.8, 68.2], ["r", "M42.5 54 Q 49.5 59.5 50.2 66.5", 50.2, 68.2]]) {
      const arm = make("g", { class: `nmb-arm nmb-arm-${side}`, "data-pivot": side === "l" ? "21.5 54" : "42.5 54" }, svg);
      limb(d, coat, 5, arm);
      make("circle", { cx: hx, cy: hy, r: 3.9, fill: skin, stroke: deep, "stroke-width": 0.8 }, arm);
    }
    return svg;
  }

  //: The built-in figure (the character interface's `figure()`): the head
  //: mark over a body in its own two colours, in the companion's 64 by 92
  //: box.
  //: `stage` ("draw", then "cut") readies the picture and gives nothing back (`nameMarkCompose`).
  function nameCharacterFigure(seed, expr = "", stage = "") {
    const own = JSON.stringify(nameMarkOwnFor(seed) || {});
    const draw = () => {
      kst.nameCharacterExpression = expr;
      try {
        return drawCharacter(seed, NMB_W, "figure");
      } finally {
        kst.nameCharacterExpression = "";
      }
    };
    const key = `fig|${seed}|${own}|${nameMarkLookLean() || ""}|${expr}`;
    const face = nameMarkCompose(key, draw, { parts: NM_FIGURE_PARTS, pad: 24, size: NMB_W, height: NMB_H, stage });
    if (!face) return null;
    const figure = document.createElement("span");
    figure.className = "nm-figure nm-live";
    figure.appendChild(face);
    return figure;
  }

  function nameMarkFigure(seed) {
    const figure = document.createElement("span");
    figure.className = "nm-figure";
    const head = document.createElement("span");
    head.className = "nm-buddy-head";
    const live = nameMarkLive(seed, NMB_HEAD);
    head.appendChild(live);
    const { coat, skin } = nameMarkBuddyColours(live.querySelector(".name-mark"));
    const body = nameMarkCompose(`body|${coat}|${skin}`, () => nameMarkBuddyBody(coat, skin), { parts: ".nmb-leg, .nmb-arm, .nmb-hold", pad: 16, size: NMB_W, height: NMB_H });
    figure.append(body, head);
    return figure;
  }
  Object.assign(K, { nameCharacterFigure, nameMarkBuddyMotion, nameMarkBuddyMotionApply, nameMarkBuddyNoTravel, nameMarkBuddyStill, nameMarkFigure, nmb });
  Object.assign(window, { NMB_MOTION_WHY, nameCharacterFigure, nameMarkBuddyMotion, nameMarkBuddyMotionApply, nameMarkBuddyNoTravel, nameMarkBuddyStill, nmb });
})();
