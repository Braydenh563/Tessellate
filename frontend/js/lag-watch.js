// lag-watch.js: the lag log's browser half (the owner, 2026-10-26: "can you
// make the app detect lag spikes or complexity issues ... and then it logs it
// and the cause or when it happened ... so if it happens then I can give you
// the logs?"). Loaded by drag-edge.js (`LAZY_MODULES.dragEdge`) with the other late
// bundles, three seconds after boot; the observers ask for `buffered` entries,
// so a stall during boot is still seen.
//
// What counts as lag, and what is written about it:
// - a frame that kept the page from answering for 200ms or more
//   (`long-animation-frame`, Chromium 123 and the desktop window's WebView2):
//   the scripts that ran in it, by file and function, and how much of it was
//   forced style and layout, which is the usual cause of a stall in a big DOM;
//   `longtask` where that entry type is missing, which names no cause;
// - a click, tap or key that took 300ms or more to paint its answer (`event`
//   timing): which control, and whether the time went in waiting, in the
//   handler or in drawing;
// - a request to this app's server that took 3 seconds or more.
// Each report also carries the view on screen, the last thing pressed (the
// element, never the text typed), the page's element count and the JS heap,
// because "slow" is usually one of those growing.
//
// INBOX 1430 (the owner, 2026-10-28: "so I can just give you the logs"): each
// report also carries the control pressed and how long before, the viewport,
// pixel ratio, cores and device memory (the server adds the notebook's size,
// the version and the build); a stall no script owns is merged into the last
// one instead of logged again; a sampler of `requestAnimationFrame` loops by
// owner reports a loop that costs too much a second; errors are counted by
// message; and `lagSnapshot` is the "why is it heavy" page of the report
// (diag-report.js builds the text).
//
// - a frame that came late while the page was free (`screen`): the window was
//   covered or throttled, or the graphics card was busy. Counted, one line a
//   ten minutes, so it does not read as the app's lag.
//
// Written twice: a WARN line in Settings, Logs at once, and a batch every 10
// seconds to POST /logs/lag, which keeps them in `<data dir>/logs/lag.log`
// (core/lagwatch.py) across restarts. Nothing is sent anywhere but this app's
// own server. A hidden page reports nothing: a background tab's timers are
// throttled, and its "lag" is the browser's choice, not the app's.

