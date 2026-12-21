// documents-cm-theme.js: `docCmTheme`, every CodeMirror rule that dresses the
// editor from the app's own tokens (split out of documents-cm.js, audit 160 D23).
//
// The gutter, the finding underlines, the linter and completion lists, the
// search panel. **Loaded in the Library bundle, before documents.js**: the top
// level is one function declaration and reads nothing; documents.js calls it
// from `docCmExtensions` and on a theme change, after the bundle.

(() => {
  // The table filter chip and the finding underlines, split out so docCmTheme
  // stays under the function-size cap; merged at the end of the spec.
  const DOC_CM_TAIL_RULES = {
    //: Superscript, subscript and underline as the Read view's tags draw them. `lineHeight: 0` so a raised run does not grow its line.
    ".cm-md-sup, .cm-md-sub": { fontSize: "0.75em", lineHeight: "0" },
    ".cm-md-sup": { verticalAlign: "super" },
    ".cm-md-sub": { verticalAlign: "sub" },
    ".cm-md-u": { textDecoration: "underline" },
    //: The filter chip sits left of the menu on the header row, out of the
    //: grid's flow like the menu itself.
    ".cm-md-table-filter": {
      position: "absolute",
      right: "calc(1.75rem + var(--space-2))",
      top: "calc(50% - 0.75rem)",
      maxWidth: "min(18rem, 40vw)",
      height: "1.5rem",
      minHeight: "0",
      padding: "0 var(--space-2)",
      overflow: "hidden",
      textOverflow: "ellipsis",
      whiteSpace: "nowrap",
    },

    //: --- the prose findings ---------------------------------------------
    //: Three shapes, one per kind of claim. Wavy for a spelling
    //: the checker is sure about, wavy in the accent for a style note,
    //: dotted for a repeated word: three, because three is what a reader can
    //: decode at a glance from the shape of a line.
    ".cm-finding": {
      textDecorationSkipInk: "none",
      textUnderlineOffset: "0.18em",
      cursor: "pointer",
    },
    //: **The hover, which was the one surface in this feature with none.**
    //: Four things draw a finding (the underline, the word menu, the panel,
    //: the dictionary) and three of them answered the pointer; the underline
    //: offered `cursor: pointer` and nothing else, so the only way to learn
    //: that a squiggle is pressable was to press it.
    //:
    //: A tint rather than a thicker line: the three kinds are told apart by
    //: the *shape* of their underline (wavy, wavy, dotted), and thickening
    //: one on hover moves it towards another kind's shape. A ground behind
    //: the word says "this is one object" without touching the mark that
    //: says which kind it is, and it is the same thing `.menu-item:hover`
    //: does one surface over.
    //:
    //: 12% of the kind's own colour, mixed against the page rather than
    //: stated as an alpha, so it composes on the editor's ground in either
    //: theme and follows `[data-contrast="on"]`'s redefinitions of
    //: `--error`, `--accent` and `--muted` without a branch of its own.
    //: Measured light and dark in `prosepanel.js`.
    ".cm-finding-spelling:hover": {
      backgroundColor: "color-mix(in srgb, var(--error) 12%, transparent)",
      borderRadius: "3px",
    },
    ".cm-finding-style:hover": {
      backgroundColor: "color-mix(in srgb, var(--accent) 12%, transparent)",
      borderRadius: "3px",
    },
    ".cm-finding-repeat:hover": {
      backgroundColor: "color-mix(in srgb, var(--muted) 12%, transparent)",
      borderRadius: "3px",
    },
    ".cm-finding-grammar:hover": {
      backgroundColor: "color-mix(in srgb, var(--warn) 14%, transparent)",
      borderRadius: "3px",
    },
    ".cm-finding-ai:hover": {
      backgroundColor: "color-mix(in srgb, var(--accent) 12%, transparent)",
      borderRadius: "3px",
    },
    ".cm-finding-claim:hover": {
      backgroundColor: "color-mix(in srgb, var(--warn) 14%, transparent)",
      borderRadius: "3px",
    },
    ".cm-finding-access:hover": {
      backgroundColor: "color-mix(in srgb, var(--accent) 12%, transparent)",
      borderRadius: "3px",
    },
    ".cm-finding-link:hover": {
      backgroundColor: "color-mix(in srgb, var(--accent) 12%, transparent)",
      borderRadius: "3px",
    },
    ".cm-finding-spelling": {
      textDecoration: "underline wavy",
      textDecorationColor: "color-mix(in srgb, var(--error) 80%, transparent)",
    },
    ".cm-finding-style": {
      textDecoration: "underline wavy",
      textDecorationColor: "color-mix(in srgb, var(--accent) 80%, transparent)",
    },
    ".cm-finding-repeat": {
      textDecoration: "underline dotted",
      textDecorationThickness: "2px",
      textDecorationColor: "var(--muted)",
    },
    //: Grammar (Harper, INBOX 401): a double line, the shape Word gives
    //: grammar, in the warning ink, so it reads as neither a typo (wavy
    //: red) nor a style note (wavy accent).
    ".cm-finding-grammar": {
      textDecoration: "underline double",
      textDecorationColor: "var(--warn)",
    },
    //: Accessibility (INBOX 404): dashed, the one line shape left, in the
    //: accent, because it is about structure rather than a mistake.
    //: Check with AI (INBOX 410): dotted accent, a lighter mark than the
    //: style note's wavy accent, because a model's reading is a suggestion
    //: to consider rather than a rule broken.
    ".cm-finding-ai": {
      textDecoration: "underline dotted",
      textDecorationThickness: "2px",
      textDecorationColor: "color-mix(in srgb, var(--accent) 80%, transparent)",
    },
    //: A claim no note backs (Phase G): dotted in the warning ink, the model's
    //: dotted shape but not its accent, because it is about the notebook.
    ".cm-finding-claim": {
      textDecoration: "underline dotted",
      textDecorationThickness: "2px",
      textDecorationColor: "var(--warn)",
    },
    //: A claim a note supports: a thin quiet line, marked but not a warning.
    ".cm-finding-backed": {
      textDecoration: "underline solid",
      textDecorationThickness: "1px",
      textDecorationColor: "color-mix(in srgb, var(--muted) 60%, transparent)",
    },
    ".cm-finding-access": {
      textDecoration: "underline dashed",
      textDecorationThickness: "2px",
      textDecorationColor: "color-mix(in srgb, var(--accent) 80%, transparent)",
    },
    //: A link offer (VC5): a plain thin underline in the accent, the line a
    //: link wears, because this is where one could be, not a mistake.
    ".cm-finding-link": {
      textDecoration: "underline solid",
      textDecorationThickness: "1px",
      textUnderlineOffset: "3px",
      textDecorationColor: "color-mix(in srgb, var(--accent) 80%, transparent)",
    },
  };

  //: The table grid rules (the markdown table as a CSS grid over the line), split out so docCmTheme stays
  //: under the function-size cap. A function, not a const: docTableGridRules is in documents-cm-load.js, which loads after this file.
  function docCmTableRules() {
  return {
    //: --- tables ---------------------------------------------------------
    //: **A grid over the line, not a `<table>` widget.** Replacing the block
    //: with a rendered table is what every "table editor" in a markdown app
    //: does and it is what forces them to have a serialiser, which is what
    //: loses the author's own whitespace (PLAN D4's gate, and the long
    //: comment on the model at the top of this file). Here the pipes are
    //: hidden like every other marker in this view and each cell is a mark,
    //: so `display: grid` on the line turns those marks into the columns:
    //: the text on screen is still the text in the file, at the same
    //: offsets, and the caret walks it normally.
    //:
    //: `minmax(0, 1fr)` rather than `1fr`, because a grid column's implicit
    //: minimum is its content's min-content width, so one long unbroken word
    //: in a cell would push the table wider than the editor instead of
    //: wrapping.
    ".cm-md-table": {
      display: "grid",
      "--doc-table-col-min": "6em",
      borderLeft: "1px solid var(--border)",
      //: The cell menu is positioned against whichever row it is on.
      position: "relative",
    },
    //: Past `DOC_TABLE_GRID_MAX` columns there is no class to place the
    //: cells with, so the line falls back to what it did before them. It is
    //: the worse rendering (every zero-width child behind a hidden pipe
    //: takes a track of its own), and it is a table no editor this wide can
    //: show usefully in any case.
    ".cm-md-table-wide": {
      gridAutoFlow: "column",
      gridAutoColumns: "minmax(var(--doc-table-col-min), 1fr)",
    },
    ...docTableGridRules(),
    ".cm-md-table-head": {
      fontWeight: "650",
      backgroundColor: "var(--field-inset)",
      borderTop: "1px solid var(--border)",
      //: The cell menu is positioned against this line.
      position: "relative",
    },
    //: The rendered view's own cell inset (`.md-table td`: 0.4rem by
    //: 0.6rem), where this was 0.05em by 0.5em and a row of words sat
    //: against the rules above and below it (17c, measured in
    //: `scratchpad/ui-sweeps/docblocks17c.js`).
    ".cm-md-td": {
      padding: "var(--space-2) var(--space-4)",
      borderRight: "1px solid var(--border)",
      borderBottom: "1px solid var(--border)",
    },
    //: The cell the caret is in: a ring inside the cell, so it moves no
    //: rule and changes no column width, and a faint ground that sits
    //: under a selection rather than hiding it.
    ".cm-md-td-active": {
      boxShadow: "inset 0 0 0 2px var(--accent)",
      backgroundColor: "color-mix(in srgb, var(--accent) 6%, transparent)",
      borderRadius: "var(--radius-sm, 6px)",
    },
    //: A selection or find match wraps the cell spans of the grid row in a span of its own, which then takes a grid track and pushed the
    //: header to 142px beside 37px rows (L-documents-1354); the wrapper steps out of the layout and the cells keep their own marks.
    ".cm-md-table :is(.cm-selectionMatch, .cm-searchMatch)": { display: "contents" },
    ".cm-md-table .cm-md-td-last": {
      paddingRight: "calc(var(--space-4) + 1.75rem)",
    },
    //: Room for the filter chip beside the menu, so it never covers the header's last word.
    ".cm-md-table .cm-md-td-filtered": { paddingRight: "calc(var(--space-4) + 1.75rem + 9rem)" },
    ".cm-md-td-left": { textAlign: "left" },
    ".cm-md-td-center": { textAlign: "center" },
    ".cm-md-td-right": { textAlign: "right" },
    //: The delimiter row is the header's underline, and the header's cells
    //: already draw that. With its own text hidden it would otherwise leave
    //: a blank line through the middle of the table; it comes back to full
    //: height the moment the caret arrives on it, which is the rule `---`
    //: has followed here since Phase 2.
    ".cm-md-table-rule": { height: "0", overflow: "hidden" },
    //: A frontmatter line, hidden the same way and for the same reason: the
    //: properties panel above the editor is where it is read and written.
    //: `border: 0` as well as the height, and it is measured: the opening
    //: fence is also a `---`, so it carries `.cm-md-rule`'s bottom border,
    //: and a zero-high line with a border is a 1px line across the top of
    //: the document.
    ".cm-md-frontmatter": { height: "0", overflow: "hidden", border: "0" },
    //: Out of the grid's flow, or the menu would be a column of its own and
    //: every cell in the table would narrow to make room for it.
    //: Centred on its row, which is now any row (the menu follows the
    //: caret): pinned to the top it sat 5px high on a one-line row.
    ".cm-md-table-menu": {
      position: "absolute",
      right: "2px",
      top: "calc(50% - 0.875rem)",
      opacity: "0.7",
    },
    ".cm-md-table-menu:hover, .cm-md-table-menu:focus-within": { opacity: "1" },
    //: A filtered row is out of the grid, not blank. Two classes beat the
    //: line's `display: grid`.
    ".cm-md-table.cm-md-row-hidden": { display: "none" },
    //: A formula's result reads as a computed value, not typed text.
    ".cm-md-td-calc": { fontVariantNumeric: "tabular-nums", fontStyle: "italic" },
  };
  }

  //: **One theme per mode** (L-world-class-890): `EditorView.theme` mounts a
  //: new style module each call and CodeMirror keeps every module it has
  //: mounted, so building one per editor kept about 90KB of rules for every
  //: note opened (a ten-minute loop grew the heap 0.5MB a minute). The
  //: rules read only the mode and the guide count, so those are the key.
  const kept = new Map();
  function docCmThemeKept(CM) {
    const key = `${document.documentElement.dataset.mode === "dark"}:${docIndentGuides.levels}`;
    if (kept.get(CM)?.key !== key) kept.set(CM, { key, theme: docCmTheme(CM) });
    return kept.get(CM).theme;
  }
  //: **The empty page's words, on a layer, not in the line** (L-ui-modernisation-281, the owner on
  //: Capture: "the caret is 3 lines tall"). A native caret is as tall as its line box, and
  //: `CM.view.placeholder` is a widget inside the empty line: in the line's flow it made the line,
  //: and the caret, as tall as its wrapped lines (71px against 24px, measured). Absolute held only
  //: while the theme rule did; here the line keeps only its `<br>`, whatever styles the words.
  //: Drawn behind the text where the first line's text starts, in the line's own type.
  function docCmPlaceholder(CM, text) {
    const mark = (at) => ({
      ...at,
      eq: (other) => ["left", "top", "width", "font"].every((key) => other[key] === at[key]),
      draw() {
        const el = document.createElement("div");
        el.className = "cm-placeholder";
        el.setAttribute("aria-hidden", "true");
        el.textContent = text;
        Object.assign(el.style, { left: `${at.left}px`, top: `${at.top}px`, width: `${at.width}px` }, at.type);
        return el;
      },
    });
    return [
      CM.view.layer({
        above: false,
        update: (update) => update.docChanged || update.geometryChanged || update.viewportChanged,
        markers(view) {
          const line = view.contentDOM.firstChild;
          if (!text || view.state.doc.length || !line) return [];
          const box = view.scrollDOM.getBoundingClientRect();
          const rect = line.getBoundingClientRect();
          const style = getComputedStyle(line);
          const pad = (side) => parseFloat(style[side]) || 0;
          const type = { fontFamily: style.fontFamily, fontSize: style.fontSize, fontWeight: style.fontWeight, lineHeight: style.lineHeight, letterSpacing: style.letterSpacing };
          return [mark({
            left: (rect.left - (box.left - view.scrollDOM.scrollLeft * view.scaleX)) / view.scaleX + pad("paddingLeft"),
            top: (rect.top - (box.top - view.scrollDOM.scrollTop * view.scaleY)) / view.scaleY,
            width: Math.max(0, rect.width / view.scaleX - pad("paddingLeft") - pad("paddingRight")),
            font: Object.values(type).join("|"),
            type,
          })];
        },
      }),
      text ? CM.view.EditorView.contentAttributes.of({ "aria-placeholder": text }) : [],
    ];
  }
  //: The editor frame: colours, scroller, gutters, active line, search matches. Split out of docCmTheme by job.
  function docCmChromeRules() {
    return {
      "&": {
        color: "var(--text)",
        backgroundColor: "transparent",
        height: "100%",
      },
      "&.cm-focused": { outline: "none" },
      ".cm-scroller": {
        fontFamily: "var(--ui-font, system-ui, -apple-system, 'Segoe UI', sans-serif)",
        lineHeight: "1.6",
        overflow: "auto",
      },
      //: The tail padding is not decoration: without it the last line of a
      //: document sits against the bottom of the pane and you write the end
      //: of a chapter at the very edge of the screen. Every editor this app
      //: is compared to scrolls past the end, for that reason.
      ".cm-content": {
        caretColor: "var(--text)",
        padding: "var(--space-4) var(--space-4) 40vh",
      },
      ".cm-line": { padding: "0" },
      ".cm-cursor, .cm-dropCursor": { borderLeftColor: "var(--text)" },
      //: The drawn layer's focused rule must out-rank the library's own
      //: (6 classes) or it paints its fixed lavender, not the accent (L342:
      //: the native selection now shows while focused, so the two must agree).
      "&.cm-editor.cm-focused > .cm-scroller > .cm-selectionLayer .cm-selectionBackground, .cm-selectionBackground, .cm-content ::selection": {
        backgroundColor: "var(--accent-soft)",
      },
      ".cm-gutters": {
        backgroundColor: "transparent",
        color: "var(--muted)",
        border: "none",
      },
      //: The fold lane is a line tall and centred in itself, so an arrow lines
      //: up with the number beside it and with the text it folds. Without the
      //: explicit `lineHeight` the marker inherits the gutter's own, which is
      //: not the editor's line height, and every arrow sits a little high.
      //: A press target of the app's own floor, not a 16px sliver (L-documents-2047).
      ".cm-foldGutter": { width: "var(--target-min)" },
      ".cm-foldGutter .cm-gutterElement": {
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "0",
        lineHeight: "inherit",
        cursor: "pointer",
      },
      ".cm-fold-caret": {
        fontSize: "0.85em",
        lineHeight: "1",
        color: "var(--muted)",
      },
      ".cm-gutterElement:hover .cm-fold-caret": { color: "var(--text)" },
      //: **The numbers** (INBOX 590, the owner: "cleaner and more modern and
      //: professional"): a size under the text's, figures of one width so 9
      //: and 10 end on the same edge, right-aligned with room either side,
      //: and the line box the text's own (`1.6em` of the text is `1.6 /
      //: 0.8 = 2em` of the smaller figure). Centred in that box a figure's
      //: baseline sits about 2.4px above the text's (the size difference plus
      //: the 0.6px the gutter's rounded offset adds, `gutter.js`), so it is
      //: drawn 0.17em lower, onto the line it counts; `top` moves the glyph
      //: and not the element, so the rows below keep their places. The line
      //: the caret is on is in the body ink while the editor has the focus,
      //: and muted like the rest when it does not.
      ".cm-lineNumbers .cm-gutterElement": {
        fontSize: "0.8em",
        lineHeight: "2em",
        position: "relative",
        top: "0.17em",
        fontVariantNumeric: "tabular-nums",
        padding: "0 var(--space-4) 0 var(--space-3)",
        minWidth: "3ch",
      },
      ".cm-activeLineGutter": { backgroundColor: "transparent", color: "var(--muted)" },
      "&.cm-focused .cm-activeLineGutter": { color: "var(--text)" },
      //: **The caret's line is washed, only while the numbers show** (INBOX
      //: 651, the owner: "subtle line highlighting in the document editor
      //: when the line numbers are showing"). `highlightActiveLine()` is
      //: added with the gutter (`docCmGutter`, `noteSurfaceGutter`), so with
      //: numbers off no line carries the class at all. The wash is DESIGN.md's
      //: `--hover-veil`, a translucent ink laid over whatever ground the line
      //: has, so it reads in light and dark and never covers the selection
      //: layer's tint; it shows only while the editor has the focus, the same
      //: rule the number beside it follows. Half the veil since INBOX 684
      //: (the owner: "the active line highlighting is a little too strong"):
      //: 0.045 white in dark, 0.035 ink in light, a place marker rather than
      //: a band.
      ".cm-activeLine": { backgroundColor: "transparent" },
      "&.cm-focused .cm-activeLine": { backgroundColor: "color-mix(in srgb, var(--hover-veil) 50%, transparent)" },
      ".cm-selectionMatch": { backgroundColor: "var(--accent-soft)" },
      //: One fill per match while finding: the others a faint accent, the current one a clear accent, no outline.
      ".cm-searchMatch": { backgroundColor: "var(--accent-soft)" },
      ".cm-searchMatch.cm-searchMatch-selected": { backgroundColor: "color-mix(in srgb, var(--accent) 45%, transparent)" },
      //: The empty page's words, on their layer (`docCmPlaceholder`), which sets where and how
      //: wide: absolute and never in a line, so a three-line placeholder never makes the empty
      //: line, or the caret, three lines tall (the owner, Capture: "the caret is 3 lines tall").
      ".cm-placeholder": { color: "var(--muted)", position: "absolute", whiteSpace: "pre-wrap", overflowWrap: "anywhere", pointerEvents: "none" },
    };
  }

  //: The lint tooltip, the underlines and the diagnostic card. Split out of docCmTheme by job.
  function docCmDiagnosticRules() {
    return {
      ".cm-tooltip": {
        backgroundColor: "var(--card)",
        border: "1px solid var(--border)",
        color: "var(--text)",
      },

      //: --- a code file's diagnostics and completions (INBOX 392) ----------
      //: CodeMirror's own lint styles are fixed colours (#d11 for an error,
      //: a red SVG squiggle, a white-on-#17c selected completion), which is
      //: the same trap the highlighter fell into (`docCmHighlight`): right on
      //: a white page, wrong on this app's dark one, and deaf to a custom
      //: accent. Every one is restated here in the app's tokens.
      //:
      //: The underline is the prose findings' own shape, a wavy line in the
      //: kind's ink (`.cm-finding-spelling`), so an error in code and a
      //: misspelling in prose are one idea drawn once. The SVG CodeMirror
      //: paints as a background is switched off rather than recoloured: its
      //: colour is baked into a data URL.
      ".cm-lintRange": {
        backgroundImage: "none",
        paddingBottom: "0",
        textDecorationSkipInk: "none",
        textUnderlineOffset: "0.18em",
      },
      ".cm-lintRange-error": {
        textDecoration: "underline wavy",
        textDecorationColor: "var(--error)",
      },
      ".cm-lintRange-warning": {
        textDecoration: "underline wavy",
        textDecorationColor: "var(--warn)",
      },
      ".cm-lintRange-info, .cm-lintRange-hint": {
        textDecoration: "underline dotted",
        textDecorationThickness: "2px",
        textDecorationColor: "var(--muted)",
      },
      ".cm-lintRange-active": { backgroundColor: "var(--accent-soft)" },
      //: The gutter mark: a dot in the kind's ink, centred on its line. The
      //: library's marker is an SVG in its own colours set as `content`, so
      //: `content: normal` takes it away and the box draws the dot.
      ".cm-gutter-lint": { width: "1em" },
      ".cm-gutter-lint .cm-gutterElement": {
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "0",
      },
      ".cm-lint-marker": {
        content: "normal",
        width: "0.55em",
        height: "0.55em",
        borderRadius: "var(--radius-pill)",
        backgroundColor: "var(--muted)",
      },
      ".cm-lint-marker-error": { backgroundColor: "var(--error)" },
      ".cm-lint-marker-warning": { backgroundColor: "var(--warn)" },
      //: **The diagnostic card** (the owner, 2026-10-10: "this popup is poorly
      //: designed and spaced"). Measured before: the message and its fix on one
      //: line, 6.4px of padding above and 9.6 beside, a 3px coloured edge as the
      //: only sign of severity and the card with no ground of its own. Now a
      //: severity glyph (a Phosphor character, in the kind's ink: an error is
      //: never the colour alone), the message as the card's one line of ink, and
      //: the fix on its own row under the message, indented to the message's
      //: edge, as a button of the app's size. A second fix sits beside the
      //: first. The card is the opaque tooltip ground below, with an inset
      //: from the line it is about so it never touches it.
      ".cm-diagnostic": {
        display: "flex",
        flexWrap: "wrap",
        alignItems: "flex-start",
        columnGap: "var(--space-2)",
        rowGap: "var(--space-2)",
        maxWidth: "min(26rem, 80vw)",
        padding: "var(--space-3) var(--space-4)",
        marginLeft: "0",
        fontSize: "var(--text-sm)",
        lineHeight: "1.45",
        borderLeft: "none",
        "--diagnostic-ink": "var(--muted)",
      },
      ".cm-diagnostic::before": {
        content: '"\\e4f8"',
        fontFamily: "Phosphor",
        fontSize: "1rem",
        lineHeight: "1.3",
        width: "1rem",
        flex: "none",
        color: "var(--diagnostic-ink)",
      },
      ".cm-diagnostic-error": { "--diagnostic-ink": "var(--error)" },
      ".cm-diagnostic-warning": { "--diagnostic-ink": "var(--warn)" },
      ".cm-diagnostic-info, .cm-diagnostic-hint": { "--diagnostic-ink": "var(--accent-text)" },
      ".cm-diagnostic-error::before": { content: '"\\e4f8"' },
      ".cm-diagnostic-warning::before": { content: '"\\e4e0"' },
      ".cm-diagnostic-info::before, .cm-diagnostic-hint::before": { content: '"\\e2ce"' },
      ".cm-diagnosticText": { flex: "1 1 calc(100% - 1rem - var(--space-2))", minWidth: "0", color: "var(--text)", fontWeight: "500", overflowWrap: "anywhere" },
      ".cm-diagnosticText + .cm-diagnosticAction": { marginLeft: "calc(1rem + var(--space-2))" },
      ".cm-tooltip-lint": { padding: "0", borderRadius: "var(--radius-md)" },
      //: A quick fix on the hover card, the quiet tinted button on its own
      //: row under the message it answers (the library's own is white on a
      //: fixed dark grey), at the dense control height, with the accent edge
      //: on hover and on keyboard focus.
      ".cm-diagnosticAction": {
        font: "inherit",
        fontSize: "var(--text-sm)",
        color: "var(--text)",
        backgroundColor: "var(--accent-soft)",
        border: "1px solid transparent",
        borderRadius: "var(--radius-md)",
        padding: "0 var(--space-3)",
        margin: "0",
        minHeight: "var(--control-h-dense)",
        cursor: "pointer",
      },
      ".cm-diagnosticAction:hover, .cm-diagnosticAction:focus-visible": {
        borderColor: "var(--accent)",
        outline: "none",
      },
    };
  }

  //: The autocomplete list and its ghost text. Split out of docCmTheme by job.
  function docCmCompletionRules() {
    return {
      //: **Opaque, where the tooltip above is glass.** `--card` is 55%
      //: opaque (measured through `doccode.js`), which is right for a panel
      //: over the page's own ground and wrong for a box of words laid over
      //: other words: the code under a diagnostic read through its message.
      //: The ground the selection bar uses for the same reason
      //: (DESIGN.md's recipe index, "a bar of actions").
      ".cm-tooltip.cm-tooltip-hover, .cm-tooltip.cm-tooltip-autocomplete": {
        backgroundColor: "var(--modal-bg-opaque)",
      },
      ".cm-tooltip.cm-tooltip-hover": {
        borderRadius: "var(--radius-md)",
        boxShadow: "var(--shadow-md)",
        overflow: "hidden",
      },
      //: A gap between the card and the line it is about (measured 1px before):
      //: the library sets only the card's top and left, so the gap is a shift
      //: away from the line, whichever side it chose.
      ".cm-tooltip.cm-tooltip-hover.cm-tooltip-above": { transform: "translateY(calc(-1 * var(--space-1)))" },
      ".cm-tooltip.cm-tooltip-hover.cm-tooltip-below": { transform: "translateY(var(--space-1))" },
      ".cm-tooltip.cm-tooltip-autocomplete": {
        //: The box and its rows in the editor's own face, not the page's (L-documents-166).
        fontFamily: "var(--mono, ui-monospace, monospace)",
        borderRadius: "var(--radius-sm, 6px)",
        boxShadow: "var(--shadow-md)",
        overflow: "hidden",
      },
      ".cm-tooltip.cm-tooltip-autocomplete > ul": {
        fontFamily: "var(--mono, ui-monospace, monospace)",
        fontSize: "var(--text-sm)",
        maxHeight: "16em",
      },
      ".cm-tooltip.cm-tooltip-autocomplete > ul > li": {
        padding: "var(--space-1) var(--space-4)",
        lineHeight: "1.5",
      },
      ".cm-tooltip-autocomplete ul li[aria-selected]": {
        backgroundColor: "var(--accent-soft)",
        color: "var(--text)",
      },
      ".cm-completionMatchedText": {
        textDecoration: "none",
        fontWeight: "700",
        color: "var(--accent-text)",
      },
      ".cm-completionDetail": { color: "var(--muted)", fontStyle: "normal" },
      ".cm-completionIcon": { color: "var(--muted)", opacity: "1" },
      //: The detail pane beside the list (an Emmet row's expansion): the
      //: list's own opaque ground and code type, because it is code laid
      //: over code.
      ".cm-tooltip.cm-completionInfo": {
        backgroundColor: "var(--modal-bg-opaque)",
        border: "1px solid var(--border)",
        borderRadius: "var(--radius-sm, 6px)",
        boxShadow: "var(--shadow-md)",
        padding: "var(--space-2) var(--space-3)",
        maxWidth: "min(480px, 60vw)",
      },
      ".cm-emmet-preview": {
        margin: "0",
        fontFamily: "var(--mono, ui-monospace, monospace)",
        fontSize: "var(--text-sm)",
        lineHeight: "1.5",
        color: "var(--text)",
        whiteSpace: "pre",
        tabSize: "2",
      },
      //: The ghost text: the rest of the chosen row after the caret, in the
      //: muted ink the placeholder uses, so it reads as offered, not typed.
      ".cm-ghostText": { color: "var(--muted)", opacity: "0.85", pointerEvents: "none" },
    };
  }

  function docCmTheme(CM) {
    const dark = document.documentElement.dataset.mode === "dark";
    return CM.view.EditorView.theme(
      {
        ...docCmChromeRules(),
        ...docCmDiagnosticRules(),
        ...docCmCompletionRules(),

        ...docCmThemeRules(),
        ...docCmTableRules(),
        ...DOC_CM_TAIL_RULES,
      },
      { dark }
    );
  }

  Object.assign(window, { docCmThemeKept, docCmPlaceholder });
})();
