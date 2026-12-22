// editor-inline-ai.js: editor code scanners and inline AI, out of editor.js (L-world-class-914 size cap).
// Classic script, loaded right after editor.js, so top-level order is unchanged.

// Clicking a [[link]] whose target does not exist yet.
//
// A link you typed on purpose is the clearest possible statement that the
// thing ought to exist, so the dead end becomes an offer. Creation stays
// user-confirmed and never happens in the background: silently materialising
// notes from typos is precisely the failure mode this app's autonomous agent
// is deliberately conservative about, and a notebook that grows notes you did
// not ask for is worse than one that makes you click twice.
//: A private note answers to its own name while the vault is open; locked, its text is a placeholder and nothing matches.
function wikiPrivateTarget(name) {
  const needle = String(wikiLinkTarget(name) || "").trim().toLowerCase();
  if (vaultOpen === false || !needle || typeof allEntries === "undefined") return null;
  return allEntries.find((e) => e.is_private && !e.is_board && wikiForms(e, needle.length).title.startsWith(needle)) || null;
}

//: True while there are private notes nobody can look through for a name.
offerToCreateWikiTarget.unread = () => vaultOpen === false && typeof allEntries !== "undefined" && allEntries.some((e) => e.is_private);

//: The chip beside a link that found nothing. While private notes are locked every such link says the same, whatever
//: its name, so the screen never says whether a private note has it (audit 1222 b1).
function appendMissingLinkChip(element, name) {
  if (!String(wikiLinkTarget(name)).trim() || wikiPrivateTarget(name)) return;
  const locked = offerToCreateWikiTarget.unread();
  element.appendChild(chip(locked ? "Unlock to check" : "Create", "", (event) => { event.stopPropagation(); offerToCreateWikiTarget(name); }));
}

//: A target in the bin is restored rather than made twice (audit 1222 c1). True when the person was answered here.
async function offerBinnedWikiTarget(found) {
  const { kind, id, title } = found;
  const choice = await editorChoiceDialog(`“${title}” is in the bin.\n\nRestore it, and this link will resolve to it.`, [
    { value: "restore", label: "Restore", title: "Take it out of the bin" },
    { value: "new", label: "Create a new one", title: "Leave that one in the bin" },
  ]);
  if (choice !== "restore") return choice !== "new";
  try {
    const settle = async (path, method) => {
      await api(path, { method });
      if (kind === "note") await refreshEntries([id]);
      else if (kind === "board") await loadMapBoardIndex(true);
      else editorDocumentCache = null;
    };
    const restore = () => settle(`/bin/${kind}/${id}/restore`, "POST");
    await restore();
    offerUndo(`Restored “${title}”`, voiceLine("done", `Restored “${title}”`), () => settle(`/${kind === "document" ? "documents" : "entries"}/${id}`, "DELETE"), restore);
    ({ note: flashEntry, board: openWhiteboardBoard, document: openDocument })[kind](id);
  } catch (error) {
    toast(error.message || voiceLine("failed", "restore that"), true);
  }
  return true;
}

//: What a dead link offers. `unchecked`: private notes are locked, so the name may be one of theirs.
offerToCreateWikiTarget.ask = (wanted, unchecked) => {
  const make = [
    { value: "note", label: "Create note", title: `Start a note beginning "${wanted}"` },
    { value: "document", label: "Create document", title: `Start a document titled "${wanted}"` },
  ];
  if (!unchecked) return editorChoiceDialog(`Nothing called “${wanted}” exists yet.\n\nCreate it, and this link will resolve to it.`, make);
  return editorChoiceDialog(`No open note or document is called “${wanted}”.\n\nPrivate notes are locked, so they were not looked through.`, [
    { value: "unlock", label: "Unlock private notes", title: "Enter your password and follow the link" },
    ...make,
  ]);
};

