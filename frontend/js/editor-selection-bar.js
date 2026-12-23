// editor-selection-bar.js: editor selection bar, out of editor.js (L-world-class-914 size cap).
// Classic script, loaded right after editor.js, so top-level order is unchanged.

//: Tab's next row: the next group in the whole "/" catalogue, else the next row, wrapping.
function editorMenuTab(step, count) {
  const at = editorMenuState.index;
  if (editorMenuState.trigger === "/" && !editorMenuState.query && editorGroupStarts().length > 1) return editorSetActive(editorNextGroupStart(step), true);
  const from = at < 0 && step < 0 ? 0 : at;
  editorSetActive((from + step + count) % count, true);
}

document.addEventListener(
  "keydown",
  (event) => {
    if (!editorMenuState.open) return;
    //: Compared as *surfaces*: the event target inside CodeMirror is whichever
    //: line element the caret is in, never the object the menu was opened on.
    const surface = editorSurfaceFor(event.target);
    if (surface !== editorMenuState.textarea) {
      //: **The same box under a new engine.** The note capture box is a
      //: textarea until the note engine mounts over it, which happens when
      //: the bundle lands after the first focus: a "/" typed in that gap
      //: opened the menu on the textarea, and every key after the mount came
      //: from the engine and was ignored here (measured: Tab wrote two
      //: spaces into the note with the menu still showing). Same id, same box:
      //: the menu follows it.
      if (!surface || !editorMenuState.textarea || !surface.id || surface.id !== editorMenuState.textarea.id) return;
      editorMenuState.textarea = surface;
    }
    const { items } = editorMenuState;

    //: Arrows walk the rows (wrapping), Home and End jump to the ends, Enter
    //: chooses, Escape closes. Tab and Shift+Tab walk too (the owner,
    //: 2026-12-23: "I cant tab through popup auto fill options"), except in
    //: the whole "/" catalogue, where they jump a group (Coda's gesture, the
    //: only fast way through sixty rows). The only row there is, is taken.
    //: Once a row has been walked to, Space takes it as Enter does; before
    //: that it is a space in the text being written.
    if (["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) {
      if (!items.length) return;
      //: No row is lit (somebody new under "@"): only Down goes into the list, the rest move the caret as in any text.
      if (editorMenuState.index < 0 && event.key !== "ArrowDown") return editorCloseMenu();
      event.preventDefault();
      const last = items.length - 1;
      const next =
        event.key === "Home" ? 0
          : event.key === "End" ? last
            : (editorMenuState.index + (event.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
      editorSetActive(next, true);
      editorMenuState.walked = true;
      return;
    }
    if (event.key === "Tab" && items.length > 1) {
      event.preventDefault();
      event.stopPropagation();
      editorMenuTab(event.shiftKey ? -1 : 1, items.length);
      editorMenuState.walked = true;
      return;
    }
    if (event.key === "Enter" || event.key === "Tab" || (event.key === " " && editorMenuState.walked)) {
      if (!items[editorMenuState.index]) return;
      event.preventDefault();
      // stopPropagation as well as preventDefault: the capture box submits on
      // Ctrl+Enter and the document editor has its own Enter handling, and
      // choosing from a menu must not also trigger the surface behind it.
      event.stopPropagation();
      editorRunItem(editorMenuState.index);
      return;
    }
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      editorMenuState.takeBack();
      if (editorMenuState.trigger === "@") editorMenuState.passed = editorMenuState.start;
      editorCloseMenu("escape");
    }
  },
  true // capture phase, so the menu answers before the surface's own handlers
);

// Clicking anywhere else, or moving the caret with the mouse, dismisses it.
document.addEventListener("mousedown", (event) => {
  if (!editorMenuState.open) return;
  //: By the press's path, not where the row is now: a row that opens the next list ("Contact", "Link to a note") has redrawn
  //: the menu by the time the press gets here, and its own press closed the list it had just opened (2026-12-23).
  if (event.composedPath().includes($("editor-menu"))) return;
  editorCloseMenu();
});

// Scrolling the *page* moves the caret out from under a menu anchored to it,
// so the menu closes. Scrolling *inside the menu itself* must not, reported
// directly: "the popup options for commands aren't scrollable and disappear
// when I try to scroll them". This listener is on the capture phase, so it saw
// the menu's own wheel-scroll before it reached the menu and shut it every
// time, which is exactly the shape of bug that makes a list look un-scrollable
// rather than merely short.
//:
//: **And it follows the caret rather than closing on every scroll** (INBOX
//: 421 c: "sometimes it doesnt open at all"). Typing the "/" that opens the
//: menu can itself scroll: the editor keeps the caret in view, so a "/" on
//: the last visible line scrolls the editor by a line, and that scroll closed
//: the menu the keystroke had just opened (measured at 390 wide: a "/" at the
//: end of a document opened nothing). The menu is re-placed at the caret on
//: the next frame, and closes only when the caret has left the window.
let editorFollowFrame = 0;
document.addEventListener(
  "scroll",
  (event) => {
    if (!editorMenuState.open) return;
    const menu = $("editor-menu");
    if (menu && (event.target === menu || menu.contains(event.target))) return;
    if (editorFollowFrame) return;
    editorFollowFrame = requestAnimationFrame(() => {
      editorFollowFrame = 0;
      const { textarea } = editorMenuState;
      if (!editorMenuState.open || !textarea) return;
      const at = editorCaretPoint(textarea);
      const gone = at.offscreen || at.top + at.lineHeight < 0 || at.top > window.innerHeight;
      if (gone) editorCloseMenu();
      else editorPositionMenu(textarea, true);
    });
  },
  true
);

onViewportResize({ write: () => editorMenuState.open && editorCloseMenu() });

// ---------------------------------------------------------------------------
// The selection toolbar
// ---------------------------------------------------------------------------
//
// Asked for with a link to Obsidian's editing-toolbar plugin: *"pease upgrade
// the way the toolbar works in everything to be like this obsidian toolbar
// plugin. Ive used it and it is great."*
//
// The thing that plugin actually changes is **where the buttons are**, not
// which ones exist: this app's fixed toolbar already has more of them. A bar
// that follows the text you selected puts formatting where you are looking,
// instead of at the top of a panel you may have scrolled a screen away from.
//
// Built on the two pieces that were already here: `editorCaretPoint` (a
// textarea has no Range, so the caret is measured with a mirror element) and
// `applyMarkdown` (documents.js), so this adds a *place*, not a second opinion
// about what `**` means. Nothing here knows any markdown.
//: **In the order of the work** (DOCUMENTS_PLAN 29): what the block is, how the words look, what you say about them, Atlas.
//: Turn into is first and in words, the one control here no icon says; Heading and Quote are its rows, so they show only where it cannot.
const SELECTION_BAR_ACTIONS = [
  { turn: true, label: "ph:swap Turn into", title: "Turn into another block" },
  { md: "bold", label: "ph:text-b", title: "Bold (Ctrl+B)" },
  { md: "italic", label: "ph:text-italic", title: "Italic (Ctrl+I)" },
  { md: "strike", label: "ph:text-strikethrough", title: "Strikethrough" },
  { md: "highlight", label: "ph:highlighter", title: "Highlight" },
  { md: "code", label: "ph:code", title: "Inline code" },
  { md: "link", label: "ph:link", title: "Link" },
  { md: "h2", label: "ph:text-h", title: "Heading" },
  { md: "quote", label: "ph:quotes", title: "Quote" },
  //: Documents only: a remark on the words (it was reachable from the strip's Style menu alone).
  { md: "annotate", rule: true, label: "ph:chat-teardrop-text", title: "Comment on the selection" },
  //: INBOX 1728: documents only (hidden elsewhere in `selectionBarShow`); opens the two note rows.
  { note: true, label: "ph:note", title: "Selection to a note" },
  //: **Not a formatting action, and it says so with a rule beside it.**
  //: REDESIGN.md §R7.1 item 1, quoted from the request: *"able to highlight
  //: text and say something in the chat and the agent gets the context of
  //: what is highlighted and cursor position."* It is the highest ratio of
  //: "feels capable" to work in that whole section, and this bar is already
  //: the thing on screen the moment a selection exists, a second control
  //: somewhere else would be a second thing to find.
  { ask: true, rule: true, label: "ph:chat-circle", title: "Ask Atlas about this selection" },
  //: **The second half of that pair: change it here, rather than talk about
  //: it there.** Asking sends the selection to the chat and leaves the text
  //: alone; this rewrites the selection in place. They belong next to each
  //: other because the choice between them is the whole decision, and a
  //: selection is the moment it gets made. Document surfaces only: see
  //: `inlineAiAvailable`, so the button is skipped where it could not work.
  { inlineAi: true, label: "ph:sparkle", title: "Rewrite this with AI", chord: "inlineAi" },
];

const selectionBarState = { textarea: null };

function selectionBarElement() {
  let bar = document.getElementById("selection-bar");
  if (bar) return bar;
  //: Built once, lazily, rather than sitting in index.html: it belongs to this
  //: file's behaviour, and a hidden bar in the markup would be one more thing
  //: for the id/duplicate-listener lints to police for no gain.
  bar = document.createElement("div");
  bar.id = "selection-bar";
  bar.className = "selection-bar hidden";
  bar.setAttribute("role", "toolbar");
  bar.setAttribute("aria-label", "Format the selection");
  for (const action of SELECTION_BAR_ACTIONS) {
    if (action.rule) {
      //: A hairline, so "ask about this" does not read as a ninth way to
      //: change the text. Same separator the chat dock's control strip uses
      //: between its own groups.
      const rule = document.createElement("span");
      rule.className = "selection-bar-rule";
      rule.setAttribute("aria-hidden", "true");
      bar.appendChild(rule);
    }
    const button = document.createElement("button");
    button.type = "button";
    button.className = action.turn ? "ghost small" : "ghost small icon-button";
    if (action.inlineAi) {
      button.dataset.inlineAi = "1";
      button.dataset.needsModel = "Rewriting with Atlas needs a model";
      button.dataset.modelOffer = "Ask Atlas about this selection, beside it, answers from your notes without one.";
    }
    if (action.md) button.dataset.md = action.md;
    if (action.turn) button.dataset.turn = "1";
    if (action.note) button.dataset.note = "1";
    if (action.ask) button.dataset.ask = "1";
    button.title = shortcutTitle(action.title, action.chord);
    button.setAttribute("aria-label", action.title);
    setLabel(button, action.label);
    //: `mousedown`, not `click`, and prevented: a click would first move focus
    //: out of the textarea, and the browser drops the selection on the way, 
    //: so by the time the handler ran there would be nothing selected to wrap.
    button.addEventListener("mousedown", (event) => {
      event.preventDefault();
      const textarea = selectionBarState.textarea;
      if (!textarea) return;
      if (action.turn) {
        if (typeof docTurnIntoMenu === "function") docTurnIntoMenu(textarea.id, button);
        return;
      }
      if (action.note) {
        docSelectionNoteMenu(textarea, button);
        return;
      }
      if (action.ask) {
        askAboutSelection(textarea);
        selectionBarHide();
        return;
      }
      if (action.inlineAi) {
        //: With no model this is the gate's offer (`data-model-offer`): the
        //: press says why, rather than opening a bar that cannot answer.
        if (button.getAttribute("aria-disabled") === "true") {
          openModelOffer(button);
          return;
        }
        //: The selection is read from the textarea *before* the bar takes
        //: focus, which `inlineAiOpen` does on its first two lines, the same
        //: reason this whole handler is on `mousedown`.
        inlineAiOpen(textarea);
        return;
      }
      applyMarkdown(action.md, textarea.id);
      //: Deliberately *not* hidden here. `applyMarkdown` leaves the text it
      //: wrapped selected, so the bar re-anchors to it on the next
      //: `selectionchange`, which is what lets bold-then-italic be two
      //: presses rather than a re-selection between them. Hiding it made the
      //: bar blink out and straight back in.
    });
    bar.appendChild(button);
  }
  document.body.appendChild(bar);
  return bar;
}

function selectionBarHide() {
  //: The AI row is inside this bar (L-ui-modernisation-283), so hiding the bar
  //: while it is open closes it properly: its request, its state, the focus.
  if (typeof inlineAiState === "object" && inlineAiState.phase !== "idle") return inlineAiClose();
  selectionBarState.textarea = null;
  document.getElementById("selection-bar")?.classList.add("hidden");
}

//: **Below the line, and a selection that runs on goes under its last line** (L-documents-2046):
//: below the first line the bar hid lines 2 and 3 of a select-all, text the selection was made to
//: act on. Under the last line it lies on the tail padding or on text that is not selected, kept on screen.
selectionBarState.below = function (textarea, top, lineHeight, height, margin) {
  const y = top + (lineHeight || 20) + 6;
  if (!(textarea.selectionEnd > textarea.selectionStart) || typeof textarea.coordsAt !== "function") return y;
  const end = textarea.coordsAt(textarea.selectionEnd);
  if (end.offscreen || end.top <= top) return y;
  return Math.min(end.top + (end.lineHeight || lineHeight || 20) + 6, Math.max(y, window.innerHeight - height - margin));
};

//: **A place the app shows is not a selection to format**: the match under the find panel (L-documents-1345), anything while
//: the find panel has the focus (after a replace no match is marked, and at 390 the bar lay on the panel's steps), or the words
//: a suggestion's row has just marked (`docProseJump`); the bar lay over the row that was pressed.
function selectionIsShown(textarea) {
  const shown = window.docShownRange === `${textarea.selectionStart}:${textarea.selectionEnd}`;
  if (!shown) window.docShownRange = "";
  return shown || document.querySelector("#doc-editor .cm-searchMatch-selected") || document.activeElement?.closest(".cm-search");
}

//: Which controls fit the text it stands over; true for code. **No prose formatting over code** (INBOX 409: every one of
//: them would write markdown into the file): it keeps Ask and Rewrite.
function selectionBarRoles(bar, textarea) {
  const inDocument = editorSurfaceKind(textarea) === "document";
  const code = inDocument && editorDocIsCode();
  for (const button of bar.querySelectorAll("[data-md], [data-turn], .selection-bar-rule")) button.hidden = code;
  bar.querySelector("[data-note]").hidden = !inDocument || typeof docSelectionNoteItems !== "function";
  if (code) return true;
  const turn = bar.querySelector("[data-turn]");
  turn.hidden = typeof docTurnIntoMenu !== "function";
  for (const md of ["h2", "quote"]) bar.querySelector(`[data-md="${md}"]`).hidden = !turn.hidden;
  const comment = bar.querySelector('[data-md="annotate"]');
  comment.hidden = comment.previousElementSibling.hidden = !inDocument;
  return false;
}

selectionBarShow.ask = (bar, textarea) => {
  const doc = textarea.id === "doc-content" && typeof currentDoc !== "undefined" ? currentDoc : null;
  bar.querySelector("[data-ask]").hidden = !atlasMayRead(doc);
};

function selectionBarShow(textarea) {
  //: The menu code (editor.js) arrives with the first selection; the bar is drawn once it has (L-general-153).
  if (!ensureModule.ready.has("editor")) {
    ensureModule("editor").then(selectionBarSync);
    return false;
  }
  //: **A note box with its own bar gets no second one** (UI_MODERNISATION 13.2,
  //: L-ui-modernisation-39: the bar, the selection bar, the inline AI and the
  //: slash menu were four surfaces for one task). Capture's strip and the edit
  //: form's clone carry every action this bar had (Turn into holds Heading and
  //: Quote, Ask is the strip's own button); a note box with no strip (the quick
  //: note, the capture card) keeps this one. False tells a caller it stood down.
  if (editorSurfaceKind(textarea) === "note" && document.querySelector(`[data-md-target="${textarea.id}"]`)?.getClientRects().length) {
    selectionBarHide();
    return false;
  }
  if (editorSurfaceKind(textarea) === "document" && selectionIsShown(textarea)) {
    selectionBarHide();
    return false;
  }
  const bar = selectionBarElement();
  selectionBarState.textarea = textarea;
  //: Shown only where it can run. A control that is present and refuses is
  //: worse than one that is absent: the first teaches that the feature is
  //: broken, the second that it belongs to documents.
  selectionBarShow.ask(bar, textarea);
  const magic = bar.querySelector("[data-inline-ai]");
  if (magic) magic.hidden = !inlineAiAvailable(textarea);
  const code = selectionBarRoles(bar, textarea);
  const turn = bar.querySelector("[data-turn]");
  //: **Never a second copy of the phone's formatting bar.** Below 600 the
  //: document has its own bar at the foot (`#doc-phone-bar`, a `.thumb-bar`),
  //: and this one drew the same Bold, Italic, Heading and Link again over the
  //: text, ten 44px targets in a 499px pill that ran 117px past a 390px
  //: window with Ask and Rewrite off its edge (measured, docphonebar.js).
  //: What the foot already carries is read off the foot itself, so the two
  //: cannot drift; what is left (strike, highlight, code, quote, ask,
  //: rewrite) fits the window.
  const foot = editorSurfaceKind(textarea) === "document" ? $("doc-phone-bar") : null;
  if (!code && foot && getComputedStyle(foot).display !== "none") {
    const onFoot = new Set([...foot.querySelectorAll("[data-md]")].map((b) => b.dataset.md));
    //: The foot's Turn into holds Quote among its rows, so with it there the
    //: bar's Turn into and Quote are copies too: eight 44px buttons ran 403px
    //: in a 377px cap and wrapped to two rows, 102px over the text
    //: (L-ui-modernisation-303); six fit one row.
    const footTurn = foot.querySelector("#doc-phone-turn");
    if (footTurn && getComputedStyle(footTurn).display !== "none") {
      onFoot.add("quote");
      if (turn) turn.hidden = true;
    }
    for (const button of bar.querySelectorAll("[data-md]")) button.hidden ||= onFoot.has(button.dataset.md);
  }
  if (typeof wbSelectionBarFit === "function") wbSelectionBarFit(bar, textarea);
  bar.classList.remove("hidden");
  //: Anchored to the *start* of the selection, which is where the eye is when
  //: a selection is made left-to-right, and measured after the bar is visible
  //: so its size is real rather than zero.
  const { top, left, lineHeight } = editorCaretPoint(textarea);
  const size = bar.getBoundingClientRect();
  const margin = 8;
  //: The boundary is the editing pane, which is the surface's own rectangle.
  const boxTop = textarea.getBoundingClientRect().top;
  let y = top - size.height - 6;
  //: **Above the line, unless that means on top of the fixed toolbar.** Every
  //: editing surface in this app has its own formatting row immediately above
  //: the textarea, so a selection on the *first* line put this bar straight
  //: over it: measured, and it read as two toolbars stacked rather than as a
  //: bar belonging to the selection. Below the line in that case: it covers
  //: the next line of the note instead, which is text you can scroll to and
  //: not a control you might press by mistake.
  if (y < Math.max(margin, boxTop)) y = selectionBarState.below(textarea, top, lineHeight, size.height, margin);
  let x = Math.max(margin, Math.min(left, window.innerWidth - size.width - margin));
  //: **A board's text is placed against the selection itself** (INBOX 817,
  //: the owner: the bar "stays where it opened" when the map pans, and can
  //: sit across the topic). The caret line above is right for a page that
  //: scrolls, where a line is a line; on a board the box moves under the bar
  //: with every pan and zoom frame (`wbZoomFrameWork` calls `selectionBarSync`
  //: once a frame), and a multi-line selection's first line is not its edge.
  //: Above the selection with an 8px gap, below it when there is no room
  //: above, so the bar never lies on the text being formatted.
  const onBoard = textarea.id === "wb-topic-edit" || textarea.id === "wb-text-edit";
  const live = onBoard && textarea.el?.isContentEditable ? window.getSelection() : null;
  const range = live?.rangeCount ? live.getRangeAt(0).getBoundingClientRect() : null;
  if (range && (range.width || range.height)) ({ x, y } = selectionBarShow.besideRange(range, size, margin));
  bar.style.top = `${Math.round(y)}px`;
  bar.style.left = `${Math.round(x)}px`;
}

//: Above the selection with an 8px gap; below it when there is no room above or the bar would lie on another topic
//: (L-mindmap-53: siblings sit closer than the bar is tall), back above when below does not fit.
selectionBarShow.besideRange = (range, size, margin) => {
  const gap = 8;
  const above = range.top - size.height - gap;
  const x = Math.max(margin, Math.min(range.left, window.innerWidth - size.width - margin));
  const covers = (at) => [...document.querySelectorAll("#whiteboard-container .wb-object")].some((o) => {
    const r = o.getBoundingClientRect();
    const own = r.top <= range.top && r.bottom >= range.bottom && r.left <= range.left && r.right >= range.right;
    return !own && r.width && r.bottom > at && r.top < at + size.height && r.right > x && r.left < x + size.width;
  });
  const y = above < margin || covers(above) ? range.bottom + gap : above;
  return { x, y: y + size.height > window.innerHeight - margin ? Math.max(margin, above) : y };
};

//: One predicate, so the selection bar and the "/" menu cannot disagree about
//: what an editing surface is. They did: this used to be its own class check
//: while the "/" menu gated on `EDITOR_SURFACES` alone, which is how the live
//: view ended up with a selection bar and no slash menu.
function isEditorSurface(node) {
  return editorSurfaceKind(node) !== null;
}

function selectionBarSync() {
  //: While the AI row is open the bar is that row (L-ui-modernisation-283):
  //: its answer lands *selected* on purpose, and that must not swap the row
  //: with Keep and Undo for the formatting one. It re-anchors instead, so a
  //: scroll carries it with the text. `selectionchange` can fire before
  //: editor-inline-ai.js has run, hence the guard.
  if (typeof inlineAiState === "object" && inlineAiState.phase !== "idle") return inlineAiPosition();
  //: **A caret in a plain box asks nothing of the adapters.** `selectionchange`
  //: fires when a composer takes focus, and resolving the surface fetched the
  //: whole Library bundle there (`editorSurfaceFor`) just to find that nothing
  //: was selected: the same long task `editorWarmSurfaceModule` waits out.
  const raw = document.activeElement;
  if (typeof asSurface !== "function" && raw && raw.selectionStart !== undefined && raw.selectionStart === raw.selectionEnd) {
    return selectionBarHide();
  }
  const active = editorSurfaceFor(document.activeElement);
  if (!isEditorSurface(active)) {
    return selectionBarHide();
  }
  //: A caret is not a selection. Nothing appears until there is text to act
  //: on, which is what keeps this from being a bar that hovers over the note
  //: while you type.
  if (active.selectionStart === active.selectionEnd) return selectionBarHide();
  selectionBarShow(active);
}

//: **A bar or menu whose text has left the page closes with it** (the owner,
//: 2026-11-01, INBOX 1510(b): "I used these arrows to make another text box
//: from a note but then deleted the new one but now this floating popup
//: toolbar is not going away"). Removing a focused editor with text selected
//: fires no `selectionchange` in Chromium, so `selectionBarSync` never ran
//: and the bar kept its last place over an empty board. A surface whose
//: element is detached can format nothing; a caller that removes editors
//: (the board, after every render) asks here.
function editorSurfaceGone(surface) {
  return Boolean(surface?.el) && !surface.el.isConnected;
}

function editorCloseOrphans() {
  if (editorSurfaceGone(selectionBarState.textarea)) selectionBarHide();
  if (editorMenuState.open && editorSurfaceGone(editorMenuState.textarea)) editorCloseMenu();
  if (typeof selectionPopupField !== "undefined" && selectionPopupField?.el && !selectionPopupField.el.isConnected) {
    selectionPopupField = null;
    hideSelectionPopup();
  }
}

//: `selectionchange` is the one event that fires for *every* way a selection
//: can change, drag, shift+arrow, double-click, select-all, undo, where
//: mouseup/keyup each miss several. It fires on `document`, not the element.
document.addEventListener("selectionchange", selectionBarSync);
//: The bar is positioned in viewport coordinates against a caret that moves
//: when anything scrolls, so it re-anchors rather than drifting away from the
//: text it belongs to. Capture, because the scroller is usually a descendant.
document.addEventListener("scroll", () => selectionBarState.textarea && selectionBarSync(), true);
onViewportResize({ write: () => selectionBarState.textarea && selectionBarSync() });
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && selectionBarState.textarea) selectionBarHide();
});

