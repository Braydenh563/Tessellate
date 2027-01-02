// prefs.js: the one reader of this browser's saved settings (WORLD_CLASS_PLAN
// section 10, F1). Loaded right after app.js.
//
// The class of bug this exists for is the worst one the project has had: two
// appearance settings missing a default wrote `NaN` into CSS and flattened
// every card in the app, a value invalid where it was used and set somewhere
// else. Beside it, a stored value that is not JSON threw inside `JSON.parse`
// and took the caller's whole init with it. So every read here has three
// promises: it never throws (a blocked or private-mode storage reads as
// empty), it never returns `undefined` (a key with no value gets its schema
// default, or the caller's), and a read that wants a shape (a number, a list,
// an object) gets that shape or the default, never a near miss.
//
// `PREFS_SCHEMA` holds a default and a version for the keys that have been
// moved here. A key whose stored form changes gets its version raised and a
// `migrate(raw)` that turns the old form into the new; `prefsMigrate()` runs
// once at load and records what it has done under `prefs-versions`. The lint
// (`tests/test_prefs_module.py`) holds direct `localStorage.getItem` calls
// at their count per file, a ratchet that only goes down.

//: **A colour written as hex, read one way** (L-general-3732): `#rrggbb` or `#rgb` as [r, g, b], else null. `.six`: is it
//: exactly `#rrggbb`, what a colour input and a stored colour hold. Here because every page of the app loads this file.
function hexRgb(value) {
  const hex = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(value || "").trim())?.[1];
  if (!hex) return null;
  const n = Number.parseInt(hex.length === 3 ? hex.replace(/./g, "$&$&") : hex, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
hexRgb.six = (value) => /^#[0-9a-f]{6}$/i.test(value || "");

//: key -> { default, version, migrate(raw) }. Defaults only for keys whose
//: absence a caller cannot be trusted to handle (a number that reaches CSS).
const PREFS_SCHEMA = {
  zoom: { default: "100", version: 1 },
  //: "on" hides the status bar until the pointer meets the foot, at any size (also hidden under 650px tall; syncStatusHide).
  "status-autohide": { default: "off", version: 1 },
  //: "on" shows the technical name of a thing, the plain one in its tooltip (names.js).
  "technical-names": { default: "off", version: 1 },
  //: "blend" is the app's design, "now" the one it replaced; theme-boot.js reads it before anything is drawn.
  design: { default: "blend", version: 1 },
  "graph-spread": { default: "50", version: 1 },
  "graph-gravity": { default: "50", version: 1 },
  //: Interface animations: "on" (the default) or "off". Its absence must
  //: read as on, which theme-boot.js and every reader of the attribute rely on.
  "ui-motion": { default: "on", version: 1 },
  //: Motion: "follow" (the default), "on" or "off" (INBOX 1506); version 2 turned
  //: the stored "auto" and "reduced" into follow and off.
  motion: { default: "follow", version: 2, migrate: (raw) => (raw === "reduced" ? "off" : raw === "auto" ? "follow" : raw) },
};

function prefsStore() {
  try {
    return window.localStorage;
  } catch {
    return null; // a sandboxed frame or blocked site data
  }
}

const prefs = {
  //: The server's limits, sizes and counts (`core/limits.py`, sent by `/auth/status`), for every
  //: message that names one. Words in the page hold `{name}` in a `data-limit-*` template.
  limits: {},
  useLimits(status) {
    prefs.limits = status?.limits ?? prefs.limits;
    prefs.limitWords(document);
    return status;
  },
  //: The words that name a limit, filled in under `root`: the page, then each part built later as it arrives (surfaceBuild).
  limitWords(root) {
    const say = (words) => words.replace(/\{([a-z_]+)\}/g, (m, name) => prefs.limits[name] ?? m);
    for (const el of root.querySelectorAll("[data-limit-text]")) el.textContent = say(el.dataset.limitText);
    for (const el of root.querySelectorAll("[data-limit-placeholder]")) el.placeholder = say(el.dataset.limitPlaceholder);
  },
  //: Counts writes, so a reader may keep a value until it moves (docGutterPref).
  writes: 0,
  //: The stored string, the schema's default, or `fallback`, in that order.
  get(key, fallback = "") {
    let raw = null;
    try {
      raw = prefsStore()?.getItem(key) ?? null;
    } catch {
      raw = null;
    }
    if (raw !== null) return raw;
    const known = PREFS_SCHEMA[key];
    return known && known.default !== undefined ? known.default : fallback;
  },
  //: Whether a value was ever stored, as distinct from the default.
  has(key) {
    try {
      return prefsStore()?.getItem(key) != null;
    } catch {
      return false;
    }
  },
  //: Parsed JSON of the same kind as `fallback` (an array for an array, a
  //: plain object for an object), or `fallback` itself.
  json(key, fallback = null) {
    const raw = prefs.get(key, "");
    if (!raw) return fallback;
    let value;
    try {
      value = JSON.parse(raw);
    } catch {
      return fallback;
    }
    if (Array.isArray(fallback)) return Array.isArray(value) ? value : fallback;
    if (fallback && typeof fallback === "object") {
      return value && typeof value === "object" && !Array.isArray(value) ? value : fallback;
    }
    return value ?? fallback;
  },
  //: A finite number inside [min, max], or `fallback`: the NaN class closed.
  number(key, fallback, { min = -Infinity, max = Infinity } = {}) {
    const raw = prefs.get(key, "");
    const value = raw === "" ? NaN : Number(raw);
    if (!Number.isFinite(value)) return fallback;
    return Math.min(max, Math.max(min, value));
  },
  //: "1"/"true" and "0"/"false" as booleans; anything else is `fallback`.
  bool(key, fallback = false) {
    const raw = prefs.get(key, "");
    if (raw === "1" || raw === "true") return true;
    if (raw === "0" || raw === "false") return false;
    return fallback;
  },
  //: Store a string; a full or blocked storage is not the caller's problem.
  set(key, value) {
    try {
      const store = prefsStore();
      if (!store) return false;
      prefs.writes += 1;
      store.setItem(key, String(value));
      return true;
    } catch {
      return false;
    }
  },
  setJSON(key, value) {
    let text;
    try {
      text = JSON.stringify(value);
    } catch {
      return false;
    }
    return prefs.set(key, text);
  },
  //: A note's unsaved words: as they are for an ordinary note, sealed for a private one (kept-words.js, lazy).
  words(key, text, shut) {
    if (!text.trim()) prefs.remove(key);
    else if (!shut || !globalThis.keepWords) prefs.set(key, text);
    if (shut || globalThis.keepWords?.read) globalThis.keepWords?.(key, text, shut);
  },
  remove(key) {
    prefs.writes += 1;
    try {
      prefsStore()?.removeItem(key);
    } catch {
      // nothing to do: it is gone either way as far as a reader can tell
    }
  },
};

//: Run each schema key's `migrate` once per version bump.
//: **One 12 or 24 hour setting for every clock** (WORLD_CLASS_PLAN 22.2): the
//: `time_format` preference ("auto" follows the browser's region, "12", "24").
//: Every time formatter spreads `clockOptions()` into its options, or is made
//: with `clockOptions.formatter()` (built once and again only when the setting
//: changes); `tests/test_time_format.py` fails on one that does neither. One
//: shared name (the global-scope ratchet), the rest hang off it.
//: `hourCycle`, not `hour12`: `hour12: false` prints midnight as 24:00.
function clockOptions() {
  const choice = clockOptions.choice();
  if (choice === "12") return { hourCycle: "h12" };
  if (choice === "24") return { hourCycle: "h23" };
  return {};
}

//: `prefsCache` is a `let` in settings-panes.js, not a window property, and
//: is in its temporal dead zone until that script has run.
clockOptions.choice = () => {
  try {
    return prefsCache?.time_format || "auto";
  } catch {
    return "auto";
  }
};

//: The one way a day is written, with its time when `options` asks for one. The
//: year is said when it is another one (L-general-8501: a reminder in 2030 read
//: "Sun, Dec 1"); `tests/test_day_words.py` fails on a day written any other way.
clockOptions.day = (when, options) => {
  if (!when) return "";
  //: Only beside a date: a weekday alone read "2026 Wednesday" in early January.
  const far = (options.day || options.month) && when.getFullYear() !== new Date().getFullYear();
  const said = { ...options, ...(far ? { year: "numeric" } : {}), ...(options.hour ? clockOptions() : {}) };
  //: The formatter is kept: `toLocaleString` makes one a call, fifty times the cost of using it (37 ms of the 77
  //: that drew 212 reminders went on it). By the day's own distance from UTC as well, so a laptop taken abroad still reads right.
  const kept = (clockOptions.day.kept ??= new Map());
  const key = `${when.getTimezoneOffset()}${JSON.stringify(said)}`;
  if (!kept.has(key)) kept.set(key, new Intl.DateTimeFormat(undefined, said));
  return Number.isNaN(when.getTime()) ? String(when) : kept.get(key).format(when);
};
//: One date a note names, as exact as its words were: a clock with its day, and a week, a month or a year as that and not as
//: a day in it (audit 1031 N8: "month of Nov 30" read as a date).
clockOptions.named = ({ at, precision, time }) => {
  const day = new Date(`${at}T00:00:00`);
  if (precision === "year") return String(day.getFullYear());
  if (precision === "month") return clockOptions.day(day, { month: "short" });
  const said = clockOptions.day(day, { day: "numeric", month: "short" });
  if (precision === "week") return `week of ${said}`;
  if (precision !== "minute" || !/^\d{2}:\d{2}$/.test(time || "")) return said;
  return `${said}, ${new Date(`${at}T${time}:00`).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", ...clockOptions() })}`;
};

//: `clockOptions.day` for a list that writes hundreds of dates: the two
//: formatters are built once.
clockOptions.days = (options) => {
  const here = new Intl.DateTimeFormat(undefined, options);
  const far = options.day || options.month ? new Intl.DateTimeFormat(undefined, { ...options, year: "numeric" }) : here;
  return { format: (date) => (new Date(date).getFullYear() === new Date().getFullYear() ? here : far).format(date) };
};

clockOptions.formatter = (options) => {
  let made;
  let madeFor;
  return {
    format(date) {
      const choice = clockOptions.choice();
      if (madeFor !== choice) {
        made = new Intl.DateTimeFormat(undefined, { ...options, ...clockOptions() });
        madeFor = choice;
      }
      return made.format(date);
    },
  };
};

function prefsMigrate() {
  const done = prefs.json("prefs-versions", {});
  let changed = false;
  for (const [key, spec] of Object.entries(PREFS_SCHEMA)) {
    const version = spec.version || 1;
    if ((done[key] || 1) >= version) continue;
    if (typeof spec.migrate === "function" && prefs.has(key)) {
      try {
        prefs.set(key, spec.migrate(prefs.get(key)));
      } catch {
        prefs.remove(key); // an old form nothing can read is the default's
      }
    }
    done[key] = version;
    changed = true;
  }
  if (changed) prefs.setJSON("prefs-versions", done);
}
prefsMigrate();

//: **Keyboard hints in tooltips (INBOX 701).** The owner, 2026-10-06: "if
//: something has a keyboard shortcut, should they be added to the tooltips??"
//: Yes, from the one table: `DEFAULT_SHORTCUTS` in settings-wiring.js is the
//: only place a chord is written, `shortcutHint(action)` reads the binding the
//: person has now, and every tooltip that names a chord asks here, so a
//: rebound key changes its tooltip and nothing can name a key that is not
//: bound. Here, in the second file loaded, because status.js and navigation.js
//: paint tooltips before settings-wiring.js has run; the table is handed over
//: through `SHORTCUT_SOURCE` the moment it exists (and the bars repaint).
//: `tests/test_shortcut_hints.py` holds the rule.
//: Case-insensitive: Chrome's `userAgentData.platform` is "macOS", which
//: `/Mac/` alone does not match.
const SHORTCUT_MAC = /mac|iphone|ipad/i.test(
  (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "",
);

//: Which names the server's words use (names.js); the companion's and the capture window's requests send it too.
const namesHeader = () => prefs.get("technical-names") === "on" && { "X-Names": "technical" };

//: What every request says: who asks, in which space (the server scopes each read to it), and the
//: person's own shortcuts, so an answer names the keys they set (core/shortcut_keys.py), and calls
//: things by the names they chose (core/names.py). `api()`
//: sends it; a call that replaces `api()`'s headers (a FormData body must not carry its JSON
//: Content-Type) starts from it: one with the token alone filed an import in the wrong space.
function authHeaders() {
  return {
    "X-Auth-Token": authToken(),
    "X-Workspace-ID": activeSpaceId(),
    "X-Shortcuts": (SHORTCUT_MAC ? "mac " : "") + encodeURIComponent(prefs.get("keyboardShortcuts", "")),
    ...namesHeader(),
  };
}
const SHORTCUT_SOURCE = { table: () => ({}) };
const SHORTCUT_MAC_SYMBOLS = {
  Ctrl: "⌘",
  Alt: "⌥",
  Shift: "⇧",
  Enter: "Return",
};

//: "Ctrl+Shift+N" as the platform writes it: unchanged on Windows and Linux,
//: "⇧⌘N" on a Mac (Apple's order is Option, Shift, Command, and the
//: app's Ctrl is Command there: `matchesShortcut` treats the two as one).
function chordLabel(keys) {
  //: "Left", not "ArrowLeft" and not a glyph (`tests/test_no_glyph_icons.py`).
  keys = (keys || "").replace("Arrow", "");
  if (!SHORTCUT_MAC) return keys;
  //: From the last "+" but one: the key itself may be a plus sign.
  const key = keys.slice(keys.slice(0, -1).lastIndexOf("+") + 1);
  const mods = ["Alt", "Shift", "Ctrl"].filter((m) => keys.includes(`${m}+`)).map((m) => SHORTCUT_MAC_SYMBOLS[m]);
  return mods.join("") + (SHORTCUT_MAC_SYMBOLS[key] || key);
}

//: The current binding of an action, written for this platform, or "" when
//: the action is unbound or the table is not loaded yet.
function shortcutHint(action) {
  const entry = SHORTCUT_SOURCE.table()[action];
  return entry ? chordLabel(entry.keys) : "";
}

//: The keys in a sentence a script writes ("Ctrl+Z puts it back"), or `word` ("Undo puts it back") with none set.
function keysOr(action, word) {
  return shortcutHint(action) || word;
}

//: "Bold" + the action's chord -> "Bold (Ctrl+B)". The one way a title gets
//: a chord appended; a lint refuses a hand-built chord in a title.
function shortcutTitle(base, action) {
  const hint = shortcutHint(action);
  return hint ? `${base} (${hint})` : base;
}

//: **The one plural helper** (sweep 1028b W14): "1 note", "3 notes", "2 categories".
//: A count in words goes through this, never `${n} notes` (tests/test_plural_helper.py).
function nounCount(n, one, many = `${one}s`) {
  return `${n.toLocaleString()} ${n === 1 ? one : many}`; // 36,003, not 36003 (audit a3)
}

//: **One second's clock for every ticking display** (L-world-class-15): the
//: chat's answer timer, the focus timer, the meeting recorder and the status
//: bar clock each ran their own one-second interval, four wakes a second
//: where one does. A display adds its paint while it shows and removes it
//: when it stops; the interval runs only while one is added.
const secondTick = {
  fns: new Set(),
  id: 0,
  add(fn) {
    this.fns.add(fn);
    if (!this.id) this.id = setInterval(() => this.fns.forEach((paint) => {
      try {
        paint();
      } catch (err) {
        console.error(err);
      }
    }), 1000);
  },
  remove(fn) {
    this.fns.delete(fn);
    if (!this.fns.size && this.id) {
      clearInterval(this.id);
      this.id = 0;
    }
  },
};

//: **The root text size in px**, read once for each text size and zoom: a read settles the style of the whole page, up
//: to 54ms of a tab press at 4x CPU, for a number that changes only in Settings, Appearance.
prefs.rootPx = () => {
  const root = document.documentElement, at = `${root.dataset.fontsize}|${root.style.getPropertyValue("--zoom")}`, was = prefs.rootPx;
  if (was.at !== at) [was.at, was.px] = [at, parseFloat(getComputedStyle(root).fontSize) || 16];
  return was.px;
};

//: `fn` once `count` animation frames have passed: the first has painted what was just changed. The one frame loop for
//: "after it has drawn" (tests/test_frontend_wake_sources.py counts them). **Here, with the first file both pages load**
//: (ledger L744): the desk companion's page loads avatars.js and atlas.js, which call it after every mood change, but
//: not dashboard.js, where it was declared ("afterFrames is not defined" on the desk, found measuring its CPU).
function afterFrames(fn, count = 2) {
  requestAnimationFrame(() => (count > 1 ? afterFrames(fn, count - 1) : fn()));
}

//: What a write that could not land now waits for, or "" when it was refused and belongs with the person: the app is
//: gone, or it answers that its folder takes no write yet (503: busy, unplugged; 507: full). Its words are then held on
//: this device and sent again. "as soon as" and "until" both read on into it.
function heldUntil(error) {
  if (error instanceof TypeError) return "the app answers";
  return { 503: "the notebook can be written to", 507: "this disk has room" }[error?.status] || "";
}

//: **The one search-box pause** (L-general-512): `fn` runs once the box has been still for `SEARCH_PAUSE_MS`; `.cancel()` drops
//: it and `.waiting()` says one is due. 25 characters typed at 200 ms a key sent 25 requests a box under the old 40 to 180 ms pauses.
const SEARCH_PAUSE_MS = 300;
function debounced(fn, ms = SEARCH_PAUSE_MS) {
  let timer = 0;
  const run = (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => ((timer = 0), fn(...args)), ms);
  };
  run.cancel = () => (clearTimeout(timer), (timer = 0));
  run.waiting = () => timer !== 0;
  return run;
}

//: **One resize phase** (L-ui-modernisation-396, DESIGN.md recipe index): a window resize reached dozens of
//: listeners and observers, each reading the layout another had just written (52 layouts and 96 style passes per
//: eight resizes on Notes at 4x; the owner's log, `ResizeObserverCallback` 194ms). A job is `{ read, write }`:
//: every due job's `read` runs, returning what its `write` needs, then every `write`. `onViewportResize(job)` runs
//: in the frame after a window resize (it returns the call that stops the job); `observeSize(el, job)` in one shared observer's report, where the layout is
//: clean and the reads are free; `observeSize(el, job, true)` in the next frame, for a write that resizes what it
//: watches (in the report it ended "loop completed with undelivered notifications"). Observing again reports again, to that job.
//: One closure, so only the three calls are names in the shared scope (tests/test_global_scope_ratchet.py).
const { resizeNextFrame, onViewportResize, observeSize } = (() => {
  const resizePhase = { window: new Set(), next: new Set(), on: new WeakMap(), size: new WeakMap(), fresh: new WeakMap(), observer: null };
  function runResizeJobs(jobs, entries) {
    const read = [];
    for (const job of jobs) {
      try {
        read.push([job, job.read?.(entries?.get(job))]);
      } catch (error) {
        queueMicrotask(() => { throw error; });
      }
    }
    for (const [job, value] of read) {
      try {
        job.write?.(value);
      } catch (error) {
        queueMicrotask(() => { throw error; });
      }
    }
  }
  function resizeNextFrame(job) {
    const due = resizePhase.next.size;
    resizePhase.next.add(job);
    if (due) return; // a frame is already asked for
    afterFrames(() => {
      const jobs = resizePhase.next;
      resizePhase.next = new Set();
      runResizeJobs(jobs);
    }, 1);
  }
  function onViewportResize(job) {
    if (!resizePhase.window.size) window.addEventListener("resize", () => resizePhase.window.forEach(resizeNextFrame), { passive: true });
    resizePhase.window.add(job);
    return () => resizePhase.window.delete(job); // a popup's job ends with the popup
  }
  function observeSize(el, job, nextFrame = false) {
    if (!el || typeof ResizeObserver !== "function") return;
    resizePhase.observer ||= new ResizeObserver((entries) => {
      const now = new Map();
      for (const entry of entries) {
        //: A box put away with its tab, Settings pane or Library section reports 0 by 0: its jobs then wrote zeros (fades, arrows, jump rows)
        //: which the next show wrote back, restyling the arriving surface twice more. It reports again when shown.
        if (!entry.contentRect?.width && entry.target.closest?.(".tab-page.hidden, .settings-section.hidden, .library-view-section.hidden")) {
          resizePhase.size.delete(entry.target);
          continue;
        }
        //: A box whose size held reports only to the jobs that observed it since its last report: a tab
        //: press re-observed `#tab-bar` for the glide, and `tabBarJob`'s next-frame read forced a style
        //: and layout of the arriving page each press (25 to 76ms at 4x, the owner's `afterFrames 54ms`).
        const rect = entry.contentRect;
        const size = rect ? `${rect.width},${rect.height}` : null;
        const held = size !== null && resizePhase.size.get(entry.target) === size;
        const fresh = resizePhase.fresh.get(entry.target);
        resizePhase.size.set(entry.target, size);
        resizePhase.fresh.delete(entry.target);
        for (const [each, later] of resizePhase.on.get(entry.target) || []) {
          if (held && !fresh?.has(each)) continue;
          if (later) resizeNextFrame(each);
          else now.set(each, [...(now.get(each) || []), entry]);
        }
      }
      runResizeJobs(now.keys(), now);
    });
    if (!resizePhase.on.has(el)) resizePhase.on.set(el, new Map());
    resizePhase.on.get(el).set(job, nextFrame);
    if (!resizePhase.fresh.has(el)) resizePhase.fresh.set(el, new Set());
    resizePhase.fresh.get(el).add(job);
    resizePhase.observer.unobserve(el); // Blink ignores a repeat `observe` of a box; unobserved first, it reports
    resizePhase.observer.observe(el);
  }
  //: A job's box let go (a card the Notes gallery drew and the window took back): watched by no job, unobserved.
  observeSize.stop = (el, job) => {
    const jobs = resizePhase.on.get(el);
    if (!jobs?.delete(job) || jobs.size) return;
    resizePhase.on.delete(el);
    resizePhase.observer?.unobserve(el);
  };
  //: **A measured size written as a custom property, only when it changed**: a property is inherited, so each write
  //: restyles everything under `el`, the same value included (500 elements a Settings press, 7,254 on a board).
  observeSize.vars = (el, sizes) => {
    for (const [name, value] of Object.entries(sizes)) {
      if (el.style.getPropertyValue(name) !== value) el.style.setProperty(name, value);
    }
  };
  return { resizeNextFrame, onViewportResize, observeSize };
})();
