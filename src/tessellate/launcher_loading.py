"""The desktop window's loading page, split out of `__main__.py` (audit-1028
K24, dec-1111-k2.md): the inline page shown before the server answers, its
look and motion recolouring. `__main__` imports these names back, so `launcher._LOADING_HTML`
and `launcher._loading_html()` stay where the desktop path and the tests
read them. Imports nothing from `__main__`.
"""

import os

from tessellate.core import launch_status, opening


# Shown in the desktop window the instant it opens, before the server is
# reachable: replaces what used to be a black/blank window for however long
# _wait_for_server() took, which on a cold start (embeddings warmup, a slow
# machine) is not always instant. Someone running in "hidden console" mode
# (show_console_on_startup=False, or the packaged installer's console-less
# build) has *no* terminal to watch either, so this is the only feedback
# they get that anything is happening at all, reported directly: "the
# window doesn't [show] until all the checks and dependency updates are
# done", which is exactly the gap between this window opening and
# `_boot_and_swap` below finishing.
#
# Deliberately plain, inline HTML/CSS/JS rather than a page served from
# `frontend/`, the whole point is that it must render with no server
# listening on HOST:PORT yet, so it cannot be a request to that server. The
# colours and the places are the opening's (core/opening.py and the splash),
# which the page's own boot splash and lock screen keep too.
#
# The picture is drawn here from the opening's own tiles for the same reason:
# there is no server to ask for one, and a `file://` path breaks in the
# packaged build. The tiles are the progress, as in the launcher's splash.


def _art() -> str:
    """The notebook as tiles: every outline, then each tile over its own, in the order they are laid. The page between
    this window and the app shows the same drawing whole (frontend/open-tiles.svg; tests/test_opening.py)."""
    shape = "l" + " ".join(f"{x2 - x1:g} {y2 - y1:g}" for (x1, y1), (x2, y2) in zip(opening.TILE, opening.TILE[1:], strict=False)) + "z"
    tiles = [(f"M{x:g} {y + opening.TILE[0][1]:g}{shape}", kind) for x, y, kind in opening.tiles()]
    return (
        f'<svg class="art" id="art" viewBox="0 0 {opening.ART[0]} {opening.ART[1]}" aria-hidden="true">'
        f'<path class="edge" d="{"".join(d for d, _ in tiles)}"/>'
        + "".join(f'<path class="tile" fill="var(--t{kind})" d="{d}"/>' for d, kind in tiles)
        + "</svg>"
    )


