// editor-boot.js: what the rest of the app reads of editor.js before a gesture reaches it (L-general-153).
// editor.js (the "/" and "[[" menu, its block rows and commands) is bundle `editor` (lazy-entries.js), listed first in
// the Library and boards bundles and in the math editor's: it arrives with the first "/" or "[[", the first
// selection bar, the first focus of a note box, or any of those bundles. Kept here: the surface table and
// adapters, the placeholder hint, the callout data and fuzzy match (markdown.js, rich-picker.js read them at
// render), the picker door, and the menu's state and caches.

const EDITOR_SURFACES = {
  "entry-content": "note",
  //: The note *edit* form (note-edit-panels.js's `renderEditForm`), which had none of this
  //: until now: the one editing surface in the app with no "/" menu, no
  //: toolbar and no selection bar. One id, because `editingId` allows exactly
  //: one open edit form at a time.
  "entry-edit-content": "note",
  //: The capture bar's card and the quick note (audit 1031 N9, N50): the two
  //: other boxes a note is typed into had no `[[` picker, no "/" menu and a
  //: placeholder that promised neither. A saved `[[Harbor launch` was literal.
  "capture-card-body": "note",
  "quick-note-text": "note",
  "doc-content": "document",
  //: The chat composer. Asked for as part of "the chat interface needs
  //: bugfixing and more utility and features" -- "/" did nothing there, the
  //: one text box in the app where a slash menu is the *expected* affordance
  //: (every chat product the user compared this to has one). Its commands are
  //: chat's own: attach, web, plan, skills, mode. See `chatCommands`.
  "chat-input": "chat",
  //: The Agent popup's box (INBOX 1309, the owner: "the popup agent doesnt
  //: have the / command popup like chat"): the same commands, sent here.
  "command-palette-input": "agent",
  //: The skill editor's steps box (DOCUMENTS_PLAN Phase 8c). The plan gives
  //: it the "/" menu and nothing else: it is a list of instructions, not note
  //: text, so it stays a plain textarea with no Live view and no engine, and
  //: `tests/test_note_surface.py`'s `NOT_NOTE_TEXT` says so. Its own context,
  //: because the note commands are all wrong here; see `skillCommands`.
  "skill-steps": "skill",
};

