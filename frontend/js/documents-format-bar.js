// documents-format-bar.js: the formatting toolbar both editors share, built from one table.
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
      insert.title = "Insert a block, image, link, table, diagram, emoji or equation (or press /)";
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
