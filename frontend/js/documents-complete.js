// documents-complete.js: word completion in the documents editor (the ghost word and its menu).
// Moved out of documents-prose-check.js whole (L624 size cap) and wrapped: only what other files call goes on `window`; nothing here runs at load.
(() => {
  const DOC_COMPLETE_MIN = 3; //: Below three characters almost anything matches.
  const DOC_COMPLETE_MAX = 6;
  let docCompleteMatches = [];
  let docCompleteIndex = 0;
  let docCompleteBox = null;
  function docCompleteEnabled() {
    return $("doc-complete")?.checked !== false;
  }
  //: Rebuilt when the document changes rather than on every keystroke: a
  //: 50,000-word document is a real thing to have here, and splitting it on each
  //: character typed is the shape that makes an editor feel heavy.
  //: In parts, each a few milliseconds at most: whole, a long document's split and 400 notes were one task of 102 ms.
  function* docVocabularyParts() {
    const counts = new Map();
    const add = (text, weight) => {
      for (const word of text.match(/[A-Za-z][A-Za-z'-]{2,}/g) || []) if (word.length > DOC_COMPLETE_MIN) counts.set(word, (counts.get(word) || 0) + weight);
    };
    const text = docText();
    //: Weighted above the notebook's words: while writing *this* document, the
    //: word you used two paragraphs ago is far likelier than one from a note
    //: last March.
    for (let from = 0, to; from < text.length; from = to) {
      to = from + 8000;
      while (to < text.length && /[A-Za-z'-]/.test(text[to])) to += 1; // never inside a word
      add(text.slice(from, to), 3);
      yield;
    }
    const entries = typeof allEntries !== "undefined" ? allEntries : [];
    //: Never a private note's words: a completion is shown in, and saved to, a document that is not.
    const read = entries.filter((e) => !e.is_private).slice(0, 400);
    for (let n = 0; n < read.length; n += 1) {
      add(String(read[n].content || "").slice(0, 400), 1);
      if (n % 40 === 39) yield;
    }
    const words = (docCompleteWords = [...counts.entries()].sort((a, b) => b[1] - a[1]));
    yield;
    docCompleteIndexOf(words);
  }
  function docBuildVocabulary() {
    docBuildVocabulary.parts = null; // a key typed before the idle's own is done has it now
    for (const _ of docVocabularyParts());
  }
  //: The same in the page's idle time, as many parts a turn as the turn has room for. The next pause starts it over.
  docBuildVocabulary.idle = () => {
    const parts = (docBuildVocabulary.parts = docVocabularyParts());
    const turn = (deadline) => {
      if (docBuildVocabulary.parts !== parts) return;
      do if (parts.next().done) return; while (deadline.timeRemaining() > 4);
      requestIdleCallback(turn);
    };
    requestIdleCallback(turn);
  };
  //: The half-typed word immediately before the caret, or null. Deliberately not
  //: offered mid-word: a caret inside "compl|etion" is someone fixing a letter,
  //: and a popup there is in the way.
  //:
  //: **Read from the caret's line, not from the start of the document.** This
  //: ran on every keystroke and asked the surface for its whole text to slice
  //: two short strings out of it, which on a 20k-word document is 130,000
  //: characters materialised per character typed: measured, it was the single
  //: biggest thing left between the engine and PLAN P4's 30 ms gate. A word
  //: fragment cannot span a line break, so the line is all this ever needed.
  function docWordFragment(box) {
    const at = box.selection().from;
    const line = box.lineAt(at);
    const column = at - line.from;
    const upto = line.text.slice(0, column);
    const after = line.text.slice(column, column + 1);
    if (after && /[A-Za-z]/.test(after)) return null;
    //: Only the line's last 80 characters are searched: an end-anchored pattern walks the
    //: whole line, and one 90,000-character paragraph made that a long task per key
    //: (L-documents-131). A word longer than the tail is not offered completions.
    const skip = Math.max(0, upto.length - 80);
    const match = /[A-Za-z][A-Za-z'-]*$/.exec(upto.slice(skip));
    if (!match || match[0].length < DOC_COMPLETE_MIN || (skip && match.index === 0)) return null;
    //: Never inside a wiki link, that autocomplete owns those keystrokes, and
    //: two popups over one caret is worse than either alone. The last `[[` with no `]` after it.
    const open = upto.lastIndexOf("[[");
    if (open >= 0 && !upto.includes("]", open)) return null;
    return { start: line.from + skip + match.index, fragment: match[0] };
  }
  //: The field keeps focus while the arrows light a row, so the lit row is announced through the
  //: field's `aria-activedescendant` (review 6008801452). Written only on a change: this runs on keys.
  function docCompleteAria(host, id) {
    const was = docCompleteAria.host;
    if (was && was !== host && was.hasAttribute("aria-activedescendant")) {
      was.removeAttribute("aria-activedescendant");
      was.setAttribute("aria-expanded", "false");
    }
    docCompleteAria.host = host || null;
    if (!host) return;
    if (!id) {
      if (host.hasAttribute("aria-activedescendant")) {
        host.removeAttribute("aria-activedescendant");
        host.setAttribute("aria-expanded", "false");
      }
      return;
    }
    if (host.getAttribute("aria-activedescendant") === id) return;
    host.setAttribute("aria-activedescendant", id);
    if (host.getAttribute("aria-controls") !== "doc-complete-list") host.setAttribute("aria-controls", "doc-complete-list");
    host.setAttribute("aria-expanded", "true");
  }
  //: **Home again on a pause, not on each key** (L342, L-documents-26): the list goes back into the
  //: card when it closes, and every move in or out of `.doc-main` restyled the card's whole subtree
  //: (about 365 elements through the `.doc-layout:has()` rules, 11 to 42 ms at 4x CPU, on one key in
  //: four while a word gained and lost its rows). Hidden at once, moved back a second after the last
  //: close, unless it opened again.
  function hideDocComplete() {
    const list = $("doc-complete-list");
    //: Written only on a change (L342): a key with no rows calls this, and `classList` writes the
    //: attribute even when the class is already there.
    if (list && !list.classList.contains("hidden")) list.classList.add("hidden");
    docCompleteAria(docCompleteAria.host, "");
    clearTimeout(hideDocComplete.home);
    hideDocComplete.home = setTimeout(() => {
      if (list?.classList.contains("hidden")) docReturnFromViewport(list);
    }, 1000);
    docCompleteMatches = [];
    docCompleteBox = null;
    if (typeof docProseGhostSet === "function") docProseGhostSet(null, "");
  }
  //: **The autofill rows for the caret, if it is at a trigger** (the owner,
  //: 2026-09-24: "if I type lorem and press enter ... it will autofill the lorem
  //: ipsum filler text"). The token and the rows are documents-prose.js's pure
  //: `PROSE-FILL` region; this is the part that knows the editor: the caret's
  //: line, the name in Settings, the renderer's heading ids. Prose only: a code
  //: file has its own list (`docCodeTools`), and two lists at one caret is the
  //: thing this file keeps refusing.
  function docFillAt(box) {
    if (typeof docFillToken !== "function" || !docProseFillOn()) return null;
    const range = box.selection();
    if (range.from !== range.to) return null;
    const line = box.lineAt(range.from);
    const column = range.from - line.from;
    const tok = docFillToken(line.text.slice(0, column), line.text.slice(column));
    if (!tok) return null;
    //: The "/" menu and the `[[` menu own their keystrokes while open.
    if (typeof editorMenuState === "object" && editorMenuState?.open) return null;
    const options = docFillOptions(tok, {
      now: new Date(),
      locale: undefined,
      name: (typeof prefsCache === "object" && prefsCache?.display_name) || "",
      doc: tok.kind === "toc" ? docText() : "",
      slug: mdHeadingId,
    });
    if (!options.length) return null;
    return { start: line.from + tok.start, options };
  }
  //: **The first `max` words that extend the fragment, in the vocabulary's order** (L342): the
  //: old filter lowercased every word twice and kept scanning past the six it shows, 3.2 to 4.2 ms
  //: a key of self time at 4x CPU in a 20,000 word document (typegate.js PROFILE=1). Each entry
  //: keeps its lowercase form once, beside the word and its count, and the list keeps an index by
  //: the first three letters (DOC_COMPLETE_MIN), so a key reads one bucket instead of every word.
  function docCompleteIndexOf(words) {
    if (words.byPrefix) return words.byPrefix;
    words.byPrefix = new Map();
    for (const entry of words) {
      const head = (entry[2] ?? (entry[2] = entry[0].toLowerCase())).slice(0, DOC_COMPLETE_MIN);
      if (!words.byPrefix.has(head)) words.byPrefix.set(head, []);
      words.byPrefix.get(head).push(entry);
    }
    return words.byPrefix;
  }
  //: **Self-tuning (L-documents-314).** Each notebook learns its own writer, on the device: a small
  //: weight per word, added to the word's log count when the rows are ranked. A suggestion taken
  //: raises its word, one typed past (the top row, left behind) lowers it, one taken and put back
  //: lowers it further. Every update decays all weights a little, drops the ones near zero, clamps
  //: the rest and keeps at most TUNE_CAP, so the store stays small and old habits fade. Stored as
  //: the `word_tune` preference (the data dir); Settings, Writing resets it; Adapt to me lists and edits it. With no weights the
  //: order is the vocabulary's own, as before.
  const TUNE = { take: 0.8, skip: -0.3, undo: -1.2, decay: 0.985, max: 4, floor: 0.04, cap: 300 };
  function docTuneUpdate(weights, kind, word) {
    const out = {};
    for (const [key, value] of Object.entries(weights || {})) {
      const faded = value * TUNE.decay;
      if (Math.abs(faded) >= TUNE.floor) out[key] = Math.round(faded * 1000) / 1000;
    }
    const key = String(word || "").toLowerCase();
    if (key && TUNE[kind]) {
      const next = Math.max(-TUNE.max, Math.min(TUNE.max, (out[key] || 0) + TUNE[kind]));
      out[key] = Math.round(next * 1000) / 1000;
    }
    const keys = Object.keys(out);
    if (keys.length > TUNE.cap) {
      keys.sort((a, b) => Math.abs(out[b]) - Math.abs(out[a]));
      for (const gone of keys.slice(TUNE.cap)) delete out[gone];
    }
    return out;
  }
  function docCompleteMatchWords(words, fragment, max, weights) {
    const needle = fragment.toLowerCase();
    const pool = needle.length >= DOC_COMPLETE_MIN ? docCompleteIndexOf(words).get(needle.slice(0, DOC_COMPLETE_MIN)) || [] : words;
    const tuned = weights && Object.keys(weights).length ? weights : null;
    const out = [];
    const seen = new Set();
    //: Untuned: the first `max` in the vocabulary's order. Tuned: the first 40 in that order, plus any
    //: word the writer has raised that fits, ranked by log count plus weight.
    const room = tuned ? 40 : max;
    for (const entry of pool) {
      const low = entry[2] ?? (entry[2] = entry[0].toLowerCase());
      if (low === needle || !low.startsWith(needle)) continue;
      out.push(entry);
      seen.add(low);
      if (out.length >= room) break;
    }
    if (!tuned) return out.map((entry) => ({ word: entry[0], typed: fragment.length }));
    for (const entry of pool) {
      if (seen.has(entry[2] ?? (entry[2] = entry[0].toLowerCase()))) continue;
      const low = entry[2];
      if ((tuned[low] || 0) > 0 && low !== needle && low.startsWith(needle)) out.push(entry);
    }
    const score = (entry) => Math.log(1 + entry[1]) + (tuned[entry[2]] || 0);
    return out
      .map((entry, index) => ({ entry, index, value: score(entry) }))
      .sort((a, b) => b.value - a.value || a.index - b.index)
      .slice(0, max)
      .map(({ entry }) => ({ word: entry[0], typed: fragment.length }));
  }
  //: What the writer did with the rows, turned into weights. `pending` is the top row last shown for
  //: the word being typed; the word ending without it being the word typed (or taken) is a skip. A
  //: take is `settled` by its own input event, and the next change decides whether it was undone:
  //: the word cut back to a prefix of itself (Backspace or Ctrl+Z).
  const docTuneState = { pending: null, take: null, timer: null };
  function docTuneLearn(kind, word) {
    //: null is Adapt to me switched off (`GET /preferences`).
    if (typeof prefsCache !== "object" || !prefsCache || prefsCache.word_tune === null) return;
    prefsCache.word_tune = docTuneUpdate(prefsCache.word_tune, kind, word);
    clearTimeout(docTuneState.timer);
    docTuneState.timer = setTimeout(docTuneSave, 4000);
  }
  function docTuneSave() {
    if (typeof apiJson !== "function" || typeof prefsCache !== "object" || !prefsCache) return;
    //: Nothing held (Adapt to me went off, then on, while this save waited): saving {} would wipe the weights on disk.
    if (!prefsCache.word_tune) return;
    //: `noHistory`: what the menu learned is no setting anyone changed, so no "Word tune: 3 items to 4 items" toast over the writing.
    apiJson("/preferences", { method: "PUT", noHistory: true, body: JSON.stringify({ word_tune: prefsCache.word_tune }) })
      //: Not a person's action: a failed save keeps the weights in memory and the next learned word saves them again.
      .catch(() => { clearTimeout(docTuneState.timer); docTuneState.timer = setTimeout(docTuneSave, 60000); });
  }
  function docTuneSeen(box, rows) {
    const at = docCompleteEnabled() ? docWordFragment(box) : null;
    const state = docTuneState;
    if (state.take) {
      const take = state.take;
      if (!take.settled) take.settled = true;
      else {
        if (at && at.start === take.start && at.fragment.length < take.word.length && take.word.toLowerCase().startsWith(at.fragment.toLowerCase())) {
          docTuneLearn("undo", take.word);
        }
        state.take = null;
      }
    }
    if (state.pending && (!at || at.start !== state.pending.start)) {
      if (state.pending.frag.toLowerCase() !== state.pending.top.toLowerCase()) docTuneLearn("skip", state.pending.top);
      state.pending = null;
    }
    if (!at) return;
    const top = rows.find((row) => !row.fill);
    if (top) state.pending = { start: at.start, top: top.word, frag: at.fragment };
    else if (state.pending) state.pending.frag = at.fragment;
  }
  //: A row chosen: its word is taken, and a lower row chosen over the top one skips the top.
  function docTuneTaken(match, rows, start) {
    const top = rows.find((row) => !row.fill);
    if (top && top.word !== match.word) docTuneLearn("skip", top.word);
    docTuneLearn("take", match.word);
    docTuneState.pending = null;
    docTuneState.take = { start, word: match.word, settled: false };
  }
  //: The rows for the caret. The expansions first, and whatever the word switch says: they answer
  //: a trigger the writer typed on purpose, where word suggestions are a guess. A row is
  //: `{word, typed}` (the rest of a word) or `{fill, start}` (an expansion that replaces from
  //: `start` to the caret).
  function docCompleteRowsAt(box, fill) {
    //: Prose only: in a code file the language's own list answers, and Tab took a word from a note instead.
    const type = docFileType();
    const prose = type.previewable || type.ext === "txt" || type.ext === "csv";
    const at = prose && docCompleteEnabled() ? docWordFragment(box) : null;
    let words = [];
    if (at) {
      if (!docCompleteWords) docBuildVocabulary();
      words = docCompleteMatchWords(docCompleteWords, at.fragment, DOC_COMPLETE_MAX, typeof prefsCache === "object" ? prefsCache?.word_tune : null);
    }
    return [...(fill ? fill.options.map((option) => ({ fill: option, start: fill.start })) : []), ...words];
  }
  //: **The ghost for a state, inside the key's own update** (L342): the ghost plugin asks this when
  //: the text changed, so the ghost is drawn in the keystroke's transaction. Set afterwards by
  //: `renderDocComplete`, it took a second transaction a key (about 3 ms at 4x CPU, most of it the
  //: engine putting the DOM selection back round the new widget); that path stays for what this
  //: cannot see (a row chosen with the arrows, the "/" menu opening on this key).
  function docCompleteGhostAt(state) {
    if (typeof editorMenuState === "object" && editorMenuState?.open) return null;
    const box = { kind: "codemirror", selection: () => state.selection.main, lineAt: (at) => state.doc.lineAt(at) };
    const rows = docCompleteRowsAt(box, docFillAt(box));
    if (!rows.length) return null;
    const chosen = rows[Math.min(docCompleteIndex, rows.length - 1)];
    const text = chosen.fill ? docFillGhost(chosen.fill) : chosen.word.slice(chosen.typed);
    return text ? { pos: state.selection.main.from, text } : null;
  }
  function renderDocComplete(box) {
    const list = $("doc-complete-list");
    if (!list) return hideDocComplete();
    //: **One popup at the caret.** While the "/" menu is open, what is typed
    //: after the slash is its query, not a word to complete: measured, "/warn"
    //: drew the word list's "warning" over the top of the block menu's first
    //: group (INBOX 421 b's screenshot pass).
    if (typeof editorMenuState === "object" && editorMenuState?.open) return hideDocComplete();
    docCompleteMatches = docCompleteRowsAt(box, docFillAt(box));
    docTuneSeen(box, docCompleteMatches);
    if (!docCompleteMatches.length) return hideDocComplete();

    docCompleteBox = box;
    //: **The list belongs to the caret it was drawn at** (L-documents-10902): a click, an arrow, Home or a
    //: move between table cells left it, and its ghost, over the place just left. Read by `selectionchange`.
    renderDocComplete.at = box.selection?.().from;
    docCompleteIndex = Math.min(docCompleteIndex, docCompleteMatches.length - 1);
    //: **The rows are rebuilt only when they say something else** (L342): a key that keeps the same
    //: words (most keys in a word already typed past its rows' prefix, and every arrow) moves only the
    //: lit row, where it rebuilt six rows and their listeners a key (0.4 ms at 4x CPU). The rows'
    //: listeners read the current match by index, so a kept row takes what is offered now.
    const rowsKey = docCompleteMatches.map((m) => (m.fill
      ? ["f", m.fill.glyph || "", m.fill.label, m.fill.detail || ""]
      : ["w", m.word, m.typed]).join("\u0000")).join("\u0001");
    if (list.dataset.rows === rowsKey && list.children.length === docCompleteMatches.length) {
      [...list.children].forEach((li, index) => {
        const on = index === docCompleteIndex;
        if (li.classList.contains("active") === on) return;
        li.setAttribute("aria-selected", String(on));
        li.classList.toggle("active", on);
      });
    } else {
      list.dataset.rows = rowsKey;
      list.replaceChildren();
      docCompleteMatches.forEach((match, index) => {
        const li = document.createElement("li");
        li.id = `doc-complete-opt-${index}`;
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", String(index === docCompleteIndex));
        li.classList.toggle("active", index === docCompleteIndex);
        if (match.fill) {
          //: The trigger in full strength, what it writes quieter: the same two
          //: inks a word row uses for typed and suggested. A shortcode leads with
          //: its glyph, which is the picker.
          li.classList.add("doc-complete-fill");
          if (match.fill.glyph) {
            const glyph = document.createElement("span");
            glyph.className = "doc-complete-glyph";
            glyph.textContent = match.fill.glyph;
            li.appendChild(glyph);
          }
          const head = document.createElement("b");
          head.textContent = match.fill.label;
          li.appendChild(head);
          if (match.fill.detail) {
            const detail = document.createElement("span");
            detail.className = "doc-complete-detail";
            detail.textContent = match.fill.detail;
            li.appendChild(detail);
          }
        } else {
          const head = document.createElement("b");
          head.textContent = match.word.slice(0, match.typed);
          const rest = document.createElement("span");
          rest.textContent = match.word.slice(match.typed);
          li.append(head, rest);
        }
        li.addEventListener("mousedown", (event) => {
          //: mousedown, not click: the textarea must not lose focus first, or the
          //: selection this writes into is gone by the time it runs.
          event.preventDefault();
          applyDocComplete(docCompleteBox || box, docCompleteMatches[index]);
        });
        list.appendChild(li);
      });
    }
    //: The ghost after the caret, on the engine only: the chosen row's rest, as
    //: the code side draws it (`.cm-ghostText`).
    if (box.kind === "codemirror" && typeof docProseGhostSet === "function") {
      const chosen = docCompleteMatches[docCompleteIndex];
      const caret = box.selection().from;
      const ghost = chosen.fill ? docFillGhost(chosen.fill) : chosen.word.slice(chosen.typed);
      docProseGhostSet(caret, ghost);
    }
    //: **Placed in the engine's measure, not inside the key** (L342): the caret point and the list's
    //: size are layout reads, and read here, inside the engine's update, they forced the page's style
    //: and layout (3.8 ms a key for the size and 1.3 for the caret at 4x CPU in a 20,000 word
    //: document, typegate.js PROFILE=1) before the frame laid it out again. The engine's own measure
    //: pass reads the layout that frame makes anyway, before the paint, so the list is never seen
    //: where it was; the fallback textarea has no such pass and places at once.
    const view = box.kind === "codemirror" && typeof docCmView !== "undefined" ? docCmView : null;
    docCompleteAria(view ? view.contentDOM : box.el, `doc-complete-opt-${docCompleteIndex}`);
    if (view) {
      view.requestMeasure({
        key: "doc-complete-place",
        read: () => (docCompleteBox && !list.classList.contains("hidden") ? docCompletePlace(docCompleteBox, list) : null),
        write: (at) => at && docPlaceFixed(list, at.left, at.top),
      });
    }
    //: Out of the card first, for the reason `docLiftToViewport` gives: this list is placed in
    //: viewport coordinates too, so a blurred ancestor moves it exactly as it moved the word menu.
    clearTimeout(hideDocComplete.home);
    docLiftToViewport(list);
    if (list.classList.contains("hidden")) list.classList.remove("hidden");
    if (!view) {
      const at = docCompletePlace(box, list);
      docPlaceFixed(list, at.left, at.top);
    }
  }
  //: Where the list goes: kept on screen, because a popup at the caret near the right edge or the
  //: bottom of the window would otherwise open off it, which is the app-wide rule for every menu.
  function docCompletePlace(box, list) {
    const point = docCaretPoint(box);
    const width = list.offsetWidth;
    const height = list.offsetHeight;
    const left = Math.min(point.left, window.innerWidth - width - 8);
    const below = point.bottom + 4;
    const flipped = below + height > window.innerHeight - 8 ? point.top - height - 4 : below;
    //: Clamped at both ends, not just at the top. A caret low in a short window
    //: flips the list above itself, and a list taller than the space above lands
    //: at a negative top, is pulled back to 8, and then draws its last rows off
    //: the bottom of the screen: the bug `placeDocSuggest` already records
    //: fixing on the word menu, in the one other popup that never got it.
    const top = Math.min(
      Math.max(8, flipped),
      Math.max(8, window.innerHeight - 8 - height)
    );
    return { left: Math.max(8, left), top };
  }
  function applyDocComplete(box, match) {
    if (!match) return hideDocComplete();
    //: A range edit rather than a whole-value rewrite: on the engine that keeps
    //: the completion as one undo step over the fragment it replaced, and it
    //: costs the length of the word rather than the length of the document.
    const caret = box.selection().from;
    if (match.fill) {
      //: Read again at the moment of taking it, the rule `docProseFix` keeps: the
      //: row was drawn a keystroke ago, and a trigger that is no longer before
      //: the caret is not one to replace.
      const now = docFillAt(box);
      if (!now || now.start !== match.start) return hideDocComplete();
      const text = match.fill.text;
      box.replaceRange(match.start, caret, text);
      if (match.fill.select) {
        box.setSelection(match.start + match.fill.select[0], match.start + match.fill.select[1]);
      } else {
        box.setSelection(match.start + text.length);
      }
    } else {
      const at = docWordFragment(box);
      if (!at) return hideDocComplete();
      docTuneTaken(match, docCompleteMatches, at.start);
      box.replaceRange(at.start, caret, match.word);
      box.setSelection(at.start + match.word.length);
    }
    hideDocComplete();
    box.focus();
    box.dispatchEvent(new Event("input", { bubbles: true }));
  }
  hideDocComplete.moved = () => {
    if (docCompleteBox && docCompleteBox.selection().from !== renderDocComplete.at) hideDocComplete();
  };
  //: Returns true when it handled the key, so the caller knows not to let the
  //: editor's own bindings see it, the same contract the editor menu's keys use.
  function docCompleteKeydown(event, box) {
    const list = $("doc-complete-list");
    if (!list || list.classList.contains("hidden")) return false;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      docCompleteIndex =
        (docCompleteIndex + step + docCompleteMatches.length) % docCompleteMatches.length;
      renderDocComplete(box);
      return true;
    }
    //: **Tab for a word, and Enter only for an expansion.** Enter in a document
    //: is a new line, and stealing it for a guessed word is how an autocomplete
    //: becomes the thing you fight. An expansion is different: it answers a
    //: trigger typed on purpose (`lorem`, `today` on its own line, `:smile`),
    //: and "type lorem and press enter" is the ask it exists for. Escape, then
    //: Enter, is still a plain new line.
    const chosen = docCompleteMatches[docCompleteIndex];
    //: In a table cell Tab moves cells and never takes a word (dogfood item 8).
    if (event.key === "Tab" && docTableContext(box)) {
      hideDocComplete();
      return false;
    }
    if (event.key === "Tab" || (event.key === "Enter" && chosen?.fill && !event.shiftKey && !event.ctrlKey && !event.metaKey && !event.altKey)) {
      event.preventDefault();
      applyDocComplete(box, chosen);
      return true;
    }
    if (event.key === "Escape") {
      event.preventDefault();
      hideDocComplete();
      return true;
    }
    return false;
  }
  Object.assign(window, { docBuildVocabulary, hideDocComplete, docCompleteKeydown, docCompleteGhostAt, renderDocComplete });
})();
