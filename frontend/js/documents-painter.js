// documents-painter.js: the format painter (L-documents-257). Press it with the caret in formatted text: it picks up the
// inline marks and the block kind there, and the next selection (or the word clicked) is painted with them, as one undo step.
// The pick-up and the paint are pure text in, text out (`docAlign.painter.pick`, `.apply`, bracketed for tests/test_doc_painter_1220.py, which
// runs them in node); the DOM half at the foot arms the button, waits for the selection and writes the result back through the surface.
// The markers come from MD_ACTIONS, the line kinds from `mdLinePrefixEdit` and the alignment from `docAlign` (documents-md-actions.js).
(() => {
  // PAINTER-BEGIN
  const { kind: mdLineKind, prefixEdit: mdLinePrefixEdit, QUOTE: MD_LINE_QUOTE } = docAlign.lines;
  //: Masks a marker or a code span in the scan's working copy, so a later pattern never reads it as text.
  const HIDE = "\u0001";
  //: Outermost first, so the wrapped text reads `==**x**==` and never `**==x==**`: one order, one text for the same format.
  const ORDER = ["highlight", "ink", "run", "underline", "sup", "sub", "strike", "bold", "italic", "code"];

  //: One kind's marker pair, from the table that decides what `**` means (MD_ACTIONS); colours and runs carry their attribute.
  function pairOf(kind, attr) {
    if (kind === "ink") return [`++${attr}|`, "++"];
    if (kind === "run") return [`{{${attr}|`, "}}"];
    if (kind === "highlight") return [attr && attr !== "yellow" ? `==${attr}|` : "==", "=="];
    const a = MD_ACTIONS[kind];
    return a.wrap ? [a.wrap, a.wrap] : [a.pre, a.post];
  }

  //: The marks on one line as spans: `{kind, attr, from, to, innerFrom, innerTo}`, offsets in the line. Code first (its text is never read again),
  //: then the star runs (a run of three is bold and italic at once), then the pairs that cannot be confused with each other.
  function scan(line) {
    const spans = [];
    let work = line;
    const hide = (from, to) => {
      work = work.slice(0, from) + HIDE.repeat(to - from) + work.slice(to);
    };
    const find = (re, kind, whole, pick) => {
      for (const m of [...work.matchAll(re)]) {
        const from = m.index;
        const to = from + m[0].length;
        const [open, close, attr = ""] = pick(m);
        for (const k of Array.isArray(kind) ? kind : [kind]) spans.push({ kind: k, attr, from, to, innerFrom: from + open, innerTo: to - close });
        whole ? hide(from, to) : (hide(from, from + open), hide(to - close, to));
      }
    };
    find(/`[^`\n]+`/g, "code", true, () => [1, 1]);
    find(/\*\*\*(?=[^\s*])(.+?)(?<=[^\s*])\*\*\*/g, ["bold", "italic"], false, () => [3, 3]);
    find(/\*\*(?=[^\s*])(.+?)(?<=[^\s*])\*\*/g, "bold", false, () => [2, 2]);
    find(/(?<![*\w])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?!\*)/g, "italic", false, () => [1, 1]);
    find(/~~(?=\S)(.+?)(?<=\S)~~/g, "strike", false, () => [2, 2]);
    find(/==(?:([a-z]+)\|)?(?=\S)(.+?)(?<=\S)==/g, "highlight", false, (m) => [2 + (m[1] ? m[1].length + 1 : 0), 2, m[1] || ""]);
    find(/\+\+([a-z]+)\|(.+?)\+\+/g, "ink", false, (m) => [3 + m[1].length, 2, m[1]]);
    find(/\{\{((?:(?:size|font|ink|hl)=[a-z0-9]{1,12} ?){1,4})\|([^}\n]{1,2000}?)\}\}/g, "run", false, (m) => [3 + m[1].length, 2, m[1]]);
    find(/<u>(.*?)<\/u>/g, "underline", false, () => [3, 4]);
    find(/<sup>(.*?)<\/sup>/g, "sup", false, () => [5, 6]);
    find(/<sub>(.*?)<\/sub>/g, "sub", false, () => [5, 6]);
    return spans;
  }

  function lineAt(value, pos) {
    const from = value.lastIndexOf("\n", pos - 1) + 1;
    const at = value.indexOf("\n", pos);
    return { from, to: at === -1 ? value.length : at };
  }

  //: The alignment of the paragraph the line is in, "" when it has none.
  function alignAt(value, pos) {
    const lines = value.split("\n");
    let row = value.slice(0, pos).split("\n").length - 1;
    while (row > 0 && lines[row - 1].trim()) row -= 1;
    return /^<p align="(left|center|right|justify)">/.exec(lines[row])?.[1] || "";
  }

  //: What the text at `start` to `end` looks like: `{inline: [{kind, attr}], block: {kind, quote, align}}`. A caret counts as inside a mark
  //: when it sits between its markers; a selection when it lies inside the words or is the whole mark with its markers.
  function pick(value, start, end) {
    const { from, to } = lineAt(value, start);
    const line = value.slice(from, to);
    const a = start - from;
    const b = Math.min(end, to) - from;
    const seen = new Set();
    const inline = [];
    for (const s of scan(line)) {
      if (seen.has(s.kind)) continue;
      if ((s.innerFrom <= a && b <= s.innerTo) || (a <= s.from && s.to <= b)) {
        seen.add(s.kind);
        inline.push({ kind: s.kind, attr: s.attr });
      }
    }
    const lead = MD_LINE_QUOTE.exec(line)?.[0] || "";
    const kind = mdLineKind(line.slice(lead.length));
    return { inline, block: { kind, quote: Boolean(lead), align: kind || lead ? "" : alignAt(value, start) } };
  }

  //: The words for the notice that says what was picked up.
  function describe(fmt) {
    const names = { highlight: "highlight", ink: "text colour", run: "styled run", underline: "underline", sup: "superscript", sub: "subscript", strike: "strikethrough", bold: "bold", italic: "italic", code: "code" };
    const out = ORDER.filter((k) => fmt.inline.some((m) => m.kind === k)).map((k) => names[k]);
    const { kind, quote, align } = fmt.block;
    if (kind) out.push(/^h\d$/.test(kind) ? `heading ${kind[1]}` : { ul: "bulleted list", ol: "numbered list", task: "task list" }[kind]);
    if (quote) out.push("quote");
    if (align) out.push(`aligned ${align}`);
    return out.length ? out.join(", ") : "plain text";
  }

  //: Replaces `[from, to)` of the line with `piece`; the new target range is given back so the next step still knows where the words are.
  const splice = (line, from, to, piece) => line.slice(0, from) + piece + line.slice(to);

  //: A mark that holds the target and more is cut around it, innermost first so every piece stays balanced: `**a b c**` with `b` taken out
  //: is `**a** b **c**`. The spaces next to the cut stay outside the markers (a marker beside a space is no marker).
  function cutOut(line, s, e, span) {
    const [open, close] = [line.slice(span.from, span.innerFrom), line.slice(span.innerTo, span.to)];
    const left = line.slice(span.innerFrom, s);
    const right = line.slice(e, span.innerTo);
    const l = left.trimEnd();
    const r = right.trimStart();
    const leftPart = l ? open + l + close + left.slice(l.length) : left;
    const rightPart = r ? right.slice(0, right.length - r.length) + open + r + close : right;
    const body = line.slice(s, e);
    return { line: splice(line, span.from, span.to, leftPart + body + rightPart), s: span.from + leftPart.length };
  }

  //: The target's words with its own marks off and the marks of `marks` on; `[a, b)` is a stretch of one line.
  function paintInline(value, a, b, marks) {
    const { from: lf, to: le } = lineAt(value, a);
    let line = value.slice(lf, le);
    let s = a - lf;
    let e = b - lf;
    while (s < e && /\s/.test(line[s])) s += 1;
    while (e > s && /\s/.test(line[e - 1])) e -= 1;
    if (s >= e) return null;
    //: Marks wholly inside the words come off with their markers.
    let inner = line.slice(s, e);
    for (const m of scan(inner).sort((x, y) => y.from - x.from)) {
      inner = splice(inner, m.innerTo, m.to, "");
      inner = splice(inner, m.from, m.innerFrom, "");
    }
    line = splice(line, s, e, inner);
    e = s + inner.length;
    //: Marks that hold the words and more are cut around them.
    for (let guard = 0; guard < 20; guard += 1) {
      const holders = scan(line).filter((m) => m.innerFrom <= s && e <= m.innerTo);
      if (!holders.length) break;
      holders.sort((x, y) => x.to - x.from - (y.to - y.from));
      const cut = cutOut(line, s, e, holders[0]);
      e = cut.s + (e - s);
      ({ line, s } = cut);
    }
    const order = ORDER.map((k) => marks.find((m) => m.kind === k)).filter(Boolean);
    const open = order.map((m) => pairOf(m.kind, m.attr)[0]).join("");
    const close = order.map((m) => pairOf(m.kind, m.attr)[1]).reverse().join("");
    const body = line.slice(s, e);
    line = splice(line, s, e, open + body + close);
    return { value: value.slice(0, lf) + line + value.slice(le), from: lf + s, to: lf + s + open.length + body.length + close.length };
  }

  //: The non-blank stretches of the lines `[start, end)` touches, as `[from, to)`.
  function stretches(value, start, end) {
    const out = [];
    let at = start;
    for (;;) {
      const { to } = lineAt(value, at);
      const from = at;
      const upto = Math.min(to, end);
      if (value.slice(from, upto).trim()) out.push([from, upto]);
      if (to >= end) break;
      at = to + 1;
    }
    return out;
  }

  //: The text after painting `fmt` over `[start, end)`, with the words' new range; null when nothing changed or nothing was selected.
  //: Inline first (last line first, so the lines above keep their offsets), then each line's kind, then the paragraph's alignment.
  function apply(value, start, end, fmt) {
    if (start >= end) return null;
    let text = value;
    const steps = [];
    for (const [a, b] of stretches(value, start, end).reverse()) {
      const painted = paintInline(text, a, b, fmt.inline);
      if (!painted) continue;
      steps.push({ painted, delta: painted.value.length - text.length });
      text = painted.value;
    }
    if (!steps.length) return null;
    //: The first stretch was done last, so its start is final; the last was done first, so every other stretch's change moves its end.
    let from = steps[steps.length - 1].painted.from;
    let to = steps.slice(1).reduce((at, step) => at + step.delta, steps[0].painted.to);
    //: A line's kind: only a line that differs is touched, so a kind already there is never toggled off by a second press.
    const want = fmt.block;
    //: A heading or a list cannot be aligned, so a paragraph that was aligned loses its wrapper before it takes the kind.
    if (want.kind || want.quote) {
      const plain = docAlign.edit(text, from, to, "left");
      if (plain && plain.changed) ({ value: text, from, to } = plain);
    }
    const rows = [];
    for (let at = lineAt(text, from).from; at <= to; at = lineAt(text, at).to + 1) {
      rows.push(at);
      if (lineAt(text, at).to >= text.length) break;
    }
    const firstRow = rows[0];
    let moved = 0;
    let movedFirst = 0;
    for (const at of [...rows].reverse()) {
      const { from: lf, to: lt } = lineAt(text, at);
      const old = text.slice(lf, lt);
      //: A blank line and a line already inside an alignment wrapper have no kind to change.
      if (!old.trim() || old.startsWith("<p align")) continue;
      const lead = MD_LINE_QUOTE.exec(old)?.[0] || "";
      const kind = mdLineKind(old.slice(lead.length));
      let line = old;
      if (kind !== want.kind) line = want.kind ? mdLinePrefixEdit(line, want.kind) : mdLinePrefixEdit(line, kind);
      if (Boolean(lead) !== want.quote) line = mdLinePrefixEdit(line, "quote");
      text = text.slice(0, lf) + line + text.slice(lt);
      moved += line.length - old.length;
      if (at === firstRow) movedFirst = line.length - old.length;
    }
    from += movedFirst;
    to += moved;
    //: Alignment belongs to plain paragraphs; a heading or a list takes none, so it is asked only when the paragraph is plain.
    if (!want.kind && !want.quote) {
      const aligned = docAlign.edit(text, from, to, want.align || "left");
      if (aligned && aligned.changed) ({ value: text, from, to } = aligned);
    }
    return text === value ? null : { value: text, from, to };
  }

  //: The word at a caret, `[from, to)`, or null on a space or a mark: a click paints the word under it.
  function wordAt(value, pos) {
    const word = /[\p{L}\p{N}_]/u;
    const inside = (i) => i >= 0 && i < value.length && (word.test(value[i]) || ("'\u2019-".includes(value[i]) && word.test(value[i - 1] || "") && word.test(value[i + 1] || "")));
    let from = pos;
    let to = pos;
    while (inside(from - 1)) from -= 1;
    while (inside(to)) to += 1;
    return from === to ? null : [from, to];
  }
  // PAINTER-END

  //: The armed format, or null. One at a time, and gone after one use.
  let armed = null;

  function buttons() {
    return document.querySelectorAll('[data-md="painter"]');
  }

  function disarm() {
    armed = null;
    for (const button of buttons()) button.setAttribute("aria-pressed", "false");
    document.removeEventListener("pointerup", onPointerUp, true);
    document.removeEventListener("keyup", onKeyUp, true);
    document.removeEventListener("keydown", onKeyDown, true);
  }

  //: Paints the selection now, or the word under the caret; a caret on a space keeps the painter armed.
  function paintNow() {
    const box = docSurfaceById("doc-content");
    if (!armed || !box) return;
    let start = box.selectionStart;
    let end = box.selectionEnd;
    if (start === end) {
      const word = wordAt(box.value, start);
      if (!word) return;
      [start, end] = word;
    }
    const done = apply(box.value, start, end, armed);
    disarm();
    if (!done) {
      toast("Nothing to change there.", "info");
      return;
    }
    docUndoBreak();
    box.value = done.value;
    box.setSelectionRange(done.from, done.to);
    finishMarkdownEdit(box, "doc-content");
  }

  //: Only a press inside the editor counts: the button that armed it, and the menus, are outside it.
  function onPointerUp(event) {
    if (event.target instanceof Element && event.target.closest(".doc-source-wrap, #doc-content")) setTimeout(paintNow, 0);
  }

  //: A selection made with the keyboard (Shift and arrows) paints when Shift is let go.
  function onKeyUp(event) {
    if (event.key === "Shift" && event.target instanceof Element && event.target.closest(".doc-source-wrap, #doc-content")) {
      const box = docSurfaceById("doc-content");
      if (box && box.selectionStart !== box.selectionEnd) paintNow();
    }
  }

  function onKeyDown(event) {
    if (event.key !== "Escape") return;
    event.preventDefault();
    event.stopPropagation();
    disarm();
    toast("Format painter off.", "info");
  }

  //: The button and the palette command: pick up at the caret, or switch off when it is already armed.
  function run(action, box) {
    if (armed) {
      disarm();
      return;
    }
    armed = pick(box.value, box.selectionStart, box.selectionEnd);
    for (const button of buttons()) button.setAttribute("aria-pressed", "true");
    document.addEventListener("pointerup", onPointerUp, true);
    document.addEventListener("keyup", onKeyUp, true);
    document.addEventListener("keydown", onKeyDown, true);
    toast(`Picked up: ${describe(armed)}. Select text or click a word to paint it; Esc cancels.`, "info");
    box.focus();
  }

  docAlign.painter = { scan, pick, apply, describe, wordAt, run, armed: () => armed };
})();
