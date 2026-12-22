// improve-panel.js: the Improve writing panel, loaded on its first open (`LAZY_ENTRY_POINTS.noteActions`, lazy-entries.js).
// DESIGN.md, "Improve writing": the note's words in a box of their own, a version beside them, and the note itself
// untouched until the person applies one.

(() => {
  surfaceBuild("improve"); // the card, before the wiring below reads its ids
  const FRESH = { host: null, whole: "", from: 0, to: 0, opened: "", versions: [], at: -1, run: null, asking: false };
  let improve = { ...FRESH };
  let typing = null;

  const MODEL_MODES = { rewrite: "Rewrite needs a model.", custom: "Custom needs a model." };
  const mode = () => document.querySelector('input[name="improve-mode"]:checked')?.value || "proofread";
  const version = () => improve.versions[improve.at] || null;
  const surfaceOf = (host) => (typeof noteSurfaceFor === "function" && noteSurfaceFor(host)) || host;

  //: Capture's Private switch: its words are done by the app's own rules whatever model is running.
  function isPrivate() {
    if (improve.host?.id !== "entry-content") return improve.host?.dataset.private === "1"; // note-edit-panels.js marks a private note's box
    return $("entry-private")?.getAttribute("aria-pressed") === "true" || (!createNoteSafely.lock && Boolean(prefsCache?.new_notes_private));
  }

  //: The selected words, or the whole note, without the blank space round them (it stays in the note as it is).
  function improveRange(surface) {
    const whole = String(surface.value || "");
    let from = surface.selectionStart ?? 0;
    let to = surface.selectionEnd ?? 0;
    const part = whole.slice(from, to).trim() !== "" && whole.slice(from, to).trim() !== whole.trim();
    if (!part) [from, to] = [0, whole.length];
    const cut = whole.slice(from, to);
    if (cut.trim()) {
      from += cut.length - cut.trimStart().length;
      to -= cut.length - cut.trimEnd().length;
    }
    return { whole, from, to, part };
  }

  const unapplied = () => improve.versions.some((one) => !one.used) || $("improve-original").value.trim() !== improve.opened;

  //: Pressed again while it is minimised or docked: the same note's unapplied work comes back as it was, and work on
  //: another note is asked about before it goes.
  async function openImprove(host) {
    if (!$("improve-overlay").classList.contains("hidden")) {
      $("improve-overlay").dispatchEvent(new Event("panel-open", { bubbles: true }));
      if ((improve.host === host && (improve.run || unapplied())) || !(await closeImprove())) return;
    }
    const { whole, from, to, part } = improveRange(surfaceOf(host));
    const text = whole.slice(from, to).trim();
    improve = { ...FRESH, host, whole, from, to, opened: text, versions: [] };
    $("improve-original").value = text;
    $("improve-custom-input").value = "";
    $("improve-ask").value = "";
    $("improve-scope").classList.toggle("hidden", !part);
    document.querySelector('input[name="improve-mode"][value="proofread"]').checked = true;
    improveSay("");
    overlayReturnFocus = document.activeElement;
    $("improve-overlay").classList.remove("hidden");
    improveSync();
    (text ? document.querySelector('input[name="improve-mode"]:checked') : $("improve-original")).focus();
  }

  //: `offer` is the one button under the line that gets the person past it: "setup" or "reread".
  function improveSay(text, error = false, offer = "") {
    for (const one of ["setup", "reread"]) $(`improve-${one}`).classList.toggle("hidden", offer !== one);
    setLabel($("improve-status"), text);
    $("improve-status").classList.toggle("error", error);
  }

  //: Everything the panel shows follows from its state: one pass, so no control is left behind.
  function improveSync() {
    const now = version();
    const chosen = mode();
    const running = Boolean(improve.run);
    const off = isPrivate() || aiIsOff(true);
    const needs = off && MODEL_MODES[chosen];
    $("improve-custom-row").classList.toggle("hidden", chosen !== "custom" || Boolean(needs));
    $("improve-need").classList.toggle("hidden", !needs);
    $("improve-need-text").textContent = !needs ? "" : isPrivate() ? "This note is private, so no model reads it. Proofread and Make concise work without one." : `${needs} Proofread and Make concise work without one.`;
    $("improve-need-setup").classList.toggle("hidden", isPrivate());
    $("improve-start").classList.toggle("hidden", Boolean(needs) && !running);
    for (const name of ["ghost", "quiet"]) $("improve-start").classList.toggle(name, Boolean(now) || running);
    setLabel($("improve-start"), running ? "ph:stop Stop" : now ? "ph:arrow-clockwise Try again" : "ph:sparkle Start");
    for (const id of ["improve-out", "improve-changes", "improve-ask-row", "improve-below", "improve-apply"]) $(id).classList.toggle("hidden", !now);
    $("improve-cols").classList.toggle("is-pair", Boolean(now));
    $("improve-ask").placeholder = off ? "Ask for shorter, plainer or more formal" : "Say what to change, such as “keep my second sentence”";
    for (const id of ["improve-ask-go", "improve-apply", "improve-below"]) $(id).disabled = running;
    if (!now) return;
    $("improve-result-label").textContent = now.ai ? "AI suggestion" : "Suggestion";
    $("improve-versions").classList.toggle("hidden", improve.versions.length < 2);
    $("improve-version-at").textContent = `${improve.at + 1} of ${improve.versions.length}`;
    $("improve-back").disabled = running || improve.at === 0;
    $("improve-forward").disabled = running || improve.at === improve.versions.length - 1;
    //: An empty note has nothing to mark against, and nothing for "below" to be below.
    $("improve-below").classList.toggle("hidden", !improve.whole.trim());
    improveDrawChanges();
  }

  //: The marked view says how the two boxes differ, whichever of them was edited last.
  function improveDrawChanges() {
    const now = version();
    const from = $("improve-original").value;
    if (now.diff?.from !== from || now.diff.text !== now.text) {
      const ops = docDiffWords(from, now.text);
      now.diff = { from, text: now.text, ops, hunks: docDiffHunks(ops), skipped: new Set() };
    }
    const { ops, hunks, skipped } = now.diff;
    const left = skipped.size ? ` ${skipped.size} left out.` : "";
    $("improve-changes").classList.toggle("hidden", !from.trim());
    $("improve-changes-head").textContent = hunks.length ? `${nounCount(hunks.length, "change")}.${left}` : "No change from your text.";
    $("improve-diff").classList.toggle("hidden", !hunks.length);
    const top = $("improve-diff").scrollTop;
    docRenderWordDiff($("improve-diff"), ops, { hunks, skipped, onToggleHunk: improveToggleChange });
    $("improve-diff").scrollTop = top;
  }

  function improveToggleChange(index) {
    const now = version();
    const { ops, hunks, skipped } = now.diff;
    if (!skipped.delete(index)) skipped.add(index);
    now.text = now.diff.text = docDiffApply(ops, hunks, skipped, "");
    now.used = false;
    $("improve-result").value = now.text;
    improveDrawChanges();
  }

  function improveStep(by) {
    improveTyped(true);
    improve.at = Math.min(Math.max(improve.at + by, 0), improve.versions.length - 1);
    $("improve-result").value = version().text;
    improveSay(version().said);
    improveSync();
    //: The button pressed may just have been disabled; the focus stays in the pair.
    if (document.activeElement === document.body || document.activeElement?.disabled) $(by < 0 ? "improve-forward" : "improve-back").focus();
  }

  function improveBranch() {
    const now = version();
    improve.versions.splice(improve.at + 1, Infinity, { ...now, text: $("improve-result").value, diff: null, used: false });
    now.used = true; //: Its words live on in the new one, so closing asks about that alone.
    improve.at += 1;
    improveSync();
  }

  //: Typing in either box: the version keeps what was typed, the marks follow when the typing pauses.
  function improveTyped(atOnce = false) {
    clearTimeout(typing);
    const now = version();
    if (!now) return;
    if (now.text !== $("improve-result").value) {
      //: Typing over a version with changes left out starts a new one, so Previous still has them to put back.
      if (now.diff?.skipped.size) return improveBranch();
      now.text = $("improve-result").value;
      now.used = false;
    }
    if (atOnce === true) improveDrawChanges();
    else typing = setTimeout(() => version() && improveDrawChanges(), 300);
  }

  //: `ask` is a request about the version on screen ("shorter"); without one the chosen mode reads "Your text".
  async function runImprove(ask = "") {
    if (improve.run) return improve.run.abort();
    const original = $("improve-original").value.trim();
    const custom = $("improve-custom-input").value.trim();
    const text = ask ? $("improve-result").value.trim() : original;
    if ($("improve-start").classList.contains("hidden") && !ask) return;
    if (!text) {
      improveSay(ask ? "The suggestion is empty. Try again first." : "Write or paste some text first.");
      return void $("improve-original").focus();
    }
    if (!ask && mode() === "custom" && !custom) {
      improveSay("Say what you want changed, then press Start.");
      return void $("improve-custom-input").focus();
    }
    improveTyped(true);
    const mine = improve;
    const run = (mine.run = new AbortController());
    const before = version();
    improveSay("ph:spin Atlas is editing…");
    improveSync();
    const said = await improveRequest(run, { text, ask, custom, original })
      .then((body) => mine === improve && improveTake(body, text, ask ? before : null))
      .catch((error) => mine === improve && (run.signal.aborted ? ["Stopped."] : [error.message, true, ask && !isPrivate() && aiIsOff(true) ? "setup" : ""]));
    if (mine !== improve) return;
    mine.run = null;
    improveSay(...said);
    improveSync();
  }

  async function improveRequest(run, { text, ask, custom, original }) {
    //: The marks are the document editor's diff over words (diff-words.js), its colours in the Library's sheet.
    const [body] = await Promise.all([
      apiJson("/entries/improve", {
        method: "POST",
        signal: run.signal,
        body: JSON.stringify({
          text,
          mode: ask ? "custom" : mode(),
          custom_instruction: ask || (mode() === "custom" ? custom : undefined),
          private: isPrivate(),
          ...(ask ? { follow_up: true, first: original } : {}),
        }),
      }),
      ensureModule("library"),
      lazyScript("/js/documents-history.js").then(() => lazyScript("/js/diff-words.js")),
    ]);
    return body;
  }

  //: The answer as a new version after the one it came from, and the line that says who made it.
  function improveTake(body, sent, from) {
    const rule = body.by === "composer";
    const said = rule ? body.said || "" : "";
    if (body.improved.trim() === sent) return [said || "Atlas gave back the same text."];
    improve.versions = [...improve.versions.slice(0, improve.at + 1), { text: body.improved, said, ai: !rule || Boolean(from?.ai) }];
    improve.at = improve.versions.length - 1;
    $("improve-result").value = body.improved;
    if (from) $("improve-ask").value = "";
    return [said];
  }

  //: Below is after the whole paragraph: put inside one, the suggestion ran into the sentence that followed.
  function improveBelowAt(whole, to) {
    const gap = whole.slice(to).search(/\n[ \t]*\n/);
    return gap < 0 ? Math.max(to, whole.trimEnd().length) : to + gap;
  }

  //: The note as it is now in "Your text", the same part of it when that part still stands once.
  function improveReread() {
    const surface = surfaceOf(improve.host);
    const whole = String(surface.value || "");
    const part = improve.whole.slice(improve.from, improve.to);
    const found = part && whole.indexOf(part) === whole.lastIndexOf(part) && !$("improve-scope").classList.contains("hidden") ? whole.indexOf(part) : -1;
    const range = found < 0 ? improveRange({ value: whole }) : { whole, from: found, to: found + part.length, part: true };
    const text = whole.slice(range.from, range.to).trim();
    Object.assign(improve, { whole, from: range.from, to: range.to, opened: text });
    $("improve-original").value = text;
    $("improve-scope").classList.toggle("hidden", !range.part);
    improveSync();
    improveSay(found < 0 ? "Your text is the note as it is now. Press Try again for a new suggestion." : "The part you chose has not changed, so you can use the suggestion.");
    $(found < 0 ? "improve-start" : "improve-apply").focus();
  }

  //: **Into the note as one step** (`editorPutUndoable`): Ctrl+Z in the note or the toast's Undo takes it back. A note
  //: that changed or closed since the panel opened is never written over.
  async function applyImprove(below = false) {
    improveTyped(true);
    const { host, whole, from, to } = improve;
    const now = version();
    if (!now) return;
    if (!host.isConnected) return improveSay("That note is no longer open for editing. Copy the suggestion instead.", true);
    //: Mounted first: a box that turns into the editor on its first focus would lose the step.
    const surface = (await mountNoteSurfaceNow(host)) || surfaceOf(host);
    const changed = String(surface.value) !== whole;
    if (changed && !below) return improveSay("The note changed while this was open, so nothing was replaced. Read the note again, or insert the suggestion below.", true, "reread");
    const at = changed ? String(surface.value).length : improveBelowAt(whole, to);
    if (now.ai) host.dataset.aiTouched = "1"; //: The save that follows is the person's and Atlas's (INBOX 446).
    closeImprove(true);
    if (below) editorPutUndoable(surface, at, at, `\n\n${now.text}`, "Improve writing", "Added the suggestion below.");
    else editorPutUndoable(surface, from, to, now.text, "Improve writing", "Replaced with the suggestion.");
    surface.focus?.(); //: So Ctrl+Z is the note's own.
  }

  //: Asks only when a version or an edit made here would be lost. Resolves to whether it closed.
  async function closeImprove(sure = false) {
    if (improve.asking) return false;
    if (sure !== true && unapplied()) {
      improve.asking = true;
      const go = await confirmDialog("Close without using this?\n\nThe note stays as it is.", { confirmLabel: "Close", cancelLabel: "Keep editing", danger: false });
      improve.asking = false;
      if (!go) return false;
    }
    improve.run?.abort();
    clearTimeout(typing);
    improve = { ...FRESH, versions: [] };
    for (const id of ["improve-original", "improve-result", "improve-custom-input", "improve-ask"]) $(id).value = "";
    $("improve-diff").replaceChildren();
    $("improve-overlay").classList.add("hidden");
    overlayReturnFocus?.focus?.();
    overlayReturnFocus = null;
    return true;
  }

  function askImprove() {
    const ask = $("improve-ask").value.trim();
    if (ask) return runImprove(ask);
    improveSay("Say what should be different, then press Suggest again.");
    $("improve-ask").focus();
  }

  const press = (id, act) => $(id).addEventListener("click", () => act());
  press("improve-close", closeImprove);
  press("improve-start", runImprove);
  press("improve-ask-go", askImprove);
  press("improve-apply", applyImprove);
  press("improve-below", () => applyImprove(true));
  press("improve-reread", improveReread);
  press("improve-back", () => improveStep(-1));
  press("improve-forward", () => improveStep(1));
  for (const id of ["improve-need-setup", "improve-setup"]) press(id, async () => (await closeImprove()) && openSettingsModal("models"));
  press("improve-copy", async () => {
    if (await copyToClipboard($("improve-result").value, $("improve-copy"))) version().used = true;
  });
  $("improve-modes").addEventListener("change", () => {
    improveSync();
    improveSay(version()?.said || "");
  });
  for (const id of ["improve-original", "improve-result"]) $(id).addEventListener("input", improveTyped);
  $("improve-overlay").addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.isComposing) return;
    const field = event.target.id;
    if (!(event.ctrlKey || event.metaKey) && field !== "improve-ask" && field !== "improve-custom-input") return;
    event.preventDefault();
    event.stopPropagation();
    if (improve.run) return;
    if (field === "improve-ask") askImprove();
    else runImprove();
  });
  //: A model that starts or stops while the panel is open changes what the modes can do.
  document.addEventListener("mm-model-gate", () => improve.host && improveSync());

  Object.assign(window, { applyImprove, closeImprove, openImprove, runImprove });
})();
