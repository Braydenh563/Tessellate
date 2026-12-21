(() => {
  // first-run.js: the dashboard's first steps (WORLD_CLASS_PLAN 25c, Brief 49).
  // Three steps a new notebook is walked through, each ticked when it is done
  // rather than when it is pressed: your name, a first note, a first answer from
  // your notes (which needs no model). Beside them, once, the sample notebook:
  // a handful of example notes to explore, taken away again in one press
  // (`POST` and `DELETE /help/sample-notebook`). The card stays on the dashboard
  // until the three are done and the sample notes are gone, or until its menu's
  // Mark all as done or Hide Get started (INBOX 1301 D3); it
  // was the empty notebook's card only, so it went with the first note, before
  // the step that shows what the notes are for. Lazy: dashboard.js's
  // `renderFirstStepsLazy` fetches it while the steps may still be shown.

  //: Step two's line names the quick-note chord as it is bound now (rebindable),
  //: so a new notebook learns the fastest way to capture on its first screen
  //: (audit 1028 S72).
  function writeNoteHint() {
    const keys = typeof shortcuts === "object" && shortcuts?.quickNote?.keys;
    return `A half sentence is fine; add a #tag if you like.${keys ? ` ${keys} saves one from any tab.` : ""}`;
  }

  //: One in-flight read shared by the card, the Get started menu and the bell
  //: row: they asked at once at boot and each fetched the three lists (the
  //: second /help/sample-notebook, blind test 2026-10-31). It is dropped as
  //: soon as it settles, so a later press reads fresh.
  let firstStepsPending = null;

  function firstStepsState() {
    if (!firstStepsPending) {
      firstStepsPending = firstStepsRead().finally(() => {
        firstStepsPending = null;
      });
    }
    return firstStepsPending;
  }

  async function firstStepsRead() {
    const named = Boolean(((typeof prefsCache === "object" && prefsCache?.display_name) || "").trim());
    //: An answer from Ask is kept in the Ask history, a chat in the chat list:
    //: either one is the third step done. Only a count above 0 is taken from the
    //: badge: a 0 it read may predate the answer's record (the badge re-reads one
    //: frame after an answer, which can be before the server has kept it; E2E
    //: first-run, 2026-11-03), and a stale 0 left the step unticked.
    const [asks, chats, sample] = await Promise.all([
      askBadgeTotal ? { total: askBadgeTotal } : apiJson("/ask-history/stats", { cacheMs: 5000 }).catch(() => ({ total: 0 })),
      apiJson("/conversations?limit=1").catch(() => []),
      apiJson("/help/sample-notebook").catch(() => ({ live: 0, added: true })),
    ]);
    const samples = sample.live || 0;
    const noted = allEntries.length > samples;
    const asked = (asks.total || 0) > 0 || (Array.isArray(chats) && chats.length > 0);
    //: Mark all as done (INBOX 1301 D3) ticks every step, whatever was done.
    const marked = prefs.get("getStartedDone", "") === "1";
    return { named: named || marked, noted: noted || marked, asked: asked || marked, samples, offered: Boolean(sample.added) };
  }

  function firstStepButton({ number, done, icon, label, note, doneNote, run }) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "start-step";
    button.classList.toggle("is-done", done);
    const glyph = document.createElement("span");
    glyph.className = "start-step-icon";
    glyph.setAttribute("aria-hidden", "true");
    setLabel(glyph, done ? "ph:check-circle" : icon);
    const text = document.createElement("span");
    const title = document.createElement("strong");
    title.textContent = `${number}. ${label}`;
    const line = document.createElement("span");
    line.className = "muted";
    line.textContent = done ? doneNote : note;
    text.append(title, line);
    button.append(glyph, text);
    //: No `aria-label` when done: its note starts "Done.", and a name that is not
    //: the visible words fails WCAG 2.5.3 (axe label-content-name-mismatch).
    button.addEventListener("click", run);
    return button;
  }

  //: Step one is typed where it is asked: a name field in the tile, Enter
  //: saves it (`PUT /preferences`), rather than a door into Settings, Profile,
  //: whose Save button is three presses further on.
  function firstStepName(host) {
    const form = document.createElement("form");
    form.className = "start-step start-step-form";
    const glyph = document.createElement("span");
    glyph.className = "start-step-icon";
    glyph.setAttribute("aria-hidden", "true");
    setLabel(glyph, "ph:hand-waving");
    const text = document.createElement("span");
    const title = document.createElement("strong");
    title.textContent = "1. Your name";
    const input = document.createElement("input");
    input.type = "text";
    input.id = "first-steps-name";
    input.maxLength = 60;
    input.autocomplete = "given-name";
    //: Short enough to show whole after the tile's own "Your name": the field
    //: has 49px in the three-column card, so "Your first name" clipped to
    //: "Your firs".
    input.placeholder = "Type it";
    input.enterKeyHint = "done";
    input.setAttribute("aria-label", "Your name, for the greeting and Atlas");
    text.append(title, input);
    form.append(glyph, text);
    //: Leaving the field with a name in it saves it too: Enter is not on show
    //: anywhere, and a phone's keyboard may offer no key for it.
    input.addEventListener("change", () => {
      if (input.value.trim() && form.isConnected) form.requestSubmit();
    });
    let saving = false;
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (saving) return;
      const name = input.value.trim();
      //: Said, not silent, and focus kept on the step (audit 1030 Y9).
      if (!name) {
        toast("Type a name first, then press Enter.");
        input.focus();
        return;
      }
      saving = true;
      try {
        prefsCache = await apiJson("/preferences", { method: "PUT", noHistory: true, body: JSON.stringify({ display_name: name }) });
      } catch (err) {
        saving = false;
        toast(`Your name could not be saved: ${err.message}`, true);
        return;
      }
      renderDashboardGreeting();
      renderFirstSteps(host);
      host.querySelector("input, button")?.focus({ preventScroll: true });
    });
    return form;
  }

  async function firstStepsSample(host, add, event) {
    //: Eight saves, each indexed for search: seconds on a first launch, so the
    //: press says it is working and cannot be pressed twice.
    const button = event?.currentTarget;
    if (button) {
      setBusy(button, true, add ? "Adding the sample notes" : "Removing the sample notes");
    }
    let ids = [];
    try {
      if (add) {
        const made = await apiJson("/help/sample-notebook", { method: "POST" });
        ids = made.ids || [];
        toast(`Added ${made.created} sample notes. Try asking "where is the spare key?"`);
      } else {
        const gone = await apiJson("/help/sample-notebook", { method: "DELETE" });
        ids = gone.ids || [];
        //: In the bin, so the bin's Restore is the undo (rule 1.9: no new undo).
        toast(voiceLine("done", `Moved ${gone.binned} sample notes to the bin`));
      }
    } catch (err) {
      toast(`The sample notes could not be ${add ? "added" : "removed"}: ${err.message}`, true);
      renderFirstSteps(host);
      return;
    }
    //: The eight notes it touched, and the categories it made or emptied.
    await Promise.all([refreshEntries(ids), loadCategories()]);
    renderFirstSteps(host);
  }

  //: **Hide and Mark all as done** (INBOX 1301 D3, the owner: "the user should
  //: be able to hide or mark as complete the getting started button"). Both
  //: are this browser's preferences, as `firstStepsHidden` always was; Show Get
  //: started in the Customise menu (`dashCustomiseItems`) clears all three.
  //: **The way back, from anywhere** (INBOX 1304, the owner: "make sure there
  //: is a way to reshow the get started menu button"): Customise's row, the
  //: hide toast's Show again and the palette's Show Get started all run this;
  //: callers outside this file load it first (lazyScript), as it is lazy.
  function getStartedShow() {
    ["getStartedHidden", "getStartedDone", "firstStepsHidden"].forEach((key) => prefs.remove(key));
    revealTab("dashboard");
    renderFirstStepsLazy();
    renderDashMore();
  }

  function getStartedHide() {
    prefs.set("getStartedHidden", "1");
    prefs.set("firstStepsHidden", "1");
    $("dash-first-steps")?.replaceChildren();
    $("dash-start")?.replaceChildren();
    renderDashMore();
    toastAction("First steps are hidden. Settings, Help, Customise or the palette brings them back.", "Show again", getStartedShow);
  }

  function getStartedMarkDone() {
    prefs.set("getStartedDone", "1");
    prefs.set("firstStepsHidden", "1");
    $("dash-first-steps")?.replaceChildren();
    renderGetStarted();
    renderDashMore();
    toast("All the first steps are marked done.");
  }

  //: The card's own menu: the doors that were a row of buttons under the steps
  //: (a row that came and went as the sample notes did, so the card changed
  //: height), then the two ways to put the card away.
  function firstStepsMenuItems(host, state) {
    const items = [];
    if (state.samples) {
      items.push({ label: "ph:trash Remove the sample notes", title: "Move the sample notes to the bin", group: "notes", run: () => firstStepsSample(host, false) });
    } else if (!state.noted && !state.offered) {
      items.push({ label: "ph:books Try a sample notebook", title: "Add eight example notes to explore; remove them in one press", group: "notes", run: () => firstStepsSample(host, true) });
    }
    items.push(
      { label: "ph:backpack Bring notes in", title: "Import from a file or another app", group: "notes", run: () => openSettingsModal("data") },
      { label: "ph:plugs-connected Connect a model", title: "Pick or download the model Chat writes with; Atlas answers from your notes without one", group: "help", run: () => openSettingsModal("models") },
      { label: "ph:compass Take the tour", title: "Two minutes through what is here", group: "help", run: () => openTour("basics") },
      { label: "ph:book-open-text Read the manual", title: "Every help topic on one page", group: "help", run: () => lazyScript("/js/manual.js").then((ok) => ok && openManual()) },
      { label: "ph:checks Mark all as done", title: "Tick every step and put this card away", group: "away", run: getStartedMarkDone },
      { label: "ph:eye-slash Hide first steps", title: "Hide this card and the First steps button; Settings, Help or Customise shows them again", group: "away", run: getStartedHide }
    );
    return items;
  }

  //: **One compact checklist** (INBOX 1301 D2): a head row (the name, "1 of 3
  //: done", a progress bar, fold and menu) over three tiles of one fixed height,
  //: so ticking a step changes a tile's words, never the card's size. It was a
  //: centred 350px panel (658px on a phone) with a paragraph and a row of doors.
  function firstStepsCard(host, state) {
    const card = document.createElement("section");
    card.className = "card first-steps";
    card.setAttribute("aria-labelledby", "first-steps-title");
    const done = [state.named, state.noted, state.asked].filter(Boolean).length;
    const open = prefs.get("firstStepsCollapsed", "") !== "1";
    const head = document.createElement("div");
    head.className = "first-steps-head";
    const title = document.createElement("h2");
    title.id = "first-steps-title";
    //: Not "Your notebook is empty" again: the hero says so (INBOX 472). Says what
    //: the card is for; the dock button that reopens it is "First steps" (unslop 1103, 16).
    title.textContent = "Three steps to a working notebook";
    const count = document.createElement("span");
    count.className = "first-steps-count muted";
    count.textContent = `${done} of 3 done`;
    const bar = document.createElement("span");
    bar.className = "first-steps-progress";
    bar.setAttribute("role", "progressbar");
    bar.setAttribute("aria-label", "First steps done");
    bar.setAttribute("aria-valuemin", "0");
    bar.setAttribute("aria-valuemax", "3");
    bar.setAttribute("aria-valuenow", String(done));
    const fill = document.createElement("span");
    fill.className = "first-steps-fill";
    //: CSSOM, not a style attribute (the CSP); a transform, not a width.
    fill.style.transform = `scaleX(${done / 3})`;
    bar.appendChild(fill);
    const fold = smallButton("ph:caret-down", open ? "Fold the first steps" : "Show the first steps", () => {
      prefs.set("firstStepsCollapsed", open ? "1" : "0");
      renderFirstSteps(host);
    });
    fold.classList.add("ghost", "first-steps-fold");
    fold.setAttribute("aria-expanded", String(open));
    fold.setAttribute("aria-controls", "first-steps-body");
    const menu = kebabMenu(firstStepsMenuItems(host, state), "More about the first steps");
    head.append(title, count, bar, fold, menu);
    const steps = document.createElement("div");
    steps.className = "start-steps";
    steps.id = "first-steps-body";
    steps.hidden = !open;
    steps.append(
      state.named
        ? firstStepButton({
            number: 1, done: true, icon: "ph:hand-waving", label: "Your name",
            doneNote: "Done. Change it in Settings, Profile.",
            run: () => openSettingsModal("preferences"),
          })
        : firstStepName(host),
      firstStepButton({
        number: 2, done: state.noted, icon: "ph:pencil-simple", label: "Write a note",
        note: writeNoteHint(), doneNote: "Done. Write another any time.",
        run: () => startNewNote(),
      }),
      firstStepButton({
        number: 3, done: state.asked, icon: "ph:chat-circle", label: "Ask your notes",
        note: "An answer from your notes, no AI model needed.", doneNote: "Done. Ask again from Notes, Ask.",
        run: () => openAskFromDashboard(),
      })
    );
    card.classList.toggle("is-folded", !open);
    card.append(head, steps);
    return card;
  }

  async function renderFirstSteps(host, cardOff = false) {
    //: Held for the opening curtain (`dashShown`): the menu joins the dock a
    //: moment after the page, and moved its buttons in view (L-world-class-879).
    dashLine.menu = renderGetStarted();
    if (cardOff) return void host.replaceChildren();
    lazyScript("/css/first-run-lazy.css");
    const state = await firstStepsState();
    //: All three done and no sample notes left: the steps have done their job.
    if (state.named && state.noted && state.asked && !state.samples) {
      prefs.set("firstStepsHidden", "1");
      host.replaceChildren();
      return;
    }
    //: A dashboard refresh with nothing changed keeps the card as it is: a
    //: rebuild closed its open menu and cleared a half-typed name (E2E, PR 212).
    const key = JSON.stringify([state, prefs.get("firstStepsCollapsed", ""), writeNoteHint()]);
    if (host.firstChild && host.dataset.stepsKey === key) return;
    //: Nor while its ⋯ menu is open: a refresh that landed between the menu
    //: opening and the press removed the item from under the pointer (E2E
    //: first-run, CI run 41741228993). The key is left stale, so the next
    //: refresh after the menu closes rebuilds.
    if (host.querySelector('.kebab-opener[aria-expanded="true"]')) return;
    host.dataset.stepsKey = key;
    host.replaceChildren(firstStepsCard(host, state));
    //: The greeting's "Add your name" is step one's second door: one is enough.
    document.getElementById("dash-name-nudge")?.remove();
  }

  //: **The steps stay reachable** (INBOX 904 B01: a setup popup was closed by
  //: accident and there was no way back). The card above hides itself once
  //: there are notes or Hide is pressed; these two doors never do: the
  //: dashboard's First steps menu (`renderGetStarted`, below) and the
  //: same checklist as the first row of the notifications panel
  //: (`firstStepsBellRow`, called from `openNotifications`). Both are built
  //: from the steps below, so a step is worded once.
  function getStartedSteps(state) {
    return [
      {
        done: state.named, label: "Add your name",
        note: "For the greeting and Atlas.", doneNote: "Done. Change it in Settings, Profile.",
        run: () => openSettingsModal("preferences"),
      },
      {
        done: state.noted, label: "Write a note",
        note: writeNoteHint(), doneNote: "Done. Write another any time.",
        run: () => startNewNote(),
      },
      {
        done: state.asked, label: "Ask your notes",
        note: "An answer from your notes, no AI model needed.", doneNote: "Done. Ask again from Notes, Ask.",
        run: () => openAskFromDashboard(),
      },
    ];
  }

  function getStartedItems(state) {
    const items = getStartedSteps(state).map((step) => ({
      label: `${step.done ? "ph:check-circle" : "ph:circle"} ${step.label}${step.done ? " · done" : ""}`,
      title: step.done ? step.doneNote : step.note,
      group: "steps",
      run: step.run,
    }));
    items.push(
      { label: "ph:compass Take the tour", title: "Two minutes through what is here", group: "more", run: () => openTour("basics") },
      { label: "ph:hand-waving Replay the welcome", title: "The first screen a new notebook shows", group: "more", run: () => openOnboarding() },
      { label: "ph:book-open-text Read the manual", title: "Every help topic on one page", group: "more", run: () => lazyScript("/js/manual.js").then((ok) => ok && openManual()) }
    );
    if (state.samples) {
      const host = $("dash-first-steps");
      items.push({ label: "ph:trash Remove the sample notes", title: "Move the sample notes to the bin", group: "more", run: () => firstStepsSample(host, false) });
    }
    if (!(state.named && state.noted && state.asked)) {
      items.push({ label: "ph:checks Mark all as done", title: "Tick every step and put the card away", group: "away", run: getStartedMarkDone });
    }
    items.push({ label: "ph:eye-slash Hide first steps", title: "Hide this button and the card; Customise shows them again", group: "away", run: getStartedHide });
    return items;
  }

  //: A row for the notifications panel while a step is left; none once all three
  //: are done (the dashboard's menu still lists them, ticked).
  async function firstStepsBellRow() {
    if (prefs.get("getStartedHidden", "") === "1") return null;
    lazyScript("/css/first-run-lazy.css");
    const steps = getStartedSteps(await firstStepsState());
    const left = steps.filter((step) => !step.done).length;
    if (!left) return null;
    const row = document.createElement("li");
    row.className = "notif-row notif-start";
    const icon = document.createElement("span");
    icon.className = "notif-icon";
    setLabel(icon, "ph:list-checks");
    icon.setAttribute("aria-hidden", "true");
    const body = document.createElement("div");
    body.className = "notif-body";
    const title = document.createElement("strong");
    title.className = "notif-title";
    //: Names what is left: "2 of 3 done" with no name set read as wrong to
    //: a blind tester (2026-10-31) when it was true (a note and an answer).
    const unfinished = steps.filter((step) => !step.done).map((step) => step.label.toLowerCase());
    title.textContent = `First steps, ${steps.length - left} of ${steps.length} done. Left: ${unfinished.join(", ")}`;
    const list = document.createElement("ul");
    list.className = "notif-start-steps";
    for (const step of steps) {
      const item = document.createElement("li");
      const button = smallButton(`${step.done ? "ph:check-circle" : "ph:circle"} ${step.label}`, step.done ? step.doneNote : step.note, () => {
        closeNotifications();
        step.run();
      });
      button.removeAttribute("aria-label");
      button.classList.add("quiet", "notif-start-step");
      button.classList.toggle("is-done", step.done);
      item.appendChild(button);
      list.appendChild(item);
    }
    body.append(title, list);
    row.append(icon, body);
    return row;
  }

  //: **Get started, the menu** (INBOX 904 B01): the same steps ticked, in the
  //: dock beside Customise, whatever the card did. Built once first-run.js and
  //: the three ticks have arrived, so the dock gains it a moment after the page.
  async function renderGetStarted() {
    const slot = $("dash-start");
    if (!slot) return;
    if (prefs.get("getStartedHidden", "") === "1") return void slot.replaceChildren();
    const state = await firstStepsState().catch(() => null);
    if (!state) return;
    const menu = kebabMenu(getStartedItems(state), "First steps");
    const opener = menu.querySelector("button");
    setLabel(opener, "ph:list-checks");
    opener.querySelector("i")?.classList.add("ph-lead");
    const word = document.createElement("span");
    word.className = "dock-word";
    word.textContent = "First steps";
    opener.append(word);
    opener.classList.remove("icon-only");
    opener.classList.add("ghost");
    opener.id = "dash-start-menu";
    slot.replaceChildren(menu);
  }
  Object.assign(window, { firstStepsBellRow, getStartedShow, renderFirstSteps });
})();