_LOADING_HTML = """<!doctype html>
<html><head><meta charset="utf-8">
<style>
  /* The colours are the opening's (core/opening.py): `_colour_loading_page`
     fills both sets, and the system picks one when the look follows it. */
  :root { /*colours*/ }
  html, body { height: 100%; margin: 0; background: var(--ground); }
  body {
    display: flex; flex-direction: column; align-items: center;
    color: var(--ink); font: 14px/20px "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif;
  }
  /* The picture, the name and the tip stand where the app's own splash has
     them, so the app opens on what was already there (tests/test_opening.py
     holds the places together). */
  .opening { position: relative; flex: none; width: 440px; max-width: calc(100vw - 48px); text-align: center;
             margin-top: max(24px, calc(50vh - 280px)); }
  .art { display: block; width: min(256px, 34vh); aspect-ratio: 261 / 204; margin: 0 auto 28px; }
  .edge { fill: none; stroke: var(--line); }
  /* A tile fades in where it lies; the one being laid breathes, so a long step is seen to be running. */
  .tile { opacity: 0; transition: opacity 300ms ease-out; }
  .tile.on { opacity: 1; }
  .tile.next { animation: lay 2.4s ease-in-out infinite; }
  @keyframes lay { 0%, 100% { opacity: 0.15; } 50% { opacity: 0.7; } }
  .name { font-size: 24px; line-height: 34px; font-weight: 600; }
  .tagline, #count, #tip { color: var(--muted); }
  #status { margin-top: 24px; overflow-wrap: anywhere; }
  #count { height: 20px; font-variant-numeric: tabular-nums; }
  /* The steps stand where the picture was, for whoever asks and for a failure. */
  .steps { position: absolute; inset: 6vh 0 auto; box-sizing: border-box; margin: 0; padding: 10px 16px; list-style: none;
           border-radius: 10px; background: var(--panel); text-align: left; visibility: hidden; }
  .shows-steps .steps { visibility: visible; }
  .shows-steps :is(.art, .name, .tagline) { visibility: hidden; }
  .steps li { display: flex; align-items: baseline; line-height: 28px; color: var(--muted); }
  .steps li .tick { flex: none; width: 24px; }
  .steps li .title { flex: none; width: 134px; }
  .steps li .detail { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .steps li.done .tick { color: var(--good); }
  .steps li.active { color: var(--ink); }
  .steps li.active .tick { color: var(--bar); }
  .steps li.active .detail { color: var(--muted); }
  .steps li.failed, .steps li.failed .tick, .failed #status { color: var(--bad); }
  .failed #count, .failed #details { visibility: hidden; }
  #details { margin-top: 12px; padding: 6px 10px; border: 0; border-radius: 6px; background: none; color: var(--muted);
             font: inherit; text-decoration: underline; text-underline-offset: 3px; cursor: pointer; }
  #details:hover { color: var(--ink); }
  #details:focus-visible { outline: 2px solid var(--ink); }
  #tip { box-sizing: border-box; max-width: 680px; margin: auto 0 32px; padding: 24px 24px 0; text-align: center;
         overflow-wrap: anywhere; transition: opacity 200ms ease-out; }
  @media (prefers-reduced-motion: reduce) {
    .tile, .tile.next, #tip { transition: none; animation: none; }
  }
</style></head>
<body>
  <main class="opening" id="opening">
  <!--art-->
  <div class="name">Tessellate</div>
  <div class="tagline">Your notes, pieced together</div>
  <ul class="steps" id="steps"></ul>
  <div id="status" role="status">Starting</div>
  <div id="count"></div>
  <button type="button" id="details" aria-expanded="false" aria-controls="steps">Details</button>
  </main>
  <div id="tip"></div>
  <script>
    // Seeded by _loading_html() from the launcher's own status file before
    // this window is created: see core/launch_status.py. The launcher's
    // work (the git pull, building .venv, the pip install) is already over
    // by the time this page exists, so without the seed the list would
    // open empty and only ever learn about the steps still to come. An
    // empty seed is the ordinary case for `python -m tessellate --desktop`
    // run by hand, and falls back to the one step this process owns.
    window.__mmSeed = [];
    window.__mmTips = [
      "Your notes never leave this computer.",
      "The command palette runs any command by name.",
      "The capture box files a thought for you, in the right place.",
      "Your notes live in your own data folder, as plain files you can copy."
    ];

    var mmSteps = window.__mmSeed.slice();
    // The share of the picture the launcher's steps already account for. This
    // process's own phases divide up what is left, so it carries on from
    // where the pre-Python splash stopped rather than resetting.
    var mmBase = 0;
    // The splash counts the running step as half done; the picture opens there,
    // not at the step's start, or it would run backwards at the handoff.
    var mmHalf = mmSteps.length ? 0.5 : 0;
    var mmOwn = null;   // the row this process is narrating into

    // How much of the picture is laid. The first time it is what the splash
    // had, so it stands there at once; after that each tile follows the last.
    var mmLaid = -1;
    function mmBar(pct) {
      var tiles = document.querySelectorAll("#art .tile");
      var laid = Math.floor(Math.min(Math.max(pct, 4), 100) * tiles.length / 100);
      for (var i = 0; i < tiles.length; i++) {
        tiles[i].style.transition = mmLaid < 0 ? "none" : "";
        tiles[i].style.transitionDelay = Math.max(0, i - mmLaid) * 24 + "ms";
        tiles[i].setAttribute("class", "tile" + (i < laid ? " on" : i === laid ? " next" : ""));
      }
      mmLaid = laid;
    }

    // Built from DOM nodes rather than an innerHTML string: every title
    // and detail here came out of a shell script by way of a text file,
    // and the project's own lint exists because the next author to touch
    // a line like this interpolates one.
    // The newest six, as the splash shows: the running one is always last.
    function mmRender() {
      var list = document.getElementById("steps");
      list.textContent = "";
      var total = mmOwn ? mmOwn.total : 0;
      document.getElementById("count").textContent = !mmOwn ? ""
        : mmOwn.state === "done" ? "Done" : "Step " + Math.min(mmOwn.step, total) + " of " + total;
      for (var i = Math.max(0, mmSteps.length - 6); i < mmSteps.length; i++) {
        var s = mmSteps[i];
        var mark = s.state === "done" ? "\\u2713"
                 : s.state === "failed" ? "\\u00d7"
                 : s.state === "active" ? "\\u25cf" : "\\u25cb";
        var row = document.createElement("li");
        row.className = s.state;
        var tick = document.createElement("span");
        tick.className = "tick";
        tick.textContent = mark;
        var name = document.createElement("span");
        name.className = "title";
        name.textContent = s.title;
        var detail = document.createElement("span");
        detail.className = "detail";
        detail.textContent = s.detail || "";
        row.appendChild(tick);
        row.appendChild(name);
        row.appendChild(detail);
        list.appendChild(row);
      }
    }

    function mmSetup() {
      var done = 0, total = 0;
      for (var i = 0; i < mmSteps.length; i++) {
        if (mmSteps[i].state === "done") done++;
        total = mmSteps[i].total || total;
      }
      if (!total) total = mmSteps.length || 1;
      // The last step is this process: whatever the launcher called it, it
      // is the one still running, so this window narrates into it.
      if (mmSteps.length && mmSteps[mmSteps.length - 1].state !== "done") {
        mmOwn = mmSteps[mmSteps.length - 1];
      } else {
        mmOwn = { step: total, total: total, title: "Start",
                  detail: "Starting the app", state: "active" };
        mmSteps.push(mmOwn);
      }
      mmBase = Math.round(done * 100 / total);
      mmRender();
      mmBar(mmBase + mmHalf * (100 - mmBase));
    }

    // Called from the Python side (window.evaluate_js) as the launcher
    // learns more, not polled from here, see startup_status.py's own
    // docstring for why the loading window can't ask the server itself.
    window.__mmSetStatus = function (text, pct) {
      document.getElementById("status").textContent = text;
      // The row keeps the launcher's own detail for this step and the line
      // below carries the phase inside it. Writing the phase into both put
      // the same sentence on screen twice, one above the other, which reads
      // as a rendering bug rather than as two pieces of information.
      if (mmOwn && mmOwn.state !== "active") {
        mmOwn.state = "active";
        mmRender();
      }
      // pct is how many of this process's own phases are behind it, counted;
      // null for one outside the list, which leaves the picture as it is.
      if (pct === null) return;
      var scaled = mmBase + (100 - mmBase) * (mmHalf + (1 - mmHalf) * pct / 100);
      mmBar(scaled);
    };
    // The last step really does finish, and this is the moment: the server
    // answered and the window is about to be pointed at the app. Without
    // it nothing ever marked the step this process owns as done, so the
    // list closed on four ticks out of five and the bar on 98.4% of its
    // track, every launch, which is the "only ever goes to 3/5 and then it
    // loads" report: not a step that was skipped, a step nobody ticked.
    window.__mmSetDone = function (text) {
      document.getElementById("status").textContent = text;
      if (mmOwn) {
        mmOwn.state = "done";
        mmOwn.detail = text;
        mmRender();
      }
      mmBar(100);
    };
    window.__mmSetError = function (text) {
      document.getElementById("status").textContent = text;
      // The steps come up by themselves: which one stopped is the first question.
      document.getElementById("opening").className = "opening failed shows-steps";
      document.getElementById("tip").textContent = "Your notes are untouched.";
      window.__mmTips = ["Your notes are untouched."];
      if (mmOwn) {
        mmOwn.state = "failed";
        mmOwn.detail = "Stopped";
        mmRender();
      }
    };

    mmSetup();

    document.getElementById("details").onclick = function () {
      var shown = document.getElementById("opening").classList.toggle("shows-steps");
      this.setAttribute("aria-expanded", String(shown));
      this.textContent = shown ? "Hide details" : "Details";
    };

    // One tip at a time, changed every six seconds, starting at a random
    // one so the same tip is not the only one anybody ever reads. Under
    // reduced motion the fade goes and the text simply swaps.
    var mmTip = document.getElementById("tip");
    var mmTipAt = Math.floor(Math.random() * window.__mmTips.length);
    var mmReduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    function mmShowTip() {
      mmTip.textContent = window.__mmTips[mmTipAt % window.__mmTips.length];
      mmTipAt++;
    }
    mmShowTip();
    setInterval(function () {
      if (mmReduced) { mmShowTip(); return; }
      mmTip.style.opacity = "0";
      setTimeout(function () { mmShowTip(); mmTip.style.opacity = "1"; }, 200);
    }, 6000);
  </script>
</body></html>""".replace("<!--art-->", _art())


