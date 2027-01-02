// documents-cm.js: the editor's two largest CodeMirror pieces (split out of
// documents.js, audit 1031 DC13).
//
// What is here, whole and verbatim: `docLivePlugin` and its cache (the one
// place a source offset becomes a rendered thing in Live: headings, emphasis,
// links, task boxes, wiki links, highlights, built from the markdown tree over
// the visible ranges). `docCmTheme` (the editor's CodeMirror rules) moved to
// documents-cm-theme.js. Its helpers stayed in documents.js, which names both
// from `docCmExtensions`.
//
// **Loaded in the Library bundle, before documents.js**: the top level here is
// a cache and one function declaration and reads nothing from documents.js;
// every use is inside a function that runs after the bundle.

// Wrapped whole (L-documents-62): only `docLivePlugin` goes on `window`.
(() => {
  //: What an empty callout body says until something is written in it.
  function calloutHint(kind) {
    const own = { "todo": "Write the task", toggle: "Write what folds away", success: "Write what worked", failure: "Write what failed" };
    const meta = CALLOUT_KINDS[kind];
    return own[kind] || `Write the ${meta ? meta.label.toLowerCase() : "note"}`;
  }

  window.DocsCmKit = window.DocsCmKit || {};
  const Kit = window.DocsCmKit;

  //: Built once and reused: a `ViewPlugin` is a class, and reconfiguring a
  //: compartment with a *new* class every time would tear the plugin's state
  //: down and rebuild it on every view switch.
  let docLivePluginCache = null;

  //: **Every inline mark the toolbar and the "/" menu can insert, and how Live draws it**
  //: (`tests/test_documents_live_marks.py` reads this table and `MD_ACTIONS`, so a new mark with no entry fails).
  //: The key is the `MD_ACTIONS` key (`ink` the colour menu's `++colour|words++`, `run` the `{{size=24|words}}`
  //: run). `tree` is the markdown tree, `scan` a regex pass in `docLivePlugin` that hides the syntax off the caret
  //: and styles the words, `widget` a replacement a widget draws. `<sup>`, `<sub>` and `<u>` are not markdown.
  docLivePlugin.marks = Object.freeze({
    bold: "tree", italic: "tree", strike: "tree", code: "tree",
    highlight: "scan", ink: "scan", sup: "scan", sub: "scan", underline: "scan",
    run: "widget", math: "widget", comment: "widget", wikilink: "scan",
  });


  //: **A line written right to left is laid out that way** (L-documents-7840): `dir="auto"` on the lines holding such a
  //: letter, so every other line's DOM is untouched, and CodeMirror told to read each line's direction for the caret.
  const RTL_LETTER = /[\u0590-\u08FF\uFB1D-\uFDFF\uFE70-\uFEFC\u{10800}-\u{10FFF}\u{1E800}-\u{1EFFF}]/u;
  let docDirectionCache = null;
  function docLineDirections(CM) {
    if (docDirectionCache) return docDirectionCache;
    const { Decoration, EditorView, ViewPlugin } = CM.view;
    const auto = Decoration.line({ attributes: { dir: "auto" } });
    const build = (view) => {
      const ranges = [];
      for (const { from, to } of view.visibleRanges) {
        for (let pos = from; pos <= to; ) {
          const line = view.state.doc.lineAt(pos);
          if (RTL_LETTER.test(line.text)) ranges.push(auto.range(line.from));
          pos = line.to + 1;
        }
      }
      return Decoration.set(ranges);
    };
    return (docDirectionCache = [
      EditorView.perLineTextDirection.of(true),
      ViewPlugin.fromClass(
        class {
          constructor(view) { this.decorations = build(view); }
          update(update) { if (update.docChanged || update.viewportChanged) this.decorations = build(update.view); }
        },
        { decorations: (plugin) => plugin.decorations }
      ),
    ]);
  }
  Kit.lineDirections = docLineDirections;

  const sameOrigin = (url) => {
    const clean = String(url || "").trim();
    if (!clean || clean.startsWith("//")) return null;
    if (clean.startsWith("/")) return clean;
    //: A picture waiting for its note is drawn from this tab's own bytes (`mediaSrc`), or stays words until they are back.
    if (clean.startsWith("staged:")) return stagedImageByUrl(clean) ? clean : null;
    try {
      const parsed = new URL(clean, window.location.href);
      return parsed.origin === window.location.origin ? parsed.href : null;
    } catch {
      return null;
    }
  };

  //: Every staged picture in the text as one step for the caret and one press of Backspace.
  const stagedAtoms = (Decoration, doc) => {
    if (!captureStagedImages.length) return Decoration.none;
    const found = [...docStr(doc).matchAll(/!\[[^\]\n]*\]\((staged:[^)\n]+)\)/g)].filter((hit) => stagedImageByUrl(hit[1]));
    return Decoration.set(found.map((hit) => Decoration.replace({}).range(hit.index, hit.index + hit[0].length)));
  };

  //: A staged picture never turns to its source: its address means nothing to a reader and goes when the note is saved
  //: (L-general-3345), so the picture stands for it wherever the caret is, and moves and deletes as one (`stagedAtoms`).
  const pictureRevealed = (c, src, node) => !src.startsWith("staged:") && c.widgetRevealed(node.from, node.to);

  //: The callout kinds the rest of the app already renders (`CALLOUT_KINDS` in
  //: editor.js) and the syntax GitHub, Obsidian and Typora all understand.
  //: The capture is the whole `[!kind]`, so the marker can be hidden the way
  //: every other marker here is; the group inside it names the kind.
  const CALLOUT = /^>\s*(\[!([A-Za-z][\w-]*)\][-+]?)/;
  //: How deep a list item is indented before the indent stops growing. Past
  //: four levels the number is more useful as "this is deep" than as a count,
  //: and an indent that kept growing would push a badly nested line off the
  //: measure the whole document is set in.
  const LIST_DEPTH_MAX = 4;

  //: The build's passes (L-documents-62): each takes the build's context `c` (the reveal rules, the ranges
  //: being collected, the tree) and `d` (the plugin's CM bindings and widget classes), and appends to `c.ranges`.
  //: The syntax-tree walk over one visible range.
  const DOC_LIVE_EMPHASIS = new Map([["StrongEmphasis", "cm-md-strong"], ["Emphasis", "cm-md-em"], ["Strikethrough", "cm-md-strike"], ["InlineCode", "cm-md-code"]]);
  const DOC_LIVE_MARKS = new Set(["EmphasisMark", "StrikethroughMark", "CodeMark", "CodeInfo"]);
  //: A callout's first line is its title, set as one; its last closes the box.
  const docCalloutEdges = (line, first, node) => (line.from === first.from ? " cm-md-callout-head" : "") + (line.to >= node.to ? " cm-md-callout-end" : "");
  //: A quote's lines: a plain line under one is Markdown's "lazy" continuation, which Print, Read and notes leave out.
  function* docQuoteLines(doc, node) {
    for (let line = doc.lineAt(node.from); line.from <= node.from || /^[ \t]*>/.test(line.text); line = doc.lineAt(line.to + 1)) {
      yield line;
      if (line.to >= node.to) return;
    }
  }
  const docLiveTreePass = (c, d, visible) => {
    const { state, doc, ranges, widgetRevealed, touched, lineTouched, rangeRevealed, blockRevealed, gutterOn, tree, calloutSpans, hide } = c;
    const { Decoration, hidden, DocTaskWidget, DocImageWidget, DocBulletWidget, DocCalloutWidget, DocCalloutHintWidget, DocFenceLabelWidget, DocFenceCopyWidget } = d;
    tree.iterate({
      from: visible.from,
      to: visible.to,
      enter: (node) => {
        const name = node.name;
        //: `Setext` as well as `ATX`: a setext heading (`Title` / `=====`) has its
        //: underline as a `HeaderMark` too, and matching `ATXHeading` only left it
        //: rendered as body text (found by `scratchpad/ui-sweeps/cm-reveal.js`'s
        //: inventory). It spans two lines; the class belongs on the first, which
        //: `doc.lineAt(node.from)` gives.
        const heading = /^(?:ATX|Setext)Heading([1-6])$/.exec(name);
        if (heading) {
          const line = doc.lineAt(node.from);
          ranges.push(Decoration.line({ class: `cm-md-h${heading[1]}` }).range(line.from));
          return undefined;
        }
        if (name === "HeaderMark") {
          if (lineTouched(node.from)) return false;
          let end = node.to;
          while (end < doc.length && doc.sliceString(end, end + 1) === " ") end += 1;
          hide(node.from, end);
          return false;
        }
        if (DOC_LIVE_EMPHASIS.has(name)) {
          ranges.push(Decoration.mark({ class: DOC_LIVE_EMPHASIS.get(name) }).range(node.from, node.to));
          return undefined;
        }
        if (DOC_LIVE_MARKS.has(name)) {
          const parent = node.node.parent;
          if (!parent) return false;
          //: A fence's own ``` (and the language word after it) is hidden
          //: like every other mark while the caret is elsewhere: the block
          //: keeps its boundary through the `cm-md-fence` line ground, so
          //: the three backticks were the one piece of syntax the live view
          //: still showed after you clicked off a code block (INBOX 198).
          //: Back the moment the caret is inside the block, like the rest.
          const revealedBy = parent.name === "FencedCode" ? blockRevealed : rangeRevealed;
          if (!revealedBy(parent.from, parent.to)) hide(node.from, node.to);
          return false;
        }
        if (d.DocLinkCardWidget.draw(c, node)) return false;
        if (name === "Link") {
          const text = doc.sliceString(node.from, node.to);
          const close = text.lastIndexOf("](");
          if (close <= 1) return false; // `[](address)` has no words to draw, and an empty mark stops the whole view
          const url = text.slice(close + 2, text.length - 1);
          ranges.push(
            Decoration.mark({
              class: "cm-md-link",
              attributes: { "data-doc-href": url, title: `Ctrl+click to open ${url}` },
            }).range(node.from + 1, node.from + close)
          );
          if (!rangeRevealed(node.from, node.to)) {
            hide(node.from, node.from + 1);
            hide(node.from + close, node.to);
          }
          return false;
        }
        if (name === "Image") {
          const text = doc.sliceString(node.from, node.to);
          const close = text.lastIndexOf("](");
          if (close <= 1) return false;
          const src = sameOrigin(text.slice(close + 2, text.length - 1));
          if (!src) return false;
          //: **The caret on an image's line shows its markdown and keeps the
          //: picture, under it** (INBOX 442, the owner: "the image/sketch in
          //: the graph popup didnt render"). The popup's Edit put the caret
          //: at the end of a note whose last line was the picture, so the
          //: line revealed as source and the picture went, which read as an
          //: image that never rendered. A widget after the source keeps it.
          if (pictureRevealed(c, src, node)) {
            ranges.push(
              Decoration.widget({ widget: new DocImageWidget(src, text.slice(2, close), true), side: 1 }).range(node.to)
            );
            return false;
          }
          //: Same rule as `hide`: an image whose alt text wraps would put a
          //: line break inside the range this widget replaces.
          if (text.includes("\n")) return false;
          ranges.push(
            Decoration.replace({
              widget: new DocImageWidget(src, text.slice(2, close)),
            }).range(node.from, node.to)
          );
          return false;
        }
        //: **A bare address and an `<address>` are links too** (INBOX 392's
        //: inventory, `scratchpad/ui-sweeps/doclivemd.js`). The GitHub
        //: dialect parses both, as a `URL` on its own and as an `Autolink`
        //: holding one, and the view drew neither: a pasted address was
        //: plain text you could not open, and `<https://…>` kept its
        //: brackets. Both now wear the link chip and open on Ctrl+click
        //: through the same `data-doc-href` a `[text](url)` link uses. A
        //: `URL` inside a `Link` or an `Image` never reaches here: those
        //: two branches return false and the walk skips their children.
        if (name === "Autolink") {
          const url = node.node.getChild("URL");
          if (!url) return false;
          const href = doc.sliceString(url.from, url.to);
          ranges.push(
            Decoration.mark({
              class: "cm-md-link",
              attributes: { "data-doc-href": href, title: `Ctrl+click to open ${href}` },
            }).range(url.from, url.to)
          );
          if (!rangeRevealed(node.from, node.to)) {
            hide(node.from, url.from);
            hide(url.to, node.to);
          }
          return false;
        }
        if (name === "URL") {
          const href = doc.sliceString(node.from, node.to);
          ranges.push(
            Decoration.mark({
              class: "cm-md-link",
              attributes: { "data-doc-href": href, title: `Ctrl+click to open ${href}` },
            }).range(node.from, node.to)
          );
          return false;
        }
        //: `\*` is how a writer says "a star, not emphasis", and the
        //: backslash is syntax like every other marker here: hidden while
        //: the caret is elsewhere, back when it is in or beside the escape.
        if (name === "Escape") {
          if (!rangeRevealed(node.from, node.to)) hide(node.from, node.from + 1);
          return false;
        }
        if (name === "TaskMarker") {
          const marker = doc.sliceString(node.from, node.to);
          //: **A finished task reads as finished**, struck through in the
          //: muted ink, which is what every task list the plan compares
          //: against does and what the rendered view now does too
          //: (09-editor.css). Drawn whether or not the caret is on the
          //: line: the `[x]` coming back is a reveal, the item being done
          //: is a fact about it.
          if (/[xX]/.test(marker)) {
            const task = node.node.parent;
            const end = Math.min(task ? task.to : node.to, doc.lineAt(node.from).to);
            if (end > node.to) {
              ranges.push(Decoration.mark({ class: "cm-md-task-done" }).range(node.to, end));
            }
          }
          if (lineTouched(node.from)) return false;
          ranges.push(
            Decoration.replace({
              widget: new DocTaskWidget(/[xX]/.test(marker), node.from, node.to, doc.sliceString(node.to, doc.lineAt(node.to).to)),
            }).range(node.from, node.to)
          );
          //: The space after `]` goes with the dash's: a space's width is the
          //: font's, so it left the first line's words 0.35em past the
          //: list's hanging indent and a wrapped line fell back under the
          //: box. With it hidden the box (a fixed 1.6em, `.cm-md-task-hit`) is the
          //: whole 1.6em lead, and the wrap lines up under the words.
          if (doc.sliceString(node.to, node.to + 1) === " ") ranges.push(hidden.range(node.to, node.to + 1));
          return false;
        }
        //: **Lists, which the live view drew as plain text.** Measured against the same document's own paragraph: a
        //: `- First bullet` line had the same left edge, 0 indent and 0 padding as a paragraph, and a nested `  - Nested bullet`
        //: sat at that same edge, so nesting was invisible and a wrapped item ran back under its own marker (INBOX 262: "the
        //: rendering on the live view of the documents needs a lot of improvement").
        //:
        //: **A hanging indent rather than a hidden marker**, the decision the long note beside `rangeRevealed` argues: taking
        //: characters out from under the caret moves the text the caret is in (28.4px backwards on a leftward keystroke). The
        //: marker stays and the line is indented around it, so nothing under the caret moves and a wrapped line aligns under
        //: its own text.
        //:
        //: The depth is the item's own indentation, in units of two spaces (the width a tab is drawn at here), capped: past
        //: four levels the indent signals depth better than it counts it, and an uncapped one would push a line off the measure.
        if (name === "ListItem") {
          const line = doc.lineAt(node.from);
          //: A list in a quote is read after its ">" (L-documents-3284): matched against the whole line, its marker
          //: stayed, hung left of the quote's bar with the box over it.
          const quoted = /^(?:[ \t]{0,3}>[ \t]?)*/.exec(line.text)[0];
          const body = line.text.slice(quoted.length);
          const lead = /^[ \t]*/.exec(body)[0];
          const depth = Math.min(
            LIST_DEPTH_MAX,
            Math.floor(lead.replace(/\t/g, "  ").length / 2)
          );
          //: Every line the item occupies, so a two-line bullet keeps its
          //: indent on the continuation as well as on the marker row. The
          //: same walk the blockquote below does, for the same reason.
          for (let at = node.from; at <= node.to; ) {
            const row = doc.lineAt(at);
            ranges.push(
              Decoration.line({ class: `cm-md-li cm-md-li-${depth}` }).range(row.from)
            );
            if (row.to >= node.to) break;
            at = row.to + 1;
          }
          //: The marker itself, dimmed to the muted ink so the eye reads
          //: the words and not the punctuation, and left in place so it can
          //: still be selected, deleted and typed over. Ordered and
          //: unordered take the same class: an editor that draws "1." in
          //: one colour and "-" in another is saying they are different
          //: kinds of thing, and they are not.
          const mark = /^[ \t]*([-*+]|\d+[.)])(?=\s)/.exec(body);
          if (mark) {
            const from = line.from + quoted.length + mark[0].length - mark[1].length;
            const to = from + mark[1].length;
            //: A number carries information ("this is item 3") and stays as
            //: it was typed; a dash does not, and becomes a bullet while
            //: the caret is elsewhere. Both keep the muted ink.
            //: **A task has its box, not a bullet as well** (INBOX 710: "a
            //: bullet beside a task box"). The dash and the space after it
            //: go while the caret is elsewhere; the box (the task marker's
            //: widget, 1.1em and its 0.4em margin) takes the hanging
            //: indent's 1.6em, so a wrapped line still aligns under its
            //: words.
            const taskLead = /^[ \t]*[-*+]\s+(?=\[[ xX]\]\s)/.exec(body);
            if (taskLead && !touched(line.from, line.to)) {
              ranges.push(hidden.range(from, line.from + quoted.length + taskLead[0].length));
            } else if (/^[-*+]$/.test(mark[1]) && !touched(line.from, line.to)) {
              const style = docLists.bulletStyle(body);
              ranges.push(
                Decoration.replace({ widget: new DocBulletWidget(style) }).range(from, to)
              );
              //: The space after it goes: the bullet is a fixed 1.6em box, so
              //: the first line's words start exactly where a wrapped line's
              //: do (a space is the font's width, which left them 11px apart).
              //: A dash list's two spaces both go (`docLists`: the dash style).
              const gap = style === "dash" ? 2 : 1;
              if (doc.sliceString(to, to + gap) === " ".repeat(gap)) ranges.push(hidden.range(to, to + gap));
            } else if (/^\d+[.)]$/.test(mark[1]) && !touched(line.from, line.to)) {
              //: A number and its space share a box at least 1.6em wide, so a
              //: short number's wrap lines up as the bullet's does.
              const space = doc.sliceString(to, to + 1) === " " ? 1 : 0;
              ranges.push(Decoration.mark({ class: "cm-md-li-mark cm-md-li-num" }).range(from, to + space));
            } else {
              ranges.push(Decoration.mark({ class: "cm-md-li-mark cm-md-li-num" }).range(from, to + (doc.sliceString(to, to + 1) === " " ? 1 : 0))); //: L-documents-241: the caret's marker keeps the 1.6em box of the unfocused one, so wrapped lines align.
            }
          }
          return undefined;
        }
        //: **Letters and roman numerals are lists here** (`docLists`): CommonMark reads
        //: "a." and "i." as paragraph text, so the tree has no ListItem for them.
        //: The same hanging indent and muted marker, drawn from the line itself.
        if (name === "Paragraph" && node.node.parent?.name === "Document") {
          const first = doc.lineAt(node.from).number;
          const last = doc.lineAt(node.to).number;
          const rows = [];
          for (let n = first; n <= last; n += 1) rows.push(doc.line(n));
          docLists.classify(rows.map((row) => row.text)).forEach((it, k) => {
            if (!it?.letters) return;
            const row = rows[k];
            const depth = Math.min(LIST_DEPTH_MAX, Math.floor(it.indent.replace(/\t/g, "  ").length / 2));
            ranges.push(Decoration.line({ class: `cm-md-li cm-md-li-${depth}` }).range(row.from));
            ranges.push(Decoration.mark({ class: "cm-md-li-mark cm-md-li-num" }).range(row.from + it.indent.length, row.from + it.head));
          });
          return undefined;
        }
        if (name === "Blockquote") {
          const first = doc.lineAt(node.from);
          const callout = CALLOUT.exec(first.text);
          //: The kind as the reader means it: Obsidian's aliases resolve
          //: (`caution` is a warning), and an unknown word is a note, the
          //: same answer `mdCalloutHead` gives the rendered view.
          const kind = callout
            ? (typeof calloutKindOf === "function" && calloutKindOf(callout[2])) || "note"
            : null;
          const cls = kind ? `cm-md-callout cm-md-callout-${kind}` : "cm-md-quote";
          //: A plain quote's last line, `> -- Name`, is its attribution
          //: (`mdQuoteAttribution`), set apart here as it is when rendered.
          const lastLine = doc.lineAt(Math.max(node.from, node.to - 1));
          const cites =
            !kind && lastLine.from > first.from && /^\s*>\s*(?:--|\u2014|\u2013)\s*\S/.test(lastLine.text);
          for (const line of docQuoteLines(doc, node)) {
            let lineCls = cites && line.from === lastLine.from ? `${cls} cm-md-quote-cite` : cls;
            if (kind) lineCls += docCalloutEdges(line, first, node);
            ranges.push(Decoration.line({ class: lineCls }).range(line.from));
          }
          //: The `[!kind]` marker, on the callout's first line only, swapped
          //: for the kind's own label while the caret is elsewhere. Offsets
          //: come from the match rather than from a second search, so a body
          //: line that happens to contain `[!note]` cannot be hit.
          //: **Always, not only while the caret is elsewhere** (INBOX 486):
          //: the kind is changed from its icon, so `[!note]` and the `>`
          //: never show in the Live view; Source shows the raw text.
          if (kind) {
            calloutSpans.push([node.from, node.to]);
            const from = first.from + first.text.indexOf(callout[1]);
            const to = from + callout[1].length;
            const titled = first.text.slice(first.text.indexOf(callout[1]) + callout[1].length).trim() !== "";
            let end = to;
            //: The space after the marker goes with it, exactly as the
            //: heading and quote marks take theirs: leaving it would indent
            //: the label's line by one space against every other line.
            while (end < doc.length && doc.sliceString(end, end + 1) === " ") end += 1;
              if (!doc.sliceString(from, end).includes("\n")) {
              //: A toggle only where the marker says so, and its chevron
              //: pointing the way the view actually is rather than the way
              //: the marker asked for on open.
              const toggle = /[-+]$/.test(callout[1])
                ? { at: first.from, closed: docCalloutFolded(state, first) }
                : null;
              ranges.push(
                Decoration.replace({ widget: new DocCalloutWidget(kind, toggle, first.from, titled) }).range(from, end)
              );
            }
            //: A body with nothing in it says what goes there.
            if (first.to < node.to) {
              const second = doc.lineAt(first.to + 1);
              const rest = doc.sliceString(second.from, node.to);
              if (!rest.replace(/^[ \t]*>[ \t]?/gm, "").trim()) {
                ranges.push(
                  Decoration.widget({ widget: new DocCalloutHintWidget(calloutHint(kind)), side: 1 }).range(second.to)
                );
              }
            }
          }
          return undefined;
        }
        if (name === "QuoteMark") {
          const line = doc.lineAt(node.from);
          const inCallout = calloutSpans.some(([from, to]) => node.from >= from && node.to <= to);
          if (!inCallout && touched(line.from, line.to)) return false;
          let end = node.to;
          while (end < doc.length && doc.sliceString(end, end + 1) === " ") end += 1;
          hide(node.from, end);
          return false;
        }
        if (name === "FencedCode") {
          //: **The two fence lines are the block's padding, not two rows of it.** Reported with a screenshot: "the md
          //: rendering on the live view ... especially for codeblocks", a fenced block drawn as a dark slab with an
          //: empty numbered row above and below the code.
          //:
          //: Measured on a four-line Python block: five rows of 26px each, two of them empty, so 52 of 130 pixels of
          //: the block said nothing. That is INBOX 198's doing and INBOX 198 was right: the backticks and the
          //: language word are syntax, and syntax is what this view hides. What it did not do was give the now-empty
          //: lines a height to match what was left on them, which is nothing.
          //:
          //: So they keep the tint, since they are part of the block, and shrink to the padding a code block would
          //: have had anyway. The language goes on the opening line as an attribute the theme draws in the corner:
          //: outside the text flow, so it takes no row, and it is the one thing the hidden `” ```python ”` was still
          //: telling you.
          const first = doc.lineAt(node.from);
          const last = doc.lineAt(node.to);
          const info = node.node.getChild("CodeInfo");
          const { language, title } = docPairInput.fenceParts(info ? doc.sliceString(info.from, info.to) : "");
          //: With the caret inside the block the real `” ```python ”` is back
          //: on screen (the `CodeMark`/`CodeInfo` branch above stops hiding
          //: it), so both of the things below have to stand down with it: a
          //: half-height row would clip the text that just came back, and
          //: the corner label would be saying the language a second time
          //: right next to where it is now written out.
          const revealed = blockRevealed(node.from, node.to);
          for (let at = node.from; at <= node.to; ) {
            const line = doc.lineAt(at);
            const edge =
              line.from === first.from
                ? "cm-md-fence-open"
                : line.from === last.from
                ? "cm-md-fence-close"
                : "";
            //: The rounded corners are the block's shape and stay whatever the caret is doing; only the height and
            //: the label are tied to whether the row has text on it.
            //:
            //: **And to whether the line numbers are on** (INBOX 262). A gutter draws one element per line at that
            //: line's own height while the number inside keeps the editor's line-height, so a row collapsed to half a
            //: line leaves its digit standing 26px tall in an 8px box. Measured with the gutter on: "6 paints 18px
            //: into 7" and "8 paints 18px into 9", the pair in the report's screenshot. One row, one number, in line
            //: with the text it counts is the contract the gutter makes, so where the two disagree the gutter wins
            //: and the fence keeps its row.
            const quiet = edge && !revealed && !gutterOn ? " cm-md-fence-quiet" : "";
            ranges.push(Decoration.line({ class: `cm-md-fence${edge ? ` ${edge}` : ""}${quiet}` }).range(line.from));
            if (edge === "cm-md-fence-open" && !revealed) {
              ranges.push(
                Decoration.widget({ widget: new DocFenceLabelWidget(language, title), side: 1 }).range(line.to)
              );
            }
            if (line.number === first.number + 1 && line.from !== last.from) {
              ranges.push(Decoration.widget({ widget: new DocFenceCopyWidget(), side: 1 }).range(line.to));
            }
            if (line.to >= node.to) break;
            at = line.to + 1;
          }
          return undefined;
        }
        if (name === "HorizontalRule") {
          const line = doc.lineAt(node.from);
          //: The variant the rendered view draws (`mdDividerKind`): a
          //: hairline, the three-dot break, or the strong rule.
          const variant = mdDividerKind(line.text);
          ranges.push(
            Decoration.line({ class: `cm-md-rule${variant ? ` cm-md-rule-${variant}` : ""}` }).range(line.from)
          );
          //: **The rule's own dashes go with the rest of the markers.**
          //: Measured before this: `---` rendered as the three characters
          //: `---` on a line that also drew the border, so the divider was a
          //: line with the word for a line written on top of it. The line
          //: class is the rule; the text is the syntax that asks for one, and
          //: syntax is what this whole view hides. Hidden rather than
          //: replaced by a widget: there is nothing to say that the border
          //: does not already say.
          if (!touched(line.from, line.to)) hide(line.from, line.to);
          return false;
        }
        return undefined;
      },
    });
  };

  //: **A run** (`{{size=24 ink=red|words}}`) drawn by the Read view's own
  //: `mdRunNode`, so size and face (CSSOM, never an inline style) come out the
  //: same. A widget because a decoration cannot carry a font size under the CSP.
  const docRunWidget = ({ WidgetType }) =>
    class DocRunWidget extends WidgetType {
      constructor(spec, words) {
        super();
        this.spec = spec;
        this.words = words;
      }
      eq(other) {
        return other.spec === this.spec && other.words === this.words;
      }
      toDOM() {
        const [node, host] = mdRunNode(this.spec);
        appendInlineRun(host, this.words, [], false, {});
        return node;
      }
    };

  //: The inline marks the markdown tree has no node for (ink, `<sup>`, `<sub>`, `<u>`, a size run), scanned
  //: like the highlight above; `scan` is `docLiveScanPass`'s own.
  const docLiveMarkScans = (scan, c, d) => {
    const { ranges, widgetRevealed, rangeRevealed, hide } = c;
    const { Decoration, DocRunWidget } = d;
  //: **Ink, superscript, subscript and underline** (the colour menu and
  //: the toolbar's "More"): the Read view draws these as `text-ink-*` and
  //: the HTML tags, and Live left the raw syntax standing. Same rule as the
  //: highlight above: words styled always, syntax hidden off the caret.
  scan(/\+\+(yellow|green|blue|pink|purple|orange|red|grey)\|([^+\n]{1,200})\+\+/g, (match, from, to) => {
    ranges.push(Decoration.mark({ class: `cm-md-ink text-ink text-ink-${match[1]}` }).range(from, to));
    if (rangeRevealed(from, to)) return;
    hide(from, from + 3 + match[1].length);
    hide(to - 2, to);
  });
  scan(/<(sup|sub|u)>([^<\n]{1,200})<\/\1>/g, (match, from, to) => {
    ranges.push(Decoration.mark({ class: `cm-md-${match[1]}` }).range(from, to));
    if (rangeRevealed(from, to)) return;
    hide(from, from + match[1].length + 2);
    hide(to - match[1].length - 3, to);
  });
  window.docAlign?.liveScan(scan, c, d); //: `<p align>` paragraphs (documents-md-actions.js)
  //: A run is drawn by the Read view's `mdRunNode`, which documents.js (this bundle) defines.
  scan(/\{\{((?:(?:size|font|ink|hl)=[a-z0-9]{1,12} ?){1,4})\|([^}\n]{1,500}?)\}\}/g, (match, from, to) => {
    if (widgetRevealed(from, to)) return;
    ranges.push(Decoration.replace({ widget: new DocRunWidget(match[1], match[2]) }).range(from, to));
  });
  };

  const docLiveScanPass = (c, d, visible) => {
    const { doc, ranges, widgetRevealed, rangeRevealed, tree, hide } = c;
    const { Decoration, DocCommentWidget, DocMathWidget, DocIconWidget, DocTocWidget, DocEmbedWidget, DocBlockUseWidget } = d;
    //: The constructs the markdown tree has no node for, scanned over the visible text only and skipped inside code
    //: (as the preview's wiki-link pass skips `<code>`): a literal `[[x]]` in a fenced snippet is a snippet, not a link.
    const text = doc.sliceString(visible.from, visible.to);
    const inCode = (pos) => {
      const at = tree.resolveInner(pos, 1);
      for (let node = at; node; node = node.parent) {
        if (node.name === "InlineCode" || node.name === "FencedCode" || node.name === "CodeText") {
          return true;
        }
      }
      return false;
    };
    const scan = (pattern, handle) => {
      pattern.lastIndex = 0;
      let match;
      while ((match = pattern.exec(text)) !== null) {
        const from = visible.from + match.index;
        if (inCode(from)) continue;
        handle(match, from, from + match[0].length);
      }
    };
    //: **The same allowlist the saved view carries** (`app.js`, the inline
    //: pattern): `==text==` is the plain yellow highlight and
    //: `==green|text==` picks one of a named set. Without the colour half
    //: here, the live view drew every highlight in one colour and left the
    //: `green|` sitting in the middle of the words as text, so the two views
    //: of the same line disagreed about both the colour and the content.
    //: The colour lands in a class name rather than an inline style, because
    //: this app's CSP rejects inline styles outright.
    scan(/==(?:(yellow|green|blue|pink|purple|orange|red|grey)\|)?([^=\n]{1,200})==/g, (match, from, to) => {
      const colour = match[1];
      ranges.push(
        Decoration.mark({
          class: colour ? `cm-md-highlight cm-md-highlight-${colour}` : "cm-md-highlight",
        }).range(from, to),
      );
      //: A highlight with a remark after it is a comment's subject, and it is
      //: drawn differently from a highlight somebody made to find their place
      //: again: the underline is what says "there is something to read about
      //: these words". The lookahead is the model's own rule (at most one
      //: space, one line) rather than a second opinion about it.
      if (/^ ?%%(?!index:)[^\n]*?[^%\n]%%/.test(text.slice(match.index + match[0].length))) {
        ranges.push(Decoration.mark({ class: "cm-md-commented" }).range(from, to));
      }
      if (rangeRevealed(from, to)) return;
      //: The colour prefix is syntax, so it is hidden with the marks rather
      //: than read as part of the highlighted words.
      hide(from, from + 2 + (colour ? colour.length + 1 : 0));
      hide(to - 2, to);
    });
    docLiveMarkScans(scan, c, d);
    //: The remark itself. Revealed as its own text when the caret is on its
    //: line, which is how every marker in this view is edited.
    //: `[TOC]` on its own line, drawn as the contents while the caret is
    //: elsewhere. The entries are read from the whole document once per
    //: build, and only when the visible text has a `[TOC]` in it.
    if (/\[toc\]/i.test(text)) {
      let tocEntries = null;
      scan(/^[ \t]*\[toc\][ \t]*$/gim, (match, from, to) => {
        if (widgetRevealed(from, to)) return;
        if (!tocEntries) tocEntries = mdTocEntries(docStr(doc));
        ranges.push(Decoration.replace({ widget: new DocTocWidget(tocEntries) }).range(from, to));
      });
    }
    scan(/%%([^\n]*?)%%/g, (match, from, to) => {
      const note = match[1].trim();
      if (!note || match[1].startsWith("index:")) return;
      if (widgetRevealed(from, to)) return;
      ranges.push(
        Decoration.replace({ widget: new DocCommentWidget(note, from) }).range(from, to)
      );
    });
    //: **Math.** `$$…$$` first and `$…$` second, with the ranges the first
    //: took recorded: `$$x$$` contains `$x$`, so an inline pass run on its
    //: own would draw a second widget inside the first one's range, and two
    //: replacements over one span is a decoration set that throws rather
    //: than one that looks wrong.
    //:
    //: Both are limited to a single line, and that is a property of the
    //: architecture rather than an omission: a replace decoration from a
    //: view plugin may not contain a line break (CodeMirror throws and the
    //: whole view stops updating), so a `$$` block spread over three lines
    //: stays as the text it is. Single-line `$$…$$` is what people write
    //: inside a paragraph, which is where this matters.
    const mathTaken = [];
    scan(/\$\$([^$\n]{1,400})\$\$/g, (match, from, to) => {
      //: Alone on its line it is an equation whatever is in it, as the Read view has it (`mdMathBlockFrom`), and in a sentence the
      //: space beside the dollars says nothing: `$$ x^2 $$` stayed raw text (the owner, 2026-12-23). The price rule is `$...$`'s.
      const body = match[1].trim();
      const line = doc.lineAt(from);
      if (!body || (line.text.trim() !== match[0] && !docMathLooksLikeMath(body))) return;
      mathTaken.push([from, to]);
      if (widgetRevealed(from, to)) return;
      ranges.push(
        Decoration.replace({ widget: new DocMathWidget(match[1], true) }).range(from, to)
      );
    });
    //: A display block over several lines: a replace may not hold a line break, so the formula covers the first line and the rest fold.
    const blockMath = (from, to, tex, source) => {
      mathTaken.push([from, to]);
      if (widgetRevealed(from, to)) return;
      const first = doc.lineAt(from);
      ranges.push(
        Decoration.replace({ widget: new DocMathWidget(tex, true, source) }).range(first.from, first.to)
      );
      for (let at = first.to + 1; at <= to; ) {
        const line = doc.lineAt(at);
        ranges.push(Decoration.line({ class: "cm-md-math-fold" }).range(line.from));
        at = line.to + 1;
      }
    };
    let blockLines = null;
    let blockSkip = -1;
    scan(/^[ \t]*(?:\$\$[ \t]*|\\begin\{equation\*?\}.*)$/gm, (match, from) => {
      if (from < blockSkip) return;
      const at = doc.lineAt(from).number - 1;
      blockLines = blockLines || docStr(doc).split("\n");
      const found = mdMathBlockFrom(blockLines, at);
      if (!found || found.end - 1 <= at || !found.tex || found.end - at > 60) return;
      const to = doc.line(found.end).to;
      blockSkip = to;
      blockMath(from, to, found.tex, doc.sliceString(from, to));
    });
    scan(/\$([^$\n]{1,300})\$/g, (match, from, to) => {
      if (mathTaken.some(([start, end]) => from >= start && to <= end)) return;
      if (!docMathLooksLikeMath(match[1])) return;
      if (widgetRevealed(from, to)) return;
      ranges.push(
        Decoration.replace({ widget: new DocMathWidget(match[1], false) }).range(from, to)
      );
    });

    //: **`:ph-name:` is the icon** (INBOX 1545), the token the icon picker
    //: inserts and the reading view and an export draw; a name the font does
    //: not have stays the text it is. Revealed as text under the caret.
    scan(/:ph-([a-z0-9-]{1,40}):/g, (match, from, to) => {
      const icon = appendPlainText.icon(match[1]);
      if (!icon || widgetRevealed(from, to)) return;
      ranges.push(Decoration.replace({ widget: new DocIconWidget(match[1]) }).range(from, to));
    });

    //: **Footnotes**, Phase 3 item 2. Two shapes of the same thing: a
    //: reference `[^1]` in the prose and its definition `[^1]: the text` at
    //: the foot of the document. Both render as the identifier alone, raised,
    //: because the brackets and the caret are syntax like every other marker
    //: in this view; the reference is a link to its definition and the
    //: definition is not a link to anything.
    //:
    //: Scanned rather than taken from the tree because the lezer markdown
    //: grammar here has no footnote extension: `[^1]` parses as ordinary
    //: text, which is also why nothing was drawing it before this.
    //: A citation `[@key]` is drawn by `docCite.live`.
    scan(/\[\^([^\][\s]{1,40})\](:?)/g, (match, from, to) => {
      const line = doc.lineAt(from);
      const definition = match[2] === ":" && line.from === from;
      const idFrom = from + 2;
      const idTo = to - (definition ? 2 : 1);
      if (idTo <= idFrom) return;
      ranges.push(
        Decoration.mark({
          class: definition ? "cm-md-footnote" : "cm-md-footnote cm-md-footnote-ref",
          attributes: definition
            ? {}
            : { "data-doc-footnote": match[1], title: `Go to footnote ${match[1]}` },
        }).range(idFrom, idTo)
      );
      if (rangeRevealed(from, to)) return;
      hide(from, idFrom);
      hide(idTo, to);
    });
    //: **A block id, hidden like every other marker.** `^abc123` at the end
    //: of a line is scaffolding: it is what makes the paragraph linkable and
    //: it is not what the paragraph says. It comes back when the caret is on
    //: its line, which is the rule the whole of this view follows, so a
    //: person can see, select and delete one.
    //:
    //: The pattern is the model's `DOC_BLOCK_ID_AT_END` with `gm` on it,
    //: which is why the narrow id shape matters here and not only there:
    //: a `$` after any run of characters would have hidden the end of every
    //: line ending in a caret ("2^31", "x ^ y").
    scan(/(?:^|[ \t])\^([A-Za-z0-9][A-Za-z0-9-]{0,31})[ \t]*$/gm, (match, from, to) => {
      if (rangeRevealed(from, to)) {
        ranges.push(Decoration.mark({ class: "cm-md-blockid" }).range(from, to));
        return;
      }
      //: Hidden, with the "shown elsewhere" pencil where it was (a document with a title only: that is what others name it by).
      if (currentDoc?.title) ranges.push(Decoration.replace({ widget: new DocBlockUseWidget(match[1]) }).range(from, to));
      else hide(from, to);
    });
    scan(/\[\[([^[\]\n]{1,120})\]\]/g, (match, from, to) => {
      const spec = match[1].trim();
      //: A link is its whole text; an embed's is `name|300|center|caption`,
      //: and only the part before the first pipe names the thing.
      const name = spec;
      //: `[[#^id]]` with no words of its own reads what it points at (`docRefs.live`).
      if (name.startsWith("#^") && !name.includes("|") && doc.sliceString(from - 1, from) !== "!" &&
        docRefs.planOf(doc)?.found.ids.get(name.slice(2))?.reads !== null) return;
      //: `![[name]]` is the embed form, and the `!` is one character to the
      //: left of what this pattern matched.
      const embed = from > 0 && doc.sliceString(from - 1, from) === "!";
      if (embed && !widgetRevealed(from - 1, to)) {
        ranges.push(
          Decoration.replace({ widget: new DocEmbedWidget(spec) }).range(from - 1, to)
        );
        return;
      }
      //: **The target's own heading marker is markup here too.** Reported twice: "note links have inline md not
      //: rendered or suppressed", then "document reference links still show inline md" with a screenshot of this
      //: editor drawing `# Girl with bell` inside the link chip. The button renderers were fixed by cleaning their
      //: label (`wikiLinkLabel`, app.js); here the text is the document's own content, so nothing can be rewritten,
      //: only hidden.
      //:
      //: Which is exactly what the two lines below already do to `[[` and `]]`: they are syntax rather than words,
      //: they are concealed while the caret is elsewhere, and `rangeRevealed` gives every character back the moment
      //: you edit the link. The `# ` the `[[` picker copied out of the target note's first line is the same kind of
      //: thing, and it is the only part of a link's text that is never the note's name.
      //:
      //: The mark starts after it so the chip is drawn around the words alone; `data-doc-wiki` keeps the whole spec,
      //: because that is what the resolver matches against and every link ever written is in that form.
      const marker = /^#{1,6}[ \t]*/.exec(name);
      const markerLength = marker ? marker[0].length : 0;
      //: **`[[Target|Shown]]`: only the shown words are drawn** (the bar is
      //: syntax, like the brackets; `wikiLinkTarget` says where the target
      //: ends). A board reference (`board:12|Title`) keeps its bar: it is
      //: read by `boardEmbedRef`, and its title is the chip's words already.
      //: Offsets are taken from `match[1]`, which `name` is the trimmed copy
      //: of, so leading space is counted.
      const lead = name ? match[1].length - match[1].trimStart().length : 0;
      const bar = wikiLinkTarget(name) === name ? -1 : name.indexOf("|");
      const hasAlias = bar !== -1 && name.slice(bar + 1).trim() !== "";
      const skip = hasAlias ? bar + 1 : markerLength;
      ranges.push(
        Decoration.mark({
          class: "cm-md-wiki",
          attributes: { "data-doc-wiki": name, title: `Open “${(name.startsWith("@") ? wikiLinkShown(name) : wikiLinkTarget(name)) || name}”` },
        }).range(from + 2 + lead + skip, to - 2)
      );
      if (rangeRevealed(from, to)) return;
      hide(from, from + 2 + lead + skip);
      hide(to - 2, to);
    });
  };

  //: `record.cells`, its own set at the lowest precedence: a cell wraps a selection, or "Porcelain" was two grid items on one track.
  const docLiveTablesPass = (c, d) => {
    const { view, doc, sel, ranges, record, focused, touched, rangeRevealed, source, tableSeen, hide } = c;
    const { Decoration, hidden, DocTableCellWidget, DocTableResultWidget, DocTableFilterWidget, DocTableMenuWidget, docCellWords } = d;
    //: **Tables, from the model at the top of this file rather than from the
    //: syntax tree.** The tree's `Table` nodes would be enough to *find* one,
    //: and nothing like enough to edit one: the commands need each cell's own
    //: span with its padding intact, which is exactly what the model keeps and
    //: what makes the round trip through Source byte-exact. Drawing from the
    //: same parse the commands use also means what you see and what Tab moves
    //: through can never be two different opinions about where the cells are.
    //:
    //: The rendering is a CSS grid over the line: the pipes are replaced (they
    //: are syntax, like every other marker in this view), each cell is a mark,
    //: and the line's `display: grid` makes those marks the columns. The
    //: delimiter row is the header's underline and is drawn as one until the
    //: caret arrives on it, which is the rule `---` already follows.
    for (const visible of view.visibleRanges) {
      for (let pos = visible.from; pos <= visible.to && pos <= doc.length; ) {
        const line = doc.lineAt(pos);
        pos = line.to + 1;
        if (tableSeen.has(line.number)) continue;
        tableSeen.add(line.number);
        if (!docTableRowLike(line.text)) continue;
        const table = docTableParse.at(doc, line.from);
        if (!table) continue;
        for (const row of table.rows) tableSeen.add(doc.lineAt(row.from).number);
        record.selFree = false;
        const inTable = focused && sel.from <= table.to && sel.to >= table.from;
        //: **An open menu holds its own opener on screen** (INBOX 290). The
        //: menu is drawn from `focused`, and pressing the kebab can take
        //: focus out of the editor, so without this the act of opening the
        //: menu removed the button that opened it. `aria-expanded` is set by
        //: `openActionMenu` before anything it does can move focus, so it is
        //: true by the time this recomputes. The selection is still inside
        //: the table (nothing moved it), so the menu's commands still act on
        //: the row the person left the caret in.
        const menuHeld =
          !focused &&
          sel.from <= table.to &&
          sel.to >= table.from &&
          !!view.dom.querySelector('.cm-md-table-menu [aria-expanded="true"]');
        //: **The cell being edited is marked** (INBOX 392: "it is hard to
        //: edit things like tables"). With the pipes hidden, the caret was the
        //: only thing saying which cell a keystroke would land in, and a
        //: one-pixel caret in a grid of ruled cells is easy to lose: a ring
        //: round the cell says it at a glance, and follows Tab and Shift+Tab.
        //: Only while the editor has focus, like every other reveal here.
        const activeCell = inTable ? docTableCellAt(table, sel.head) : null;
        //: **The menu rides the row being edited** (INBOX 425 i). It sat at
        //: the end of the header, so in the fourth body row of a four-row
        //: table it was 158px from the caret, and past a screen of rows it was
        //: off screen altogether: the actions for "this row" were drawn on a
        //: different one. The delimiter is the header's underline, so a caret
        //: on it puts the menu on the header.
        const menuCell = docTableCellAt(table, sel.from) || { row: 0, col: 0 };
        const menuRow = menuCell.row === table.delim ? 0 : menuCell.row;
        //: The values formulas read, and the rows a filter hides (a row the
        //: caret is in stays, or typing would vanish under the hand).
        const sheet = docTableParse.calc.values(table);
        const filter = docViewState.tableFilter.of(table);
        const hiddenRows = filter ? docTableParse.calc.hidden(table, filter.col, filter.needle) : [];
        for (let r = 0; r < table.rows.length; r += 1) {
          const row = table.rows[r];
          const rule = r === table.delim && !touched(row.from, row.to);
          if (rule) {
            ranges.push(Decoration.line({ class: "cm-md-table-rule" }).range(row.from));
            hide(row.from, row.to);
            continue;
          }
          //: The count goes on the *line* and the index on each cell: the
          //: line's own template is what makes two rows of the same table
          //: agree about where column three starts, even when one of them
          //: holds fewer cells than the header.
          const grid =
            table.columns <= DOC_TABLE_GRID_MAX
              ? ` cm-md-cols-${table.columns}`
              : " cm-md-table-wide";
          ranges.push(
            Decoration.line({
              class: (r === 0 ? "cm-md-table cm-md-table-head" : "cm-md-table") + grid
                + (hiddenRows.includes(r) && !(focused && sel.from <= row.to && sel.to >= row.from) ? " cm-md-row-hidden" : ""),
            }).range(row.from)
          );
          const body = row.from + row.indent.length;
          hide(row.from, body);
          if (row.lead) hide(body, body + 1);
          for (let c = 0; c < row.cells.length; c += 1) {
            const span = docTableCellSpan(table, r, c);
            const align = table.aligns[c];
            const place = c < DOC_TABLE_GRID_MAX ? ` cm-md-c${c + 1}` : "";
            //: Every row's last cell keeps room for the kebab, since the kebab
            //: now follows the caret from row to row: the room is reserved on
            //: all of them so moving the caret never re-wraps a cell.
            const last = c === row.cells.length - 1 ? (r === 0 && filter ? " cm-md-td-last cm-md-td-filtered" : " cm-md-td-last") : "";
            const active =
              activeCell && activeCell.row === r && activeCell.col === c ? " cm-md-td-active" : "";
            const cls = (align ? `cm-md-td cm-md-td-${align}` : "cm-md-td") + place + last + active;
            const formula = r > table.delim && !(activeCell && activeCell.row === r && activeCell.col === c)
              ? docTableParse.calc.formula(row.cells[c], sheet)
              : null;
            if (formula !== null) {
              ranges.push(Decoration.replace({ widget: new DocTableResultWidget(cls, formula, row.cells[c].trim()) }).range(span.from, span.to));
            } else if (span.to > span.from) {
              const pad = row.cells[c].search(/^ +[^ ]/) + 1; hide(span.from, span.from + pad); docCellWords(record, ranges, rangeRevealed, row.cells[c], cls, span, pad); // the padding space, drawn, indents only the first line
            } else {
              ranges.push(Decoration.widget({ widget: new DocTableCellWidget(cls) }).range(span.from));
            }
            if (c < row.cells.length - 1) hide(span.to, span.to + 1);
          }
          if (row.trail) {
            const last = docTableCellSpan(table, r, row.cells.length - 1);
            hide(last.to, row.to);
          }
          //: The menu goes at the end of the header row, where a table's own
          //: controls sit in every editor the plan names, and is drawn out of
          //: the grid's flow by its class so it cannot become a column of its
          //: own.
          if (r === 0 && filter) {
            const column = (table.rows[0].cells[filter.col] || "").trim() || docViewState.tableFilter.letters(filter.col);
            const shown = table.rows.length - table.delim - 1 - hiddenRows.length;
            ranges.push(
              Decoration.widget({
                widget: new DocTableFilterWidget(
                  `${table.from}:${filter.col}:${filter.needle}:${shown}`,
                  `${column} contains ${filter.needle}: ${shown} of ${table.rows.length - table.delim - 1} rows`,
                  `Filtered, ${shown} of ${table.rows.length - table.delim - 1}`,
                  () => docViewState.tableFilter.set(view, table, null)
                ),
                side: 1,
              }).range(row.to)
            );
          }
          if (r === menuRow && (inTable || menuHeld)) {
            const cell = menuCell;
            //: The *view's* own surface, not the document's: this plugin is
            //: mounted in every note editor too (Phase 8), and a menu that
            //: edited `doc-content` from inside a note would write into
            //: whatever document happened to be open.
            const context = { surface: asSurface(view.contentDOM) || docSurface(), text: source(), table, cell };
            ranges.push(
              Decoration.widget({
                widget: new DocTableMenuWidget(`${table.from}:${cell.row}:${cell.col}:${table.columns}`, context),
                side: 1,
              }).range(row.to)
            );
          }
        }
      }
    }
  };

  const docLiveRhythmPass = (c, d) => {
    const { view, doc, ranges, touched, gutterOn, tree, source } = c;
    const { Decoration } = d;
    //: **The vertical rhythm** (DOCUMENTS_PLAN 17b). Measured (`scratchpad/ui-sweeps/docpage17.js`): every gap between two
    //: blocks was the blank line the writer typed, one 25.6px line of nothing for a paragraph, heading, table and fence
    //: alike, and two blank lines drew twice the gap the rendered view draws. The source's blank line separates blocks,
    //: so it is the blank line that is given the gap, from one small scale of tokens:
    //:
    //: - `cm-md-gap`: between two blocks, `--space-6`;
    //: - `cm-md-gap-major` / `-minor`: above an h1 or h2 / an h3 to h6, `--space-9` / `--space-8`, so a section starts
    //:   visibly apart from the one before it;
    //: - `cm-md-gap-tight`: under a heading, `--space-3`, so it belongs to the text it introduces;
    //: - a second and later blank line of a run keeps the plain gap, so every typed empty line stays.
    //:
    //: **By `line-height`, never by `height`**, which is why the caret does not jump. A blank line's only content is
    //: the `<br>`, so its line height *is* its height, and the caret drawn on it is that tall: arrowing through a gap
    //: moves nothing.
    //:
    //: Never inside a fenced block or the frontmatter, and only in the documents editor: the note editors mount this
    //: plugin too, and a note card is not a page.
    //:
    //: **And not while the line numbers are on** (INBOX 262): a gutter number keeps the editor's line height whatever
    //: its line's height is, so a 16px gap left its number standing 10px into the line below (`docgutter.js`, "9 paints
    //: 10px into 10"). One row, one number, in line with its text is the gutter's contract, and the gutter wins.
    if (view.dom.closest(".doc-editor") && !gutterOn) {
      const fence = (pos) => {
        for (let node = tree.resolveInner(pos, 1); node; node = node.parent) {
          if (node.name === "FencedCode") return true;
        }
        return false;
      };
      const headingLevel = (text) => {
        const atx = /^ {0,3}(#{1,6})(?:[ \t]|$)/.exec(text);
        return atx ? atx[1].length : 0;
      };
      const blank = (n) => n >= 1 && n <= doc.lines && !doc.line(n).text.trim();
      const fmEnd =
        doc.length > 3 && doc.sliceString(0, 4) === "---\n"
          ? (docFrontmatterParse(source()) || { to: -1 }).to
          : -1;
      //: The whole rendered viewport rather than the visible ranges the
      //: other passes walk: this changes line heights, and a line drawn
      //: just below the fold at a full line's height would shrink to its gap
      //: as it scrolled into view, moving the text under the reader's eye.
      {
        const first = doc.lineAt(view.viewport.from).number;
        //: One past the viewport's last line: measured, a document ending in
        //: a newline reported a viewport ending one character short of its
        //: length, so its final empty line was drawn and never given a gap.
        const last = Math.min(doc.lines, doc.lineAt(view.viewport.to).number + 1);
        for (let n = first; n <= last; n += 1) {
          if (!blank(n)) continue;
          const line = doc.line(n);
          if (line.from <= fmEnd || fence(line.from)) continue;
          let cls = "cm-md-gap";
          //: Every typed blank line keeps the plain gap (L-documents-1342): a run once collapsed
          //: to zero tall lines the caret could not be steered through.
          if (!blank(n - 1)) {
            let next = n + 1;
            while (blank(next)) next += 1;
            const below = next <= doc.lines ? headingLevel(doc.line(next).text) : 0;
            const above = n > 1 ? doc.line(n - 1).text : "";
            //: A setext heading's underline is the line above a gap under
            //: a heading just as surely as a `#` line is.
            const underHeading =
              headingLevel(above) ||
              (/^ {0,3}=+[ \t]*$/.test(above) && n > 2 && !blank(n - 2));
            if (below === 1 || below === 2) cls = "cm-md-gap cm-md-gap-major";
            else if (below) cls = "cm-md-gap cm-md-gap-minor";
            else if (underHeading) cls = "cm-md-gap cm-md-gap-tight";
          }
          ranges.push(Decoration.line({ class: cls }).range(line.from));
        }
      }
    }
  };

  const docLiveFrontmatterPass = (c, d) => {
    const { view, doc, ranges, touched, source, hide } = c;
    const { Decoration } = d;
    //: **Properties.** The block is hidden in Live and drawn as the panel
    //: above the editor (`renderDocProperties`), which is the only shape
    //: available: a `Decoration.replace` from a plugin may not contain a line
    //: break, and frontmatter is three lines at the very least. So each line
    //: hides on its own, the way a table's delimiter row does, and a line the
    //: caret is on comes back to full height like every other marker in this
    //: view.
    //:
    //: **Only the lines that are actually in the viewport.** A plugin may not
    //: change the height of a line outside it, which is the same rule the
    //: table loop above follows; the block is at the top of the document, so
    //: in practice this is "unless you have scrolled past it".
    if (doc.length > 3 && doc.sliceString(0, 4) === "---\n") {
      const fm = docFrontmatterParse(source());
      if (fm) {
        const lastLine = fm.closeLine + 1;
        //: Its own set, not the table loop's: that one marks every line it has
        //: looked at, which by this point is every visible line in the
        //: document, and sharing it hid nothing at all (measured: five
        //: frontmatter lines, none marked).
        const seen = new Set();
        for (const visible of view.visibleRanges) {
          if (visible.from > fm.to) continue;
          const first = doc.lineAt(Math.max(0, visible.from)).number;
          const last = doc.lineAt(Math.min(fm.to, Math.max(0, visible.to))).number;
          for (let n = Math.max(1, first); n <= Math.min(lastLine, last); n += 1) {
            if (seen.has(n)) continue;
            seen.add(n);
            const line = doc.line(n);
            if (touched(line.from, line.to)) continue;
            ranges.push(Decoration.line({ class: "cm-md-frontmatter" }).range(line.from));
            hide(line.from, line.to);
          }
        }
      }
    }
  };

  //: `record` collects every reveal this build decided (`probes`, flat
  //: `[from, to, revealed]`) and whether anything read the caret's exact
  //: position rather than "touched or not" (`selFree`: a table's active cell
  //: and its menu row do), which is what lets a caret move skip the rebuild.
  function docLiveBuild(d, view, record = { probes: [], cells: [], selFree: true }) {
    const { Decoration, syntaxTree, hidden } = d;
    const state = view.state;
    const doc = state.doc;
    const sel = state.selection.main;
    const selRanges = state.selection.ranges;
    const ranges = [];
    //: **Nothing is revealed while the editor is not focused.** A selection
    //: exists whether or not anyone is in the editor, and a document just
    //: opened has one at offset 0, which is almost always the title heading:
    //: so every document opened with the rendered view on showed its first
    //: line's "#" before the reader had touched anything. The owner's
    //: sentence is "md formatting should go invisible unless i click back on
    //: that word or section", and an untouched document is the one case where
    //: nobody has clicked on anything at all.
    const focused = view.hasFocus;
    //: `held`: a rendered widget's rule (INBOX 1547), source only while a
    //: selection starts in it, so a drag that crosses a diagram leaves it drawn.
    const probe = (from, to, held = false) => {
      const on = focused && (held ? docLiveSpanTouched.anchorIn(selRanges, from, to) : docLiveSpanTouched(selRanges, from, to));
      record.probes.push(from, to, (on ? 1 : 0) | (held ? 2 : 0));
      return on;
    };
    const widgetRevealed = (from, to) => probe(from, to, true);
    const touched = probe;
    const lineTouched = (pos) => {
      const line = doc.lineAt(pos);
      return touched(line.from, line.to);
    };
    //: **Inline marks reveal per span, block marks per line** (INBOX 1473 b,
    //: which remakes the line rule this file followed since the 28.4px note
    //: below; DESIGN.md, "A markdown mark in Live view").
    //:
    //: A span (`**bold**`, `*em*`, `` `code` ``, `~~struck~~`, `==mark==`, a
    //: link, a `[[wiki link]]`, an escape, a `$math$` range taken whole) shows
    //: its marks while a selection is inside it or touching either end, and
    //: every other span on the line stays rendered: Obsidian's rule, asked for
    //: by name. Nested spans follow from containment: the caret inside `*b*`
    //: in `**a *b* c**` is inside both, and in neither of their neighbours.
    //:
    //: The cost the line rule was chosen to avoid comes back at a span's
    //: right edge, and only there: ArrowLeft from just past `**bold** ` lands
    //: touching the span, its marks appear to the caret's left, and the caret
    //: is drawn one mark's width to the right of where it was (measured 28.4px
    //: for `**` at the time). That is what Obsidian does, and what the owner
    //: asked for; `cm-reveal.js` holds the rest of that walk to "never right".
    //: A click is measured there too: the clicked character keeps its offset
    //: and moves only by the opening mark's width, where the line rule moved
    //: it by every mark before it on the line.
    //:
    //: Block marks (`#`, a list's bullet or number, `>`, a task box, `---`, a
    //: table's rule) keep the line rule, which is also Obsidian's: they sit at
    //: the line's start, and revealing them as the caret crossed a word would
    //: shift the whole line under it. Code fences and Mermaid keep their own
    //: block rule (`blockRevealed`): the fence reveals while the caret is
    //: anywhere in the block.
    const rangeRevealed = (from, to) => probe(from, to);
    const blockRevealed = (from, to) =>
      touched(doc.lineAt(from).from, doc.lineAt(to).to);
    //: Whether the line numbers are showing, read once per build rather than
    //: per fenced block: the fence rows collapse only when they are off, see
    //: the note beside `cm-md-fence-quiet` below.
    const gutterOn = docFenceGutterOn();
    const tree = syntaxTree(state);
    //: The document as one string, at most once per build, for a table's menu
    //: and the frontmatter; a table itself is parsed from its own lines
    //: (`docTableParse.at`).
    let sourceText = null;
    const source = () => {
      if (sourceText === null) sourceText = docStr(doc);
      return sourceText;
    };
    //: A table is drawn once, from whichever of its lines the viewport reaches
    //: first.
    const tableSeen = new Set();
    //: The callouts met so far, for `QuoteMark` (a parent is entered first).
    const calloutSpans = [];

    //: **A replace decoration may not contain a line break, and this is not a
    //: style rule: CodeMirror throws "Decorations that replace line breaks may
    //: not be specified via plugin" and the whole view stops updating.** Every
    //: hidden marker below is one or two characters, which looks safe and is
    //: not: a markdown link's text can wrap across a soft line break, so
    //: `[some\nlabel](url)` puts a newline inside the `](url)` this hides, and
    //: an image's alt text can do the same. The failure lands on one unusual
    //: document, in a plugin nowhere near the link that caused it, which is
    //: the shape this codebase keeps recording. One guard, at the one place
    //: that pushes a replacement.
    const hide = (from, to) => {
      if (to <= from) return;
      if (doc.sliceString(from, to).includes("\n")) return;
      ranges.push(hidden.range(from, to));
    };

  const c = { view, state, doc, sel, selRanges, ranges, record, focused, probe, widgetRevealed, touched, lineTouched, rangeRevealed, blockRevealed, gutterOn, tree, source, tableSeen, calloutSpans, hide };
  for (const visible of view.visibleRanges) {
    docLiveTreePass(c, d, visible);
    docLiveScanPass(c, d, visible);
    docCite.live(c, d, visible);
    docRefs.live(c, d, visible);
  }
  docLiveTablesPass(c, d);
  docLiveRhythmPass(c, d);
  docLiveFrontmatterPass(c, d);

    //: Sorted by CodeMirror rather than by hand: the tree walk and the two
    //: regex passes produce ranges in three different orders, and a set built
    //: out of order throws rather than drawing something wrong, which is the
    //: right way round but is still a crash if it is left to chance.
    return Decoration.set(ranges, true);
  }

  //: **A key inside one paragraph rebuilds that paragraph** (audit 1102 DX1), with the line
  //: above and below it for the blank-line gaps, instead of every visible line: 6 ms of a
  //: key at 4x CPU in the 3,120-line document went on the visible rebuild. The rest of the
  //: set is mapped through the edit. Only where nothing outside can depend on the
  //: paragraph's words: the change has no line break, the caret starts and ends inside it,
  //: the block is a paragraph or a task under nothing but lists both before and after (a
  //: quote is out: a callout's kind is its first line), the block after it is unmoved, and
  //: the lines hold no table row, no `$$` and no frontmatter. Anything else is null, and
  //: the plugin rebuilds as before. `tests/test_doc_typing_dx1.py` compares the two.
  //: An ATX heading too (L342): the gate's keys at the H1's start rebuilt every visible line, 60 to
  //: 80 ms raw against 30. A heading's words reach outside its line only through a `[TOC]` widget
  //: (declined below) and, when the line stops or starts being a heading, the gap classes of the
  //: blank lines round it, so then the region takes in the blank run above as well.
  const DOC_LIVE_PATCH_LEAF = new Set(["Paragraph", "Task", "ATXHeading1", "ATXHeading2", "ATXHeading3", "ATXHeading4", "ATXHeading5", "ATXHeading6"]);
  const docLiveIsHeading = (name) => name.startsWith("ATXHeading");
  const DOC_LIVE_PATCH_UNDER = new Set(["Document", "BulletList", "OrderedList", "ListItem"]);
  //: `from` steps over spaces first: a block starts at its first non-space, so a space typed at a
  //: line's very start (the gate's first key, before the H1's `#`) sits outside the block it indents.
  const docLivePatchLeaf = (tree, doc, from, to) => {
    if (tree.length < to) return null;
    const end = doc.lineAt(from).to;
    let at = from;
    while (at < end && (doc.sliceString(at, at + 1) === " " || doc.sliceString(at, at + 1) === "\t")) at += 1;
    for (const side of [1, -1]) {
      for (let node = tree.resolveInner(at, side); node; node = node.parent) {
        if (DOC_LIVE_PATCH_LEAF.has(node.name)) {
          if (node.from > at || node.to < to) break;
          const chain = [];
          for (let up = node.parent; up; up = up.parent) {
            if (!DOC_LIVE_PATCH_UNDER.has(up.name)) return null;
            chain.push(up);
          }
          return { node, chain };
        }
      }
    }
    return null;
  };
  function docLivePatchRegion(syntaxTree, update, visible) {
    const { startState, state, changes, view } = update;
    let fromA = Infinity, toA = -1, fromB = Infinity, toB = -1, broken = false;
    changes.iterChanges((fa, ta, fb, tb, inserted) => {
      if (inserted.lines > 1 || startState.doc.sliceString(fa, ta).includes("\n")) broken = true;
      fromA = Math.min(fromA, fa);
      toA = Math.max(toA, ta);
      fromB = Math.min(fromB, fb);
      toB = Math.max(toB, tb);
    });
    if (broken || toA < 0) return null;
    const was = docLivePatchLeaf(syntaxTree(startState), startState.doc, fromA, toA);
    const now = was && docLivePatchLeaf(syntaxTree(state), state.doc, fromB, toB);
    if (!now || was.chain.length !== now.chain.length) return null;
    const retyped = was.node.name !== now.node.name;
    const heading = docLiveIsHeading(was.node.name) || docLiveIsHeading(now.node.name);
    //: A paragraph that becomes a heading (or the other way) only at the top level: a list item's
    //: bullet and a task's box are drawn from the item's first block.
    if (retyped && (!heading || now.chain.length !== 1)) return null;
    //: The leaf's start may map either side of a key typed right at it: into the block, or before
    //: it as the indent that moved it.
    const same = (a, b) => (a.name === b.name || (a === was.node && retyped))
      && (changes.mapPos(a.from, -1) === b.from || (a === was.node && changes.mapPos(a.from, 1) === b.from))
      && changes.mapPos(a.to, 1) === b.to;
    if (!same(was.node, now.node) || was.chain.some((a, i) => !same(a, now.chain[i]))) return null;
    const top = (hit) => (hit.chain.length > 1 ? hit.chain[hit.chain.length - 2] : hit.node);
    const nextA = top(was).nextSibling;
    const nextB = top(now).nextSibling;
    if (!nextA !== !nextB || (nextA && !same(nextA, nextB))) return null;
    const doc = state.doc;
    let first = Math.max(1, doc.lineAt(now.node.from).number - 1);
    if (retyped) while (first > 1 && !doc.line(first).text.trim() && !doc.line(first - 1).text.trim()) first -= 1;
    if (heading && view.visibleRanges.some((r) => /\[toc\]/i.test(doc.sliceString(r.from, r.to)))) return null;
    const last = Math.min(doc.lines, doc.lineAt(now.node.to).number + 1);
    const region = { from: doc.line(first).from, to: doc.line(last).to };
    const old = { from: startState.doc.line(first).from, to: startState.doc.line(last).to };
    const inside = (sel, r) => sel.ranges.every((range) => range.from >= r.from && range.to <= r.to);
    if (!inside(startState.selection, old) || !inside(state.selection, region)) return null;
    for (let n = first; n <= last; n += 1) if (docTableRowLike(doc.line(n).text)) return null;
    //: Drawn from more than their own lines: display maths, and a citation, whose words come from every source (`docCite`).
    const around = doc.sliceString(region.from, region.to) + startState.doc.sliceString(old.from, old.to);
    if (docRefs.redraws(around, heading, view)) return null;
    if (doc.length > 3 && doc.sliceString(0, 4) === "---\n") {
      const fm = docFrontmatterParse(doc.sliceString(0, region.from));
      if (!fm || fm.to >= region.from) return null;
    }
    //: The view's lines have to be the old ones moved by the edit, or lines the patch never
    //: looks at would have come into view.
    const ranges = [...view.visibleRanges, view.viewport];
    if (ranges.length !== visible.length / 2) return null;
    for (let i = 0; i < ranges.length; i += 1) {
      if (changes.mapPos(visible[2 * i], -1) !== ranges[i].from || changes.mapPos(visible[2 * i + 1], 1) !== ranges[i].to) return null;
    }
    return { region, old };
  }
  //: What Live builds from: the lines in view, and the caret's own line when it is scrolled away, because
  //: the engine draws that one too (`viewports`) and measures it. Left raw, a link with a long address was
  //: 45 rows there and one row in view, and the page's length changed with every pass (L-documents-3255).
  const docLiveSeen = (view) => {
    const away = (view.viewState?.viewports || []).filter((r) => r.to < view.viewport.from || r.from > view.viewport.to);
    if (!away.length) return view;
    const visibleRanges = [...view.visibleRanges, ...away].sort((a, b) => a.from - b.from);
    return { state: view.state, hasFocus: view.hasFocus, dom: view.dom, contentDOM: view.contentDOM, visibleRanges, viewport: view.viewport };
  };
  const docLiveVisibleOf = (view) => [...view.visibleRanges, view.viewport].flatMap((r) => [r.from, r.to]);

  //: A click on a wiki chip, a callout's kind button or fold, a footnote mark, or a link with the open key held.
  function docLiveMousedown(event, view) {
    const target = event.target;
    //: A callout's line from where its button is drawn now, not where it was built.
    const lineOf = (el, at) => (view ? view.state.doc.lineAt(view.posAtDOM(el)).from : Number(at));
    if (!(target instanceof Element)) return false;
    const wiki = target.closest("[data-doc-wiki]");
    if (wiki) {
      event.preventDefault();
      event.stopPropagation();
      //: Through the same resolution the preview's own chips use, so a
      //: name that resolves in one view resolves in the other.
      docOpenWikiTarget(wiki.dataset.docWiki);
      return true;
    }
    const kindButton = target.closest("[data-doc-callout-kind]");
    if (kindButton) {
      event.preventDefault();
      event.stopPropagation();
      const box = kindButton.getBoundingClientRect();
      docCalloutKindMenu(lineOf(kindButton, kindButton.dataset.docCalloutKind), box.left, box.bottom + 4, view);
      return true;
    }
    const fold = target.closest("[data-doc-callout-fold]");
    if (fold) {
      event.preventDefault();
      event.stopPropagation();
      docToggleCalloutFold(lineOf(fold, fold.dataset.docCalloutFold), view || docCmView);
      return true;
    }
    const note = target.closest("[data-doc-footnote]");
    if (note) {
      event.preventDefault();
      event.stopPropagation();
      docGoToFootnote(note.dataset.docFootnote);
      return true;
    }
    const cited = target.closest("[data-doc-cite]");
    if (cited) {
      event.preventDefault();
      event.stopPropagation();
      docCite.edit(cited.dataset.docCite);
      return true;
    }
    const link = target.closest("[data-doc-href]");
    if (link && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      docOpenLink(link.dataset.docHref);
      return true;
    }
    return false;
  }

  //: The one place a source offset becomes a rendered thing. Everything here is
  //: computed from the lezer markdown tree (`syntaxTree`) over the visible
  //: ranges only, except the two constructs the tree does not know about:
  //: `==highlight==`, which is not markdown, and `[[wiki links]]`, which are
  //: this app's own. Those two are found by a regex over the visible text and
  //: are skipped inside code, which is the same rule `layerDocWikiLinks` has
  //: always followed in the preview.
  function docLivePlugin(CM) {
    if (docLivePluginCache) return docLivePluginCache;
    const { Decoration, ViewPlugin, EditorView, WidgetType } = CM.view;
    const { syntaxTree } = CM.language;
    const hidden = Decoration.replace({});
    const W = { ...Kit.docLiveWidgets(CM), ...docCite.widgets(CM), ...docRefs.widgets(CM), DocRunWidget: docRunWidget(CM.view) };
    const d = { Decoration, EditorView, syntaxTree, hidden, ...W };


    docLivePluginCache = ViewPlugin.fromClass(
      class {
        constructor(view) {
          this.rebuild(view);
          this.gutterOn = docFenceGutterOn();
          //: **The link cue while the open key is held** (L-documents-66, DOCUMENTS_PLAN section 15 item 3). A link opens on
          //: Ctrl+click (Meta on a Mac), so while that key is down the editor root wears `doc-mod-held` and a chip draws its underline
          //: heavier (VS Code's cue). Window-level, because the key goes down with the pointer anywhere. A held key whose release this
          //: window never sees (focus left, the tab hid) would leave the class on, so blur and a hidden tab clear it; `destroy` takes all four off.
          //: Guarded: the patch-equals-rebuild harness (test_doc_typing_dx1) builds this plugin in a context whose window has no listeners.
          if (typeof window?.addEventListener !== "function") return;
          this.modHeld = (event) => view.dom.classList.toggle("doc-mod-held", event.type !== "blur" && event.type !== "visibilitychange" && (event.ctrlKey || event.metaKey));
          window.addEventListener("keydown", this.modHeld);
          window.addEventListener("keyup", this.modHeld);
          window.addEventListener("blur", this.modHeld);
          document.addEventListener("visibilitychange", this.modHeld);
        }
        destroy() {
          if (!this.modHeld) return;
          window.removeEventListener("keydown", this.modHeld);
          window.removeEventListener("keyup", this.modHeld);
          window.removeEventListener("blur", this.modHeld);
          document.removeEventListener("visibilitychange", this.modHeld);
          this.modHeld({ type: "blur" });
        }
        rebuild(view) {
          this.visible = docLiveVisibleOf(view);
          view = docLiveSeen(view);
          this.record = { probes: [], cells: [], selFree: true };
          this.decorations = docMeasureNextFrame.hidden.ahead(docLiveBuild(d, view, this.record), view, syntaxTree(view.state).length);
          this.cells = Decoration.set(this.record.cells, true);
        }
        //: The paragraph's decorations built again from a view that sees only its lines, laid
        //: into the old set mapped through the edit (`docLivePatchRegion` says when that is exact).
        patch(update) {
          const hit = docLivePatchRegion(syntaxTree, update, this.visible);
          if (!hit) return false;
          const { region, old } = hit;
          const view = update.view;
          const probes = [];
          const was = this.record.probes;
          for (let i = 0; i < was.length; i += 3) {
            if (was[i] >= old.from && was[i + 1] <= old.to) continue;
            probes.push(update.changes.mapPos(was[i], -1), update.changes.mapPos(was[i + 1], 1), was[i + 2]);
          }
          if (!docLiveRevealSame(probes, update.state.selection.ranges)) return false;
          const record = { probes: [], cells: [], selFree: true };
          const part = docLiveBuild(
            d,
            { state: update.state, hasFocus: view.hasFocus, dom: view.dom, contentDOM: view.contentDOM, visibleRanges: [region], viewport: region },
            record
          );
          const add = [];
          part.between(region.from, region.to, (from, to, value) => {
            if (from >= region.from) add.push(value.range(from, to));
          });
          this.decorations = this.decorations.map(update.changes).update({
            filter: (from) => from < region.from || from > region.to,
            filterFrom: region.from,
            filterTo: region.to,
            add,
            sort: true,
          });
          this.cells = this.cells.map(update.changes); //: a patch never touches a table (`docLivePatchRegion`)
          this.record = { probes: probes.concat(record.probes), selFree: this.record.selFree && record.selFree };
          this.visible = docLiveVisibleOf(view);
          return true;
        }
        update(update) {
          //: Selection as well as document and viewport: the whole idea of this view is that markers appear when the
          //: caret enters what they mark, so a caret move is a repaint. Focus too, since the markers are down
          //: entirely while the editor is not focused (`focused` in `build`): without this the reveal would wait for
          //: the first caret move after a click rather than happening on the click.
          //:
          //: And the line numbers, because one decoration reads them (`cm-md-fence-quiet`, whose note in the theme
          //: says why). Toggling them reaches the engine as a compartment reconfigure, which is an update with none
          //: of the four flags above set, so without this the fence rows kept whichever shape they were built with
          //: and the collision came back the moment the numbers went on. Compared as a value rather than sniffed out
          //: of `update.transactions`: the preference is what the decoration actually depends on, and a reconfigure
          //: that does not change it should not cost a rebuild.
          //:
          //: And the parse. The markdown parser works in slices, so a viewport that moves into a long document (a
          //: jump, a dragged scrollbar, a search hit) can arrive somewhere the tree has not reached yet; the build
          //: then reads the partial tree, finds no headings, and draws plain text. The parser catching up sets none
          //: of the flags above, so the lines stayed raw until the next keystroke or scroll. Measured
          //: (`doclonglive.js`): in a 21k-word document a jump to 30% drew its heading as `### Section`, still so
          //: 2.5s later. Compared as the tree object, a pointer check, so a keystroke inside a stable tree costs
          //: nothing extra.
          const gutterOn = docFenceGutterOn();
          if (update.docChanged && !update.focusChanged && gutterOn === this.gutterOn && this.patch(update)) return;
          const other = update.docChanged || update.viewportChanged || update.focusChanged
            || gutterOn !== this.gutterOn
            || syntaxTree(update.startState) !== syntaxTree(update.state)
            || CM.language.foldedRanges(update.startState) !== CM.language.foldedRanges(update.state) // a toggle's arrow
            || update.transactions?.some((tr) => tr.isUserEvent("redraw")); // a staged picture's bytes came back (held-files.js)
          if (!other && !update.selectionSet) return;
          //: **A caret move rebuilds only when it flips a reveal** (INBOX 1473
          //: b). With marks per span, most moves stay inside one span or
          //: between two, and the decorations they would rebuild are the ones
          //: already drawn; a table reads the exact caret, so it always does.
          if (!other && this.record.selFree && (!update.view.hasFocus
              || docLiveRevealSame(this.record.probes, update.state.selection.ranges))) return;
          this.gutterOn = gutterOn;
          this.rebuild(update.view);
        }
      },
      {
        decorations: (plugin) => plugin.decorations,
        provide: (plugin) => [
          CM.state.Prec.lowest(EditorView.decorations.of((view) => view.plugin(plugin)?.cells || Decoration.none)),
          EditorView.atomicRanges.of((view) => stagedAtoms(Decoration, view.state.doc)),
        ],
        eventHandlers: {
          mousedown: docLiveMousedown,
        },
      }
    );
    return docLivePluginCache;
  }

  //: **List styles, kept in the markdown** (INBOX 1696 cc; DOCUMENTS_PLAN decision 40).
  //: The marker is the style, so every view and the export read it: `-` dots,
  //: `*` circles, `+` squares (CommonMark's three bullets, and a change of marker
  //: starts a new list there), a dash is `-` with two spaces, `1.` and `1)`
  //: numbers, `a.` letters and `i.` roman numerals (plain text elsewhere, which
  //: reads the same). The live view, the List and Numbered menus and the paste
  //: fix all go through this one block.
  // list-styles:begin
  globalThis.docLists = (() => {
    const ROMAN = [["m", 1000], ["cm", 900], ["d", 500], ["cd", 400], ["c", 100], ["xc", 90], ["l", 50], ["xl", 40], ["x", 10], ["ix", 9], ["v", 5], ["iv", 4], ["i", 1]];
    const toRoman = (n) => {
      let out = "";
      let rest = n;
      for (const [r, v] of ROMAN) while (rest >= v) { out += r; rest -= v; }
      return out;
    };
    const fromRoman = (s) => {
      let n = 0;
      let rest = s;
      for (const [r, v] of ROMAN) while (rest.startsWith(r)) { n += v; rest = rest.slice(r.length); }
      return rest || !n || toRoman(n) !== s ? 0 : n;
    };
    const toAlpha = (n) => {
      let out = "";
      let rest = n;
      while (rest > 0) { rest -= 1; out = String.fromCharCode(97 + (rest % 26)) + out; rest = Math.floor(rest / 26); }
      return out;
    };
    //: The two letter runs: the style, the token it starts at, and a token's number (0 when it is not one).
    const RUNS = [["alpha", "a", (t) => (t.length === 1 ? t.charCodeAt(0) - 96 : 0)], ["roman", "i", fromRoman]];
    const BULLET = { disc: "-", circle: "*", square: "+", dash: "-" };
    const LINE = /^([ \t]*)(?:([-*+])( +)(\[[ xX]\] )?|(\d{1,9})([.)]) +|([a-z]{1,6})([.)]) +)/;
    //: One line as a list item, or null. A letter token is only a candidate here (`classify`).
    const parse = (text) => {
      const m = LINE.exec(text);
      if (!m) return null;
      if (m[2]) {
        const task = Boolean(m[4]);
        const two = m[3].length >= 2 && m[3].length <= 3 && /\S/.test(text.slice(m[0].length));
        const style = { "*": "circle", "+": "square" }[m[2]] ?? (!task && two ? "dash" : "disc");
        return { kind: "bullet", style, indent: m[1], head: m[1].length + 1 + m[3].length, task };
      }
      if (m[5]) return { kind: "ordered", style: m[6] === "." ? "decimal" : "paren", indent: m[1], head: m[0].length, token: m[5] };
      return { kind: "ordered", style: "", letters: true, indent: m[1], head: m[0].length, token: m[7] };
    };
    //: Every line parsed, a letter run accepted only as a run: `a.` starts letters,
    //: `i.` starts roman numerals, and the next item continues either; a sentence
    //: that merely opens "A. Smith" is not a list because nothing follows it.
    const classify = (lines) => {
      const out = [];
      lines.forEach((text, i) => {
        const it = parse(text);
        if (it?.letters) {
          //: The nearest line at this level or above it: a deeper sublist between two letters (a, i, b) does not end the run.
          let k = i - 1;
          while (k >= 0 && out[k] && out[k].indent.length > it.indent.length) k -= 1;
          const prev = out[k];
          const same = prev && prev.indent === it.indent;
          const t = it.token;
          //: A letter run continues the item before it at this level (a, b or i, ii), or starts at its first letter.
          const run = RUNS.find(([style, first, value]) => value(t) && ((same && prev.style === style && value(prev.token) + 1 === value(t)) || t === first));
          if (run) it.style = run[0];
          else { out.push(null); return; }
        }
        out.push(it);
      });
      return out;
    };
    const marker = (style, n) => {
      if (style in BULLET) return BULLET[style] + (style === "dash" ? "  " : " ");
      return `${style === "alpha" ? toAlpha(n) : style === "roman" ? toRoman(n) : n}${style === "paren" ? ")" : "."} `;
    };
    //: The lines from..to (inclusive) of a document in `style`: the list they are in, at their
    //: own level (nested items keep theirs), or the selected lines made into a new one.
    const restyle = (lines, from, to, style) => {
      const cls = classify(lines);
      let pivot = -1;
      for (let i = from; i <= to && pivot < 0; i += 1) if (cls[i]) pivot = i;
      if (pivot < 0) {
        let n = 0;
        return { from, to, lines: lines.slice(from, to + 1).map((text) => {
          if (!text.trim()) return text;
          n += 1;
          const lead = /^[ \t]*/.exec(text)[0];
          return lead + marker(style, n) + text.slice(lead.length);
        }) };
      }
      const indent = cls[pivot].indent;
      //: One list is one marker style at one level (CommonMark starts a new list where the
      //: marker changes), with anything nested deeper or indented under it.
      const own = (j) => cls[j].indent === indent && cls[j].style === cls[pivot].style;
      const member = (j) => lines[j].trim() && (cls[j] ? own(j) || cls[j].indent.length > indent.length : /^[ \t]+\S/.test(lines[j]));
      //: A blank line joins a loose list when the next line that way is this list's own item.
      const bridged = (j, step) => {
        let k = j;
        while (k >= 0 && k < lines.length && !lines[k].trim()) k += step;
        return k >= 0 && k < lines.length && cls[k] && own(k);
      };
      //: How far the list runs from the pivot in one direction (-1 up, 1 down).
      const reach = (step) => {
        let at = pivot;
        while (lines[at + step] !== undefined && (member(at + step) || (!lines[at + step].trim() && bridged(at + step, step)))) at += step;
        return at;
      };
      const lo = Math.min(reach(-1), from);
      const hi = Math.max(reach(1), to);
      let n = 0;
      const out = lines.slice(lo, hi + 1).map((text, k) => {
        const it = cls[lo + k];
        if (!it || it.indent !== indent || it.task) return text;
        n += 1;
        return indent + marker(style, n) + text.slice(it.head);
      });
      return { from: lo, to: hi, lines: out };
    };
    //: A bullet pasted from a web page or a word processor: a Unicode dash, "•", "◦" or "▪" opening a line.
    const LOOK = /^([ \t]*)[\u2010-\u2014\u2022\u25E6\u25AA][ \t]+(?=\S)/gm;
    //: What Enter does at the end of the last of `lines` when it is a letter, roman or dash item, which
    //: the markdown keymap does not continue: `{ insert }` is the next marker after a newline, `{ exit }`
    //: the text an empty item becomes (its level out, as `docListEnter` does for the others). Null leaves
    //: Enter alone: not such an item, a task, or a letter run past `z`.
    const enter = (lines) => {
      const i = lines.length - 1;
      const it = classify(lines)[i];
      if (!it) return null;
      const text = lines[i];
      const empty = !text.slice(it.head).trim();
      if (it.kind === "bullet" ? it.style !== "dash" || it.task : it.style !== "alpha" && it.style !== "roman") return null;
      if (empty) return { exit: it.indent + "- " };
      if (it.kind === "bullet") return { insert: `\n${it.indent}-  ` };
      const n = valueOf(it);
      return n === 26 && it.style === "alpha" ? null : { insert: `\n${it.indent}${marker(it.style, n + 1)}` };
    };
    const pasteFix = (text, first = true) => {
      const cut = first ? 0 : text.indexOf("\n") + 1 || text.length;
      return text.slice(0, cut) + text.slice(cut).replace(LOOK, "$1- ");
    };
    const MENUS = {
      ul: ["{name:bulletStyles}", [["disc", "ph:dot-outline Dots", "- item"], ["circle", "ph:circle Circles", "* item"], ["square", "ph:square Squares", "+ item"], ["dash", "ph:minus Dashes", "-  item (two spaces)"]]],
      ol: ["Numbering styles", [["decimal", "1. Numbers", "1. item"], ["paren", "1) Numbers with a bracket", "1) item"], ["alpha", "a. Letters", "a. item"], ["roman", "i. Roman numerals", "i. item"]]],
    };
    //: The selected lines (or the caret's) restyled through the editor's own box, one undo step.
    const apply = (style) => {
      const box = docSurfaceById("doc-content");
      if (!box) return;
      docUndoBreak();
      const { selectionStart: s, selectionEnd: e, value } = box;
      const lines = value.split("\n");
      const first = value.slice(0, s).split("\n").length - 1;
      const last = Math.max(first, value.slice(0, e).split("\n").length - 1 - (e > s && value[e - 1] === "\n" ? 1 : 0));
      const done = restyle(lines, first, last, style);
      const at = lines.slice(0, done.from).reduce((sum, line) => sum + line.length + 1, 0);
      const body = done.lines.join("\n");
      box.value = [...lines.slice(0, done.from), ...done.lines, ...lines.slice(done.to + 1)].join("\n");
      box.setSelectionRange(at, at + body.length);
      finishMarkdownEdit(box, "doc-content");
    };
    //: List's and Numbered's styles, each as its button's own arrow (the kebab recipe), mounted once.
    const mount = () => {
      if (typeof kebabMenu !== "function") return;
      for (const [md, [label, rows]] of Object.entries(MENUS)) {
        const button = document.querySelector(`#doc-toolbar [data-md="${md}"]`);
        if (!button || button.nextElementSibling?.classList.contains("doc-list-styles")) continue;
        const wrap = kebabMenu(rows.map(([style, words, example]) => ({ label: words, title: example, run: () => apply(style) })), appName.fill(label));
        for (const el of wrap.querySelectorAll("[aria-label]")) { el.dataset.sayLabel = label; if (el.title) el.dataset.sayTitle = label; }
        wrap.classList.add("doc-list-styles"); wrap.querySelector?.(".ph-dots-three")?.classList.replace("ph-dots-three", "ph-caret-down");
        button.after(wrap);
      }
    };
    const pasted = (event) => {
      const view = typeof docCmView === "undefined" ? null : docCmView;
      if (!view || !view.dom.contains(event.target) || view.dom.classList.contains("doc-content-code") || view.state.readOnly) return;
      const text = event.clipboardData?.getData("text/plain");
      if (!text) return;
      const caret = view.state.selection.main.from;
      const line = view.state.doc.lineAt(caret);
      const fixed = pasteFix(text, !/\S/.test(view.state.sliceDoc(line.from, caret)));
      if (fixed === text) return;
      event.preventDefault();
      event.stopPropagation();
      view.dispatch({ ...view.state.replaceSelection(fixed), scrollIntoView: true, userEvent: "input.paste" });
    };
    if (typeof window !== "undefined" && window.addEventListener) {
      window.addEventListener("paste", pasted, true);
      mount();
    }
    //: L-documents-244: Tab on a numbered item nests it and moves it down the 1, a, i cycle; Shift+Tab
    //: moves it back out. The item carries on the nearest sibling at its new level (its style and next
    //: number) when there is one, else starts the new level's cycle at 1, a or i. Null leaves Tab to the editor.
    const CYCLE = ["decimal", "alpha", "roman"];
    const valueOf = (c) => (c.style === "decimal" ? Number(c.token) : RUNS.find((r) => r[0] === c.style)?.[2](c.token) ?? 0);
    const tab = (rows, out) => {
      const at = rows.length - 1;
      const cls = classify(rows);
      const it = cls[at];
      if (!it || it.kind !== "ordered" || !CYCLE.includes(it.style)) return null;
      const indent = out ? it.indent.slice(0, Math.max(0, it.indent.length - 2)) : it.indent + "  ";
      if (out && indent === it.indent) return null;
      let style = CYCLE[(CYCLE.indexOf(it.style) + (out ? 2 : 1)) % 3];
      let n = 1;
      for (let j = at - 1; j >= 0 && cls[j]; j -= 1) {
        if (cls[j].indent.length < indent.length) break;
        if (cls[j].indent === indent && cls[j].kind === "ordered" && CYCLE.includes(cls[j].style) && valueOf(cls[j])) {
          style = cls[j].style;
          n = valueOf(cls[j]) + 1;
          break;
        }
      }
      return indent + marker(style, n) + rows[at].slice(it.head);
    };
    return { parse, classify, restyle, enter, tab, pasteFix, marker, mount, apply, bulletStyle: (text) => { const it = parse(text); return it?.kind === "bullet" ? it.style : "disc"; } };
  })();
  // list-styles:end

  //: The file's surface: what other files call.
  Object.assign(window, { docLivePlugin });
})();
