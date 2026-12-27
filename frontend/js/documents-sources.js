// documents-sources.js: the sources manager, one list over every document (References, Sources). Each source is a
// `[@key]: ...` line: this document's are read from the page as it stands, the others' from `GET /documents/sources`.
(() => {
  const Refs = window.RefsEngine;
  const Cite = window.CiteEngine;

  const factsOf = (said) => Cite.parse(said) || Cite.loose(said);
  const here = () => Refs.sourcesIn(docText()).map((one) => ({ ...one, here: true, document_id: currentDoc?.id, title: currentDoc?.title || "" }));
  const times = (n) => (n === 1 ? "Cited once here" : `Cited ${n} times here`);

  //: What one row says under its title: who and when, its keys, and where it is used.
  function about(rows) {
    const facts = factsOf(rows[0].said);
    const mine = rows.filter((one) => one.here);
    const others = [...new Set(rows.filter((one) => !one.here).map((one) => one.title || "Untitled"))];
    const elsewhere = others.length > 3 ? `${others.slice(0, 3).join(", ")} and ${others.length - 3} more` : others.join(", ");
    const cited = mine.reduce((sum, one) => sum + one.uses, 0);
    return [
      facts.authors.join("; "),
      facts.date.slice(0, 4),
      [...new Set(rows.map((one) => `@${one.key}`))].join(", "),
      cited ? times(cited) : "",
      elsewhere && `In ${elsewhere}`,
    ].filter(Boolean).join(" · ");
  }

  const write = (value) => docRefs.write(value, Math.min(docSurface().selectionEnd, value.length));

  function remove(one, again) {
    const before = docText();
    const after = Refs.dropSource(before, one.key);
    write(after);
    const back = () => write(docText() === after ? before : `${docText().replace(/\s+$/, "")}\n[@${one.key}]: ${one.said}\n`);
    toast("Source removed", false, { action: ["Undo", back] });
    again();
  }

  //: Every other key of the same source becomes the first one's, in one change, so one Undo takes it back.
  function merge(keys, again) {
    write(keys.slice(1).reduce((text, key) => Refs.mergeKeys(text, key, keys[0]), docText()));
    toast(`Merged into @${keys[0]}`, "info");
    again();
  }

  function citeHere(one) {
    const box = docSurface();
    const at = box.selectionEnd;
    const next = docPairInput.citeInsert(box.value, at, at, one.said, { name: one.key });
    docRefs.write(next.value, next.caret);
  }

  //: Writes each change's `side` through the ordinary save; a document changed since it was read is left alone
  //: (`base_hash`) and dropped. Answers the ones written.
  async function writeCorrections(changes, side) {
    const written = [];
    for (const change of changes) {
      try {
        const body = JSON.stringify({ content: change[side], base_hash: change.hash });
        change.hash = (await apiJson(`/documents/${change.id}`, { method: "PUT", body })).content_hash;
        written.push(change);
      } catch {
        /* counted by the caller */
      }
    }
    const left = changes.length - written.length;
    if (left) toast(`${left} changed since and ${left === 1 ? "was" : "were"} left as before`, "info");
    return written;
  }

  //: The same source in other documents, corrected there too; history keeps the old text, and Undo puts it back.
  async function correct(ids, old, said) {
    const changes = [];
    for (const id of ids) {
      const doc = await apiJson(`/documents/${id}`);
      const after = Refs.reword(doc.content, old, said, Cite.parse);
      if (after !== doc.content) changes.push({ id, before: doc.content, after, hash: doc.content_hash });
    }
    const done = await writeCorrections(changes, "after");
    if (!done.length) return;
    const many = done.length === 1 ? "the other document" : `${done.length} other documents`;
    offerUndo("Correct a source", `Corrected in ${many} too`, () => writeCorrections(done, "before"), () => writeCorrections(done, "after"));
  }

  async function edit(one, others) {
    const same = new Set(Refs.sameAs(one.said, Cite.parse));
    const ids = [...new Set(others.filter((row) => Refs.sameAs(row.said, Cite.parse).some((id) => same.has(id))).map((row) => row.document_id))];
    await docCite.edit(one.key);
    const now = Refs.sourcesIn(docText()).find((row) => row.key === one.key);
    if (!now || now.said === one.said || !ids.length) return;
    const many = ids.length === 1 ? "one other document" : `${ids.length} other documents`;
    if (await confirmDialog(`This source is also in ${many}. Correct it there too?`, { confirmLabel: "Correct there too", cancelLabel: "Only here", danger: false })) {
      await correct(ids, one.said, now.said);
    }
  }

  function chipsFor(rows, scope) {
    if (scope !== "here") return [];
    return [
      rows.every((one) => !one.uses) && "Never cited here",
      new Set(rows.map((one) => one.key)).size > 1 && "Same source twice",
    ].filter(Boolean);
  }

  //: A row's actions; the first stands beside its ⋯.
  function actionsFor(rows, state) {
    const mine = rows.filter((one) => one.here);
    const keys = [...new Set(mine.map((one) => one.key))];
    const act = (label, run) => ({ label, title: label.replace(/^ph:\S+ /, ""), run: () => state.leave(run) });
    return [
      !mine.length && act("ph:quotes Cite here", () => citeHere(rows[0])),
      mine.length && act("ph:pencil-simple Edit", async () => { await edit(mine[0], state.others); state.again(); }),
      state.scope === "here" && keys.length > 1 && act("ph:arrows-merge Merge", () => merge(keys, state.again)),
      state.scope === "here" && mine.every((one) => !one.uses) && act("ph:trash Remove", () => remove(mine[0], state.again)),
      mine.length && act("ph:quotes Cite here", () => citeHere(mine[0])),
    ].filter(Boolean);
  }

  function rowFor(rows, state) {
    const facts = factsOf(rows[0].said);
    const name = facts.title || rows[0].said;
    const row = document.createElement("li");
    row.className = "doc-source-row";
    const words = document.createElement("div");
    words.className = "doc-source-words";
    words.append(
      Object.assign(document.createElement("p"), { className: "doc-source-name", textContent: name }),
      Object.assign(document.createElement("p"), { className: "muted doc-source-about", textContent: about(rows) }),
    );
    for (const said of chipsFor(rows, state.scope)) words.append(Object.assign(document.createElement("span"), { className: "chip chip-quiet", textContent: said }));
    row.append(words, rowActions(actionsFor(rows, state), `Actions for ${name}`));
    return row;
  }

  function empty(title, text) {
    const item = document.createElement("li");
    item.className = "empty-state";
    item.innerHTML = '<i class="ph ph-quotes empty-icon" aria-hidden="true"></i>';
    item.append(
      Object.assign(document.createElement("p"), { className: "empty-title", textContent: title }),
      Object.assign(document.createElement("p"), { className: "muted", textContent: text }),
    );
    return item;
  }

  //: The groups the scope and the search leave, in order of the page, or of the newest document.
  function shown(state) {
    const rows = state.scope === "here" ? here() : [...here(), ...state.others];
    const term = state.term.trim().toLowerCase();
    return Refs.grouped(rows, Cite.parse).filter((group) => !term || group.some((one) => `${one.said} @${one.key} ${one.title}`.toLowerCase().includes(term)));
  }

  function paint(list, note, state) {
    const groups = shown(state);
    list.replaceChildren(...groups.map((rows) => rowFor(rows, state)));
    if (!groups.length) {
      list.append(state.term.trim()
        ? empty(`No sources match “${state.term.trim()}”`, "Try fewer or different words.")
        : empty("No sources yet", "Cite a source and it is listed here."));
    }
    note.textContent = state.note;
    note.hidden = !state.note;
  }

  function searchField(value, typed) {
    const field = document.createElement("div");
    field.className = "search-field";
    field.innerHTML = '<i class="ph ph-magnifying-glass search-field-icon" aria-hidden="true"></i>';
    const input = Object.assign(document.createElement("input"), { type: "search", className: "search-field-input", placeholder: "Search sources", value, autocomplete: "off" });
    input.setAttribute("aria-label", "Search sources");
    input.addEventListener("input", () => typed(input.value));
    field.append(input);
    return { field, input };
  }

  function open({ scope = "here", term = "" } = {}) {
    const state = { scope, term, others: [], note: "Reading the other documents" };
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay confirm-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", "Sources");
    const card = document.createElement("div");
    card.className = "card modal-card space-dialog doc-sources-card";
    const list = document.createElement("ul");
    list.className = "doc-sources-list";
    const note = Object.assign(document.createElement("p"), { className: "muted doc-sources-note" });
    note.setAttribute("role", "status");
    const { close, open: show } = dialogLife(overlay, () => {}, { leave: null });
    const redraw = () => paint(list, note, state);
    //: An action leaves the list before it runs: it writes into the page, or opens a form of its own.
    state.leave = (run) => {
      close(null);
      return run();
    };
    state.again = () => open({ scope: state.scope, term: state.term });
    const seg = promptSegmentField({ options: [{ value: "here", label: "This document" }, { value: "all", label: "Every document" }] }, "Which sources", state.scope, (value) => {
      state.scope = value;
      redraw();
    });
    const { field, input } = searchField(state.term, (value) => {
      state.term = value;
      redraw();
    });
    //: `dialogHead` draws the `.dialog-head` that panel-movable.js takes as the drag handle.
    card.append(dialogHead("Sources", () => close(null)), seg, field, list, note);
    overlay.appendChild(card);
    redraw();
    show();
    input.focus();
    apiJson("/documents/sources").then((got) => {
      state.others = got.sources.filter((one) => one.document_id !== currentDoc?.id);
      state.note = got.more ? "Some sources are left out: there are too many to list at once" : "";
    }, () => {
      state.note = "The other documents could not be read";
    }).then(() => overlay.isConnected && redraw());
  }

  window.docSources = { open };
})();