//: Where the selection sits, in a form the model can be told about and the
//: app can re-check later. `line`/`column` are 1-based because that is what
//: every editor in the world shows the user, and the number is going into a
//: chip they read.
function selectionContextFrom(textarea) {
  //: **One set of coordinates.** This used to translate a live-view
  //: paragraph's own offsets into the document's, because Live gave every
  //: paragraph its own box and left alone this would have told the model
  //: "line 2" for the last paragraph of a long document. DOCUMENTS_PLAN
  //: Phase 2 made Live and Source one editor, so a selection is already in
  //: the document's coordinates wherever it was made.
  return selectionOffsets(textarea, textarea.selectionStart, textarea.selectionEnd);
}

function selectionOffsets(textarea, start, end) {
  //: How much text either side of the selection travels with it. Enough that a
  //: pronoun in the selection ("why does *it* do that?") has an antecedent, and
  //: small enough that a selection made in a 40,000-character document does not
  //: quietly become the whole document, the harness budgets tool *results*
  //: (§R5 item 4) but the question itself is not a tool result, so nothing else
  //: would bound this.
  const SELECTION_CONTEXT_MARGIN = 240;
  const value = textarea.value;
  const text = value.slice(start, end);
  const upToCaret = value.slice(0, end);
  const line = upToCaret.split("\n").length;
  const column = end - (upToCaret.lastIndexOf("\n") + 1) + 1;
  return {
    surfaceId: textarea.id,
    kind: editorSurfaceKind(textarea) || "note",
    start,
    end,
    text,
    line,
    column,
    before: value.slice(Math.max(0, start - SELECTION_CONTEXT_MARGIN), start),
    after: value.slice(end, end + SELECTION_CONTEXT_MARGIN),
  };
}

