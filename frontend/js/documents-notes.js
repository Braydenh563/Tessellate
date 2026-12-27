// documents-notes.js: footnotes, citations, the References block and the signature block (L-documents-251).
// The editing is pure text in, text out (`docNotes`, bracketed for tests/test_doc_notes_1220.py, which runs it in
// node); the DOM half at the foot only reads the caret and writes the result back through the editor surface.
(() => {
  // DOC-NOTES-BEGIN
  //: The text with code (fences and inline spans) blanked to spaces, same length, so a scan of it finds
  //: only real marks and every position is still a position in the real text.
  const blank = (s) => " ".repeat(s.length);
  function notesMask(text) {
    let fenced = false;
    return String(text)
      .split("\n")
      .map((line) => {
        if (/^\s*(```|~~~)/.test(line)) {
          fenced = !fenced;
          return blank(line);
        }
        return fenced ? blank(line) : line.replace(/`[^`\n]*`/g, blank);
      })
      .join("\n");
  }

  //: A mark or a definition of a numeric footnote, in reading order. A definition starts its line.
  function notesHits(masked) {
    return [...masked.matchAll(/\[\^(\d+)\](:?)/g)].map((m) => ({
      at: m.index,
      len: m[0].length - m[2].length,
      n: m[1],
      def: m[2] === ":" && (m.index === 0 || masked[m.index - 1] === "\n"),
    }));
  }

  //: The numeric definitions at the foot, sorted by their number, when nothing else sits among them.
  //: A definition runs over the indented lines under it. Anything else in the tail and the order is left alone.
  function notesSortTail(text) {
    const lines = text.split("\n");
    const masked = notesMask(text).split("\n");
    const first = masked.findIndex((line) => /^\[\^\d+\]:/.test(line));
    if (first < 0) return text;
    const blocks = [];
    let gap = false;
    for (const line of lines.slice(first)) {
      const head = /^\[\^(\d+)\]:/.exec(line);
      if (head) blocks.push({ n: Number(head[1]), lines: [line] });
      else if (line.trim() === "" || /^( {2,}|\t)/.test(line)) {
        if (line.trim() === "") gap = true;
        blocks[blocks.length - 1].lines.push(line);
      } else return text;
    }
    if (blocks.every((b, i) => i === 0 || b.n >= blocks[i - 1].n)) return text;
    const trimmed = blocks.map((b) => ({ n: b.n, body: b.lines.join("\n").replace(/(\n[ \t]*)+$/, "") }));
    trimmed.sort((a, b) => a.n - b.n);
    const tail = trimmed.map((b) => b.body).join(gap ? "\n\n" : "\n");
    return lines.slice(0, first).join("\n") + (first ? "\n" : "") + tail + (text.endsWith("\n") ? "\n" : "");
  }

  //: Every numeric footnote renumbered 1, 2, 3 by where its first mark stands; a definition nobody cites
  //: comes after the cited ones. `map` is old number to new, for the caller that must find one again.
  function notesRenumber(text) {
    const source = String(text);
    const hits = notesHits(notesMask(source));
    const map = new Map();
    for (const h of hits) if (!h.def && !map.has(h.n)) map.set(h.n, map.size + 1);
    for (const h of hits) if (h.def && !map.has(h.n)) map.set(h.n, map.size + 1);
    let out = source;
    for (const h of [...hits].reverse()) out = out.slice(0, h.at) + `[^${map.get(h.n)}]` + out.slice(h.at + h.len);
    return { text: notesSortTail(out), map };
  }

  //: Whether the last non-blank line is already a definition, so another one sits right under it.
  const endsInDefinition = (text, sigil) => new RegExp(`(^|\\n)\\[\\${sigil}[^\\]\\s]+\\]:[^\\n]*\\s*$`).test(text);

  const docNotes = {
    renumber: (text) => notesRenumber(text).text,

    //: `[^n]` after the selection, `[^n]: ` at the foot, everything renumbered; the caret goes to the new
    //: definition, wherever the renumbering put it.
    footnote(text, start, end) {
      const used = notesHits(notesMask(text)).map((h) => Number(h.n));
      const n = used.length ? Math.max(...used) + 1 : 1;
      const mark = `[^${n}]`;
      const body = (text.slice(0, end) + mark + text.slice(end)).replace(/\s+$/, "");
      const gap = endsInDefinition(body, "^") ? "\n" : "\n\n";
      const done = notesRenumber(`${body}${gap}${mark}: `);
      const at = done.text.search(new RegExp(`^\\[\\^${done.map.get(String(n))}\\]: $`, "m"));
      return { value: done.text, caret: at + `[^${done.map.get(String(n))}]: `.length };
    },

    //: Keys cited or defined, once each, in the order they first appear; code is skipped.
    keys(text) {
      const found = [];
      for (const m of notesMask(text).matchAll(/\[@([^\]\s]{1,40})\]/g)) if (!found.includes(m[1])) found.push(m[1]);
      return found;
    },

    //: `## References` at the end: each cited source's text, numbered in first-citation order, then any
    //: defined source nobody cites. A cited key with no definition reads "key (no source yet)". An earlier
    //: block is replaced, so running it again after an edit refreshes it.
    //: In a document that names a citation style the list writes itself, so this only gives it its heading, over the
    //: source lines when they end the text.
    references(text) {
      const style = CiteEngine.styleOf(text);
      if (style.id !== "numbers") {
        const [edit] = CiteEngine.headingEdits(String(text), style.id);
        return edit ? text.slice(0, edit.from) + edit.insert + text.slice(edit.to) : String(text);
      }
      const lines = String(text).split("\n");
      const masked = notesMask(text).split("\n");
      const head = masked.findIndex((line) => /^##\s+References\s*$/i.test(line));
      if (head >= 0) {
        let stop = head + 1;
        while (stop < lines.length && (lines[stop].trim() === "" || /^\d+\.\s/.test(lines[stop]))) stop += 1;
        lines.splice(head, stop - head);
        masked.splice(head, stop - head);
      }
      const defs = new Map();
      masked.forEach((line, i) => {
        const m = /^\[@([^\]\s]{1,40})\]:/.exec(line);
        if (m) defs.set(m[1], lines[i].slice(m[0].length).trim());
      });
      const cited = [];
      for (const m of masked.join("\n").matchAll(/\[-?@([^\]\s]{1,40}?)(?:, +[^\]\n]{1,60})?\](:?)/g)) {
        const isDef = m[2] === ":" && (m.index === 0 || masked.join("\n")[m.index - 1] === "\n");
        if (!isDef && !cited.includes(m[1])) cited.push(m[1]);
      }
      const order = [...cited, ...[...defs.keys()].filter((key) => !cited.includes(key))];
      const rest = lines.join("\n").replace(/\s+$/, "");
      if (!order.length) return head >= 0 ? (rest ? `${rest}\n` : "") : String(text);
      const items = order.map((key, i) => `${i + 1}. ${defs.get(key) || `${key} (no source yet)`}`);
      return `${rest}${rest ? "\n\n" : ""}## References\n\n${items.join("\n")}\n`;
    },

    //: `[@key]` after the selection and, when the key has no definition yet, `[@key]: ` at the foot.
    citation(text, start, end, rawKey) {
      const key = String(rawKey || "").replace(/[\][\s]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40);
      if (!key) return { value: text, caret: end };
      const mark = `[@${key}]`;
      const value = text.slice(0, end) + mark + text.slice(end);
      const defined = notesMask(text).split("\n").some((line) => line.startsWith(`${mark}:`));
      if (defined) return { value, caret: end + mark.length };
      const body = value.replace(/\s+$/, "");
      const out = `${body}${endsInDefinition(body, "@") ? "\n" : "\n\n"}${mark}: `;
      return { value: out, caret: out.length };
    },

    //: A blank line, a line to sign on, a name line and the date: plain text, since a drawn signature is
    //: an ordinary image. Two trailing spaces keep each on its own line in Read view.
    signature(text, start, end, date) {
      const before = text.slice(0, end);
      const lead = !before ? "" : before.endsWith("\n\n") ? "" : before.endsWith("\n") ? "\n" : "\n\n";
      const head = `${lead}Signed: ______________________  \nName: `;
      const block = `${head}  \nDate: ${date}\n`;
      const after = text.slice(end);
      const value = before + block + (after.startsWith("\n") ? after.slice(1) : after);
      return { value, caret: before.length + head.length };
    },
  };
  // DOC-NOTES-END

  //: The editor half. `box` is the document surface (or a note box); `done` is the edit's usual ending
  //: (dirty flag, preview). One undo step each, because the whole text goes back in one assignment.
  function docNotesWrite(box, result, done) {
    box.value = result.value;
    box.setSelectionRange(result.caret, result.caret);
    done();
  }

  //: Existing and typed keys in one picker, on the app's picker recipe (the citation row's own).
  function docNotesPickKey(existing) {
    return new Promise((resolve) => {
      const shell = pickerDialog({ title: "Cite a source", placeholder: "Pick a key or type a new one", searchLabel: "Citation key" });
      const box = pickerListbox(shell, "Citation keys");
      const paint = () => {
        const term = shell.search.value.trim();
        const items = existing.filter((key) => key.toLowerCase().includes(term.toLowerCase())).map((key) => ({ icon: "ph:quotes", label: key, about: "Cite again", value: key }));
        if (term && !existing.includes(term)) items.push({ icon: "ph:plus", label: term, about: "A new source", value: term });
        box.fill(items, term, pickerEmpty("keys", term, "ph:quotes", "Type a short key, such as smith-2020."));
      };
      shell.search.addEventListener("input", paint);
      paint();
      shell.open(resolve);
    });
  }

  function docNotesRun(kind, box, done) {
    const { selectionStart: start, selectionEnd: end, value } = box;
    if (kind === "footnote") return docNotesWrite(box, docNotes.footnote(value, start, end), done);
    if (kind === "renumber") {
      const next = docNotes.renumber(value);
      if (next === value) return toast("Footnotes are already in order", "info");
      box.value = next;
      return done();
    }
    if (kind === "references") {
      const next = docNotes.references(value);
      if (next === value) return toast(value.includes("[@") ? "References are up to date" : "Cite a source first", "info");
      box.value = next;
      return done();
    }
    if (kind === "cite-style") return docCite.choose();
    if (kind === "cite-key") {
      return docNotesPickKey(docNotes.keys(value)).then((key) => {
        if (key) docNotesWrite(box, docNotes.citation(box.value, start, end, key), done);
      });
    }
    if (kind === "signature") return docNotesWrite(box, docNotes.signature(value, start, end, stampDate(new Date())), done);
  }

  //: The rest of the notes set as Insert-menu rows (editor.js adds them in a document). No drawn signature: a picture of one is the Image row.
  function docNotesRows() {
    const row = (id, icon, label, about, keys, keywords, kind) => ({ id, group: "Advanced", icon, label, about, keys, keywords, run: (t) => editorApplyNamed(t, kind) });
    return [
      row("footnote-renumber", "ph:list-numbers", "Renumber footnotes", "Numbers 1, 2, 3 in reading order, marks and texts together", "", ["footnote", "renumber", "number", "order", "fix"], "renumber"),
      row("cite-key", "ph:quotes", "Citation by key", "Pick or type a key; its source is written at the foot", "[@key]", ["cite", "citation", "key", "source", "bibliography"], "citekey"),
      row("cite-style", "ph:student", "Citation style",
        `How sources are cited and listed: ${[...CiteEngine.STYLES, ...(window.docCiteStyles?.list() || [])].map((one) => one.name || one.title).join(", ")}`,
        "", ["citation", "style", "referencing", ...CiteEngine.STYLES.map((style) => style.id)], "citestyle"),
      { id: "styles", group: "Advanced", icon: "ph:paint-brush", label: "Styles", about: "Title, headings, body, quote, caption and code, and sets of them", keys: "", keywords: ["styles", "style", "heading", "font", "report", "academic", "word"], run: () => docStyles.open() },
      row("references", "ph:books", "Bibliography", "The list of cited sources at the end, in the document's citation style", "## References", ["references", "bibliography", "sources", "citations", "works cited"], "references"),
      row("signature", "ph:signature", "Signature block", "A line to sign on, a name and today's date; add a picture with Image", "Signed:", ["signature", "sign", "signed", "name", "date", "letter"], "signature"),
    ];
  }

  Object.assign(window, { docNotesRun, docNotesRows });
})();
