// dash-art.js: the dashboard's "Notebook constellation" (Wave J), moved out of
// dashboard.js for INBOX 1530 (d). The widget table's `render` calls
// `renderArtWidget`, a stand-in until this file is in (lazy-entries.js);
// `refreshArtForTheme` stays in dashboard-widgets.js and reaches `dashArtRefresh`.
//
// The notebook as a night sky: a cluster for each category and a star for each of
// its newest notes, bigger the more the note says, brighter the newer it is. Point at a star for its name,
// press it to open the note (in the larger view, to read it there), press a category to look closer. Placed by name and by
// note, so a notebook keeps its sky as it grows (until Regenerate).
// dash-art-sky.js places and paints it, dash-art-touch.js is the pointer and the keys,
// dash-art-view.js the larger view and dash-art-read.js what a note is read and found with in it.

(() => {
  //: The canvas and its loop, from dash-art-still.js (loaded before this file by the `dashArt` bundle).
  //: p5 did this for the moving sky, a megabyte that had to arrive before one star was drawn.
  const { dashArtStill: artStill } = window;
  const { layout: artLayout, artDrawLines, artDrawHeld, artDrawStars, artGround, artLabels, artSkyNames, artRing, artFrame, ART_FARTHEST, CATEGORIES, ART_GREY } = artStill.sky;
  let artInstance = null; // the one live sketch, if any
  let artNonce = 0; // bumped by "Regenerate" for a fresh arrangement
  //: The drift reads a page-lifetime clock, so a rebuilt sketch (theme change,
  //: INBOX 838) carries on instead of restarting every star's drift at phase 0.
  //: A rest while idle moves it on by the rest, so the stars go on from where
  //: they stopped rather than jumping.
  const artClock = {
    epoch: performance.now(),
    //: Time stood still since `since` (0: none) is not the stars' time.
    skip(since) {
      if (since) this.epoch += performance.now() - since;
    },
  };
  const artDriftMs = (clock) => performance.now() - clock.epoch;
  //: The drift's angle. It stands still while the sketch rests (`rested`, when that began), so a
  //: repaint at rest (a star pointed at, a resize) moves nothing.
  const artDriftAt = (rested, clock) => (artDriftMs(clock) - (rested ? performance.now() - rested : 0)) * 0.0003;
  //: Everything that says somebody is at the card; the answer stops listening.
  function artAttention(holder, attend) {
    const events = ["pointerenter", "pointermove", "focusin", "touchstart"];
    for (const type of events) holder.addEventListener(type, attend, { passive: true });
    return () => events.forEach((type) => holder.removeEventListener(type, attend));
  }
  //: Bumped by every render: one that finds it changed after its wait was overtaken and draws nothing,
  //: or two would each add a sky to the card (four or five stacked constellations were screenshotted, §35G).
  let artRun = 0;
  //: A new sketch starts at the last one's width (300 the first time); `resync` corrects it after layout.
  //: `setup` read `clientWidth`: a forced layout of 5 to 26ms at 4x in each flip to the dashboard (L705).
  let artLastWidth = 0;
  // Where the constellation is drawn, kept so a theme change can rebuild it.
  let artHolder = null;
  //: What it is drawn from: `[{ name, count, hue, notes }]`, the biggest categories first.
  let artGroups = [];
  let artSky = []; // the card's stars as laid out, for the line that reads them
  //: The categories past those, `[{ name, count }]`, and how many names the row under the sky holds.
  let artRest = [];
  const ART_UNSAID = 5;
  const ART_UNSAID_NARROW = 2;
  //: Whether the names were asked for and did not come (an empty answer is private notes, not a failure).
  let artUnnamed = false;

  //: The constellation paints in hue, so a colour the person chose (Manage
  //: categories, Colour) gives its hue, and an automatic one its dot's.
  function categoryHue(name) {
    return name === "Uncategorised" ? ART_GREY : Math.round(artHexHue(categoryDotColour(name))) % 360;
  }

  //: The hue of a #rgb, #rrggbb or rgb() colour, the number p5's `hue()` gives
  //: in HSL mode (unrounded); anything else is the default indigo's.
  function artHexHue(colour) {
    const c = String(colour || "").trim();
    let m;
    let rgb = c.startsWith("#") ? hexRgb(c.slice(0, 7)) : null;
    if (rgb) m = null;
    else if ((m = /rgba?\(\s*([\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)/i.exec(c))) rgb = m.slice(1, 4).map(Number);
    else return 230;
    const [r, g, b] = rgb.map((v) => v / 255);
    const spread = Math.max(r, g, b) - Math.min(r, g, b);
    if (!spread) return 0;
    const sector = Math.max(r, g, b) === r ? ((g - b) / spread) % 6 : Math.max(r, g, b) === g ? (b - r) / spread + 2 : (r - g) / spread + 4;
    return (sector * 60 + 360) % 360;
  }

  function stopArt() {
    if (artInstance) {
      artInstance.remove(); // tears down the canvas + draw loop
      artInstance = null;
    }
  }

  // Rebuild the constellation for the mode now in force. Safe to call whenever
  // the theme changes: it does nothing unless the widget is actually on screen,
  // and it keeps `artNonce` so the sky stays the same arrangement, this is a
  // recolour, not a reshuffle, and re-rolling someone's picture because they
  // turned on dark mode would be its own bug.
  //: **A theme change cross-fades the picture, it does not swap it** (INBOX 803,
  //: the owner: "the notebook constellation adjusts suddenly or jolts a bit and
  //: doesn't have a smooth fade transition"). Rebuilding for the new mode took
  //: the old canvas away and drew the new one a frame or more later, 98% of the
  //: change landing in one frame (measured, constellationtheme.js). The old
  //: sky is copied onto a veil that stays over the holder, and fades out over
  //: the new one; with interface animations off or less motion asked for there
  //: is no veil and the change is instant, as before.
  //: **Only when what it is painted from changed** (L-general-5703): a glass or slider press ends here too, and rebuilt the same picture.
  const artPaint = () => [resolvedTheme(), currentAccentHex(), document.documentElement.dataset.font, window.devicePixelRatio, window.refreshArtForTheme.faces.changes].join("|");
  let artPainted = "";
  function refreshArtForTheme() {
    if (artPaint() === artPainted) return;
    artStill.view?.recolour();
    if (!artHolder || !artHolder.isConnected) {
      artHolder = null;
      return;
    }
    const holder = artHolder;
    if (holder.closest?.(".tab-page.hidden")) return artStill.whenSeen(holder, () => artHolder === holder && startArt(holder));
    const old = holder.querySelector("canvas:not(.art-veil)");
    const still = reducedMotionWanted() || document.documentElement.dataset.uiMotion === "off";
    holder.querySelector(".art-veil")?.remove();
    if (old && !still) {
      const veil = document.createElement("canvas");
      veil.className = "art-veil";
      veil.width = old.width;
      veil.height = old.height;
      veil.setAttribute("aria-hidden", "true");
      veil.getContext("2d").drawImage(old, 0, 0);
      holder.appendChild(veil);
      //: Neither sky has a ground to hide the other with: the new one comes as the old one goes.
      holder.classList.add("is-veiled");
      const lift = () => {
        //: Two frames on, so the new sky has been drawn under it before it goes.
        afterFrames(() => {
          veil.classList.add("is-leaving");
          holder.classList.remove("is-veiled");
          veil.addEventListener("transitionend", () => veil.remove(), { once: true });
          setTimeout(() => veil.remove(), 1000);
        });
      };
      startArt(holder);
      lift();
      return;
    }
    startArt(holder);
  }

  //: **Regenerate glides (INBOX 686**, the owner: "can you add a smooth
  //: animation for regenerating the notebook constelation??"). It used to tear
  //: the sketch down and mount a new one, so the sky changed in one frame. Now
  //: the live sketch is retargeted: every star eases from where it is drawn to
  //: its place in the new arrangement, a star with no partner fades and grows
  //: in where it lands, one left over fades out where it stands, and the lines
  //: (which read wrong while their stars are travelling) fade out and come back
  //: as the stars settle. A second Regenerate mid-way starts from the drawn
  //: positions, so nothing jumps.
  //:
  //: The bound the owner's ask is measured against: no star moves more than an
  //: eighth of its journey between two frames. A cubic ease-out starts at three
  //: times the average speed, so at the sketch's thirty frames a second over
  //: 800 ms the first frame would be 0.125 of the way, exactly on the line;
  //: the glide runs at sixty (`ART_GLIDE_FPS`) and drops back when it settles,
  //: which halves it. Measured first with the wall clock, the first frame was
  //: still 0.14 of the way: it was drawn 30 to 50 ms after the click, and a
  //: busy machine's late frames did the same mid-glide. Hence the glide's own
  //: clock below. `scratchpad/ui-sweeps/constellation686.js` measures it.
  const ART_GLIDE_MS = 800;
  const ART_GLIDE_FPS = 60;
  //: The most of the glide's clock one frame may spend: 25 ms is three fifths
  //: of an eighth of the journey even at the ease's fastest, its first frame.
  const ART_GLIDE_STEP_MS = 25;
  //: The quick cross-fade that replaces the glide when interface animations are
  //: off or less motion is asked for: a change of picture, not a journey.
  const ART_FADE_MS = 200;

  function artEaseOut(u) {
    const k = 1 - Math.min(1, Math.max(0, u));
    return 1 - k * k * k;
  }

  //: The ease of a glide that interrupts another: it leaves at rest, so a second Regenerate has no kick
  //: (the ease-out's first step is 3 times the average, 13 to 16 px against 7; this one peaks at 1.5 times).
  function artEaseSoft(u) {
    const k = Math.min(1, Math.max(0, u));
    return k * k * (3 - 2 * k);
  }

  //: The lines' strength through a glide: from wherever they were (a glide
  //: interrupted while they were half gone starts from half), out by a third
  //: of the way, held out while the stars cross, back in over the last half.
  function artLineFade(from, u) {
    if (u <= 0.3) return from * (1 - u / 0.3);
    if (u <= 0.5) return 0;
    return artEaseOut((u - 0.5) / 0.5);
  }

  //: Pair the stars drawn now with the next arrangement's. `shown` carries what
  //: the last frame drew (`x`, `y`, `vis`, `drawSize`); each next star gets a
  //: `from` (a partner's drawn state, or nothing: it grows in where it lands);
  //: unpaired shown stars, and stars still fading from an earlier glide, leave.
  function artRetarget(shown, leaving, next) {
    const key = (s) => `${s.cat}\u0000${s.idx}`;
    const drawn = new Map(shown.map((s) => [key(s), s]));
    for (const star of next) {
      const was = drawn.get(key(star));
      star.from = was ? { x: was.x, y: was.y, vis: was.vis ?? 1, size: was.drawSize ? was.drawSize / (was.grown || 1) : was.size } : { x: null, y: null, vis: 0, size: 0 };
      if (was) [star.x, star.y] = [was.x, was.y];
      drawn.delete(key(star));
    }
    const gone = [...leaving, ...drawn.values()].filter((s) => (s.vis ?? 1) > 0.01);
    return gone.map((s) => ({ ...s, from: { x: s.x, y: s.y, vis: s.vis ?? 1, size: s.drawSize ?? s.size } }));
  }

  //: Fewer notes than this draw a sky that reads as a placeholder.
  const ART_MIN_NOTES = 3;

  //: The error state: what did not arrive and a Retry, in place of the picture
  //: and its controls (the dashboard's own failed-widget shape).
  function artFailed(body, message) {
    if (!body?.isConnected) return;
    stopArt();
    for (const el of body.querySelectorAll(":scope > .art-holder, :scope > .art-foot, :scope > .art-legend")) el.remove();
    const box = document.createElement("div");
    box.className = "empty-state art-failed";
    box.setAttribute("role", "status");
    const line = document.createElement("p");
    line.textContent = message;
    const retry = smallButton("ph:arrow-clockwise Try again", "Draw the constellation again", () => {
      box.remove();
      renderArtWidget(body);
    });
    box.append(line, retry);
    body.appendChild(box);
  }

  //: What a sky says it is, on the card and in the larger view.
  const ART_SAYS = "Notebook constellation. Arrow keys walk the notes, Enter opens one, Space looks closer at its category.";

  //: The names the stars carry. A sky without them is still a sky, so a slow or refused answer costs the names only.
  const ART_NAMES_MS = 5000;

  async function renderArtWidget(body) {
    const run = ++artRun;
    //: A second draw into the same card (the background art changed) replaced
    //: nothing: the owner saw two constellations, the first one empty (owner, 2026-11-10).
    for (const el of body.querySelectorAll(":scope > .art-holder, :scope > .art-foot, :scope > .art-legend, :scope > .dash-empty, :scope > .art-failed")) el.remove();
    //: **Its own empty, first-run and error states** (L-ui-modernisation-289, the
    //: owner: "this panel looks like a demo"). A failed count is no basis for an
    //: empty sky (DESIGN.md, "A surface whose data did not arrive"), and the
    //: count has a deadline (`fetchDashStats`), so the wait ends in one or the other.
    let stats;
    let notes;
    let between;
    try {
      const ask = (path) => apiJson(path, { timeoutMs: ART_NAMES_MS }).catch(() => null);
      [stats, notes, between] = await Promise.all([fetchDashStats(), ask("/insights/sky"), ask("/insights/sky/between")]);
      artUnnamed = !notes;
      notes ||= []; //: the stars come from the counts then, unnamed; the caption says so
    } catch {
      if (run === artRun) artFailed(body, "The note counts for this picture didn't load.");
      return;
    }
    if (run !== artRun) return;
    const filed = (stats.categories || []).filter((cat) => cat.count > 0).length;
    const total = stats.total_entries || 0;
    if (total < ART_MIN_NOTES || !filed) {
      stopArt();
      const more = ART_MIN_NOTES - total;
      dashEmpty(
        body,
        total === 0
          ? "Your sky fills in as you write: a star for each note, a cluster for each category."
          : more > 0
            ? `${nounCount(more, "more note")} and your sky appears: a star for each note, a cluster for each category.`
            : "Your sky appears once a note is filed in a category.",
        total < ART_MIN_NOTES ? { label: "ph:pencil-simple Write a note", run: "capture" } : { label: "ph:folders Open Notes", run: "tab", tab: "notes" }
      );
      return;
    }
    const holder = document.createElement("div");
    holder.className = "art-holder";
    holder.tabIndex = 0;
    holder.setAttribute("role", "application");
    holder.setAttribute("aria-label", ART_SAYS);

    //: From the counts in hand, in the same pass (L-ui-modernisation-408): a second ask came back as a second
    //: request when the counts took over 2 s, and the card grew 394 to 413px under columns already placed.
    const counts = (stats.categories || []).filter((cat) => cat.count > 0);
    const groups = counts.map(({ name, count }) => ({
      name,
      count,
      hue: categoryHue(name),
      notes: notes.filter((note) => note.category === name),
      between: artBetween(between, name),
    }));
    [artGroups, artRest] = [groups.slice(0, CATEGORIES), groups.slice(CATEGORIES)];
    const legend = document.createElement("div");
    legend.className = "art-legend";
    legend.setAttribute("role", "group");
    legend.setAttribute("aria-label", "Categories the sky has no room to name");

    const foot = document.createElement("div");
    foot.className = "row art-foot";
    const caption = document.createElement("div");
    caption.className = "muted art-caption";
    caption.setAttribute("aria-live", "polite");
    const controls = document.createElement("div");
    controls.className = "row art-controls";
    //: One way in and one menu, so the line and its controls share a row on a phone too (L-general-4816).
    const pictureRows = [
      {
        label: "ph:dice-five {name:rearrange}",
        title: "A fresh arrangement of the same notes",
        run() {
          artNonce += 1;
          //: The live sketch glides to it (INBOX 686).
          if (artInstance) artInstance.regenerate();
          else startArt(holder);
        },
      },
      { label: "ph:floppy-disk Save PNG", title: "Save this artwork as an image", run: () => artInstance?.saveSettled() },
    ];
    controls.append(smallButton("ph:arrows-out Larger view", "The sky with room for names, and its months", () => artOpenView()), kebabMenu(pictureRows, "This picture"));
    const words = document.createElement("div");
    words.className = "art-words";
    words.append(artNow(stats.per_day, notes), caption);
    foot.append(words, controls);
    body.append(holder, legend, foot);
    startArt(holder);
  }

  //: How many links a category shares with each of the others: the more, the nearer they stand (dash-art-sky.js `artSeats`).
  function artBetween(shared, name) {
    const mine = (Array.isArray(shared) ? shared : []).filter(([a, b]) => a === name || b === name);
    return Object.fromEntries(mine.map(([a, b, links]) => [a === name ? b : a, links]));
  }

  const artOnPhone = () => window.matchMedia("(max-width: 599.98px)").matches;

  //: **What is new, in words** (L-ui-modernisation-6600: it was a few glints and nothing said so): how many notes this
  //: week, where most of them went, and the newest star, which opens
  //: the sky at it (a private note is counted, not a star). `perDay` ends today, as the counts have it.
  let artTell = null;
  function artNow(perDay, notes) {
    artTell = null;
    const line = document.createElement("p");
    line.className = "art-now";
    const newest = notes.reduce((last, note) => (!last || new Date(note.created_at) > new Date(last.created_at) ? note : last), null);
    line.hidden = !newest || !perDay;
    if (line.hidden) return line;
    const week = perDay.slice(-7).reduce((sum, count) => sum + count, 0);
    const since = new Date().setHours(0, 0, 0, 0) - 6 * 86_400_000;
    const fresh = notes.filter((note) => new Date(note.created_at) >= since);
    const most = [...new Set(fresh.map((note) => note.category))].find((name) => fresh.filter((note) => note.category === name).length * 2 > week);
    const where = most && week > 1 ? `, most in ${most}` : "";
    const open = smallButton("", "Read the newest note in the larger view", () => artOpenView(newest.id));
    open.className = "linklike";
    //: Its words are its name: a phone's are the week's count.
    open.removeAttribute("aria-label");
    const said = week ? `${week.toLocaleString()} new this week` : "Nothing new this week";
    let brief = null;
    //: On a phone the words are the way to it, on one row with the controls (L-ui-modernisation-6402): said again
    //: when a phone is turned or a window narrowed.
    artTell = () => {
      if (brief === artOnPhone()) return;
      brief = artOnPhone();
      open.textContent = brief ? said : newest.title;
      line.replaceChildren(...(brief ? [open] : [`${said}${where}. Newest star: `, open]));
    };
    artTell();
    return line;
  }

  //: The larger view (dash-art-view.js), fetched the first time it is asked for: the card does not pay for it.
  //: `note` is the one it opens at.
  async function artOpenView(note) {
    const files = ["/js/dash-art-read.js", "/js/dash-art-move.js", "/js/dash-art-view.js"].map((file) => artStill.view || lazyScript(file));
    if (!(await Promise.all(files)).every(Boolean)) return lazyLoadFailed("The larger view");
    const parts = { startArt, groups: artGroups, rest: artRest, says: ART_SAYS.replace("opens one", "reads one"), holdsStill: artHoldsStill };
    artStill.view({ note, open: () => artOpenView(), ...parts, again: () => (artNonce += 1), follow: () => artInstance?.regenerate() });
  }

  //: **Each category is named once** (the owner, 2026-12-22): in the sky, with its count. Under it are only the names
  //: that lost letters for want of room, and the categories past the eight a sky draws.
  function artLegend(body, clusters) {
    const legend = body?.querySelector(".art-legend");
    if (!legend) return;
    const cut = new Set(clusters.filter((c) => c.cut).map((c) => c.name));
    const unsaid = [...artGroups.filter((group) => cut.has(group.name)), ...artRest];
    const row = (cat) => {
      const drawn = cut.has(cat.name);
      const count = document.createElement("span");
      count.className = "muted";
      count.textContent = cat.count;
      const item = smallButton("", drawn ? `Look closer at ${cat.name}` : `The notes in ${cat.name}`, () => {
        if (drawn) artInstance?.focus(artInstance.focused() === cat.name ? null : cat.name);
        else showCategoryNotes(cat.name);
      });
      item.classList.remove("icon-only");
      item.removeAttribute("aria-label");
      item.classList.add("art-legend-item");
      if (drawn) item.setAttribute("aria-pressed", String(artInstance?.focused() === cat.name));
      item.dataset.category = cat.name;
      item.append(categoryMark(cat.name), document.createTextNode(cat.name), count);
      return item;
    };
    const room = artLastWidth < 480 ? ART_UNSAID_NARROW : ART_UNSAID;
    //: One name left over takes no more room than the words saying so.
    const said = unsaid.length > room + 1 ? unsaid.slice(0, room) : unsaid;
    legend.replaceChildren(...said.map(row));
    if (said.length === unsaid.length) return;
    const more = smallButton(`${unsaid.length - said.length} more`, "", () => {
      legend.replaceChildren(...unsaid.map(row));
      legend.children[said.length]?.focus();
    });
    more.classList.add("art-legend-item");
    legend.append(more);
  }

  //: The line under the sky, and which category's button is down: what the picture is, or what is in the
  //: category being looked at with the way to its notes.
  function artSay(body, name) {
    for (const item of body.querySelectorAll(".art-legend-item[aria-pressed]")) item.setAttribute("aria-pressed", String(item.dataset.category === name));
    const caption = body.querySelector(".art-caption");
    const group = artGroups.find((g) => g.name === name);
    if (!caption) return;
    if (!group) {
      if (artUnnamed) {
        const retry = smallButton("ph:arrow-clockwise Try again", "Ask for the notes again", async () => {
          await renderArtWidget(body);
          body.querySelector(".art-holder")?.focus({ preventScroll: true });
        });
        caption.replaceChildren("The notes behind the stars didn't load.", retry);
      } else if (artGroups.every((g) => !g.notes.length)) caption.textContent = "Private notes stay unnamed here. Press a category to look closer.";
      else caption.textContent = artReads();
      return;
    }
    const newest = group.notes.length < group.count ? `, the newest ${group.notes.length} here` : "";
    const show = smallButton("ph:arrow-right Show in Notes", `The notes in ${name}`, () => showCategoryNotes(name));
    caption.replaceChildren(`${name}: ${nounCount(group.count, "note")}${group.notes.length ? newest : ""}`, show);
  }

  //: What stands under a sky once it is laid out: the names it had no room for, and the line that reads it (said
  //: before, it could only be the general one).
  function artSaid(body, clusters, focused) {
    if (!body) return;
    artTell?.();
    artLegend(body, clusters);
    artSay(body, focused);
  }

  //: How to read the sky that is up: only what is in it, the least plain of it first, then what a press does; on a
  //: phone that alone, beside the controls (L-ui-modernisation-6402: it and Larger view were two rows).
  function artReads() {
    if (artOnPhone()) return "Tap to name a star.";
    const reads = [];
    if (artSky.some((star) => star.links.length || star.far.length)) reads.push("A line is a link.");
    if (artGroups.some((group) => group.notes.length && group.count > group.notes.length)) reads.push("Dust is older notes.");
    if (artSky.some((star) => star.fresh)) reads.push("A ringed star is this week's.");
    const tap = window.matchMedia("(pointer: coarse)").matches ? "Tap" : "Press";
    return [...reads.slice(0, 2), reads.length ? `${tap} a category to look closer.` : `${tap} a star for its note, a category to look closer.`].join(" ");
  }

  const ART_HEIGHT = 280;
  //: Save PNG's width, whatever the sky's own: a page printed at 300 dots an inch is about 3,000 across.
  const ART_PRINT_PX = 3200;
  //: What the dashboard's constellation draws at. See `p.setup` below for why thirty.
  const ART_FRAME_RATE = 30;
  //: How long the drift runs after the pointer was last on the card or Regenerate was
  //: pressed, and how long after the sketch mounts (see `attendUntil`).
  const ART_ATTEND_MS = 8000;
  const ART_SETTLE_MS = 1500;
  //: How faint the other categories go while one is looked at.
  const ART_DIM = 0.14;

  //: Whether the drift rests: nothing is moving to finish (`calm`) and the attention window ran out, a modal is open
  //: over it or a switch that asks for stillness is on (read each frame: it can be turned on while the sky drifts).
  function artShouldRest(calm, attendUntil, holder) {
    return calm && (performance.now() > attendUntil || artHoldsStill() || artCovered(holder));
  }

  //: The live list, not a search of the page: that search was a fifth of the script of every frame.
  const artModals = document.getElementsByClassName("modal-overlay");
  function artCovered(holder) {
    for (const modal of artModals) if (!modal.classList.contains("hidden")) return !modal.contains(holder);
    return false;
  }

  //: **Every switch that means "stop moving things", not only the OS hint**: the app's own Motion
  //: setting (`reducedMotionWanted` is both), Interface animations, Performance mode, Battery-efficient
  //: mode (INBOX 260) and the Power table's row for art. Not `bg-motion`: that is the background's own.
  function artHoldsStill() {
    return (
      reducedMotionWanted() ||
      document.documentElement.dataset.uiMotion === "off" ||
      (typeof perfModeOn === "function" && perfModeOn()) ||
      batteryModeOn() ||
      !Power.allows("art")
    );
  }

  //: Where the sky is looked at from: the whole of it, or close to one category, kept inside the
  //: picture's edges, or in the middle of the larger view, which goes on past them (`free`).
  function artView(width, height, cluster, free = false) {
    //: A band is the whole sky already: closer would push its first and last months out of it.
    const near = cluster && !cluster.band;
    const k = near ? Math.min(3, Math.max(1.25, Math.min(width / (cluster.rx * 2 + Math.min(120, width / 6)), height / (cluster.ry * 2 + 80)))) : 1;
    const within = (at, size) => free ? at : Math.min(size - size / 2 / k, Math.max(size / 2 / k, at));
    return { k, x: cluster ? within(cluster.x, width) : width / 2, y: cluster ? within(cluster.y + 8, height) : height / 2 };
  }

  //: The furthest in the larger view goes.
  const ART_NEAREST = 5;

  //: One frame's step from `now` to `aim`, both plain numbers by name; true once it is there.
  function artApproach(now, aim, step) {
    let there = true;
    for (const key of Reflect.ownKeys(aim)) {
      const left = aim[key] - (now[key] ?? 1);
      if (Math.abs(left) < 0.004) now[key] = aim[key];
      else {
        now[key] = (now[key] ?? 1) + left * step;
        there = false;
      }
    }
    return there;
  }

  //: How much of the view may lie past the sky's edge, moved by hand.
  const ART_SLACK = 0.35;

  //: `to` with no more than `slack` of the open view past the sky's edge, so there is always some of it; and with none
  //: allowed, as when the view is all the way out, in the middle again. A view that was already past it (`was`) is let stay.
  function artKept(to, was, slack, sky, open) {
    const kept = { k: to.k };
    for (const [i, axis] of ["x", "y"].entries()) {
      const shown = open[i] / to.k;
      const over = Math.min(ART_SLACK, slack) * shown;
      //: The middle of what is open is this far from the middle of the view.
      const off = (sky[i] / to.k - shown) / 2;
      let [low, high] = [shown / 2 - over + off, sky[i] - shown / 2 + over + off];
      if (low > high) low = high = sky[i] / 2 + off;
      if (slack >= ART_SLACK) [low, high] = [Math.min(low, was[axis]), Math.max(high, was[axis])];
      kept[axis] = Math.min(high, Math.max(low, to[axis]));
    }
    return kept;
  }

  //: The view of the whole sky in the `w` by `h` of it that nothing lies over.
  function artWide(width, height, [w, h]) {
    const k = Math.min(w / width, h / height);
    return { k, x: width / 2 + (width - w) / 2 / k, y: height / 2 + (height - h) / 2 / k };
  }

  //: The way into the sky: the view as it is and as it is heading, and how lit each category is. `sx` and
  //: `sy` put a point of the sky on the screen; `moving` while it is on its way, `step` a frame of that.
  //: `cover()` is the note that is read, those it is linked to and what lies over the sky's right or foot (dash-art-read.js).
  function artCamera(cover) {
    let [width, height] = [0, 0];
    //: Where a person has put the view, or the category they are in: what it goes back to when a note is closed.
    let home = null;
    let view = null;
    let aim = null;
    //: The note framed, and what it is linked to: another is framed when it is read, the same one never twice.
    let framed = null;
    let near = new Set();
    //: By category, and `read` for how far the sky has given way to the note that is read.
    const read = Symbol("read");
    let light = { [read]: 0 };
    let lightAim = {};
    let pace = 0.16;
    const frame = () => {
      const covered = cover?.();
      camera.open = [width - (covered?.right ?? 0), height - (covered?.foot ?? 0)];
      framed = covered?.star ?? null;
      if (framed) near = new Set([framed, ...covered.near]);
      lightAim[read] = Number(Boolean(framed));
      return framed ? artFrame(home, width, height, { ...covered, open: camera.open }) : home;
    };
    const go = (cut) => {
      camera.moving = !cut && !artHoldsStill();
      if (!camera.moving) [view, light] = [{ ...aim }, { ...lightAim }];
    };
    const put = (to, slack, cut) => {
      pace = 0.3;
      home = aim = artKept(to, aim, slack, [width, height], camera.open);
      go(cut);
    };
    const camera = {
      moving: false,
      focused: null,
      open: [0, 0],
      zoom: () => view.k,
      //: Whether it is as far out and as far in as it goes.
      ends: () => ({ least: aim.k <= Math.min(1, home.k), most: aim.k >= ART_NEAREST }),
      //: A star grows more slowly than the sky does: closer, there is more room between them, not only more of each.
      grown: () => view.k ** -0.45,
      lit: (name) => light[name] ?? 1,
      //: The note that is read and those it is linked to are lit wherever they are, and the others give way.
      part(star) {
        const own = light[star.cat] ?? 1;
        return near.has(star) ? own + (1 - own) * light[read] : own * (1 - 0.55 * light[read]);
      },
      sx: (x) => (x - view.x) * view.k + width / 2,
      sy: (y) => (y - view.y) * view.k + height / 2,
      //: Look at `name`'s cluster, or at all of them: at once when nothing may move or the sky is new (`cut`).
      look(name, clusters, size, cut) {
        [width, height] = size;
        pace = 0.16;
        camera.focused = name;
        home = artView(width, height, clusters.find((c) => c.name === name), Boolean(cover));
        lightAim = Object.fromEntries(clusters.map((c) => [c.name, !name || c.name === name ? 1 : ART_DIM]));
        aim = frame();
        go(cut);
      },
      //: A note was read, or closed.
      show() {
        const covered = cover?.();
        if (covered && covered.star === framed) return;
        pace = 0.16;
        aim = frame();
        go();
      },
      //: Closer by `by` about a place on the screen, the middle of what is in the open unless one is given.
      closer(by, at = camera.open.map((size) => size / 2), cut = false) {
        const [dx, dy, least] = [at[0] - width / 2, at[1] - height / 2, Math.min(1, aim.k)];
        const k = Math.min(ART_NEAREST, Math.max(least, aim.k * by));
        put({ k, x: aim.x + dx / aim.k - dx / k, y: aim.y + dy / aim.k - dy / k }, by < 1 ? k / least - 1 : ART_SLACK, cut);
      },
      //: The sky moved by so much of the screen, as a hand moves it.
      slide: (dx, dy, cut = false) => put({ k: aim.k, x: aim.x - dx / aim.k, y: aim.y - dy / aim.k }, ART_SLACK, cut),
      //: The whole sky, in what is in the open.
      wide() {
        pace = 0.16;
        home = artView(width, height);
        aim = artWide(width, height, camera.open);
        go();
      },
      step() {
        const there = artApproach(view, aim, pace);
        camera.moving = !(artApproach(light, lightAim, 0.16) && there);
      },
      apply(ctx) {
        ctx.translate(width / 2, height / 2);
        ctx.scale(view.k, view.k);
        ctx.translate(-view.x, -view.y);
      },
      //: The whole sky, evenly lit, while `run` draws it: what Save PNG saves.
      whole(run) {
        const was = [view, light];
        [view, light] = [artView(width, height), { [read]: 0 }];
        run();
        [view, light] = was;
      },
    };
    return camera;
  }

  //: How far the glide is, 0 to 1, a frame on. Its own clock, advanced by each drawn frame and by no more than
  //: `ART_GLIDE_STEP_MS` per frame: it starts at the first frame drawn after the click, not at the click, and a late
  //: frame (a busy machine) stalls the glide rather than jumping it.
  function artGlideStep(glide, now) {
    if (glide.last !== null) glide.elapsed += Math.min(now - glide.last, ART_GLIDE_STEP_MS);
    glide.last = now;
    return Math.min(1, glide.elapsed / ART_GLIDE_MS);
  }

  //: Stars with no place in the new sky fade where they stand, gone by six tenths of the way so the arrivals are not
  //: crowded by them.
  function artLeave(leaving, u) {
    const out = artEaseOut(Math.min(1, u / 0.6));
    for (const dot of leaving) dot.vis = dot.from.vis * (1 - out);
    return leaving;
  }

  //: The old picture over the new, going.
  //: What is there gives way as this comes, as neither has a ground of its own to cover the other with.
  function artOver(ctx, picture, strength, width, height) {
    ctx.globalCompositeOperation = "destination-in";
    ctx.globalAlpha = 1 - strength;
    ctx.fillStyle = "#000";
    ctx.fillRect(0, 0, width, height);
    ctx.globalCompositeOperation = "lighter";
    ctx.globalAlpha = strength;
    ctx.drawImage(picture, 0, 0, width, height);
    ctx.globalCompositeOperation = "source-over";
    ctx.globalAlpha = 1;
  }

  //: The clouds behind the stars, and during a glide those they came from, going.
  function artBehind(ctx, ground, going, strength, width, height) {
    ctx.drawImage(ground, 0, 0, width, height);
    if (going) artOver(ctx, going, strength, width, height);
  }

  //: The canvas Save PNG saves, `draw({ ctx, scale })` having painted the sky on it, over `ground`.
  function artPrint(width, height, ground, draw) {
    const scale = ART_PRINT_PX / width;
    const print = document.createElement("canvas");
    print.width = ART_PRINT_PX;
    print.height = Math.round(height * scale);
    const ctx = print.getContext("2d");
    ctx.scale(scale, scale);
    draw({ ctx, scale });
    ctx.globalCompositeOperation = "destination-over";
    ctx.fillStyle = ground;
    ctx.fillRect(0, 0, width, height);
    return print;
  }

  function artCopy(canvas) {
    const copy = document.createElement("canvas");
    copy.width = canvas.width;
    copy.height = canvas.height;
    copy.getContext("2d").drawImage(canvas, 0, 0);
    return copy;
  }

  //: Where each star is drawn at `t`: drifting about its place, or `e` of the way there from where it was.
  //: The drift goes on under the glide: a star eases from where it was
  //: drawn towards its new place as that place drifts, so it arrives on
  //: the moving point rather than on a still one and then lurching.
  //: `grown` is how large a star is at the view's nearness.
  function artPlaceStars(particles, t, gliding, e, { lit, grown }) {
    for (const dot of particles) {
      const x = dot.baseX + Math.cos(t + dot.phase) * dot.amp;
      const y = dot.baseY + Math.sin(t * 1.3 + dot.phase) * dot.amp;
      const from = gliding ? dot.from : null;
      dot.x = from && from.x !== null ? from.x + (x - from.x) * e : x;
      dot.y = from && from.y !== null ? from.y + (y - from.y) * e : y;
      dot.grown = grown;
      dot.vis = from ? from.vis + (1 - from.vis) * e : 1;
      dot.drawSize = (from ? from.size + (dot.size - from.size) * e : dot.size) * grown;
      dot.lit = lit(dot);
    }
  }

  //: **Drawn in the same task as its card, from data already in hand**: no wait stands between the empty
  //: holder and the sky, so there is no state in which the card can go on waiting (the owner's endless
  //: skeleton, 2026-12-22). What can still go wrong says so, with Retry.
  //: `view` is the larger view's own (dash-art-view.js): its groups, size and what it draws over the stars; the card has none.
  function startArt(holder, view = null) {
    artPainted = artPaint();
    //: A recolour of the sky in hand keeps the category being looked at; a new card starts wide.
    const looked = view ? view.looked : artHolder === holder && artInstance ? artInstance.focused() : null;
    if (!view) {
      stopArt();
      artHolder = holder;
    }
    const groups = view ? view.groups : artGroups;
    //: The larger view rests and wakes on its own, so it keeps its own time.
    const clock = view ? (view.clock ??= { ...artClock }) : artClock;
    const pixels = Math.ceil(window.devicePixelRatio) || 1;
    // data-mode is always resolved to light or dark, including under "System".
    const dark = resolvedTheme() === "dark";
    //: What the sky stands on, for the rim that keeps a line off the letters and for the picture that is saved.
    const rim = getComputedStyle(holder).getPropertyValue("--modal-bg-opaque").trim();
    const font = getComputedStyle(document.body).fontFamily;

    const sketch = (p) => {
      let particles = [];
      let clusters = [];
      let ground = null;
      let [width, height] = [0, view ? view.height : ART_HEIGHT];
      //: The glide in hand (INBOX 686): when it began, how strong the lines
      //: were then, the ground it leaves, and the stars still fading out. `null` at rest.
      let glide = null;
      //: The quick cross-fade's picture of the old sky, and when it began.
      let fade = null;
      //: When the card left the view (`sight` below), 0 while it is in view.
      let hiddenSince = 0;
      //: **The drift runs while somebody is looking** (INBOX 1501: the scene was
      //: 60 percent of the script on a Dashboard click at 4x, a loop nothing
      //: needed). It runs `ART_SETTLE_MS` after the sketch mounts, and `ART_ATTEND_MS` after a
      //: Regenerate and after the pointer last moved over the card, then the sketch
      //: rests with its last frame on the canvas, no loop and no timer, and a
      //: pointer over the card, a focus in it or a Regenerate wakes it.
      let attendUntil = performance.now() + ART_SETTLE_MS;
      //: The star under the pointer or the keys.
      let held = null;
      const camera = view ? (view.camera = artCamera(() => view.reader.cover())) : artCamera();
      const lit = view ? (star) => camera.part(star) * view.born(star) : camera.part;

      const compose = (scale) => {
        const next = artLayout(groups, width, height, artNonce);
        return { ...next, ground: artGround(next.clusters, { width, height, dark, scale, dusty: !view }) };
      };
      const arrange = () => {
        const next = compose(pixels);
        ({ clusters, ground } = next);
        if (view) view.shine(next.stars); else artSky = next.stars;
        return next.stars;
      };
      //: `settled` draws the arrangement the glide is heading for, whatever
      //: point it has reached: what Save PNG saves.
      const scene = (t, settled = false, onto = { ctx: p.drawingContext, ground, scale: pixels }) => {
        const { ctx } = onto;
        const now = p.millis();
        const u = glide && !settled ? artGlideStep(glide, now) : 1;
        const e = glide?.soft ? artEaseSoft(u) : artEaseOut(u);
        artPlaceStars(particles, t, u < 1, e, { lit, grown: camera.grown() });
        const lines = u < 1 ? artLineFade(glide.lineFrom, u) : 1;
        ctx.save();
        ctx.clearRect(0, 0, width, height);
        camera.apply(ctx);
        artBehind(ctx, onto.ground, u < 1 ? glide.ground : null, 1 - e, width, height);
        view?.under(ctx, clusters, dark);
        artDrawLines(ctx, particles, lines, { dark, zoom: camera.zoom() });
        if (!settled) for (const star of new Set([view?.reader.star, held])) if (star) artDrawHeld(ctx, star, { dark, zoom: camera.zoom() });
        const leaving = u < 1 ? artLeave(glide.leaving, u) : [];
        artDrawStars(ctx, leaving.concat(particles), t, dark);
        ctx.restore();
        const ink = { rim, dark, font, scale: onto.scale };
        artLabels(ctx, clusters, { view: camera, strength: lines, lit: view ? (name) => camera.lit(name) * view.named(name) : camera.lit, ...ink });
        if (!settled) (view?.over || artSkyNames)(ctx, { stars: particles, clusters, camera, held, width, height, strength: lines, ink });
        if (held && !settled) artRing(ctx, camera.sx(held.x), camera.sy(held.y), (held.drawSize / 2) * camera.zoom() + 5, dark);
        if (fade && !settled) artOver(ctx, fade.snap, 1 - Math.min(1, (now - fade.start) / ART_FADE_MS), width, height);
      };
      const drift = () => artDriftAt(p.rested, clock);
      const paint = () => width && scene(drift());

      //: The still path's change of picture: the old one fades off the new one.
      const crossFade = () => {
        fade = { snap: artCopy(p.drawingContext.canvas), start: p.millis() };
        glide = null;
        p.frameRate(ART_FRAME_RATE);
        p.loop();
      };

      //: Regenerate (INBOX 686): the next arrangement, reached by a glide, or
      //: by a cross-fade when interface animations are off or less motion is
      //: asked for (read now, not at build: the switch may have moved since).
      p.regenerate = () => {
        if (!width) return;
        attend();
        touch.clear();
        if (camera.focused) p.focus(null);
        const before = ground;
        const next = arrange();
        if (artHoldsStill()) {
          crossFade();
          particles = next;
          return;
        }
        const u = glide ? Math.min(1, glide.elapsed / ART_GLIDE_MS) : 1;
        const lineFrom = glide && u < 1 ? artLineFade(glide.lineFrom, u) : 1;
        const leaving = artRetarget(particles, glide && u < 1 ? glide.leaving : [], next);
        glide = { elapsed: 0, last: null, lineFrom, leaving, ground: before, soft: u < 1 && !!glide };
        particles = next;
        p.frameRate(ART_GLIDE_FPS);
      };
      //: Save PNG takes the settled sky, whole, then puts the frame in hand back
      //: before the browser paints, so the save never shows on screen.
      p.saveSettled = () => {
        const whole = (onto) => camera.whole(() => scene(drift(), true, { ...onto, ground: compose(onto.scale).ground }));
        p.saveCanvas("tessellate-constellation", "png", artPrint(width, height, rim, whole));
        paint();
      };
      //: For the larger view: a frame now, and the drift woken.
      p.repaint = () => paint();
      p.stepBack = () => (held ? touch.clear() : p.focus(null));
      p.attend = () => attend();
      //: What the stars are drawn at, for the sweep that measures the glide.
      p.artStars = () => particles;
      p.focused = () => camera.focused;
      p.focus = (name) => {
        touch.clear();
        const still = artHoldsStill();
        if (still) crossFade();
        camera.look(name, clusters, [width, height]);
        if (view) view.say(name);
        else artSay(holder.parentElement, name);
        if (!still) attend();
      };

      p.setup = () => {
        width = view ? view.width : artLastWidth;
        p.createCanvas(width || 300, height);
        //: **Thirty frames a second, for a drift that takes twenty seconds to
        //: go round.** A star moves about a fiftieth of a pixel between frames at sixty,
        //: which nobody can see and everybody's battery pays for. Halving is safe
        //: because `scene` runs off the clock below, not a frame count.
        p.frameRate(ART_FRAME_RATE);
        if (artHoldsStill()) rest(); // one still frame: no animation for reduced-motion users
        if (!width) return; // the observer's width is a frame on: a sky at a guess was drawn and never seen (119 ms at 4x)
        particles = arrange();
        camera.look(looked, clusters, [width, height], true);
        paint();
        if (!view) artSaid(holder.parentElement, clusters, camera.focused);
      };
      //: Resting stops the loop and the drift clock with it (`artClock.skip`): the stars go on from
      //: where they stood. `p.rested` is the moment it began, 0 while it draws.
      const rest = () => {
        p.noLoop();
        p.rested ||= performance.now();
      };
      const wake = () => {
        if (!p.rested) return;
        clock.skip(p.rested);
        p.rested = 0;
        if (!hiddenSince) p.loop();
      };
      //: Somebody is at the card: the window starts again, and a rest ends. Not while a star is
      //: held: the sky stands still under a pointer that is on one, so it can be read and pressed.
      const attend = () => {
        attendUntil = performance.now() + ART_ATTEND_MS;
        if (!held && !artHoldsStill()) wake();
      };
      p.draw = () => {
        if (hiddenSince) {
          p.noLoop();
          return;
        }
        //: Nothing is drawn behind a modal (INBOX 1620 f); attention ends the rest.
        if (artShouldRest(!glide && !fade && !camera.moving && !view?.tick(), attendUntil, holder)) {
          rest();
          return;
        }
        //: Nor while the cards settle, unseen (`.dash-filling`): the glimpse begins when the grid is shown.
        if (holder.closest(".dash-filling")) {
          attendUntil = Math.max(attendUntil, performance.now() + ART_SETTLE_MS);
          return;
        }
        if (camera.moving) {
          camera.step();
          p.frameRate(camera.moving || glide ? ART_GLIDE_FPS : ART_FRAME_RATE);
        }
        paint();
        const now = p.millis();
        if (glide && glide.elapsed >= ART_GLIDE_MS) {
          glide = null;
          if (!camera.moving) p.frameRate(ART_FRAME_RATE);
        }
        if (fade && now - fade.start >= ART_FADE_MS) fade = null;
      };
      //: The width comes from the observer's own entry: it reports after layout,
      //: so reading `clientWidth` here forced another one when a keystroke or a
      //: late widget had dirtied the page (INBOX 1465: 64 to 89 ms).
      const resync = (reported) => {
        if (!holder.isConnected) return;
        const next = Math.round(reported?.width ?? holder.clientWidth);
        const tall = view || holder.dataset.fills ? Math.round(reported?.height ?? holder.clientHeight) : height; //: the card keeps its made height unless its holder says it fills its place
        // A transient 0 mid-reflow must not shrink the canvas to nothing.
        if (!next || !tall || (next === width && tall === height)) return;
        [width, height] = [next, tall];
        if (!view) artLastWidth = next;
        p.resizeCanvas(width, height);
        glide = null;
        held = null;
        particles = arrange();
        camera.look(camera.focused, clusters, [width, height], true);
        //: **Paint the new size at once.** `resizeCanvas` clears the canvas and
        //: a resting or hidden sketch draws nothing after it (INBOX
        //: 1620, measured: 0 star pixels after a window resize at rest).
        scene(drift());
        if (!view) artSaid(holder.parentElement, clusters, camera.focused);
      };
      const sizeJob = { read: (entries) => entries?.at(-1)?.contentRect, write: resync }; // a job on the shared observer: the repaint waits for every read
      observeSize(holder, sizeJob);
      //: **Rests while scrolled out of view or on another tab** (audit 1029 row 38: on a long
      //: Dashboard this scene was 185 ms of every 3 s at 1x with the card off
      //: screen). The clock moves on by the time away, as after the idle rest,
      //: so the drift picks up where it was last drawn.
      const sight = new IntersectionObserver((told) => {
        //: The last of them is now: a busy page hears "gone" and "back" at once, and the first left the sky stopped.
        const entry = told.at(-1);
        if (!entry.isIntersecting) {
          hiddenSince ||= performance.now();
          return;
        }
        if (!hiddenSince) return;
        //: A sketch that rested before it left the view keeps its rest's own count
        //: of the time away (`wake`), so the two are not added twice.
        if (!p.rested) clock.skip(hiddenSince);
        hiddenSince = 0;
        //: Back in view with the window gone: no frame is drawn, the canvas
        //: kept its last (a tab click costs the art nothing).
        if (!p.rested) performance.now() > attendUntil ? rest() : p.loop();
        else if (fade) p.loop(); // a cross-fade it left half way
      });
      sight.observe(holder);
      const unattend = artAttention(holder, attend);
      const touch = artStill.touch(holder, {
        stars: () => (view ? view.within(particles) : particles),
        clusters: () => clusters,
        zoom: camera.zoom,
        place: (point) => ({ x: camera.sx(point.x), y: camera.sy(point.y), ...view?.reader.leaves(point), width: camera.open[0], height: camera.open[1] }),
        held: () => held,
        focused: () => camera.focused,
        focus: (name) => p.focus(name),
        reader: view?.reader,
        hold(star) {
          held = star;
          paint();
          if (!star) attend();
          else if (!glide && !fade && !camera.moving) rest();
        },
      });
      p.remove = ((original) => () => {
        //: The time it stood still goes with it, so the next sketch (a theme change) draws these stars where they are.
        clock.skip(p.rested || hiddenSince);
        observeSize.stop(holder, sizeJob);
        sight.disconnect();
        touch.stop();
        unattend();
        original.call(p);
      })(p.remove);
    };

    //: Everything but a theme change's veil (`refreshArtForTheme`).
    holder.replaceChildren(...holder.querySelectorAll(":scope > .art-veil"));
    if (view) return artStill(sketch, holder);
    try {
      artInstance = artStill(sketch, holder);
    } catch (error) {
      console.error(error);
      artFailed(holder.parentElement, "This picture couldn't be drawn.");
    }
  }

  //: The file's whole surface: what the stand-in and dashboard-widgets.js call (ranked row 37a).
  artStill.hue = categoryHue; // the screensaver's sky keeps its hues, not the names (screensaver-control.js)
  Object.assign(window, { renderArtWidget, dashArtRefresh: refreshArtForTheme });
  //: Read by scratchpad/ui-sweeps/constellation686.js; a property, not a name in the shared scope.
  renderArtWidget.sweep = { get artInstance() { return artInstance; } };
})();