#: The loading page's two raw reduced-motion reads: the stylesheet's block and
#: the tip fade's script. They live here, not in `frontend/`, because the page is
#: shown from `html=` before the app and cannot read the app's `data-motion`.
_LOADING_MOTION_CSS = "@media (prefers-reduced-motion: reduce) {"
_LOADING_MOTION_JS = 'window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches'


def _loading_motion(html: str, choice: object) -> str:
    """The loading page under the person's Motion choice (INBOX 1506), which the
    app mirrors to `ui_state` as "follow", "on" or "off" (older words "auto" and
    "reduced" read as follow and off, as `MOTION.choice` in theme-boot.js does).
    "off" holds the page still, "on" keeps it moving whatever the system asks,
    and anything else leaves it following the system's request, as written."""
    if choice == "on":
        return html.replace(_LOADING_MOTION_CSS, "@media not all {").replace(_LOADING_MOTION_JS, "false")
    if choice in ("off", "reduced"):
        return html.replace(_LOADING_MOTION_CSS, "@media all {").replace(_LOADING_MOTION_JS, "true")
    return html


def _colour_loading_page(html: str, data_dir: str | None) -> str:
    """The loading page in the opening's colours and the person's motion choice.

    The page is shown before the app, from `html=`, so it cannot read the
    browser storage the look lives in; the app mirrors it to the server's
    preferences, which core/opening.py reads.
    """
    state, found = opening.saved(data_dir)

    def tokens(mode: str) -> str:
        tiles = {f"t{kind}": colour for kind, colour in enumerate(opening.tile_colours(mode))}
        return " ".join(f"--{name}: {value};" for name, value in {**found[mode], **tiles}.items())

    theme = found["theme"]
    if theme == "system":
        rule = (":root { color-scheme: light dark; " + tokens("light") + " }\n"
                "  @media (prefers-color-scheme: dark) { :root { " + tokens("dark") + " } }")
    else:
        rule = f":root {{ color-scheme: {theme}; {tokens(theme)} }}"
    return _loading_motion(html.replace(":root { /*colours*/ }", rule), state.get("motion"))


