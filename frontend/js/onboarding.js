(() => {
  // onboarding.js: the first run's welcome. **It covers nothing** (a blind tester, 2026-12-26: the sheet stood over the
  // page and its New note): on a first run its parts are in the dashboard's first-steps card (`welcomeGreeting`,
  // `welcomeFoot`, drawn by first-run.js), and the card over the page is "Replay the welcome", or a first run whose
  // steps are not on screen. One slide (L-chat-956, the owner's audit 2026-12-20: password,
  // four slides, a tour and a checklist stood before the first note). What it is, where the notes live, a recovery
  // key button while a fresh setup's password waits for it, and the name asked once. Regional settings come from
  // the browser's locale and stay in Settings; the tour is offered in a toast, never started.
  // Moved out of settings-wiring.js on 2026-10-05 (the boot-script gzip budget, ratchet in
  // tests/test_static_compression.py): the card opens once per notebook, or when someone presses "Replay the
  // welcome", so nothing here is needed to draw the first screen. Loaded on first use by
  // `LAZY_MODULES.onboarding` (lazy-entries.js), whose stand-in for `openOnboarding` fetches this file and then calls the
  // real one. `maybeShowOnboarding` stays in onboarding-gate.js, because it decides whether to open the card.

  //: **True with no model** (L-general-71 measured the old once-a-model-is-on filing claim false): notes are
  //: filed by their words, and a model only adds to that. The lock screen's list of what goes online (audit c3,
  //: 1222): web search and the update check are off by default (`core/config.py`); a model is downloaded only
  //: where the install does not already carry it.
  const WELCOME = {
    //: The setup screen before this one already said Welcome to Tessellate (2026-12-22), and that the notes stay
    //: here: the card says neither twice. What goes online is under its question, for whoever asks it.
    title: "Your notebook is ready",
    text: "Write notes and ask about them. After a few, it files them by their words.",
    kept: "Your notes stay on this computer. It goes online only when you ask: downloads, web search, update checks. Web search and the update check stay off until you turn them on.",
  };
  const FIRST_STEP_LEFT = "#dash-first-steps button.start-step:not(.is-done)";
  const onboardingRun = { name: null, keyless: null };

  //: The recovery offer: a row on the card, not a slide of its own, and quiet, since Get started is the card's one
  //: filled button. A fresh setup's password waits for it (account-recovery.js `offerRecoveryKey.pending`); after a
  //: reload it is gone, so a first run with no key yet asks for it (blind test 1222: the offer vanished).
  function recoveryButton() {
    const pending = window.offerRecoveryKey?.pending || {};
    if (!pending.password && !onboardingRun.keyless) return null;
    const make = document.createElement("button");
    make.type = "button";
    make.className = "ghost small";
    make.textContent = "Make a recovery key";
    make.addEventListener("click", async () => {
      //: Asked again at the press: in the first-steps card the row is drawn before the setup's password waits.
      const pending = window.offerRecoveryKey?.pending || {};
      setBusy(make, true, "Making…");
      try {
        const key = await recoveryKey(pending);
        if (!key) return;
        pending.password = "";
        onboardingRun.keyless = false;
        make.textContent = "Key made";
        make.disabled = true;
        await showRecoveryKey(key);
        // The pressed button is off now, and the page behind the card took the focus.
        (make.closest("#onboarding-card") ? $("onboarding-next") : document.querySelector(FIRST_STEP_LEFT))?.focus();
        document.dispatchEvent(new Event("recovery-key-made"));
      } catch (error) {
        toast(error.message || voiceLine("failed", "make a recovery key"), true);
      } finally {
        if (!make.disabled) setBusy(make, false);
      }
    });
    const row = document.createElement("div");
    row.className = "onboarding-row";
    const words = document.createElement("span");
    const hint = document.createElement("small");
    hint.className = "muted";
    hint.textContent = "Opens your notebook if you forget the password.";
    words.append("Recovery key", hint);
    row.append(words, make);
    return row;
  }

  async function recoveryKey({ password }) {
    if (!password) return (await ensureModule("accountRecovery"), window.offerRecoveryKey.ask());
    const body = await apiJson("/auth/recovery-key", { method: "POST", body: JSON.stringify({ current_password: password }), ownsAuthErrors: true });
    return body.recovery_key;
  }

  //: The name, asked once here (the greeting and Atlas use it); the dashboard's first steps ask only if this is skipped.
  function nameField() {
    const label = document.createElement("label");
    label.className = "stacked-label";
    label.htmlFor = "onboarding-name";
    label.textContent = "Your name (optional)";
    const input = document.createElement("input");
    input.type = "text";
    input.id = "onboarding-name";
    input.className = "onboarding-name";
    input.maxLength = 60;
    input.autocomplete = "given-name";
    onboardingRun.name = input;
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") onboardingNext();
    });
    const random = document.createElement("button");
    random.type = "button";
    random.className = "icon-only ghost small";
    random.dataset.nameFor = input.id;
    random.dataset.nameKind = "person";
    random.title = "Random name";
    random.setAttribute("aria-label", random.title);
    random.innerHTML = '<i class="ph ph-dice-five" aria-hidden="true"></i>';
    random.addEventListener("click", async () => {
      await ensureModule("nameMaker");
      SURFACES.nameMaker.fill(random);
    });
    const row = document.createElement("div");
    row.className = "row onboarding-name-row";
    row.append(input, random);
    return [label, row];
  }

  async function saveOnboardingName() {
    const name = (onboardingRun.name?.value || "").trim();
    if (!name) return;
    try {
      prefsCache = await apiJson("/preferences", { method: "PUT", noHistory: true, body: JSON.stringify({ display_name: name }) });
      //: The first-steps card ticks "Your name" now, not after a reload (L-chat-1440); so does the greeting behind the card.
      renderDashboardGreeting();
      renderFirstStepsLazy();
      await dashLine.steps;
    } catch (error) {
      toast(`Your name could not be saved: ${error.message}`, true);
    }
  }

  function renderOnboardingSlide() {
    //: **Atlas says hello on the card** (the owner: "atlas should also be in the welcome tour as well to greet new
    //: users"): its own face, pleased and always moving, with one line in its own voice.
    const say = document.createElement("p");
    say.className = "onboarding-atlas-say";
    say.textContent = `Hi, I'm ${aiNameNow()}. Ask me about your notes or this app.`;
    $("onboarding-atlas").replaceChildren(welcomeFace(104), say);
    $("onboarding-title").textContent = WELCOME.title;
    $("onboarding-text").textContent = WELCOME.text;
    if (window.offerRecoveryKey?.pending) window.offerRecoveryKey.pending.visited = true;
    $("onboarding-actions").replaceChildren(...nameField(), ...welcomeDoors());
  }

  function welcomeFace(size) {
    const face = document.createElement("span");
    face.className = "nm-live";
    //: The swirl and orbit paint up to 4px past the svg's own box (measured at 390); the holder's padding keeps them off the bubble.
    face.style.padding = "var(--space-1)";
    face.appendChild(atlasMark(size, "happy"));
    return face;
  }

  //: What the welcome offers besides the steps: where the notes are, the recovery key, and a notebook to bring in.
  function welcomeDoors() {
    const kept = whereKept();
    //: Somebody moving from another computer has a way in from the first card (L-general-4675).
    const bring = smallButton("ph:tray-arrow-down Bring a notebook or backup in", "Settings, Import & export", () => {
      if (!$("onboarding-overlay").classList.contains("hidden")) closeOnboarding();
      openSettingsModal("data", "import-memorymap");
    });
    bring.className = "linklike";
    sayFolder(kept[1]);
    return [...kept, recoveryButton(), bring].filter(Boolean);
  }

  //: The first-steps card's own copy of them, under its steps (first-run.js).
  async function welcomeFoot() {
    await readKeyless();
    const foot = document.createElement("div");
    foot.className = "first-steps-foot onboarding-actions";
    foot.append(...welcomeDoors());
    return foot;
  }

  async function readKeyless() {
    if (onboardingRun.keyless !== null) return;
    const account = await apiJson("/auth/account", { silent: true }).catch(() => null);
    if (account) onboardingRun.keyless = account.recovery_key_created_at === null;
  }

  //: The folder, once it is known (`/storage`); a failed read leaves the answer without it.
  async function sayFolder(answer) {
    const storage = await apiJson("/storage", { silent: true }).catch(() => null);
    if (storage?.data_dir) answer.textContent = `Your notes live at ${storage.data_dir}. ${WELCOME.kept}`;
  }

  //: The raw path and what goes online are one press away, not in the welcome's first read (L-chat-775). Drawn with
  //: the card: it used to arrive after the folder was read and push the recovery key down under the pointer.
  function whereKept() {
    const where = document.createElement("button");
    where.type = "button";
    where.className = "ghost disclosure-row";
    where.setAttribute("aria-expanded", "false");
    setLabel(where, "ph:caret-right Where are my notes kept?");
    const path = document.createElement("p");
    path.className = "muted onboarding-path hidden";
    path.textContent = WELCOME.kept;
    where.addEventListener("click", () => {
      where.setAttribute("aria-expanded", String(path.classList.toggle("hidden") === false));
    });
    return [where, path];
  }

  //: **First run: one thing at a time** (the owner, 2026-10-10: "popups and
  //: notifications clash with each other, the tour gets cancelled, to much goes
  //: on"). Measured on a fresh data dir before this: the recovery-key offer drew
  //: over the welcome card (478x172 px of overlap), and the update question
  //: opened on "onboarding-closed" at the same moment as the tour, so the tour
  //: judged its steps against the question's overlay, kept one ("1 of 1, Find
  //: ... not on screen") and drew its card on top of the question. Each first-run
  //: surface now takes a turn, in the order measured on a fresh data dir: the
  //: welcome, the tour if the welcome started it, the recovery-key offer, then
  //: the update question. `show` returns a promise that settles when its surface is done;
  //: the next turn also waits until nothing modal is on screen, so a surface
  //: that forgets to say when it closed cannot open the next one on top of it.
  //: **A fixed order, not first come** (the owner, 2026-10-11, from the Windows
  //: app: "popup panels appearing at the start on a new install are messy and
  //: clash/overlap a lot"). The chain this replaced ran turns in the order they
  //: were asked for, and two first-run surfaces never asked at all: the desktop
  //: app's "Keep a console window open" question went straight to the screen
  //: on the same `looksReady` as the welcome, so in the Windows app it opened
  //: over the welcome card (the one surface a headless sweep cannot see unless
  //: it fakes `/health`'s `desktop`). Now every surface names its slot in
  //: `FIRST_RUN_ORDER`, the queue shows the lowest slot waiting, and on a first
  //: run (no `onboardingDone`) nothing opens until the welcome has had its turn.
  const FIRST_RUN_ORDER = ["welcome", "recovery", "console", "backup", "updates"];
  //: How long the queue holds the others for a welcome that never arrives (its
  //: module failed to load): a stuck queue would hide the recovery offer for good.
  const FIRST_RUN_WELCOME_WAIT_MS = 15000;
  //: `fresh`: this page load began before the welcome was done. A first run asks
  //: only the welcome and the recovery offer (L-world-class-118); the console,
  //: second-backup and update questions wait for the next start, where they are
  //: asked once as before (nothing is stored until they are answered).
  const firstRun = { waiting: [], running: false, clearSince: 0, fresh: !prefs.get("onboardingDone", null) };

  function firstRunSurfaceOpen() {
    const shown = (id) => {
      const el = $(id);
      return Boolean(el && !el.classList.contains("hidden"));
    };
    //: Settings too: the welcome's "Connect a model" opens it, and the recovery
    //: offer used to draw over it (scan 2026-10-11), on top of the very page the
    //: person had just been sent to. It takes its turn when Settings closes.
    //: The lock screen too: a surface queued at setup waits for the notebook.
    if (shown("lock-overlay") || shown("onboarding-overlay") || shown("tour-card") || shown("settings-modal")) return true;
    if (document.querySelector("dialog[open], .confirm-overlay")) return true;
    //: And whatever the person opened or is writing: the backup question drew over Find anything mid-search in the
    //: Windows app and took the keyboard, so the next Enter or Escape answered it unread.
    const over = activeOverlay();
    if (over && !over.matches("[data-panel-min]")) return true;
    const typing = inEditable(document.activeElement);
    return Boolean((typing?.value ?? typing?.textContent)?.trim());
  }

  function whenFirstRunClear() {
    return new Promise((resolve) => {
      const tick = () => (firstRunSurfaceOpen() ? setTimeout(tick, 250) : resolve());
      tick();
    });
  }

  function firstRunToastsGone(capMs) {
    const until = Date.now() + capMs;
    return new Promise((resolve) => {
      const tick = () => {
        //: Asked of the class, not `getClientRects()`: that laid the page out every 250 ms while a toast
        //: was up (onboarding.js tick, 82 ms of forced layout at 4x CPU, INBOX 1667). Folded and
        //: behind cards are display:none at rest, so they are not waited on.
        const up = Boolean(document.querySelector(".toast:not(.is-leaving, .is-folded, .is-behind)"));
        return up && Date.now() < until ? setTimeout(tick, 250) : resolve();
      };
      tick();
    });
  }

  //: `show` opens one surface and returns a promise that settles when it is
  //: done; `slot` is its name in `FIRST_RUN_ORDER`. Resolves to what `show`
  //: resolved to (the update and console questions read their answer from it).
  function firstRunTurn(show, slot) {
    return new Promise((resolve) => {
      firstRun.waiting.push({ show, rank: FIRST_RUN_ORDER.indexOf(slot), resolve, slot });
      firstRunPump();
    });
  }

  function firstRunWelcomeDue() {
    if (prefs.get("onboardingDone", null)) return false;
    if (firstRun.waiting.some((item) => item.slot === "welcome")) return false;
    //: Counted from the first clear screen, not from the module's load: the
    //: lock's opening curtain can outlast the wait on a slow machine.
    return Date.now() - firstRun.clearSince < FIRST_RUN_WELCOME_WAIT_MS;
  }

  async function firstRunPump() {
    if (firstRun.running) return;
    firstRun.running = true;
    try {
      while (firstRun.waiting.length) {
        await whenFirstRunClear();
        firstRun.clearSince ||= Date.now();
        //: A beat for whatever the same boot step is about to queue, so the
        //: slot order, not the arrival order, decides who goes next.
        await new Promise((r) => setTimeout(r, 300));
        //: And the last surface's own toast read first ("That is the tour",
        //: "You can make a recovery key later"): at 390 they drew over the
        //: next question's card (337x47 px). Six seconds at most.
        await firstRunToastsGone(6000);
        //: Asked again: those waits are long enough for a tour or a dialog to have opened.
        if (firstRunWelcomeDue() || firstRunSurfaceOpen()) continue;
        firstRun.waiting.sort((a, b) => a.rank - b.rank);
        const item = firstRun.waiting.shift();
        let answer;
        try {
          answer = await item.show();
        } catch {
          answer = undefined;
        }
        item.resolve(answer);
      }
    } finally {
      firstRun.running = false;
    }
  }

  //: The welcome's turn ends when the welcome closes and, when its last button
  //: started the tour, when the tour ends too (`tour-closed`, tour.js). Without
  //: the second wait the gap while tour.js loads looked like a clear screen.
  async function showOnboardingTurn() {
    if (await welcomedInPlace()) return;
    await new Promise((resolve) => {
      document.addEventListener("onboarding-closed", (event) => {
        if (!event.detail?.tour) return resolve();
        document.addEventListener("tour-closed", () => resolve(), { once: true });
        //: A tour that never opens (tour.js failed to load) must not hold the
        //: queue for ever.
        setTimeout(() => {
          if (!firstRunSurfaceOpen()) resolve();
        }, 8000);
      }, { once: true });
      showOnboarding();
    });
  }

  //: The steps card with the welcome's parts in it is on screen: that was the welcome, and it is remembered as one.
  //: The turn is held while the setup's password still makes a key in one press, so the recovery dialog (next in the
  //: queue) neither opens over the first note nor drops the password under the row; ten minutes at most.
  async function welcomedInPlace() {
    //: The card waits for the notes to be read; five seconds without it and the sheet says welcome.
    const until = Date.now() + 5000;
    const onScreen = () => document.querySelector("#dash-first-steps .first-steps")?.getClientRects().length;
    while (!onScreen()) {
      if (Date.now() > until || $("tab-dashboard").classList.contains("hidden")) return false;
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    rememberWelcomed();
    await new Promise((resolve) => {
      document.addEventListener("recovery-key-made", resolve, { once: true });
      setTimeout(resolve, 600000);
    });
    if (window.offerRecoveryKey?.pending) window.offerRecoveryKey.pending.visited = true;
    return true;
  }

  //: A first run's welcome waits its turn; "Replay the welcome" opens at once.
  function openOnboarding() {
    if (!prefs.get("onboardingDone", null)) return firstRunTurn(showOnboardingTurn, "welcome");
    showOnboarding();
  }

  async function showOnboarding() {
    await lazyScript("/css/first-run-lazy.css");
    overlayReturnFocus = document.activeElement;
    await readKeyless();
    renderOnboardingSlide();
    $("onboarding-overlay").classList.remove("hidden");
    //: The one thing to type has the caret; by touch it would raise the keyboard over the card.
    (matchMedia("(pointer: coarse)").matches ? $("onboarding-next") : onboardingRun.name).focus();
  }

  function rememberWelcomed() {
    prefs.set("onboardingDone", "1");
    //: Closing the card, by any button, answers the tour question (`tourClose` writes the same key when the tour
    //: ends), so nothing offers it again by itself.
    prefs.set("tourDone", "1");
    //: Sent now, not after the 15 s hold: "Get started", then the window closed inside it, and the next start in a
    //: browser or window without this storage asked it all again (measured 2026-12-22, 1.2 s and 5 s).
    flushUiState();
  }

  function closeOnboarding() {
    $("onboarding-overlay").classList.add("hidden");
    rememberWelcomed();
    //: On to the first step still to do, where there is one: it was 23 Tabs away.
    focusBackTo(overlayReturnFocus, document.querySelector(FIRST_STEP_LEFT) || "#tab-bar [aria-selected='true']");
    //: Whatever waited for the welcome (the first start's update question).
    document.dispatchEvent(new CustomEvent("onboarding-closed", { detail: { tour: false } }));
    overlayReturnFocus = null;
  }

  //: The tour is offered, never started (L-chat-956): the first steps card has its button, and one toast says it where that
  //: card is not on screen (it covered the card on a phone). Settings, help and guide stays the way back to it.
  function offerTour() {
    const tourOn = typeof TOUR_ENABLED === "undefined" || TOUR_ENABLED;
    if (document.querySelector("#dash-first-steps .first-steps")?.getClientRects().length) return;
    if (tourOn) toastAction("There is a guided tour of Tessellate if you want it.", "Take the tour", () => openTour("basics"));
  }

  async function onboardingNext() {
    await saveOnboardingName();
    closeOnboarding();
    offerTour();
  }

  $("onboarding-next").addEventListener("click", onboardingNext);
  $("onboarding-skip").addEventListener("click", () => closeOnboarding());

  // `startApp` loads this bundle for it
  // only while the question is unanswered.
  // First-run "Dev view or User view?" prompt for the desktop app, gated on its
  // own preference (console_view_intro_seen). Two fixed bugs: it fired on a
  // stale-token startApp() before sign-in (prefsCache null), so it now needs
  // prefsCache; and it POSTed /system/console-mode, which restarts the process
  // and signed people out mid-login, so it is one PUT of both preferences,
  // taking effect next launch.
  async function maybeShowConsoleViewIntro() {
    if (!(await desktopShell())) return;
    if (!prefsCache || prefsCache.console_view_intro_seen || firstRun.fresh) return;
    //: A first-run surface, so it takes its turn (`firstRunTurn`, above): it
    //: used to open over the welcome card in the Windows app.
    const wantsDevView = await firstRunTurn(() => confirmDialog(
      "Keep a console window open when Tessellate starts?\n\n" +
        "Dev view shows a terminal window alongside the app, useful for " +
        "logs and troubleshooting. User view runs quietly in the background " +
        "with no console window at all, just this app window and a system " +
        "tray icon. Either way, you can switch any time from Settings or " +
        "the tray icon's own menu.\n\nTakes effect next launch.",
      { confirmLabel: "Dev view", cancelLabel: "User view", danger: false }
    ), "console");
    try {
      prefsCache = await apiJson("/preferences", {
        method: "PUT",
        noHistory: true,
        body: JSON.stringify({
          show_console_on_startup: wantsDevView,
          console_view_intro_seen: true,
        }),
      });
      toast(
        `${wantsDevView ? "Dev" : "User"} view: starting from next launch.`
      );
    } catch (error) {
      toast(error.message || voiceLine("failed", "save your console view choice"), true);
    }
    // 22.1.8: then the second backup folder, once per device, while none is set.
    if (prefsCache.backup_copy_dir || prefs.get("backupFolderAsked", null)) return;
    const wants = await firstRunTurn(() => confirmDialog(
      "Keep a second copy of your backups?\n\nOn an external drive or synced " +
        "folder, so one disk failing cannot take both. Change it any time in Settings, Import & export.",
      { confirmLabel: "Choose a folder", cancelLabel: "Not now", danger: false }
    ), "backup");
    prefs.set("backupFolderAsked", "1");
    const value = wants && (await promptDialog("Folder for the second copy"));
    if (!value) return;
    try {
      prefsCache = await apiJson("/preferences", { method: "PUT", body: JSON.stringify({ backup_copy_dir: value.trim() }) });
      toast(voiceLine("done", "Saved"));
    } catch (error) {
      toast(`${error.message} Set it in Settings, Import & export.`, "info");
    }
  }
  Object.assign(firstRun, { face: welcomeFace, foot: welcomeFoot });
  Object.assign(window, { closeOnboarding, firstRun, firstRunTurn, maybeShowConsoleViewIntro, openOnboarding });
})();