async function offerToCreateWikiTarget(name) {
  //: A board reference keeps its bar (it is read just below); any other link
  //: offers to create the note its target names, not `Target|Shown`.
  const wanted = String(wikiLinkTarget(name) || "").trim();
  if (!wanted || (await noteRecording(0, wanted))) return;

  //: **A board reference is not a name that can be created** (INBOX 309).
  //: `[[board:12|House jobs]]` addresses one board by id, and the only
  //: reason it fails to resolve is that the board has gone. Offering to
  //: create "a note beginning board:12|House jobs" would make a note nobody
  //: wants and still leave the link dead, which is the dead end this
  //: function exists to remove, not a new one.
  const ref = boardEmbedRef(wanted);
  if (ref) {
    toast(`\u201c${ref.title || "That board"}\u201d is no longer in your notebook.`);
    return;
  }

  const hidden = wikiPrivateTarget(wanted);
  if (hidden) return flashEntry(hidden.id);
  const found = await apiJson(`/entries/wiki/missing?name=${encodeURIComponent(wanted)}`, { silent: true }).catch(() => null);
  if (found?.binned && (await offerBinnedWikiTarget(found.binned))) return;
  const choice = await offerToCreateWikiTarget.ask(wanted, found?.unchecked);
  if (!choice) return;
  if (choice === "unlock") {
    if (!(await ensureVaultOpen())) return;
    await loadEntries().catch(() => {});
    return offerToCreateWikiTarget(name);
  }

  const doc = await offerToCreateWikiTarget.make(choice, wanted, true);
  if (doc) return choice === "note" ? flashEntry(doc.id) : openDocumentFromNote(doc.id);
}

//: Makes the note or document a link names; the caller says whether to go there (the `[[` list stays where it is).
//: Without the dialog's question (the `[[` list, the finder) it says that private notes were not looked through (L-general-3712).
offerToCreateWikiTarget.make = async function makeWikiTarget(kind, wanted, asked = false) {
  const said = `Created “${wanted}”` + (!asked && offerToCreateWikiTarget.unread() ? ". Private notes are locked, so they were not looked through." : "");
  try {
    if (kind === "note") {
      // The note's content opens with the link text, because that is what
      // resolution matches on: a note created here that did not start with
      // the name would leave the very link that made it still unresolved.
      const entry = await apiJson("/entries", {
        method: "POST",
        body: JSON.stringify({ content: `${wanted}\n\n`, defer_filing: true }),
      });
      await refreshEntries([entry.id]);
      pushEntryCreateUndo(entry, `Created the note “${wanted}”`);
      toast(voiceLine("done", said));
      return entry;
    }

    const doc = await apiJson("/documents", {
      method: "POST",
      body: JSON.stringify({ title: wanted, content: "" }),
    });
    // Keep the resolver's cache honest, or the link stays unresolved until
    // something else happens to refetch documents.
    if (doc) {
      editorDocumentCache = [...(editorDocumentCache || []), doc];
      offerCreateUndo(doc);
      toast(voiceLine("done", said));
    }
    return doc;
  } catch (error) {
    toast(error.message || voiceLine("failed", "create that"), true);
    return null;
  }
};

// ---------------------------------------------------------------------------
// Syntax highlighting for the file viewer (REDESIGN.md §R7.1 item 3)
// ---------------------------------------------------------------------------
//
// **Written here rather than pulled in.** This app is offline by construction
//, there is no CDN to load highlight.js from and no bundler to vendor it
// with, and a 900 KB library shipped for one panel would be the largest
// single asset in the project. Four token classes cover what makes code
// readable at a glance: comments recede, strings and numbers stand out from
// identifiers, keywords carry the structure. That is most of the value of a
// full grammar for none of the weight.
//
// **The colours are existing semantic tokens, not new ones.** `--muted` for
// comments, `--ok` for strings, `--warn` for numbers, `--accent` for
// keywords: each already has a light and a dark value, so this follows the
// theme for free and adds nothing for `tests/test_style_scale.py` to police.
//
// **Every pattern here is linear.** CI runs CodeQL, which has caught a real
// polynomial-ReDoS in this repo before; the string rules use the
// `[^"\\\n]|\\.` shape whose alternatives are disjoint on their first
// character, and nothing nests a quantifier inside a quantifier.

