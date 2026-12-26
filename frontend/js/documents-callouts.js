// documents-callouts.js: callout folds, the block bar and the heading fold
// (split out of documents.js, audit 1031 DC13 remainder).
//
// What is here: the fold services (`docHeadingFold`, `docCalloutFold`), the
// preview's hover bar that moves, edits or deletes a top-level block
// (`docBlockBar*`, `docBlockEdit`, `docBlockDelete`), the callout kind menu and
// fold toggles, the table-of-contents jump and the footnote jump. What stayed
// in documents.js: `docCmExtensions`, which names the two fold services from
// inside a function, and `docResetDocument`.
//
// **Loaded in the Library bundle, right after documents.js**, not before it
// like the other pieces: this file's top level registers the preview's
// `mouseover` listener through `docListen` and reads `$("doc-preview")`, both
// of which documents.js defines. documents.js reads nothing from here at load
// (every call is inside a function). One closure; what other files call is the
// `Object.assign` at the foot.
(() => {
  //: **Folding on headings.** The markdown parser gives fold ranges for fenced
  //: code and lists; a *section* is the unit anyone actually wants to collapse
  //: in a long document, and nothing in the grammar calls it one. So this is a
  //: fold service rather than a syntax property: from the end of a heading line
  //: to just before the next heading at the same level or above, which is what
  //: every outliner means by folding a section.
  //:
  //: Only for markdown. In a `.py` file a `#` line is a comment, and folding
  //: from one comment to the next would be nonsense.
  //: **A callout is foldable when its marker says so**, `> [!note]-` (start
  //: folded) or `> [!note]+` (start open), which is the syntax Obsidian uses and
  //: the one GitHub and Typora also read. The range folded is everything after
  //: the first line to the end of the blockquote, so the kind's own label stays
  //: on screen as the thing you click to get the rest back.
  //:
  //: Written against the document rather than the syntax tree for the same
  //: reason the renderer's callout branch is: `[!note]` is not markdown, it is a
  //: convention inside a blockquote, and the tree has no node for it.
  function docCalloutFoldRange(state, line) {
    if (!/^\s*>\s*\[![A-Za-z]+\][-+]/.test(line.text)) return null;
    let last = line.number;
    for (let number = line.number + 1; number <= state.doc.lines; number += 1) {
      if (!/^\s*>/.test(state.doc.line(number).text)) break;
      last = number;
    }
    if (last === line.number) return null;
    return { from: line.to, to: state.doc.line(last).to };
  }

  function docCalloutFold(CM) {
    return CM.language.foldService.of((state, lineStart) => {
      if (!docFileType().previewable) return null;
      return docCalloutFoldRange(state, state.doc.lineAt(lineStart));
    });
  }

  //: Whether this callout is folded *now*, which is what decides which way its
  //: chevron points. The marker in the text says where it started, not where it
  //: is.
  function docCalloutFolded(state, line) {
    const CM = window.CM6;
    if (!CM || typeof CM.language.foldedRanges !== "function") return false;
    const range = docCalloutFoldRange(state, line);
    if (!range) return false;
    let folded = false;
    CM.language.foldedRanges(state).between(range.from, range.to, () => {
      folded = true;
      return false;
    });
    return folded;
  }

  //: The click on a callout's label. Dispatches the fold itself rather than
  //: calling `toggleFold`, whose job is the *cursor's* fold: a click on a
  //: callout three screens from the caret would otherwise fold whatever the
  //: caret happened to be inside.
  //: A contents entry's jump: the n-th heading with this text and level, as
  //: `mdTocEntries` counted them, gets the caret and the top of the view.
  function docTocJump(view, entry) {
    const CM = window.CM6;
    if (!CM || !view) return;
    const doc = view.state.doc;
    let fenced = false;
    for (let n = 1; n <= doc.lines; n += 1) {
      const line = doc.line(n);
      if (/^[ \t]*(?:```|~~~)/.test(line.text)) fenced = !fenced;
      if (fenced) continue;
      const heading = /^(#{1,6})\s+(.*\S)\s*$/.exec(line.text);
      if (!heading || heading[1].length !== entry.level) continue;
      if (heading[2].replace(/\s+#+$/, "") !== entry.text) continue;
      view.dispatch({
        selection: { anchor: line.to },
        effects: CM.view.EditorView.scrollIntoView(line.from, { y: "start", yMargin: 24 }),
      });
      view.focus();
      return;
    }
  }

  //: **Change a callout's kind or folding from the block itself** (INBOX 421
  //: b). `at` is any position on the callout's first line; the rewrite touches
  //: only the `[!kind]` marker (`calloutRewriteHead`), through the surface, so
  //: it is one undo step and the autosave sees it like a keystroke.
  //: The editor a callout lives in: the document's, or a note box's (the Live
  //: decorations mount in both, so a chip clicked in a note box acts there).
  function docCalloutSurface(view) {
    if (view && view !== docCmView) return noteSurfaceFor(view.dom);
    return docSurface();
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

  function docSetCalloutHead(at, kind, fold, view = null) {
    const box = docCalloutSurface(view);
    if (!box) return;
    const line = box.lineAt(Math.max(0, at));
    const next = calloutRewriteHead(line.text, kind, fold);
    if (next === line.text) return;
    box.replaceRange(line.from, line.to, next);
    if (!box.isDocument) return;
    markDocDirty();
    renderDocPreview();
  }

  //: **The block bar: act on a block from where it is drawn** (INBOX 421 b:
  //: "a block hover toolbar (change kind, fold, delete)"). In the Read and
  //: Split views, the rendered block under the pointer gets a small bar at its
  //: top right: the kind (a callout's, as its own icon tile, opening the kinds
  //: and folding menu), Edit (the block's first line, in the editor), Copy (its
  //: markdown) and Delete (with Undo). Everything it does is written to the
  //: text through the surface, so it is the editor's own undo step as well.
  //:
  //: Found from the block's `data-src-line` (a line of the rendered string,
  //: `docRenderFlow`) less `docPreviewLineShift` (the title and properties the
  //: preview adds or leaves out), and **checked against the text before
  //: anything is written**: a callout's first line has to be a callout head.
  //: The preview has no drag handle: reordering by drag needs a drop model for
  //: it, which is not cheap. Live has one (`docLiveExtensions.dragHandle`).
  //: Pointer only: a phone has no hover, and its Live view carries the kind
  //: button on the callout itself.
  let docBlockBarFor = null;
  let docBlockBarHide = 0;

  function docBlockBarEl() {
    let bar = document.getElementById("doc-block-bar");
    if (bar) return bar;
    bar = document.createElement("div");
    bar.id = "doc-block-bar";
    bar.className = "doc-block-bar hidden";
    bar.setAttribute("role", "toolbar");
    bar.setAttribute("aria-label", "This block");
    bar.addEventListener("mouseenter", () => clearTimeout(docBlockBarHide));
    bar.addEventListener("mouseleave", () => docBlockBarSoon());
    document.body.appendChild(bar);
    return bar;
  }

  function docBlockBarSoon() {
    clearTimeout(docBlockBarHide);
    docBlockBarHide = setTimeout(docBlockBarClose, 250);
  }

  function docBlockBarClose() {
    clearTimeout(docBlockBarHide);
    docBlockBarFor = null;
    document.getElementById("doc-block-bar")?.classList.add("hidden");
  }

  //: The source lines a rendered block came from, as [first, last] (0-based
  //: lines of `docText()`), trailing blank lines left out.
  function docBlockLines(block) {
    const preview = $("doc-preview");
    const stamp = Number(block.dataset.srcLine);
    if (!preview || !Number.isFinite(stamp)) return null;
    const lines = docText().split("\n");
    const first = stamp - docPreviewLineShift;
    if (first < 0 || first >= lines.length) return null;
    const blocks = [...preview.children].filter((b) => b.dataset.srcLine !== undefined);
    const next = blocks[blocks.indexOf(block) + 1];
    let last = next ? Number(next.dataset.srcLine) - docPreviewLineShift - 1 : lines.length - 1;
    last = Math.min(Math.max(first, last), lines.length - 1);
    while (last > first && !lines[last].trim()) last -= 1;
    return { first, last, lines };
  }

  function docLineOffset(lines, index) {
    let at = 0;
    for (let i = 0; i < index; i += 1) at += lines[i].length + 1;
    return at;
  }

  function docBlockBarShow(block) {
    if (docBlockBarFor === block) return;
    const span = docBlockLines(block);
    if (!span) return;
    const bar = docBlockBarEl();
    docBlockBarFor = block;
    bar.replaceChildren();
    const frozen = Boolean(currentDoc?.archived_at || currentDoc?.binned); //: read-only: Copy alone
    const isCallout = !frozen && block.classList.contains("callout");
    const head = isCallout && typeof mdCalloutHead === "function"
      ? mdCalloutHead(span.lines[span.first].replace(/^\s*>\s?/, ""))
      : null;
    if (head) {
      const meta = CALLOUT_KINDS[head.kind] || CALLOUT_KINDS.note;
      const kind = smallButton(meta.icon, `Change the kind: ${meta.label}`, (event) => {
        const box = event.currentTarget.getBoundingClientRect();
        const lineStart = docLineOffset(span.lines, span.first);
        openMenuAtPoint(
          calloutMenuItems(head.kind, head.fold, (k, fold) => docSetCalloutHead(lineStart, k, fold)),
          "Callout kind",
          box.left,
          box.bottom + 4
        );
      });
      kind.classList.add("doc-block-kind", `doc-block-kind-${head.kind}`);
      bar.appendChild(kind);
    }
    if (!frozen) bar.appendChild(smallButton("ph:pencil-simple", "Edit this block", () => docBlockEdit(span)));
    bar.appendChild(smallButton("ph:copy", "Copy this block's markdown", (event) => {
      copyToClipboard(span.lines.slice(span.first, span.last + 1).join("\n"), event.currentTarget);
    }));
    if (!frozen) bar.appendChild(smallButton("ph:trash", "Delete this block", () => docBlockDelete(span)));
    bar.classList.remove("hidden");
    //: **In the gutter, never on the text** (the owner, 2026-11-11: "that popup edit copy and delete
    //: stuff kinda covers the content in the top corner of that row"). The bar used to be centred on
    //: the block's top edge, so half of it lay over the last line of the block above and the first
    //: words of this one. It now stands in a column up the block's right side, in the room the
    //: preview keeps for it (its `padding-right`, hover devices only), level with the block's top.
    const rect = block.getBoundingClientRect();
    const host = $("doc-preview").getBoundingClientRect();
    const width = bar.offsetWidth;
    const left = Math.min(rect.right + 4, host.right - width - 2);
    //: It stops above the back-to-top button, which floats in the same corner (the owner, 2026-12-22: "in read mode on
    //: documents, sometimes these buttons can clash").
    const up = document.querySelector("#scroll-top.visible")?.getBoundingClientRect();
    const floor = up && up.left < left + width + 8 && up.top < host.bottom ? up.top - 6 : host.bottom;
    const top = Math.min(Math.max(host.top + 2, rect.top), Math.max(host.top + 2, floor - bar.offsetHeight - 2));
    docPlaceFixed(bar, Math.max(host.left, left), top);
  }

  function docBlockEdit(span) {
    docBlockBarClose();
    if (docView === "rendered") setDocView("live");
    const box = docSurface();
    if (!box) return;
    const at = docLineOffset(docText().split("\n"), span.first);
    requestAnimationFrame(() => {
      box.focus();
      box.setSelectionRange(at, at);
      if (typeof box.scrollIntoView === "function") box.scrollIntoView(at);
    });
  }

  function docBlockDelete(span) {
    docBlockBarClose();
    const box = docSurface();
    if (!box) return;
    const lines = docText().split("\n");
    //: The block and the blank line after it, so the paragraphs either side do
    //: not end up glued together or two blank lines apart.
    let last = span.last;
    if (last + 1 < lines.length && !lines[last + 1].trim()) last += 1;
    const from = docLineOffset(lines, span.first);
    const to = Math.min(docText().length, docLineOffset(lines, last) + lines[last].length + 1);
    const removed = docText().slice(from, to);
    box.replaceRange(from, to, "");
    markDocDirty();
    renderDocPreview();
    toastAction("Block deleted.", "Undo", () => {
      const now = docSurface();
      if (!now) return;
      now.replaceRange(from, from, removed);
      markDocDirty();
      renderDocPreview();
    });
  }

  //: The top-level block under the pointer, in the preview only.
  docListen("mouseover", (event) => {
    const preview = $("doc-preview");
    if (!preview || preview.classList.contains("hidden")) return;
    if (!(event.target instanceof Element)) return;
    if (event.target.closest("#doc-block-bar")) return;
    if (!preview.contains(event.target)) {
      if (docBlockBarFor) docBlockBarSoon();
      return;
    }
    if (window.matchMedia("(hover: none)").matches) return;
    let block = event.target;
    while (block && block.parentElement !== preview) block = block.parentElement;
    if (!block || block.dataset.srcLine === undefined) return;
    clearTimeout(docBlockBarHide);
    docBlockBarShow(block);
  });
  $("doc-preview")?.addEventListener("scroll", docBlockBarClose);

  function docCalloutKindMenu(at, x, y, view = null) {
    const box = docCalloutSurface(view);
    if (!box || typeof openMenuAtPoint !== "function") return;
    const head = typeof mdCalloutHead === "function"
      ? mdCalloutHead(box.lineAt(Math.max(0, at)).text.replace(/^\s*>\s?/, ""))
      : null;
    if (!head) return;
    openMenuAtPoint(
      calloutMenuItems(head.kind, head.fold, (kind, fold) => docSetCalloutHead(at, kind, fold, view)),
      "Callout kind",
      x,
      y
    );
  }

  function docToggleCalloutFold(at, view = docCmView) {
    const CM = window.CM6;
    if (!CM || !view) return;
    const line = view.state.doc.lineAt(Math.max(0, Math.min(at, view.state.doc.length)));
    const range = docCalloutFoldRange(view.state, line);
    if (!range) return;
    let folded = null;
    CM.language.foldedRanges(view.state).between(range.from, range.to, (from, to) => {
      if (!folded) folded = { from, to };
      return false;
    });
    view.dispatch({
      effects: folded ? CM.language.unfoldEffect.of(folded) : CM.language.foldEffect.of(range),
    });
  }

  //: **Every `[!kind]-` callout in the document, folded, once.** The marker is a
  //: statement about how the document opens, so it is applied when the document
  //: opens and never again: re-applying it on every repaint would make a
  //: callout somebody opened close itself under their hands.
  function docFoldMarkedCallouts() {
    const CM = window.CM6;
    const view = docCmView;
    if (!CM || !view || !docFileType().previewable) return;
    const effects = [];
    for (let number = 1; number <= view.state.doc.lines; number += 1) {
      const line = view.state.doc.line(number);
      if (!/^\s*>\s*\[![A-Za-z][\w-]*\]-/.test(line.text)) continue;
      const range = docCalloutFoldRange(view.state, line);
      if (range) effects.push(CM.language.foldEffect.of(range));
    }
    if (effects.length) view.dispatch({ effects });
  }

  //: A footnote reference goes to its definition, which is the whole point of
  //: the raised number: in a long document the text it refers to is hundreds of
  //: lines away and scrolling for it is what stops people using footnotes.
  function docGoToFootnote(id) {
    const surface = docSurface();
    if (!surface) return;
    const text = surface.text;
    //: A citation's definition (`[@id]:`) is found the same way.
    const sigil = text.includes(`[^${id}]:`) ? "^" : "@";
    const marker = `\n[${sigil}${id}]:`;
    let at = text.startsWith(`[${sigil}${id}]:`) ? 0 : text.indexOf(marker);
    if (at > 0) at += 1;
    if (at < 0) {
      toast(`Footnote ${id} has no text yet`);
      return;
    }
    surface.focus();
    surface.setSelectionRange(at, at);
  }

  function docHeadingFold(CM) {
    return CM.language.foldService.of((state, lineStart, lineEnd) => {
      if (!docFileType().previewable) return null;
      const line = state.doc.lineAt(lineStart);
      const here = /^(#{1,6})\s/.exec(line.text);
      if (!here) return null;
      const level = here[1].length;
      for (let number = line.number + 1; number <= state.doc.lines; number += 1) {
        const next = state.doc.line(number);
        const found = /^(#{1,6})\s/.exec(next.text);
        //: The same level or shallower ends the section. A deeper heading is
        //: part of it, which is why this is not simply "the next heading".
        if (found && found[1].length <= level) {
          return next.from - 1 > lineEnd ? { from: lineEnd, to: next.from - 1 } : null;
        }
      }
      return state.doc.length > lineEnd ? { from: lineEnd, to: state.doc.length } : null;
    });
  }

  //: The file's whole surface: what documents.js and documents-cm.js call.
  Object.assign(window, { docCalloutFold, docCalloutFolded, docTocJump, docBlockBarClose, docCalloutKindMenu, docToggleCalloutFold, docFoldMarkedCallouts, docGoToFootnote, docHeadingFold });
  //: The block the bar stands on, read by `scratchpad/ui-sweeps/blockbar.js`.
  docBlockBarClose.sweep = { get for() { return docBlockBarFor; } };
})();

// Folded in whole from documents-format-bar.js (L-general-111: the boards pack's request count); nothing below runs before this file loads.
// the formatting toolbar both editors share, built from one table.
// Moved out of documents-wiring.js whole for the file size cap (L624); loads right after it.
(() => {
  const { MD_COLOURS, mdColourEdit } = mdRunFormat.toolbar;
  //: **The rest of the Obsidian toolbar, built once and mounted into both
  //: editors.** Asked for by name (PKM-er/obsidian-editing-toolbar), for the
  //: notes composer *and* the documents editor, "both in what tools are there,
  //: and how they function".
  //:
  //: Rendered from a table rather than written into index.html twice, and that
  //: is the whole point: the two toolbars were already hand-written markup that
  //: happened to agree, and the note one was the shorter of the two by
  //: accident of when it was added. One table means a command added here
  //: appears in both, at the same size, in the same group, with the same
  //: tooltip: which is the thing that actually stops them drifting.
  //:
  //: One `<details>` menu is left ("More": the three inline styles with no
  //: row in the "/" catalogue), worded like the Highlight menu beside it. Headings
  //: 4 to 6, quotes, code, tables, callouts, links, images, footnotes and
  //: comments are the "Insert" button's, which opens the "/" menu (DX6): one
  //: catalogue, `editorBlockRows`, instead of a menu of this table's own for each.
  const EDITOR_TOOLBAR_MENUS = [
    {
      id: "inline",
      icon: "ph:text-underline",
      label: "More",
      title: "Underline, superscript and subscript",
      items: [
        ["underline", "Underline"],
        ["sup", "Superscript"],
        ["sub", "Subscript"],
      ],
    },
  ];

  //: The buttons that stay on the row, because they are reached mid-sentence
  //: and a menu costs a click every time. Obsidian's own default set makes the
  //: same split.
  const EDITOR_TOOLBAR_BUTTONS = [
    { md: "outdent", icon: "ph:text-outdent", title: "Outdent" },
    { md: "indent", icon: "ph:text-indent", title: "Indent" },
    { md: "undo", icon: "ph:arrow-counter-clockwise", title: "Undo (Ctrl+Z)" },
    { md: "redo", icon: "ph:arrow-clockwise", title: "Redo (Ctrl+Shift+Z)" },
  ];

  function mountEditorToolbarExtras(bar) {
    //: Idempotent: `initMarkdownToolbars` can run again (the note edit form
    //: builds its own bar per edit), and a second mount would double every
    //: control. Marked on the element rather than tracked in a set, so a bar
    //: that is rebuilt from scratch is correctly treated as new.
    if (bar.dataset.mdExtras === "1") return;
    bar.dataset.mdExtras = "1";
    const sep = () => {
      const el = document.createElement("span");
      el.className = "doc-toolbar-sep";
      el.dataset.mdExtra = "1";
      el.setAttribute("aria-hidden", "true");
      return el;
    };
    bar.appendChild(sep());
    //: A strip without its own Insert (the notes' two) gets it ahead of the pairs, so it folds last (Capture 1280).
    if (!bar.querySelector('[data-md="insert"]')) {
      const insert = document.createElement("button");
      insert.type = "button";
      insert.dataset.md = "insert";
      insert.dataset.mdExtra = "1";
      insert.title = "Insert a block (or press /)";
      insert.setAttribute("aria-description", "Insert a block, image, link, table, diagram, emoji or equation (or press /)");
      setLabel(insert, "ph:plus Insert");
      bar.appendChild(insert);
    }
    //: **A pair is one flex item.** Undo and redo (and outdent and indent) are
    //: one decision; the strip wraps between items, and at 1440 it wrapped
    //: between Undo and Redo, leaving Redo alone at the start of row two.
    let pair = null;
    for (const spec of EDITOR_TOOLBAR_BUTTONS) {
      if (!pair || pair.children.length > 1) {
        pair = document.createElement("span");
        pair.className = "doc-toolbar-pair";
        pair.setAttribute("role", "group");
        pair.dataset.mdExtra = "1";
        bar.appendChild(pair);
      }
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.md = spec.md;
      button.dataset.mdExtra = "1";
      button.title = spec.title;
      button.setAttribute("aria-label", spec.title);
      setLabel(button, spec.icon);
      pair.appendChild(button);
    }
    for (const menu of EDITOR_TOOLBAR_MENUS) {
      //: The document strip carries these rows in its Style menu already.
      if (bar.querySelector(`[data-md="${menu.items[0][0]}"]`)) continue;
      const details = document.createElement("details");
      details.className = "doc-dock-menu doc-toolbar-menu";
      details.dataset.mdExtra = "1";
      //: **Drawn exactly like the two menus written in the markup.** These were
      //: built with different classes and an icon *plus a word*, "Heading",
      //: "Block", "More", "Insert", sitting in a row where every other control
      //: is a glyph. Four labelled chips among twenty icons is what makes a
      //: toolbar read as assembled rather than designed, and it is the same
      //: "two implementations of one control" shape this project keeps paying
      //: for. The name lives in the tooltip and the ARIA label, where the
      //: markup's own menus already keep theirs.
      const summary = document.createElement("summary");
      summary.className = "doc-dock-menu-btn doc-toolbar-menu-btn";
      summary.title = menu.title;
      summary.setAttribute("aria-label", `${menu.label}: ${menu.title}`);
      setLabel(summary, `${menu.icon} ${menu.label}`);
      const caret = document.createElement("i");
      caret.className = "ph ph-caret-down doc-toolbar-menu-caret";
      caret.setAttribute("aria-hidden", "true");
      summary.appendChild(caret);
      const body = document.createElement("div");
      body.className = "doc-dock-menu-list";
      for (const [md, label] of menu.items) {
        const button = document.createElement("button");
        button.type = "button";
        //: The one menu-row recipe, shared with the chat's kebab (`.menu-item`, 02-chat-graph.css) -- see the comment on `.doc-dock-menu-list`.
        button.className = "menu-item doc-dock-menu-item";
        button.dataset.md = md;
        button.textContent = label;
        body.appendChild(button);
      }
      details.append(summary, body);
      bar.appendChild(details);
    }
  }

  //: Wire one formatting strip to its textarea: mount the shared extras
  //: (Block menu, colours, …), then every `button[data-md]` and colour
  //: select. Split out of `initMarkdownToolbars` so the note edit form can
  //: clone the capture strip and wire the clone (app.js `noteEditToolbar`).
  //: Everything the mount appends is marked `data-md-extra` so a clone can
  //: drop the stale copies and mount fresh ones with live listeners.
  function wireMarkdownToolbar(bar) {
    const boxId = bar.dataset.mdTarget || "doc-content";
    mountEditorToolbarExtras(bar);
    wireToolbarRoving(bar);
    //: **Delegated, not one listener per button.** The dropdown menus are
    //: built by the mount above and, in the note edit form, the whole strip
    //: is a *clone*: so per-button listeners covered whatever existed at
    //: wiring time and silently missed anything a menu created later
    //: (reported: "none of the toolbar dropdowns work" in the edit form; a
    //: browser check confirmed a Block-menu item changed nothing). One
    //: listener on the bar cannot miss a descendant.
    bar.addEventListener("mousedown", (event) => {
      // Keeps the caret in the textarea: a click moves focus first and the
      // selection the action is about to act on is already gone.
      if (event.target.closest("button[data-md], button[data-turn], button[data-ask]")) event.preventDefault();
    });
    bar.addEventListener("click", (event) => {
      //: The two a note's selection bar used to carry (L-ui-modernisation-39):
      //: the same functions it called, for the box this strip names.
      const turn = event.target.closest("button[data-turn]");
      if (turn && bar.contains(turn)) return docTurnIntoMenu(boxId, turn);
      const ask = event.target.closest("button[data-ask]");
      if (ask && bar.contains(ask)) {
        const box = docSurfaceById(boxId);
        if (box && box.selectionStart !== box.selectionEnd) askAboutSelection(box);
        else toast("Select some words first, then ask Atlas about them.");
        return;
      }
      const button = event.target.closest("button[data-md]");
      if (!button || !bar.contains(button)) return;
      applyMarkdown(button.dataset.md, boxId);
      //: A menu row is finished once chosen (dogfood item 15).
      const menu = button.closest("details.doc-toolbar-menu");
      if (menu) menu.open = false;
    });
    for (const select of bar.querySelectorAll("select[data-md-colour]")) {
      const kind = select.dataset.mdColour;
      //: A cloned strip (the note edit form) brings the source's options along.
      for (const old of [...select.options]) if (old.value) old.remove();
      for (const colour of MD_COLOURS) {
        const option = document.createElement("option");
        option.value = colour;
        option.textContent = colour[0].toUpperCase() + colour.slice(1);
        select.appendChild(option);
      }
      select.addEventListener("change", () => {
        const colour = select.value;
        select.value = "";
        if (!colour) return;
        const box = docSurfaceById(boxId);
        if (!box) return;
        const edit = mdColourEdit(box.value, box.selectionStart, box.selectionEnd, kind, colour);
        if (typeof box.replaceRange === "function") box.replaceRange(edit.from, edit.to, edit.insert);
        else box.value = box.value.slice(0, edit.from) + edit.insert + box.value.slice(edit.to);
        box.setSelectionRange(edit.selFrom, edit.selTo);
        finishMarkdownEdit(box, boxId);
      });
    }
  }
  Object.assign(window, { wireMarkdownToolbar });
})();
