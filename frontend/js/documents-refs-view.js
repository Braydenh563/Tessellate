// documents-refs-view.js: a document's references drawn: captions and their numbers, cross-references that jump, the
// lists of figures and tables, the index and a bibliography of chosen sources, in Read, on paper and in the editor.
// documents-refs.js holds what each reads and touches no page. What other files call is `docRefs`.
(() => {
  const Refs = window.RefsEngine;
  //: A mark's place through the Markdown renderer is one private-use character: no heading id or word reads it. The upper
  //: range stands for a block of its own (a caption, a list), which `docRenderFlow` renders apart.
  const INLINE = 0xe100;
  const BLOCK = 0xf000;
  const HELD = /[\ue100-\ue8ff\uf000-\uf2ff]/g;
  const ALONE = /^[\uf000-\uf2ff]/;
  const MOST = 0x300;
  let runs = 0;

  const el = (tag, className, words) => {
    const box = document.createElement(tag);
    if (className) box.className = className;
    if (words !== undefined) box.textContent = words;
    return box;
  };

  //: The entries for these sources only, worded and ordered by the citation plan of a text holding just them.
  //: The entries of each `[Bibliography: a, b]` line in order, for a file whose style only the page can write.
  const chosen = (text) => Refs.scan(text).lists.filter((one) => one.kind === "bibliography").map((one) => bibliography(text, one.keys));

  function bibliography(text, keys) {
    const wanted = new Set(keys);
    const lines = String(text).split("\n").filter((line) => wanted.has(/^\[@([^\]\s]{1,40})\]:/.exec(line)?.[1]));
    return CiteEngine.plan(lines.join("\n"), CiteEngine.styleOf(text).id)?.entries.map((one) => one.text) || [];
  }

  const HEADS = { figures: "Figures", tables: "Tables", index: "Index", bibliography: "" };
  const NONE = {
    figures: "No figures yet. A line reading “Figure: Words” by a picture makes the first.",
    tables: "No tables yet. A line reading “Table: Words” by a table makes the first.",
    index: "No index entries yet. Select words, then References, Mark for the index.",
    bibliography: "None of these sources is written in this document yet.",
  };

  //: One drawn list. `link(line, words, mark)` makes the link to a place, the only thing that differs between the page
  //: and the editor.
  function listNode(list, found, text, link) {
    const box = el("nav", `doc-ref-list is-${list.kind}`);
    box.setAttribute("aria-label", HEADS[list.kind] || "Bibliography");
    if (HEADS[list.kind]) box.append(el("p", "doc-ref-head", HEADS[list.kind]));
    if (list.kind === "bibliography") {
      const rows = bibliography(text, list.keys);
      if (!rows.length) box.append(el("p", "doc-ref-none", NONE.bibliography));
      const ul = el("ul", "doc-cite-list");
      for (const row of rows) {
        const item = el("li");
        appendInline(item, row);
        docCite.fullAddresses(item);
        ul.append(item);
      }
      box.append(ul);
      return box;
    }
    const ul = el("ul", "doc-ref-rows");
    if (list.kind === "index") {
      const groups = Refs.indexOf(found);
      const row = (one, sub) => {
        const item = el("li", sub ? "doc-index-sub" : "");
        item.append(el("span", "doc-index-term", one.term));
        one.places.forEach((place, at) => item.append(at ? ", " : " ", link(found.marks[place.mark].line, place.name, place.mark)));
        return item;
      };
      for (const group of groups) {
        ul.append(el("li", "doc-index-letter", group.letter));
        for (const one of group.entries) {
          const item = row(one);
          if (one.subs.length) {
            const inner = el("ul");
            inner.append(...one.subs.map((sub) => row(sub, true)));
            item.append(inner);
          }
          ul.append(item);
        }
      }
    } else {
      for (const one of found.captions.filter((each) => `${each.kind}s` === list.kind)) {
        const item = el("li");
        item.append(link(one.line, Refs.figureLine(one)));
        ul.append(item);
      }
    }
    box.append(ul.firstChild ? ul : el("p", "doc-ref-none", NONE[list.kind]));
    return box;
  }

  const missingNode = () => {
    const box = el("span", "doc-xref is-missing", Refs.MISSING);
    box.title = "What it pointed at is gone";
    return box;
  };

  //: Endnotes are the notes under a heading: the writer's own "Notes" or "Endnotes" with nothing under it, else one
  //: added here.
  function endnotes(container) {
    const notes = container.querySelector("section.md-footnotes");
    if (!notes) return;
    const own = [...container.querySelectorAll("h1, h2, h3, h4, h5, h6")].find((head) => {
      const next = head.nextElementSibling;
      return /^(?:end)?notes$/i.test(head.textContent.trim()) && (!next || next === notes || /^H[1-6]$/.test(next.tagName));
    });
    notes.classList.add("is-endnotes");
    if (own) own.after(notes);
    else notes.prepend(el("h4", "doc-endnotes-head", "Endnotes"));
  }

  //: `body` is the document without its properties, `text` the whole of it. The renderer is given `text` of the answer,
  //: and `finish` runs on what it drew. One line in, one line out, so every line number stays.
  function forPage(body, text = body) {
    const atEnd = Refs.notesAtEnd(text);
    if (!Refs.ANY.test(body)) return { text: body, finish: atEnd ? endnotes : () => {} };
    const found = Refs.scan(body);
    const lines = body.split("\n");
    const hidden = Refs.masked(lines);
    const run = ++runs;
    const id = (name) => `ref-${run}-${name}`;
    const inline = [];
    const blocks = [];
    const hold = (into, base, one) => (into.length < MOST ? String.fromCharCode(base + into.push(one) - 1) : "");
    const lists = new Map(found.lists.filter((one) => one.kind !== "toc").map((one) => [one.line, one]));
    const captions = new Map(found.captions.map((one) => [one.line, one]));
    const items = new Map([...found.headings, ...found.items].map((one) => [one.line, one]));
    const marks = new Map();
    found.marks.forEach((one, at) => marks.set(`${one.line}:${one.at}`, at));
    const out = lines.map((raw, index) => {
      if (lists.has(index)) return hold(blocks, BLOCK, { list: lists.get(index) });
      const edits = [];
      for (const hit of hidden[index].matchAll(Refs.REF)) {
        const one = found.ids.get(hit[1]);
        if (one && one.reads === null) continue;
        edits.push([hit.index, hit.index + hit[0].length, hold(inline, INLINE, one ? { ref: hit[1], reads: one.reads } : { missing: true })]);
      }
      for (const hit of hidden[index].matchAll(/[ \t]?%%index:[^%\n]*%%/g)) {
        const at = marks.get(`${index}:${hit.index + (hit[0].startsWith("%") ? 0 : 1)}`);
        edits.push([hit.index, hit.index + hit[0].length, at === undefined ? "" : hold(inline, INLINE, { at: `m${at}` })]);
      }
      let line = raw;
      for (const [from, to, said] of edits.sort((a, b) => b[0] - a[0])) line = line.slice(0, from) + said + line.slice(to);
      const caption = captions.get(index);
      if (caption) return hold(blocks, BLOCK, { caption }) + line.replace(Refs.CAPTION, " ").replace(Refs.AT_END, "");
      const target = items.get(index);
      //: Where its `^id` stood, so a list mark or a task's box stays first on the line; a heading's closing hashes go too.
      if (target?.id) line = line.replace(Refs.AT_END, "").replace(/^( {0,3}#.*?)[ \t]+#+$/, "$1") + hold(inline, INLINE, { at: `i-${target.id}` });
      return line;
    });

    //: Where each id lands: a caption's own block, or the mark left at the end of its heading or line.
    const captionAt = new Map(found.captions.filter((one) => one.id).map((one) => [one.id, id(`c${one.line}`)]));
    const lands = (name) => captionAt.get(name) || id(`i-${name}`);

    const link = (line, words, mark) => {
      const a = el("a", "doc-ref-link", words);
      a.href = `#${id(mark === undefined ? `c${line}` : `m${mark}`)}`;
      return a;
    };

    function node(one) {
      if (one.missing) return missingNode();
      if (one.at) {
        const at = el("span", "doc-ref-at");
        at.id = id(one.at);
        return at;
      }
      if (one.ref) {
        const a = el("a", "doc-xref", one.reads);
        a.href = `#${lands(one.ref)}`;
        return a;
      }
      return null;
    }

    function finish(container) {
      const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
      const nodes = [];
      while (walker.nextNode()) if (walker.currentNode.nodeValue.search(HELD) >= 0) nodes.push(walker.currentNode);
      for (const text_ of nodes) {
        const parts = document.createDocumentFragment();
        const value = text_.nodeValue;
        let from = 0;
        let block = null;
        for (const hit of value.matchAll(HELD)) {
          parts.append(value.slice(from, hit.index));
          from = hit.index + 1;
          const code = hit[0].charCodeAt(0);
          if (code >= BLOCK) block = blocks[code - BLOCK];
          else {
            const made = inline[code - INLINE] && node(inline[code - INLINE]);
            if (made) parts.append(made);
          }
        }
        parts.append(value.slice(from));
        const holder = text_.parentElement?.closest("p") || text_.parentElement;
        text_.replaceWith(parts);
        if (block?.list) holder.replaceWith(listNode(block.list, found, text, link));
        else if (block?.caption) captioned(holder, block.caption);
      }
      container.docRefJump ||= jump(container);
      if (atEnd) endnotes(container);
    }

    function captioned(holder, one) {
      holder.classList.add("doc-caption", `is-${one.kind}`);
      holder.id = id(`c${one.line}`);
      holder.prepend(el("span", "doc-caption-label", `${Refs.figureLine({ ...one, words: "" })}${one.words ? ":" : ""}`));
    }

    return { text: out.join("\n"), finish };
  }

  function jump(container) {
    container.addEventListener("click", (event) => {
      const link = event.target.closest?.("a[href^='#ref-']");
      const target = link && container.querySelector(`#${CSS.escape(link.getAttribute("href").slice(1))}`);
      if (!target) return;
      event.preventDefault();
      const block = target.closest("p, li, h1, h2, h3, h4, h5, h6, td") || target;
      block.tabIndex = -1;
      block.focus({ preventScroll: true });
      block.scrollIntoView({ block: "center", behavior: reducedMotionWanted() ? "auto" : "smooth" });
      flashRevealed(block);
    });
    return true;
  }

  // --- the editor ------------------------------------------------------------

  //: Counted once per version of the text, and not at all for a text with none of it.
  const scans = new WeakMap();
  function planOf(doc) {
    if (!scans.has(doc)) {
      const text = docStr(doc);
      scans.set(doc, Refs.ANY.test(text) ? { found: Refs.scan(text), text } : null);
    }
    return scans.get(doc);
  }

  //: To a line of the document, its words selected, which is what following a reference means in an editor.
  function goToLine(view, index) {
    const line = view.state.doc.line(Math.min(view.state.doc.lines, index + 1));
    const surface = docSurface();
    if (!surface) return;
    surface.focus();
    surface.setSelectionRange(line.from, line.to);
  }

  function pressed(a, run) {
    a.href = "#";
    a.addEventListener("mousedown", (event) => event.preventDefault());
    a.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      run();
    });
    return a;
  }

  let widgetsMade = null;
  function widgets(CM) {
    if (widgetsMade) return widgetsMade;
    class RefWidget extends CM.view.WidgetType {
      constructor(key, make) {
        super();
        this.key = key;
        this.make = make;
      }
      eq(other) {
        return other.key === this.key;
      }
      ignoreEvent() {
        return true;
      }
      toDOM(view) {
        return this.make(view);
      }
    }
    widgetsMade = { DocRefWidget: RefWidget };
    return widgetsMade;
  }

  function live(c, d, visible) {
    const plan = planOf(c.doc);
    if (!plan) return;
    const { found, text } = plan;
    const { Decoration, DocRefWidget } = d;
    const replace = (from, to, key, make) => c.ranges.push(Decoration.replace({ widget: new DocRefWidget(key, make) }).range(from, to));
    const doc = c.doc;
    const first = doc.lineAt(visible.from).number - 1;
    const last = doc.lineAt(visible.to).number - 1;
    const within = (one) => one.line >= first && one.line <= last;
    for (const one of found.captions.filter(within)) {
      const line = doc.line(one.line + 1);
      c.ranges.push(Decoration.line({ class: `cm-md-caption is-${one.kind}` }).range(line.from));
      if (c.touched(line.from, line.to)) continue;
      const lead = Refs.CAPTION.exec(line.text)[0].length;
      const label = `${Refs.figureLine({ ...one, words: "" })}${one.words ? ": " : ""}`;
      replace(line.from, line.from + lead, label, () => el("span", "doc-caption-label", label));
    }
    for (const ref of found.refs.filter(within)) {
      const one = found.ids.get(ref.id);
      if (one && one.reads === null) continue;
      const line = doc.line(ref.line + 1);
      const from = line.from + ref.from;
      const to = line.from + ref.to;
      if (c.widgetRevealed(from, to)) continue;
      replace(from, to, one ? `${ref.id}:${one.reads}:${one.line}` : "missing", (view) => {
        if (!one) {
          const box = missingNode();
          box.addEventListener("mousedown", (event) => {
            event.preventDefault();
            docRefs.run?.("crossref", { from, to });
          });
          return box;
        }
        return pressed(el("a", "doc-xref", one.reads), () => goToLine(view, one.line));
      });
    }
    for (const mark of found.marks.filter(within)) {
      const line = doc.line(mark.line + 1);
      if (c.touched(line.from, line.to)) continue;
      const end = line.text.indexOf("%%", mark.at + 2) + 2;
      const lead = mark.at && /[ \t]/.test(line.text[mark.at - 1]) ? 1 : 0;
      c.hide(line.from + mark.at - lead, line.from + end);
    }
    for (const list of found.lists.filter(within)) {
      if (list.kind === "toc") continue;
      const line = doc.line(list.line + 1);
      if (c.widgetRevealed(line.from, line.to)) continue;
      const key = JSON.stringify([list, found.captions, found.marks, list.kind === "bibliography" ? [bibliography(text, list.keys)] : 0]);
      replace(line.from, line.to, key, (view) =>
        listNode(list, found, text, (to, words) => pressed(el("a", "doc-ref-link", words), () => goToLine(view, to))),
      );
    }
  }

  //: Whether an edit may change what is drawn away from its own lines (a formula, a citation, anything here), so only
  //: a whole redraw will do. A heading names a place in the index.
  const redraws = (around, heading, view) =>
    /\$\$|\[-?@|\^[A-Za-z0-9]|%%index:|^(?:Figure|Table):|^ {0,3}\[(?:list of |index\]|bibliography:)/im.test(around) ||
    Boolean(heading && view.visibleRanges.some((r) => /\[index\]/i.test(view.state.doc.sliceString(r.from, r.to))));

  //: Whether a line of the rendered pieces is a block of its own (a caption, a list): `docRenderFlow` asks.
  const alone = (line) => ALONE.test(line);

  Object.assign(window, { docRefs: Object.assign(window.docRefs || {}, { alone, bibliography, chosen, forPage, live, planOf, redraws, widgets }) });
})();