//: What a suffix is written in. The value is the profile name below; a suffix
//: that is missing gets `generic`, which still finds strings, numbers and
//: both comment styles: worth having for a `.conf` nobody thought about.
const CODE_LANGUAGES = {
  js: "c", mjs: "c", cjs: "c", ts: "c", tsx: "c", jsx: "c", java: "c",
  c: "c", h: "c", cpp: "c", hpp: "c", cs: "c", go: "c", rs: "c", swift: "c",
  kt: "c", php: "c", scss: "c", css: "css",
  py: "hash", rb: "hash", sh: "hash", bash: "hash", zsh: "hash",
  yaml: "hash", yml: "hash", toml: "hash", ini: "hash", cfg: "hash", r: "hash",
  sql: "sql", json: "json", html: "markup", htm: "markup", xml: "markup",
};

//: Keywords worth colouring, per family. Deliberately not exhaustive: a
//: keyword list that tries to be complete is a maintenance burden that buys
//: nothing: what the eye uses is the *shape* of the control flow, and these
//: are the words that carry it.
const CODE_KEYWORDS = {
  c: "abstract async await break case catch class const continue default delete do else enum export extends false final finally for from function goto if implements import in instanceof interface let new null package private protected public return static struct super switch this throw throws true try typeof var void while yield",
  hash: "and as assert async await break case class continue def del elif else end except false finally for from global if import in is lambda module nil none not or pass raise return self true try unless until while with yield",
  sql: "add all alter and as asc between by case create delete desc distinct drop else exists from group having in inner insert into is join left limit not null on or order outer right select set table then union update values where",
  json: "true false null",
  css: "important media import supports keyframes from to and not only",
  markup: "",
  generic: "false null true",
};

//: One scanner, built once per family. Order inside the alternation *is* the
//: precedence: comments and strings first, so a `#` inside a string or the
//: word `if` inside a comment is not re-coloured as something else.
const codeScanners = new Map();

// ---------------------------------------------------------------------------
// Inline AI: the AI at the caret, not in a panel
// ---------------------------------------------------------------------------
//
// Asked for directly: *"the agent or ai needs to be more directly integrated
// into the documents."* Everything the document editor already had, AI edit,
// extract notes, rephrase, translate, check with AI, is a *panel*: you leave
// the text, open a side pane, ask, read, accept, come back. That is a fine
// place for "review this whole document" and the wrong place for "make this
// sentence shorter", which is the thing writers actually do fifty times an
// hour. Notion answers it with `/ai`, Cursor with Ctrl+K, Word with the
// rewrite popover; all three put the request *where the caret is* and put the
// result *into the text*, with one keystroke to keep it and one to undo it.
//
// Three deliberate constraints, each of which is why this is ~200 lines and
// not a second AI panel:
//
// 1. **No new endpoint.** `POST /documents/{id}/ai-edit` already takes an
//    instruction, an optional selection and a verb, already returns the
//    revised text without saving it, and already reports `ollama_running`
//    false with a message when the model is not there. A third code path to
//    the same model would be a third place for the offline message, the
//    thinking trace and the token budget to drift.
// 2. **Nothing is written until it is accepted, and "accepted" is the
//    default, not a modal.** The result goes straight into the text, selected,
//    with Keep / Try again / Undo underneath. Undo restores the exact prior
//    value and caret, because `before` is captured whole; a diff would be
//    prettier and would not survive the AI reflowing a paragraph.
// 3. **Document surfaces only.** The endpoint needs a document id, and the
//    capture box has none. The command and the shortcut both check, rather
//    than opening a bar that would fail on submit.

const inlineAiState = {
  textarea: null,
  //: The range the answer replaces, captured when the bar opens. Held rather
  //: than re-read on submit because clicking into the bar's own input moves
  //: focus out of the textarea, and several browsers drop the selection on the
  //: way: the same trap `selectionBarElement` documents for `mousedown`.
  start: 0,
  end: 0,
  //: The whole textarea value before anything was inserted. Undo restores this
  //: verbatim. Cheap: a document big enough for this to matter is already
  //: being held in `.value` twice by the live view.
  before: "",
  //: The instruction, kept so "Try again" does not make you retype it.
  instruction: "",
  phase: "idle", // idle | asking | working | review
  controller: null,
  //: The app's undo-stack entry for the answer in the text (rule 1.8), so the
  //: bar's Undo, the status bar's Undo and Ctrl+Z are one step, not three.
  action: null,
};