//: The label on the chip, and the only place that knows which surface belongs
//: to which thing. `entry-content` deliberately has no id: it is a note being
//: written that does not exist yet, and a selection from it is still worth
//: asking about: the text is what matters, not a row in the database.
function selectionContextSource(surfaceId) {
  if (surfaceId === "doc-content") {
    const doc = typeof currentDoc !== "undefined" ? currentDoc : null;
    return { title: doc?.title || "this document", entityKind: "document", entityId: doc?.id ?? null };
  }
  if (surfaceId === "entry-edit-content") {
    //: The note slice replaced the `editingId` global (store.js); the old guard was always false.
    const editing = appState.get("note");
    const entry = typeof allEntries !== "undefined" ? allEntries.find((e) => e.id === editing) : null;
    return {
      title: entry ? noteLabel(entry, 40) : "this note",
      entityKind: "note",
      entityId: entry?.id ?? null,
    };
  }
  return { title: "the note you're writing", entityKind: "note", entityId: null };
}

async function askAboutSelection(textarea) {
  //: The *resolved* surface, not the textarea that was focused: a live-view
  //: block reports itself as `doc-content` (see `selectionContextFrom`), and
  //: looking the label up by the block's own id would call a document "the
  //: note you're writing".
  const where = selectionContextFrom(textarea);
  const context = { ...where, ...selectionContextSource(where.surfaceId) };
  if (!context.text.trim()) return;
  if (!(await ensureModule("selectionPopup"))) return;
  const note = context.entityKind === "note" ? context.entityId : null;
  if (!(await mayAskAbout([note, mayAskAbout.box(context.surfaceId)]))) return;
  attachSelectionContext(context);
}

