// documents-cite-form.js: the source behind a citation as a small form, fetched the first time one is opened
// (documents-prose-fill.js `citePick`, documents-cite.js `edit`). What it makes is one readable line in the document,
// `[@key]: ...`, whose shape cite-engine.js holds; nobody has to know it. The style the document uses is shown on the
// very source being typed, so a name in the wrong order is seen before it is kept.
(() => {
  const Engine = window.CiteEngine;

  // CITE-FORM-BEGIN (tests/test_cite_form.py runs this region in node)
  //: What a source is, and what its place is called there. `part` stands inside something bigger, which is in italics.
  const KINDS = [
    { id: "page", name: "Web page", where: "Website or publisher" },
    { id: "article", name: "Article", part: true, where: "Journal or book it is in", detail: "Volume, issue and pages" },
    { id: "book", name: "Book", where: "Publisher" },
  ];
  const kindOf = (facts) => (facts.part ? "article" : facts.where && !facts.url ? "book" : facts.url ? "page" : "book");

  const BODY = /\b(?:of|the|for|on|bank|bureau|office|news|press|books|times|post|university|college|institute|school|society|association|council|committee|commission|agency|department|ministry|government|foundation|trust|company|group|team|inc|ltd|nations|union|organi[sz]ation|centre|center|service|museum|library)\b/i;

  //: `Kim Lee` as `Lee, Kim`, with the small words that belong to a family name (`van der Berg`). An organisation stays
  //: as it is, and a comma after any name keeps it so.
  function turned(name) {
    const said = name.replace(/\s+/g, " ").trim();
    if (said.includes(",")) return said.replace(/,\s*$/, "");
    const words = said.split(" ");
    if (words.length < 2 || words.length > 5 || BODY.test(said)) return said;
    let at = words.length - 1;
    while (at > 1 && /^\p{Ll}/u.test(words[at - 1])) at -= 1;
    return `${words.slice(at).join(" ")}, ${words.slice(0, at).join(" ")}`;
  }

  //: The names as people write them: `Lee, Kim; Ito, Ren`, `Kim Lee and Ren Ito` or `Kim Lee, Ren Ito, Ji Park`.
  function namesIn(text) {
    const parts = String(text || "").split(/\s*;\s*|\s*,?\s+(?:and|&)\s+/i).filter((name) => name.trim());
    return parts.flatMap((part) => {
      const bits = part.split(/\s*,\s*/).filter(Boolean);
      return bits.length > 1 && bits.every((bit) => /\S \S/.test(bit)) ? bits : [part];
    }).map(turned);
  }

  //: `2020`, `2020-03`, `2020-03-04` or a day in words, as the line keeps it; "" for none and null for what is no date.
  function dateIn(text) {
    const said = String(text || "").trim();
    if (!said || /^n\.? ?d\.?$/i.test(said)) return "";
    if (/^\d{4}(?:-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12]\d|3[01]))?)?$/.test(said)) return said;
    const day = /\d{4}/.test(said) ? new Date(said) : new Date(NaN);
    if (Number.isNaN(day.getTime())) return null;
    const two = (n) => String(n).padStart(2, "0");
    const month = `${day.getFullYear()}-${two(day.getMonth() + 1)}`;
    return /\b\d{1,2}\b/.test(said.replace(/\d{4}/, "")) ? `${month}-${two(day.getDate())}` : month;
  }

  //: Enough to say it in a style; anything less is kept in the words it came in.
  const told = (facts) => Boolean(facts.title && (facts.authors.length || facts.date || facts.where || facts.url));

  //: `lee-2020`, or the opening words of a title nobody signed.
  function keyFor(facts) {
    const family = (facts.authors[0] || "").split(",")[0];
    return [family || facts.title.split(/\s+/).slice(0, 2).join(" "), facts.date.slice(0, 4)].filter(Boolean).join(" ");
  }

  //: What is known of a thing before a word is typed: its name, its address, and what a clipped page says of itself.
  function factsOf(source, props = {}) {
    const said = String(source || "").trim();
    const kept = Engine.parse(said);
    if (kept) return kept;
    const link = /^\[([^\]]+)\]\((https?:[^)\s]+)\)$/.exec(said);
    const address = link?.[2] || /^<?(https?:\/\/[^\s>]+)>?$/.exec(said)?.[1] || "";
    const own = /^\[\[(?:[^\]|]*\|)?([^\]]+)\]\]$/.exec(said) || /^\[([^\]]+)\]\((?!https?:)[^)]*\)$/.exec(said);
    return {
      title: link?.[1] || own?.[1] || (address ? "" : said),
      authors: props.author ? namesIn(props.author) : [],
      date: dateIn(props.published) || "", where: props.site || "", detail: "", part: false,
      url: address || (/^https?:/.test(props.source || "") ? props.source : ""), kept: own ? said : "",
    };
  }
  //: Where the citation goes: words in brackets stand a space from the word before and inside its full stop, a raised
  //: number right where it is asked for. Beside another citation the two share their brackets.
  function placed(text, at, style) {
    const before = (i) => text[i - 1] || "";
    if (style === "numbers") return { text, at };
    const inside = /[.,;:?!]/.test(before(at)) && /\S/.test(before(at - 1)) && !/\S/.test(text[at] || "") ? at - 1 : at;
    if (!before(inside) || /[\s\](]/.test(before(inside))) return { text, at: inside };
    return { text: `${text.slice(0, inside)} ${text.slice(inside)}`, at: inside + 1 };
  }
  // CITE-FORM-END

  const today = () => new Date().toLocaleDateString("en-CA");

  function field(name, value, { hint = "", type = "text" } = {}) {
    const label = document.createElement("label");
    label.className = "cite-field";
    const words = document.createElement("span");
    words.className = "capture-field-label";
    words.textContent = name;
    const input = document.createElement("input");
    input.type = type;
    input.value = value || "";
    input.placeholder = hint;
    label.append(words, input);
    return { label, input, words };
  }

  //: The source as it will read: in the sentence, then in the list.
  function drawPreview(box, facts, page, style) {
    const drawn = Engine.plan(`x [@k${page ? `, ${page}` : ""}]\n\n[@k]: ${Engine.write(facts)}`, style);
    const line = (className, text) => {
      const p = document.createElement("p");
      p.className = className;
      appendInline(p, text);
      return p;
    };
    //: An added style not yet run says so; a footnote style shows its note, and some have no list.
    if (drawn.pending) return (box.replaceChildren(line("cite-preview-mark muted", "Loading the style")), false);
    const mark = style === "numbers" ? `A raised number${page ? ` ${Engine.place(page, "apa")}` : ""}` : drawn.notes?.[0] ?? drawn.marks[0].words;
    box.replaceChildren(line("cite-preview-mark", mark), ...drawn.entries.map((one) => line("cite-preview-entry", one.text)));
    return true;
  }

  //: What the form asks, filled with what is known. A kind of source names its `where` and `detail` itself.
  function fieldsOf(start, page) {
    return {
      title: field("Title", start.title),
      authors: field("Authors", start.authors.join("; "), { hint: "Kim Lee, Ren Ito" }),
      date: field("Date", start.date, { hint: "2020 or 4 March 2020" }),
      where: field("", start.where),
      detail: field("", start.detail, { hint: "12(3), 44-59" }),
      url: field("Address", start.url, { hint: "https://", type: "url" }),
      page: field("Page you are citing", page, { hint: "47" }),
    };
  }

  //: How it will read, with the style it reads in beside its name.
  function previewBox(style) {
    const picked = document.createElement("select");
    for (const [id, name] of [...Engine.STYLES.map((one) => [one.id, one.name]), ...docCite.added(style)]) picked.append(new Option(name, id));
    picked.value = style;
    picked.setAttribute("aria-label", "Citation style");
    const preview = document.createElement("div");
    preview.className = "cite-preview";
    const shown = document.createElement("div");
    const top = document.createElement("div");
    top.className = "row cite-preview-head";
    const said = document.createElement("span");
    said.className = "capture-field-label";
    said.textContent = "How it will read";
    top.append(said, picked);
    preview.append(top, shown);
    return { preview, shown, picked };
  }

  //: **The form.** Resolves with `{facts, page, style}`, or null when it is left. `citing` asks which page is cited.
  function open(start, { title, confirm, citing = true, page = "", style = "numbers" }) {
    return new Promise((resolve) => {
      const overlay = document.createElement("div");
      overlay.className = "modal-overlay confirm-overlay";
      overlay.setAttribute("role", "dialog");
      overlay.setAttribute("aria-modal", "true");
      const named = `cite-name-${(open.n = (open.n || 0) + 1)}`;
      overlay.setAttribute("aria-labelledby", named);
      const card = document.createElement("form");
      card.className = "card modal-card confirm-card prompt-card cite-card";
      card.noValidate = true;
      const head = dialogHead(title, () => close(null));
      head.querySelector(".dialog-head-title").id = named;

      let kind = kindOf(start);
      const it = fieldsOf(start, page);
      const { preview, shown, picked } = previewBox(style);

      const read = () => {
        const facts = {
          title: it.title.input.value.trim(), authors: namesIn(it.authors.input.value), date: dateIn(it.date.input.value) ?? "",
          part: kind === "article", where: it.where.input.value.trim(), detail: kind === "article" ? it.detail.input.value.trim() : "",
          url: it.url.input.value.trim(), kept: start.kept || "",
        };
        facts.read = kind === "page" && facts.url ? start.read || today() : start.read || "";
        return facts;
      };
      const cited = () => (citing ? it.page.input.value.replace(/[[\]\n]/g, "").trim() : "");
      const paint = () => {
        for (const { input } of Object.values(it)) input.setCustomValidity("");
        const now = KINDS.find((one) => one.id === kind);
        it.where.words.textContent = now.where;
        it.detail.words.textContent = now.detail || "";
        it.detail.label.classList.toggle("hidden", !now.detail);
        const asked = picked.value;
        if (!drawPreview(shown, read(), cited(), asked)) void window.docCiteStyles?.want(asked).then((writer) => writer && picked.value === asked && paint());
      };
      const refuse = (one, words) => {
        one.input.setCustomValidity(words);
        promptDialog.says(one.input);
      };
      const accept = () => {
        const facts = read();
        if (!facts.title && !(facts.url && !facts.authors.length)) return refuse(it.title, "Type a title first");
        if (dateIn(it.date.input.value) === null) return refuse(it.date, "Type a year, or a day such as 4 March 2020");
        close({ facts, page: cited(), style: picked.value });
      };
      //: A form left by Escape or a press outside is kept, and the next new source starts from it.
      const done = (answer) => {
        const facts = read();
        open.left = !answer && (facts.title || facts.authors.length) && Engine.write(facts) !== Engine.write(start) ? facts : null;
        resolve(answer);
      };
      const { close, open: show } = dialogLife(overlay, done, { leave: null });
      const kinds = promptSegmentField({ label: "", options: KINDS.map((one) => ({ value: one.id, label: one.name })) }, "Kind of source", kind, (value) => {
        kind = value;
        paint();
      });
      const grid = document.createElement("div");
      grid.className = "cite-fields";
      grid.append(...[it.title, it.authors, it.date, it.where, it.url, it.detail, ...(citing ? [it.page] : [])].map((one) => one.label));
      for (const one of [it.title, it.authors, it.url]) one.label.classList.add("is-wide");
      const actions = document.createElement("div");
      actions.className = "row confirm-actions";
      const save = smallButton(confirm, confirm, accept, false);
      save.type = "button";
      actions.append(smallButton("Cancel", "Cancel", () => close(null)), save);
      card.addEventListener("submit", (event) => event.preventDefault());
      card.addEventListener("keydown", (event) => {
        if (event.key !== "Enter" || event.isComposing || event.target.tagName !== "INPUT") return;
        event.preventDefault();
        accept();
      });
      card.addEventListener("input", paint);
      //: The app's own dropdown over the select says "change" and never "input".
      picked.addEventListener("change", paint);
      card.append(head, kinds, grid, preview, actions);
      overlay.append(card);
      paint();
      show(confirmDialog.host());
      const first = [it.title, it.authors, it.date].find((one) => !one.input.value) || it.page;
      first.input.focus();
    });
  }

  //: The sources this document already names, by key, each with the line that says it.
  const linesOf = (text) => new Map((Engine.plan(text)?.lines || []).map((line) => [line.key, { ...line, said: text.slice(line.from, line.to).replace(/^\[@[^\]]+\]:\s*/, "") }]));
  const mended = (line, facts) => (told(facts) && Engine.write(facts) !== line.said ? { from: line.from, to: line.to, insert: `[@${line.key}]: ${Engine.write(facts)}` } : null);
  const put = (text, edit) => (edit ? text.slice(0, edit.from) + edit.insert + text.slice(edit.to) : text);

  //: The style chosen in the form, kept in the document's properties, with the heading its list goes under.
  const restyle = (style) => {
    if (style !== Engine.styleOf(docText()).id) docCite.setStyle(style);
    else docCite.write(Engine.headingEdits(docText(), style));
  };

  //: **Cite**: a source cited here before, anything kept in the app, or the words typed; then the form, filled with what
  //: is known. Left as it came, a thing or a line typed whole is cited in its own words.
  async function cite(box, at, done) {
    if (!(await ensureModule("libraryPick"))) return;
    const text = box.value;
    const lines = linesOf(text);
    const entries = new Map((Engine.plan(text, Engine.styleOf(text).id)?.entries || []).map((one) => [one.key, one.text]));
    const typed = (term) => [
      ...[...lines.values()].filter((line) => line.said.toLowerCase().includes(term.toLowerCase())).slice(0, 5)
        .map((line) => ({ icon: "ph:quotes", label: (entries.get(line.key) || line.said).replace(/[*<>]/g, ""), about: "Cited in this document", value: { kind: "cited", key: line.key } })),
      term
        ? { icon: /^https?:\/\//i.test(term) ? "ph:globe" : "ph:plus", label: term, about: "A new source", value: { kind: "typed", text: term } }
        : { icon: "ph:plus", label: "A new source", about: "Type its title, authors and date", value: { kind: "typed", text: "" } },
    ];
    //: A document is not a source for itself; a note with the same number still is.
    const self = box === docSurfaceById("doc-content") ? currentDoc?.id : null;
    const chosen = await pickLibraryItemDialog("Cite a source", { all: true, typed, exclude: { has: (id, kind) => kind === "document" && id === self } });
    if (!chosen) return;
    const again = chosen.kind === "cited" ? lines.get(chosen.key) : null;
    const source = again ? again.said : chosen.kind === "typed" ? chosen.text : pickLibraryItemDialog.markdown(chosen);
    const facts = (!source && open.left) || factsOf(source, chosen.row?.content ? propsOf(chosen.row.content) : {});
    const answer = await open(facts, { title: "Cite a source", confirm: "Cite", style: Engine.styleOf(text).id });
    if (!answer) return;
    let next;
    const spot = placed(text, at, answer.style);
    if (again) {
      const mark = `[@${again.key}${answer.page ? `, ${answer.page}` : ""}]`;
      const value = put(spot.text, mended(linesOf(spot.text).get(again.key), answer.facts));
      const from = spot.at + (spot.at >= again.to ? value.length - spot.text.length : 0);
      next = { value: value.slice(0, from) + mark + value.slice(from), caret: from + mark.length };
    } else {
      const whole = told(answer.facts);
      next = docPairInput.citeInsert(spot.text, spot.at, spot.at, whole ? Engine.write(answer.facts) : answer.facts.url || source, { name: whole ? keyFor(answer.facts) : undefined, page: answer.page });
    }
    box.value = next.value;
    box.setSelectionRange(next.caret, next.caret);
    done();
    restyle(answer.style);
  }

  //: The properties a clipped page's note opens with (`webclip.note_properties`).
  const propsOf = (content) => Object.fromEntries((docFrontmatterParse(content)?.entries || []).map((entry) => [entry.key, entry.value?.text || ""]));

  //: **Change a source**: from its line, or from one citation of it (`from` its place), whose page is then asked too.
  async function edit(key, from) {
    const plan = Engine.plan(docText());
    const line = linesOf(docText()).get(key);
    if (!line) return;
    const mark = plan.marks.flatMap((group) => group.marks).find((one) => one.key === key && from >= 0 && one.from >= from);
    const facts = factsOf(line.said);
    const answer = await open(facts, { title: "Edit this source", confirm: "Save", citing: Boolean(mark), page: mark?.locator || "", style: plan.style });
    if (!answer) return docSurface()?.focus();
    const edits = [mended(line, answer.facts)];
    if (mark && answer.page !== mark.locator) edits.push({ from: mark.from, to: mark.to, insert: `[${mark.quiet ? "-" : ""}@${key}${answer.page ? `, ${answer.page}` : ""}]` });
    docCite.write(edits.filter(Boolean));
    restyle(answer.style);
  }

  docCite.source = { KINDS, cite, edit, factsOf, keyFor, open, told };
})();