//: **The AI row lives inside the selection bar** (L-ui-modernisation-283,
//: UI_MODERNISATION 13.2: "fold the four into two"). It was its own
//: positioned card, `#inline-ai`, that hid the bar and took its place over the
//: same caret: two surfaces for one place. Now the bar's box holds it, and
//: `is-ai` swaps the formatting row for this one. Built lazily once, like the
//: bar itself.
function inlineAiElement() {
  const bar = selectionBarElement();
  let panel = $("selection-bar-ai");
  if (panel) return panel;

  panel = document.createElement("div");
  panel.id = "selection-bar-ai";
  panel.className = "selection-bar-ai";

  const row = document.createElement("div");
  row.className = "selection-bar-ai-row";

  const icon = document.createElement("span");
  icon.className = "selection-bar-ai-icon";
  icon.setAttribute("aria-hidden", "true");
  setLabel(icon, "ph:sparkle");
  row.appendChild(icon);

  const input = document.createElement("input");
  input.id = "selection-bar-ai-input";
  input.className = "selection-bar-ai-input";
  input.type = "text";
  input.autocomplete = "off";
  input.setAttribute("aria-label", "What should Atlas do here?");
  row.appendChild(input);

  const run = document.createElement("button");
  run.id = "selection-bar-ai-run";
  run.type = "button";
  run.className = "primary small";
  run.textContent = "Ask";
  run.addEventListener("click", () => inlineAiSubmit());
  row.appendChild(run);

  const close = document.createElement("button");
  close.id = "selection-bar-ai-close";
  close.type = "button";
  close.className = "ghost small icon-button";
  close.title = "Close (Esc)";
  close.setAttribute("aria-label", "Close");
  setLabel(close, "ph:x");
  close.addEventListener("click", () => inlineAiClose());
  row.appendChild(close);

  panel.appendChild(row);

  //: The scope line. Without it the row is a text field floating over a
  //: document with no statement of what it is about to change, which is the
  //: one thing a writer needs to know before pressing Enter.
  const scope = document.createElement("p");
  scope.id = "selection-bar-ai-scope";
  scope.className = "selection-bar-ai-scope";
  scope.setAttribute("aria-live", "polite");
  panel.appendChild(scope);

  const review = document.createElement("div");
  review.id = "selection-bar-ai-review";
  review.className = "selection-bar-ai-review hidden";
  for (const [act, label, cls] of [
    ["keep", "Keep", "primary small"],
    ["retry", "Try again", "ghost small"],
    ["undo", "Undo", "ghost small"],
  ]) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = cls;
    button.dataset.act = act;
    button.textContent = label;
    button.addEventListener("click", () => {
      if (act === "keep") inlineAiClose();
      else if (act === "undo") inlineAiUndo();
      else inlineAiRetry();
    });
    review.appendChild(button);
  }
  panel.appendChild(review);

  bar.appendChild(panel);
  return panel;
}

//: The row's reachable controls, for Tab to cycle through: without the wrap,
//: Tab from Close left for the page body, where Esc no longer closed it.
function inlineAiFocusables() {
  const panel = $("selection-bar-ai");
  if (!panel) return [];
  return [...panel.querySelectorAll("input, button")].filter((el) => !el.disabled && el.getClientRects().length);
}

//: Anchored the same way the "/" menu is, and for the same reason: a bar that
//: opens at the top of a full-height document editor reads as belonging to the
//: toolbar rather than to the sentence you were writing. Flips above the line
//: when there is no room below, and is clamped into the viewport on both axes.
function inlineAiPosition() {
  const bar = $("selection-bar");
  const textarea = inlineAiState.textarea;
  if (!bar || !textarea) return;
  const { top, left, lineHeight } = editorCaretPoint(textarea);
  const size = bar.getBoundingClientRect();
  const margin = 8;
  let y = top + (lineHeight || 20) + 6;
  if (y + size.height > window.innerHeight - margin) {
    const above = top - size.height - 6;
    y = above > margin ? above : Math.max(margin, window.innerHeight - size.height - margin);
  }
  const x = Math.max(margin, Math.min(left, window.innerWidth - size.width - margin));
  bar.style.top = `${Math.round(y)}px`;
  bar.style.left = `${Math.round(x)}px`;
}