// ---------------------------------------------------------------------------
// Create-on-miss: a link to something that does not exist yet
// ---------------------------------------------------------------------------

// confirmDialog's three-way sibling. Built here rather than generalising
// confirmDialog because that function's contract is a boolean, and widening it
// to return a string would mean auditing all of its call sites for a truthy
// check that now passes on "cancel".
//
// The DOM shape, the captured Escape handler, the backdrop click and the
// "focus the safe option, not the committing one" rule are all copied from
// confirmDialog deliberately: a second dialog that behaves differently from
// the app's own is worse than no dialog.
function editorChoiceDialog(message, choices) {
  return new Promise((resolve) => {
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay confirm-overlay";
    overlay.setAttribute("role", "dialog");
    // aria-modal, because this one genuinely is: the page behind it is inert
    // until it is answered. (The focus trap keys off exactly this attribute, 
    // see HANDOVER.md on the 13 anchored popovers that must NOT carry it.)
    overlay.setAttribute("aria-modal", "true");

    const card = document.createElement("div");
    card.className = "card modal-card confirm-card";
    const text = document.createElement("p");
    text.className = "confirm-text";
    for (const part of String(message).split(/\n{2,}/)) {
      const line = document.createElement("span");
      line.textContent = part;
      text.append(line, document.createElement("br"));
    }
    const row = document.createElement("div");
    row.className = "row confirm-actions";

    const { close, open } = dialogLife(overlay, resolve, { leave: null });

    const cancel = smallButton("Cancel", "Leave the link unresolved", () => close(null));
    row.appendChild(cancel);
    //: **At most one filled button** (L-ui-modernisation-316: five equal primaries ran off the card's edge and took the
    //: Cancel with them): the first choice is the suggested one, the rest are ghost, and `.confirm-actions` wraps. A
    //: choice among many is a menu (`kebabMenu` with `radio` rows), not this dialog.
    choices.forEach((choice, at) => {
      row.appendChild(smallButton(choice.label, choice.title || choice.label, () => close(choice.value), at > 0));
    });
    card.append(text, row);
    overlay.appendChild(card);
    open();
    // Cancel takes focus: a stray Enter must not be the thing that creates a
    // note, the same reasoning confirmDialog uses for its destructive button.
    cancel.focus();
  });
}

