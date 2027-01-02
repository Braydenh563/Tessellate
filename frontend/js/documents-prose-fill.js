// documents-prose-fill.js: autofill, lorem, date, table and emoji fillers, and reading aloud.
// Split out of documents-prose.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

// PROSE-FILL-BEGIN (tests/test_prose_autofill.py runs this region in node)
const DOC_LOREM_TEXT =
  "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor " +
  "incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud " +
  "exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat. Duis aute irure " +
  "dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur. " +
  "Excepteur sint occaecat cupidatat non proident, sunt in culpa qui officia deserunt " +
  "mollit anim id est laborum.";

//: A thousand words is a lot of filler and still a string the editor inserts in
//: one frame; `lorem9999` is a typo, not a request for a novel.
const DOC_LOREM_MAX_WORDS = 1000;

//: `count` words of filler, as a sentence with a capital and a full stop; no
//: count (or zero) is the whole paragraph.
function docLorem(count) {
  if (!count) return DOC_LOREM_TEXT;
  const words = DOC_LOREM_TEXT.replace(/[.,]/g, "").toLowerCase().split(" ");
  const n = Math.min(count, DOC_LOREM_MAX_WORDS);
  const out = [];
  for (let i = 0; i < n; i += 1) out.push(words[i % words.length]);
  out[0] = out[0][0].toUpperCase() + out[0].slice(1);
  return `${out.join(" ")}.`;
}

//: The local day as YYYY-MM-DD, built by hand for the reason `docTemplateFill`
//: gives: `toISOString` is UTC and names yesterday east of Greenwich after dark.
function docIsoDay(now) {
  return [
    now.getFullYear(),
    String(now.getMonth() + 1).padStart(2, "0"),
    String(now.getDate()).padStart(2, "0"),
  ].join("-");
}

//: A date in the writer's locale. `locale` undefined is the browser's own,
//: which is the point; the tests pass one so the answer is fixed.
function docFillDate(kind, now, locale) {
  const loc = locale || undefined;
  if (kind === "today") return now.toLocaleDateString(loc, { year: "numeric", month: "long", day: "numeric" });
  if (kind === "date") return now.toLocaleDateString(loc, { year: "numeric", month: "2-digit", day: "2-digit" });
  if (kind === "time") return now.toLocaleTimeString(loc, { hour: "numeric", minute: "2-digit", ...clockOptions() });
  if (kind === "now") {
    return now.toLocaleString(loc, {
      year: "numeric", month: "long", day: "numeric", hour: "numeric", minute: "2-digit", ...clockOptions(),
    });
  }
  return docIsoDay(now);
}

//: A GFM table, the same shape the toolbar's Table makes (`applyMarkdown`'s
//: `custom: "table"`): "Column" headers and blank cells with their outer pipes,
//: so every cell is one GFM can see. `select` is the first header, chosen, so
//: typing names it.
function docFillTable(cols, rows) {
  const c = Math.max(1, Math.min(12, cols));
  const r = Math.max(1, Math.min(50, rows));
  const line = (cell) => `| ${Array(c).fill(cell).join(" | ")} |`;
  const lines = [line("Column"), line("---")];
  for (let i = 0; i < r; i += 1) lines.push(`|${"  |".repeat(c)}`);
  return { text: `${lines.join("\n")}\n`, select: [2, 2 + "Column".length] };
}

//: The document's headings as a nested list of links, each to the id the
//: renderer gives that heading (`slug`, which is markdown.js's `mdHeadingId` in the
//: browser, so a link here is the anchor there). A lone first-level heading at
//: the top is the document's title, not a section of it, and is left out.
//: Null when there is nothing to list.
function docFillToc(text, slug) {
  const heads = [];
  let fence = null;
  for (const line of String(text || "").split("\n")) {
    const open = /^\s{0,3}(`{3,}|~{3,})/.exec(line);
    if (open) {
      if (!fence) fence = open[1][0];
      else if (open[1][0] === fence) fence = null;
      continue;
    }
    if (fence) continue;
    const m = /^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$/.exec(line);
    if (m) heads.push([m[1].length, m[2]]);
  }
  if (heads.length && heads[0][0] === 1 && heads.filter(([l]) => l === 1).length === 1) heads.shift();
  if (!heads.length) return null;
  const top = Math.min(...heads.map(([l]) => l));
  const taken = new Set();
  const plain = (t) => t.replace(/\[([^[\]\n]*)\]\([^()\n]*\)/g, "$1").replace(/[`*_~]/g, "");
  const lines = heads.map(([l, t]) => `${"  ".repeat(l - top)}- [${plain(t)}](#${slug(t, taken)})`);
  return `${lines.join("\n")}\n`;
}

//: A sign-off: a line, then the name from Settings. The break is a blank line
//: because a single newline inside a paragraph renders as a space. With no
//: name set the placeholder is chosen, so typing replaces it.
function docFillSig(name) {
  const who = String(name || "").trim();
  const head = "Kind regards,\n\n";
  if (who) return { text: `${head}${who}\n`, detail: who };
  return {
    text: `${head}Your name\n`,
    select: [head.length, head.length + "Your name".length],
    detail: "Your name (set it in Settings)",
  };
}