//: What the bar says it is about to do. Two shapes, because "write something
//: here" and "change this" are different requests and a single placeholder
//: that covers both ("Ask the AI…") tells you nothing about which one you are
//: making.
function inlineAiDescribeScope() {
  const { before, start, end } = inlineAiState;
  const selected = before.slice(start, end);
  const scope = $("selection-bar-ai-scope");
  const input = $("selection-bar-ai-input");
  if (!scope || !input) return;
  //: A code document is spoken to in code's words (the owner, 2026-10-11):
  //: lines, not words, and code asks, not "fix the grammar".
  const code = inlineAiIsCode();
  if (selected.trim()) {
    const count = code ? selected.replace(/\n$/, "").split("\n").length : selected.trim().split(/\s+/).length;
    const unit = code ? (count === 1 ? "line" : `${count} lines`) : (count === 1 ? "word" : `${count} words`);
    scope.textContent = `Rewrites the ${unit} you selected. Enter to ask, Esc to cancel.`;
    input.placeholder = code ? "Explain, simplify, add types…" : "Tighten this / fix the grammar / make it formal…";
  } else {
    scope.textContent = code ? "Writes code at the cursor. Enter to ask, Esc to cancel." : "Writes at the cursor. Enter to ask, Esc to cancel.";
    input.placeholder = code ? "A function that… / a test for…" : "Write an intro paragraph / a table of the options…";
  }
  inlineAiSyncModel();
}

function inlineAiIsCode() {
  return inlineAiState.textarea?.id === "doc-content" && editorDocIsCode();
}

//: **With no model the bar stays, disabled, with the reason** (DOCUMENTS_PLAN
//: decision, 2026-10-11: never hidden). The field is read-only and says so,
//: and Ask is the gate's offer: a press says why and what works now, with
//: Set up a model. A model connecting gives both back (`mm-model-gate`).
function inlineAiSyncModel() {
  const input = $("selection-bar-ai-input");
  const run = $("selection-bar-ai-run");
  if (!input || !run) return;
  const off = aiIsOff();
  run.dataset.needsModel = "Rewriting with Atlas needs a model";
  run.dataset.modelOffer = inlineAiIsCode()
    ? "Quick fix (Alt+Enter), Format (Shift+Alt+F) and Find usages work without one."
    : "The spelling and grammar fixes, find and the outline work without one.";
  input.readOnly = off;
  input.setAttribute("aria-disabled", String(off));
  if (off) {
    input.placeholder = "Needs a model: connect one in Settings";
    input.title = `${run.dataset.needsModel}. ${AI_OFFLINE_HINT}.`;
  } else {
    input.removeAttribute("title");
  }
  if (off) run.setAttribute("aria-disabled", "true");
  else run.removeAttribute("aria-disabled");
}

document.addEventListener("mm-model-gate", () => {
  if (inlineAiState.textarea && inlineAiState.phase === "asking") inlineAiDescribeScope();
});

//: True when this surface can reach `POST /documents/{id}/ai-edit`, a
//: document textarea *and* a document actually open. Checked by both doors
//: (the "/" command and the shortcut) rather than letting the bar open and
//: fail on submit, which is the shape that teaches people a feature is broken.
function inlineAiAvailable(textarea) {
  if (editorSurfaceKind(textarea) !== "document") return false;
  return Boolean(typeof currentDoc !== "undefined" && currentDoc && currentDoc.id);
}

function inlineAiOpen(textarea, instruction = "") {
  if (!ensureModule.ready.has("editor")) return void ensureModule("editor").then(() => inlineAiOpen(textarea, instruction));
  if (!inlineAiAvailable(textarea)) {
    toast("Open a document first, inline AI writes into the document you're editing.");
    return;
  }
  inlineAiElement();
  const bar = selectionBarElement();
  inlineAiState.textarea = textarea;
  inlineAiState.start = textarea.selectionStart;
  inlineAiState.end = textarea.selectionEnd;
  inlineAiState.before = textarea.value;
  inlineAiState.instruction = instruction;
  inlineAiState.phase = "asking";

  //: One box: the bar keeps its place and swaps its row for this one.
  selectionBarState.textarea = textarea;
  bar.classList.add("is-ai");
  bar.classList.remove("is-wrapped");
  bar.setAttribute("role", "dialog");
  bar.setAttribute("aria-label", "Ask Atlas to write here");
  bar.classList.remove("hidden");
  $("selection-bar-ai-review").classList.add("hidden");
  const input = $("selection-bar-ai-input");
  input.disabled = false;
  input.value = instruction;
  setBusy($("selection-bar-ai-run"), false);
  inlineAiDescribeScope();
  inlineAiPosition();
  input.focus();
  input.select();
}

