// documents-code-emmet.js: Emmet wrap and balance, CSS completion sources, tag links, colour swatches and the completion plugin.
// Split out of documents-code.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

(() => {
  //: The Emmet row at the caret, or null: `{ from, to, template, preview, abbr }`
  //: in document positions.
  function docEmmetMatch(CM, state, pos, syntax, anywhere) {
    const E = window.EMMET;
    if (!E) return null;
    if (!docEmmetPlace(CM, state, pos, syntax)) return null;
    const line = state.doc.lineAt(pos);
    const found = docEmmetAt(line.text, pos - line.from, syntax, E, anywhere);
    if (!found) return null;
    const expansion = docEmmetExpansion(E, found.abbr, syntax);
    if (!expansion) return null;
    return { from: line.from + found.start, to: line.from + found.end, abbr: found.abbr, ...expansion };
  }

  //: The detail pane for an Emmet row: the expansion as it will read, cut at
  //: twenty lines.
  function docEmmetInfo(preview) {
    const pre = document.createElement("pre");
    pre.className = "cm-emmet-preview";
    const lines = preview.split("\n");
    pre.textContent = lines.length > 20 ? [...lines.slice(0, 20), "…"].join("\n") : preview;
    return pre;
  }

  //: One stable function per syntax, for the reason `docCodeCompletionSource`
  //: gives: the engine tells sources apart by identity.
  const docEmmetSourceCache = {};

  function docEmmetSource(CM, syntax) {
    if (docEmmetSourceCache[syntax]) return docEmmetSourceCache[syntax];
    docEmmetSourceCache[syntax] = (context) => {
      const found = docEmmetMatch(CM, context.state, context.pos, syntax, context.explicit);
      if (!found) return null;
      return {
        from: found.from,
        to: found.to,
        filter: false,
        options: [{
          label: found.abbr,
          detail: "Emmet",
          type: "keyword",
          boost: 50,
          info: () => docEmmetInfo(found.preview),
          apply: CM.autocomplete.snippet(found.template),
        }],
      };
    };
    return docEmmetSourceCache[syntax];
  }

  //: Tab with the list closed: expand the abbreviation before the caret, as
  //: VS Code's `emmet.triggerExpansionOnTab` does. False when there is none,
  //: so Tab goes on to indent.
  function docEmmetExpandAtCaret(view, CM) {
    const syntax = DOC_EMMET_SYNTAX[docFileType().ext];
    const range = view.state.selection.main;
    if (!syntax || !range.empty) return false;
    const found = docEmmetMatch(CM, view.state, range.head, syntax, true);
    if (!found) return false;
    CM.autocomplete.snippet(found.template)(view, null, found.from, found.to);
    return true;
  }

  //: The markup dialect of the open code document, or null (CSS has no tags
  //: to wrap or balance).
  function docEmmetMarkupSyntax() {
    const type = docFileType();
    const syntax = DOC_EMMET_SYNTAX[type.ext];
    if (!docCmView || !window.CM6 || type.previewable || docView === "plain") return null;
    return syntax && !["css", "sass", "stylus"].includes(syntax) ? syntax : null;
  }

  async function docEmmetWrap() {
    const syntax = docEmmetMarkupSyntax();
    if (!syntax) {
      toast("Wrap with an abbreviation works in HTML, XML and JSX files.");
      return false;
    }
    const view = docCmView;
    const CM = window.CM6;
    if (!(await docLoadEmmet()) || !window.EMMET) {
      toast("Emmet could not be loaded, so nothing was wrapped.", true, { action: ["Try again", docEmmetWrap] });
      return false;
    }
    let { from, to } = view.state.selection.main;
    const first = view.state.doc.lineAt(from);
    const indent = /^\s*/.exec(first.text)[0];
    if (from === to) {
      from = first.from + indent.length;
      to = first.to;
    }
    const abbr = await promptDialog("Wrap with an abbreviation", docEmmetLastWrap, { confirmLabel: "Wrap" });
    if (!abbr || !docCmView) return false;
    const text = docEmmetWrapText(view.state.sliceDoc(from, to), indent, abbr);
    const expansion = docEmmetExpansion(window.EMMET, abbr, syntax, text);
    if (!expansion) {
      toast(`Emmet cannot read "${abbr}" as an abbreviation.`, "info");
      return false;
    }
    docEmmetLastWrap = abbr;
    view.focus();
    CM.autocomplete.snippet(expansion.template)(view, null, from, to);
    markDocDirty();
    return true;
  }

  //: **Balance**, VS Code's Emmet command: select the tag around the
  //: selection's content, then the tag, then its parent's content and so on
  //: (outward), or back in (inward). From the text, by Emmet's own matcher, so
  //: HTML, XML and JSX all work the same way.
  function docEmmetBalance(inward) {
    const syntax = docEmmetMarkupSyntax();
    const E = window.EMMET;
    if (!syntax || !E) return false;
    const view = docCmView;
    const text = docStr(view.state.doc);
    const { from, to } = view.state.selection.main;
    const options = { xml: syntax !== "html" };
    const into = inward && from !== to;
    const tags = into ? E.balancedInward(text, from, options) : E.balancedOutward(text, from, options);
    const range = docBalanceRange(tags, from, to, into);
    if (!range) return false;
    view.dispatch({ selection: { anchor: range[0], head: range[1] }, scrollIntoView: true });
    view.focus();
    return true;
  }

  //: A CSS property's row, taken: the name, then `: `, then the value list
  //: opened straight away, VS Code's order. Not where a colon already follows.
  function docCssPropertyApply(CM) {
    return (view, completion, from, to) => {
      const colon = /^\s*:/.test(view.state.sliceDoc(to, to + 40));
      const insert = colon ? completion.label : `${completion.label}: `;
      view.dispatch({
        changes: { from, to, insert },
        selection: { anchor: from + insert.length },
        userEvent: "input.complete",
        annotations: CM.autocomplete.pickedCompletion.of(completion),
      });
      if (!colon) CM.autocomplete.startCompletion(view);
    };
  }

  function docCssCompletionSource(CM) {
    if (docCssCompletionCache) return docCssCompletionCache;
    const applyProperty = docCssPropertyApply(CM);
    docCssCompletionCache = (context) => {
      const { state, pos } = context;
      const native = CM.css.cssCompletionSource(context);
      const value = docCssInBlock(CM, state, pos)
        ? docCssValueContext(state.sliceDoc(Math.max(0, pos - 400), pos))
        : null;
      if (value) {
        const table = docCssValueTable(window.EMMET);
        const own = docCssValueOptions(value.property, table);
        //: A property whose values are known gets those and nothing else:
        //: `display: f` offering `fantasy` and `firebrick` is the flat list
        //: this replaces. One that is not known (`width`, a custom property)
        //: keeps the package's list after its own, as a fallback.
        const known = table.has(value.property) || DOC_CSS_COLOR_PROPERTY.test(value.property);
        const seen = new Set(own.map((o) => o.label));
        const rest = known ? [] : (native?.options || []).filter((o) => !seen.has(o.label)).map((o) => ({ ...o, boost: -5 }));
        return {
          from: pos - value.word.length,
          options: [...own.map((o) => ({ ...o, type: "constant" })), ...rest],
          validFor: /^[\w-]*$/,
        };
      }
      if (!native) return null;
      return {
        ...native,
        options: native.options.map((o) => (o.type === "property" ? { ...o, apply: applyProperty } : o)),
      };
    };
    return docCssCompletionCache;
  }

  function docCssSources(CM) {
    if (!docCssSourcesCache) docCssSourcesCache = [docCssCompletionSource(CM), docEmmetSource(CM, "css")];
    return docCssSourcesCache;
  }

  //: Tab: the chosen row when the list is open (the ghost text shows which),
  //: else an Emmet abbreviation, else nothing, so the editor's own Tab
  //: indents. Enter is the list's, in its own keymap, but for `docCompleteEnter`.
  function docCompleteTab(view, CM) {
    const ac = CM.autocomplete;
    if (ac.completionStatus(view.state) === "active" && ac.selectedCompletion(view.state)) {
      return ac.acceptCompletion(view);
    }
    return docEmmetExpandAtCaret(view, CM);
  }

  //: Enter with the list open and the chosen row the very word already typed (`return x` with only `x` listed):
  //: the list closes and Enter is a new line. Taken, it added nothing and the next line typed onto this
  //: one (`return xy = f(1)`, audit 1206 row 5). Any other row, or a snippet, is still the list's.
  function docCompleteEnter(view, CM) {
    const ac = CM.autocomplete;
    const chosen = ac.completionStatus(view.state) === "active" ? ac.selectedCompletion(view.state) : null;
    if (!chosen || chosen.apply) return false;
    const head = view.state.selection.main.head;
    if (view.state.sliceDoc(Math.max(0, head - chosen.label.length), head) !== chosen.label) return false;
    ac.closeCompletion(view);
    return false;
  }

  function docCompleteEnterKeys(CM) {
    return CM.state.Prec.highest(CM.view.keymap.of([{ key: "Enter", run: (view) => docCompleteEnter(view, CM) }]));
  }

  function docGhostPlugin(CM) {
    if (docGhostPluginCache) return docGhostPluginCache;
    const ac = CM.autocomplete;
    docGhostPluginCache = docGhostPlugin.make(CM, (state, ghost) => {
      const range = state.selection.main;
      if (!range.empty || ac.completionStatus(state) !== "active") return null;
      const chosen = ac.selectedCompletion(state);
      if (!chosen) return null;
      const line = state.doc.lineAt(range.head);
      const col = range.head - line.from;
      return ghost(docGhostSuffix(line.text.slice(0, col), line.text.slice(col), chosen.label), range.head);
    });
    return docGhostPluginCache;
  }

  //: The ghost widget and its view plugin, one for the code side above and the prose side (documents-prose.js): `build(state, ghost)`
  //: answers `ghost(text, pos)` or null for nothing, and the plugin rebuilds on every update. One look, the `cm-ghostText` class.
  docGhostPlugin.make = (CM, build) => {
    const { Decoration, ViewPlugin, WidgetType } = CM.view;
    class Ghost extends WidgetType {
      constructor(text) {
        super();
        this.text = text;
      }
      eq(other) {
        return other.text === this.text;
      }
      toDOM() {
        const span = document.createElement("span");
        span.className = "cm-ghostText";
        span.setAttribute("aria-hidden", "true");
        span.textContent = this.text;
        return span;
      }
      ignoreEvent() {
        return true;
      }
    }
    const at = (text, pos) => Decoration.set([Decoration.widget({ widget: new Ghost(text), side: 1 }).range(pos)]);
    const ghost = (text, pos) => (text ? at(text, pos) : null);
    //: **The ghost's place outlives its text while typing runs on** (L342). A ghost that comes or goes
    //: splits or joins the caret's text node, and the engine then puts the DOM selection back with a
    //: forced style and layout (Selection.collapse: about 15 ms of a key at 4x CPU, 11 of the 44 keys
    //: of the typing gate's Source burst). So once a ghost has shown, its place stays as an empty span
    //: (no width, nothing read aloud) while keys keep coming, and the next ghost only changes its
    //: text; a caret moved any other way, or a selection, drops it.
    const typing = (update) => update.docChanged
      ? update.transactions.every((tr) => tr.isUserEvent("input") || tr.isUserEvent("delete"))
      : !update.selectionSet;
    const decorate = (plugin, state, update) => {
      const shown = build(state, ghost);
      const range = state.selection.main;
      if (shown) plugin.slot = range.head;
      else if (plugin.slot !== null && update && range.empty && state.selection.ranges.length === 1 && typing(update)) plugin.slot = range.head;
      else plugin.slot = null;
      return shown || (plugin.slot === null ? Decoration.none : at("", plugin.slot));
    };
    return ViewPlugin.fromClass(
      class {
        constructor(view) {
          this.slot = null;
          this.decorations = decorate(this, view.state, null);
        }
        update(update) {
          this.decorations = decorate(this, update.state, update);
        }
      },
      { decorations: (plugin) => plugin.decorations }
    );
  };

  //: Everything above, for a code document: the list opening as you type,
  //: Emmet where the type has it, the ghost text and Tab.
  //: **Rename the matching tag, as you type** (INBOX 402). A transaction
  //: filter rather than a second dispatch, so the partner's rename rides in
  //: the same transaction as the keystroke: one undo step takes both back.
  //: Only a user's own typing or deleting inside a tag's name is followed, and
  //: in a `.js` file only inside JSX, where the tree says the caret is in a
  //: JSX tag (the matcher reads text, and `a <b` in JavaScript is not a tag).
  const docTagLinkCache = {};

  function docTagLink(CM, syntax) {
    if (docTagLinkCache[syntax]) return docTagLinkCache[syntax];
    docTagLinkCache[syntax] = CM.state.EditorState.transactionFilter.of((tr) => {
      if (!tr.docChanged || !(tr.isUserEvent("input.type") || tr.isUserEvent("delete"))) return tr;
      const E = window.EMMET;
      if (!E) return tr;
      const edits = [];
      tr.changes.iterChanges((fromA, toA, _fromB, _toB, inserted) => edits.push([fromA, toA, inserted.toString()]));
      if (edits.length !== 1) return tr;
      const [fromA, toA, insert] = edits[0];
      const start = tr.startState;
      const line = start.doc.lineAt(fromA);
      //: The cheap test first: the edit touches `<name` or `</name` on its
      //: line. Only then is the whole text handed to the matcher.
      if (!/<\/?[\w:.-]*$/.test(line.text.slice(0, fromA - line.from))) return tr;
      if (syntax === "jsx") {
        let inTag = false;
        for (let node = CM.language.syntaxTree(start).resolveInner(fromA, -1), k = 0; node && k < 4; node = node.parent, k += 1) {
          if (/^JSX(OpenTag|CloseTag)$/.test(node.name)) inTag = true;
        }
        if (!inTag) return tr;
      }
      const partner = docTagRename(E, docStr(start.doc), fromA, toA, insert, syntax !== "html");
      if (!partner) return tr;
      return [tr, { changes: partner, sequential: true }];
    });
    return docTagLinkCache[syntax];
  }

  function docXmlAutoClose(CM) {
    if (docXmlCloseCache) return docXmlCloseCache;
    docXmlCloseCache = CM.view.EditorView.inputHandler.of((view, from, to, text) => {
      if ((text !== ">" && text !== "/") || from !== to || view.state.readOnly) return false;
      const before = view.state.sliceDoc(Math.max(0, from - 20000), from);
      if (text === ">") {
        const name = docXmlOpenedBy(before);
        if (!name) return false;
        view.dispatch({
          changes: { from, insert: `></${name}>` },
          selection: { anchor: from + 1 },
          userEvent: "input.type",
        });
        return true;
      }
      if (!before.endsWith("<")) return false;
      const name = docXmlUnclosed(before.slice(0, -1));
      if (!name) return false;
      view.dispatch({
        changes: { from, insert: `/${name}>` },
        selection: { anchor: from + name.length + 2 },
        userEvent: "input.type",
      });
      return true;
    });
    return docXmlCloseCache;
  }

  //: **Colour swatches** (INBOX 402), VS Code's colour decorators: a small
  //: square before each colour in a CSS value (a hex, `rgb()`, `hsl()` and
  //: their alpha forms, a named colour), in the colour itself, and a click on
  //: it opens the browser's own colour picker. From the tree, so only real
  //: values get one (a colour word in a comment or a selector does not), and
  //: only over the visible lines. HTML's `<style>` is the same CSS tree.
  function docColorAt(view, swatch, from, to) {
    const original = view.state.sliceDoc(from, to);
    const probe = document.createElement("span");
    probe.style.color = original;
    document.body.appendChild(probe);
    const hex = docRgbToHex(getComputedStyle(probe).color) || "#000000";
    probe.remove();
    const input = document.createElement("input");
    input.type = "color";
    input.value = hex;
    input.className = "doc-color-input";
    input.setAttribute("aria-label", "Pick a colour");
    //: Where the swatch is, because the picker opens beside its input; not
    //: seen and not in the way. Set as properties: the CSP refuses `style=`.
    const box = swatch.getBoundingClientRect();
    Object.assign(input.style, {
      position: "fixed", left: `${box.left}px`, top: `${box.bottom}px`,
      width: "1px", height: "1px", opacity: "0", border: "0", padding: "0",
    });
    document.body.appendChild(input);
    let range = { from, to };
    input.addEventListener("input", () => {
      const text = docCssColorFormat(view.state.sliceDoc(range.from, range.to), input.value);
      view.dispatch({ changes: { from: range.from, to: range.to, insert: text }, userEvent: "input.color" });
      range = { from: range.from, to: range.from + text.length };
      markDocDirty();
    });
    const done = () => input.remove();
    input.addEventListener("change", done);
    input.addEventListener("blur", done);
    try {
      input.showPicker();
    } catch {
      input.click();
    }
    return input;
  }

  function docColorSwatches(CM) {
    if (docColorPluginCache) return docColorPluginCache;
    const { Decoration, ViewPlugin, WidgetType } = CM.view;
    class Swatch extends WidgetType {
      constructor(color, from, to) {
        super();
        this.color = color;
        this.from = from;
        this.to = to;
      }
      eq(other) {
        return other.color === this.color && other.from === this.from;
      }
      toDOM(view) {
        const el = document.createElement("span");
        el.className = "cm-color-swatch";
        el.setAttribute("role", "button");
        el.setAttribute("aria-label", `Pick a colour for ${this.color}`);
        el.title = "Pick a colour";
        el.style.backgroundColor = this.color;
        el.addEventListener("mousedown", (event) => {
          event.preventDefault();
          docColorAt(view, el, this.from, this.to);
        });
        return el;
      }
      ignoreEvent() {
        return true;
      }
    }
    const named = new Set(DOC_CSS_COLORS.filter((c) => c !== "transparent" && c !== "currentcolor"));
    const build = (view) => {
      const found = [];
      const { state } = view;
      for (const { from, to } of view.visibleRanges) {
        CM.language.syntaxTree(state).iterate({
          from,
          to,
          enter: (node) => {
            if (node.name === "CallExpression") {
              const callee = node.node.getChild("Callee");
              const name = callee ? state.sliceDoc(callee.from, callee.to) : "";
              if (!/^(rgba?|hsla?|hwb|lab|lch|oklab|oklch)$/i.test(name)) return;
            } else if (node.name === "ValueName") {
              if (!named.has(state.sliceDoc(node.from, node.to).toLowerCase())) return;
            } else if (node.name !== "ColorLiteral") return;
            const text = state.sliceDoc(node.from, node.to);
            if (typeof CSS !== "undefined" && !CSS.supports("color", text)) return false;
            found.push(Decoration.widget({ widget: new Swatch(text, node.from, node.to), side: -1 }).range(node.from));
            return false;
          },
        });
      }
      return Decoration.set(found, true);
    };
    docColorPluginCache = ViewPlugin.fromClass(
      class {
        constructor(view) {
          this.decorations = build(view);
        }
        update(update) {
          if (update.docChanged || update.viewportChanged || CM.language.syntaxTree(update.startState) !== CM.language.syntaxTree(update.state)) {
            this.decorations = build(update.view);
          }
        }
      },
      { decorations: (plugin) => plugin.decorations }
    );
    return docColorPluginCache;
  }

  function docHoverDocs(CM) {
    if (docHoverDocsCache) return docHoverDocsCache;
    docHoverDocsCache = CM.view.hoverTooltip((view, pos, side) => {
      if (docFileType().ext === "py") return docPyHover(CM, view, pos, side);
      const node = CM.language.syntaxTree(view.state).resolveInner(pos, side);
      const kind = { PropertyName: "css", TagName: "html", AttributeName: "attr" }[node.name];
      if (!kind) return null;
      const name = view.state.sliceDoc(node.from, node.to);
      const line = docHoverLine(kind, name, docCssValueTable(window.EMMET));
      if (!line) return null;
      return docHoverDocs.card(node, kind === "html" ? `<${name}>` : name, line.split("\n").map((part) => [part.startsWith("Values:") ? "cm-hover-doc-values" : "cm-hover-doc-line", part]));
    });
    return docHoverDocsCache;
  }

  //: The hover card both the CSS/HTML hover above and the Python one below draw: `lines` are [class, text] pairs under the head.
  docHoverDocs.card = (node, head, lines) => ({
    pos: node.from,
    end: node.to,
    above: true,
    create: () => {
      const dom = document.createElement("div");
      dom.className = "cm-hover-doc";
      const code = document.createElement("code");
      code.textContent = head;
      dom.appendChild(code);
      for (const [className, text] of lines) {
        const row = document.createElement("div");
        row.className = className;
        row.textContent = text;
        dom.appendChild(row);
      }
      return { dom };
    },
  });

  //: A standard library name under the pointer in a Python file (`math.sqrt`,
  //: OPEN 1070): its signature and its doc's first line, the signature help
  //: VS Code's hover gives. Only once the table has been fetched (the first
  //: completion after a dot fetches it), so a hover never waits on a request.
  async function docPyHover(CM, view, pos, side) {
    const node = CM.language.syntaxTree(view.state).resolveInner(pos, side);
    if (node.name !== "PropertyName" || node.parent?.name !== "MemberExpression") return null;
    const dotted = view.state.sliceDoc(node.parent.from, node.from).replace(/\.\s*$/, "").replace(/\s+/g, "");
    if (!/^[A-Za-z_][\w.]*$/.test(dotted)) return null;
    const rows = docPyStdlibRows(await docPyStdlibTable(), docPyImports(docStr(view.state.doc)), dotted);
    const name = view.state.sliceDoc(node.from, node.to);
    const row = rows?.find((r) => r[0] === name);
    if (!row) return null;
    return docHoverDocs.card(node, row[2] || `${dotted}.${name}`, row[3] ? [["cm-hover-doc-line", row[3]]] : []);
  }

  //: **Indentation guides** (INBOX 402): a hairline at each indent step of a
  //: line's leading whitespace, VS Code's guides. A guide sits exactly where
  //: its step starts whatever the face (the code face's space is not its `ch`,
  //: measured: 5.1px against 10.2px, so a background stepped in `ch` drifted
  //: a guide per level): the step is a fixed 2em of spaces (below) or a tab's
  //: width, both known to the stylesheet. The line draws them all (INBOX
  //: 1562, below). Quiet on purpose: `--border`, the hairline the app uses
  //: everywhere.
  const docIndentGuideCache = new Map();

  //: The steps of a line's leading whitespace, as `[from, to]` columns: each
  //: tab, and each full run of `unit` spaces; a short run left over is not a
  //: step and gets no guide.
  function docIndentSteps(lead, unit) {
    const steps = [];
    const size = unit === "\t" ? 4 : Math.max(1, unit.length);
    let col = 0;
    while (col < lead.length) {
      if (lead[col] === "\t") {
        steps.push([col, col + 1]);
        col += 1;
        continue;
      }
      let run = 0;
      while (col + run < lead.length && lead[col + run] === " " && run < size) run += 1;
      if (run < size) break;
      steps.push([col, col + run]);
      col += run;
    }
    return steps;
  }

  function docIndentGuides(CM, unit) {
    if (docIndentGuideCache.has(unit)) return docIndentGuideCache.get(unit);
    const { Decoration, ViewPlugin } = CM.view;
    //: **Every step is drawn one fixed width, 2em, whatever the file's unit**
    //: (the owner, 2026-09-24, INBOX 409: "the degree of indenting is shallow,
    //: I think it should be more prominent", on a two-space .json). The code
    //: face is proportional, so a space is narrow: measured, four spaces drew
    //: 2.6 character widths and two drew 1.3. The file keeps its own spaces;
    //: only their drawn width changes, by letter-spacing on the step this
    //: plugin already marks (`calc(2em / N - space)`, the space measured from
    //: the editor's own font below). CodeMirror reads the caret from the DOM,
    //: so clicks and arrows land where the text is drawn. Tabs are left as
    //: they are.
    const size = unit === "\t" ? 0 : Math.max(1, Math.min(8, unit.length));
    const mark = size ? Decoration.mark({ class: `cm-indent-w${size}` }) : null;
    //: **The guides are drawn by the line, not by the whitespace** (INBOX 1562:
    //: "indentation lines arent a single line and are instead individual
    //: separate lines on each row"). A mark is an inline box: its background
    //: is as tall as the font's content area, not the line, so every row's
    //: guide stopped short of the next (76 of 188 pixel rows empty down one
    //: guide, measured) and a blank or wrapped row had none at all. The line
    //: element is the whole row box, wrapped rows included, so its background
    //: is one rule, and a blank line takes the shallower of its neighbours'
    //: depths so the rule runs through it.
    const levels = docIndentGuides.levels;
    const lineMark = Array.from({ length: levels + 1 }, (_, n) =>
      n ? Decoration.line({ class: `cm-indent-lines cm-indent-${size ? "spaces" : "tabs"} cm-indent-n${n}` }) : null
    );
    //: The space's width is the face's, so it is measured when the face
    //: changes, not on every geometry change (a key that adds a line is one;
    //: 173 ms of a 20-key run at 4x, audit 1031 CE3).
    const spaceFont = (view) => getComputedStyle(view.contentDOM).font;
    //: The editor's own character and line sizes say the face moved without a style read
    //: (the read was 178 ms of 20 wheel turns at 4x in a 20,000-line file, audit 1206 row 7).
    const faceKey = (view) => `${view.defaultCharacterWidth}|${view.defaultLineHeight}`;
    const measureSpace = (view, font) => {
      const keys = (docIndentGuides.keys ||= new WeakMap());
      const key = faceKey(view);
      if (font === undefined && keys.get(view.contentDOM) === key) return;
      keys.set(view.contentDOM, key);
      font ??= spaceFont(view);
      const seen = (docIndentGuides.fonts ||= new WeakMap());
      if (seen.get(view.contentDOM) === font) return;
      seen.set(view.contentDOM, font);
      const ctx = (docIndentGuides.canvas ||= document.createElement("canvas")).getContext("2d");
      ctx.font = font;
      view.contentDOM.style.setProperty("--doc-space-w", `${ctx.measureText(" ").width}px`);
    };
    const build = (view) => {
      const found = [];
      const doc = view.state.doc;
      for (const { from, to } of view.visibleRanges) {
        //: A blank line at the edge of the view reads past it for its neighbours.
        const first = Math.max(1, doc.lineAt(from).number - docIndentGuides.reach);
        const last = Math.min(doc.lines, doc.lineAt(to).number + docIndentGuides.reach);
        const texts = [];
        for (let n = first; n <= last; n += 1) texts.push(doc.line(n).text);
        const depths = docIndentGuides.depths(texts, unit);
        for (let pos = from; pos <= to; ) {
          const line = doc.lineAt(pos);
          const depth = depths[line.number - first];
          if (depth) found.push(lineMark[Math.min(depth, levels)].range(line.from));
          if (mark) {
            const lead = /^[ \t]*/.exec(line.text)[0];
            for (const [a, b] of docIndentSteps(lead, unit)) found.push(mark.range(line.from + a, line.from + b));
          }
          pos = line.to + 1;
        }
      }
      return Decoration.set(found, true);
    };
    const plugin = ViewPlugin.fromClass(
      class {
        constructor(view) {
          //: In the editor's own read phase, not here (INBOX 1530 c): the
          //: constructor runs inside the open, after it has written, so the font
          //: read forced the page's style (6 to 17 ms of `openDoc`).
          view.requestMeasure({ key: measureSpace, read: spaceFont, write: (font, v) => measureSpace(v, font) });
          view.contentDOM.style.setProperty("--doc-tabs", String(view.state.tabSize));
          this.decorations = build(view);
        }
        update(update) {
          update.view.contentDOM.style.setProperty("--doc-tabs", String(update.state.tabSize));
          if (update.geometryChanged) measureSpace(update.view);
          if (update.docChanged || update.viewportChanged) this.decorations = build(update.view);
        }
      },
      { decorations: (p) => p.decorations }
    );
    docIndentGuideCache.set(unit, plugin);
    return plugin;
  }

  //: The deepest guide drawn (one stylesheet class each, `docCmTheme`), and how
  //: many lines past the view a blank line reads for the code around it.
  docIndentGuides.levels = 24;

  docIndentGuides.reach = 200;

  //: Each line's guide depth in whole steps, from the lines' texts: a code line's
  //: own steps (0 when its leading whitespace mixes tabs and spaces, which the
  //: editor flags separately), and a blank line the shallower of the code lines
  //: on either side, so the rule runs through it (0 with none on a side).
  docIndentGuides.depths = (texts, unit) => {
    const spaces = unit !== "\t";
    const own = texts.map((text) => {
      if (!/\S/.test(text)) return null;
      const lead = /^[ \t]*/.exec(text)[0];
      const steps = docIndentSteps(lead, unit);
      if (!steps.length) return 0;
      const stepped = lead.slice(0, steps[steps.length - 1][1]);
      return (spaces ? !stepped.includes("\t") : !stepped.includes(" ")) ? steps.length : 0;
    });
    const before = [];
    let seen = 0;
    for (let i = 0; i < own.length; i += 1) {
      if (own[i] !== null) seen = own[i];
      before[i] = seen;
    }
    const out = [];
    seen = 0;
    for (let i = own.length - 1; i >= 0; i -= 1) {
      if (own[i] !== null) seen = own[i];
      out[i] = own[i] === null ? Math.min(before[i], seen) : own[i];
    }
    return out;
  };

  //: **Bracket pair colours** (INBOX 402): `()`, `[]` and `{}` coloured by how
  //: deep they sit, three tones in turn, VS Code's colouriser. A bracket inside
  //: a string, a comment, a regular expression or HTML's text is not a bracket
  //: and is left alone: the tree says which, for the full grammars and for the
  //: stream modes alike (their tokens are named `string` and `comment`). The
  //: depth is counted from the top of the file to the end of what is shown, so
  //: it is right wherever the view scrolls to; past the checker's own size cap
  //: it is not worth a keystroke and nothing is coloured.
  //: How far above a change or the last tree's end a rescan starts (a node closed early ends inside it).
  const DOC_BRACKET_REPARSE = 512;
  const DOC_BRACKET_NOT_CODE = /String|string|Comment|comment|RegExp|regexp|^Text$|AttributeValue|^Escape$|^meta$/;

  //: `[position, depth]` for each bracket of `text` from `start` on, the depth
  //: counted from the top; `inCode(i)` says whether position `i` is code. `base`
  //: is where `text` begins in the document and `depth0` the depth there, so a
  //: scan resumes where the last one stopped (the result's `depth` is the depth
  //: it ended at).
  function docBracketDepths(text, start, inCode, base = 0, depth0 = 0) {
    const found = [];
    let depth = depth0;
    for (let i = 0; i < text.length; i += 1) {
      const open = "([{".indexOf(text[i]);
      const close = open < 0 ? ")]}".indexOf(text[i]) : -1;
      if (open < 0 && close < 0) continue;
      if (!inCode(base + i)) continue;
      if (close >= 0) depth = Math.max(0, depth - 1);
      //: The third field is the depth after the bracket, where a scan cut here resumes (`docBracketCut`).
      if (base + i >= start) found.push([base + i, depth, depth + (open >= 0 ? 1 : 0)]);
      if (open >= 0) depth += 1;
    }
    found.depth = depth;
    return found;
  }

  //: Every bracket from the top to `end`, kept for one document and parse: a
  //: scroll asks for more of the same file, so it counts only the text past
  //: where the last scan stopped (a 20,000-line file scrolled was a scan from
  //: offset 0 per frame, 311 ms of 461 at 4x, audit 1206 row 7). `cache` is
  //: `{doc, upto, depth, found}`; the result is the brackets in `[from, end)`. A new
  //: document or parse is the caller's to say, by `docBracketCut` at the first place it may differ.
  function docBracketScan(cache, state, from, end, tree) {
    if (cache.doc !== state.doc) Object.assign(cache, { doc: state.doc, upto: 0, depth: 0, found: [] });
    if (end > cache.upto) {
      const inCode = (i) => !DOC_BRACKET_NOT_CODE.test(tree.resolveInner(i, 1).name);
      const more = docBracketDepths(state.sliceDoc(cache.upto, end), 0, inCode, cache.upto, cache.depth);
      cache.found.push(...more);
      Object.assign(cache, { upto: end, depth: more.depth });
    }
    return cache.found.filter(([i]) => i >= from && i < end);
  }

  //: **Keeps the scan above `pos` and resumes from there** (L-documents-213: a key in a 465,000-character
  //: file rescanned from offset 0 on a timer that dispatched a second update). Text above an edit, and
  //: above where the last parse reached, reads as it did; `doc` is the document they now belong to.
  function docBracketCut(cache, pos, doc) {
    const found = cache.found || [];
    let [lo, hi] = [0, found.length];
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (found[mid][0] < pos) lo = mid + 1;
      else hi = mid;
    }
    found.length = lo;
    const last = found[lo - 1];
    Object.assign(cache, { doc, found, upto: last ? last[0] + 1 : 0, depth: last ? last[2] : 0 });
  }

  function docBracketColours(CM) {
    if (docBracketColourCache) return docBracketColourCache;
    const { Decoration, ViewPlugin } = CM.view;
    const marks = [0, 1, 2].map((k) => Decoration.mark({ class: `cm-bracket-${k}` }));
    const build = (view, cache) => {
      const ranges = view.visibleRanges;
      if (!ranges.length) return Decoration.none;
      const end = ranges[ranges.length - 1].to;
      if (end > DOC_CHECK_MAX_CHARS) return Decoration.none;
      const found = docBracketScan(cache, view.state, ranges[0].from, end, CM.language.syntaxTree(view.state));
      return Decoration.set(found.map(([i, depth]) => marks[depth % 3].range(i, i + 1)));
    };
    //: **Counted on from the change, in the update** (audit 1031 CE3's 200 ms timer `dispatch` was a
    //: second whole update after every key and parse step, L-documents-213). An edit keeps every bracket
    //: above it, a parse step every one above the last tree's end, less `DOC_BRACKET_REPARSE`.
    docBracketColourCache = ViewPlugin.fromClass(
      class DocBracketColours {
        constructor(view) {
          this.scanned = {};
          this.decorations = build(view, this.scanned);
        }
        update(update) {
          const before = CM.language.syntaxTree(update.startState);
          const moved = before !== CM.language.syntaxTree(update.state);
          if (update.docChanged || moved) {
            let cut = moved ? before.length - DOC_BRACKET_REPARSE : Infinity;
            update.changes.iterChangedRanges((fromA) => (cut = Math.min(cut, fromA - DOC_BRACKET_REPARSE)));
            docBracketCut(this.scanned, Math.max(0, cut), update.state.doc);
          }
          if (update.docChanged || moved || update.viewportChanged) this.decorations = build(update.view, this.scanned);
        }
      },
      { decorations: (p) => p.decorations }
    );
    return docBracketColourCache;
  }

  //: **A code file's symbols, as the outline's headings** (INBOX 402, VS
  //: Code's outline and breadcrumbs): its functions, classes and methods (and
  //: a TypeScript file's interfaces, types and enums, a CSS file's rules and
  //: at-rules), in the shape `docScanHeadings` gives a markdown file's
  //: headings, `{ line, text, level }`, so the outline panel, its filter, its
  //: current-row mark and the breadcrumb all read them unchanged. `level` is
  //: the nesting: a method sits under its class. From the Lezer tree, so a
  //: word in a string or a comment is never a symbol. `symbol: true` marks
  //: the rows the outline must not offer to move: a heading's section is a
  //: run of lines, a function is not.
  const DOC_SYMBOL_EXTS = new Set(["js", "ts", "py", "css"]);

  //: The file's whole surface: what documents-code.js, the IDE, the theme and the commands call.
  Object.assign(window, {
    DOC_BRACKET_NOT_CODE, DOC_SYMBOL_EXTS, docBracketColours, docColorSwatches, docCompleteEnterKeys, docCompleteTab, docCssSources, docEmmetBalance, docEmmetSource, docEmmetSourceCache, docEmmetWrap, docGhostPlugin, docHoverDocs, docIndentGuides, docTagLink, docXmlAutoClose,
  });
})();
