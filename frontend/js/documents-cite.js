// documents-cite.js: a document's citations on the page. Read view and the paper draw each one as its style says it,
// with the list of sources set as that style sets it; cite-engine.js holds the wording and touches no page.
//
// Loaded in the Library bundle after cite-engine.js. What other files call is `docCite`.
(() => {
  const Engine = window.CiteEngine;
  const KEY = "citations"; // the document's property that names its style
  //: Holds a citation's place through the Markdown renderer, as markdown.js's own two characters do for a footnote.
  const OPEN = "\uE004";
  const CLOSE = "\uE005";
  const HOLD = new RegExp(`${OPEN}(\\d+)${CLOSE}`, "g");
  let runs = 0;

  //: `[from, to)` in lines, blanked: every line below keeps its number, which a tick and the split view's scroll go by.
  function blankList(text) {
    const lines = text.split("\n");
    const found = Engine.listAt(lines);
    if (found) lines.fill("", found.head + 1, found.end);
    return lines.join("\n");
  }

  //: Added styles: the file that keeps and runs them is fetched when one is wanted, and then answers `Engine.custom`.
  //: A headless run of the editor has no loader: the marks then stand as typed.
  const styles = async () => ((await window.lazyScript?.("/js/documents-cite-styles.js")) ? docCiteStyles : null);
  Engine.custom = (slug) => {
    void styles().then((it) => it?.want(slug)).then(() => Engine.custom !== early && redraw());
    return undefined;
  };
  const early = Engine.custom;

  //: A style has arrived or gone: every place that drew a citation draws it again.
  function redraw() {
    planned = new WeakMap();
    renderDocPreview();
    if (typeof docCmView !== "undefined") docCmView?.dispatch({ userEvent: "redraw" });
  }

  const keptBy = (facts) => (facts?.kept ? ` ${facts.kept}` : "");

  //: `raw` as the renderer should be given it, and `finish`, run on what it drew. `kept` links each source to what the
  //: notebook holds of it: on the page, never on paper.
  function forPage(raw, style, { kept = false } = {}) {
    const planned = Engine.plan(raw, style);
    if (!planned || planned.pending) return { text: raw, finish() {} };
    if (planned.style === "numbers") {
      return {
        text: Engine.asNotes(raw, planned, kept ? keptBy : undefined),
        finish: (container) => planned.missing && unavailable(container, planned.missing) };
    }
    //: A footnote style's marks are footnotes; its notes are defined at the end.
    if (planned.notes) {
      const gone = planned.lines.map((line) => [line.from, line.to, ""]);
      const marked = Engine.spliced(raw, [...planned.marks.map((mark) => [mark.from, mark.to, mark.words]), ...gone]);
      return { text: blankList(marked) + Engine.noteLines(planned), finish: (container) => finish(container, planned, false) };
    }
    const text = Engine.spliced(raw, [
      ...planned.marks.map((mark, index) => [mark.from, mark.to, `${mark.pad}${OPEN}${index}${CLOSE}`]),
      ...planned.lines.map((line) => [line.from, line.to, ""]),
    ]);
    return { text: blankList(text), finish: (container) => finish(container, planned, kept) };
  }

  //: Said once, above the text, when the style the document asks for is not in the notebook.
  function unavailable(container, slug) {
    const line = document.createElement("p");
    line.className = "muted doc-cite-missing";
    line.textContent = `The citation style “${slug}” is not available, so these citations show as numbered notes.`;
    container.prepend(line);
  }

  function finish(container, planned, kept) {
    const run = ++runs;
    const cited = new Set();
    for (const node of held(container)) {
      const parts = document.createDocumentFragment();
      let at = 0;
      for (const found of node.nodeValue.matchAll(HOLD)) {
        parts.append(node.nodeValue.slice(at, found.index), citation(planned.marks[Number(found[1])], run, cited));
        at = found.index + found[0].length;
      }
      parts.append(node.nodeValue.slice(at));
      node.replaceWith(parts);
    }
    if (planned.entries.length) placeList(container, planned, list(planned, run, cited, kept));
    container.docCiteJump ||= jump(container);
  }

  function held(container) {
    const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walker.nextNode()) if (walker.currentNode.nodeValue.includes(OPEN)) nodes.push(walker.currentNode);
    return nodes;
  }

  //: "(Smith, 2020; Lee, 2019)": each source a link of its own to its line in the list.
  function citation(group, run, cited) {
    const box = document.createElement("span");
    box.className = "doc-cite";
    if (!group.said.length) return box;
    //: An added style writes its own brackets, round every source of the mark at once.
    const [open, between, close] = AROUND[group.whole ? "whole" : "words"];
    box.append(open);
    group.said.forEach((one, index) => {
      if (index) box.append(between);
      //: Each further source of that one link still has a place for its "Back".
      for (const mark of group.whole ? group.marks.slice(1) : []) {
        if (cited.has(mark.key)) continue;
        const anchor = document.createElement("span");
        anchor.id = `cited-${run}-${slug(mark.key)}`;
        cited.add(mark.key);
        box.append(anchor);
      }
      const link = document.createElement("a");
      link.href = `#cite-${run}-${slug(one.key)}`;
      if (!cited.has(one.key)) link.id = `cited-${run}-${slug(one.key)}`;
      cited.add(one.key);
      appendInline(link, one.text);
      box.append(link);
    });
    box.append(close);
    return box;
  }

  const slug = (key) => key.replace(/[^\w-]/g, "_");

  function list(planned, run, cited, kept) {
    const box = document.createElement("ul");
    box.className = "doc-cite-list";
    for (const one of planned.entries) {
      const item = document.createElement("li");
      item.id = `cite-${run}-${slug(one.key)}`;
      appendInline(item, one.text + (kept && one.kept ? ` ${one.kept}` : ""));
      fullAddresses(item);
      if (kept && cited.has(one.key)) item.append(" ", back(one, run));
      box.append(item);
    }
    return box;
  }

  //: A source gives its address in full: a reader of the paper has nothing to press.
  function fullAddresses(box) {
    for (const link of box.querySelectorAll("a[href^='http']")) if (link.textContent === readableUrl(link.href)) link.textContent = link.getAttribute("href");
  }

  function back(one, run) {
    const link = document.createElement("a");
    link.className = "md-fn-back";
    link.href = `#cited-${run}-${slug(one.key)}`;
    link.textContent = "Back";
    link.setAttribute("aria-label", "Back to where this is cited");
    return link;
  }

  //: Under the writer's own heading when there is one, else at the end under the style's.
  function placeList(container, planned, box) {
    const headings = [...container.querySelectorAll("h1, h2, h3, h4, h5, h6")];
    const own = headings.findLast((heading) => Engine.HEADING.test(`# ${heading.textContent.trim()}`));
    if (own) return own.after(box);
    const notes = planned.notes && container.querySelector(":scope > .md-footnotes");
    const heading = document.createElement("h2");
    heading.className = "md-h2";
    heading.textContent = planned.heading;
    if (!notes) return container.append(heading, box);
    notes.before(heading, box);
  }

  function jump(container) {
    container.addEventListener("click", (event) => {
      const link = event.target.closest?.("a[href^='#cite']");
      const target = link && container.querySelector(`#${CSS.escape(link.getAttribute("href").slice(1))}`);
      if (!target) return;
      event.preventDefault();
      target.scrollIntoView({ block: "center", behavior: reducedMotionWanted() ? "auto" : "smooth" });
    });
    return true;
  }

  //: The plan of a document as the editor holds it, worked out once per version of its text.
  let planned = new WeakMap();
  function planOf(doc) {
    if (!planned.has(doc)) {
      const plan = Engine.plan(docStr(doc));
      if (plan?.style === "numbers") numberMarks(docStr(doc), plan);
      planned.set(doc, plan);
    }
    return planned.get(doc);
  }

  function numberMarks(text, plan) {
    const numbers = Engine.numbers(text, plan);
    for (const group of plan.marks) {
      group.said = mdFootnoteRun(
        group.marks.map((mark) => ({ key: mark.key, n: Number(numbers.get(mark.key)), place: mark.locator && Engine.place(mark.locator, "apa") })))
        .map((one) => ({ key: one.key, sep: one.sep, text: one.shown ? String(one.n) : "", page: mdFootnotePlace(one.place) }));
    }
    for (const line of plan.lines) line.number = numbers.get(line.key) || "";
  }

  //: The editor's two pieces: a citation in its sentence, and its source at the foot set as the list sets it. A press on
  //: a press on either opens the source's form; the caret walking into one shows it as written.
  const AROUND = { words: ["(", "; ", ")"], numbers: ["", "", ""], whole: ["", "", ""], entry: ["", "", ""] };
  function widgets(CM) {
    class DocCiteWidget extends CM.view.WidgetType {
      constructor(said, set, pad = "") {
        super();
        this.pad = pad;
        this.said = said;
        this.set = set;
        this.key = JSON.stringify([said, set, pad]);
      }
      eq(other) {
        return other.key === this.key;
      }
      ignoreEvent() {
        return true;
      }
      toDOM(view) {
        const box = document.createElement("span");
        box.className = `cm-md-cite is-${this.set}`;
        const [open, between, close] = AROUND[this.set];
        box.append(this.pad);
        this.said.forEach((one, index) => {
          box.append(one.sep ?? (index ? between : open));
          const source = document.createElement("span");
          source.className = "cm-md-cite-source";
          source.dataset.docCite = one.key;
          source.title = "Edit this source";
          appendInline(source, one.text);
          fullAddresses(source);
          //: The page is raised with its number, as in Read.
          box.append(source, one.page ? Object.assign(document.createElement("span"), { className: "cm-md-cite-source", textContent: one.page }) : "");
        });
        box.append(close);
        box.addEventListener("mousedown", (event) => {
          if (event.button !== 0) return;
          event.preventDefault();
          event.stopPropagation();
          const source = event.target.closest("[data-doc-cite]") || box.querySelector("[data-doc-cite]");
          edit(source.dataset.docCite, this.set === "entry" ? -1 : view.posAtDOM(box));
        });
        box.addEventListener("click", (event) => event.preventDefault());
        return box;
      }
    }
    return { DocCiteWidget };
  }

  //: Drawn over the lines in view: a citation as Read view writes it, and a source line as its entry. A source typed by
  //: hand under numbered notes keeps its own words after its key.
  function live(c, d, visible) {
    const plan = planOf(c.doc);
    if (!plan || plan.pending) return;
    const seen = (from) => from >= visible.from && from < visible.to;
    const mark = (from, to, said, set, pad = "") => {
      if (!c.widgetRevealed(from, to)) c.ranges.push(d.Decoration.replace({ widget: new d.DocCiteWidget(said, set, pad) }).range(from, to));
    };
    const set = (group) => (plan.style === "numbers" ? "numbers" : group.whole ? "whole" : "words");
    for (const group of plan.marks) if (group.said.length && seen(group.from)) mark(group.from, group.to, group.said, set(group), group.pad);
    for (const line of plan.lines) {
      if (!seen(line.from)) continue;
      const text = lineText(plan, line);
      const key = line.from + 2;
      if (text) mark(line.from, line.to, [{ key: line.key, sep: line.number ? `${line.number}. ` : "", text }], "entry");
      else c.ranges.push(d.Decoration.mark({ class: "cm-md-footnote" }).range(key, key + line.key.length));
      if (text || c.rangeRevealed(line.from, line.to)) continue;
      c.hide(line.from, key);
      c.hide(key + line.key.length, key + line.key.length + 2);
    }
  }

  //: A source line as its entry, or "" for one typed by hand under numbered notes.
  function lineText(plan, line) {
    const facts = Engine.parse(line.text);
    if (!facts && plan.style === "numbers") return "";
    const listed = plan.entries.find((one) => one.key === line.key)?.text;
    //: A footnote style with no list leaves each source line as typed.
    if (!listed && plan.notes) return "";
    return listed || Engine.entry(facts || Engine.loose(line.text), plan.style);
  }

  //: The form for a source (documents-cite-form.js), fetched the first time one is opened.
  //: **The bar's Cite button.** From Read it goes back to editing; a box nobody has put the cursor in cites at the
  //: end of the writing, not before its first word.
  function atCursor() {
    if (docView === "rendered") setDocView("live");
    const box = docSurfaceById("doc-content");
    if (box && !box.selectionStart && !box.selectionEnd) {
      const lines = box.value.split("\n");
      const stop = lines.findIndex((line) => /^\[@[^\]\s]+\]:/.test(line) || Engine.HEADING.test(line));
      const at = lines.slice(0, stop < 0 ? lines.length : stop).join("\n").trimEnd().length;
      box.setSelectionRange(at, at);
    }
    applyMarkdown("cite");
  }

  async function form(then) {
    if (!(await lazyScript("/js/documents-cite-form.js"))) return toast("The form could not be loaded.", true, { action: ["Try again", () => form(then)] });
    //: Its style list names the added ones.
    await (await styles())?.load();
    return then(docCite.source);
  }

  const edit = (key, from = -1) => form((it) => it.edit(key, from));
  const write = (edits) => docInsertProperties.apply(edits);
  const LAST = "doc-cite-style";
  const setStyle = (style) => {
    lastStyle.keep(style);
    return docInsertProperties.write(KEY, style === "numbers" ? "" : style, Engine.styleEdits(docText(), style));
  };
  //: `now` when the document says one; else the last one chosen, when it is still here.
  function lastStyle(now) {
    const last = prefs.get(LAST);
    const here = [...Engine.STYLES.map((one) => one.id), ...(window.docCiteStyles?.list() || []).map((one) => one.slug)];
    return now !== "numbers" ? now : here.includes(last) ? last : "apa";
  }
  lastStyle.keep = (style) => prefs.set(LAST, style);

  //: The style in the document's properties, a choice like its columns.
  function propsRow(host, fm, props) {
    docColumnsField.selectRow(host, fm, props, {
      name: KEY, title: "How sources are cited and listed", label: "Citation style", unset: "numbers",
      options: [...Engine.STYLES.map((one) => [one.id, one.name]), ...addedOptions(Engine.styleOf(docText()).id)],
      value: (text) => Engine.style(text).id,
      also: (style) => Engine.styleEdits(docText(), style),
    });
    void styles().then((it) => it?.load()).then((found) => {
      const select = host.querySelector(`select[aria-label="Citation style"]`);
      if (!found || !select) return;
      const now = select.value;
      for (const [id, name] of addedOptions(Engine.styleOf(docText()).id)) {
        if (![...select.options].some((one) => one.value === id)) select.append(new Option(name, id));
      }
      for (const option of select.options) if (option.value === now) option.textContent = Engine.style(now).name;
      select.value = now;
    });
  }

  //: The added styles as `[slug, title]`, with the document's own when the notebook holds none of that name.
  function addedOptions(now) {
    const found = window.docCiteStyles?.list() || [];
    const options = found.map((one) => [one.slug, one.title]);
    if (![...Engine.STYLES.map((one) => one.id), ...found.map((one) => one.slug)].includes(now)) options.push([now, now]);
    return options;
  }

  //: The wording of an added style for a file the server makes; null for a built-in, which the server writes itself,
  //: and when the style cannot be run, so the file keeps the marks as typed.
  async function wording() {
    const text = docText();
    const slug = Engine.styleOf(text).id;
    if (Engine.STYLES.some((one) => one.id === slug) || !(await (await styles())?.want(slug))) return null;
    const plan = Engine.plan(text);
    if (!plan || plan.pending || plan.missing) return null;
    const marks = plan.marks.map((mark) => [mark.from, mark.to, mark.words]);
    return { source: text, marks, entries: plan.entries.map((one) => one.text), heading: plan.heading, notes: plan.notes || [], lists: docRefs.chosen(text) };
  }

  //: The styles to pick from, each shown on the document's own first citation, or on a made-up one before there is any;
  //: then the added ones, a row that adds another, and under the list each added one's Remove.
  const SAMPLE = '[@a]\n\n[@a]: Lee, Kim; Ito, Ren (2020). "Short naps". In Sleep, 12(3), 44-59.';
  const ADD = "+add";
  async function chooseStyle() {
    const text = docText();
    const now = Engine.styleOf(text).id;
    const from = Engine.plan(text)?.marks.length ? text : SAMPLE;
    const looks = (style) => (style.id === "numbers" ? "A raised number, its source at the foot" : Engine.plan(from, style.id).marks[0].words.replace(/\*/g, ""));
    const own = await styles();
    await own?.load();
    let added = own?.list() || [];
    const picked = await new Promise((resolve) => {
      const shell = pickerDialog({ title: "Citation style", placeholder: "Find a style", searchLabel: "Citation style" });
      const box = pickerListbox(shell, "Citation styles");
      const rows = () => [
        ...Engine.STYLES.map((style) => ({ id: style.id, name: style.name, about: () => looks(style) })),
        ...added.map((one) => ({ id: one.slug, name: one.title, about: () => "Added style" })),
      ];
      const paint = () => {
        const term = shell.search.value.trim();
        const found = rows().filter((style) => style.name.toLowerCase().includes(term.toLowerCase()))
          .map((style) => ({ icon: style.id === now ? "ph:check" : "ph:quotes", label: style.name, about: style.about(), value: style.id }));
        if (own) found.push({ icon: "ph:plus", label: "Add a style", about: "A .csl file, for one from zotero.org/styles", value: ADD });
        box.fill(found, term, pickerEmpty("styles", term, "ph:quotes", ""), term ? undefined : now);
      };
      const foot = document.createElement("ul");
      foot.className = "doc-cite-added";
      const removers = () => {
        foot.replaceChildren(...added.map((one) => {
          const row = document.createElement("li");
          const name = document.createElement("span");
          name.textContent = one.title;
          const remove = document.createElement("button");
          remove.type = "button";
          remove.className = "ghost small";
          remove.textContent = "Remove";
          remove.setAttribute("aria-label", `Remove ${one.title}`);
          remove.addEventListener("click", async () => {
            if (!(await own.remove(one.slug))) return;
            added = own.list();
            removers();
            paint();
            shell.search.focus();
          });
          row.append(name, remove);
          return row;
        }));
      };
      shell.search.addEventListener("input", paint);
      removers();
      paint();
      shell.open(resolve, { foot });
    });
    if (picked === ADD) return pickFile(own);
    if (!picked || picked === now) return;
    //: Its heading is the style's, known once it is loaded.
    if (!Engine.STYLES.some((style) => style.id === picked)) await own.want(picked);
    setStyle(picked);
  }

  function pickFile(own) {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = ".csl,application/xml,text/xml";
    input.className = "hidden doc-cite-file";
    //: Undo of the adding takes the style out of this document's properties too: left there it names nothing.
    const [id, before] = [currentDoc?.id, Engine.styleOf(docText()).id];
    const swap = (from, to) => currentDoc?.id === id && Engine.styleOf(docText()).id === from && setStyle(to);
    input.addEventListener("change", async () => {
      input.remove();
      const slug = input.files[0] && (await own.add(input.files[0], { back: (made) => swap(made, before), again: (made) => swap(before, made) }));
      if (slug) setStyle(slug);
    });
    input.addEventListener("cancel", () => input.remove());
    document.body.append(input);
    input.click();
  }

  window.docCite = {
    KEY, added: addedOptions, atCursor, choose: chooseStyle, edit, forPage, form, fullAddresses, lastStyle, live,
    planOf, propsRow, redraw, setStyle, widgets, wording, write
  };
})();