//: Closing keeps whatever is in the text. That is deliberate and it is the
//: same choice every editor with this feature makes: the result is already
//: visible in the document, so the surprising outcome would be it vanishing
//: when the bar goes away. Undo is a button, and the app's own Ctrl+Z still
//: works on the textarea afterwards.
function inlineAiClose() {
  const textarea = inlineAiState.textarea;
  inlineAiState.controller?.abort();
  inlineAiState.controller = null;
  inlineAiState.textarea = null;
  inlineAiState.phase = "idle";
  const bar = $("selection-bar");
  if (bar) {
    bar.classList.remove("is-ai");
    bar.setAttribute("role", "toolbar");
    bar.setAttribute("aria-label", "Format the selection");
  }
  selectionBarHide();
  //: Focus goes back to the text, not to whatever the browser picks. Without
  //: this, dismissing the bar leaves the caret nowhere and the next keystroke
  //: is lost.
  textarea?.focus();
}

async function inlineAiUndo() {
  const { textarea, action } = inlineAiState;
  inlineAiState.action = null;
  if (!textarea) return inlineAiClose();
  if (action && undoStack.at(-1) === action) await performUndo();
  else if (action && undoStack.includes(action)) {
    await action.undo();
    settleUndoFromToast(action);
  }
  inlineAiClose();
}

function inlineAiRetry() {
  const { textarea, before, start, end, instruction, action } = inlineAiState;
  if (!textarea) return;
  //: Put the text back *before* re-asking, or the second answer is written on
  //: top of the first and the third on top of that. The stale stack entry goes
  //: too: the next answer pushes its own.
  textarea.value = before;
  textarea.setSelectionRange(start, end);
  editorNotifyHost(textarea);
  const at = undoStack.indexOf(action);
  if (at !== -1) undoStack.splice(at, 1);
  inlineAiState.action = null;
  renderUndoBar();
  inlineAiOpen(textarea, instruction);
}

