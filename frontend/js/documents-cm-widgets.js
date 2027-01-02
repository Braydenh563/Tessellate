// documents-cm.js, part 2: the live preview's widgets (the CodeMirror widget classes every pass draws with). Shares the DocsCmKit object with documents-cm.js.
(() => {
  const Kit = window.DocsCmKit;


  //: A table cell's words, and a box in them as Read draws it (L-documents-3283): the tree has no task markers inside a
  //: table. The mark is inclusive at its start so a box standing first is inside it, in its column.
  const docCellWordsFor = (CM, DocTaskWidget) => (record, ranges, rangeRevealed, cell, cls, span, pad) => {
    const { Decoration } = CM.view;
    record.cells.push(Decoration.mark({ class: cls, inclusiveStart: true }).range(span.from + pad, span.to));
    for (const m of cell.matchAll(/(`+).+?\1|(\[[ xX]\])(?!\S)/g)) {
      const from = span.from + m.index;
      if (!m[2] || rangeRevealed(from, from + 3)) continue;
      ranges.push(Decoration.replace({ widget: new DocTaskWidget(m[2] !== "[ ]", from, from + 3, cell.slice(m.index + 3)) }).range(from, from + 3));
    }
  };

  //: Two that only draw, made out here so the list of widgets stays readable.
  const docDrawnWidgets = (CM) => {
    const { WidgetType, Decoration } = CM.view;

    //: **A web link alone on its line is the card a reader sees** (`linkCard`, markdown.js; the owner, 2026-12-23): a press opens
    //: the page, the pencil puts the caret in its address. `draw` adds it when
    //: the link is all there is on its line and in its paragraph, and says whether it did.
    class DocLinkCardWidget extends WidgetType {
      constructor(url, text) {
        super();
        Object.assign(this, { url, text });
      }
      static draw({ doc, ranges, lineTouched }, node) {
        if (!/^(?:Link|URL|Autolink)$/.test(node.name) || lineTouched(node.from)) return false;
        const line = doc.lineAt(node.from);
        const link = LONE_LINK.exec(line.text);
        const bare = (n) => n < 1 || n > doc.lines || !doc.line(n).text.trim();
        if (!link || !bare(line.number - 1) || !bare(line.number + 1) || !isRenderableUrl(link[2] || link[3])) return false;
        ranges.push(Decoration.replace({ widget: new DocLinkCardWidget(link[2] || link[3], link[1] || "") }).range(line.from, line.to));
        return true;
      }
      eq(other) {
        return other.url === this.url && other.text === this.text;
      }
      get estimatedHeight() {
        return 72;
      }
      ignoreEvent() {
        return true;
      }
      toDOM(view) {
        const host = document.createElement("span");
        host.className = "cm-md-link-card";
        const edit = smallButton("ph:pencil-simple", "Edit this link", () => {
          view.focus();
          view.dispatch({ selection: { anchor: view.state.doc.lineAt(view.posAtDOM(host)).to } });
        });
        edit.classList.add("quiet", "icon-only");
        host.append(linkCard(this.url, this.text), edit);
        //: What the notebook knows of the page arrives after the card is drawn, and the lines under it move down for it.
        host.addEventListener("linkcard", () => view.requestMeasure());
        return host;
      }
    }

    //: An icon in a line, drawn by the renderer every other reader uses.
    class DocIconWidget extends WidgetType {
      constructor(name) {
        super();
        this.name = name;
      }
      eq(other) {
        return other.name === this.name;
      }
      toDOM() {
        return appendPlainText.icon(this.name) || document.createElement("span");
      }
    }

    return { DocLinkCardWidget, DocIconWidget };
  };

  //: The widget classes, one function so `docLivePlugin` is left with the build, the patch and the plugin.
  //: Nothing here reads the plugin's closure: only `CM`.
  const docLiveWidgets = (CM) => {
    const { WidgetType } = CM.view;

    //: A real checkbox, because a task list you cannot tick is a list of
    //: sentences with brackets in front of them. Toggling writes the source, so
    //: the document and the tick can never disagree.
    class DocTaskWidget extends WidgetType {
      constructor(checked, from, to, words) {
        super();
        Object.assign(this, { checked, from, to, words });
      }
      //: The tick and the marker's length, not its place (DX1): with the start
      //: in it, every box below a typed key was built again, per key. The click
      //: asks the view where the box is now.
      eq(other) {
        return other.checked === this.checked && other.words === this.words && other.to - other.from === this.to - this.from;
      }
      //: **The view is handed in, and the listener goes on the element.** The
      //: first version toggled from the plugin's own `mousedown` handler, which
      //: works for a pointer and for nothing else: a scripted `click()`, and
      //: more importantly the keyboard (a checkbox is focusable and Space
      //: activates it), raise `click` and no `mousedown` at all. Caught by
      //: measuring, `scratchpad/ui-sweeps/cm-live.js` toggled nothing.
      //:
      //: **The box is drawn at the text's size and pressed at the target's.**
      //: The app's checkbox floor (`--target-min`) sized the box itself, so a
      //: task in a 24px line drew a 28px square on a desktop and a 44px one on
      //: a phone, where its line grew to 36px and two tasks' boxes overlapped
      //: (measured, docphonebar.js). The input is now 1.1em and the span around
      //: it carries the target: an invisible strip `--target-min` wide and one
      //: line tall (09-editor.css), so the press area is the floor's width
      //: without pushing the text, and two task lines' strips meet rather than
      //: overlap. The listener is on the span: a press on the strip lands
      //: there, a press on the box bubbles there, and Space on the focused box
      //: raises the same `click`.
      toDOM(view) {
        const hit = document.createElement("span");
        hit.className = "cm-md-task-hit";
        const box = document.createElement("input");
        box.type = "checkbox";
        box.className = "cm-md-task";
        box.checked = this.checked;
        box.setAttribute("aria-label", appendPlainText.taskName(this.checked, this.words));
        hit.appendChild(box);
        const size = this.to - this.from;
        hit.addEventListener("click", (event) => {
          event.preventDefault();
          const from = view.posAtDOM(hit);
          const to = from + size;
          const marker = view.state.doc.sliceString(from, to);
          //: The source is what changes, and the tick follows it on the next
          //: repaint. Writing the two separately is how they come to disagree.
          view.dispatch({ changes: { from, to, insert: /[xX]/.test(marker) ? "[ ]" : "[x]" } });
        });
        return hit;
      }
    }

    //: **Same-origin sources only.** A document is text a person can paste into,
    //: and an `<img src="http://tracker/…">` in one would turn opening a note
    //: into a network request to somebody else's server, in an app whose whole
    //: claim is that it works with the plug pulled. A remote address is left as
    //: the markdown that it is.
    //: Sources that failed to load, with when: a redraw of the line asked for a
    //: missing picture again (86 times in one scroll, L-documents-3700). Kept half a
    //: minute, so a restored or synced picture comes back by itself.
    const failedPictures = new Map();
    class DocImageWidget extends WidgetType {
      constructor(src, alt, underSource = false) {
        super();
        this.src = src;
        this.alt = alt;
        this.underSource = underSource;
        //: `![A river|400|center](/media/river.jpg)`: the options ride in the alt
        //: text, which is the form that survives being opened somewhere else.
        this.options = imageOptionsFromAlt(alt);
      }
      eq(other) {
        return other.src === this.src && other.alt === this.alt && other.underSource === this.underSource;
      }
      toDOM(view) {
        if (imageLayout.isVideo(this.src)) return imageLayout.video(this.src, this.alt);
        const img = document.createElement("img");
        img.className = this.underSource ? "cm-md-image cm-md-image-under" : "cm-md-image";
        if (Date.now() - (failedPictures.get(this.src) || 0) < 30000) {
          if (/^\/(media|files)\//.test(this.src)) return replaceMissingMedia.tile(this.options.caption || this.options.name);
          img.alt = this.options.caption || this.options.name || "";
          return img;
        }
        //: Not while the vault is locked: that failure is a sealed picture, not a missing one.
        img.addEventListener("error", () => {
          if (typeof vaultOpen === "undefined" || vaultOpen === true) failedPictures.set(this.src, Date.now());
        });
        //: **Through `mediaSrc`, like every other image in this app.** An
        //: `<img>` cannot send a header, so `/media/…` and `/files/…` carry the
        //: unlock token as a query parameter; this widget set the raw path and
        //: every image in Live view answered 401, which the app's own missing
        //: media handler then drew as "no longer in this notebook" over a file
        //: that was still there. Measured against this branch before the fix:
        //: two console 401s per image, `naturalWidth` 0 in Live and 1 in the
        //: rendered pane beside it, which is the same file through the two
        //: paths. The embed path below already did this; this one never did.
        img.src = mediaSrc(this.src);
        img.alt = this.options.caption || this.options.name || "";
        if (this.underSource) return imageApplyOptions(img, this.options);
        //: **Resized and aligned where it is shown** (decision 8, the audit's
        //: D5): a frame round the picture holding a grip on its lower right
        //: corner and an align button, both writing the options back into the
        //: alt text (`imageAltWith`), so Read, a print and an export agree.
        const frame = document.createElement("span");
        frame.className = "cm-md-image-frame";
        frame.appendChild(img);
        if (this.options.width) frame.dataset.sized = "1";
        docImageLive(view, frame, this.options);
        //: Show captions reaches a note's body in a graph popup (K18); a document keeps its own text.
        if (!this.options.caption && view.dom.closest?.("#graph-popup")) imageLayout.caption(frame, this.src);
        return imageApplyOptions(frame, this.options);
      }
    }


    //: **A bullet's dash, drawn as a bullet while the caret is elsewhere.** The
    //: last piece of raw markdown left in a rendered list: `-`, `*` and `+` all
    //: mean the same thing and a reader has no use for knowing which was typed.
    //:
    //: Safe to replace here where hiding a `**` is not, and the difference is
    //: length: this is one character standing in for one character, at the
    //: start of a line, so nothing after it moves by more than the difference
    //: between two glyph widths, and the caret cannot be inside it (the line is
    //: not replaced while it is touched). `ignoreEvent` returns false for the
    //: reason the callout label's does: a click on the bullet is a click into
    //: the line behind it.
    class DocBulletWidget extends WidgetType {
      constructor(style = "disc") {
        super();
        this.style = style;
      }
      eq(other) {
        return other.style === this.style;
      }
      ignoreEvent() {
        return false;
      }
      toDOM() {
        const dot = document.createElement("span");
        //: The mark is the list's style (`docLists`): a dot, circle, square or dash, drawn by
        //: the theme's `::before` (a typed glyph differs from the icon set in size and baseline).
        dot.className = `cm-md-li-mark cm-md-li-bullet cm-md-li-bullet-${this.style}`;
        return dot;
      }
    }

    //: **A callout says which kind it is, in words, where its marker was.**
    //: Measured before this: with the caret away from the line, `> [!note] a
    //: callout` rendered as `[!note] a callout` on a tinted, accent-barred line.
    //: The `>` went, as it should, and the `[!note]` stayed, which is the one
    //: thing on the line that is pure markdown syntax. The owner's sentence is
    //: about exactly that: "md formatting should go invisible unless i click
    //: back on that word or section". Hiding it outright would leave a note and
    //: a warning looking identical apart from a border colour, so the marker is
    //: replaced by the label the rest of the app already uses for that kind
    //: (`CALLOUT_KINDS` in editor.js, the same table the "/" menu writes
    //: from), which is what Obsidian shows in the same place.
    //: **The kind once, as its icon, and the title after it is the line's own
    //: text** (INBOX 486, the owner: "I have no clue how to use these things":
    //: the chip read "Note" and the title "Note" beside it). The word is drawn
    //: only when there is no title, muted, standing in for one. The icon is a
    //: button with a caret, the kind picker (`docCalloutKindMenu`).
    class DocCalloutWidget extends WidgetType {
      constructor(kind, fold, at, titled) {
        super();
        this.kind = kind;
        this.titled = titled;
        //: `null` when the callout is not a toggle at all, otherwise the line it
        //: starts on and whether it is currently folded.
        this.fold = fold;
        //: The callout's first line, which the kind button rewrites.
        this.at = at;
      }
      eq(other) {
        //: Not the place (DX1): the buttons ask the view for their line when pressed.
        return (
          other.kind === this.kind &&
          other.titled === this.titled &&
          !!other.fold === !!this.fold &&
          (!this.fold || other.fold.closed === this.fold.closed)
        );
      }
      ignoreEvent() {
        //: A click on the label is a click into the line behind it: the widget
        //: is a rendering of text that is really there, and swallowing the
        //: event would make the one spot on the line you cannot put a caret in.
        return false;
      }
      toDOM() {
        const meta =
          (typeof CALLOUT_KINDS === "object" && CALLOUT_KINDS[this.kind]) || null;
        const chip = document.createElement("span");
        chip.className = `cm-md-callout-label cm-md-callout-label-${this.kind}`;
        //: **The icon is the kind switcher** (INBOX 421 b: "change kind from the
        //: rendered block"). A tile of the kind's own tint, like the rendered
        //: head's, that opens the kinds menu (`docCalloutKindMenu`); the word
        //: beside it still puts the caret in the line, as it always did. The
        //: icon was once written as its `ph:` token in text here, which printed
        //: "ph:warning Warning" (fixed 6e072b2); it is an element now.
        const icon = document.createElement("span");
        icon.className = "cm-md-callout-kindbtn";
        icon.dataset.docCalloutKind = String(this.at);
        icon.title = `${meta ? meta.label : "Callout"}: change its kind or folding`;
        const glyph = document.createElement("i");
        glyph.className = `ph ph-${String(meta ? meta.icon : "ph:note").replace(/^ph:/, "")}`;
        glyph.setAttribute("aria-hidden", "true");
        const caret = document.createElement("i");
        caret.className = "ph ph-caret-down cm-md-callout-caret";
        caret.setAttribute("aria-hidden", "true");
        icon.append(glyph, caret);
        const word = document.createElement("span");
        word.className = "cm-md-callout-word";
        word.textContent = meta ? meta.label : this.kind;
        chip.append(icon);
        if (!this.titled) chip.append(word);
        //: **A callout written `[!note]-` or `[!note]+` is a toggle**, which is
        //: the syntax Obsidian uses and the "toggles" half of Phase 3 item 2.
        //: The marker is the *initial* state and clicking does not rewrite it,
        //: which is also Obsidian's behaviour and the right one: folding a
        //: section to read past it is not an edit to the document, and a
        //: notebook whose files change every time somebody collapses something
        //: has no clean diffs left.
        if (this.fold) {
          const chevron = document.createElement("span");
          chevron.className = "cm-md-callout-fold";
          const caret = document.createElement("i");
          caret.className = `ph ph-caret-${this.fold.closed ? "right" : "down"}`;
          caret.setAttribute("aria-hidden", "true");
          chevron.appendChild(caret);
          word.dataset.docCalloutFold = String(this.fold.at);
          chevron.dataset.docCalloutFold = String(this.fold.at);
          word.title = chevron.title = this.fold.closed ? "Show what is inside" : "Fold this away";
          chip.append(" ", chevron);
        }
        return chip;
      }
    }

    //: An empty callout body's hint ("Write the note"): drawn after the line's
    //: end, not text, so nothing is saved and typing replaces it.
    class DocCalloutHintWidget extends WidgetType {
      constructor(text) {
        super();
        this.text = text;
      }
      eq(other) {
        return other.text === this.text;
      }
      toDOM() {
        const hint = document.createElement("span");
        hint.className = "cm-md-callout-hint";
        hint.setAttribute("aria-hidden", "true");
        hint.textContent = this.text;
        return hint;
      }
    }

    //: The corner label of a fenced block: its title, else its language, as a button that lists the languages.
    class DocFenceLabelWidget extends WidgetType {
      //: No stored offset: a patched set keeps the widget while text typed above
      //: moves its line, so a position kept here pointed at the wrong line. The
      //: click asks the view where the button is now.
      constructor(language, title) {
        super();
        this.language = language;
        this.title = title;
      }
      eq(other) {
        return other.language === this.language && other.title === this.title;
      }
      ignoreEvent() {
        return true;
      }
      toDOM(view) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "cm-md-fence-label";
        button.textContent = this.title || this.language || "Language";
        button.title = this.language ? `Language: ${this.language}` : "Choose a language";
        button.setAttribute("aria-label", `${button.textContent}, change language`);
        button.addEventListener("mousedown", (event) => event.preventDefault());
        button.addEventListener("click", () => {
          const line = view.state.doc.lineAt(view.posAtDOM(button));
          const m = /^(\s*[`~]{3,}[{.\s]*)([\w+#-]*)/.exec(line.text);
          //: The word goes (Undo restores it) so the list shows every name.
          const from = m ? line.from + m[1].length : line.to;
          const to = m ? from + m[2].length : line.to;
          view.focus();
          view.dispatch({ changes: { from, to, insert: "" }, selection: { anchor: from } });
          CM.autocomplete.startCompletion(view);
        });
        return button;
      }
    }

    //: The Copy control of a fenced block, in Live (L-documents-65). A widget at the end of the block's first code line, drawn absolute in the corner so the 8px fence row stays 8px and no header row exists. `ignoreEvent` true and `contenteditable=false`: the arrow keys step over it, a selection never contains it and Ctrl+A copies the document, not the button (it holds an icon, no text). The code is read at click time from the tree, so a patched set that keeps the widget never copies stale text.
    class DocFenceCopyWidget extends WidgetType {
      eq() {
        return true;
      }
      ignoreEvent() {
        return true;
      }
      //: The checkmark flash rewrites the button's icon; that is not the document changing.
      ignoreMutation() {
        return true;
      }
      toDOM(view) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "cm-md-fence-copy";
        button.contentEditable = "false";
        setLabel(button, "ph:copy");
        button.title = "Copy this code block";
        button.setAttribute("aria-label", "Copy code");
        if (window.matchMedia && window.matchMedia("(pointer: coarse)").matches) button.classList.add("is-touch");
        button.addEventListener("mousedown", (event) => event.preventDefault());
        button.addEventListener("click", () => {
          const at = view.posAtDOM(button);
          for (let node = CM.language.syntaxTree(view.state).resolveInner(at, 1); node; node = node.parent) {
            if (node.name !== "FencedCode") continue;
            const open = view.state.doc.lineAt(node.from);
            const last = view.state.doc.lineAt(node.to);
            const closed = last.number > open.number && /^\s*([`~])\1{2,}\s*$/.test(last.text);
            const from = Math.min(open.to + 1, node.to);
            const to = closed ? Math.max(from, last.from - 1) : node.to;
            copyToClipboard(view.state.doc.sliceString(from, to), button);
            return;
          }
        });
        return button;
      }
    }

    //: **A table cell that is empty still has to hold its column open.** The
    //: rendered table is a CSS grid over the line, and its columns are its
    //: children: a cell with no characters in it contributes no child, so the
    //: row silently loses a column and every cell after it slides left. One
    //: empty span, carrying the cell's own classes, is the whole fix.
    class DocTableCellWidget extends WidgetType {
      constructor(cls) {
        super();
        this.cls = cls;
      }
      eq(other) {
        return other.cls === this.cls;
      }
      ignoreEvent() {
        return false;
      }
      toDOM() {
        const cell = document.createElement("span");
        cell.className = this.cls;
        cell.contentEditable = "false";
        return cell;
      }
    }

    //: A formula cell's result, drawn in place of `=SUM(B)` while the caret is
    //: elsewhere (the cell keeps its formula in the markdown; the title says
    //: it). A grid child like DocTableCellWidget, so the columns hold.
    class DocTableResultWidget extends WidgetType {
      constructor(cls, result, formula) {
        super();
        this.cls = cls;
        this.result = result;
        this.formula = formula;
      }
      eq(other) {
        return other.cls === this.cls && other.result === this.result && other.formula === this.formula;
      }
      ignoreEvent() {
        return false;
      }
      toDOM() {
        const cell = document.createElement("span");
        cell.className = this.cls + " cm-md-td-calc";
        cell.contentEditable = "false";
        cell.textContent = this.result;
        cell.title = this.formula;
        cell.dataset.docFormula = this.formula;
        return cell;
      }
    }

    //: The filter chip on a filtered table's header: what is shown, and a
    //: press that shows every row again.
    class DocTableFilterWidget extends WidgetType {
      constructor(key, label, short, onClear) {
        super();
        this.key = key;
        this.label = label;
        this.short = short;
        this.onClear = onClear;
      }
      eq(other) {
        return other.key === this.key && other.label === this.label;
      }
      ignoreEvent() {
        return true;
      }
      toDOM() {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "cm-md-table-filter ghost small";
        //: CSSOM, not the theme: the theme width lost to the grid line (measured 15px for 130px of text).
        chip.style.width = "max-content";
        chip.textContent = this.short;
        chip.title = `${this.label}. Show all rows`;
        chip.setAttribute("aria-label", `${this.label}. Show all rows`);
        chip.addEventListener("mousedown", (event) => event.preventDefault());
        chip.addEventListener("click", () => this.onClear());
        return chip;
      }
    }

    //: The cell menu, on the table the caret is in. Rebuilt when the caret
    //: changes cell (`eq` on the key) because two of its rows are unavailable
    //: in the header and in a one-column table, and a menu that says a row can
    //: be deleted when it cannot is worse than no menu.
    class DocTableMenuWidget extends WidgetType {
      constructor(key, context) {
        super();
        this.key = key;
        this.context = context;
      }
      eq(other) {
        return other.key === this.key;
      }
      //: The menu is a control, not text: CodeMirror must not try to put a
      //: caret inside it or read a selection out of it.
      ignoreEvent() {
        return true;
      }
      //: **And it must not read the menu's own DOM work as the document
      //: changing under it** (INBOX 290). `openActionMenu` shows the popup,
      //: measures it and, when it would be clipped, reparents it to `<body>`;
      //: every one of those is a mutation inside this widget, and a widget that
      //: does not claim its mutations makes CodeMirror re-read the content DOM,
      //: which rebuilt the view and blurred the editor. Measured before the fix:
      //: after one press, `.cm-editor.cm-focused` was gone, the widget was
      //: unmounted, and the menu was left standing under the header row with no
      //: opener, which is both halves of the report ("another row appears below
      //: it", "I cant click the meatball button").
      ignoreMutation() {
        return true;
      }
      //: A menu whose opener is being removed has to close with it, or it is
      //: left floating over the document.
      destroy(dom) {
        if (dom && dom.querySelector(".action-menu:not(.hidden)")) {
          closeActionMenus();
        }
      }
      toDOM() {
        const wrap = docTableMenu(this.context);
        wrap.classList.add("cm-md-table-menu");
        return wrap;
      }
    }

    //: **A remark is a pin, not a span of purple text** (Phase 5 item 1). The
    //: `%%…%%` hides like every other marker and a small control takes its place,
    //: because a comment has to be *visible* in the document without being *read*
    //: in it: that is the whole difference between a margin note and the prose.
    //: Pressing it opens the Comments panel at that remark rather than a popover
    //: over the sentence, which is DESIGN.md's one-surface-at-a-time rule and the
    //: decision DOCUMENTS_PLAN 12 D3 made for the writing panel.
    class DocCommentWidget extends WidgetType {
      constructor(body, at) {
        super();
        this.body = body;
        this.at = at;
      }
      //: The words, not the place (DX1): a key above the pin no longer draws it again, and
      //: the click asks the view where the pin is now.
      eq(other) {
        return other.body === this.body;
      }
      //: A control, not text: CodeMirror must not put a caret inside it.
      ignoreEvent() {
        return true;
      }
      toDOM(view) {
        const pin = document.createElement("button");
        pin.type = "button";
        pin.className = "doc-comment-pin";
        pin.title = this.body;
        pin.setAttribute("aria-label", `Comment: ${this.body}`);
        const icon = document.createElement("i");
        icon.className = "ph ph-chat-teardrop-text";
        icon.setAttribute("aria-hidden", "true");
        pin.appendChild(icon);
        pin.addEventListener("click", (event) => {
          event.preventDefault();
          docShowComment(view ? view.posAtDOM(pin) : this.at);
        });
        return pin;
      }
    }

    //: **Math, rendered where it was written.** The renderer is the MathML one
    //: at the top of this file, so what Live draws and what an export would draw
    //: come from one place. The widget replaces the `$…$` only while the caret
    //: is off its line, which is the rule every other marker here follows: the
    //: way to edit a formula is to put the caret in it and see the TeX again.
    class DocMathWidget extends WidgetType {
      constructor(tex, display, source = "") {
        super();
        this.tex = tex;
        this.display = display;
        //: What a block over several lines was written as: its length is the range a press edits.
        this.source = source;
      }
      //: A formula that names or cites an equation (`\label`, `\eqref`) shows a number that depends on the rest of the document, so it is
      //: drawn again whenever the editor asks, never reused (OPEN F1).
      eq(other) {
        return other.tex === this.tex && other.display === this.display && other.source === this.source && !/\\(?:label|eqref|ref)\{/.test(this.tex);
      }
      ignoreEvent() {
        return false;
      }
      toDOM(view) {
        const host = document.createElement("span");
        host.className = this.display ? "cm-md-math cm-md-math-block" : "cm-md-math";
        if (/\\(?:label|eqref|ref)\{/.test(this.tex)) docMathRender.labels.use(docMathRender.labels.index(docStr(view.state.doc)));
        try {
          //: An empty `{}` is a box left to fill (the field's dotted box), so
          //: it is drawn as one here: a fraction with nothing under it is a
          //: target to click, not a 12px sliver.
          host.appendChild(docMathRender(this.tex.replace(/\{\s*\}/g, "{\u25a1}"), this.display));
        } catch {
          host.textContent = this.tex;
        }
        host.title = "Edit the equation";
        //: **A click edits the equation where it is** (INBOX 1473 a): a field
        //: over the widget (math-field.js, lazy) in place of the caret landing on
        //: raw TeX. The press is taken here so the editor never sees it and the
        //: selection stays where it was; the range is the widget's own, read
        //: when the press lands, and the field checks it is still that text
        //: before it writes.
        host.addEventListener("mousedown", (event) => {
          if (event.button !== 0) return;
          event.preventDefault();
          event.stopPropagation();
          //: A numbered environment has no dollars to write back between, so a press shows its source.
          if (this.source && !this.source.trim().startsWith("$$")) {
            view.focus();
            view.dispatch({ selection: { anchor: Math.min(view.posAtDOM(host) + 1, view.state.doc.length) } });
            return;
          }
          const delim = this.display ? "$$" : "$";
          const from = view.posAtDOM(host);
          const to = from + (this.source ? this.source.length : view.state.doc.sliceString(from + delim.length).indexOf(delim) + delim.length * 2);
          ensureModule("mathField").then(() => {
            if (typeof openMathInPlace === "function") openMathInPlace({ view, host, from, to, delim, tex: this.tex });
          });
        });
        return host;
      }
    }

    //: **`[TOC]` as the contents it stands for** (INBOX 421 b). The headings
    //: come from the document's own text (`mdTocEntries`, notes-list-late.js), the same
    //: list the Read view draws, and an entry moves the caret to its heading
    //: and scrolls it to the top, which is what "contents" means in an editor.
    //: `eq` compares the serialised list, so typing in a paragraph does not
    //: redraw it and renaming a heading does.
    class DocTocWidget extends WidgetType {
      constructor(entries) {
        super();
        this.entries = entries;
        this.key = JSON.stringify(entries);
      }
      eq(other) {
        return other.key === this.key;
      }
      ignoreEvent() {
        return true;
      }
      toDOM(view) {
        const nav = mdTocElement();
        nav.classList.add("cm-md-toc");
        const list = nav.querySelector(".md-toc-list") || nav;
        const top = this.entries.length ? Math.min(...this.entries.map((e) => e.level)) : 1;
        for (const entry of this.entries) {
          const item = document.createElement("li");
          item.className = `md-toc-item md-toc-depth-${Math.min(3, entry.level - top)}`;
          const link = document.createElement("a");
          link.href = "#";
          link.textContent = entry.text.replace(/[*_`~]/g, "");
          link.addEventListener("mousedown", (event) => {
            event.preventDefault();
            docTocJump(view, entry);
          });
          item.appendChild(link);
          list.appendChild(item);
        }
        if (!this.entries.length) {
          const empty = document.createElement("li");
          empty.className = "md-toc-empty";
          empty.textContent = "Headings you add appear here.";
          list.appendChild(empty);
        }
        return nav;
      }
    }

    //: **`![[name]]` draws the thing itself.** The card comes from whichever
    //: renderer already owns that kind (`docEmbedNode`); this only decides where
    //: it goes and when. `ignoreEvent` is true because the cards carry their own
    //: controls: a file tile has Open and Save on it, and CodeMirror treating
    //: those clicks as clicks into the text would put a caret in the middle of
    //: a button.
    class DocEmbedWidget extends WidgetType {
      //: The whole `name|300|center|caption` spec, not just the name: the name
      //: is what resolves to a thing and the options are how it is drawn, and
      //: keeping them together is what lets `eq` say "this is the same embed"
      //: about two widgets that differ only in their width.
      constructor(spec) {
        super();
        this.spec = spec;
        this.options = imageOptions(spec);
        this.name = this.options.name;
      }
      eq(other) {
        return other.spec === this.spec;
      }
      ignoreEvent() {
        return true;
      }
      toDOM() {
        const host = document.createElement("span");
        host.className = "cm-md-embed";
        host.dataset.docEmbed = this.name;
        docEmbedFill(host, this.name, this.options);
        //: The card opens its target, except where the card already has a
        //: control of its own under the pointer.
        host.addEventListener("click", (event) => {
          if (event.target instanceof Element && event.target.closest("button, a, input, textarea")) return;
          docOpenWikiTarget(this.name);
        });
        return host;
      }
      //: A board edited in place inside this card ends with it (L-documents-104): CodeMirror removing the card is no event the
      //: board's file hears, so the card says so; documents-board.js checks its windows once the update is done.
      destroy(dom) {
        if (dom.querySelector(".doc-board-live")) document.dispatchEvent(new CustomEvent("doc-embed-gone"));
      }
    }

    //: **Where a block is shown elsewhere, its own document says so** (DOCUMENTS_PLAN 26, decision 82 b). A block carrying `^id`
    //: that other documents or notes embed or link keeps a small pencil with the count, in the place its hidden id sits; the
    //: pencil opens the same edit box a synced block has (documents-synced.js). The widget is always drawn for a hidden id and
    //: fills itself in when the count is known (`GET /documents/{id}/block-uses`, asked once per document and then at most every
    //: 5 seconds), so nothing here waits on the request.
    const blockUses = { doc: null, at: 0, ask: null };
    class DocBlockUseWidget extends WidgetType {
      constructor(id) {
        super();
        this.id = id;
      }
      eq(other) {
        return other.id === this.id;
      }
      ignoreEvent() {
        return true;
      }
      toDOM() {
        const host = document.createElement("span");
        host.className = "cm-md-blockuse";
        host.hidden = true;
        const doc = currentDoc?.id;
        if (!doc) return host;
        if (blockUses.doc !== doc || Date.now() - blockUses.at > 5000) {
          blockUses.doc = doc;
          blockUses.at = Date.now();
          blockUses.ask = apiJson(`/documents/${doc}/block-uses`, { silent: true }).then((body) => body?.uses || {}).catch(() => ({}));
        }
        blockUses.ask.then((uses) => {
          const count = uses[this.id] || 0;
          if (!count || !host.isConnected) return;
          const edit = smallButton(`ph:pencil-simple ${count}`, `Shown in ${count === 1 ? "1 other place" : `${count} other places`}. Edit this block here.`, () =>
            ensureModule("docSynced").then(() => host.dispatchEvent(new CustomEvent("synced-own", { bubbles: true, detail: { id: this.id, anchor: edit } })))
          );
          edit.classList.add("doc-block-use");
          edit.addEventListener("mousedown", (event) => event.preventDefault());
          host.replaceChildren(edit);
          host.hidden = false;
        });
        return host;
      }
    }
    return { ...docDrawnWidgets(CM), docCellWords: docCellWordsFor(CM, DocTaskWidget), DocTaskWidget, DocImageWidget, DocBulletWidget, DocCalloutWidget, DocCalloutHintWidget, DocFenceLabelWidget, DocFenceCopyWidget, DocTableCellWidget, DocTableResultWidget, DocTableFilterWidget, DocTableMenuWidget, DocCommentWidget, DocMathWidget, DocTocWidget, DocEmbedWidget, DocBlockUseWidget };
  };
  Object.assign(Kit, { docLiveWidgets });
})();
