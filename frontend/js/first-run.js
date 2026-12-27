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
    //: No chord on a phone, where there is no Alt to press (2026-12-22).
    const keys = matchMedia("(hover: hover)").matches && typeof shortcuts === "object" && shortcuts?.quickNote?.keys;
    return `Half a sentence is fine.${keys ? ` ${keys} saves one from any tab.` : ""}`;
  }

  //: One in-flight read shared by the card, the Get started menu and the bell
  //: row: they asked at once at boot and each fetched the three lists (the
  //: second /help/sample-notebook, blind test 2026-10-31). It is dropped as
  //: soon as it settles, so a later press reads fresh.
  let firstStepsPending = null;
  //: Asked for by name since the page opened: a finished card then stays up too.
  let askedFor = false;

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

  //: The mark in front of a step, the bell's own pair: an open circle, then the tick.
  function firstStepMark(done) {
    const glyph = document.createElement("span");
    glyph.className = "start-step-icon";
    glyph.setAttribute("aria-hidden", "true");
    setLabel(glyph, done ? "ph:check-circle" : "ph:circle");
    return glyph;
  }

  function firstStepText(label, note) {
    const text = document.createElement("span");
    text.className = "start-step-text";
    const title = document.createElement("strong");
    title.textContent = label;
    const line = document.createElement("span");
    line.className = "muted";
    line.textContent = note;
    text.append(title, line);
    return text;
  }

  function firstStepButton({ done, label, note, doneNote, run }) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "start-step";
    button.classList.toggle("is-done", done);
    const go = document.createElement("span");
    go.className = "start-step-go";
    go.setAttribute("aria-hidden", "true");
    setLabel(go, "ph:caret-right");
    button.append(firstStepMark(done), firstStepText(label, done ? doneNote : note), go);
    //: No `aria-label` when done: its note starts "Done.", and a name that is not
    //: the visible words fails WCAG 2.5.3 (axe label-content-name-mismatch).
    button.addEventListener("click", run);
    return button;
  }

  //: Step one is typed where it is asked: a name field in the row, Enter
  //: saves it (`PUT /preferences`), rather than a door into Settings, Profile,
  //: whose Save button is three presses further on.
  function firstStepName(host, step) {
    const form = document.createElement("form");
    form.className = "start-step start-step-form";
    const input = document.createElement("input");
    input.type = "text";
    input.id = "first-steps-name";
    input.maxLength = 60;
    input.autocomplete = "given-name";
    input.enterKeyHint = "done";
    input.setAttribute("aria-label", "Your name, for the greeting and Atlas");
    form.append(firstStepMark(false), firstStepText(step.label, step.note), input);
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
      //: Drawn first, then on to the next step: the field that held the focus is gone (audit 1222, it fell to the page).
      await renderFirstSteps(host);
      //: Only a focus nobody has: Alt+N during the save had the quick note pulled from under the typing.
      if (document.activeElement && document.activeElement !== document.body && !host.contains(document.activeElement)) return;
      (host.querySelector("button.start-step:not(.is-done)") || host.querySelector("button"))?.focus({ preventScroll: true });
    });
    return form;
  }

  async function firstStepsSample(host, add, button) {
    //: Eight saves, each indexed for search: seconds on a first launch, so the
    //: press says it is working and cannot be pressed twice.
    if (button) {
      setBusy(button, true, add ? "Adding the sample notes" : "Removing the sample notes");
    }
    let ids = [];
    try {
      if (add) {
        const made = await apiJson("/help/sample-notebook", { method: "POST" });
        ids = made.ids || [];
        const line = `Added ${made.created} sample notes. Try asking "where is the spare key?"`;
        offerUndo("Added the sample notes", line, () => firstStepsSample(host, false), () => firstStepsSample(host, true));
      } else {
        const gone = await apiJson("/help/sample-notebook", { method: "DELETE" });
        ids = gone.ids || [];
        //: In the bin, so the bin's Restore is the undo (rule 1.9: no new undo).
        toast(voiceLine("done", `Moved ${gone.binned} sample notes to the bin`));
      }
    } catch (err) {
      toast(`The sample notes could not be ${add ? "added" : "removed"}: ${err.message}`, true);
      if (button) setBusy(button, false);
      renderFirstSteps(host);
      return;
    }
    //: The eight notes it touched, and the categories it made or emptied.
    await Promise.all([refreshEntries(ids), loadCategories()]);
    if (button) setBusy(button, false);
    renderFirstSteps(host);
    //: The empty map offers them too (owner, 2026-12-22): draw what they make.
    if ($("tab-graph")?.classList.contains("hidden") === false) renderGraph();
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
    askedFor = true;
    revealTab("dashboard");
    renderFirstStepsLazy();
    renderDashMore();
  }

  function getStartedHide() {
    askedFor = false;
    prefs.set("getStartedHidden", "1");
    prefs.set("firstStepsHidden", "1");
    $("dash-first-steps")?.replaceChildren();
    renderDashMore();
    toastAction("First steps are hidden. Settings, Help, Customise or the palette brings them back.", "Show again", getStartedShow);
  }

  function getStartedMarkDone() {
    prefs.set("getStartedDone", "1");
    prefs.set("firstStepsHidden", "1");
    $("dash-first-steps")?.replaceChildren();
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
      items.push({ label: "ph:books Try a sample notebook", title: "Add eight example notes", description: "Add eight example notes to explore; remove them in one press", group: "notes", run: () => firstStepsSample(host, true) });
    }
    items.push(
      { label: "ph:backpack Bring notes in", title: "Import from a file or another app", group: "notes", run: () => openSettingsModal("data") },
      { label: "ph:plugs-connected Connect a model", title: "Pick or download a chat model", group: "help", run: () => openSettingsModal("models") },
      { label: "ph:book-open-text Read the manual", title: "Every help topic on one page", group: "help", run: () => lazyScript("/js/manual.js").then((ok) => ok && openManual()) },
      { label: "ph:checks Mark all as done", title: "Tick every step and put this card away", group: "away", run: getStartedMarkDone },
      { label: "ph:eye-slash Hide first steps", title: "Hide the first steps card", description: "Hide this card; Settings, Help or Customise shows them again", group: "away", run: getStartedHide }
    );
    return items;
  }

  //: **One compact checklist** (INBOX 1301 D2): a head row (the name, "1 of 3
  //: done", a progress bar, fold and menu) over three rows of one fixed height,
  //: so ticking a step changes a row's words, never the card's size. It was a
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
    //: The one progress bar (DESIGN.md, "How far it has got"); a native bar is a progressbar to a screen reader.
    const bar = document.createElement("progress");
    bar.className = "first-steps-progress";
    bar.setAttribute("aria-label", "First steps done");
    bar.max = 3;
    bar.value = done;
    const fold = smallButton("ph:caret-down", open ? "Fold the first steps" : "Show the first steps", () => {
      prefs.set("firstStepsCollapsed", open ? "1" : "0");
      renderFirstSteps(host);
    });
    fold.classList.add("ghost", "first-steps-fold");
    fold.setAttribute("aria-expanded", String(open));
    fold.setAttribute("aria-controls", "first-steps-body");
    const tour = smallButton("ph:compass Take the tour", "Four cards on the basics, then each part of Tessellate. Finish whenever you like.", () => openTour("basics"));
    tour.classList.add("ghost", "first-steps-tour");
    const menu = kebabMenu(firstStepsMenuItems(host, state), "More about the first steps");
    head.append(title, count, bar, tour, fold, menu);
    const steps = document.createElement("div");
    steps.className = "start-steps";
    steps.id = "first-steps-body";
    steps.hidden = !open;
    //: The name is typed in its own row; the rest, and a name already given, are doors.
    steps.append(...getStartedSteps(state).map((step, at) => (at || step.done ? firstStepButton(step) : firstStepName(host, step))));
    const hello = firstStepsHello();
    hello.hidden = !open;
    card.classList.toggle("is-folded", !open);
    card.append(head, hello, steps);
    if (open) firstStepsWelcome(card, hello);
    return card;
  }

  //: **The welcome is part of this card** (2026-12-26): it was a sheet over the page, with the name asked in both.
  //: Atlas's place is kept from the first paint, so its picture arriving moves no step; the welcome's own doors (where
  //: the notes are kept, a recovery key, a notebook to bring in) go under the steps once onboarding.js is here.
  function firstStepsHello() {
    const hello = document.createElement("div");
    hello.className = "first-steps-hello";
    const face = document.createElement("span");
    face.className = "first-steps-face";
    const say = document.createElement("p");
    say.textContent = `Hi, I'm ${aiNameNow()}. Write notes and ask me about them. After a few, I file them by their words.`;
    hello.append(face, say);
    return hello;
  }

  async function firstStepsWelcome(card, hello) {
    if (!(await ensureModule("onboarding"))) return;
    hello.firstChild.append(firstRun.face(56));
    card.append(await firstRun.foot());
  }

  async function renderFirstSteps(host) {
    lazyScript("/css/first-run-lazy.css");
    const state = await firstStepsState();
    //: All three done and no sample notes left: the steps have done their job.
    if (state.named && state.noted && state.asked && !state.samples && !askedFor) {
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
  //: accident and there was no way back). Hidden, the card comes back from
  //: Customise, the palette or Settings, Help (`getStartedShow`), and while a
  //: step is left the same checklist is the first row of the notifications
  //: panel (`firstStepsBellRow`, called from `openNotifications`).
  //: One list for the card and the bell: each step's words are short enough for one line on a phone, so a tick
  //: (whose words are short too) never changes a row's height.
  function getStartedSteps(state) {
    return [
      {
        done: state.named, label: "Add your name",
        note: "Used in greetings.", doneNote: "Done. Change it in Settings, Profile.",
        run: () => openSettingsModal("preferences"),
      },
      {
        done: state.noted, label: "Write a note",
        note: writeNoteHint(), doneNote: "Done. Write another any time.",
        run: () => startNewNote(),
      },
      {
        done: state.asked, label: "Ask your notes",
        note: "No AI model needed.", doneNote: "Done. Ask again from Notes, Ask.",
        run: () => openAskFromDashboard(),
      },
    ];
  }

  //: A row for the notifications panel while a step is left; none once all three
  //: are done.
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
  renderFirstSteps.addSamples = (button) => firstStepsSample($("dash-first-steps"), true, button);
  Object.assign(window, { firstStepsBellRow, getStartedShow, renderFirstSteps });
})();