async function inlineAiSubmit() {
  if (inlineAiState.phase === "working") return;
  const { textarea, start, end, before } = inlineAiState;
  if (!textarea) return;
  if (aiIsOff()) return openModelOffer($("selection-bar-ai-run"));
  const instruction = $("selection-bar-ai-input").value.trim();
  const selection = before.slice(start, end);
  //: "Write" needs an instruction: there is nothing else to go on. "Edit"
  //: does too: a selection alone says *what*, never *what to do to it*.
  if (!instruction) {
    $("selection-bar-ai-scope").textContent = "Say what you'd like: for example, “make this two sentences”.";
    $("selection-bar-ai-input").focus();
    return;
  }
  inlineAiState.instruction = instruction;
  inlineAiState.phase = "working";
  const run = $("selection-bar-ai-run");
  setBusy(run, true, "Writing…");
  $("selection-bar-ai-input").disabled = true;
  $("selection-bar-ai-scope").textContent = "Thinking locally… Esc to cancel.";

  const controller = new AbortController();
  inlineAiState.controller = controller;
  try {
    const data = await apiJson(`/documents/${currentDoc.id}/ai-edit`, {
      method: "POST",
      signal: controller.signal,
      body: JSON.stringify({
        instruction,
        selection,
        verb: selection.trim() ? "edit" : "write",
      }),
    });
    //: The model is not running. Say so *in the bar* and leave it open with
    //: the instruction intact, rather than closing and firing a toast the
    //: user has to read somewhere else while their sentence is gone.
    if (data.ollama_running === false) {
      inlineAiState.phase = "asking";
      setBusy(run, false);
      $("selection-bar-ai-input").disabled = false;
      $("selection-bar-ai-scope").textContent = data.message || "The local model isn't running.";
      inlineAiPosition();
      return;
    }
    const revised = String(data.revised ?? "");
    if (!revised.trim()) {
      inlineAiState.phase = "asking";
      setBusy(run, false);
      $("selection-bar-ai-input").disabled = false;
      $("selection-bar-ai-scope").textContent = "The model returned nothing. Try asking differently.";
      return;
    }
    //: `replaced_selection` comes from the server rather than being inferred
    //: here, because the server is what decided whether the selection or the
    //: whole document was the target, inferring it a second time is how the
    //: two would drift.
    const to = data.replaced_selection ? end : start;
    editorSplice(textarea, start, to, revised, { from: 0, to: revised.length });
    //: One stack entry (rule 1.8, decided 2026-11-12 under standing order 3):
    //: the change is a range swap, so undo and redo are the same swap reversed.
    const original = before.slice(start, to);
    inlineAiState.action = pushUndo(
      "AI edit",
      () => editorSplice(textarea, start, start + revised.length, original, { from: 0, to: original.length }),
      () => editorSplice(textarea, start, start + original.length, revised, { from: 0, to: revised.length }),
    );
    //: The inserted text ends up *selected*. That is the highlight, a
    //: textarea cannot paint a range any other way, and it also means the
    //: next thing typed replaces it, which is what "try it and see" should
    //: feel like.
    inlineAiState.phase = "review";
    $("selection-bar-ai-input").disabled = false;
    $("selection-bar-ai-review").classList.remove("hidden");
    $("selection-bar-ai-scope").textContent =
      data.thinking ? `Done. ${data.thinking}` : "Done: keep it, ask again, or undo.";
    setBusy(run, false);
    inlineAiPosition();
    //: Focus the primary action, so Enter keeps and Esc keeps-and-closes. The
    //: textarea keeps the selection either way.
    $("selection-bar-ai-review").querySelector('[data-act="keep"]')?.focus();
  } catch (error) {
    if (controller.signal.aborted) return;
    inlineAiState.phase = "asking";
    setBusy(run, false);
    $("selection-bar-ai-input").disabled = false;
    $("selection-bar-ai-scope").textContent = error?.message || "That didn't work. Try again.";
  } finally {
    if (inlineAiState.controller === controller) inlineAiState.controller = null;
  }
}

//: Enter submits, Esc dismisses, handled on the bar rather than globally so
//: neither key is stolen from the document behind it.
document.addEventListener("keydown", (event) => {
  if (inlineAiState.phase === "idle") return;
  const bar = $("selection-bar-ai");
  if (!bar || !bar.getClientRects().length) return;
  if (!bar.contains(event.target)) return;
  if (event.key === "Tab") {
    const all = inlineAiFocusables();
    const at = all.indexOf(event.target);
    const next = event.shiftKey ? (at <= 0 ? all.at(-1) : null) : (at === all.length - 1 ? all[0] : null);
    if (next) {
      event.preventDefault();
      next.focus();
    }
    return;
  }
  if (event.key === "Enter" && event.target.id === "selection-bar-ai-input") {
    event.preventDefault();
    inlineAiSubmit();
    return;
  }
  if (event.key === "Escape") {
    event.preventDefault();
    event.stopPropagation();
    //: Esc while the model is still writing cancels the request and leaves the
    //: document untouched; Esc afterwards keeps the result, matching the
    //: "closing keeps" rule above.
    if (inlineAiState.phase === "working") {
      inlineAiState.controller?.abort();
      inlineAiClose();
      return;
    }
    inlineAiClose();
  }
});

//: Clicking away keeps the result and closes, the same as Esc. Not on
//: `mousedown` inside the bar, obviously, and not while the model is writing, 
//: a stray click should not throw away work that is seconds from arriving.
document.addEventListener("mousedown", (event) => {
  if (inlineAiState.phase === "idle" || inlineAiState.phase === "working") return;
  //: Inside the bar is inside the row, and that covers the sparkle press
  //: that opened it too: the same `mousedown` bubbles here, and the rewrite
  //: once closed in the instant it opened (the owner, 2026-09-24).
  if (event.target.closest?.("#selection-bar")) return;
  inlineAiClose();
});

onViewportResize({ write: () => inlineAiState.textarea && inlineAiPosition() });