def _loading_html(steps=None, data_dir: str | None = None) -> str:
    """`_LOADING_HTML` with the launcher's step history seeded into it.

    Read before `_close_launch_splash()` deletes the status file, which is
    the only window in which it exists: see `_run_desktop`. With no
    launcher (someone ran `python -m tessellate --desktop` by hand) there is
    no history, and the page renders the one step this process owns, which
    is exactly what `_LOADING_HTML` already says on its own.
    """
    import json

    if steps is None:
        steps = launch_status.read_file(os.environ.get("MM_SPLASH_FILE"))
    if data_dir is None:
        data_dir = os.environ.get("TESSELLATE_DATA_DIR") or ""

    html = _colour_loading_page(_LOADING_HTML, data_dir)
    if steps:
        seed = [
            {
                "step": s.step,
                "total": s.total,
                "title": s.title,
                "detail": s.detail,
                "state": s.state,
            }
            for s in launch_status.summarise(steps)
        ]
        html = html.replace("window.__mmSeed = [];", f"window.__mmSeed = {json.dumps(seed)};")
    if data_dir:
        # The last tip names the folder rather than describing it: "where
        # are my notes" is the most-asked question this app has, and the
        # loading window is one of the few places with room to answer it.
        html = html.replace(
            '"Your notes live in your own data folder, as plain files you can copy."',
            json.dumps(f"Your notes live in {data_dir}, as plain files you can copy."),
        )
    return html