//: `[name, glyph]` pairs. They are the icon picker's (`window.iconShortcodes`,
//: icon-picker.js, GitHub's names as aliases of its emoji), which is a lazy
//: script that this one cannot assume: until it is in the list is empty and
//: asking loads it, so the next keystroke finds the names. Not kept across
//: that gap, so a list read too early is never remembered as empty.
function docEmojiList() {
  if (!docEmojiList.table) {
    docEmojiList.table = window.iconShortcodes?.() || null;
    if (!docEmojiList.table) ensureModule("iconPicker");
  }
  return docEmojiList.table || [];
}

//: The shortcodes matching what was typed after the colon: names that start
//: with it first, then names with a later word that starts with it (`:heart`
//: finds `broken_heart`), at most `limit`.
function docEmojiMatches(query, limit = 8) {
  const q = String(query || "").toLowerCase();
  if (!q) return [];
  const all = docEmojiList();
  //: The exact name first, then the shorter: `:heart` is the heart, not
  //: `heart_eyes` because it happens to come first in the table.
  const starts = all
    .filter(([name]) => name.startsWith(q))
    .sort((a, b) => (a[0] !== q) - (b[0] !== q) || a[0].length - b[0].length);
  const words = all.filter(([name]) => !name.startsWith(q) && name.split("_").some((w) => w.startsWith(q)));
  return [...starts, ...words].slice(0, limit);
}

//: The words that expand only on a line of their own (this section's header
//: says why).
const DOC_FILL_LINE_WORDS = new Set(["today", "date", "now", "time", "iso", "todo", "callout", "hr", "toc", "sig"]);