// Code fence steps, out of editor.js (L-world-class-914 size cap); loaded right after it.
//: Write the rest of a code block after "```lang" and put the caret on its
//: first line.
function editorFinishFence(textarea, fence) {
  const word = String(fence || "").replace(/[^\w#+.-]/g, "");
  //: One Ctrl+Z takes back the block and its language (L-documents-233): the block the / menu wrote is
  //: undone and written again with its language, so the pick is no step of its own.
  if (editorFinishFence.takeBack(textarea)) {
    editorBlock(textarea, `\`\`\`${word}\n`, "", "\n```", { caretInside: true });
    return;
  }
  const token = editorTokenAt(textarea, "```");
  if (!token) return;
  const at = token.start + 3;
  //: The / menu's Code block writes both fences at once, so no undo step leaves one open
  //: (L-documents-197); a fence typed by hand is closed here.
  const closed = String(textarea.value || "").startsWith("\n\n```", textarea.selectionEnd);
  editorSplice(textarea, at, textarea.selectionStart, closed ? word : `${word}\n\n\`\`\``, {
    from: word.length + 1,
    to: word.length + 1,
  });
}

//: Take back the block the / menu wrote (and any filter typed after its fence) when the document still has it
//: in its history; true once the text is what it was before the block. Otherwise whatever was undone is redone.
editorFinishFence.takeBack = (textarea) => {
  const start = textarea.codeBlockStart;
  textarea.codeBlockStart = null;
  const CM = window.CM6;
  if (!start || !textarea.view || !CM) return false;
  let undone = 0;
  while (undone < 12 && textarea.value !== start.text && CM.commands.undo(textarea.view)) undone += 1;
  if (textarea.value === start.text) {
    textarea.setSelectionRange(start.from, start.to);
    return true;
  }
  for (; undone > 0; undone -= 1) CM.commands.redo(textarea.view);
  return false;
};

//: The index of the first row of each group, in order.
function editorGroupStarts() {
  const starts = [];
  let last = null;
  editorMenuState.items.forEach((item, i) => {
    if (i === 0 || item.group !== last) starts.push(i);
    last = item.group;
  });
  return starts;
}

function editorNextGroupStart(step) {
  const starts = editorGroupStarts();
  const at = editorMenuState.index;
  let current = 0;
  starts.forEach((start, i) => {
    if (start <= at) current = i;
  });
  return starts[(current + step + starts.length) % starts.length];
}
