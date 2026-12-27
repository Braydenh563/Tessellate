// documents-refs.js: what a document's references read: captions and their numbers, numbered lines and headings that
// can be pointed at, index marks and the drawn lists. Pure text in, facts out, and no page is touched.
//
// Everything is counted from the text, never typed: a caption line `Figure: Words ^id`, a cross-reference `[[#^id]]`,
// an index mark `%%index: birds, owls%%`, and a list on a line of its own (`[TOC]`, `[List of figures]`,
// `[List of tables]`, `[Index]`, `[Bibliography: key1, key2]`). `core/docrefs.py` is its twin for downloads, and both
// answer to tests/fixtures/references.json (tests/test_doc_refs.py).
(() => {
  // REFS-ENGINE-BEGIN
  const ID = "[A-Za-z0-9][A-Za-z0-9-]{0,31}";
  const AT_END = new RegExp(`(?:^|[ \\t])\\^(${ID})[ \\t]*$`);
  const CAPTION = /^(Figure|Table):[ \t]+(?=\S)/;
  const LIST = /^ {0,3}\[(toc|list of figures|list of tables|index|bibliography:[^\]\n]*)\][ \t]*$/i;
  const HEADING = /^ {0,3}(#{1,6})[ \t]+(\S.*)$/;
  const ITEM = /^([ \t]*)(?:([-*+])|(\d{1,9})[.)]|([a-z]{1,9})\.)[ \t]+(?=\S)/;
  const MARK = /%%index:([^%\n]*?)%%/g;
  const REF = new RegExp(`(?<!!)\\[\\[#\\^(${ID})\\]\\]`, "g");
  const MISSING = "Reference not found";
  //: What a text must hold for any of this to apply, so a document with none of it is never scanned.
  const ANY = /^(?:Figure|Table):[ \t]|\[\[#\^|%%index:|^ {0,3}\[(?:list of |index\]|bibliography:)/im;

  const blank = (part) => " ".repeat(part.length);

  //: The lines with code and the properties blanked, every position kept.
  function masked(lines) {
    let fence = "";
    let fm = lines[0] === "---";
    return lines.map((line, index) => {
      if (fm) {
        if (index && line.trim() === "---") fm = false;
        return blank(line);
      }
      const edge = /^\s*(`{3,}|~{3,})/.exec(line);
      if (edge && (!fence || edge[1][0] === fence)) {
        fence = fence ? "" : edge[1][0];
        return blank(line);
      }
      if (fence) return blank(line);
      return line.includes("`") ? line.replace(/`[^`\n]*`/g, blank) : line;
    });
  }

  //: A line's words as a list or a reference reads them: no id, mark, note, citation or Markdown.
  function words(line) {
    return String(line)
      .replace(AT_END, "")
      .replace(/%%[^\n]*?%%|\[\^[^\]\s]+\]|\[-?@[^\]\n]*\](?!\()/g, "")
      .replace(new RegExp(`!?${wikiLinks.shown.source}`, "g"), "$1")
      .replace(/!?\[([^[\]]*)\]\([^()]*\)/g, "$1")
      .replace(/==|\*|`|~~|(?<![\p{L}\p{N}])_|_(?![\p{L}\p{N}])/gu, "")
      .replace(/\s+/g, " ")
      .trim();
  }

  function roman(n) {
    let out = "";
    for (const [r, v] of [["x", 10], ["ix", 9], ["v", 5], ["iv", 4], ["i", 1]]) for (; n >= v; n -= v) out += r;
    return out;
  }

  const shownNumber = (level) => (level.kind === "a" ? String.fromCharCode(96 + level.n) : level.kind === "i" ? roman(level.n) : String(level.n));

  //: One list line into the stack of open lists, and its label as the page numbers it ("3", "2.b"), or "" for a bullet.
  function listed(stack, found) {
    const indent = found[1].replace(/\t/g, "    ").length;
    while (stack.length && indent < stack[stack.length - 1].indent - 1) stack.pop();
    let top = stack[stack.length - 1];
    let kind = found[2] ? found[2] : "1";
    if (found[4]) kind = top && indent <= top.indent + 1 && (top.kind === "a" || top.kind === "i") ? top.kind : found[4] === "i" ? "i" : "a";
    if (top && indent <= top.indent + 1 && top.kind === kind) top.n += 1;
    else {
      if (top && indent <= top.indent + 1) stack.pop();
      top = { indent, kind, n: found[3] ? Number(found[3]) : 1 };
      stack.push(top);
    }
    if (found[2]) return "";
    return stack.filter((level) => !"-*+".includes(level.kind)).map(shownNumber).join(".");
  }

  function scan(text) {
    const lines = String(text || "").split("\n");
    const hidden = masked(lines);
    const out = { captions: [], headings: [], items: [], marks: [], lists: [], refs: [], ids: new Map() };
    const count = { figure: 0, table: 0 };
    const stack = [];
    let section = "";
    const target = (id, one) => {
      if (id && !out.ids.has(id)) out.ids.set(id, one);
    };
    hidden.forEach((line, index) => {
      if (!line.trim()) return;
      const raw = lines[index];
      const id = AT_END.exec(line)?.[1] || "";
      let found = null;
      const item = ITEM.exec(line);
      if (item && !/^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$/.test(line)) {
        const label = listed(stack, item);
        if (label) out.items.push({ label, words: words(raw.slice(item[0].length)), id, line: index });
        target(id, { kind: label ? "item" : "block", line: index, reads: label || null });
      } else if (!stack.length || !/^[ \t]/.test(line)) stack.length = 0;
      if ((found = HEADING.exec(line))) {
        section = words(raw.slice(found[0].length - found[2].length).replace(AT_END, "").replace(/\s+#+[ \t]*$/, ""));
        out.headings.push({ level: found[1].length, words: section, id, line: index });
        target(id, { kind: "heading", line: index, reads: section });
      } else if ((found = CAPTION.exec(line))) {
        const kind = found[1].toLowerCase();
        const number = (count[kind] += 1);
        const said = words(raw.slice(found[0].length));
        out.captions.push({ kind, number, words: said, id, line: index });
        target(id, { kind, line: index, reads: `${found[1]} ${number}` });
      } else if ((found = LIST.exec(line))) {
        const [name, keys = ""] = found[1].split(":");
        out.lists.push({
          kind: { toc: "toc", "list of figures": "figures", "list of tables": "tables", index: "index", bibliography: "bibliography" }[name.toLowerCase()],
          keys: keys.split(",").map((key) => key.trim().replace(/^\[?@|\]$/g, "")).filter(Boolean),
          line: index,
        });
      }
      if (id && !item) target(id, { kind: "block", line: index, reads: null });
      if (line.includes("%%index:")) {
        for (const mark of line.matchAll(MARK)) {
          const at = mark[1].indexOf(",");
          const term = (at < 0 ? mark[1] : mark[1].slice(0, at)).trim();
          if (term) out.marks.push({ term, sub: at < 0 ? "" : mark[1].slice(at + 1).trim(), line: index, at: mark.index, under: section });
        }
      }
      if (line.includes("[[#^")) for (const ref of line.matchAll(REF)) out.refs.push({ id: ref[1], line: index, from: ref.index, to: ref.index + ref[0].length });
    });
    return out;
  }

  const folded = (text) => text.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();
  const inOrder = (a, b) => (folded(a) < folded(b) ? -1 : folded(a) > folded(b) ? 1 : 0);

  //: The index: letter groups, each entry with its places and sub-entries. A place is named by the heading it stands
  //: under (a page has no page numbers), once per heading, and points at the first mark there.
  function indexOf(found) {
    const entries = new Map();
    const entry = (map, term) => {
      const key = folded(term);
      if (!map.has(key)) map.set(key, { term, places: [], subs: new Map() });
      return map.get(key);
    };
    found.marks.forEach((mark, at) => {
      let one = entry(entries, mark.term);
      if (mark.sub) one = entry(one.subs, mark.sub);
      const name = mark.under || "the start";
      if (!one.places.some((place) => place.name === name)) one.places.push({ name, mark: at });
    });
    const sorted = (map) => [...map.values()].sort((a, b) => inOrder(a.term, b.term));
    const groups = [];
    for (const one of sorted(entries)) {
      const first = folded(one.term)[0] || "";
      const letter = /\p{L}/u.test(first) ? first.toUpperCase() : "#";
      if (groups[groups.length - 1]?.letter !== letter) groups.push({ letter, entries: [] });
      groups[groups.length - 1].entries.push({ term: one.term, places: one.places, subs: sorted(one.subs) });
    }
    return groups;
  }

  const figureLine = (one) => `${one.kind === "figure" ? "Figure" : "Table"} ${one.number}${one.words ? `: ${one.words}` : ""}`;

  //: The headings a table of contents lists: a lone first-level heading at the top is the document's name.
  function contents(found) {
    const heads = [...found.headings];
    if (heads[0]?.level === 1 && heads.filter((one) => one.level === 1).length === 1) heads.shift();
    const top = Math.min(...heads.map((one) => one.level));
    return heads.map((one) => ({ ...one, depth: one.level - top }));
  }

  //: A drawn list as the lines of a plain Markdown list, for a file that leaves the app.
  function plainList(list, found, bibliography) {
    if (list.kind === "toc") return contents(found).map((one) => `${"  ".repeat(one.depth)}- ${one.words}`);
    if (list.kind === "bibliography") return bibliography(list.keys).map((entry) => `- ${entry}`);
    if (list.kind === "index") {
      const said = (one) => `${one.term}${one.places.length ? `: ${one.places.map((place) => place.name).join(", ")}` : ""}`;
      return indexOf(found).flatMap((group) => group.entries.flatMap((one) => [`- ${said(one)}`, ...one.subs.map((sub) => `  - ${said(sub)}`)]));
    }
    return found.captions.filter((one) => `${one.kind}s` === list.kind).map((one) => `- ${figureLine(one)}`);
  }

  //: The text with its references written as words. `bibliography(keys)` gives the entries for those sources.
  function written(text, bibliography = () => []) {
    const source = String(text || "");
    if (!ANY.test(source) && !/^ {0,3}\[toc\]/im.test(source)) return source;
    const lines = source.split("\n");
    const hidden = masked(lines);
    const found = scan(source);
    const lists = new Map(found.lists.map((one) => [one.line, one]));
    const out = [];
    lines.forEach((raw, index) => {
      if (lists.has(index)) return void out.push(...plainList(lists.get(index), found, bibliography));
      let line = raw;
      const edits = [];
      for (const hit of hidden[index].matchAll(REF)) {
        const one = found.ids.get(hit[1]);
        if (!one) edits.push([hit.index, hit.index + hit[0].length, MISSING]);
        else if (one.reads !== null) edits.push([hit.index, hit.index + hit[0].length, one.reads]);
      }
      for (const hit of hidden[index].matchAll(/[ \t]?%%index:[^%\n]*%%/g)) edits.push([hit.index, hit.index + hit[0].length, ""]);
      for (const [from, to, said] of edits.sort((a, b) => b[0] - a[0])) line = line.slice(0, from) + said + line.slice(to);
      const caption = found.captions.find((one) => one.line === index);
      if (caption) line = `${figureLine({ ...caption, words: "" })}: ${line.replace(CAPTION, "").replace(AT_END, "")}`;
      if (line !== raw && !line.trim()) return;
      out.push(line);
    });
    return out.join("\n");
  }
  // REFS-ENGINE-END

  //: The property `notes: end`: the notes are headed Endnotes. Anything else keeps them at the foot.
  const notesAtEnd = (text) => (/^notes:[ \t]*(["']?)end\1[ \t]*$/m.test(/^---\n([\s\S]*?)\n---/.exec(String(text))?.[1] || ""));

  // --- writing ---------------------------------------------------------------

  //: A name a person can read in the text: the words, plain, with a number only when it is taken.
  function freeId(prefix, said, taken) {
    const slug = String(said).normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
    //: Whole, a name is 32 characters at most (`ID`), and "-12" may still go after it: a longer one stood in the text as words.
    const room = 29 - prefix.length - 1;
    const short = slug.length > room ? slug.slice(0, room + 1).replace(/-[^-]*$/, "").slice(0, room) : slug;
    const stem = short ? `${prefix}-${short}` : prefix;
    const used = new Set(taken);
    let name = stem;
    for (let n = 2; used.has(name) || name === "tab" || name === "fig"; n += 1) name = `${stem}-${n}`;
    return name;
  }

  //: `line` as a block of its own at `pos`: on that line when it is blank, else under the block it stands in, with a
  //: blank line either side (a line written straight under a table would be read as one of its rows).
  //: `above` puts it over the line instead when the caret is at that line's very start, with text before it: a contents list
  //: asked for from the first heading's start stood after that section (the document's first line, its title, keeps it under).
  //: A line of a table, a list, a quote or code is never parted from the one before it. `next` is the line after the block,
  //: where the caret goes, so what was put in is drawn and not shown as written.
  const HELD = /^\s*(?:[|>]|[-*+] |\d+[.)] |```|~~~)/;
  const parts = (lines, at) =>
    !HELD.test(lines[at]) && !HELD.test(lines[at - 1]) && lines.slice(0, at).filter((one) => /^\s*(?:```|~~~)/.test(one)).length % 2 === 0;
  function blockAt(value, pos, line, above = false) {
    const lines = String(value).split("\n");
    let at = String(value).slice(0, pos).split("\n").length - 1;
    const blank = (index) => !(lines[index] || "").trim();
    let gone = 1;
    const start = pos === 0 || value[pos - 1] === "\n";
    const said = String(value).slice(0, pos).replace(/^---\n[\s\S]*?\n---(?:\n|$)/, "").trim();
    if (above && !blank(at) && start && said && (blank(at - 1) || parts(lines, at))) gone = 0;
    else if (!blank(at)) {
      while (at + 1 < lines.length && !blank(at + 1)) at += 1;
      at += 1;
      gone = 0;
    }
    const before = lines.slice(0, at);
    const after = lines.slice(at + gone);
    while (before.length && !before[before.length - 1].trim()) before.pop();
    while (after.length && !after[0].trim()) after.shift();
    const head = before.length ? `${before.join("\n")}\n\n${line}` : line;
    return { value: `${head}${after.length ? `\n\n${after.join("\n")}` : "\n"}`, caret: head.length, next: head.length + 1 };
  }

  //: `[[#^id]]` in place of `from`..`to`, pointing at line `target`, which is given a name in the same edit if it has
  //: none.
  function refTo(value, from, to, target) {
    const text = String(value);
    const lines = text.split("\n");
    const found = scan(text);
    let id = AT_END.exec(lines[target])?.[1];
    let named = null;
    if (!id) {
      const caption = found.captions.find((one) => one.line === target);
      const other = found.headings.find((one) => one.line === target) || found.items.find((one) => one.line === target);
      const prefix = caption ? (caption.kind === "figure" ? "fig" : "tab") : /^ {0,3}#/.test(lines[target]) ? "sec" : "item";
      id = freeId(prefix, (caption || other)?.words || "", [...found.ids.keys()]);
      const end = lines.slice(0, target).reduce((sum, line) => sum + line.length + 1, 0) + lines[target].trimEnd().length;
      named = { at: end, insert: ` ^${id}` };
    }
    const mark = `[[#^${id}]]`;
    let out = text.slice(0, from) + mark + text.slice(to);
    let caret = from + mark.length;
    if (named) {
      const at = named.at >= to ? named.at + mark.length - (to - from) : named.at;
      out = out.slice(0, at) + named.insert + out.slice(at);
      if (at < caret - mark.length) caret += named.insert.length;
    }
    return { value: out, caret };
  }

  const DEFINITION = /^\[@([^\]\s]{1,40})\]:[ \t]*(.*)$/;
  const CITED = /\[-?@([^\]\s]{1,40}?)(?:, +[^\]\n]{1,60})?\](?!\()/g;
  const CHOSEN = /^( {0,3}\[bibliography:)([^\]\n]*)(\][ \t]*)$/i;
  const keysIn = (list) => list.split(",").map((key) => key.trim()).filter(Boolean);

  //: `{key, said, uses, line}` for each line that defines a source (core/cited_sources.py reads the same).
  function sourcesIn(text) {
    const lines = String(text).split("\n");
    const seen = masked(lines);
    const uses = new Map();
    const count = (key) => uses.set(key, (uses.get(key) || 0) + 1);
    const found = [];
    seen.forEach((line, index) => {
      const defines = DEFINITION.exec(line);
      if (defines) return found.push({ key: defines[1], said: DEFINITION.exec(lines[index])[2].trim(), line: index });
      const chosen = CHOSEN.exec(line);
      if (chosen) return keysIn(chosen[2]).forEach(count);
      for (const hit of line.matchAll(CITED)) count(hit[1]);
    });
    return found.map((one) => ({ ...one, uses: uses.get(one.key) || 0 }));
  }

  const folded2 = (text) => String(text).normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();

  //: What makes two lines one source: a shared DOI, address, or title and year. `parse` is CiteEngine's.
  function sameAs(said, parse) {
    const facts = parse(said);
    const doi = /\b10\.\d{4,9}\/[^\s<>"]+/.exec(said)?.[0].replace(/[.,;)]+$/, "").toLowerCase();
    const url = /\bhttps?:\/\/(?:www\.)?([^\s<>"]+)/i.exec(said)?.[1].replace(/[/.,;)#]+$/, "").toLowerCase();
    const out = [];
    if (doi) out.push(`doi:${doi}`);
    else if (url) out.push(`url:${url}`);
    if (facts?.title && facts.date) out.push(`work:${folded2(facts.title)}|${facts.date.slice(0, 4)}`);
    return out.length ? out : [`said:${folded2(said)}`];
  }

  //: The rows of one source together, in the order each was first met.
  function grouped(rows, parse) {
    const groups = [];
    const known = new Map();
    for (const row of rows) {
      const ids = sameAs(row.said, parse);
      const hits = [...new Set(ids.map((id) => known.get(id)).filter(Boolean))];
      const group = hits[0] || { rows: [], ids: [] };
      if (!hits.length) groups.push(group);
      for (const other of hits.slice(1)) {
        group.rows.push(...other.rows);
        group.ids.push(...other.ids);
        other.ids.forEach((id) => known.set(id, group));
        groups.splice(groups.indexOf(other), 1);
      }
      group.rows.push(row);
      group.ids.push(...ids);
      ids.forEach((id) => known.set(id, group));
    }
    return groups.map((group) => group.rows);
  }

  //: A text without the lines at `drop`, and without the blank lines that leaves at its end.
  function without(lines, drop) {
    const kept = lines.filter((_, index) => !drop.has(index));
    const ended = lines[lines.length - 1] === "";
    while (kept.length && !kept[kept.length - 1].trim()) kept.pop();
    return kept.join("\n") + (ended && kept.length ? "\n" : "");
  }

  const dropSource = (text, key) => without(String(text).split("\n"), new Set(sourcesIn(text).filter((one) => one.key === key).map((one) => one.line)));

  //: Every citation of `drop` made one of `keep`, in the text and in a chosen list; `drop`'s line goes.
  function mergeKeys(text, drop, keep) {
    const lines = String(text).split("\n");
    const gone = new Set(sourcesIn(text).filter((one) => one.key === drop).map((one) => one.line));
    const next = masked(lines).map((seen, index) => {
      const chosen = CHOSEN.exec(seen);
      if (chosen) return `${chosen[1]} ${[...new Set(keysIn(chosen[2]).map((key) => (key === drop ? keep : key)))].join(", ")}${chosen[3]}`;
      let line = lines[index];
      //: Right to left, so the places found in the masked line stay true.
      for (const hit of [...seen.matchAll(CITED)].reverse()) {
        if (hit[1] !== drop || gone.has(index)) continue;
        const at = hit.index + hit[0].indexOf("@") + 1;
        line = line.slice(0, at) + keep + line.slice(at + drop.length);
      }
      return line;
    });
    return without(next, gone);
  }

  //: Each line that says the source `old` said (by any of `sameAs`) says `said`, under its own key.
  function reword(text, old, said, parse) {
    const wanted = new Set(sameAs(old, parse));
    const lines = String(text).split("\n");
    for (const one of sourcesIn(text)) {
      if (sameAs(one.said, parse).some((id) => wanted.has(id))) lines[one.line] = `[@${one.key}]: ${said}`;
    }
    return lines.join("\n");
  }

  window.RefsEngine = {
    dropSource, grouped, mergeKeys, reword, sameAs, sourcesIn, ANY, AT_END,
    CAPTION, ID, LIST, MARK, MISSING, REF, blockAt, contents, figureLine, freeId, indexOf,
    masked, notesAtEnd, refTo, scan, words, written };
})();
