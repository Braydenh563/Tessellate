// documents-surface.js: the editing surface behind one adapter (textarea or CodeMirror), opening a document, the list, and remembering where you were.
// Moved out of documents.js whole (L-documents-117) and wrapped: only what other files call goes on `window`.
(() => {
  //: element -> view. Weak, because the edit form's textarea is thrown away and rebuilt on every edit and a strong map would hold every one of them.
  const noteSurfaceViews = new WeakMap();
  //: `.live`: the views still alive, which a WeakMap cannot list. CodeMirror hangs
  //: `resize`, `scroll` and `selectionchange` listeners on `window` and `document`
  //: until `destroy()`, so a view whose box was thrown away stays reachable from
  //: there with its whole editor: 362 nodes and 104 listeners per note opened
  //: (L-world-class-24). A property, not a new global (the scope ratchet's cap).
  noteSurfaceViews.live = new Set();

  //: The surface for a note editor, given its textarea or any node inside its
  //: view. Null for anything that has not mounted, which is what keeps
  //: `asSurface` falling back to the textarea adapter.
  function noteSurfaceFor(box) {
    if (!box) return null;
    if (box instanceof HTMLTextAreaElement) {
      const view = noteSurfaceViews.get(box);
      return view ? cmSurface(view, noteSurfaceMeta(box)) : null;
    }
    if (box instanceof Node && box.nodeType === 1 && box.closest) {
      const wrap = box.closest(".note-surface");
      if (wrap && wrap.noteSurfaceHost) return noteSurfaceFor(wrap.noteSurfaceHost);
    }
    return null;
  }

  //: Built once per host and kept on the element, so `cmSurface`'s own cache (keyed by the view) never sees two different identities for one view.
  function noteSurfaceMeta(host) {
    if (!host.noteSurfaceMeta) {
      host.noteSurfaceMeta = { id: host.id, changeHandlers: [] };
    }
    return host.noteSurfaceMeta;
  }

  // The two modes that put #doc-preview on screen. Kept as one predicate because
  // every "is the rendered pane showing?" decision below has to agree with every
  // other one: the split/rendered pair is exactly the shape that goes wrong when
  // each site spells the check out for itself.
  function docPreviewShowing(mode = docView) {
    return mode === "split" || mode === "rendered";
  }

  //: The one surface each instrument acts on: whichever box the caret is in.
  //: There is one editor now, in every view, so this is almost always the
  //: document's own surface; the check survives because the fallback textarea
  //: is still a real box when the engine is unavailable.
  function docActiveBox() {
    const active = document.activeElement;
    if (active instanceof HTMLTextAreaElement && active.id === "doc-content") {
      return textareaSurface(active);
    }
    //: CodeMirror's editable is a `div`, not a textarea, so the check above
    //: cannot see it. `asSurface` maps any node inside the view onto the
    //: document's surface, which is what makes the caret-following instruments
    //: (the status bar, the completion popup, the findings menu) keep working
    //: once the engine is under them.
    return asSurface(active) || docSurface();
  }

  //: **Where the caret is, in pixels.** The standard mirror technique: a hidden
  //: div that copies every property that affects text layout, holds the text up
  //: to the caret, and reports where a marker span lands. There is no API for
  //: this: `selectionStart` is an index, and a popup has to go somewhere on
  //: screen.
  //:
  //: The property list is the part that has to be right: miss `font-family` or
  //: `padding` and the popup drifts further from the caret the further down the
  //: document you are, which reads as a positioning bug rather than a missing
  //: line of CSS.
  const DOC_MIRROR_PROPS = [
    "boxSizing", "width", "borderLeftWidth", "borderRightWidth", "borderTopWidth",
    "paddingTop", "paddingRight", "paddingBottom", "paddingLeft",
    "fontFamily", "fontSize", "fontWeight", "fontStyle", "letterSpacing",
    "lineHeight", "textTransform", "textIndent", "whiteSpace", "wordSpacing",
    "tabSize",
  ];

  let docMirror = null;

  //: The mirror itself, over a real textarea and an offset in its value. Split
  //: out of `docCaretPoint` because it is the *textarea's* answer to the
  //: question: CodeMirror has `coordsAtPos` and needs none of this, so the
  //: adapter routes each surface to whichever one is right for it.
  function docMirrorPoint(el, pos) {
    if (!docMirror) {
      docMirror = document.createElement("div");
      docMirror.className = "doc-caret-mirror";
      document.body.appendChild(docMirror);
    }
    const style = getComputedStyle(el);
    for (const prop of DOC_MIRROR_PROPS) docMirror.style[prop] = style[prop];
    //: `pre-wrap`, always: a textarea wraps and preserves whitespace, and a
    //: mirror that collapsed spaces would put the caret a word early on every
    //: line that has two of them.
    docMirror.style.whiteSpace = "pre-wrap";
    docMirror.style.overflowWrap = "break-word";
    docMirror.textContent = el.value.slice(0, pos);
    const marker = document.createElement("span");
    //: A zero-width space rather than nothing: an empty span has no box, so it reports the wrong position at the end of a line.
    marker.textContent = "​";
    docMirror.appendChild(marker);
    const boxRect = el.getBoundingClientRect();
    const markRect = marker.getBoundingClientRect();
    const mirrorRect = docMirror.getBoundingClientRect();
    const lineHeight = Number.parseFloat(style.lineHeight) || 18;
    const top = boxRect.top + (markRect.top - mirrorRect.top) - el.scrollTop;
    return {
      left: boxRect.left + (markRect.left - mirrorRect.left) - el.scrollLeft,
      top,
      bottom: top + lineHeight,
      lineHeight,
    };
  }

  //: State that moved here from documents.js (L-documents-118).
  let docs = [];
  let currentDoc = null;   // {id, title, content, ...}
  //: Whether a document is open (the Library tab press asks, to bring it back; L-documents-184).
  const docIsOpen = () => Boolean(currentDoc);
  let docDirty = false;
  //: Which `openDocument` call is the newest (see there).
  let docOpenSeq = 0;
  let docView = "source";
  //: The editing mode the Edit button returns to after Read (DOCUMENTS_PLAN Phase 1 item 2): Live, Source or Split, whichever was last in use.
  let lastEditView = "live";
  //: The empty-document prompt, kept here because the two engines spell it
  //: differently: a textarea has a `placeholder` attribute, CodeMirror has a
  //: placeholder extension that is built from this when the view is created.
  let docPlaceholderText = "";
  //: While the edit-conflict prompt is up, autosave waits for its answer
  //: rather than asking again every 1.2s of typing behind it.
  //: **An autosave's conflict waits in the status line, not in a dialog** (audit
  //: 1028 D9). A silent save hit the modal in the middle of a sentence, which
  //: took the focus and sent the next keystrokes to it. Now the save stops, the
  //: status says the document changed in another window and offers "Resolve",
  //: and the dialog opens when asked for (or on an explicit save). `{ id,
  //: current }`: the other window's version, for the document it is about.
  let docConflictPending = null;
  // DOC-SURFACE-BEGIN
  // =============================================================================
  // The editing surface, behind one adapter (DOCUMENTS_PLAN Phase 2 step 2)
  // =============================================================================
  //
  // For most of this file's life the document *was* a `<textarea>`: forty-odd
  // places spelled an edit as `$("doc-content").value.slice(...)` and a caret as
  // `.selectionStart`, and that was fine while there was exactly one kind of
  // box. Phase 2 puts CodeMirror 6 under the same editor, and a CodeMirror view
  // has neither of those properties. The failure mode of getting this wrong is
  // the quietest one this codebase has: the textarea stays in the DOM as the
  // fallback, so every stale read *works*, it just answers with the text as it
  // was before the real editor took over. Autosave then writes the old document
  // back over the new one and nothing logs a thing.
  //
  // So: one adapter, and `tests/test_doc_surface.py` fails the build if a call
  // site goes round it. `docSurface()` answers for whatever the document is
  // being edited in right now; `textareaSurface(el)` wears the same interface
  // over any other box (the note composer, the note edit form, a live-view
  // paragraph), which is what lets the formatting toolbar, the "/" menu and the
  // completion popup keep one implementation across all of them.
  //
  // **The interface is the plan's, plus the textarea's own names as aliases,
  // and the aliases are deliberate.** `text` / `selection()` / `setSelection` /
  // `replaceRange` / `onChange` / `coordsAt` / `focus` / `scrollTop` / `lineAt`
  // are what the plan specifies and what new code should use. But the shared
  // helpers in this file and in editor.js are written in `value` and
  // `selectionStart`, they are correct, they are covered, and rewriting every
  // line of them in the same commit that changes what is underneath is exactly
  // how a refactor this size loses a case. The aliases mean those helpers
  // become surface-agnostic by *receiving a surface instead of an element*,
  // with no edit to their bodies: one small reviewable change each rather than
  // forty rewritten expressions.

  //: The fallback textarea itself. Named rather than looked up at each site
  //: because a few things genuinely are about the *element*: its placeholder,
  //: its disabled flag, the `doc-content-code` class and its line-number
  //: column. Everything about the document's *text* goes through the surface
  //: instead.
  function docBoxEl() {
    return $("doc-content");
  }

  function docSetPlaceholder(text) {
    if (text === docPlaceholderText) return;
    docPlaceholderText = text;
    const el = docBoxEl();
    if (el) el.placeholder = text;
    //: CodeMirror builds its placeholder once; the compartment is how a later text (a code file's, a New caret's type) reaches the view.
    const CM = window.CM6;
    if (docCmView && CM && docCmParts.placeholder) {
      docCmView.dispatch({ effects: docCmParts.placeholder.reconfigure(docCmPlaceholder(CM, text)) });
    }
  }

  //: What an empty page says, by the file type it holds (typepick-1031: an empty .py file said "Markdown works here"). A blank page asks `docBlankPlaceholder`.
  function docPlaceholderFor(type) {
    if (!currentDoc) return docBlankPlaceholder();
    if (type.previewable) return "Start writing.\n\nType / for headings, lists and tables. Markdown works too.";
    return `An empty .${type.ext} file. Start typing, or paste ${type.label} here.`;
  }

  //: Surfaces are cached per element so `onChange` cannot stack a second listener and so identity comparisons keep working across calls.
  const docSurfaceCache = new WeakMap();

  //: A textarea, wearing the surface interface.
  function textareaSurface(el) {
    if (!el) return null;
    const cached = docSurfaceCache.get(el);
    if (cached) return cached;
    const surface = {
      el,
      kind: "textarea",
      id: el.id,
      isDocument: el.id === "doc-content",
      scrollEl: el,
      get text() { return el.value; },
      set text(next) { el.value = next; },
      //: The textarea's own names, see the section comment.
      get value() { return el.value; },
      set value(next) { el.value = next; },
      get selectionStart() { return el.selectionStart; },
      set selectionStart(at) { el.selectionStart = at; },
      get selectionEnd() { return el.selectionEnd; },
      set selectionEnd(at) { el.selectionEnd = at; },
      get classList() { return el.classList; },
      get dataset() { return el.dataset; },
      get scrollTop() { return el.scrollTop; },
      set scrollTop(at) { el.scrollTop = at; },
      get scrollHeight() { return el.scrollHeight; },
      get clientHeight() { return el.clientHeight; },
      selection() { return { from: el.selectionStart, to: el.selectionEnd }; },
      setSelection(from, to = from) { el.setSelectionRange(from, to); },
      setSelectionRange(from, to) { el.setSelectionRange(from, to); },
      setRangeText(text, from, to, mode) { el.setRangeText(text, from, to, mode); },
      //: Through the browser's own edit pipeline where it can be, so the native history survives: see `docReplaceRange`'s own comment.
      replaceRange(from, to, text) { docReplaceRange(surface, from, to, text); },
      onChange(fn) { el.addEventListener("input", fn); },
      coordsAt(pos) { return docMirrorPoint(el, pos); },
      lineAt(pos) {
        const text = el.value;
        const at = Math.max(0, Math.min(pos, text.length));
        const from = text.lastIndexOf("\n", at - 1) + 1;
        const found = text.indexOf("\n", at);
        const to = found === -1 ? text.length : found;
        return {
          number: text.slice(0, from).split("\n").length,
          from,
          to,
          text: text.slice(from, to),
        };
      },
      focus() { el.focus(); },
      blur() { el.blur(); },
      getBoundingClientRect() { return el.getBoundingClientRect(); },
      //: A programmatic write fires no `input`, and half this editor hangs off
      //: one. The name is the DOM's so the shared helpers need no edit.
      dispatchEvent(event) { return el.dispatchEvent(event); },
    };
    docSurfaceCache.set(el, surface);
    return surface;
  }

  //: The same interface over a CodeMirror view. Every write is a transaction,
  //: which is what gives the editor one undo history for the whole document
  //: instead of one per box: the thing PLAN D3's hand-rolled stack existed to
  //: work around.
  //: `meta` is what a *note* surface needs and the document does not: its own
  //: id (`EDITOR_SURFACES` keys the "/" menu's context off it, and half the app
  //: asks a surface what it is), and its own change handlers, because
  //: `docSurfaceChangeHandlers` is the document's autosave pipeline and a note
  //: box must not reach it. Absent, this is the document's own surface exactly
  //: as it was (DOCUMENTS_PLAN Phase 8).
  function cmSurface(view, meta = null) {
    const cached = docSurfaceCache.get(view);
    if (cached) return cached;
    const setRange = (from, to, insert, select) => {
      const length = view.state.doc.length;
      const start = Math.max(0, Math.min(from, length));
      const end = Math.max(start, Math.min(to, length));
      view.dispatch({
        changes: { from: start, to: end, insert },
        selection: select || undefined,
        scrollIntoView: true,
        annotations: docCmIsolate(),
      });
    };
    const surface = {
      get el() { return view.contentDOM; },
      kind: "codemirror",
      id: meta ? meta.id : "doc-content",
      isDocument: meta ? false : true,
      view,
      get scrollEl() { return view.scrollDOM; },
      get text() { return docStr(view.state.doc); },
      //: **The smallest change that gets there, not "the document is now this
      //: string".** Several callers still hand over a whole rebuilt document
      //: (the live view rewrites it on every keystroke, the AI panel replaces a
      //: passage by slicing). Dispatching that verbatim would make one history
      //: entry per keystroke that replaces the entire file, which costs
      //: proportional to the document on every character *and* makes Ctrl+Z
      //: undo the whole thing. The same prefix/suffix diff the D3 stack used.
      set text(next) {
        const current = docStr(view.state.doc);
        if (next === current) return;
        const [from, to, insert] = docUndoDiffRange(current, next);
        view.dispatch({ changes: { from, to, insert }, annotations: docCmIsolate() });
      },
      get value() { return this.text; },
      set value(next) { this.text = next; },
      get selectionStart() { return view.state.selection.main.from; },
      //: A textarea's rule: moving one end past the other drags it along.
      //: Without it start=12 then end=21 built 12..10, stored as 10..12, and
      //: Ctrl+B on nothing left `**bold text` selected (dogfood item 2).
      set selectionStart(at) { this.setSelection(at, Math.max(at, this.selectionEnd)); },
      get selectionEnd() { return view.state.selection.main.to; },
      set selectionEnd(at) { this.setSelection(Math.min(at, this.selectionStart), at); },
      get classList() { return view.dom.classList; },
      get dataset() { return view.dom.dataset; },
      get scrollTop() { return view.scrollDOM.scrollTop; },
      set scrollTop(at) { view.scrollDOM.scrollTop = at; },
      get scrollHeight() { return view.scrollDOM.scrollHeight; },
      get clientHeight() { return view.scrollDOM.clientHeight; },
      selection() {
        const range = view.state.selection.main;
        return { from: range.from, to: range.to };
      },
      setSelection(from, to = from) {
        const max = view.state.doc.length;
        const anchor = Math.max(0, Math.min(from, max));
        const head = Math.max(0, Math.min(to, max));
        view.dispatch({ selection: { anchor, head }, scrollIntoView: true });
      },
      setSelectionRange(from, to) { this.setSelection(from, to); },
      setRangeText(text, from, to, mode) {
        const at = from + text.length;
        const select =
          mode === "select"
            ? { anchor: from, head: at }
            : mode === "preserve"
              ? null
              : { anchor: at, head: at };
        setRange(from, to, text, select);
      },
      replaceRange(from, to, text) { setRange(from, to, text, null); },
      onChange(fn) { (meta ? meta.changeHandlers : docSurfaceChangeHandlers).push(fn); },
      coordsAt(pos) {
        const at = view.coordsAtPos(Math.max(0, Math.min(pos, view.state.doc.length)));
        if (!at) {
          //: `offscreen`, because the corner below is not where the position
          //: is: the engine has not laid that line out. A popup placed from it
          //: opens at the top of the editor (INBOX 421 c), so the popups ask
          //: for the caret to be brought into view instead.
          const box = view.dom.getBoundingClientRect();
          return { left: box.left, top: box.top, bottom: box.top + 18, lineHeight: 18, offscreen: true };
        }
        return { left: at.left, top: at.top, bottom: at.bottom, lineHeight: at.bottom - at.top };
      },
      //: Bring a position into the lines the engine has laid out, so
      //: `coordsAt` can answer for it (the "/" menu's use, `editorPositionMenu`).
      scrollIntoView(pos) {
        const CMx = window.CM6;
        if (!CMx) return;
        view.dispatch({
          effects: CMx.view.EditorView.scrollIntoView(Math.max(0, Math.min(pos, view.state.doc.length)), { y: "nearest" }),
        });
      },
      lineAt(pos) {
        const line = view.state.doc.lineAt(Math.max(0, Math.min(pos, view.state.doc.length)));
        return { number: line.number, from: line.from, to: line.to, text: line.text };
      },
      focus() { view.focus(); },
      blur() { view.contentDOM.blur(); },
      getBoundingClientRect() { return view.dom.getBoundingClientRect(); },
      //: **Nothing to dispatch, and that is not a stub.** Callers written for a
      //: textarea end a scripted write with an `input` event, because writing
      //: `.value` raises none and half this editor hangs off one. Every write
      //: through this adapter is a *transaction*, and the view's update
      //: listener has already run the same pipeline by the time this is
      //: reached: raising a synthetic event on a contenteditable would run it a
      //: second time and reset the autosave timer twice per edit. Returns true
      //: because that is what `dispatchEvent` means: nothing cancelled it.
      dispatchEvent() {
        return true;
      },
    };
    docSurfaceCache.set(view, surface);
    return surface;
  }

  //: Registered through `onChange` on a CodeMirror surface, and run by the
  //: view's own update listener. A textarea surface registers the same
  //: callbacks as real `input` listeners on the element, so the two engines
  //: reach one pipeline by the same call.
  const docSurfaceChangeHandlers = [];

  function docSurfaceChanged() {
    for (const fn of docSurfaceChangeHandlers) fn();
  }

  //: **The document's editing surface, whatever it currently is.** Null only
  //: before the markup exists, which is what keeps the `?.` at the call sites
  //: honest rather than decorative.
  function docSurface() {
    if (docCmView) return cmSurface(docCmView);
    return textareaSurface(docBoxEl());
  }

  //: **A document's text, read once per version** (audit 1028 D19). CodeMirror's
  //: `Text.toString()` joins every line, so it costs the length of the document,
  //: and one typed character used to ask for it 24 times (the facts pass, the
  //: prose pass, the findings plugin, the autosave). A `Text` is immutable, so
  //: the string is keyed by the object: every state has its own, the old ones are
  //: collected with their states, and a second read is one map lookup.
  const docStrCache = new WeakMap();
  function docStr(doc) {
    let text = docStrCache.get(doc);
    if (text === undefined) {
      text = doc.toString();
      docStrCache.set(doc, text);
    }
    return text;
  }
  //: **Whether a text holds no match for a one-line pattern, carried across an edit** (L-documents-26):
  //: the columns, fence, mermaid and suggestion decorations each scanned the whole 130,000-character
  //: text on every key to learn it held none of their markers. A match can only appear on a line the
  //: edit touched, so a text known to lack one, edited, is asked about those lines alone. `change` is
  //: the transaction or view update that made `state` (`startState`, `changes`, `docChanged`).
  const docLacksCache = new WeakMap();
  docStr.lacks = (state, pattern, change) => {
    const doc = state.doc;
    let known = docLacksCache.get(doc);
    if (!known) docLacksCache.set(doc, (known = new Map()));
    if (known.has(pattern.source)) return known.get(pattern.source);
    let lacks = true;
    if (change?.docChanged && docLacksCache.get(change.startState.doc)?.get(pattern.source) === true) {
      change.changes.iterChangedRanges((fromA, toA, fromB, toB) => {
        if (lacks) lacks = !pattern.test(doc.sliceString(doc.lineAt(fromB).from, doc.lineAt(toB).to));
      });
    } else lacks = !pattern.test(docStr(doc));
    known.set(pattern.source, lacks);
    return lacks;
  };

  //: The document's text: the single most-read thing in this file.
  function docText() {
    return docSurface()?.text ?? "";
  }

  //: A surface by box id, which is how the formatting toolbar and the "/" menu
  //: address whichever editor they were mounted on. `doc-content` resolves to
  //: the live surface rather than to the fallback element, so a toolbar press
  //: reaches CodeMirror once it is mounted.
  function docSurfaceById(id) {
    if (id === "doc-content") return docSurface();
    //: A board box being typed in has no element id (whiteboard.js, K24). Its answer is read, so no stand-in: without the boards bundle no board box exists to type in.
    const board = typeof wbEditorSurfaceById === "function" ? wbEditorSurfaceById(id) : null;
    if (board) return board;
    //: A note box that has mounted the engine (Phase 8) answers as its view for
    //: the same reason: the toolbar above it must write where the words are.
    const box = $(id);
    const mounted = typeof noteSurfaceFor === "function" ? noteSurfaceFor(box) : null;
    return mounted || textareaSurface(box);
  }

  //: Did this event come from inside the CodeMirror view? Asked in a handful of
  //: delegated listeners that must not double up with the view's own update
  //: listener.
  function docEventFromCm(target) {
    return Boolean(docCmView && target instanceof Node && docCmView.dom.contains(target));
  }

  //: **One document-level listener per event type for what only the editor
  //: needs** (audit 1028 D21). `input`, `selectionchange`, `mouseover` and the
  //: rest were registered once each, for the life of the app, and ran on every
  //: other tab: measured with the Documents bundle loaded and Notes on screen,
  //: a pointer move cost 9.9 us against 3.6 us without it, a key 83 us against
  //: 64 and a caret move 82 us against 40, each handler doing its own lookups
  //: before finding the target was not an editor. Handlers that start from the
  //: editor's own surface (`docToolsBoxFor`, `docEventFromCm`, a mark in the
  //: view) register here instead: one listener per type and phase, which does
  //: nothing while the Documents tab is hidden and otherwise runs them in the
  //: order they were added. The table is a property of the function, as
  //: `watchDocToolbarWidth` keeps its observer: the shared scope is capped.
  function docListen(type, handler, capture = false) {
    docListen.table ||= new Map();
    const key = `${type}:${capture}`;
    let handlers = docListen.table.get(key);
    if (!handlers) {
      docListen.table.set(key, (handlers = []));
      document.addEventListener(
        type,
        (event) => {
          if ($("tab-documents")?.classList.contains("hidden")) return;
          //: Each as its own listener would have been: one that throws is reported, and the rest still run.
          for (const run of handlers) {
            try {
              run(event);
            } catch (error) {
              (window.reportError || console.error)(error);
            }
          }
        },
        capture
      );
    }
    handlers.push(handler);
  }

  //: An element, a surface, or nothing, as a surface. Call sites handed an
  //: `event.target` need this; ones that already hold a surface pass through.
  function asSurface(box) {
    if (!box || box.kind === "textarea" || box.kind === "codemirror") return box || null;
    //: documents.js declares the view after this file runs (L-documents-120).
    const view = typeof docCmView !== "undefined" ? docCmView : null;
    if (view && box instanceof Node && view.dom.contains(box)) return docSurface();
    const half = window.docIdeToggleSplit?.sweep.split; if (half && box instanceof Node && half.dom.contains(box)) return cmSurface(half); //: the split's second half
    //: A note editor that has mounted the engine (Phase 8): the textarea is
    //: still the form's value carrier and still the thing every caller holds,
    //: so it has to resolve to the view that is editing for it. Both
    //: directions, because a click lands in the view's own DOM and a handler
    //: holds the textarea.
    const mounted = typeof noteSurfaceFor === "function" ? noteSurfaceFor(box) : null;
    if (mounted) return mounted;
    return box instanceof HTMLTextAreaElement ? textareaSurface(box) : null;
  }
  // DOC-SURFACE-END

  function setDocView(mode, { persist = true } = {}) {
    const left = renderDocCrumbs.read.moved(); //: where Read was scrolled to
    const type = docFileType();
    if (type.ext === "mmd" && (mode === "canvas" || mode === "blocks")) [docViewState.layout, mode] = [mode, "rendered"];
    // A code file has no rendered form, so it can only be one of the two views
    // that do not need one. Asked for any other, that is the honest answer
    // rather than an empty pane.
    if (!docViewState.allows(type, mode)) mode = type.ext === "mmd" ? "split" : "source";
    docView = DOC_VIEWS.includes(mode) ? mode : "source";
    //: Source in a code file is the file's only editing view, not a choice; a diagram's view is
    //: never stored, so the markdown documents after it open in the view the person chose.
    docViewState.held = !type.previewable && (docView === "source" || type.ext === "mmd");
    if (persist) try {
      if (!docViewState.held) prefs.set(DOC_VIEW_KEY, docView);
      //: Plain stored on a code file, then Source chosen back: Source is held (not stored), so the
      //: old "plain" outlived the choice and every later file opened uncoloured (L-documents-12).
      else if (docView === "source" && prefs.get(DOC_VIEW_KEY, null) === "plain") prefs.remove(DOC_VIEW_KEY);
    } catch {
      // A private window with storage blocked is not a reason to refuse to
      // change view: the choice just does not survive the reload.
    }

    // Where the editor was scrolled to, as a fraction, taken *before* anything is
    // hidden. syncDocScroll can't do this for the "rendered" hand-off: a hidden
    // textarea reports scrollHeight === clientHeight === 0, so its own zero-range
    // guard makes it a no-op and you land back at the top of a long document.
    const editor = docSurface();
    //: Off the Documents tab the editor is hidden and reads 0: skipped, it forced a layout at load (27ms).
    //: Only Read uses it (below; the other views follow with `syncDocScroll`): read for
    //: every view it forced layout in the click that opens a document (INBOX 1530 c, 5 to 49 ms).
    const editorRange = editor && docView === "rendered" && prefs.get("activeTab", null) === "documents" ? editor.scrollHeight - editor.clientHeight : 0;
    const editorRatio = editorRange > 0 ? editor.scrollTop / editorRange : null;

    // The editor is on screen in every mode but Read; the preview is shown in
    // the two that include it. Only "split" gets the side-by-side class: in
    // "rendered" the preview is the sole child of a column flexbox and fills it
    // without any help.
    //
    //: **Live and Source are the same element now** (DOCUMENTS_PLAN Phase 2
    //: decision 3). The difference between them is one compartment: the
    //: markdown decorations are on in Live and off in Source. That is why this
    //: no longer hides the editor for Live, and why there is no second pane to
    //: keep in step with the first.
    $("doc-source-wrap").classList.toggle("hidden", docView === "rendered");
    //: Read by 09-editor.css: asked for directly, "the plain text view should
    //: be more like a vs code editor with a plain black or white background",
    //: which every other view (Live's decorations, Source's syntax colours)
    //: should not carry.
    $("doc-source-wrap").dataset.docView = docView;
    $("doc-preview").classList.toggle("hidden", !docPreviewShowing());
    $("doc-panes").classList.toggle("split", docView === "split");
    $("doc-panes").classList.toggle("reading", docView === "rendered");
    //: Nothing to format while reading (dogfood item 17); a code file never has the strip.
    $("doc-toolbar")?.classList.toggle("hidden", docView === "rendered" || !type.previewable);

    if (docView !== "rendered" && !docViewState.held) lastEditView = docView;
    for (const button of document.querySelectorAll("#doc-view-seg [data-doc-view], #doc-diagram-seg [data-doc-view], #doc-view-menu [data-doc-view]")) {
      // Edit is on for every mode that is not Read; the menu items behind
      // it mark the one editing mode in use.
      const mode = button.dataset.docView;
      const on = button.dataset.docViewGroup === "edit" ? docView !== "rendered" : mode === "canvas" || mode === "blocks" ? docView === "rendered" && docViewState.layout === mode : mode === docView;
      button.classList.toggle("active", on);
      button.setAttribute("aria-pressed", String(on));
      //: A diagram's Canvas, Blocks and Source are one tab stop (the chosen one), the arrows move between them.
      if (button.closest("#doc-diagram-seg")) button.tabIndex = on ? 0 : -1;
    }
    docViewState.markRows(docView);
    //: A view with none of the three on (Split) still leaves the seg reachable.
    const diagramSeg = $("doc-diagram-seg");
    if (diagramSeg?.firstElementChild && !diagramSeg.querySelector('[tabindex="0"]')) diagramSeg.firstElementChild.tabIndex = 0;

    if (docPreviewShowing()) {
      renderDocPreview();
      // Opening the preview on a document you have already scrolled into
      // should show the part you are looking at, not the top of the file.
      if (docView === "rendered") {
        const preview = $("doc-preview");
        const range = preview.scrollHeight - preview.clientHeight;
        if (editorRatio !== null && range > 0) preview.scrollTop = editorRatio * range;
      } else {
        syncDocScroll(editor);
      }
    }
    docSetLiveDecorations(docView === "live");
    //: The panel belongs to Live (Source shows the YAML itself, and Read renders
    //: it through the preview), so a view change is what puts it up or takes it
    //: down.
    renderDocProperties(true);
    //: Plain is the language compartment emptied, so entering *or leaving* it
    //: has to reconfigure that compartment. Routed through the same function the
    //: file-type change uses, so the two can never disagree about what a view is
    //: allowed to highlight.
    docCmSyncLanguage();
    //: And the gutter, for the same reason: Plain's default is "numbered"
    //: (docGutterWanted), so entering or leaving it changes what the engine
    //: should be showing. Without this the numbers only appeared on the next
    //: unrelated `applyDocGutter`, which reads as the setting not working.
    applyDocGutter();
    //: The engine caches the geometry it lays out with, and a view inside a
    //: `display: none` wrapper measures as zero. Asked for after the panes have
    //: been shown, for the same reason the gutter's metrics are.
    if (!$("doc-source-wrap").classList.contains("hidden")) docCmViewShown();
    //: After the panes have been shown and hidden, never before: the gutter's
    //: height is copied from a textarea that reports zeros while its wrapper is
    //: `display: none`.
    syncDocGutterMetrics();
    renderDocCrumbs.read.follow(left);
  }

  async function loadDocuments(selectId = null) {
    warmDocumentEngine();
    if (docFactsPending() && currentDoc) runDocFacts();
    //: Placeholders while it loads (INBOX 435 (6)); cleared on either answer.
    const sideList = document.getElementById("doc-list");
    showSkeletons(sideList, 4, "li");
    try {
      return await loadDocumentsNow(selectId);
    } finally {
      clearSkeletons(sideList);
    }
  }

  async function loadDocumentsNow(selectId) {
    //: Whether anything asked for a document since the loader last settled (a
    //: link to `#/docs/2`, New document), before or while this list loads: then
    //: that is the one to show, not the last.
    // Before the list: the file-type table decides how the editor behaves and openDocument below reads it. Awaited,
    // so the picker is never briefly empty on the first visit to this tab.
    //: The list is asked for first and awaited after the table: two round trips that were in a row are side by side (L-documents-47, cold open).
    const listing = apiPagedList("/documents", DOCUMENTS_PAGE_SIZE).catch(() => null);
    await loadDocFileTypes();
    //: Paged, and read to the end: `GET /documents` hands back a page now
    //: (INBOX 117), and this list is not only the sidebar's eight rows. A
    //: `[[wiki link]]` resolves against `docs` by title (see
    //: `docLinkTargetFor`), so a document missing from it is a link that
    //: silently fails to resolve, not just a row missing from a list.
    //: A sentinel rather than `[]`, because an empty list and a failed request
    //: were the same value here and the sidebar said "No documents yet" for
    //: both. See `surfaceFailed` in navigation.js.
    const loaded = await listing;
    //: The failure draws in its own node: `#doc-empty` is a `<p>` and took block content (L-ui-modernisation-449).
    const failed = $("doc-load-failed");
    if (!loaded) return void surfaceFailed(failed, "your documents", () => (failed.classList.add("hidden"), loadDocuments(selectId)));
    surfaceRecovered(failed);
    failed.classList.add("hidden");
    docs = loaded;
    renderDocList();
    //: Block embeds drawn before this list existed redraw now (documents-embeds.js `docEmbedFill`).
    document.dispatchEvent(new Event("docs-landed"));
    //: The loader's own opens count as settled, so only a person's request moves it.
    const asked = docOpenSeq !== docLoadSeen.seq;
    const opened = selectId ? selectId : !currentDoc && docs.length && !asked ? docs[0].id : null;
    const opening = opened ? openDocument(opened) : null;
    docLoadSeen.seq = docOpenSeq;
    offerKeptDocEdit(null);
    if (opening) return opening;
    if (!docs.length) showNoDocument();
  }

  //: How many documents the switcher shows. Searching and sorting all of them is the Library's job (§36G); this list is here so the document you were in
  //: ten minutes ago is one click away without leaving the page you are writing
  //: on. The one you have *open* is always in it, however old, or the sidebar
  //: would stop showing you where you are.
  const RECENT_DOCS_SHOWN = 8;

  function renderDocList() {
    document.dispatchEvent(new Event("docs-listed")); //: the tab strip follows the list (documents-tabs.js)
    const list = $("doc-list");
    list.replaceChildren();
    //: Last edited first, whatever order the list was fetched in: a save
    //: moves the row to the top without a refetch.
    const recent = [...docs].sort(
      (a, b) => String(b.updated_at || "").localeCompare(String(a.updated_at || "")) || b.id - a.id
    );
    const shown = recent.slice(0, RECENT_DOCS_SHOWN);
    if (currentDoc && !shown.some((d) => d.id === currentDoc.id)) {
      const open = docs.find((d) => d.id === currentDoc.id);
      if (open) shown[shown.length - 1] = open;
    }
    $("doc-empty").classList.toggle("hidden", docs.length > 0);

    for (const doc of shown) {
      const li = document.createElement("li");
      li.className = "doc-item";
      if (currentDoc && doc.id === currentDoc.id) li.classList.add("active");
      //: What a drag and the tray read the row as (obj-ref.js, L-documents-176).
      Object.assign(li.dataset, { obj: `document:${doc.id}`, objTitle: doc.title || "Untitled" });
      // Not a `<button>`: a button can't contain the kebab's own button. The same
      // article-not-button shape renderLibraryDocuments() uses, so the sidebar and
      // the Library's Documents sub-tab rename and delete alike.
      const button = document.createElement("div");
      button.className = "doc-item-button";
      button.setAttribute("role", "button");
      button.tabIndex = 0;
      const title = document.createElement("span");
      title.className = "doc-item-title";
      title.textContent = doc.title;
      //: One line of title, cut with an ellipsis; the whole title is the row's tooltip.
      button.title = doc.title || "Untitled";
      const meta = document.createElement("span");
      meta.className = "muted doc-item-meta";
      //: **What kind of file this is.** The list showed a word count and a
      //: time, so a .py and a .md were the same row: reported as part of the
      //: sidebar redesign. `file_type` is already in `GET /documents`'s summary
      //: (`_summary` in routes_documents.py), so this costs nothing, no second
      //: request and no per-row fetch.
      const type = document.createElement("span");
      type.className = "doc-item-type";
      type.textContent = `.${doc.file_type || "md"}`;
      //: "ago" is its own span: a narrow list drops that word and keeps the time, which was cut off its end.
      const said = relativeTime(doc.updated_at), ago = said.endsWith(" ago") ? " ago" : "";
      meta.append(type, ` · ${docSizeText(doc)} · ${said.slice(0, said.length - ago.length)}`, Object.assign(document.createElement("span"), { className: "doc-item-ago", textContent: ago }));
      button.append(title, meta);
      button.addEventListener("click", () => openDocument(doc.id));
      button.addEventListener("keydown", (event) => {
        if (event.key !== "Enter" && event.key !== " ") return;
        event.preventDefault();
        openDocument(doc.id);
      });

      const menu = kebabMenu(
        [
          makeMenuItem("ph:pencil-simple Rename", "Rename this document", async () => {
            const next = await promptDialog("Rename this document", doc.title || "", { required: true });
            if (!next || next === doc.title) return;
            await renameDocumentWithUndo(doc, next).catch((e) => toast(e.message, true));
          }),
          //: INBOX 904 B17: the model names it when one runs, else the document's
          //: own words do; renamed through Rename's undoable path.
          makeMenuItem("ph:sparkle Suggest a name", "A name from what the document says", async () => {
            const got = await apiJson(`/documents/${doc.id}/suggest-title`, { method: "POST" }).catch((e) => toast(e.message, true));
            if (got?.title && got.title !== doc.title) await renameDocumentWithUndo(doc, got.title).catch((e) => toast(e.message, true));
          }),
          makeMenuItem("ph:copy Duplicate", "Make a copy of this document beside it", () => lazyScript("/js/documents-subpages.js").then(() => docSubpagesPiece.duplicate(doc))),
          appLinkMenuItem("document", doc.id),
          // Not destructive, so not grouped with Delete below, same
          // "keep it, but out of the way" action the Notes tab already has
          // for entries (BACKLOG §30b's named remaining scope: chats and
          // documents). Reachable again from the Library's Shelved filter.
          makeMenuItem("ph:archive Archive", "Keep it, but out of the way, not deleted", async () => {
            await archiveDocumentWithUndo(doc).catch((e) => toast(e.message, true));
          }),
          makeMenuItem("ph:trash Delete", "Delete this document", async () => {
            if ((await deleteDocumentWithUndo(doc, true).catch((e) => toast(e.message, true))) === false) return;
            loadDocuments(currentDoc?.id);
          }),
        ],
        `Actions for "${doc.title || "Untitled"}"`, { vertical: true });
      menu.classList.add("doc-item-menu");
      menu.addEventListener("click", (event) => event.stopPropagation());
      li.append(button, menu);
      list.appendChild(li);
    }
  }

  //: Opening a listed document moves `.active` and keeps the rows: redrawing eight kebab menus cost 20 to 34 ms at 4x CPU (lag log 2026-12-13).
  function docListMarkOpen() {
    const rows = [...$("doc-list").children], want = currentDoc ? `document:${currentDoc.id}` : "";
    if (want && !rows.some((li) => li.dataset.obj === want)) return renderDocList();
    for (const li of rows) li.classList.toggle("active", li.dataset.obj === want);
  }

  function showNoDocument() {
    currentDoc = null;
    docTypeState.pending = null;
    $("doc-title").value = "";
    docResetDocument("");
    // Deliberately NOT disabled. Disabling them meant that on a notebook with no
    // documents yet, clicking the editor did nothing and typing did nothing, 
    // a dead end whose only way out was noticing a small "+ New" button. Typing
    // now creates the document, which is what every editor does.
    $("doc-title").disabled = false;
    docBoxEl().disabled = false;
    docSetPlaceholder(docBlankPlaceholder());
    $("doc-saved").textContent = "";
    renderDocPreview();
    renderDocStats(); renderDocCounts();
    renderDocOutline();
    renderDocProperties();
    renderDocComments();
    document.dispatchEvent(new CustomEvent("doc-shown", { detail: null }));
    //: **A new empty page opens to write in** (audit 1028 U8). A phone's default
    //: is Rendered, where the first tap on a blank page did nothing. Not stored:
    //: the next document still opens the way the person last chose.
    if (docView === "rendered") setDocView("live", { persist: false });
  }

  //: Each of `paints` a frame apart once the text is drawn, unless a later open began (`docOpenSeq`; L-world-class-40).
  function docAfterFirstPaint(seq, ...paints) {
    const step = () => {
      const paint = paints.shift();
      if (paint) requestAnimationFrame(() => setTimeout(() => {
        if (seq === docOpenSeq) paint();
        step();
      }));
    };
    step();
  }

  async function openDocument(id) {
    //: Opened from a link in a document (an embedded diagram, a [[link]]): the dock's crumb names that document instead of the Library (dgbt-1109 13).
    //: A caller says so with `openDocument.back = true` on the line before its call; read and cleared here, before anything awaits.
    const from = openDocument.back && currentDoc && currentDoc.id !== id ? { id: currentDoc.id, title: currentDoc.title || "Untitled" } : null;
    openDocument.back = false;
    //: **Only the newest call opens** (tests/test_new_document_opens_new.py):
    //: the tab's loader opening the last document and New document opening
    //: the one it just made race, and the fetch that landed last won, leaving
    //: a person typing into an old document they took for the new one.
    const seq = ++docOpenSeq;
    //: The block bar belongs to the page being left: opened from a link under the pointer, nothing fires mouseleave, and it hung over the new page.
    docBlockBarClose(); docViewState.closeOverlays(id);
    //: Asked for now, not after the editor loads; after a pending save (L-world-class-40).
    const get = () => apiJson(`/documents/${id}`).catch(() => null);
    const early = docDirty || docSaveQueue.inFlight ? null : get(); //: not while a save is in flight: stale text, then a false 409 (L-documents-2121)
    //: The place being left is written down first, while the surface still
    //: holds that document (see `docRememberPositionNow`).
    docRememberPositionNow();
    // Never lose unsaved work by switching away from it.
    //: A document waiting on its conflict asks now (not silently): leaving is
    //: the moment the answer is owed, and the banner is about to go.
    await docSaveQueue.making;
    if (docDirty) await saveDocument({ silent: !docConflictPending });
    if (docSaveQueue.inFlight) await docSaveQueue.inFlight;
    docSaveQueue.typed = false;
    //: A document restored with the page can get here while the Library bundle is still loading; the files later in it (documents-tabs.js, margin-reader.js)
    //: are reached by the steps below (INBOX 1530 f). The board code is not in this bundle (`boards`).
    await ensureModule("library");
    docConflictPending = null;
    await docDropIfUntouched(id);
    //: **The engine is loaded here, and this is the only place it is.** Awaited
    //: before the text is handed over, so the document goes straight into
    //: CodeMirror rather than into the fallback and then into a view mounted a
    //: moment later, which is how the two would disagree on the very first
    //: paint. Failing is not an error path: `ensureDocEditor` resolves to null
    //: and everything below carries on against the textarea.
    //: The document is fetched while the bundle loads, not after it (L-documents-47, L-world-class-40).
    await ensureDocEditor();
    const doc = await (early || get());
    if (seq !== docOpenSeq) return;
    //: Typed while the page was on its way (a slow server): saved first, then read again.
    if (doc && docSaveQueue.typed === true) return (openDocument.back = Boolean(from)), openDocument(id);
    //: A fetch that failed says so (audit 1028 D35): the editor stays on the
    //: document it had, and the list goes back to marking that one.
    if (!doc) {
      toast(voiceLine("failed", "open that document", "the one on screen is unchanged"), true, { action: ["Try again", () => openDocument(id)] });
      renderDocList();
      return;
    }
    // ROADMAP.md item 13: "opening/closing a document" was the one remaining
    // gap in back/forward nav after chat's own conv:<id> fix. Same shape,
    // recorded here (not at each of openDocument's several call sites) so
    // none of them has to remember to, same reasoning openConversation's own
    // comment gives for doing it there instead of at ITS call sites.
    recordTabVisit("documents", `doc:${doc.id}`, doc.title || "Untitled document");
    currentDoc = doc;
    const crumb = $("doc-back");
    if (crumb) {
      crumb.dataset.from = from ? from.id : "";
      crumb.querySelector(".doc-back-label").textContent = from ? from.title : "Documents";
      crumb.title = from ? `Back to ${from.title}` : "Back to your documents in the Library";
      crumb.setAttribute("aria-label", crumb.title);
    }
    $("doc-title").disabled = false;
    docBoxEl().disabled = false;
    $("doc-title").value = doc.title;
    docResetDocument(doc.content, doc.id, { repaint: false });
    scheduleUndoBar();
    docDirty = false;
    $("doc-saved").textContent = "Saved"; docStampSaved();
    // Before the renders: it decides which are reachable (a code document has
    // no Live or Split) and sets the mode first, so nothing paints twice.
    syncDocFileType({ prose: false });
    if (typeof DOC_PANEL !== "undefined") DOC_PANEL.reopen(); //: Its last output returns (L-documents-224).
    renderDocPreview();
    renderDocStats();
    renderDocProperties();
    //: **The first screen first** (DOCUMENTS 25 row 7): each panel lays the editor out again (the outline was 607 of 1,286ms
    //: at 390), so they paint after the text; the outline first, reading the caret before any write (INBOX 1530 c).
    docAfterFirstPaint(seq, () => {
      renderDocOutline();
    }, () => {
      renderDocTools(() => seq === docOpenSeq); //: the prose pass waits for idle (L-world-class-40: 251 to 240 ms)
    }, () => {
      renderDocNotes();
      renderDocBacklinks();
    }, () => {
      renderDocBookmarks();
      renderDocComments();
    });
    docListMarkOpen();
    document.dispatchEvent(new CustomEvent("doc-shown", { detail: doc }));
    //: Before the place is restored, which stays last (tests/test_doc_long.py).
    offerKeptDocEdit(doc);
    docRestorePosition(doc.id);
  }

  //: **A document reopens where you left it.** Measured before this existed
  //: (`docreturn.js`): a 21k-word document left at 20,000px with the caret there
  //: reopened at scrollTop 0 and caret 0, and a reload did the same, so every
  //: return to a long document began with finding the place again.
  //:
  //: What is kept is the caret and the *position at the top of the view* (a
  //: character offset, not a pixel count): CodeMirror estimates the height of
  //: lines it has not drawn, so a pixel scrollTop restored into a fresh view
  //: lands somewhere else once the lines are measured, while an offset is
  //: scrolled to by the engine's own scroll target, which it keeps re-applying
  //: until the heights settle. Per document, in this browser (`localStorage`,
  //: one map, the sixty most recent): it is how a person reads, not a property
  //: of the file, so it must not travel in the document or reach a backup. A
  //: document nobody has left, a position at the very top, and the textarea
  //: fallback (no line-to-pixel map to take either number from) store and
  //: restore nothing.
  const DOC_POSITIONS_KEY = "doc-positions";
  const DOC_POSITIONS_MAX = 60;
  let docPositionTimer = 0;

  function docPositionsRead() {
    try {
      const value = prefs.json(DOC_POSITIONS_KEY, {});
      return value && typeof value === "object" && !Array.isArray(value) ? value : {};
    } catch {
      return {};
    }
  }

  function docPositionsWrite(map) {
    const keys = Object.keys(map);
    if (keys.length > DOC_POSITIONS_MAX) {
      keys.sort((a, b) => (map[b].at || 0) - (map[a].at || 0));
      for (const stale of keys.slice(DOC_POSITIONS_MAX)) delete map[stale];
    }
    try {
      prefs.set(DOC_POSITIONS_KEY, JSON.stringify(map));
    } catch {
      // Storage blocked or full: the document just opens at the top, as before.
    }
  }

  //: The offset of the first character in view. `posAtCoords` with `precise`
  //: false never returns null, so a short document answers 0.
  function docTopOffset(view) {
    const rect = view.scrollDOM.getBoundingClientRect();
    if (rect.height < 1) return null;
    const pos = view.posAtCoords({ x: rect.left + 4, y: rect.top + 4 }, false);
    return Number.isFinite(pos) ? pos : null;
  }

  function docRememberPositionNow() {
    clearTimeout(docPositionTimer);
    docPositionTimer = 0;
    if (typeof currentDoc === "undefined" || !currentDoc?.id) return;
    const box = docSurface();
    //: Not while the editor is hidden (Read view): it measures 0x0 and would
    //: overwrite the real place with the top.
    if (!box || box.kind !== "codemirror" || box.view.scrollDOM.getBoundingClientRect().height < 1) return;
    const head = box.selection().from;
    const top = docTopOffset(box.view);
    if (top === null) return;
    const map = docPositionsRead();
    if (!head && !top) delete map[currentDoc.id];
    else map[currentDoc.id] = { head, top, at: Date.now() };
    docPositionsWrite(map);
  }

  //: Trailing, so a scroll or a held arrow key is one write when it stops, not
  //: sixty a second.
  function docRememberPosition() {
    if (docPositionTimer) return;
    docPositionTimer = setTimeout(docRememberPositionNow, 600);
  }

  //: A reload or a closed tab inside the 600ms is one more write, not a lost one.
  window.addEventListener("pagehide", docRememberPositionNow);

  //: **Words typed in the last 1.2 s survive a reload** (INBOX 648, the owner:
  //: "unsaved edits survive tab switch, reload and restart"; measured by
  //: tests-e2e/specs/documents.spec.js). Autosave waits for a pause, and a
  //: Leave inside that pause, a closed desktop window (which asks nothing), or
  //: a save the server refused ("Not saved") lost the newest words for good.
  //: The text is kept on this device at that moment, dropped by the next save
  //: that lands, and offered back the next time that document opens, the same
  //: shape as the note form's kept edit (note-edit-panels.js).
  //: One kept copy per document (audit 1028 D5), at most five, each for two weeks
  //: and 2 MB (D4); a lock seals them (vault-unlock.js, L-documents-125).
  const DOC_EDIT_KEPT = "doc-edit-drafts";
  const DOC_KEPT_MAX = 5;
  const DOC_KEPT_DAYS = 14;

  function docKeptDrafts() {
    let all = {};
    try {
      all = prefs.json(DOC_EDIT_KEPT, {}) || {};
    } catch {
      all = {};
    }
    const cutoff = Date.now() - DOC_KEPT_DAYS * 864e5;
    const stale = Object.keys(all).filter((id) => !(all[id]?.at > cutoff));
    for (const id of stale) delete all[id];
    //: Gone from storage too, not only from the offer.
    if (stale.length) prefs.setJSON(DOC_EDIT_KEPT, all);
    return all;
  }

  //: **A document not yet made keeps its words too** (audit 1028 D3): typing into
  //: the blank page makes the row on the first key, and a refused or offline POST
  //: left the words nowhere. Kept under the id "new" with the file type the page
  //: was opened for; the first create that lands forgets it.
  function keepDocEditLocally() {
    if (!currentDoc ? false : !docDirty) return;
    //: Behind the lock the editor is emptied: a failed save kept "" over the sealed copy (L-documents-125).
    if ($("lock-overlay")?.matches(':not(.hidden):not([data-mode="prompt"])')) return;
    const content = docText();
    if (content.length > 2e6) return;
    try {
      const all = docKeptDrafts();
      if (!currentDoc) {
        if (!content.trim() && !$("doc-title").value.trim()) return;
        all.new = { id: "new", title: $("doc-title").value, content, at: Date.now(), type: docTypeState.pending || null };
        const recent = Object.values(all).sort((a, b) => b.at - a.at).slice(0, DOC_KEPT_MAX);
        return prefs.setJSON(DOC_EDIT_KEPT, Object.fromEntries(recent.map((kept) => [kept.id, kept])));
      }
      //: `base`: the hash of the server text this was typed over, so a later open can tell the copy is the newer (DX31).
      all[currentDoc.id] = { id: currentDoc.id, title: $("doc-title").value, content, at: Date.now(), base: currentDoc.content_hash, private: Boolean(currentDoc.is_private) };
      const newest = Object.values(all).sort((a, b) => b.at - a.at).slice(0, DOC_KEPT_MAX);
      prefs.setJSON(DOC_EDIT_KEPT, Object.fromEntries(newest.map((kept) => [kept.id, kept])));
    } catch {
      /* storage full or blocked: nothing more can be done at unload */
    }
  }

  function forgetDocEditLocally(id) {
    try {
      const all = docKeptDrafts();
      if (!(id in all)) return;
      delete all[id];
      if (Object.keys(all).length) prefs.setJSON(DOC_EDIT_KEPT, all);
      else prefs.remove(DOC_EDIT_KEPT);
    } catch {
      /* nothing kept, nothing to forget */
    }
  }

  window.addEventListener("pagehide", keepDocEditLocally);

  //: Called by openDocument once the document is on screen. A kept copy whose
  //: text is already the document's is dropped without a word. One typed over
  //: the text the server still holds (`base` is its `content_hash`) is the newer
  //: by construction, so it goes straight into the editor, as an edit that the
  //: ordinary autosave saves, with Undo in the toast (DX31: a fast reload showed
  //: the older text until a button was pressed). Any other is offered, not
  //: applied: the server has moved on since, and which text wins is the
  //: writer's to say.
  function offerKeptDocEdit(doc) {
    //: No document: the unsaved new one, once per page load (`loadDocuments`). It comes back
    //: as a new page filled with its words, saved by the ordinary autosave.
    if (!doc) {
      const fresh = docKeptDrafts().new;
      if (!fresh || docSaveQueue.newOffered) return;
      docSaveQueue.newOffered = true;
      if (!fresh.content?.trim() && !fresh.title?.trim()) return forgetDocEditLocally("new");
      toastAction(`Your unsaved new document \u201c${clipText(fresh.title || "Untitled", 40)}\u201d was kept.`, "Put it back", async () => {
        await startBlankDocument(fresh.type);
        if (currentDoc) return;
        if (fresh.title) $("doc-title").value = fresh.title;
        const box = docSurface();
        if (box) docReplaceRange(box, 0, docText().length, String(fresh.content || ""));
        markDocDirty();
      });
      return;
    }
    const kept = docKeptDrafts()[doc.id];
    if (!kept) return;
    if (kept.content === doc.content && (kept.title || "") === (doc.title || "")) {
      forgetDocEditLocally(doc.id);
      return;
    }
    const put = (title, content) => {
      const box = docSurface();
      if (!currentDoc || currentDoc.id !== kept.id || !box) return false;
      if (title) $("doc-title").value = title;
      docReplaceRange(box, 0, docText().length, String(content || ""));
      return true;
    };
    const name = clipText(kept.title || "Untitled", 40);
    if (kept.base && kept.base === doc.content_hash) {
      if (!put(kept.title, kept.content)) return;
      markDocDirty();
      toastAction(`Restored your unsaved changes to \u201c${name}\u201d.`, "Undo", () => {
        if (!put(doc.title, doc.content)) return;
        forgetDocEditLocally(doc.id);
        clearTimeout(docSaveTimer);
        docDirty = false;
        $("doc-saved").textContent = "Saved"; docStampSaved();
      });
      return;
    }
    toastAction(`Your unsaved changes to \u201c${name}\u201d were kept.`, "Put them back", () => {
      if (put(kept.title, kept.content)) markDocDirty();
    });
  }

  function docRestorePosition(id) {
    const box = docSurface();
    const CM = window.CM6;
    if (!box || box.kind !== "codemirror" || !CM) return;
    const saved = docPositionsRead()[id];
    if (!saved) return;
    const view = box.view;
    const max = view.state.doc.length;
    const head = Math.max(0, Math.min(Number(saved.head) || 0, max));
    const top = Math.max(0, Math.min(Number(saved.top) || 0, max));
    if (!head && !top) return;
    view.dispatch({
      selection: { anchor: head },
      effects: CM.view.EditorView.scrollIntoView(top, { y: "start", yMargin: 0 }),
    });
  }

  //: The file's surface: what other files call (L-documents-117).
  Object.assign(window, { docIsOpen, docPreviewShowing, noteSurfaceMeta, noteSurfaceViews, noteSurfaceFor, docActiveBox, docBoxEl, docSetPlaceholder, docPlaceholderFor, textareaSurface, cmSurface, docSurfaceChanged, docSurface, docStr, docText, docSurfaceById, docEventFromCm, docListen, asSurface, setDocView, loadDocuments, renderDocList, showNoDocument, openDocument, docRememberPositionNow, docRememberPosition, keepDocEditLocally, forgetDocEditLocally });

  //: These lets keep their bare names for the other files as window accessors, so one store answers every reader and writer (L-documents-118).
  for (const [name, get, set] of [
    ["docs", () => docs, (value) => { docs = value; }],
    ["currentDoc", () => currentDoc, (value) => { currentDoc = value; }],
    ["docDirty", () => docDirty, (value) => { docDirty = value; }],
    ["docOpenSeq", () => docOpenSeq, (value) => { docOpenSeq = value; }],
    ["docView", () => docView, (value) => { docView = value; }],
    ["lastEditView", () => lastEditView, (value) => { lastEditView = value; }],
    ["docPlaceholderText", () => docPlaceholderText, (value) => { docPlaceholderText = value; }],
    ["docConflictPending", () => docConflictPending, (value) => { docConflictPending = value; }],
  ]) Object.defineProperty(window, name, { get, set, configurable: true });

  // Searching and sorting every document lives in the Library now (§36G), with
  // the notes, chats and files beside them. This is the way there, said out loud
  //, a list that silently stops at eight is a list that has lost your writing.
  $("doc-browse-all").addEventListener("click", () => {
    switchTab("library");
    libraryKind = "document";
    renderLibraryOverview();
    renderLibraryFilters();
    renderLibrary();
  });

  // Used to be an open-by-default <details> in the sidebar; its body was tall
  // enough to push the document list down, so it is a dialog now. The Close
  // button and Escape both close it, Close via the generic [data-close-dialog]
  // delegation set up below, Escape for free from <dialog>.showModal().
  $("doc-storage-toggle").addEventListener("click", () => $("doc-storage-dialog").showModal());

  //: **Enter in the title starts the body** (audit 2026-10-05, UX-05), the way
  //: Notion, Apple Notes and Obsidian behave: "Trip plan", Enter, "Day one..."
  //: used to type on into the title and save it as one long name over an empty
  //: body. ArrowDown at the end of the title goes there too. Not mid-IME.
  $("doc-title").addEventListener("keydown", (event) => {
    if (event.isComposing || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const title = event.currentTarget;
    const atEnd = title.selectionStart === title.value.length && title.selectionEnd === title.value.length;
    if (event.key !== "Enter" && !(event.key === "ArrowDown" && atEnd)) return;
    event.preventDefault();
    //: Read view (a phone opens a document in it) has no body to type in, so
    //: Enter goes back to the editing view last used, as the Edit button does.
    if (docView === "rendered") setDocView(lastEditView || "live");
    if (docCmView && docCmView.dom.isConnected && docCmView.dom.offsetParent !== null) {
      docCmView.dispatch({ selection: { anchor: docFrontmatterParse.bodyStart(docText()) }, scrollIntoView: true });
      docCmView.focus();
      return;
    }
    //: Through the adapter (tests/test_doc_surface.py): the fallback box is
    //: only reached here when CodeMirror is not on screen.
    if (docBoxEl()?.offsetParent !== null && docBoxEl()) {
      const surface = docSurface();
      surface.focus();
      surface.setSelection(docFrontmatterParse.bodyStart(docText()));
    }
  });

  //: The dock's breadcrumb (INBOX 424 p): back to the Library's Documents list,
  //: the place a document is opened from.
  $("doc-back")?.addEventListener("click", () => {
    const crumb = $("doc-back");
    if (crumb.dataset.from) return openDocument(Number(crumb.dataset.from));
    switchTab("library");
    document.getElementById("library-subtab-docs")?.click();
  });

  for (const button of document.querySelectorAll("#doc-view-seg [data-doc-view], #doc-diagram-seg [data-doc-view], #doc-view-menu [data-doc-view]")) {
    // The unmodified title is stashed before syncDocFileType ever overwrites it
    // with the "no rendered form" explanation, so switching back to a markdown
    // document restores the real one (the description is always a string, put back as is).
    button.dataset.docTitle = button.title;
    button.dataset.docDesc = button.getAttribute("aria-description") || "";
    button.addEventListener("click", () =>
      setDocView(button.dataset.docViewGroup === "edit" ? lastEditView : button.dataset.docView)
    );
  }
})();