//: **What context an editing surface is.**
//:
//: `EDITOR_SURFACES` is an id-to-context table by construction, and for most
//: of this file's life the hard case was the document's Live view, which was
//: one textarea per paragraph with a generated id: gating on
//: `textarea.id in EDITOR_SURFACES` gave those blocks no "/" menu at all and
//: told them the document AI commands did not apply. Neither failure logged
//: or threw, which is this repo's "a policy silently refusing the work"
//: shape. DOCUMENTS_PLAN Phase 2 made Live and Source one editor, so the
//: generated ids are gone; the surface reports `doc-content` in every view.
//:
//: Returns null, not "note", for anything that is not an editing surface, so
//: callers can tell "not a surface" from "a note".
//: Whether the open document is a code file (no rendered form). The one guard
//: for documents.js's `docFileType`, which is not loaded until Documents opens.
//: note-list-keys
//: Enter carries a list on in a note's plain box, an empty item ends it, and a pasted list takes the mark it lands on
//: (L-general-4655, 4642). The document editor's engine does this itself; these boxes are textareas.
(() => {
  const noteListKeys = (() => {
    const MARK = /^([ \t]*)(?:([-*+])[ \t]+(\[[ xX]\](?:[ \t]+|$))?|(\d{1,3})([.)])[ \t]+)/;
    //: The list line the caret is on, past its mark and outside a code fence.
    const at = (value, pos) => {
      const from = value.lastIndexOf("\n", pos - 1) + 1;
      const mark = MARK.exec(value.slice(from, pos));
      return mark && (value.slice(0, from).match(/^```/gm) || []).length % 2 === 0 ? { from, mark } : null;
    };
    const next = ([, indent, bullet, box, number, dot], n = 1) =>
      bullet ? `${indent}${bullet} ${box ? "[ ] " : ""}` : `${indent}${Number(number) + n}${dot} `;
    return {
      enter(value, pos) {
        const here = at(value, pos);
        if (!here) return null;
        const end = value.indexOf("\n", pos);
        const empty = !value.slice(here.from + here.mark[0].length, end < 0 ? value.length : end).trim();
        return empty ? { from: here.from, to: pos, text: "" } : { from: pos, to: pos, text: `\n${next(here.mark)}` };
      },
      //: A second mark typed right after the one Enter gave ("- [ ] " then "- ") takes its place.
      retyped(value, pos, from) {
        const line = value.slice(from, pos);
        const first = MARK.exec(line);
        const rest = first ? line.slice(first[0].length) : "";
        const second = MARK.exec(rest);
        if (!second || second[0] !== rest || Boolean(first[4]) !== Boolean(second[4])) return null;
        return { from, to: pos, text: first[1] + rest.trimStart() };
      },
      paste(value, pos, text) {
        const here = at(value, pos);
        const lines = text.split(/\r?\n/).filter((line) => line.trim());
        if (!here || lines.length < 2) return null;
        const out = lines.map((line, i) => (i ? next(here.mark, i) : "") + line.replace(MARK, "").trimStart());
        return { from: pos, to: pos, text: out.join("\n") };
      },
    };
  })();
  //: Where Enter last put a mark, so only that mark can be typed over.
  let given = null;
  const change = (event, box, make) => {
    if (event.defaultPrevented || EDITOR_SURFACES[box?.id] !== "note" || box.selectionStart !== box.selectionEnd) return;
    const made = make(box.value, box.selectionStart);
    if (!made) return;
    event.preventDefault();
    given = made.text.startsWith("\n") ? { box, from: made.from + 1 } : null;
    write(event, box, made);
  };
  const write = (event, box, made) => {
    if (box.kind === "codemirror") {
      event.stopPropagation();
      box.replaceRange(made.from, made.to, made.text);
      box.setSelectionRange(made.from + made.text.length, made.from + made.text.length);
      return;
    }
    box.setSelectionRange(made.from, made.to);
    //: `insertText` keeps the box's own Ctrl+Z.
    if (!document.execCommand(made.text ? "insertText" : "delete", false, made.text)) {
      box.setRangeText(made.text, made.from, made.to, "end");
      box.dispatchEvent(new InputEvent("input", { bubbles: true }));
    }
  };
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.shiftKey || event.ctrlKey || event.metaKey || event.altKey || event.isComposing) return;
    change(event, event.target, noteListKeys.enter);
  });
  document.addEventListener("input", (event) => {
    const box = given?.box;
    if (event.target !== box || box.selectionStart !== box.selectionEnd) return;
    const pos = box.selectionStart;
    if (box.value.lastIndexOf("\n", pos - 1) + 1 !== given.from) return void (given = null);
    const made = noteListKeys.retyped(box.value, pos, given.from);
    //: After the input has landed: a box may not be written from inside its own input event.
    if (made) queueMicrotask(() => write(event, box, made));
  });
  //: Capture: a box that has mounted the rendering editor handles its own paste before the event bubbles.
  document.addEventListener("paste", (event) => {
    const el = event.target;
    const box = el.tagName === "TEXTAREA" ? el : typeof noteSurfaceFor === "function" ? noteSurfaceFor(el) : null;
    change(event, box, (value, pos) => noteListKeys.paste(value, pos, event.clipboardData?.getData("text/plain") || ""));
  }, true);
  editorDocIsCode.lists = noteListKeys;
})();
//: end note-list-keys

function editorDocIsCode() {
  return typeof docFileType === "function" && !docFileType().previewable;
}

function editorSurfaceKind(box) {
  //: A surface, an element, or a node inside CodeMirror. The last of those is
  //: why this can no longer be a `instanceof HTMLTextAreaElement` check:
  //: CodeMirror's editable is a `div`, and gating on the textarea would have
  //: silently taken the "/" menu, the selection bar and the inline AI away
  //: from the document editor the moment the engine landed under it. Same
  //: "policy silently refusing the work" shape this file's own comment
  //: records for the Live view.
  const surface = editorSurfaceFor(box);
  if (!surface) return null;
  return surface.id in EDITOR_SURFACES ? EDITOR_SURFACES[surface.id] : null;
}

//: Whatever this is, as a surface, or null. `asSurface` lives in documents.js
//: beside the adapter itself.
//:
//: **That file is not always there, and the guard below used to say it always
//: was.** Its own comment read "which cannot happen in the browser (the script
//: order is fixed)", and that stopped being true the moment documents.js
//: joined the Library's lazy bundle (`LAZY_MODULES`, app.js): index.html loads
//: app.js, editor.js, dashboard.js, settings.js and tour.js, and nothing else
//: until a tab asks for it. So on every fresh load, until the person happened
//: to open Library or Documents, `asSurface` was undefined, this returned
//: null, and `editorHandleInput` bailed on its first line. Measured on the
//: branch head, 2026-09-21: typing "/" in the note capture box gave 0 menu
//: rows and `editorMenuState.open === false`. The same for the note edit box,
//: the chat composer and the skill steps box, which is four of the five
//: surfaces the feature exists for. CLAUDE.md section 6's fourth shape, a
//: policy silently refusing the work, with a comment asserting it could not.
//:
//: The fix is `editorEnsureSurfaceModule` below rather than a second copy of
//: the adapter here: `textareaSurface` hangs off `docSurfaceCache`,
//: `docReplaceRange` and `docMirrorPoint`, and a fork of it would drift.
function editorSurfaceFor(box) {
  if (!box) return null;
  if (box.kind === "textarea" || box.kind === "codemirror") return box;
  //: A board's text box or map topic while it is being typed in carries its
  //: own surface (whiteboard.js `wbEditableSurface`): it is a contenteditable,
  //: which no adapter in documents.js speaks.
  if (box.wbEditorSurface) return box.wbEditorSurface;
  if (typeof asSurface !== "function") {
    editorEnsureSurfaceModule(box);
    return null;
  }
  return asSurface(box);
}

//: Fetch the bundle that carries the surface adapters, once, and pick the
//: interrupted work back up when it lands.
//:
//: `retry` is what makes a fast typist's first "/" open a menu all the same: the
//: keystroke that found no adapter is replayed against the surface once there
//: is one, so the menu opens a moment late rather than not at all. Without it
//: the first "/" of a session would always be the one that did nothing, which
//: is the worst possible one to lose: it is the keystroke somebody presses to
//: find out whether the feature exists.
//: "@Ada" in drawn text is the chip that opens them (mention.js, fetched by the first text with a name after an "@").
const drawMentions = (root, text = root.textContent) => /(?:^|[^\w.@/+%\\-])@\w/m.test(text) && mentionLayer(root);

let editorSurfaceModulePending = null;
//: An "@" just typed in any box brings the menu's files; they say whether the box takes a mention (`asSurface.mentions`).
function editorEnsureSurfaceModule(box) {
  const el = box && box.nodeType === 1 ? box : null;
  if (!el || !(el.id in EDITOR_SURFACES || (el.matches("textarea, input[data-mention]") && el.value[el.selectionStart - 1] === "@"))) return;
  if (!editorSurfaceModulePending) {
    editorSurfaceModulePending = Promise.all([ensureModule("editor"), ensureModule("library")]).catch(() => false);
  }
  editorSurfaceModulePending.then(() => {
    if (typeof asSurface !== "function" || typeof editorHandleInput !== "function") return;
    if (document.activeElement !== el) return;
    editorHandleInput(editorSurfaceFor(el));
  });
}

//: **The second route, and the affordance that says either exists.**
//: DOCUMENTS_PLAN 18c: the owner asked for these commands to be "discoverable
//: by the user", and until now the only way in was to already know that "/"
//: did something. Section 18's decision 5 forbids adding to the chrome (a
//: thirteenth button on a twelve-control toolbar teaches nothing), so this is
//: two things that cost no chrome at all:
//:
//: * Ctrl+/ opens the menu with an empty query, from anywhere in one of these
//:   surfaces. A route that is not "type a character into your own text" also
//:   answers the person who wants the list without leaving a stray slash
//:   behind if they change their mind.
//: * Every one of these surfaces says so in its own placeholder, which is the
//:   one piece of copy that is visible exactly while the box is empty and
//:   gone the moment it is not. The capture box already taught `[[` there;
//:   this is the same teaching in the same place.
//:
//: Recorded as a decision in DOCUMENTS_PLAN section 18 rather than taken
//: quietly, because 18c's own gate asked for "the visible route" and the
//: decision above rules out the obvious one.
const EDITOR_MENU_HINT = "Press / for blocks and commands";

//: The keystroke itself goes through `DEFAULT_SHORTCUTS`/`runShortcut`
//: (app.js) rather than through a listener of this file's own, for two
//: reasons. It is then rebindable like every other chord, and it appears in
//: the shortcuts cheat sheet, which is the third of decision 3's three ways a
//: command has to be findable. A second listener here would also fire
//: alongside app.js's chorded dispatcher and insert two slashes.
//:
//: Answers false when there is no editing surface focused, so the dispatcher
//: can fall through to whatever else wants the chord.
function editorOpenMenuByShortcut() {
  const surface = editorSurfaceFor(document.activeElement);
  if (!surface || !editorSurfaceKind(surface)) return false;
  //: The slash is written into the text, not faked: the menu filters on what
  //: follows it and closes when it is deleted, so both routes have to leave
  //: the surface in the same state, or Escape and Backspace would behave
  //: differently depending on how the menu was opened.
  //: A "/" glued to a word is not a token (`editorTokenAt`: "and/or"), so Insert at the end of "Intro line" left "Intro line/"
  //: and no menu; a space goes in front, as the phone's Insert does (L-documents-1352). `padded` lets Escape take both back.
  //: A selection is kept, the slash goes after it: Insert over highlighted lines wrote "/" in their place and the text was gone.
  const from = surface.selectionEnd;
  const before = from === 0 ? "\n" : String(surface.value)[from - 1];
  const pad = /\s/.test(before) ? "" : " ";
  surface.setRangeText(pad + "/", from, from, "end");
  surface.dispatchEvent(new InputEvent("input", { bubbles: true, data: "/" }));
  editorMenuState.byButton = { surface, from, length: pad.length + 1 };
  return true;
}


//: The placeholder half. Applied from here rather than written into the
//: markup because one of the four surfaces (`entry-edit-content`) is built in
//: JS every time a note is opened, and a hint that three boxes carry and the
//: fourth does not is worse than none: it teaches that the feature is
//: per-box. Appended to whatever the box already says, once.
function editorHintPlaceholder(box) {
  const text = editorHintPlaceholder.text(box);
  if (text && text !== box.getAttribute("placeholder")) box.setAttribute("placeholder", text);
}

//: What the box should say, or nothing when it is to be left alone: reads only, so the size job
//: can ask in the resize phase's reads and write with its writes.
editorHintPlaceholder.text = function editorHintText(box) {
  if (!box || !(box.id in EDITOR_SURFACES)) return;
  //: The prompt the box was built with, kept apart from the joined text so a
  //: resize can take the hint off again as well as put it on.
  const current = box.dataset.hintBase ?? (box.getAttribute("placeholder") || "");
  if (current.includes(EDITOR_MENU_HINT)) return;
  //: **A second line only where there is a second line to spare** (the owner,
  //: 2026-09-21: "the 'press / for blocks and commands' line in the empty chat
  //: bar raises the chat bar height a bit"). A composer that grows to fit its
  //: content measures the placeholder too, so a newline in it makes an empty
  //: box one row taller than the message it is waiting for. The note editor
  //: has the room and reads better with the hint under the prompt; the chat
  //: bar is one row by design, and there the hint joins the sentence.
  const tall = (Number(box.getAttribute("rows")) || 1) > 2;
  //: **Joined only when the whole sentence fits the box** (the owner,
  //: 2026-12-13: the dock's placeholder was cut mid-word with the web panel
  //: open). This was a window width, 800, which knows nothing of the chat
  //: column; the box's own width and the text's measured width do. The
  //: sentence is whole or it is not there, and the box re-decides on a resize.
  let wired = false;
  if (!tall && !box.dataset.hintBase) {
    //: One job on the shared size observer (prefs.js): the dock's column changes with a
    //: side panel, a sidebar or a window edge, none of which a one-off check at boot sees.
    //: **In the observer's own pass, not the next frame's callback, and no measure on the first call** (L-general-1108: the
    //: Settings pane's build measured every box, a style and layout of the new pane, 122ms at 4x; the observer reports a box
    //: it is newly given before the first paint, with layout clean, and cuts the hint back then if it does not fit).
    observeSize(box, { read: () => editorHintPlaceholder.text(box), write: (text) => text && text !== box.getAttribute("placeholder") && box.setAttribute("placeholder", text) });
    wired = true;
  }
  if (!tall) box.dataset.hintBase = current;
  const lead = /[.!?]$/.test(current) ? current : `${current}.`;
  const joined = tall
    ? (current ? `${current}\n${EDITOR_MENU_HINT}.` : `${EDITOR_MENU_HINT}.`)
    : (current ? `${lead} ${EDITOR_MENU_HINT}.` : `${EDITOR_MENU_HINT}.`);
  //: Whether `joined` fits the box's text area on one line, measured in the box's own font so it follows
  //: the user's text size and the theme's face.
  if (wired) return joined;
  const fits = (text) => {
    const cs = getComputedStyle(box);
    const ctx = (editorHintPlaceholder.ctx ||= document.createElement("canvas").getContext("2d"));
    ctx.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    const room = box.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    //: A hidden box (Chat or Documents while another tab is up) has no width to judge: it keeps the
    //: whole hint, and the size job above re-decides the moment it is shown (slashicons sweep).
    return room <= 0 || ctx.measureText(text).width <= room;
  };
  //: A box that names a shorter prompt (`data-placeholder-short`, the popup agent: 231px of words in a 203px field at 360, the
  //: owner 2026-12-21 "the ghost text gets cut off") falls back to it when even the plain prompt does not fit.
  const plain = box.dataset.placeholderShort && !fits(current) ? box.dataset.placeholderShort : current;
  return tall || fits(joined) ? joined : plain;
};

//: Only the boxes not wired yet: a wired one is decided by its size job, and asking it again here measured it in the middle of
//: building a surface (92ms of forced layout on the first Settings open at 4x CPU, one box after another).
function editorHintAllPlaceholders() {
  for (const id of Object.keys(EDITOR_SURFACES)) {
    const box = document.getElementById(id);
    if (box && !box.dataset.hintBase) editorHintPlaceholder(box);
  }
}

//: Twice: once at boot for the surfaces the markup ships, and once whenever a
//: surface takes focus, which covers the edit form built after boot.
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", editorHintAllPlaceholders);
} else {
  editorHintAllPlaceholders();
}
document.addEventListener("focusin", (event) => editorHintPlaceholder(event.target), true);
//: And as each lazy surface is built, so a box in it says so before it is focused (the Documents box did not).
for (const name of ["notes", "chat", "documents", "library", "quickNote"]) onSurface(name, editorHintAllPlaceholders);

//: And warmed on focus, so the bundle is usually already there by the time
//: anything is typed. Focusing an editing surface is the earliest honest
//: signal that these commands are about to be wanted.
//:
//: **But not in the frame of the press.** Arriving on Chat focuses the
//: composer, and fetching the bundle there put 17 scripts (d3, documents.js,
//: the whiteboard files, about 2 MB) on the main thread in the window the
//: page itself is being drawn: the first long task of a first Chat visit
//: (`scratchpad/ui-sweeps/tabenter.js`, 192 ms of `documents.js` at 4x CPU).
//: It waits out the arrival and runs when the page is idle. A key that needs
//: the adapter before then still asks for the bundle itself
//: (`editorSurfaceFor`), so the first "/" is replayed, not lost.
//: **Heavy downloads only on a link and a pointer that can take them** (L-general-154): one focus pulled 203 files, 1.5 MB, and the first
//: typed words the grammar checker's 8 MB; a phone on the LAN passes a cores check. Data saving, a link slower than 4g or a touch
//: screen as the main pointer skips the focus warm and the composer's grammar pass (a "/" still fetches the bundle and is replayed).
function editorHeavyOk() {
  const link = navigator.connection;
  return !(link?.saveData || (link?.effectiveType && link.effectiveType !== "4g") || matchMedia("(pointer: coarse)").matches);
}
const EDITOR_WARM_DELAY_MS = 2000;
const editorWarm = { timer: 0 };
function editorWarmSurfaceModule(el) {
  clearTimeout(editorWarm.timer);
  editorWarm.timer = setTimeout(() => {
    const run = () => {
      if (editorHeavyOk() && document.activeElement === el && typeof asSurface !== "function") editorEnsureSurfaceModule(el);
    };
    if (window.requestIdleCallback) requestIdleCallback(run, { timeout: 2000 });
    else run();
  }, EDITOR_WARM_DELAY_MS);
}
document.addEventListener(
  "focusin",
  (event) => {
    const el = event.target;
    if (!el || el.nodeType !== 1 || !(el.id in EDITOR_SURFACES)) return;
    if (typeof asSurface === "function") return;
    editorWarmSurfaceModule(el);
  },
  true
);

// The callout kinds, their icon and their accessible label. Kept as data
// because three things read it: the "/" menu builds a command per kind, the
// renderer maps a parsed kind onto an icon, and the CSS keys a colour off
// `.callout-{kind}`. A kind added here needs a matching CSS block and nothing
// else.
//: **`ph:` tokens, not emoji, and this was the last place in the app drawing
//: its own alphabet.** The eight kinds carried \u{1F4DD}, \u{1F4A1} and six
//: more, which rendered at the system emoji face and size beside a menu whose
//: every other row is Phosphor: two faces, two weights, one row. Both readers
//: of this table take a token now (the "/" menu row through `setLabel`, the
//: renderer through an `<i class="ph ...">`), and `tests/test_no_glyph_icons.py`
//: carries the eight so they cannot come back.
//:
//: **Obsidian's whole set, with its aliases** (INBOX 421 b: the blocks were
//: "limited in what they can do"). Eight kinds became fourteen: the thirteen
//: Obsidian ships, so a vault's callouts arrive here looking the way they were
//: written, and `toggle`, this app's plain disclosure (a fold with no colour,
//: Notion's toggle) spelled as a callout so it degrades to a quote elsewhere.
//: `about` is the "/" menu's one line for the row and its preview; `aliases`
//: are the other names Obsidian accepts for the same kind. The colour is the
//: stylesheet's (`.callout-{kind}`, `.cm-md-callout-{kind}`), keyed off the
//: palette tokens so every kind has a light and a dark value.
// EDITOR-BLOCKS-BEGIN
const CALLOUT_KINDS = {
  note: { icon: "ph:note", label: "Note", about: "A point worth setting apart" },
  abstract: { icon: "ph:clipboard-text", label: "Summary", about: "The short version, up front", aliases: ["summary", "tldr"] },
  info: { icon: "ph:info", label: "Info", about: "Background the reader may need" },
  "todo": { icon: "ph:check-square", label: "To do", about: "Something still to be done" },
  tip: { icon: "ph:lightbulb", label: "Tip", about: "A better way to do it", aliases: ["hint", "important"] },
  success: { icon: "ph:check-circle", label: "Success", about: "What worked, or what is done", aliases: ["check", "done"] },
  question: { icon: "ph:question", label: "Question", about: "An open question", aliases: ["help", "faq"] },
  warning: { icon: "ph:warning", label: "Warning", about: "Careful: this can go wrong", aliases: ["caution", "attention"] },
  failure: { icon: "ph:x-circle", label: "Failure", about: "What did not work", aliases: ["fail", "missing"] },
  danger: { icon: "ph:warning-octagon", label: "Danger", about: "Stop: this does harm", aliases: ["error"] },
  bug: { icon: "ph:bug", label: "Bug", about: "A known fault and its symptoms" },
  example: { icon: "ph:flask", label: "Example", about: "A worked case" },
  quote: { icon: "ph:quotes", label: "Quote", about: "Somebody else's words, set apart", aliases: ["cite"] },
  toggle: { icon: "ph:caret-circle-right", label: "Toggle", about: "Folded away until clicked, no colour" },
};

//: The canonical kind for a name as written (`Warning`, `caution`, `tldr`),
//: or null for a name that is not one.
function calloutKindOf(raw) {
  const name = String(raw || "").toLowerCase();
  if (!name) return null;
  if (Object.prototype.hasOwnProperty.call(CALLOUT_KINDS, name)) return name;
  for (const [kind, meta] of Object.entries(CALLOUT_KINDS)) {
    if ((meta.aliases || []).includes(name)) return kind;
  }
  return null;
}

//: A callout's first line with its kind and fold flag changed and nothing
//: else: the quote marker, the title and anything after them stay exactly as
//: written. `fold` is "" (always open), "-" (folded) or "+" (foldable, open).
//: A line with no `[!kind]` marker comes back unchanged.
function calloutRewriteHead(line, kind, fold = "") {
  const next = String(line).replace(/\[![\w-]+\][-+]?/, `[!${kind}]${fold}`);
  //: The "/" menu titles a callout with its kind's own name: that title goes with the kind, one that was typed stays.
  const [, was, title] = /\[!([\w-]+)\][-+]?\s*(.*?)\s*$/.exec(String(line)) || [];
  const own = was && CALLOUT_KINDS[calloutKindOf(was)]?.label;
  return own && title === own && CALLOUT_KINDS[kind] ? next.replace(/\S.*$/, (rest) => rest.slice(0, rest.lastIndexOf(own)) + CALLOUT_KINDS[kind].label) : next;
}

//: **Letters in order, anywhere** (the "/" menu's search). Returns the
//: indexes of the label's characters that matched, for the highlight, or null.
//: Greedy from the left, which is what a reader scanning the label expects to
//: see lit up.
function editorFuzzyMatch(label, query) {
  const hay = String(label || "").toLowerCase();
  const needle = String(query || "").toLowerCase();
  if (!needle) return [];
  const hits = [];
  let from = 0;
  for (const ch of needle) {
    const at = hay.indexOf(ch, from);
    if (at === -1) return null;
    hits.push(at);
    from = at + 1;
  }
  return hits;
}

//: Rank rows for a query, best first, stable within a tier: a label equal
//: to it ("table" finds Table before Table of contents), a label that
//: starts with it, a word in the label that does, a keyword that does, the
//: label containing it, a keyword containing it, and last the letters in
//: order anywhere in the label ("twc" finds Two columns; three letters at most). No query keeps the
//: table's own order, which is the grouped menu.
function editorFuzzyRank(rows, query) {
  const needle = String(query || "").toLowerCase().trim();
  if (!needle) return rows.slice();
  const scored = [];
  rows.forEach((row, index) => {
    const label = String(row.label || "").toLowerCase();
    const keywords = (row.keywords || []).map((k) => String(k).toLowerCase());
    let score = -1;
    if (label === needle) score = 0;
    //: From three letters the closer label leads among prefixes: "/tab" took Table of contents, first in
    //: menu order, over Table (L-documents-196, audit b2). Shorter keeps the menu order.
    else if (label.startsWith(needle)) score = 0.5 + (needle.length >= 3 ? Math.min(label.length, 400) / 1000 : 0);
    else if (label.split(/[\s-]+/).some((word) => word.startsWith(needle)) || ` ${label}`.includes(` ${needle}`)) score = 1;
    else if (keywords.some((k) => k.startsWith(needle))) score = 2;
    else if (label.includes(needle)) score = 3;
    else if (keywords.some((k) => k.includes(needle))) score = 4;
    //: Letters in order is for a short abbreviation ("tbc"). From four letters
    //: a word that matched nothing else is a word, not an abbreviation: "/file"
    //: ranked the Failure callout first and Enter inserted it (DX7, audit 1102).
    else if (needle.length > 1 && needle.length < 4 && editorFuzzyMatch(label, needle)) score = 5;
    if (score >= 0) scored.push({ row, score, index });
  });
  scored.sort((a, b) => a.score - b.score || a.index - b.index);
  return scored.map((s) => s.row);
}
//: What an empty callout body says until something is written in it.
function calloutHint(kind) {
  const own = { "todo": "Write the task", toggle: "Write what folds away", success: "Write what worked", failure: "Write what failed" };
  const meta = CALLOUT_KINDS[kind];
  return own[kind] || `Write the ${meta ? meta.label.toLowerCase() : "note"}`;
}

//: A fold written as HTML, the way GitHub and most exports write one, as the lines of the toggle it is (L-documents-3280):
//: its summary is the toggle's title, `open` its flag, and every line keeps its place so a tick inside finds its source.
//: Any other tag stays text. An unclosed one is half typed; one inside a code fence is an example; a nested one is the body's.
mdColumnsFrom.details = (lines, start) => {
  const opened = /^\s*<details\b([^>]*)>(.*)$/i.exec(lines[start] || "");
  if (!opened) return null;
  const body = [opened[2]];
  let deep = 1, fenced = false, end = start;
  for (let line = opened[2]; ; line = lines[end]) {
    if (MD_CODE_FENCE.test(line)) fenced = !fenced;
    if (!fenced) for (const tag of line.replace(/\x60[^\x60]*\x60/g, "").matchAll(/<(\/?)details\b[^>]*>/gi)) deep += tag[1] ? -1 : 1;
    if (end > start) body.push(line);
    end += 1;
    if (deep <= 0) break;
    if (end >= lines.length) return null;
  }
  body.push(body.pop().replace(/<\/details>(?!.*<\/details>).*$/i, ""));
  let title = "";
  const text = body.join("\n").replace(/^(\s*)<summary\b[^>]*>([\s\S]*?)<\/summary>[ \t]*/i, (all, before, words) => {
    title = words;
    return all.replace(/[^\n]/g, "");
  });
  const marks = { b: "**", strong: "**", i: "*", em: "*", code: "\x60" };
  title = title.replace(/<\/?(\w+)[^>]*>/g, (tag, name) => marks[name.toLowerCase()] ?? (/^(u|su[bp])$/i.test(name) ? tag : "")).replace(/\s+/g, " ").trim();
  const [first, ...rest] = text.split("\n");
  return { quoted: [`[!toggle]${/\bopen\b/i.test(opened[1]) ? "+" : "-"} ${title || "Details"}`, ...(first.trim() ? [first] : []), ...rest], end };
};

// EDITOR-BLOCKS-END

//: What ends a paragraph above it: a columns fence, or a fold written as HTML.
mdColumnsFrom.opens = (line) => MD_COLS_OPEN.test(line) || /^\s*<details\b[^>]*>/i.test(line);

//: The columns or the HTML fold that opens on `lines[i]`, drawn, and the line after it; null for any other line.
mdColumnsElement.from = (lines, i, depth, line, renderInto) => {
  const columns = depth < MD_MAX_DEPTH ? mdColumnsFrom(lines, i) : null;
  if (columns) return { el: mdColumnsElement(columns.columns, renderInto), end: columns.end };
  const fold = depth < MD_MAX_DEPTH ? mdColumnsFrom.details(lines, i) : null;
  return fold && { el: mdCalloutElement(fold.quoted, depth, line), end: fold.end };
};


//: **The one icon and emoji picker, fetched on first use** (MINDMAP_PLAN.md
//: decision 43): `LAZY_MODULES.iconPicker` names icon-picker.js and its
//: stylesheet, and `LAZY_ENTRY_POINTS.iconPicker` (app.js) stands in for
//: `openIconPicker` until they arrive. This is the one door every caller
//: (the map, the board, both editors) goes through. Resolves once the panel
//: is open; a load that fails (offline, the file gone) does nothing.
function pickIconOrEmoji(options) {
  //: The movable-panel module first, so the panel is placed once, in its final
  //: place (INBOX 1542): adopted late, it was placed twice.
  return Promise.all([ensureModule("panelMovable"), ensureModule("iconPicker")]).then(() => openIconPicker(options));
}

const editorMenuState = {
  open: false,
  textarea: null,
  trigger: null, // "/", "[[" or "```" (the code block's language step)
  items: [],
  index: 0,
  start: 0, // index in textarea.value where the trigger token begins
  query: "", // what was typed after the trigger, for the highlight
  walked: false, // a row was reached with the keys, so Space takes it
  passed: null, // where the "@" the writer closed with Escape stands
  byButton: null, // the "/" the Insert button wrote, so Escape can take it back out
};

//: Escape on a menu the Insert button opened, with nothing typed after the "/", takes the slash it wrote back out; a "/" the
//: person typed stays, they may want it (L-documents-1352).
editorMenuState.takeBack = () => {
  const made = editorMenuState.byButton;
  editorMenuState.byButton = null;
  const surface = editorMenuState.textarea;
  if (!made || made.surface !== surface) return;
  const token = editorTokenAt(surface, "/");
  if (!token || token.fragment || surface.selectionStart !== made.from + made.length) return;
  surface.setRangeText("", made.from, made.from + made.length, "end");
  surface.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "deleteContentBackward" }));
};

//: The Library gallery and the documents, fetched once per menu session.
let editorFileCache = null;
let editorDocumentCache = null;

//: Every character typed. The engine's own edits arrive through `editorHandleInput` (documents-view.js); a box with no
//: adapter yet fetches the bundles and the keystroke is replayed (`editorEnsureSurfaceModule`).
document.addEventListener("input", (event) => {
  if (typeof docEventFromCm === "function" && docEventFromCm(event.target)) return;
  const surface = editorSurfaceFor(event.target);
  if (typeof editorHandleInput !== "function") {
    if (surface) editorEnsureSurfaceModule(event.target);
    return;
  }
  editorHandleInput(surface, event.inputType === "insertText");
});
