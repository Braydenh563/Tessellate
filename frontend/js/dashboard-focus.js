// dashboard-focus.js: dashboard random note, tag cloud and focus timer, out of dashboard.js (L-world-class-914 size cap).
// Classic script, loaded right after dashboard.js, so top-level order is unchanged.

// A plain char-count slice can land inside an unclosed `![alt](url` or
// `[text](url`, the truncated tail then has no closing `)`, so INLINE_MD
// never matches it and it prints as literal markdown source instead of
// rendering (or vanishing) as intended. Reported live as "the Rediscover
// widget doesn't render images or sketches", plausible root cause: a
// sketch note is a caption plus `![...](...)`, and the reference is exactly
// what a mid-string cut most often lands inside. Backs the cut up to just
// before the last unclosed `[`/`![` before the limit, if there is one.

(() => {
  function truncateMarkdownSafe(text, limit) {
    if (text.length <= limit + 1) return text;
    let cut = limit;
    const openBracket = text.lastIndexOf("[", cut);
    if (openBracket !== -1) {
      const closeParen = text.indexOf(")", openBracket);
      if (closeParen === -1 || closeParen >= cut) {
        cut = text[openBracket - 1] === "!" ? openBracket - 1 : openBracket;
      }
    }
    return text.slice(0, cut).trimEnd() + "…";
  }

  // --- rediscover a random note ------------------------------------------------

  async function renderRandomNoteWidget(body) {
    // **Scored, not random, once there is enough notebook to score.**
    // WORLD_CLASS_PLAN 15, I4: a notebook that only ever shows you what you
    // just wrote is a diary, and the thing a notebook can do that a pile of
    // files cannot is bring back the note you would never have thought to look
    // for. The backend (`ai/resurface.py`) ranks by three facts a person can
    // check, age, links and opens, and this is the surface the plan asks for.
    //
    // The random pick below is kept, not replaced, and it is the right answer
    // for a small notebook: `MIN_NOTEBOOK` in resurface.py refuses to rank at
    // all under ten notes, because "the three most faded" out of five notes is
    // the same three for ever, which teaches people to ignore the panel. So
    // `/resurface` answers with nothing there and this falls through to the
    // shuffle, which is what that size actually wants.
    const cards = await apiJson("/resurface?limit=3&unprompted=1", { silent: true, cacheMs: 30000 }).catch(() => null);
    //: A quiet hour (L-general-2321): no old note is offered, ranked or shuffled.
    if (cards?.quiet) {
      body.replaceChildren();
      dashEmpty(body, "Old notes are not suggested during your quiet hours.", { label: "ph:moon Quiet hours", run: "tab", section: "adapt" });
      return;
    }
    const items = (cards && cards.items) || [];
    if (items.length) {
      paintFadedNotes(body, items);
      return;
    }
    await renderRandomShuffle(body);
  }

  // Three notes slipping out of reach, each with the reason it was chosen and
  // a way to say "never again". The dismissal is a correction
  // (`POST /learned/corrections`), the same store the filing and search
  // corrections use, so sending a card away is a decision the notebook keeps
  // rather than a thirty-second reprieve.
  function paintFadedNotes(body, items) {
    body.replaceChildren();
    const list = document.createElement("div");
    list.className = "faded-list";
    for (const item of items) {
      const card = document.createElement("div");
      card.className = "faded-card";

      const main = document.createElement("div");
      main.className = "faded-main";
      const title = document.createElement("button");
      title.type = "button";
      title.className = "linklike faded-title";
      title.textContent = noteNamePlain(item.title || "") || "Untitled note";
      //: One line, ellipsised, so the full title is the tooltip; the reason
      //: line beneath is what the row is for.
      title.title = `${title.textContent}: open in the Notes tab`;
      title.addEventListener("click", () => flashEntry(item.id));
      main.appendChild(title);

      if (item.reason) {
        const why = document.createElement("p");
        why.className = "muted faded-why";
        // The facts, not the score: "120 days old, no links, never opened" is
        // checkable and "0.82" is not.
        why.textContent = item.reason;
        main.appendChild(why);
      }
      card.appendChild(main);

      //: Icon-only, in its own column: the worded label under a
      //: three-line title put every row's control at a different height and
      //: the widget read as a stack of uneven blocks (INBOX 216). The words
      //: stay as the name and the tooltip.
      //: Keep is an open counted (the card leaves it alone for a month); Link opens the note picker.
      const gone = () => {
        card.remove();
        // Emptied: ask again rather than leaving a blank panel, the next three are already ranked.
        if (!list.querySelector(".faded-card")) renderRandomNoteWidget(body);
      };
      const keep = smallButton("ph:check", "Keep: leave it alone for a month", async () => {
        await apiJson(`/entries/${item.id}?open=true`);
        clearApiCache();
        gone();
      });
      const link = smallButton("ph:link", "Link it to another note", async () => beginOrCompleteLink(await apiJson(`/entries/${item.id}`)));
      const dismiss = smallButton("ph:x", "Not again: stop showing this note here", async () => {
        dismiss.disabled = true;
        try {
          const said = { kind: "dismiss_resurface", subject: { entry_id: item.id } };
          const made = await apiJson("/learned/corrections", { method: "POST", body: JSON.stringify(said) });
          pushCorrectionUndo("Hid a note from Rediscover", said, made, () => renderRandomNoteWidget(body));
          gone();
        } catch (error) {
          dismiss.disabled = false;
        }
      });
      dismiss.classList.add("faded-dismiss");
      const actions = document.createElement("span");
      actions.className = "faded-actions";
      actions.append(keep, link, adaptPace.menu("resurface", title.textContent), dismiss);
      card.appendChild(actions);
      list.appendChild(card);
    }
    body.appendChild(list);
    //: I9: what Rediscover was told to hide, and why, is in Learned from your notes.
    body.appendChild(openSettingsModal.learnedLink(""));
  }

  async function renderRandomShuffle(body) {
    const entries = await loadSurface(body, "your notes", dashEntries);
    if (!entries) return;
    if (!entries.length) {
      dashEmpty(body, "Save some notes and one will resurface here.", { label: "ph:plus New note", run: "capture" });
      return;
    }

    // "Another" has to actually show another one.
    //
    // Reported as broken, and it was: the pick was uniform over every note
    // WITH REPLACEMENT, so it could hand back the note already on screen and
    // the click did nothing. That is not rare, it is 1 in N, so a tenth of
    // clicks on a ten-note notebook, half of them on two notes, and every
    // single one when there is only one note to show. Excluding the current
    // note makes the button keep its promise.
    let current = null;

    const paint = () => {
      body.replaceChildren();
      const pool = entries.filter((e) => e.id !== (current && current.id));
      const note = (pool.length ? pool : entries)[
        Math.floor(Math.random() * (pool.length || entries.length))
      ];
      current = note;
      // Rendered as markdown, like every other place a note's text is shown.
      // It was `textContent`, so a note written with a heading, a list or any
      // emphasis surfaced here as its raw source, `## Schedule` and `**bold**`
      // spelled out: which makes the one widget whose whole job is to make an
      // old note appealing show it at its least readable.
      //
      // A <div>, not a <p>: renderMarkdown appends block elements, and a <p>
      // containing a <ul> is invalid markup that browsers fix by closing the
      // paragraph early, which drops the styling this class carries.
      const text = document.createElement("div");
      text.className = "random-note";
      //: renderMarkdown has no `[[...]]`; the list rows unwrap it the same way (L-ui-modernisation-67).
      renderMarkdown(text, truncateMarkdownSafe(wikiLinks.words(stripFrontmatter(note.content)), 239));
      body.appendChild(text);

      // A sketch's picture is never in `note.content` at all: the sketch pad
      // saves a caption as the note's text and the drawing as a real
      // Attachment (saveSketch), a completely different mechanism from a
      // pasted/dropped image's inline `![](...)`. Any renderer that only
      // reads content, this one included, showed nothing for a sketch note, 
      // "the widget doesn't render... sketches", reported directly. Same
      // .attachment-thumb treatment the note-card list already gives an
      // attached image, so a sketch resurfaced here looks the way it does
      // everywhere else.
      const images = (note.attachments || []).filter((a) => a.is_image);
      if (images.length) {
        const row = document.createElement("div");
        row.className = "entry-links";
        for (const attachment of images) {
          const wrap = document.createElement("span");
          wrap.className = "thumb-wrap";
          const img = document.createElement("img");
          img.className = "attachment-thumb";
          sayPictureName({ ...attachment, original_name: attachment.filename }, (called) => {
            img.alt = called;
            img.title = `${called}: click to view full size`;
          });
          attachmentObjectUrl(attachment)
            .then((url) => (img.src = url))
            .catch(() => wrap.remove());
          img.addEventListener("click", () => {
            openLightbox(
              images.map((a) => ({ filename: a.filename, getUrl: () => attachmentObjectUrl(a), openUrl: `/files/${a.id}` })),
              images.indexOf(attachment)
            );
          });
          wrap.appendChild(img);
          row.appendChild(wrap);
        }
        body.appendChild(row);
      }

      const meta = document.createElement("div");
      meta.className = "entry-meta";
      const filed = chip(note.category || "Uncategorised", "tag");
      paintCategoryDot(filed, note.category || "Uncategorised");
      meta.appendChild(filed);
      const when = document.createElement("span");
      when.className = "entry-date";
      when.textContent = new Date(note.created_at).toLocaleDateString();
      meta.appendChild(when);
      body.appendChild(meta);

      const row = document.createElement("div");
      row.className = "row";
      const another = smallButton("ph:dice-five Another", "Show a different note", paint);
      if (entries.length < 2) {
        // There is no other note to show. A live-looking button that cannot do
        // anything is the exact shape of "this control is broken", say why
        // instead.
        another.disabled = true;
        another.title = "Your only note so far";
        another.setAttribute("aria-description", "This is your only note so far, write another and it'll shuffle.");
      }
      row.appendChild(another);
      row.appendChild(
        smallButton("ph:note Open", "Open this note in the Notes tab", () => flashEntry(note.id))
      );
      body.appendChild(row);
    };
    paint();
  }

  // --- weighted tag cloud ------------------------------------------------------

  async function renderTagCloudWidget(body) {
    const tags = await loadSurface(body, "your tag cloud", async () => (await dashFigures()).all.tags?.rows || []);
    if (!tags) return;
    if (!tags.length) {
      dashEmpty(body, "Tag some notes and your cloud grows here.", { label: "ph:tag Show untagged notes", run: "untagged" });
      return;
    }
    const max = tags[0].value;
    const cloud = document.createElement("div");
    cloud.className = "tag-cloud";
    //: Size alone says how often: fading the rare ones as well took their words under the contrast floor.
    for (const { label: tag, value: count } of tags) {
      // Font size scales with frequency (0.8rem – 1.7rem).
      const weight = count / max;
      const item = chip(tag, "tag", () => filterNotesByTag(tag));
      item.style.fontSize = `${(0.8 + weight * 0.9).toFixed(2)}rem`;
      item.title = `${nounCount(count, "note")} tagged “${tag}”`;
      cloud.appendChild(item);
    }
    body.appendChild(cloud);
  }

  // --- focus timer (dashboard widget) -----------------------------------------
  // State lives at module level so it keeps running while the widget re-renders
  // (e.g. when you switch away and back to the dashboard).
  //
  // **Redesigned** (UI_MODERNISATION V8, INBOX 829): a ring that empties as the
  // time runs, the time large inside it; the lengths as one segmented control
  // with a stepper for any other; Start and Pause one filled button; at the end
  // a chime, a notification (the bell and the system's) and, when Breaks is on,
  // a five-minute break that starts by itself; and today's focused minutes,
  // kept per day in this browser.
  //: `unsaved`: seconds focused since the last save to today's count, written
  //: on every pause and end rather than every second.
  let focusTimer = { remaining: 0, total: 25 * 60, running: false, mode: "focus", focusTotal: 25 * 60, unsaved: 0 };
  const FOCUS_PRESETS = [5, 15, 25, 50, 60];
  const FOCUS_BREAK_MIN = 5;
  const FOCUS_SVG = "http://www.w3.org/2000/svg";
  const FOCUS_RING_R = 52;

  function focusTimeLabel(seconds) {
    const m = Math.floor(seconds / 60);
    const s = seconds % 60;
    return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  }

  //: Seconds focused today, in this browser: "YYYY-MM-DD:seconds".
  function focusTodaySeconds(add = 0) {
    const day = new Date().toLocaleDateString("en-CA");
    const [stored, seconds] = String(prefs.get("focusToday", "")).split(":");
    let total = stored === day ? Number(seconds) || 0 : 0;
    if (add) {
      total += add;
      prefs.set("focusToday", `${day}:${total}`);
    }
    return total;
  }

  function focusRing() {
    const svg = document.createElementNS(FOCUS_SVG, "svg");
    svg.setAttribute("viewBox", "0 0 120 120");
    svg.setAttribute("class", "focus-ring-svg");
    svg.setAttribute("aria-hidden", "true");
    for (const name of ["focus-ring-track", "focus-ring-fill"]) {
      const circle = document.createElementNS(FOCUS_SVG, "circle");
      circle.setAttribute("cx", "60");
      circle.setAttribute("cy", "60");
      circle.setAttribute("r", String(FOCUS_RING_R));
      circle.setAttribute("class", name);
      if (name === "focus-ring-fill") {
        circle.id = "focus-ring-fill";
        const length = 2 * Math.PI * FOCUS_RING_R;
        circle.setAttribute("stroke-dasharray", String(length));
      }
      svg.appendChild(circle);
    }
    return svg;
  }

  //: `root` is the widget's own body while it is being built: it is not in the
  //: page yet, so `$()` found nothing and the ring and the time stayed empty
  //: until something ticked (owner, 2026-10-12: "didnt properly load").
  function paintFocusTimer(root = document) {
    const $ = (id) => root.querySelector(`#${id}`) || document.getElementById(id);
    const shown = focusTimer.remaining || focusTimer.total;
    const display = $("focus-timer-display");
    if (display) display.textContent = focusTimeLabel(shown);
    const mode = $("focus-ring-mode");
    if (mode) mode.textContent = focusTimer.mode === "break" ? "Break" : focusTimer.running || focusTimer.remaining ? "Focus" : `${Math.round(focusTimer.total / 60)} min`;
    const fill = $("focus-ring-fill");
    if (fill) {
      const length = 2 * Math.PI * FOCUS_RING_R;
      fill.style.strokeDashoffset = String(length * (1 - shown / focusTimer.total));
    }
    $("focus-ring")?.classList.toggle("is-break", focusTimer.mode === "break");
    const toggle = $("focus-timer-toggle");
    if (toggle) setLabel(toggle, focusTimer.running ? "ph:pause Pause" : focusTimer.remaining ? "ph:play Resume" : "ph:play Start");
    for (const button of root.querySelectorAll(".focus-presets-seg button")) {
      const chosen = focusTimer.mode === "focus" && Number(button.dataset.minutes) * 60 === focusTimer.focusTotal;
      button.setAttribute("aria-pressed", String(chosen));
      button.classList.toggle("active", chosen);
    }
    //: Not while it is being typed in: a repaint would put the old figure back under the caret.
    const step = $("focus-step-value");
    if (step && document.activeElement !== step) step.value = String(Math.round(focusTimer.focusTotal / 60));
    const today = $("focus-today");
    if (today) {
      const seconds = focusTodaySeconds() + focusTimer.unsaved;
      const minutes = Math.floor(seconds / 60);
      today.textContent = minutes ? `${minutes} min focused today` : seconds ? "Under a minute focused today" : "Nothing focused yet today";
    }
  }

  function focusTimerTick() {
    if (focusTimer.remaining > 0) {
      focusTimer.remaining -= 1;
      if (focusTimer.mode === "focus") focusTimer.unsaved += 1;
      paintFocusTimer();
      if (focusTimer.remaining === 0) focusTimerEnded();
    }
  }

  //: Two soft notes from Web Audio: no file to fetch, and quiet enough for a
  //: library. The context is made here, after the Start press that allows it.
  function focusChime() {
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      [880, 660].forEach((hz, i) => {
        const tone = ctx.createOscillator();
        const gain = ctx.createGain();
        tone.frequency.value = hz;
        const at = ctx.currentTime + i * 0.35;
        gain.gain.setValueAtTime(0.0001, at);
        gain.gain.exponentialRampToValueAtTime(0.2, at + 0.03);
        gain.gain.exponentialRampToValueAtTime(0.0001, at + 0.6);
        tone.connect(gain).connect(ctx.destination);
        tone.start(at);
        tone.stop(at + 0.65);
      });
      setTimeout(() => ctx.close().catch(() => {}), 1500);
    } catch {
      // No Web Audio: the notification still says it.
    }
  }

  function focusTimerEnded() {
    stopFocusTimer();
    focusChime();
    const wasBreak = focusTimer.mode === "break";
    const minutes = Math.round(focusTimer.total / 60);
    const title = wasBreak ? "Break over" : `Focus session done: ${minutes} min`;
    const detail = wasBreak ? "Start the next session when you are ready." : `${Math.floor(focusTodaySeconds() / 60)} min focused today.`;
    notify("Tessellate", `${title}. ${detail}`);
    recordNotification({ kind: "task", title, detail, key: `focus:${Date.now()}` });
    toast(`${title}. ${detail}`);
    if (!wasBreak && prefs.bool("focusBreaks", false)) {
      focusTimer.mode = "break";
      focusTimer.total = FOCUS_BREAK_MIN * 60;
      focusTimer.remaining = 0;
      startFocusTimer();
      return;
    }
    focusTimer.mode = "focus";
    focusTimer.total = focusTimer.focusTotal;
    focusTimer.remaining = 0;
    paintFocusTimer();
  }

  function startFocusTimer() {
    if (focusTimer.running) return;
    if (focusTimer.remaining <= 0) focusTimer.remaining = focusTimer.total;
    focusTimer.running = true;
    askNotificationPermission();
    secondTick.add(focusTimerTick);
    paintFocusTimer();
  }

  function stopFocusTimer() {
    focusTimer.running = false;
    secondTick.remove(focusTimerTick);
    if (focusTimer.unsaved) {
      focusTodaySeconds(focusTimer.unsaved);
      focusTimer.unsaved = 0;
    }
    paintFocusTimer();
  }

  function setFocusTimer(minutes) {
    stopFocusTimer();
    focusTimer.mode = "focus";
    focusTimer.focusTotal = Math.max(1, Math.min(180, Math.round(minutes))) * 60;
    focusTimer.total = focusTimer.focusTotal;
    focusTimer.remaining = 0;
    paintFocusTimer();
  }

  //: The stepper: one minute at a time below 10, five at a time from there, 1 to 180.
  //: `dir` is 1 for longer, -1 for shorter; from 12, shorter is 10 and longer is 15.
  function focusStep(dir) {
    const now = Math.round(focusTimer.focusTotal / 60);
    let next;
    if (dir > 0) next = now < 10 ? now + 1 : (Math.floor(now / 5) + 1) * 5;
    else next = now <= 10 ? now - 1 : (Math.ceil(now / 5) - 1) * 5;
    setFocusTimer(Math.max(1, Math.min(180, next)));
  }

  // async to match the widget contract in renderDashboard (render() must
  // return a promise).
  async function renderFocusTimerWidget(body) {
    const ring = document.createElement("div");
    ring.id = "focus-ring";
    ring.className = "focus-ring";
    const face = document.createElement("div");
    face.className = "focus-ring-face";
    const mode = document.createElement("span");
    mode.id = "focus-ring-mode";
    mode.className = "focus-ring-mode";
    const display = document.createElement("div");
    display.id = "focus-timer-display";
    display.className = "focus-timer-display focus-ring-time";
    display.setAttribute("role", "timer");
    face.append(mode, display);
    ring.append(focusRing(), face);
    body.appendChild(ring);

    const presets = document.createElement("div");
    presets.className = "row focus-presets";
    const seg = document.createElement("div");
    seg.className = "seg focus-presets-seg";
    seg.setAttribute("role", "group");
    seg.setAttribute("aria-label", "Session length");
    for (const mins of FOCUS_PRESETS) {
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.minutes = String(mins);
      button.textContent = `${mins}`;
      button.title = `${mins} minutes`;
      button.addEventListener("click", () => setFocusTimer(mins));
      seg.appendChild(button);
    }
    const stepper = document.createElement("div");
    stepper.className = "focus-stepper";
    stepper.setAttribute("role", "group");
    stepper.setAttribute("aria-label", "Any length");
    const value = document.createElement("input");
    value.id = "focus-step-value";
    value.type = "number";
    value.min = "1";
    value.max = "180";
    value.step = "1";
    value.inputMode = "numeric";
    value.className = "focus-step-value";
    value.setAttribute("aria-label", "Minutes, 1 to 180");
    value.title = "Type any length from 1 to 180 minutes";
    //: Typed minutes (any 1 to 180): a figure that is not one puts the current length back.
    const typed = () => {
      if (value.value.trim() === "" || !Number.isFinite(Number(value.value))) return paintFocusTimer();
      setFocusTimer(Number(value.value));
      value.value = String(Math.round(focusTimer.focusTotal / 60));
    };
    value.addEventListener("change", typed);
    value.addEventListener("keydown", (event) => {
      if (event.key === "Enter") typed();
    });
    const unit = document.createElement("span");
    unit.className = "muted focus-step-unit";
    unit.textContent = "min";
    stepper.append(
      smallButton("ph:minus", "Shorter: one minute below 10, else five", () => focusStep(-1)),
      value,
      unit,
      smallButton("ph:plus", "Longer: one minute below 10, else five", () => focusStep(1))
    );
    presets.append(seg, stepper);
    body.appendChild(presets);

    const controls = document.createElement("div");
    controls.className = "row focus-controls";
    const toggle = smallButton("ph:play Start", "Start or pause the timer", () => {
      if (focusTimer.running) stopFocusTimer();
      else startFocusTimer();
    }, false);
    toggle.id = "focus-timer-toggle";
    const reset = smallButton("ph:arrow-counter-clockwise Reset", "Reset the timer", () => {
      focusTimer.remaining = 0;
      focusTimer.mode = "focus";
      focusTimer.total = focusTimer.focusTotal;
      stopFocusTimer();
    });
    reset.classList.add("quiet");
    const breaks = document.createElement("label");
    breaks.className = "check-row focus-breaks";
    breaks.title = `${FOCUS_BREAK_MIN}-minute break after each session`;
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = prefs.bool("focusBreaks", false);
    box.addEventListener("change", () => prefs.set("focusBreaks", box.checked ? "1" : "0"));
    const words = document.createElement("span");
    words.textContent = "Breaks";
    breaks.append(box, words);
    controls.append(toggle, reset, breaks);
    body.appendChild(controls);

    const today = document.createElement("p");
    today.id = "focus-today";
    today.className = "muted focus-today";
    body.appendChild(today);

    //: The Clock's line and button (utility-tools.js, INBOX 1551), drawn when that module is in.
    ensureModule("utilities").then(() => utilityOps.focusRow(body));

    paintFocusTimer(body);
  }

  // --- wiring (moved out of app.js's own wiring block, §88.3) -----------------------
  //
  // These two listener groups used to sit inside app.js's general wiring, far
  // from the code they drive (the same "scattered, not one block" shape the
  // roadmap warned about). Moving only the function *definitions* out and
  // leaving these `addEventListener` calls behind in app.js would have been
  // the exact hazard documents.js's split found: `$("features-close")
  // .addEventListener("click", closeFeatures)` passes `closeFeatures` as a
  // bare identifier, resolved the moment this line runs, and this line runs
  // at app.js's own top-level, parse-time pass, before dashboard.js (loaded
  // after app.js) has defined it. Left behind, that throws `ReferenceError`
  // and aborts the rest of app.js's synchronous top-level code, same as
  // `initDocSidebarTabs()` did. The other listeners here wrap their calls in
  // arrow functions, which resolve the name lazily at click time rather than
  // at registration time, so they were never actually at risk, but keeping
  // the whole related group together here is clearer than splitting it by
  // which handlers happen to be safe.
  //: Edit layout is a row of the dock's menu; Done is the edit line's own
  //: button, the one way out of the mode, so it is the only place this id is.
  //: Not in a surface's hook: #dash-edit is on the Dashboard, in the page from boot (L-general-1894, dashstay).
  $("dash-edit").addEventListener("click", async () => {
    const leaving = dashEditMode;
    dashEditMode = !dashEditMode;
    //: The button just pressed is hidden with its line: the focus goes back to
    //: the menu it came from rather than to the page's body, once the render
    //: has rebuilt that menu (it replaces the opener).
    await renderDashboard();
    //: **Focus once the new grid has drawn** (L-general-1787): a focus asks whether its target is rendered, so
    //: right after the render it styled and laid out the whole rebuilt dashboard, forced (2560x1504 dpr 2 at 4x:
    //: entering 27 to 52ms, Done 14 to 29ms). In a task after the next frame the page is clean. Not if the
    //: person has moved focus meanwhile.
    const was = document.activeElement;
    const refocus = (go) => afterFrames(() => setTimeout(() => {
      const at = document.activeElement;
      if (!at || at === was || at === document.body) go();
    }), 1);
    if (leaving) refocus(() => $("dash-customise")?.querySelector("button")?.focus());
    //: The edit line is plain text (audit 1031 N28: a hidden `role=status` is read
    //: out when it later shows, and 25 such regions exist at once); the one
    //: status region says what began.
    else {
      //: Entering: the menu row that was pressed is gone with its menu, so focus goes to Done, the mode's first control (L-ui-modernisation-359).
      //: From the tiles' own ⋯ it goes to the first tile (`editFrom`, app-features.js).
      const from = renderDashboard.editFrom;
      renderDashboard.editFrom = "";
      refocus(() => {
        const tile = from && document.querySelector(from);
        if (tile) return tile.focus();
        $("dash-edit")?.focus({ preventScroll: true });
      });
      announce("Editing layout. Every tile and widget has a menu to move or remove it. Done or Escape ends it.");
    }
  });

  // Widget picker modal (roadmap §26): a dedicated surface alongside "Edit
  // layout" above, not a replacement for it.
  $("dash-widgets-open").addEventListener("click", () => {
    $("dash-widgets-search").value = "";
    renderDashWidgetsList();
    $("dash-widgets-dialog").showModal();
  });
  $("dash-widgets-search").addEventListener("input", (e) => renderDashWidgetsList(e.target.value));
  // Tools & features browser (opened from the dashboard quick links).
  $("features-close").addEventListener("click", closeFeatures);
  $("features-search").addEventListener("input", (e) => renderFeatures(e.target.value));
  wireBackdropClose($("features-overlay"), () => closeFeatures());

  // --- The four widgets for what the dashboard could not previously see -------
  //
  // Registered in DASH_WIDGETS above, where the reasoning for the set lives.
  // All four follow the shape every widget here already uses: an async function
  // taking the widget's own `body` element, reading `allEntries` or one cached
  // `apiJson`, and rendering an empty state that says what to do rather than
  // "no data".

  /** A row that opens something other than a note, styled like `.dash-list`. */
  function dashActionRow(ul, { title, meta, onOpen, hint, thumb, chip = null, obj = "" }) {
    const li = document.createElement("li");
    if (obj) li.dataset.obj = obj;
    if (thumb) {
      li.classList.add("dash-has-thumb");
      li.appendChild(thumb);
    }
    const text = document.createElement("span");
    text.className = "dash-list-text";
    //: `chip` stands in for the plain title when the row is a thing the app has
    //: a chip for: a mind map, so far. Not *beside* the title: the chip already
    //: carries the title, and drawing both would say the same words twice on one
    //: row. The chip passed here is the non-interactive form (`mapChip`'s own
    //: comment says why), because this `<li>` is already `role="button"`.
    const titleEl = chip || document.createElement("span");
    if (!chip) {
      titleEl.className = "dash-list-title";
      titleEl.textContent = title;
    }
    text.appendChild(titleEl);
    if (meta) {
      const metaEl = document.createElement("span");
      metaEl.className = "dash-list-preview";
      metaEl.textContent = meta;
      text.appendChild(metaEl);
    }
    li.appendChild(text);
    li.title = hint || "Open";
    // A row that does something is a control, so it answers to the keyboard and
    // announces itself as one, `li.addEventListener("click")` alone (the shape
    // `miniEntryList` uses) is invisible to a screen reader and unreachable by
    // Tab.
    li.tabIndex = 0;
    li.setAttribute("role", "button");
    //: A list holds only list items (WCAG 1.3.1); these rows are buttons, so the
    //: list is a group of them.
    if (!ul.hasAttribute("role")) ul.setAttribute("role", "group");
    const go = () => onOpen();
    li.addEventListener("click", go);
    li.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        go();
      }
    });
    ul.appendChild(li);
  }

  //: **The pace of one kind of suggestion** (L-general-2321), one name in the shared scope. `rows` is
  //: "More of this" and "Less of this" for a card's own menu, `menu` the two on their own, `quiet` whether
  //: this is a quiet hour. `kind` is the one accept and dismiss are learned under (`learning.KINDS` less
  //: the prefix; "tag" for suggested tags). Undo takes the press back by its token, not the opposite press.
  const adaptPace = {
    rows(kind) {
      return [
        { action: "more", icon: "thumbs-up", name: "More of this", title: "Show more suggestions like this one", said: "You will see more of these." },
        { action: "less", icon: "thumbs-down", name: "Less of this", title: "Show fewer suggestions like this one", said: "You will see fewer of these." },
      ].map(({ action, icon, name, title, said }) => ({
        label: `ph:${icon} ${name}`,
        title,
        run: async () => {
          let token = null;
          const press = async () => (token = (await apiJson("/adapt/signal", { method: "POST", body: JSON.stringify({ kind, action }) })).undo);
          const back = async () => token && (await api(`/adapt/undo/${token}`, { method: "POST" }));
          try {
            await press();
          } catch (error) {
            return toast(error.message, true);
          }
          if (token) offerUndo(name, said, back, press);
          else toast("Learn from what I do is off, so nothing was learned.");
        },
      }));
    },
    menu: (kind, label) => kebabMenu(adaptPace.rows(kind), `How often: ${label}`),
    quiet: async () => Boolean((await apiJson("/adapt/quiet", { silent: true, cacheMs: 60000 }).catch(() => null))?.quiet),
  };

  renderFocusTimerWidget.running = () => focusTimer.running; // the screensaver asks (screensaver-control.js)
  //: The tiles' own rows. Edit opens Edit layout, the one mode for tiles and widgets, on the first tile.
  function dashQuickItems() {
    const items = [];
    if (!dashEditMode) {
      items.push({
        label: "ph:pencil-simple Edit quick access",
        title: "Edit the Quick access tiles", description: "Add, remove and reorder the Quick access tiles",
        run: async () => {
          await ensureModule("quickAccess");
          renderDashboard.editFrom = "#dash-quicklinks .quick-edit-tile .menu-wrap button";
          if (!dashEditMode) $("dash-edit").click();
        },
      });
    }
    //: The colours alone, keeping the tiles (INBOX 603). Only when one has been chosen.
    if (Object.keys(prefsCache?.dashboard_quick_tints || {}).length) {
      items.push({
        label: "ph:palette Reset highlights",
        title: "Reset the tile highlights", description: "No colours chosen: the first tile is highlighted again",
        run: async () => { await saveQuickTints({}); renderQuickLinks(); },
      });
    }
    items.push({
      label: "ph:arrow-counter-clockwise Reset quick access",
      title: "Reset the Quick access tiles", description: `Back to ${QUICK_START.map((l) => l.label).join(", ")}, the first highlighted`,
      run: async () => {
        const items = [];
        const tiles = prefsCache?.dashboard_quick_access;
        if (tiles?.length) items.push({ key: "tiles", label: "Tiles", detail: `Back to ${QUICK_START.map((l) => l.label).join(", ")}` });
        if (Object.keys(quickTints()).length) items.push({ key: "tints", label: "Highlights", detail: "The first tile is highlighted again" });
        const picked = await askReset("Reset Quick access", items, { same: "Quick access is already on its defaults." });
        if (!picked) return;
        const was = { tiles, tints: quickTints() };
        const put = async (ids, tints) => {
          if (picked.includes("tiles")) await saveQuickAccess(ids);
          if (picked.includes("tints")) await saveQuickTints(tints);
          renderQuickLinks();
        };
        await put([], {});
        toast("Quick access is reset.", false, { action: ["Undo", () => put(was.tiles || [], was.tints)] });
      },
    });
    return items;
  }

  Object.assign(window, { adaptPace, dashActionRow, dashQuickItems, focusChime, focusTodaySeconds });
  Object.assign(window, { renderFocusTimerWidget, renderRandomNoteWidget, renderTagCloudWidget });
})();