//: **What the caret is at the end of, if it is something that expands.**
//: `before` and `after` are the caret's line either side of it. Null inside a
//: word (a caret in "lor|em" is somebody fixing a letter), and for anything
//: that is not a trigger. `start` is the column the replacement begins at.
function docFillToken(before, after) {
  if (after && /^[\w:]/.test(after)) return null;
  //: Every trigger is short, so only the line's tail is searched; an end-anchored pattern over
  //: a 90,000-character paragraph was a long task per key (L-documents-131).
  const cut = before.length > 96;
  const tail = cut ? before.slice(-96) : before;
  let m = /(^|[\s(])(:([a-z0-9_+-]{2,}))$/i.exec(tail);
  if (m && cut && m.index === 0 && !m[1]) m = null;
  if (m) return { kind: "emoji", start: before.length - m[2].length, query: m[3] };
  m = /(^|\s)(lorem(\d{0,4}))$/.exec(tail);
  if (m && cut && m.index === 0 && !m[1]) m = null;
  if (m) return { kind: "lorem", start: before.length - m[2].length, count: Number(m[3]) || 0, token: m[2] };
  if (!cut && !after.trim()) {
    m = /^(\s*)(\/?table ?(\d{1,2})x(\d{1,2}))$/.exec(before);
    if (m) return { kind: "table", start: m[1].length, cols: Number(m[3]), rows: Number(m[4]), token: m[2] };
    m = /^(\s*)([a-z]+)$/.exec(before);
    if (m && DOC_FILL_LINE_WORDS.has(m[2])) return { kind: m[2], start: m[1].length, token: m[2] };
  }
  return null;
}

//: **The rows the list offers for a token**: each `{label, detail, text}`,
//: with `select` ([from, to] inside `text`) when part of it should be chosen
//: after it lands. `ctx` is `{now, locale, name, doc, slug}`: everything that
//: is not the token, passed in so this stays a pure function.
function docFillOptions(tok, ctx) {
  if (!tok) return [];
  const now = ctx.now || new Date();
  const date = (kind) => docFillDate(kind, now, ctx.locale);
  switch (tok.kind) {
    case "emoji":
      return docEmojiMatches(tok.query).map(([name, glyph]) => ({
        label: `:${name}:`, detail: "", glyph, text: glyph,
      }));
    case "lorem": {
      const detail = tok.count
        ? `${Math.min(tok.count, DOC_LOREM_MAX_WORDS)} words of filler text`
        : "A paragraph of filler text";
      return [{ label: tok.token, detail, text: docLorem(tok.count) }];
    }
    case "table": {
      const t = docFillTable(tok.cols, tok.rows);
      const c = Math.max(1, Math.min(12, tok.cols));
      const r = Math.max(1, Math.min(50, tok.rows));
      const detail = `A table, ${nounCount(c, "column")} by ${nounCount(r, "row")}`;
      return [{ label: tok.token, detail, text: t.text, select: t.select }];
    }
    case "today":
      return [
        { label: "today", detail: date("today"), text: date("today") },
        { label: "today", detail: date("iso"), text: date("iso") },
      ];
    case "date":
      return [
        { label: "date", detail: date("date"), text: date("date") },
        { label: "date", detail: date("today"), text: date("today") },
        { label: "date", detail: date("iso"), text: date("iso") },
      ];
    case "now":
      return [{ label: "now", detail: date("now"), text: date("now") }];
    case "time":
      return [{ label: "time", detail: date("time"), text: date("time") }];
    case "iso":
      return [{ label: "iso", detail: date("iso"), text: date("iso") }];
    case "todo":
      return [{ label: "todo", detail: "A task to tick", text: "- [ ] " }];
    case "hr":
      return [{ label: "hr", detail: "A divider", text: "---\n" }];
    case "callout":
      return [
        { label: "callout", detail: "A note box", text: "> [!note]\n> " },
        { label: "callout", detail: "A tip box", text: "> [!tip]\n> " },
        { label: "callout", detail: "A warning box", text: "> [!warning]\n> " },
      ];
    case "toc": {
      const toc = docFillToc(ctx.doc, ctx.slug);
      if (!toc) return [];
      const n = toc.trim().split("\n").length;
      return [{ label: "toc", detail: `Contents, ${nounCount(n, "heading")}`, text: toc }];
    }
    case "sig": {
      const sig = docFillSig(ctx.name);
      return [{ label: "sig", detail: sig.detail, text: sig.text, select: sig.select }];
    }
    default:
      return [];
  }
}

//: What the ghost after the caret shows for a row: the first line of what it
//: would write, cut to a glance.
function docFillGhost(option) {
  const first = String(option.text || "").split("\n")[0];
  return first.length > 48 ? `${first.slice(0, 47)}…` : first;
}

//: A letter or a digit in any script, for the pairs below.
const DOC_WORD_CHAR = /[\p{L}\p{N}]/u;

//: **Smart quotes and dashes, for one typed character.** Returns
//: `{back, insert}` (how many characters before the caret to replace, and with
//: what) or null to type the character as it is. A quote opens after a space,
//: an opening bracket or a dash, and closes anywhere else, which also makes the
//: one in `don't` an apostrophe. Two hyphens become an em dash, the one dash
//: every word processor makes from them; never at the start of a line, where
//: `--` is on its way to a `---` divider or front matter, and never after a
//: pipe or a colon, where it is a table's rule. Inside `inline code` nothing
//: changes (an odd number of backticks before the caret).
function docSmartPunct(before, ch) {
  if (((before.match(/`/g) || []).length % 2) === 1) return null;
  if (ch === '"' || ch === "'") {
    const prev = before.slice(-1);
    const opens = !prev || /[\s([{\u2014\u2013-]/.test(prev);
    if (ch === '"') return { back: 0, insert: opens ? "“" : "”" };
    return { back: 0, insert: opens ? "‘" : "’" };
  }
  if (ch === "-" && before.endsWith("-")) {
    if (/^\s*-$/.test(before) || /[|:]\s*-$/.test(before) || before.endsWith("--")) return null;
    return { back: 1, insert: "\u2014" };
  }
  return null;
}

//: **`#tag` completion in markdown** (DOCUMENTS_PLAN 23 L5), `docPairInput.tag`
//: and `.tagSource`, properties not globals (the scope ratchet). `before` is the
//: line up to the caret; returns the typed word after a `#` that opens a word
//: (`#wi` in `fix #wi`), or null. Not a heading (`## Plan`), not `#` inside a
//: word (`C#`, a URL anchor), and nothing until a letter follows the `#`.
docPairInput.tag = (before) => {
  if (/^\s{0,3}#{1,6}(?:\s|$)/.test(before)) return null;
  const m = /(?:^|\s)#([\p{L}\p{N}_-]+)$/u.exec(before);
  return m ? m[1] : null;
};

//: The completion source for it: the tags the tag fields offer (`/tags`,
//: the same answer `tag-suggest.js` reads), most used first. Silent about
//: code, fences and headings, and about a failed fetch.
docPairInput.tagSource = (CM) => {
  return async (context) => {
    if (docFileType().ext !== "md") return null;
    const line = context.state.doc.lineAt(context.pos);
    const typed = docPairInput.tag(line.text.slice(0, context.pos - line.from));
    if (typed === null || docInCodeAt(CM, context.state, context.pos)) return null;
    const counts = await apiJson("/tags", { silent: true, cacheMs: 30000 }).catch(() => null);
    if (!counts || context.aborted) return null;
    const options = Object.entries(counts)
      .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
      .map(([name, count]) => ({ label: `#${name}`, detail: String(count), type: "keyword" }));
    return options.length ? { from: context.pos - typed.length - 1, options, validFor: /^#[\p{L}\p{N}_-]*$/u } : null;
  };
};

// DOC-CITE-BEGIN (tests/test_doc_citations.py runs this region in node)
//: **Citations** (DOCUMENTS_PLAN row 2): `[@key]` in the prose and `[@key]: the source` at the foot, the footnote
//: model with another sigil. cite-engine.js says what each reads as; this writes them. Properties of `docPairInput`,
//: not globals (the scope ratchet).
docPairInput.citeKey = (source, taken) => {
  const text = String(source || "").trim().replace(/^\[([^[\]]+)\]\(\S*\)$/, "$1");
  const url = /^https?:\/\/(?:www\.)?([^/\s?#]+)/i.exec(text);
  const base =
    (url ? url[1].split(".")[0] : text.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim().split(" ").slice(0, 2).join("-"))
      .replace(/[^\p{L}\p{N}-]/gu, "")
      .slice(0, 24) || "source";
  let key = base;
  for (let n = 2; taken.includes(key); n += 1) key = `${base}${n}`;
  return key;
};

//: The text a citation of this source carries: an address in angle brackets, else what was typed.
docPairInput.citeText = (source) => {
  const text = String(source || "").trim();
  return /^https?:\/\/\S+$/i.test(text) ? `<${text}>` : text;
};

//: The keys defined in a text (`[@key]: ...` at the start of a line), in order.
docPairInput.citeKeys = (text) => [...String(text || "").matchAll(/^\[@([^\]\s]{1,40})\]:/gm)].map((m) => m[1]);

//: What the box holds once a source is cited at the caret: the reference there, the definition at the foot (a
//: source cited before keeps its key). Returns the new value and where the caret goes.
//: `name` is what a new key is made from and `page` the place cited.
docPairInput.citeInsert = (value, start, end, source, { name = source, page = "" } = {}) => {
  const wanted = docPairInput.citeText(source);
  const keys = docPairInput.citeKeys(value);
  const known = keys.find((key) => value.split("\n").includes(`[@${key}]: ${wanted}`));
  const key = known || docPairInput.citeKey(name, keys);
  const mark = `[@${key}${page ? `, ${page}` : ""}]`;
  let next = value.slice(0, start) + mark + value.slice(end);
  if (!known) {
    const gap = keys.length ? "\n" : "\n\n";
    next = `${next.replace(/\s+$/, "")}${gap}[@${key}]: ${wanted}\n`;
  }
  return { value: next, caret: start + mark.length };
};

// DOC-CITE-END

//: **`\ref{` and `\eqref{` completion**: the labels of the page's equations,
//: with the number each one takes (`docMathRender.labels.index`, the same map
//: the rendered number reads). `docPairInput.refTyped` is the typed key after
//: the open brace, or null.
docPairInput.refTyped = (before) => {
  const m = /\\(?:eqref|ref)\{([\w:.-]*)$/.exec(before);
  return m ? m[1] : null;
};

docPairInput.refSource = (CM) => (context) => {
  const line = context.state.doc.lineAt(context.pos);
  const typed = docPairInput.refTyped(line.text.slice(0, context.pos - line.from));
  if (typed === null || !docMathRender.labels) return null;
  const labels = docMathRender.labels.index(docStr(context.state.doc));
  const options = [...labels]
    .filter(([key]) => !key.startsWith("eq-auto-"))
    .map(([key, number]) => ({ label: key, detail: `(${number})`, type: "variable" }));
  return options.length ? { from: context.pos - typed.length, options, validFor: /^[\w:.-]*$/ } : null;
};

// DOC-FENCE-BEGIN (tests/test_live_code_blocks.py runs this region in node)
//: **Live code blocks** (the owner, 2026-10-07 and 2026-10-26). A fenced block
//: that names a language is not a second editor: the Markdown parser mounts
//: that language on the block (`codeLanguages`, documents.js), so the one
//: editor gives it the language's colour, indentation and brackets, and the
//: source below gives it the language's completion. The stored text stays the
//: fenced Markdown. Properties of `docPairInput`, not globals (the scope
//: ratchet), like `tagSource` above.
//:
//: The words an info string may name, and the file type each one means.
docPairInput.fenceNames = {
  js: "js", javascript: "js", jsx: "js", ts: "ts", typescript: "ts", tsx: "ts",
  py: "py", python: "py", css: "css", html: "html", json: "json",
  yaml: "yaml", yml: "yaml", sh: "bash", bash: "bash", shell: "bash", zsh: "bash",
  sql: "sql", toml: "toml", go: "go", rust: "rs", rs: "rs", c: "c", cpp: "cpp", "c++": "cpp",
  cs: "cs", csharp: "cs", java: "java", kotlin: "kt", kt: "kt", ruby: "rb", rb: "rb",
  xml: "xml", svg: "xml", swift: "swift", r: "r", ini: "ini",
};

//: The file type an info string names (`python title="fit.py"`, `{.sh}`), or
//: null for no language or one the bundle has no mode for (mermaid, text).
docPairInput.fenceExt = (info) => {
  const word = /^[{.\s]*([A-Za-z+#][\w+#-]*)/.exec(String(info || ""));
  return word ? docPairInput.fenceNames[word[1].toLowerCase()] || null : null;
};

//: An info string as the language word and the `title="fit.py"` beside it.
docPairInput.fenceParts = (info) => {
  const text = String(info || "");
  const title = /\btitle=(?:"([^"]*)"|'([^']*)')/.exec(text);
  const word = /^[{.\s]*([A-Za-z+#][\w+#-]*)/.exec(text.replace(/\btitle=(?:"[^"]*"|'[^']*')/, ""));
  return { language: word ? word[1] : "", title: title ? title[1] ?? title[2] : "" };
};

docPairInput.fenceCache = new Map();

//: The `codeLanguages` callback of the Markdown language: a Language, or null.
docPairInput.fenceLanguage = (CM, info) => {
  const ext = docPairInput.fenceExt(info);
  if (!ext) return null;
  const cache = docPairInput.fenceCache;
  if (!cache.has(ext)) {
    const support = docCmLanguageFor(CM, ext);
    cache.set(ext, (support && (support.language || (support.parser ? support : null))) || null);
  }
  return cache.get(ext);
};

//: The fenced block around a position, or null.
docPairInput.fenceAt = (CM, state, pos) => {
  for (let node = CM.language.syntaxTree(state).resolveInner(pos, -1); node; node = node.parent) {
    if (node.name === "FencedCode") return node;
  }
  return null;
};

//: Typing the language after the opening ``` offers the names above.
docPairInput.fenceInfo = (context, block) => {
  const open = context.state.doc.lineAt(block.from);
  const before = open.text.slice(0, context.pos - open.from);
  const typed = /[\w+#-]*$/.exec(before)[0];
  if (before.slice(0, before.length - typed.length).replace(/^\s*[`~]{3,}/, "").trim()) return null;
  const options = Object.keys(docPairInput.fenceNames).map((label) => ({ label, type: "keyword" }));
  return { from: context.pos - typed.length, options, validFor: /^[\w+#-]*$/ };
};

//: The completion sources the language packages bring. A package registers
//: them in its own `LanguageSupport`, which only a file of that language
//: mounts, so for a block they are named here, from the same bundle.
docPairInput.fenceCompleters = new Map();

docPairInput.fenceCompletersFor = (CM, ext) => {
  const cache = docPairInput.fenceCompleters;
  if (cache.has(ext)) return cache.get(ext);
  const skip = ["LineComment", "BlockComment", "String", "TemplateString", "VariableDefinition", "PropertyDefinition"];
  const list = (items) => CM.autocomplete.ifNotIn(skip, CM.autocomplete.completeFromList(items));
  const js = CM.javascript;
  const make = {
    js: () => [js.localCompletionSource, js.scopeCompletionSource(globalThis), list(js.snippets)],
    ts: () => [js.localCompletionSource, js.scopeCompletionSource(globalThis), list(js.typescriptSnippets)],
    py: () => [CM.python.localCompletionSource, CM.python.globalCompletion],
    css: () => [CM.css.cssCompletionSource],
    html: () => [CM.html.htmlCompletionSource],
  }[ext];
  cache.set(ext, make ? make() : []);
  return cache.get(ext);
};

//: Inside a block with a language: that language's own sources, then its
//: reserved words for the languages without any. Every source is asked and
//: the answers that start at the same place are one list: the first source
//: with options is often the scope's own names, none of which match what is
//: being typed.
docPairInput.fenceBody = async (CM, context, block) => {
  const info = block.node.getChild("CodeInfo");
  const ext = docPairInput.fenceExt(info ? context.state.sliceDoc(info.from, info.to) : "");
  if (!ext) return null;
  let merged = null;
  for (const source of docPairInput.fenceCompletersFor(CM, ext)) {
    const found = await source(context);
    if (!found || !found.options.length) continue;
    if (!merged) merged = { ...found, options: [...found.options] };
    else if (found.from === merged.from) merged.options.push(...found.options);
  }
  if (merged) return merged;
  const word = context.matchBefore(/[A-Za-z_$][\w$]*/);
  const words = (DOC_CODE_KEYWORDS[ext] || "").split(" ").filter(Boolean);
  if (!words.length || !word || (word.from === word.to && !context.explicit)) return null;
  return CM.autocomplete.completeFromList(words.map((label) => ({ label, type: "keyword" })))(context);
};

docPairInput.fenceSource = (CM) => async (context) => {
  if (docFileType().ext !== "md") return null;
  const block = docPairInput.fenceAt(CM, context.state, context.pos);
  if (!block) return null;
  const open = context.state.doc.lineAt(block.from);
  if (context.pos <= open.to) return docPairInput.fenceInfo(context, block);
  const close = context.state.doc.lineAt(block.to);
  if (close.number > open.number && context.pos >= close.from && /^\s*[`~]{3,}\s*$/.test(close.text)) return null;
  return docPairInput.fenceBody(CM, context, block);
};
// DOC-FENCE-END

//: The characters that pair, and what closes each.
const DOC_PAIR_CLOSE = { "(": ")", "[": "]", "{": "}", "`": "`", "_": "_", "*": "*" };

const DOC_PAIR_CLOSERS = new Set([")", "]", "}"]);

//: **Pairs, for one typed character.** Returns `{insert, caret}` (the text
//: that replaces the selection and where in it the caret lands), `{insert,
//: select}` (the part of it to select), `{step: 1}` (type nothing, move past
//: the closer) or null to type the character as it is; `removeAfter` is how
//: many characters after the caret go too. `markdown` is false for a plain
//: text file, which pairs brackets and nothing else.
//:
//: - A selection is wrapped, and stays selected, so `*` twice makes it bold.
//: - A bracket closes itself before a space, the end of the line or a closer;
//:   its closer typed in front of itself is stepped over. `[` typed inside an
//:   empty `[]` gives `[[` with no closers, because the `[[` link menu writes
//:   its own `]]` (editor.js's `editorRunItem`).
//: - A backtick pairs away from a word and never after another one, so three
//:   typed in a row are a fence, not a pair and a spare.
//: - `*` does not pair alone (a bullet, `2*3`); the second of two opens bold,
//:   `**|**`. `_` pairs alone away from a word (never in `snake_case`), and the
//:   second makes `__|__`. A third in an empty double pair is a divider
//:   (`***`), so the pairs collapse.
//: - The closer of an emphasis, typed after a word, steps over.
function docPairInput(before, after, ch, selected, markdown = true) {
  const next = after[0] || "";
  if (!(ch in DOC_PAIR_CLOSE)) {
    if (DOC_PAIR_CLOSERS.has(ch) && next === ch) return { step: 1 };
    return null;
  }
  const isBracket = ch === "(" || ch === "[" || ch === "{";
  if (!markdown && !isBracket) return null;
  const close = DOC_PAIR_CLOSE[ch];
  if (selected) return { insert: `${ch}${selected}${close}`, select: [1, 1 + selected.length] };
  const prev = before.slice(-1);
  const prev2 = before.slice(-2, -1);
  const clear = !next || /[\s)\]}.,;:!?]/.test(next);
  const opening = (c) => !c || /[\s([{>"'“‘]/.test(c);
  if (isBracket) {
    if (ch === "[" && prev === "[" && next === "]") return { insert: "[", caret: 1, removeAfter: 1 };
    if (!clear) return null;
    return { insert: `${ch}${close}`, caret: 1 };
  }
  if (ch === "`") {
    if (next === "`") return { step: 1 };
    if (prev === "`" || DOC_WORD_CHAR.test(prev) || !clear) return null;
    return { insert: "``", caret: 1 };
  }
  // `*` and `_`.
  if (next === ch) {
    if (before.endsWith(ch + ch) && after.startsWith(ch + ch) && opening(before.slice(-3, -2))) {
      return { insert: ch, caret: 1, removeAfter: 2 };
    }
    if (prev === ch && opening(prev2)) return { insert: ch + ch, caret: 1 };
    if (prev && !/\s/.test(prev)) return { step: 1 };
    return null;
  }
  if (!clear) return null;
  if (ch === "*") return prev === "*" && opening(prev2) ? { insert: "***", caret: 1 } : null;
  return opening(prev) ? { insert: "__", caret: 1 } : null;
}

//: Backspace between the two halves of an empty pair takes both. Returns how
//: many characters to delete on each side, or 0 to leave Backspace alone.
function docPairBackspace(before, after) {
  const prev = before.slice(-1);
  const next = after[0];
  if (!prev || !next || DOC_PAIR_CLOSE[prev] !== next) return 0;
  if (prev === "*" && !(before.endsWith("**") && after.startsWith("**"))) return 0;
  return 1;
}

//: **Enter on an empty list item ends the list, or steps it out one level.**
//: The markdown keymap's own answer (`insertNewlineContinueMarkup`) to an
//: empty item in a tight list is to make the list loose: measured, `- [ ] Buy
//: milk`, Enter, Enter left `- [ ] Buy milk`, a blank line and a fresh empty
//: item, so leaving a list took three presses and changed its spacing on the
//: way. Every editor the owner compares this with ends the list on the second
//: Enter. Returns the line's new text, or null when the line is not an empty
//: item (the keymap's continuation then runs as before).
function docListEnter(line) {
  //: An empty quote line ends the quote the same way (a nested one steps out
  //: a level); the keymap's own answer left `>` and a fresh `> ` under it.
  if (/^(?:>[ \t]?)+$/.test(line)) {
    const depth = line.split(">").length - 1;
    return depth > 1 ? "> ".repeat(depth - 1) : "";
  }
  const m = /^(\s*)(?:[-*+]|\d{1,9}[.)])(?: \[[ xX]\])? ?$/.exec(line);
  if (!m) return null;
  const indent = m[1];
  if (!indent) return "";
  //: One level out: a tab, or four spaces where the indent is in fours, or two.
  if (indent.endsWith("\t")) return line.slice(1);
  const step = indent.length >= 4 && indent.length % 4 === 0 ? 4 : 2;
  return line.slice(Math.min(step, indent.length));
}

//: **Backspace on an empty list item removes the marker and its indent**
//: (DX14, audit 1102), as Notion and Obsidian do. The markdown keymap's own
//: Backspace swapped the marker for spaces to keep the text aligned, which left
//: `- one` over a line of two spaces. Returns the line's new text ("") or null
//: when the line is not an empty list item (a quote line is left to the keymap).
docListEnter.backspace = (line) => (!line.startsWith(">") && docListEnter(line) !== null ? "" : null);

//: **An ordered list is numbered again after a line comes or goes** (DX15,
//: audit 1102): deleting item 2 left `1. a`, `3. c`, and Live showed "3.". The
//: items of a run (one indent and one delimiter, with deeper lines and single
//: blank lines between) are counted from the run's first number. A run whose
//: numbers are all equal (`1.` on every line, the lazy way) and one inside a code
//: fence are left alone. `lines` is the document's lines and `touched` the
//: 0-based lines an edit changed; returns `[line, from, to, digits]` edits.
docListEnter.renumber = (lines, touched) => {
  const item = (text) => /^(\s*)(\d{1,9})([.)])\s/.exec(text);
  const fenced = new Array(lines.length).fill(false);
  let open = false;
  lines.forEach((text, i) => {
    if (/^\s*(?:`{3,}|~{3,})/.test(text)) open = !open;
    fenced[i] = open;
  });
  const edits = [];
  const seen = new Set();
  for (const at of touched) {
    const here = at >= 0 && at < lines.length && !fenced[at] ? item(lines[at]) : null;
    if (!here || seen.has(at)) continue;
    const indent = here[1].length;
    const member = (i) => {
      const m = item(lines[i]);
      return m && m[1].length === indent && m[3] === here[3] && !fenced[i];
    };
    const members = [at];
    for (const step of [-1, 1]) {
      let blank = 0;
      for (let i = at + step; i >= 0 && i < lines.length && !fenced[i]; i += step) {
        const text = lines[i];
        if (member(i)) {
          members[step < 0 ? "unshift" : "push"](i);
          blank = 0;
        } else if (!text.trim()) {
          if ((blank += 1) > 1) break;
        } else if (/^\s*/.exec(text)[0].length > indent) {
          blank = 0;
        } else break;
      }
    }
    members.forEach((i) => seen.add(i));
    const numbers = members.map((i) => Number(item(lines[i])[2]));
    if (numbers.every((n) => n === numbers[0])) continue;
    members.forEach((i, k) => {
      const m = item(lines[i]);
      if (numbers[k] !== numbers[0] + k) edits.push([i, m[1].length, m[1].length + m[2].length, String(numbers[0] + k)]);
    });
  }
  return edits;
};

//: **Ending a list leaves the blank line after it** (dog2 item 6). The empty
//: item became an empty line directly under the last item, so a heading or a
//: fence typed next sat flush against the list. `next` is `docListEnter`'s
//: answer and `prev` the line above; only a top-level exit under a real line
//: gets the extra newline, so the caret lands one line below a blank one.
function docListExitText(next, prev) {
  return next === "" && typeof prev === "string" && prev.trim() !== "" ? "\n" : next;
}

//: **Retyping "- " on an auto-bullet does not nest** (dogfood item 3). `before`
//: is the line up to the caret with the dash already typed ("- -"), `typed`
//: the space. Returns the line to keep ("- "), or null. The same for a
//: number (`2. 2.`) and a box, typed whole or as its brackets (`- [ ] - [ ]`, `- [ ] [ ]`): a box in a box.
function docBulletRetype(before, typed) {
  if (typed !== " ") return null;
  const m = /^(\s*[-*+] )[-*+]$/.exec(before) || /^(\s*(\d{1,9}[.)]) )\2$/.exec(before)
    || /^(\s*[-*+] \[[ xX]\] )(?:[-*+] )?\[ ?\]$/.exec(before);
  return m ? m[1] : null;
}

//: **A closing fence goes back to the opening fence's indent** (dogfood item
//: 4: Enter kept the code's indent). `above` is the lines before, `line` the
//: current one. Returns the indent it should have, or null.
function docFenceCloseIndent(above, line) {
  const close = /^(\s*)(`{3,}|~{3,})$/.exec(line);
  if (!close) return null;
  let open = null;
  for (const text of above) {
    const f = /^(\s*)(`{3,}|~{3,})(.*)$/.exec(text);
    if (!f) continue;
    if (!open) {
      if (f[2][0] === "`" && f[3].includes("`")) continue;
      open = { indent: f[1], ch: f[2][0], len: f[2].length };
    } else if (f[2][0] === open.ch && f[2].length >= open.len && !f[3].trim()) {
      open = null;
    }
  }
  if (!open || close[2][0] !== open.ch || close[2].length < open.len) return null;
  return close[1] === open.indent ? null : open.indent;
}
// PROSE-FILL-END

//: Whether the open document is prose for these purposes: markdown and plain
//: text, never a code file (which has its own list) or CSV.
function docProseFillOn() {
  if (typeof docFileType !== "function") return false;
  const ext = docFileType().ext;
  return ext === "md" || ext === "txt";
}

//: **Suggestions stand beside the text where there is room, until the writer picks a side** (DOCUMENTS_PLAN 29). Under
//: the text at 1440x900 the panel was 144px: two findings of 28, their buttons 1,000px from the words. Read as the panel
//: opens, from the editor's own box, so a split view, the code panel and a wide sidebar each count; 880 leaves a line
//: of about 60 characters.
function docProseRoomSide() {
  const box = document.getElementById(docView === "rendered" ? "doc-panes" : "doc-editor");
  docProseRoomSide.side = (box?.clientWidth || 0) >= 880 ? "right" : "bottom";
}
docProseRoomSide.side = "bottom";

// READ-ALOUD: a document said by the window's own voices.
//: Markdown read as words: the syntax is not said, a deletion suggested in
//: suggestion mode is not said, a link says its text and a comment nothing.
function docSpeakable(text) {
  return String(text || "")
    .replace(/\{--[\s\S]*?--\}/g, "")
    .replace(/\{\+\+|\+\+\}/g, "")
    .replace(/\{>>[^<\n]*<<\}/g, "")
    .replace(/%%[^%\n]*%%/g, "")
    .replace(/!\[([^[\]\n]*)\]\([^()\n]*\)/g, "$1")
    .replace(/\[\[(?:[^\]|]*\|)?([^\]]*)\]\]/g, "$1")
    .replace(/\[([^[\]\n]*)\]\([^()\n]*\)/g, "$1")
    .replace(/^\s{0,3}(?:#{1,6}|>|[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?/, "")
    .replace(/\^[A-Za-z0-9-]+$/, "")
    .replace(/<[^>]+>/g, "")
    .replace(/[*_~=`|]+/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

//: The sentences of `text` between `from` and `to`, each with its span in
//: the document. Per line, because a heading or a list item has no full
//: stop and would otherwise run into the paragraph under it; fenced code is
//: not read.
function docReadAloudSentences(text, from, to) {
  const out = [];
  const segmenter =
    typeof Intl === "object" && typeof Intl.Segmenter === "function"
      ? new Intl.Segmenter(undefined, { granularity: "sentence" })
      : null;
  let fence = false;
  let at = 0;
  for (const line of text.split("\n")) {
    const start = at;
    at += line.length + 1;
    if (/^\s*(```|~~~)/.test(line)) {
      fence = !fence;
      continue;
    }
    if (fence || start + line.length < from || start >= to) continue;
    const pieces = segmenter
      ? [...segmenter.segment(line)].map((s) => [s.index, s.segment])
      : (line.match(/[^.!?]+[.!?]*\s*/g) || []).reduce((list, s) => {
          const index = list.length ? list[list.length - 1][0] + list[list.length - 1][1].length : 0;
          list.push([index, s]);
          return list;
        }, []);
    for (const [index, segment] of pieces) {
      const lead = segment.length - segment.trimStart().length;
      const s = start + index + lead;
      const e = start + index + segment.trimEnd().length;
      if (e <= s || e <= from || s >= to || !docSpeakable(segment)) continue;
      out.push({ from: Math.max(s, from), to: Math.min(e, to) });
    }
  }
  return out;
}

let docReadAloud = null;

let docReadAloudEffect = null;

function docReadAloudVoice(lang) {
  if (!window.speechSynthesis) return null;
  const voices = window.speechSynthesis.getVoices() || [];
  const local = voices.filter((voice) => voice.localService !== false);
  //: The voice named in Settings, Read aloud (L333) wins when this browser still has it.
  const named = typeof prefs === "object" && prefs ? prefs.get("read-aloud-voice-name", "") : "";
  const chosen = named && local.find((voice) => voice.name === named);
  if (chosen) return chosen;
  const prefix = String(lang || "en").slice(0, 2).toLowerCase();
  return (
    local.find((voice) => voice.default && voice.lang.toLowerCase().startsWith(prefix)) ||
    local.find((voice) => voice.lang.toLowerCase().startsWith(prefix)) ||
    local.find((voice) => voice.default) ||
    local[0] ||
    null
  );
}

//: From the selection, or from the start of the sentence the caret is in to
//: the end of the document.
function docReadAloudStart() {
  const view = docCmView;
  if (!view) return;
  if (!window.speechSynthesis || typeof SpeechSynthesisUtterance !== "function") {
    return toast("This window has no speech voices to read with.", "info");
  }
  docReadAloudStop();
  const text = docStr(view.state.doc);
  const selection = view.state.selection.main;
  const from = selection.empty ? view.state.doc.lineAt(selection.head).from : selection.from;
  const to = selection.empty ? text.length : selection.to;
  const queue = docReadAloudSentences(text, from, to).filter(
    (sentence) => !selection.empty || sentence.to > selection.head || sentence.to === text.length
  );
  if (!queue.length) return toast("Nothing to read from here.");
  docReadAloud = { queue, index: 0, docId: currentDoc && currentDoc.id, utterance: null };
  renderDocReadAloudState();
  docReadAloudNext();
}

function docReadAloudNext() {
  const state = docReadAloud;
  const view = docCmView;
  if (!state || !view) return;
  if (state.index >= state.queue.length || (currentDoc && currentDoc.id) !== state.docId) {
    return docReadAloudStop();
  }
  const sentence = state.queue[state.index];
  const words = docSpeakable(view.state.doc.sliceString(sentence.from, sentence.to));
  if (!words) {
    state.index += 1;
    return docReadAloudNext();
  }
  const utterance = new SpeechSynthesisUtterance(words);
  utterance.lang = document.documentElement.lang || navigator.language || "en";
  const voice = docReadAloudVoice(utterance.lang);
  try {
    if (voice) utterance.voice = voice;
  } catch {
    //: Not a voice this engine will take: its own default speaks instead.
  }
  utterance.onend = () => {
    if (docReadAloud !== state) return;
    state.index += 1;
    docReadAloudNext();
  };
  utterance.onerror = (event) => {
    if (docReadAloud !== state) return;
    if (event.error === "canceled" || event.error === "interrupted") return;
    //: The engine's error codes in words (audit 1212: a raw code was the reason); any other is the voice not answering.
    const said = { "not-allowed": "the browser did not allow speech here", network: "the voice needs a connection",
      "audio-busy": "the sound output is busy", "audio-hardware": "the sound output is busy",
      "language-unavailable": "this voice is not available", "voice-unavailable": "this voice is not available" };
    toast(`Reading stopped: ${said[event.error] || "the voice did not answer"}.`, "info");
    docReadAloudStop();
  };
  //: Held on the state, not only in a closure: Chromium collects an
  //: utterance nothing references and then never fires its `end`.
  state.utterance = utterance;
  view.dispatch({
    effects: [
      docReadAloudEffect.of(sentence),
      window.CM6.view.EditorView.scrollIntoView(sentence.from, { y: "nearest" }),
    ],
  });
  try {
    window.speechSynthesis.speak(utterance);
  } catch (error) {
    toast("Reading stopped: the voice did not answer.", "info");
    docReadAloudStop();
  }
}

function docReadAloudStop() {
  const was = docReadAloud;
  docReadAloud = null;
  if (was && window.speechSynthesis) window.speechSynthesis.cancel();
  if (was && docCmView && docReadAloudEffect) docCmView.dispatch({ effects: docReadAloudEffect.of(null) });
  renderDocReadAloudState();
}

function renderDocReadAloudState() {
  const on = Boolean(docReadAloud);
  const row = $("doc-read-aloud");
  if (row) {
    setLabel(row, on ? "ph:stop Stop reading" : "ph:speaker-high Read aloud");
    row.setAttribute("aria-pressed", on ? "true" : "false");
  }
  const stop = $("doc-read-stop");
  if (stop) stop.hidden = !on;
}
