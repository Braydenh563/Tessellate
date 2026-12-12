// documents-prose-suggest.js: suggestion parsing and menus, vague link and accessibility checks.
// Split out of documents-prose.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

// DOC-SUGGEST-BEGIN
//: Fenced and inline code: a `{++` in a code sample is the sample.
function docSuggestCodeMask(text) {
  const mask = new Uint8Array(text.length);
  const patterns = [/(^|\n)[ \t]*(```|~~~)[^\n]*\n[\s\S]*?(\n[ \t]*\2[^\n]*|$)/g, /`[^`\n]+`/g];
  for (const pattern of patterns) {
    let match;
    while ((match = pattern.exec(text)) !== null) {
      if (!match[0].length) {
        pattern.lastIndex += 1;
        continue;
      }
      mask.fill(1, match.index, match.index + match[0].length);
    }
  }
  return mask;
}

//: Every suggestion in the text, in order: its kind, its whole span, and the
//: span of what it suggests (between the three-character markers).
//: **Who and when** (L-documents-34) is CriticMarkup's own comment right after the
//: mark, `{>>name, 2026-11-14T09:30:00Z<<}`: part of the span (so accepting or
//: rejecting takes it away), never of the body, and only read as a stamp when it
//: ends in an ISO date, so a reviewer's `{>>why this?<<}` stays their comment.
//: `opener`: the two marks it looks for first, as one line pattern for `docStr.lacks`.
docSuggestParse.opener = /\{\+\+|\{--/;

function docSuggestParse(text) {
  const src = String(text == null ? "" : text);
  //: Most documents hold no mark: two scans for the opener, not the code mask
  //: and the pattern, which the plugin and the status chip each ran over the
  //: whole text on every key.
  if (!src.includes("{++") && !src.includes("{--")) return [];
  const code = docSuggestCodeMask(src);
  const pattern = /\{\+\+([\s\S]*?)\+\+\}|\{--([\s\S]*?)--\}/g;
  const stamp = /\{>>(?:(.*?),\s*)?(\d{4}-\d\d-\d\d(?:T[\d:.]+(?:Z|[+-]\d\d:?\d\d)?)?)<<\}/y;
  const out = [];
  let match;
  while ((match = pattern.exec(src)) !== null) {
    if (code[match.index] === 1) continue;
    const ins = match[1] !== undefined;
    const start = match.index;
    const core = start + match[0].length;
    stamp.lastIndex = core;
    const who = stamp.exec(src);
    const end = who ? core + who[0].length : core;
    pattern.lastIndex = end;
    out.push({
      kind: ins ? "ins" : "del", start, end, bodyStart: start + 3, bodyEnd: core - 3, body: ins ? match[1] : match[2],
      author: who ? (who[1] || "").trim() : "", date: who ? who[2] : "",
    });
  }
  return out;
}

//: **What a stamp is written as**: `who` is `{ author, date }`; null writes none (the
//: callers that make no claim about who, and the tests that pin the old text). The
//: name loses the characters that would end the comment early.
docSuggestParse.stamp = (who) => {
  if (!who || !who.date) return "";
  const name = String(who.author || "").replace(/[<>{}\r\n]/g, "").trim();
  return `{>>${name ? `${name}, ` : ""}${who.date}<<}`;
};

//: "name, date" for a menu or a tooltip; the date is the day, not the second.
docSuggestParse.whoText = (mark) => {
  const day = String(mark.date || "").slice(0, 10);
  return [mark.author, day].filter(Boolean).join(", ");
};

//: Two marks of one kind that touch become one, and an empty mark goes, but
//: only in `[lo, hi]`, around the edit that made them: a `--}{--` elsewhere
//: is somebody's text. Returns the text and a function that moves an offset
//: across what was taken out.
function docSuggestNormalize(text, lo, hi) {
  const stamp = String.raw`(?:\{>>[^<\n]*<<\})?`;
  const pattern = new RegExp(String.raw`\{\+\+\+\+\}${stamp}|\{----\}${stamp}|--\}${stamp}\{--|\+\+\}${stamp}\{\+\+`, "g");
  const cuts = [];
  let match;
  while ((match = pattern.exec(text)) !== null) {
    const end = match.index + match[0].length;
    if (end >= lo && match.index <= hi) cuts.push([match.index, end]);
  }
  let out = "";
  let at = 0;
  for (const [from, to] of cuts) {
    out += text.slice(at, from);
    at = to;
  }
  out += text.slice(at);
  const move = (pos) => {
    let shift = 0;
    for (const [from, to] of cuts) {
      if (pos >= to) shift += to - from;
      else if (pos > from) return from - shift;
    }
    return pos - shift;
  };
  return { text: out, move };
}

//: **One edit, made as a suggestion.** Replacing `[from, to)` of `text` with
//: `insert`; `backward` is a Backspace, which decides where the caret lands.
//:
//: - Deleting words that were themselves suggested as an insertion deletes
//:   them for real: withdrawing your own suggestion is not a new one.
//: - Deleting anything else wraps it in `{--…--}`, merged with a deletion it
//:   touches, so a run of Backspaces is one suggestion.
//: - A marker is never split; an edit that lands only on markers or on text
//:   already suggested for deletion steps over it to the next real letter.
//: - Typing inside an insertion extends it; anywhere else it opens one.
function docSuggestEdit(text, from, to, insert, backward, who = null, depth = 0) {
  const src = String(text);
  const marks = docSuggestParse(src);
  const markAt = (i) => marks.find((mark) => mark.start <= i && i < mark.end);
  let region = "";
  let run = "";
  let changed = false;
  const flush = () => {
    if (run) region += `{--${run}--}${docSuggestParse.stamp(who)}`;
    run = "";
  };
  for (let i = from; i < to; i += 1) {
    const mark = markAt(i);
    if (mark && mark.kind === "ins" && i >= mark.bodyStart && i < mark.bodyEnd) {
      flush();
      changed = true;
    } else if (mark) {
      flush();
      region += src[i];
    } else {
      run += src[i];
      changed = true;
    }
  }
  flush();
  //: Nothing deletable in the range: a Backspace just after a marker or over
  //: a struck word. Step over the kept characters to the next real one.
  if (to > from && !changed && !insert && depth === 0) {
    let q = backward ? from : to;
    const kept = (i) => {
      const mark = markAt(i);
      return mark && !(mark.kind === "ins" && i >= mark.bodyStart && i < mark.bodyEnd);
    };
    if (backward) {
      while (q > 0 && kept(q - 1)) q -= 1;
      if (q > 0) return docSuggestEdit(src, q - 1, q, "", true, who, 1);
    } else {
      while (q < src.length && kept(q)) q += 1;
      if (q < src.length) return docSuggestEdit(src, q, q + 1, "", false, who, 1);
    }
    return { text: src, caret: backward ? from : to };
  }
  let out = src.slice(0, from) + region + src.slice(to);
  let caret = backward ? from : from + region.length;
  let hi = from + region.length;
  if (insert) {
    //: Where the typing goes, in the text after the deletion.
    const after = docSuggestParse(out);
    let p = from + region.length;
    for (const mark of after) {
      if (mark.kind === "del" && p > mark.start && p < mark.end) p = mark.end;
    }
    const host = after.find((mark) => mark.kind === "ins" && p > mark.start && p < mark.end);
    if (host) {
      p = Math.min(Math.max(p, host.bodyStart), host.bodyEnd);
      out = out.slice(0, p) + insert + out.slice(p);
      caret = p + insert.length;
    } else {
      out = `${out.slice(0, p)}{++${insert}++}${docSuggestParse.stamp(who)}${out.slice(p)}`;
      caret = p + 3 + insert.length;
    }
    hi = Math.max(hi, caret + 3);
  }
  const tidy = docSuggestNormalize(out, Math.max(0, from - 3), hi + 3);
  caret = tidy.move(caret);
  //: A Backspace leaves the caret in front of the deletion it made, so the
  //: next one reaches the letter before it; a forward delete, behind it.
  for (const mark of docSuggestParse(tidy.text)) {
    if (mark.kind !== "del" || insert) continue;
    if (backward && caret > mark.start && caret <= mark.end) caret = mark.start;
    if (!backward && caret >= mark.start && caret < mark.end) caret = mark.end;
  }
  return { text: tidy.text, caret };
}

//: Accepting or rejecting one suggestion, as an edit over its whole span.
function docSuggestResolve(mark, accept) {
  const keep = (mark.kind === "ins") === accept;
  return { from: mark.start, to: mark.end, insert: keep ? mark.body : "" };
}

//: Every suggestion accepted, or every one rejected: the text as it would be.
function docSuggestResolveAll(text, accept) {
  let out = String(text == null ? "" : text);
  const marks = docSuggestParse(out);
  for (let i = marks.length - 1; i >= 0; i -= 1) {
    const edit = docSuggestResolve(marks[i], accept);
    out = out.slice(0, edit.from) + edit.insert + out.slice(edit.to);
  }
  return out;
}

//: For Read view: struck through and highlighted, in the markdown the
//: renderer already draws, so the page shows what is proposed.
function docSuggestForRead(text) {
  const src = String(text == null ? "" : text);
  const marks = docSuggestParse(src);
  let out = src;
  for (let i = marks.length - 1; i >= 0; i -= 1) {
    const mark = marks[i];
    const body = mark.body.trim() ? (mark.kind === "ins" ? `==${mark.body}==` : `~~${mark.body}~~`) : mark.body;
    out = out.slice(0, mark.start) + body + out.slice(mark.end);
  }
  return out;
}

//: **Which finding a suggested change carries** (INBOX 689). A finding is in
//: the document's own offsets, markers included, so a misspelled word inside
//: `{++faque++}` is a finding whose span lies in the mark's body. The one
//: nearest `offset` (the press, or the caret) wins when a long insertion
//: carries several; with no offset the first does. Null when the body holds
//: none, which is the common case and leaves the menu as it always was.
function docSuggestFindingFor(mark, findings, offset) {
  const inside = (Array.isArray(findings) ? findings : []).filter(
    (finding) => finding.start < mark.bodyEnd && finding.end > mark.bodyStart
  );
  if (!inside.length) return null;
  if (typeof offset === "number") {
    const under = inside.find((finding) => offset >= finding.start && offset <= finding.end);
    if (under) return under;
  }
  return inside[0];
}

//: The rows of the one menu a press on a suggested change opens, as plain
//: data so a test can read them: the change's own answers first, the
//: all-changes rows when there is more than one change, then the finding's
//: answers (`answers`, rows from `docFindingAnswerRows`, the same ones the
//: spelling popover and the panel row are drawn from) as their own group, so
//: one press shows one surface and not a change menu over a spelling one.
//: `run` supplies the actions: `one(accept)`, `all(accept)`, `next()`.
function docSuggestMenuItems(mark, count, answers, run) {
  const what = mark.kind === "ins" ? "insertion" : "deletion";
  const by = docSuggestParse.whoText(mark);
  const items = [
    ...(by ? [{ group: "who", label: `ph:user ${by}`, disabled: true, run: () => {} }] : []),
    { group: "one", label: `ph:check Accept this ${what}`, run: run.one(true) },
    { group: "one", label: `ph:x Reject this ${what}`, run: run.one(false) },
  ];
  if (count > 1) {
    items.push(
      { group: "all", label: `ph:checks Accept all ${count}`, run: run.all(true) },
      { group: "all", label: `ph:x-circle Reject all ${count}`, run: run.all(false) },
      { group: "all", label: "ph:arrow-down Next change", run: run.next() }
    );
  }
  for (const row of answers || []) {
    items.push({ group: "finding", label: row.label, title: row.title, disabled: row.disabled === true, run: () => row.run() });
  }
  return items;
}
// DOC-SUGGEST-END

// DOC-A11Y-BEGIN
//: Link texts that say nothing on their own. Compared lowercased, with the
//: sentence's closing punctuation off.
const DOC_VAGUE_LINKS = new Set([
  "click here", "click", "here", "this", "this link", "link", "read more",
  "more", "learn more", "see here", "go", "this page", "page", "details",
]);

const DOC_ACCESS_RULES = new Set(["heading-order", "image-alt", "link-text"]);

function docAccessFindings(text) {
  const src = String(text == null ? "" : text);
  const code = docSuggestCodeMask(src);
  const out = [];
  //: Headings, by line: outside fences and the frontmatter block.
  let fence = false;
  let front = src.startsWith("---\n");
  let last = 0;
  let at = 0;
  src.split("\n").forEach((line, index) => {
    const start = at;
    at += line.length + 1;
    if (front) {
      if (index > 0 && /^---\s*$/.test(line)) front = false;
      return;
    }
    if (/^\s*(```|~~~)/.test(line)) {
      fence = !fence;
      return;
    }
    const heading = !fence && /^(#{1,6})\s+\S/.exec(line);
    if (!heading) return;
    const level = heading[1].length;
    if (last && level > last + 1) {
      out.push({
        rule: "heading-order",
        message: `A level ${level} heading under a level ${last}: level ${last + 1} is skipped, which leaves a hole in the outline a screen reader moves by`,
        start,
        end: start + line.length,
        text: line,
        replacement: null,
        alternatives: [`${"#".repeat(last + 1)}${line.slice(level)}`],
      });
    }
    last = level;
  });
  const push = (rule, match, message) => {
    if (code[match.index] === 1) return;
    out.push({ rule, message, start: match.index, end: match.index + match[0].length, text: match[0], replacement: null });
  };
  let match;
  //: Links and images in one pass: `!` in front makes it an image.
  const links = /(!?)\[([^\]\n]{0,99})\]\(([^)\s]{1,99})(?:\s[^)\n]{0,99})?\)/g;
  while ((match = links.exec(src)) !== null) {
    const words = match[2].trim();
    if (match[1] === "!") {
      if (!words) push("image-alt", match, "An image with no description: a screen reader says only its file name. Write what it shows between the brackets");
      continue;
    }
    const plain = words.toLowerCase().replace(/[.!?:,;]+$/, "");
    if (!plain) push("link-text", match, "A link with no text: a screen reader has nothing to say for it");
    else if (DOC_VAGUE_LINKS.has(plain)) push("link-text", match, `“${words}” says nothing on its own, and a screen reader lists links out of context: name where it goes`);
    else if (/^(https?:\/\/|www\.)\S+$/i.test(words)) push("link-text", match, "A web address as the link's text is read out a character at a time: name the page instead");
  }
  const images = /<img\b[^>]*>/gi;
  while ((match = images.exec(src)) !== null) {
    if (!/\balt\s*=\s*("[^"]*\S[^"]*"|'[^']*\S[^']*')/i.test(match[0])) {
      push("image-alt", match, "An image with no alt text: a screen reader says only its file name");
    }
  }
  return out.sort((a, b) => a.start - b.start);
}
// DOC-A11Y-END

//: Per document and per viewer, like the reading width: whether *this*
//: reader is suggesting in *this* document is not a fact about the text.
const DOC_SUGGEST_KEY = "docSuggestMode";

function docSuggestModes() {
  try {
    return prefs.json(DOC_SUGGEST_KEY, {}) || {};
  } catch {
    return {};
  }
}

//: Who is suggesting and when, for the stamp a new change carries: the name the person
//: gave Settings (none when they gave none: the date alone says less than a made-up
//: "You" would claim), and the moment, whole seconds in UTC.
docSuggestActive.who = (now = new Date()) => {
  const author = (typeof prefsCache === "object" && prefsCache && prefsCache.display_name) || "";
  return { author: String(author).trim(), date: now.toISOString().replace(/\.\d+Z$/, "Z") };
};

function docSuggestActive() {
  if (!currentDoc || !currentDoc.id || !docFileType().previewable) return false;
  return docSuggestModes()[currentDoc.id] === true;
}

function setDocSuggestMode(on) {
  if (!currentDoc || !currentDoc.id) {
    renderDocSuggestState();
    return toast("Save the document first.", "info");
  }
  //: Suggestions are prose markup; a code or plain-text file has none. The
  //: switch used to flip back off with no word why (the owner, 2026-10-07:
  //: "this suggest changes toggle doesnt work").
  if (on && !docFileType().previewable) {
    renderDocSuggestState();
    return toast("Suggest changes works in text documents, not code or plain files.", "info");
  }
  const modes = docSuggestModes();
  if (on) modes[currentDoc.id] = true;
  else delete modes[currentDoc.id];
  try {
    prefs.set(DOC_SUGGEST_KEY, JSON.stringify(modes));
  } catch {
    /* the mode still holds for this session through the checkbox */
  }
  renderDocSuggestState();
}

let docSuggestAnnotation = null;

let docSuggestEffect = null;

//: The filter that turns a user's edit into a suggestion, and the plugin that
//: draws suggestions and keeps their markers whole.
function docSuggestExtensions(CM) {
  const { Decoration, ViewPlugin, EditorView } = CM.view;
  if (!docSuggestAnnotation) docSuggestAnnotation = CM.state.Annotation.define();
  if (!docSuggestEffect) docSuggestEffect = CM.state.StateEffect.define();
  const filter = CM.state.EditorState.transactionFilter.of((tr) => {
    if (!tr.docChanged || tr.annotation(docSuggestAnnotation) || !docSuggestActive()) return tr;
    if (!["input", "delete", "move"].some((event) => tr.isUserEvent(event))) return tr;
    const changes = [];
    tr.changes.iterChanges((fromA, toA, _fromB, _toB, inserted) => changes.push([fromA, toA, inserted.toString()]));
    const before = docStr(tr.startState.doc);
    const backward = tr.isUserEvent("delete.backward");
    let text = before;
    let caret = 0;
    for (let i = changes.length - 1; i >= 0; i -= 1) {
      const [from, to, insert] = changes[i];
      const result = docSuggestEdit(text, from, to, insert, backward, docSuggestActive.who());
      text = result.text;
      if (i === 0) caret = result.caret;
    }
    let head = 0;
    const limit = Math.min(before.length, text.length);
    while (head < limit && before.charCodeAt(head) === text.charCodeAt(head)) head += 1;
    let tail = 0;
    while (tail < limit - head && before.charCodeAt(before.length - 1 - tail) === text.charCodeAt(text.length - 1 - tail)) {
      tail += 1;
    }
    return {
      changes: { from: head, to: before.length - tail, insert: text.slice(head, text.length - tail) },
      selection: { anchor: caret },
      scrollIntoView: true,
      annotations: [
        docSuggestAnnotation.of(true),
        CM.state.Transaction.userEvent.of(tr.annotation(CM.state.Transaction.userEvent) || "input"),
      ],
    };
  });

  function build(view, update) {
    const marks = [];
    const hidden = [];
    const hide = docView === "live";
    //: An edit to a text with no opener asks only the lines it touched (`docStr.lacks`, L-documents-26).
    const none = docStr.lacks(view.state, docSuggestParse.opener, update);
    for (const mark of none ? [] : docSuggestParse(docStr(view.state.doc))) {
      const cls = mark.kind === "ins" ? "cm-suggest-ins" : "cm-suggest-del";
      const by = docSuggestParse.whoText(mark);
      const title = `Suggested ${mark.kind === "ins" ? "insertion" : "deletion"}${by ? ` by ${by}` : ""}: click to accept or reject`;
      const edges = [[mark.start, mark.bodyStart], [mark.bodyEnd, mark.end]];
      for (const [from, to] of edges) {
        hidden.push(Decoration.replace({}).range(from, to));
        if (!hide) marks.push(Decoration.mark({ class: "cm-suggest-marker" }).range(from, to));
      }
      if (mark.bodyEnd > mark.bodyStart) {
        marks.push(
          Decoration.mark({ class: cls, attributes: { "data-doc-suggest": String(mark.start), title } }).range(mark.bodyStart, mark.bodyEnd)
        );
      }
    }
    return {
      decorations: Decoration.set(hide ? marks.concat(hidden) : marks, true),
      atomic: Decoration.set(hidden, true),
    };
  }

  const plugin = ViewPlugin.fromClass(
    class {
      constructor(view) {
        Object.assign(this, build(view));
      }
      update(update) {
        const told = update.transactions.some((tr) => tr.effects.length);
        if (update.docChanged || told) {
          Object.assign(this, build(update.view, update));
          renderDocSuggestState(true);
        }
      }
    },
    {
      decorations: (value) => value.decorations,
      eventHandlers: {
        mousedown(event, view) {
          const el = event.target instanceof Element && event.target.closest("[data-doc-suggest]");
          if (!el || event.button !== 0) return false;
          event.preventDefault();
          docSuggestMenu(view, Number(el.getAttribute("data-doc-suggest")), event.clientX, event.clientY);
          return true;
        },
      },
    }
  );
  return [
    filter,
    plugin,
    EditorView.atomicRanges.of((view) => view.plugin(plugin)?.atomic || Decoration.none),
  ];
}

function docSuggestApply(view, edit, message) {
  view.dispatch({
    changes: edit,
    annotations: [docSuggestAnnotation.of(true), window.CM6.state.Transaction.userEvent.of("input.review")],
  });
  if (message) toast(message);
}

//: The answers to one suggestion, at the pointer (or at the change, from the
//: keyboard). Recomputed from the text at the press: the mark is found again
//: by where it starts, and a mark no longer there says so.
async function docSuggestMenu(view, start, x, y) {
  const mark = docSuggestParse(docStr(view.state.doc)).find((m) => m.start === start);
  if (!mark || typeof openMenuAtPoint !== "function") return;
  const what = mark.kind === "ins" ? "insertion" : "deletion";
  const count = docSuggestParse(docStr(view.state.doc)).length;
  //: **One surface** (INBOX 689). A word that is a suggested insertion and
  //: also a spelling finding used to open this menu and, from the same press,
  //: the finding's popover over it. The finding's answers join this menu as
  //: their own group instead, and the popover is shut here and kept shut
  //: while this menu is open (`docOpenSuggestFor`).
  closeDocSuggest();
  const offset = docCmView === view ? view.posAtCoords({ x, y }) : null;
  const finding = docSuggestFindingFor(mark, docProseFound, offset);
  //: The finding's own sentence heads its group, a row that cannot be
  //: pressed, so the candidates below it say what they are candidates for
  //: (the popover this replaces opened with the same line).
  const said = finding ? String(finding.message || "") : "";
  const answers = finding
    ? [
        ...(said ? [{ label: `ph:info ${said.length > 60 ? `${said.slice(0, 57)}\u2026` : said}`, title: said, disabled: true, run: () => {} }] : []),
        ...(await docFindingAnswerRows(finding)),
      ]
    : [];
  const items = docSuggestMenuItems(mark, count, answers, {
    one: (accept) => () => docSuggestApply(view, docSuggestResolve(mark, accept)),
    all: (accept) => () => docSuggestAll(accept),
    next: () => () => docSuggestNext(),
  });
  const by = docSuggestParse.whoText(mark);
  openMenuAtPoint(items, `Suggested ${what}${by ? `, ${by}` : ""}`, x, y);
}

function docSuggestAll(accept) {
  const view = docCmView;
  if (!view) return;
  const before = docStr(view.state.doc);
  const count = docSuggestParse(before).length;
  if (!count) return toast("No suggested changes in this document.");
  docSuggestApply(
    view,
    { from: 0, to: before.length, insert: docSuggestResolveAll(before, accept) },
    `${accept ? "Accepted" : "Rejected"} ${nounCount(count, "change")}. Ctrl+Z undoes it.`
  );
}

//: The next suggestion after the caret, wrapping, selected and answered: the
//: keyboard's way to every change, since a mark is otherwise a pointer target.
function docSuggestNext() {
  const view = docCmView;
  if (!view) return;
  const marks = docSuggestParse(docStr(view.state.doc));
  if (!marks.length) return toast("No suggested changes in this document.");
  const here = view.state.selection.main.head;
  const mark = marks.find((m) => m.start > here) || marks[0];
  view.dispatch({ selection: { anchor: mark.bodyStart, head: mark.bodyEnd }, scrollIntoView: true });
  view.focus();
  requestAnimationFrame(() => {
    const at = view.coordsAtPos(mark.bodyStart) || view.contentDOM.getBoundingClientRect();
    docSuggestMenu(view, mark.start, at.left, at.bottom);
  });
}

//: The chip in the status bar and the rows in the ⋯ menu, from one count.
//: `typed`: asked by an edit, which redraws nothing when the answer is the
//: one on screen (DX1: `setLabel` rebuilt the chip's nodes on every key, a
//: structural change in the status bar that the `:has()` rules re-check).
function renderDocSuggestState(typed = false) {
  const on = docSuggestActive();
  const count = docCmView && !docStr.lacks(docCmView.state, docSuggestParse.opener) ? docSuggestParse(docStr(docCmView.state.doc)).length : 0;
  const key = `${on}|${count}|${currentDoc?.id}|${docFileType().previewable}`;
  if (typed === true && key === renderDocSuggestState.key) return;
  renderDocSuggestState.key = key;
  const box = $("doc-suggest-mode");
  if (box) box.checked = on;
  const row = $("doc-suggest-row");
  if (row) row.hidden = !!currentDoc && !docFileType().previewable;
  const chip = $("doc-suggest-status");
  if (chip) {
    chip.hidden = !on && !count;
    const changes = nounCount(count, "change");
    setLabel(chip, `ph:pencil-simple-line ${on ? `Suggesting, ${changes}` : `${changes} suggested`}`);
    chip.title = count ? "Review the next suggested change" : "Suggestion mode is on: what you type and delete is marked for review";
  }
  for (const id of ["doc-suggest-next", "doc-suggest-accept-all", "doc-suggest-reject-all"]) {
    const row = $(id);
    if (row) row.hidden = !count;
  }
}

$("doc-suggest-mode")?.addEventListener("change", (event) => setDocSuggestMode(event.currentTarget.checked));

$("doc-suggest-next")?.addEventListener("click", () => docSuggestNext());

$("doc-suggest-accept-all")?.addEventListener("click", () => docSuggestAll(true));

$("doc-suggest-reject-all")?.addEventListener("click", () => docSuggestAll(false));

$("doc-suggest-status")?.addEventListener("click", () => docSuggestNext());

//: The rows are brought up to date as the menu opens, not only as the text
//: changes: opening a different document changes the answer without an edit.
$("doc-dock-menu")?.addEventListener("toggle", () => {
  renderDocSuggestState();
  renderDocReadAloudState();
});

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