//: The report's two files, as one lazy module (lazy-entries.js is a boot script and at its budget).
(() => {
  LAZY_MODULES.diagnostics = ["/js/lag-watch.js", "/js/diag-report.js"];

  const LAG = { queue: [], timer: 0, lastInput: "", lastInputAt: 0, lastAt: {}, bare: {}, byCause: new Map(), recent: [], errors: new Map(), screen: { n: 0, ms: 0, at: 0 } };
  //: The frame sampler: a loop that spends more than `LAG_RAF_BUDGET_MS` of
  //: every second for `LAG_RAF_SECONDS` seconds running is reported once.
  const LAG_RAF_BUDGET_MS = 120;
  const LAG_RAF_SECONDS = 3;
  const LAG_RECENT_MS = 5 * 60 * 1000;
  //: A frame callback this slow is kept (owner, start, ms) so a long-frame row can name it (`LAG_RAF.at`).
  const LAG_RAF = { on: true, slowMs: 4, slow: [], fns: new WeakMap(), src: new Map(), srcN: 0,
    bucket: new Map(), hot: new Map(), owners: new Map(), asked: new Map(), second: 0 };
  //: The reporter's floors are the lag budget's (scratchpad/ui-sweeps/lagbudget.js: a press answers in
  //: 100 ms, no frame blocks over 50 ms), so a budget miss is a log row, not silence (L-general-517;
  //: they were 300 and a 200 ms frame, `tests/test_lag_thresholds_517.py` pins the pair).
  const LAG_FRAME_MS = 200;
  const LAG_BLOCK_MS = 50;
  const LAG_INPUT_MS = 100;
  const LAG_REQUEST_MS = 3000;

  function lagView() {
    return prefs.get("activeTab", null) || "notes";
  }

  //: `button#ask-btn.primary`: enough to find the control, no text content. With no id of its
  //: own it is named by the nearest one above it (`button.small in #dash-grid`), and a text node
  //: by its parent: 15 dashboard rows read "pointerover on " (audit 1031 PF9).
  function lagTarget(el) {
    if (el && el.nodeType !== 1) el = el.parentElement;
    if (!el || !el.tagName) return "an element that has gone";
    const cls = typeof el.className === "string" ? el.className.trim().split(/\s+/).slice(0, 2).join(".") : "";
    const home = el.id ? null : el.parentElement?.closest("[id]");
    return `${el.tagName.toLowerCase()}${el.id ? "#" + el.id : ""}${cls ? "." + cls : ""}${home ? " in #" + home.id : ""}`.slice(0, 80);
  }

  //: **The companion's state in its own rows** (L-ui-modernisation-390): a log showed `atlasTailFrame` at 37 to 56 calls a
  //: second and 78 animations on `#nm-buddy` at idle, and nothing said which class or tail state held the loop open.
  function lagBuddy() {
    //: Optional call: the node harnesses that run this file give it a document with no lookup.
    const buddy = document.getElementById?.("nm-buddy");
    if (!buddy) return "";
    const tail = buddy.matches("[data-atl-tail]") ? buddy : buddy.querySelector("[data-atl-tail]");
    const cls = [...buddy.classList].filter((c) => c.startsWith("nmb-")).slice(0, 6).join(".");
    return `; companion: ${cls || "plain"}, tail ${tail?.dataset.atlTail || "none"}`;
  }

  //: **A browser extension is not the app** (L-ui-modernisation-404): the owner's trace held an extension's
  //: `handlePointerOver` (30 to 50 ms a hover) and an ad blocker's `run` (52 to 68 ms a click) inside rows the
  //: log called the app's own time. A script from an extension's origin is named as one.
  const LAG_EXT = /^(?:chrome|moz|safari-web)-extension:\/\//;
  function lagIsExtension(url) {
    return LAG_EXT.test(String(url || ""));
  }

  //: A bundle is named by its first file too: "bundle.js" is every lazy surface (the owner's log, 2026-12-22).
  function lagFile(url) {
    const [path, query = ""] = String(url || "").split("?");
    const file = path.split("/").pop() || "inline";
    return file === "bundle.js" ? `${file}[${/(?:^|&)f=([^,&]+)/.exec(query)?.[1] || "?"}]` : file;
  }

  //: The scripts that ran in a long frame, longest first: "documents.js
  //: docRender 412ms (layout 120ms)".
  function lagScriptCause(scripts, frame) {
    return [...(scripts || [])]
      .sort((a, b) => b.duration - a.duration)
      .slice(0, 3)
      .map((s) => {
        if (lagIsExtension(s.sourceURL)) return `a browser extension ${Math.round(s.duration)}ms`;
        //: A callback with no name of its own is placed by its character in that file.
        const name = s.sourceFunctionName || `${s.invoker || s.invokerType || "?"}${s.sourceCharPosition > 0 ? `@${s.sourceCharPosition}` : ""}`;
        const layout = s.forcedStyleAndLayoutDuration >= 20 ? ` (forced layout ${Math.round(s.forcedStyleAndLayoutDuration)}ms)` : "";
        //: The sampler's own wrapper runs every animation callback, so LoAF names this file for
        //: them: say what they are and which loop cost most this second.
        //: Better still, the callback that ran inside this script's own window (`LAG_RAF.at`).
        const wrapped = lagFile(s.sourceURL) === "lag-watch.js";
        const ran = wrapped ? LAG_RAF.at(s.startTime, s.startTime + s.duration) : null;
        const file = ran ? ran.owner : wrapped ? `animation loops (top: ${lagRafTop()})` : `${lagFile(s.sourceURL)} ${name}`;
        return `${file} ${Math.round(ran ? ran.ms : s.duration)}ms${layout}${lagApiWho(name, frame)}`;
      })
      .join("; ");
  }

  //: `Response.json.then` is how LoAF names the continuation of `apiJson`'s caller.
  //: Each answer is stamped with its path and the first script that asked.
  const LAG_API = [];

  //: A wrapper around `apiJson` is not the caller. whiteboard-history.js installs `window.apiJson
  //: = async (...) =>`, which V8 names "window.apiJson", so every call read as that file (INBOX
  //: 1667): a frame whose function ends in apiJson is skipped, whatever its prefix.
  lagApi.skip = /lag-watch\.js|at (?:async )?(?:[\w$]+\.)*apiJson /;

  //: One stack per path, then one call in 16 (L-general-517: a stack a request is 14 us at 1x on the
  //: boot's 40 reads); the owner of a path is stable, a stale one is a label, not a cost.
  const LAG_API_WHO = new Map();
  function lagApi(path) {
    const key = String(path).split("?")[0];
    let who = LAG_API_WHO.get(key);
    if (who === undefined || LAG_API.length % 16 === 15) {
      Error.stackTraceLimit = 8;
      who = lagStackOwner(new Error().stack, lagApi.skip);
      Error.stackTraceLimit = 10;
      if (LAG_API_WHO.size < 200) LAG_API_WHO.set(key, who);
    }
    return (data) => {
      LAG_API.push({ t: performance.now(), label: `${String(path).split("?")[0]} from ${who}` });
      if (LAG_API.length > 24) LAG_API.shift();
      return data;
    };
  }

  function lagApiWho(name, frame) {
    if (!/Response\.json\.then/.test(name)) return "";
    const seen = new Set(LAG_API.filter((a) => a.t >= frame.startTime && a.t <= frame.startTime + frame.duration).map((a) => a.label));
    return seen.size ? ` [apiJson ${[...seen].slice(0, 3).join(", ")}]` : "";
  }

  function lagNote(kind, ms, cause, extra = {}) {
    if (document.hidden) return;
    const now = Date.now();
    //: One report a kind per half second: a stall that spans several frames is
    //: one event to a person, and a flood would push the rest out of the log.
    if (now - (LAG.lastAt[kind] || 0) < 500) return;
    LAG.lastAt[kind] = now;
    LAG.recent.push({ at: now, kind, ms: Math.round(ms), cause: cause || "" });
    //: The same cause inside a minute is one row with a count and the worst time.
    const same = cause && LAG.byCause.get(`${kind}|${cause}`);
    if (same && LAG.queue.includes(same) && now - same.t < 60000) {
      same.n += 1;
      same.ms = Math.max(same.ms, Math.round(ms));
      return;
    }
    while (LAG.recent.length > 100 || (LAG.recent[0] && now - LAG.recent[0].at > LAG_RECENT_MS)) LAG.recent.shift();
    //: A stall no script owns names nothing, so a run of them is one report
    //: with a count and the worst time, not a line each.
    const bare = !cause && LAG.bare[kind];
    if (bare && LAG.queue.includes(bare) && now - bare.t < 10000) {
      bare.n += 1;
      bare.ms = Math.max(bare.ms, Math.round(ms));
      return;
    }
    const event = {
      at: new Date().toISOString(),
      kind,
      ms: Math.round(ms),
      view: lagView(),
      cause: cause || "no script attributed",
      input: LAG.lastInput,
      input_ago_ms: LAG.lastInput ? now - LAG.lastInputAt : null,
      nodes: document.getElementsByTagName("*").length,
      heap_mb: performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1048576) : null,
      vp: `${innerWidth}x${innerHeight}`,
      dpr: window.devicePixelRatio || 1,
      cores: navigator.hardwareConcurrency || null,
      mem_gb: navigator.deviceMemory || null,
      //: A sweep that throttles the CPU sets `window.lagThrottled` to the rate, so its rows do not read
      //: as a real lag day.
      visibility: document.visibilityState,
      throttled: window.lagThrottled || 0,
      n: 1,
      ...extra,
    };
    event.t = now;
    if (cause) {
      //: An input's split (L264).
      recordBrowserLog("WARN", [`Lag: ${kind} ${event.ms}ms on ${event.view}: ${event.cause}${event.run_ms >= 0 ? ` (wait/run/after the handlers ${event.wait_ms}/${event.run_ms}/${event.after_ms}ms)` : ""}${event.server_ms >= 0 ? ` (queued/server/read ${event.queued_ms}/${event.server_ms}/${event.read_ms}ms)` : ""}`]);
      LAG.byCause.set(`${kind}|${cause}`, event);
      if (LAG.byCause.size > 40) LAG.byCause.delete(LAG.byCause.keys().next().value);
    } else {
      LAG.bare[kind] = event;
    }
    LAG.queue.push(event);
    if (LAG.queue.length > 20) LAG.queue.shift();
    if (!LAG.timer) LAG.timer = setTimeout(lagFlush, 10000);
  }

  function lagFlush() {
    LAG.timer = 0;
    const events = LAG.queue.splice(0, 20).map(({ t, ...rest }) => rest);
    if (!events.length) return Promise.resolve();
    //: `readOnly`: a lag report is not a notebook write, so it neither empties the read cache nor
    //: tells the dashboard and other windows something changed (L-general-504).
    return api("/logs/lag", { method: "POST", body: JSON.stringify({ events }), readOnly: true }).catch(() => {});
  }

  //: **A late frame is not always a busy page** (the owner's log, 2026-12-22: 600 to 1229 ms on every surface, nobody
  //: touching the app). The entry counts from the task that asked for a frame until it was drawn. Held back 800 ms by
  //: the browser with the page asleep it reads 814 ms, blocked 0, no script: a covered or throttled window, a screen
  //: capture or a busy graphics card. How long the page only waited, or 0 when it was busy.
  function lagScreenWait(e) {
    const before = e.renderStart - e.startTime;
    const free = !e.scripts?.length && e.blockingDuration < LAG_BLOCK_MS && before > e.duration / 2;
    return free ? Math.round(before) : 0;
  }

  //: One line at most every ten minutes, with how many there were: the screen's own pace, not the app's lag.
  function lagScreenLate(ms) {
    const seen = LAG.screen;
    seen.n += 1;
    seen.ms = Math.max(seen.ms, ms);
    if (Date.now() - seen.at < 600000) return;
    lagNote("screen", seen.ms, `the screen was late and the page was free (a covered or throttled window, a screen capture or a busy graphics card)${lagBuddy()}`, { times: seen.n });
    LAG.screen = { n: 0, ms: 0, at: Date.now() };
  }

  function lagFrame(e) {
    if (e.duration < LAG_FRAME_MS && !(e.blockingDuration >= LAG_BLOCK_MS)) return;
    if (lagScreenWait(e)) return lagScreenLate(Math.round(e.duration));
    const layout = e.styleAndLayoutStart ? e.startTime + e.duration - e.styleAndLayoutStart : 0;
    const cause = lagScriptCause(e.scripts, e) || (layout >= 50 ? "style and layout" : "") || lagFrameWhy(e);
    lagNote("frame", e.duration, cause && cause + lagBuddy(), { blocking_ms: Math.round(e.blockingDuration || 0), layout_ms: Math.round(layout) });
  }

  //: What a frame no script owns can still say. `longtask` names its container (an iframe, the
  //: page); a long animation frame says how long rendering ran after its scripts. 53 of 304 frame
  //: rows said "no script attributed", every one over 4 s among them (audit 1031 PF9).
  function lagFrameWhy(e) {
    const who = [...(e.attribution || [])].map((a) => [a.containerType, a.containerName || a.containerSrc || a.containerId].filter(Boolean).join(" ")).filter(Boolean);
    if (who.length) return `page task in ${who.slice(0, 2).join(", ")}`;
    if (!e.renderStart) return "";
    const paint = Math.round(e.startTime + e.duration - e.renderStart);
    const before = Math.round(e.duration) - paint;
    if (before <= paint) return `rendering and painting ${paint}ms after the scripts`;
    //: **What "script with no source file" was** (INBOX 1575: 1,340 ms on the dashboard, 256 to 458 ms
    //: after boot). A frame's `scripts` lists only the ones that ran 5ms or more, and nothing else the
    //: page does between two renders is a script: traced at 4x CPU on a 2,000-note notebook, these frames
    //: were style and layout the browser ran on its own (a hit test for a pointer event on a page whose
    //: tab had just flipped: 327 ms in one `UpdateLayoutTree`, no script), or, in the first seconds,
    //: parsing and compiling the page's own scripts (`ParseHTML` 246 ms); one 522 ms task left no trace
    //: event at all (a collection or the machine's load). The row says which it most likely was.
    const input = e.firstUIEventTimestamp;
    const owner =
      e.startTime < 8000
        ? "the page loading: parsing, compiling, style and layout"
        : input > 0 && input >= e.startTime && input <= e.startTime + e.duration
          ? "an input event waiting on style and layout"
          : "the browser's own style, layout or garbage collection";
    return `${before}ms before rendering with no script over 5ms in it (${owner}), then ${paint}ms rendering`;
  }

  //: Hover events on an element the page has already replaced are the frame row's own delay seen again
  //: (13 of 46 rows in one walk, audit 2026-12-06 perf #11), so they are not logged twice.
  const LAG_HOVER_RUN_MS = 16;
  const LAG_HOVER = new Set(["pointerout", "pointerleave", "pointerover", "pointerenter", "mouseout", "mouseover"]);
  //: What the long frames that overlap the span after an input's handlers say of it: extension scripts, or a late screen.
  function lagInputExtension(from, to) {
    let ms = 0;
    let wait = 0;
    for (const f of performance.getEntriesByType?.("long-animation-frame") || []) {
      if (f.startTime > to || f.startTime + f.duration < from) continue;
      for (const s of f.scripts || []) if (lagIsExtension(s.sourceURL)) ms += s.duration;
      wait += lagScreenWait(f);
    }
    if (ms >= 1) return `a browser extension ran ${Math.round(ms)}ms of it`;
    return wait ? `the page was free for ${wait}ms of it, waiting for the screen` : "";
  }

  function lagInput(e) {
    if (e.duration < LAG_INPUT_MS) return;
    if (LAG_HOVER.has(e.name) && lagTarget(e.target) === "an element that has gone") return;
    //: A hover whose handlers ran no work of their own waited on a frame that has its own row
    //: (L-general-440: `pointerout` on #whiteboard-container 352 ms, 9 of them its handlers).
    if (LAG_HOVER.has(e.name) && e.processingEnd - e.processingStart < LAG_HOVER_RUN_MS) return;
    const end = e.startTime + e.duration;
    const ext = lagInputExtension(e.processingEnd, end);
    lagNote("input", e.duration, `${e.name || "input"} on ${lagTarget(e.target)}${ext ? `; ${ext}` : ""}`, {
      wait_ms: Math.round(e.processingStart - e.startTime),
      run_ms: Math.round(e.processingEnd - e.processingStart),
      //: Not paint: extension scripts, garbage collection and other tasks land here too.
      after_ms: Math.round(end - e.processingEnd),
    });
  }

  function lagRequest(e) {
    const fetched = e.initiatorType === "fetch" || e.initiatorType === "xmlhttprequest";
    //: The long-lived streams (chat, logs, events) and the long-poll the
    //: server holds open (`/auth/lan-watch`, 25 s a turn) are slow by design.
    if (!fetched || e.duration < LAG_REQUEST_MS || /\/stream\b|\/events\b|\/lan-watch\b/.test(e.name)) return;
    //: The parameter names, never their values (a query can be note text):
    //: `/insights/day?refine` is the model's rewording, asked after the page
    //: painted the plain `/insights/day` (INBOX 1848 c read one as the other).
    const url = new URL(e.name, location.href);
    const names = [...new Set(url.searchParams.keys())].join("&");
    lagNote("request", e.duration, names ? `${url.pathname}?${names}` : url.pathname, lagRequestSplit(e));
  }

  //: **Where a slow request's time went** (lane LG, the owner's Windows log: `request 3115ms
  //: /utilities/units`, a handler that answers in milliseconds here). `queued` is the browser's
  //: own wait for a connection (six to a host), `server` the wait for the first byte, `read` the
  //: body; a request with no timing detail says nothing rather than zeros.
  function lagRequestSplit(e) {
    if (!(e.requestStart > 0) || !(e.responseStart > 0)) return {};
    return {
      queued_ms: Math.round(e.requestStart - e.startTime),
      server_ms: Math.round(e.responseStart - e.requestStart),
      read_ms: Math.round(Math.max(0, e.responseEnd - e.responseStart)),
    };
  }

  function lagObserve(type, handle, options = {}) {
    if (!PerformanceObserver.supportedEntryTypes?.includes(type)) return false;
    new PerformanceObserver((list) => list.getEntries().forEach(handle)).observe({ type, buffered: true, ...options });
    return true;
  }

  //: The first stack line outside this file: "atlas-motion.js tick".
  function lagStackOwner(stack, skip) {
    for (const line of String(stack).split("\n").slice(1)) {
      if (skip ? skip.test(line) : line.includes("lag-watch.js")) continue;
      const m = line.match(/at (?:(\S+) \()?[^\s()]*?([^/\s()]+\.js)[?:\d]/);
      if (m) return m[1] ? `${m[2]} ${m[1].replace(/^.*\./, "")}` : m[2];
    }
    return "unknown";
  }

  //: **A fresh closure is known by its source** (audit 1102 DX1): CodeMirror asks for a frame
  //: with a new arrow on every key, and a stack per arrow was 14 us at 1x, 1.3 ms of a key at
  //: 4x in the long-document probe. A short source seen before takes its owner; one call in 32
  //: still takes the stack, and a source two files share (the owners differ) is marked "" and
  //: takes the stack every time from then on. A long source is keyed by its length, head and
  //: tail (L-graph-37: the graph's draw and the avatars' eye-follow took a stack a move, 46 ms
  //: self of the 2,000-note hover profile at 4x).
  function lagRafOwner(fn) {
    let owner = LAG_RAF.fns.get(fn);
    if (owner) return owner;
    let src = fn instanceof Function ? Function.prototype.toString.call(fn) : "";
    if (src.length > 160) src = `${src.length}:${src.slice(0, 80)}${src.slice(-80)}`;
    const kept = src ? LAG_RAF.src.get(src) : "";
    LAG_RAF.srcN = (LAG_RAF.srcN + 1) % 32;
    if (kept && LAG_RAF.srcN) owner = kept;
    else {
      const limit = Error.stackTraceLimit;
      Error.stackTraceLimit = 5;
      const { stack } = new Error();
      owner = lagStackOwner(stack);
      lagAsked(owner, stack);
      Error.stackTraceLimit = limit;
      if (kept === undefined && LAG_RAF.src.size < 500) LAG_RAF.src.set(src, owner);
      else if (kept && kept !== owner) LAG_RAF.src.set(src, "");
    }
    if (fn instanceof Function) LAG_RAF.fns.set(fn, owner);
    return owner;
  }

  //: **Who asked the loop's owner for its frame** (L-general-6359): "gcRequestDraw 42 calls/s" is one door for sixty
  //: callers. The next function up the stack is counted wherever a stack is taken anyway (one call in 32).
  function lagAsked(owner, stack) {
    const names = String(stack).split("\n").map((line) => line.match(/at (?:\S+\.)?([\w$]+) \(/)?.[1]);
    const by = names[names.indexOf(owner.split(" ")[1]) + 1];
    if (!by || !owner.includes(" ")) return;
    if (!LAG_RAF.asked.has(owner)) LAG_RAF.asked.set(owner, new Map());
    const callers = LAG_RAF.asked.get(owner);
    callers.set(by, (callers.get(by) || 0) + 1);
  }

  //: The end of a frame loop's row: who asked most since the last row, and whether anyone was using the page. The row
  //: is written for a pan as for a page left alone, and only the second is a loop to stop.
  function lagRafWhy(owner) {
    const by = [...(LAG_RAF.asked.get(owner) || [])].sort((a, b) => b[1] - a[1])[0];
    LAG_RAF.asked.delete(owner);
    const quiet = Math.floor((Date.now() - LAG_IDLE.inputAt) / 1000);
    return `${by ? `, asked by ${by[0]}` : ""}, ${quiet >= LAG_RAF_SECONDS ? `no input for ${quiet} s` : "in use"}`;
  }

  //: Keeps the last few slow callbacks; the ring is bounded, so a busy loop costs no memory.
  LAG_RAF.note = (owner, t0, ms) => {
    LAG_RAF.slow.push({ owner, t0, ms });
    if (LAG_RAF.slow.length > 16) LAG_RAF.slow.shift();
  };

  //: The slowest kept callback that started inside [from, to]: what the wrapper's LoAF row stands for
  //: (it showed `FrameRequestCallback @lag-watch.js`, the wrapper's own name, for every loop).
  LAG_RAF.at = (from, to) => {
    let best = null;
    for (const r of LAG_RAF.slow) if (r.t0 >= from - 1 && r.t0 <= to + 1 && (!best || r.ms > best.ms)) best = r;
    return best;
  };

  function lagRafTop() {
    let top = "none";
    let most = 0;
    for (const [owner, s] of LAG_RAF.bucket) if (s.ms > most) [top, most] = [owner, s.ms];
    return top;
  }

  function lagRafClose(now = performance.now()) {
    for (const [owner, s] of LAG_RAF.bucket) {
      if (s.ms < LAG_RAF_BUDGET_MS) {
        LAG_RAF.hot.delete(owner);
        continue;
      }
      const seconds = (LAG_RAF.hot.get(owner) || 0) + 1;
      LAG_RAF.hot.set(owner, seconds);
      if (seconds >= LAG_RAF_SECONDS) {
        LAG_RAF.hot.delete(owner);
        lagNote("raf", s.ms, `${owner} ${s.n} calls/s, ${(s.ms / s.n).toFixed(1)}ms each (${Math.round(s.ms)}ms of every second)${lagRafWhy(owner)}${lagBuddy()}`);
      }
    }
    LAG_RAF.bucket.clear();
    LAG_RAF.second = now;
  }

  //: Wrapped once. Off, the wrapper hands the callback straight on: the cost
  //: of the switch is one boolean read a call.
  function lagRafInstall() {
    const native = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = (cb) => {
      if (!LAG_RAF.on) return native(cb);
      const owner = lagRafOwner(cb);
      return native((t) => {
        const t0 = performance.now();
        try {
          cb(t);
        } finally {
          const ms = performance.now() - t0;
          if (ms >= LAG_RAF.slowMs) LAG_RAF.note(owner, t0, ms);
          const s = LAG_RAF.bucket.get(owner) || { n: 0, ms: 0 };
          s.n += 1;
          s.ms += ms;
          LAG_RAF.bucket.set(owner, s);
          const all = LAG_RAF.owners.get(owner) || { n: 0, ms: 0, max: 0 };
          all.n += 1;
          all.ms += ms;
          if (ms > all.max) all.max = ms;
          LAG_RAF.owners.set(owner, all);
        }
      });
    };
    //: **The second closes on a 1 s timer** (owner decision Q10), not on the first callback after it: the wrapper then
    //: does its counting and nothing else, and a second with no frame at all is closed too. Idle when the sampler is off.
    const tick = () => {
      LAG_IDLE.second(LAG_RAF.bucket);
      if (LAG_RAF.on) lagRafClose();
      (LAG_IDLE.timers?.st || setTimeout)(tick, 1000);
    };
    setTimeout(tick, 1000);
  }

  //: **Idle cost, named** (L-ui-modernisation-240: Atlas's idle main thread sat at about 310 ms a second in some runs and
  //: 100 to 150 in others, and no quiet run, nor 4x CPU with every core busy, showed what flips it). A page cannot read
  //: its own CPU, but it can read what is left: one idle callback per idle period sums the time the browser offered
  //: (`timeRemaining`), and a second's busy time is what is missing from 1000. It runs only after `LAG_IDLE.quiet` ms
  //: with no input and while the page is shown. Over `LAG_IDLE.budget` ms a second for `LAG_IDLE.seconds` seconds it
  //: reports what ran in that spell: the frame loops by owner (the sampler), the timers by owner (wrapped only while a
  //: spell lasts, so a quiet page pays nothing for them), and the animations running, by the element that holds them.
  const LAG_IDLE = { quiet: 10000, budget: 100, seconds: 10, inputAt: Date.now(), on: false, free: 0, busy: [], raf: new Map(), timers: null };
  //: **One idle callback per beat, not one per idle period** (audit 2026-12-06 perf #15: 4,556 callbacks in 60 s, 76 a
  //: second, the page never slept). A whole idle period (50 ms) offered is a free page. A shorter one is cut by the next
  //: frame or timer, not by work: read as busy, a page at rest was 144 ms a second (9 of real task time) and a light
  //: 60-frame loop 720 (90), the owner's "400 ms on every page". So the next 100 ms of idle periods are summed instead.
  Object.assign(LAG_IDLE, { last: null, armed: false, seen: null });
  LAG_IDLE.arm = () => {
    if (!LAG_IDLE.on || LAG_IDLE.armed) return;
    LAG_IDLE.armed = true;
    requestIdleCallback(LAG_IDLE.loop);
  };
  LAG_IDLE.loop = (deadline) => {
    const I = LAG_IDLE;
    I.armed = false;
    if (!I.on) return void (I.seen = null);
    const now = performance.now();
    const left = Math.min(50, deadline.timeRemaining());
    const span = I.seen ? now - I.seen.at : 0;
    if (I.seen ? span < 100 : left < 45) {
      I.seen ||= { at: now, free: 0 };
      I.seen.free += left;
      return I.arm();
    }
    const share = I.seen ? Math.min(1, I.seen.free / span) : 1;
    I.free += share * (I.last !== null ? Math.min(now - I.last, 2 * I.beatMs) : 0);
    I.last = now;
    I.seen = null;
  };
  //: **A second cross-check** (L463 report: 986 to 1000 ms a second every time, while the same page measured 4 to 30 ms of
  //: real task time under DevTools): idle callbacks that a browser withholds (an occluded or unfocused window, a throttled
  //: renderer) read as a saturated main thread. A 50 ms timer chain tells the two apart, because a thread that is really
  //: busy runs it late: its summed lateness is the blocked time it could see. A second counts as busy only when both agree.
  LAG_IDLE.late = 0;
  //: Hidden pages stop the chain (the next second restarts it); a visible idle page beats every 250 ms (100 before L-general-517: ten timer tasks a second on a page doing nothing), not 50.
  LAG_IDLE.beatMs = 250;
  LAG_IDLE.beat = (due) => {
    const I = LAG_IDLE;
    if (!I.on || document.hidden) return;
    const now = performance.now();
    if (due) I.late += Math.max(0, now - due);
    I.arm();
    const next = now + I.beatMs;
    (I.timers?.st || setTimeout)(() => I.beat(next), I.beatMs);
  };
  //: Each second, from the sampler's tick: start or stop the idle loop, and count the seconds over budget.
  LAG_IDLE.second = (bucket) => {
    const I = LAG_IDLE;
    const idle = !document.hidden && Date.now() - I.inputAt >= I.quiet && "requestIdleCallback" in globalThis;
    if (!idle || !I.on) {
      I.end();
      if (idle) (I.on = true), (I.free = 0), (I.late = 0), (I.seen = null), (I.last = performance.now()), I.arm(), I.beat(0);
      return;
    }
    let busy = Math.max(0, 1000 - I.free);
    const late = I.late;
    I.free = 0;
    I.late = 0;
    // The timers ran on time, so the thread was free and the missing idle callbacks were withheld, not spent.
    if (busy >= 5 * I.budget && late < I.budget) busy = 0;
    if (busy < I.budget) return void I.end(true);
    I.busy.push(busy);
    for (const [owner, s] of bucket) I.raf.set(owner, (I.raf.get(owner) || 0) + s.ms);
    I.wrap(true);
    if (I.busy.length < I.seconds) return;
    const ms = I.busy.reduce((a, b) => a + b, 0) / I.busy.length;
    lagNote("idle", ms, `main thread ${Math.round(ms)} ms/s for ${I.busy.length} s with no input; frame loops: ${I.top(I.raf)}; timers: ${I.top(I.timers?.by)}; animations: ${I.anims()}${lagBuddy()}`);
    I.end(true);
  };
  //: The spell ends: its counts go, the timers are handed back. `keep` leaves the idle loop running.
  LAG_IDLE.end = (keep) => {
    const I = LAG_IDLE;
    I.busy = [];
    I.raf.clear();
    I.wrap(false);
    if (!keep) I.on = false;
  };
  LAG_IDLE.top = (by) => [...(by || [])].sort((a, b) => b[1].ms - a[1].ms || 0).slice(0, 3).map(([o, s]) => `${o} ${Math.round(s.ms ?? s)}ms${s.n ? ` x${s.n}` : ""}`).join(", ") || "none";
  //: The running animations by their element's nearest id (the companion's are under `#nm-buddy`), most first.
  LAG_IDLE.anims = () => {
    const by = new Map();
    for (const a of document.getAnimations?.() || []) {
      if (a.playState !== "running") continue;
      const el = a.effect?.target;
      const home = el?.closest?.("[id]");
      const key = home ? `#${home.id}` : el?.tagName?.toLowerCase() || "document";
      by.set(key, (by.get(key) || 0) + 1);
    }
    return [...by].sort((a, b) => b[1] - a[1]).slice(0, 3).map(([k, n]) => `${k} ${n}`).join(", ") || "none";
  };
  //: Timers by owner while a spell lasts: a chain of timeouts asks again on each run, so it is caught on its next one.
  LAG_IDLE.wrap = (on) => {
    const I = LAG_IDLE;
    if (on && !I.timers) {
      I.timers = { st: window.setTimeout, si: window.setInterval, by: new Map() };
      const by = I.timers.by;
      const wrap = (native) => (fn, ms, ...rest) => {
        if (typeof fn !== "function") return native(fn, ms, ...rest);
        const owner = lagRafOwner(fn);
        const timed = (...args) => {
          const t0 = performance.now();
          try {
            return fn(...args);
          } finally {
            const s = by.get(owner) || { n: 0, ms: 0 };
            s.n += 1;
            s.ms += performance.now() - t0;
            by.set(owner, s);
          }
        };
        //: Keeps the callback's name, which a wrapper under this one reads to know whose timer it is.
        Object.defineProperty(timed, "name", { value: fn.name });
        return native(timed, ms, ...rest);
      };
      I.timers.wst = window.setTimeout = wrap(I.timers.st);
      I.timers.wsi = window.setInterval = wrap(I.timers.si);
    } else if (!on && I.timers) {
      //: Only its own wrapper is taken off: a wrapper put on over it since (a measure's spy) stays, and so does this one under it.
      if (window.setTimeout === I.timers.wst) window.setTimeout = I.timers.st;
      if (window.setInterval === I.timers.wsi) window.setInterval = I.timers.si;
      I.timers = null;
    }
  };

  //: Errors by message and first frame, counted: a loop that throws sixty times
  //: a second is one line with a count, and the table stops growing at 60.
  function lagNoteError(message, stack) {
    const text = String(message || "").slice(0, 300);
    const key = `${text}|${String(stack || "").split("\n").slice(0, 2).join("|")}`.slice(0, 500);
    const known = LAG.errors.get(key);
    if (known) {
      known.n += 1;
      known.last = Date.now();
      return;
    }
    if (LAG.errors.size >= 60) return;
    LAG.errors.set(key, { n: 1, first: Date.now(), last: Date.now(), view: lagView(), message: text, stack: String(stack || "").slice(0, 1200) });
  }

  function lagErrorsStart() {
    //: What went wrong before this file loaded, from app.js's own record.
    for (const r of typeof browserLogs === "undefined" ? [] : browserLogs) {
      if (r.level === "ERROR") lagNoteError(r.message.slice(0, 200), r.message);
    }
    window.addEventListener("error", (e) => e.filename && lagNoteError(e.message, e.error?.stack || `${e.filename}:${e.lineno}`));
    window.addEventListener("unhandledrejection", (e) => e.reason?.isStale || lagNoteError(`Unhandled rejection: ${e.reason?.message || e.reason}`, e.reason?.stack));
    const original = console.error;
    console.error = (...parts) => {
      const stack = parts.find((p) => p?.stack)?.stack || new Error().stack;
      lagNoteError(parts.map(recordBrowserLog.text).join(" "), stack.split("\n").filter((l) => !l.includes("lag-watch.js")).join("\n"));
      original(...parts);
    };
  }

  //: The "why is it heavy" page of the report, on demand: how many elements,
  //: which hold the most children, the worst stalls of the last five minutes,
  //: the ten most expensive animation loops and the heap.
  function lagSnapshot() {
    const all = document.getElementsByTagName("*");
    const wide = [];
    for (const el of all) {
      if (el.childElementCount >= 100 && el.tagName !== "HEAD") wide.push([el.childElementCount, lagTarget(el)]);
    }
    wide.sort((a, b) => b[0] - a[0]);
    const cutoff = Date.now() - LAG_RECENT_MS;
    const owners = [...LAG_RAF.owners].sort((a, b) => b[1].ms - a[1].ms).slice(0, 10);
    return {
      nodes: all.length,
      wide: wide.slice(0, 5).map(([n, who]) => `${who} ${n} children`),
      longest: LAG.recent.filter((r) => r.at >= cutoff).sort((a, b) => b.ms - a.ms).slice(0, 5),
      raf: owners.map(([owner, s]) => ({ owner, calls: s.n, ms: Math.round(s.ms), avg: +(s.ms / s.n).toFixed(2), max: +s.max.toFixed(1) })),
      heap_mb: performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1048576) : null,
      sampler: LAG_RAF.on,
    };
  }

  //: Settings, Logs, the three dots: Copy diagnostics, Save as file and the sampler switch. Wired
  //: here, not in settings.js, so the buttons cost the boot scripts nothing; this file is in by the
  //: time anyone has opened Settings. The report itself (diag-report.js) is fetched on the first press.
  function lagWireSettings() {
    const press = (id, run) => document.getElementById(id)?.addEventListener("click", () => ensureModule("diagnostics").then((ok) => ok && run()));
    press("logs-diag-copy", () => diagCopy());
    press("logs-diag-save", () => diagSave());
    const box = document.getElementById("logs-sampler");
    if (!box) return;
    box.checked = LAG_RAF.on;
    box.addEventListener("change", () => {
      LAG_RAF.on = box.checked;
      prefs.set("lagSampler", box.checked ? "on" : "off");
    });
  }

  function lagStart() {
    if (typeof PerformanceObserver === "undefined") return;
    if (!lagObserve("long-animation-frame", lagFrame)) {
      lagObserve("longtask", (e) => e.duration >= LAG_FRAME_MS && lagNote("frame", e.duration, ""));
    }
    lagObserve("event", lagInput, { durationThreshold: LAG_INPUT_MS });
    lagObserve("resource", lagRequest);
    LAG_RAF.on = prefs.get("lagSampler", "on") !== "off";
    lagRafInstall();
    lagErrorsStart();
    onSurface("settings-logs", lagWireSettings);
    for (const type of ["pointerdown", "keydown"]) {
      document.addEventListener(type, (e) => { LAG.lastInput = `${type} ${lagTarget(e.target)}`; LAG.lastInputAt = Date.now(); }, { capture: true, passive: true });
    }
    //: Any input ends an idle spell (`LAG_IDLE`): a pointer move or a wheel too, which wake the companion.
    for (const type of ["pointermove", "pointerdown", "keydown", "wheel", "touchstart"]) {
      document.addEventListener(type, () => (LAG_IDLE.inputAt = Date.now()), { capture: true, passive: true });
    }
    //: A report waiting for its batch is sent when the page is hidden or closed.
    document.addEventListener("visibilitychange", () => document.hidden && lagFlush());
  }

  //: Wrapped here rather than edited in app.js (the boot scripts are at their gzip cap; status.js
  //: wraps it the same way). The caller is read before the call, while it is still on the stack.
  if (typeof apiJson === "function") {
    const apiJsonInner = apiJson;
    apiJson = function apiJson(path, options) {
      return apiJsonInner(path, options).then(lagApi(path));
    };
  }

  lagStart();

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { LAG, lagNote, lagNoteError, lagFlush, lagSnapshot });
})();
