// **A word in the picture and its place in the text, tied together.**
//
// The reader says where each word was printed and how sure it was of it. Both
// used to stop at the picture: finding a doubtful word in the text, or the
// place a sentence came from, was done by eye. Here the word the caret or the
// pointer is on is marked in the picture, a word pointed at in the picture is
// lit in the text, a press takes you across, and the words the reader was not
// sure of are underlined on both sides and can be stepped through.
(() => {
  //: Under this the reader's own confidence is a guess: Tesseract is right
  //: about nine words in ten above it, and about half of them below.
  const OCR_SURE = 60;

  const state = { checks: [], at: -1, hoverAt: 0 };

  //: Drawn over the text without a node of its own, so the caret, the undo
  //: history and a selection inside an editable section are never disturbed.
  const paint = (name, ranges) => {
    if (typeof Highlight === "undefined" || !CSS.highlights) return;
    if (ranges.length) {
      ensureModule("highlightTints"); // its rules restyle the whole page as they land, so not in this file's own sheet
      CSS.highlights.set(name, new Highlight(...ranges));
    } else CSS.highlights.delete(name);
  };

  const tokensOf = (text) => [...(text || "").matchAll(/\S+/g)].map((m) => ({ text: m[0], start: m.index, end: m.index + m[0].length }));

  //: Which run of characters in the section's text is each printed word: one
  //: for one until the text is corrected, then matched from both ends inwards,
  //: with the words in the changed stretch paired in order.
  const maps = new WeakMap();
  function linkOf(region) {
    const kept = maps.get(region);
    if (kept && kept.text === region.text) return kept;
    const tokens = tokensOf(region.text);
    const words = region.words || [];
    const same = (w, t) => words[w]?.text === tokens[t]?.text;
    let head = 0;
    let tail = 0;
    if (words.length !== tokens.length) {
      const most = Math.min(words.length, tokens.length);
      while (head < most && same(head, head)) head += 1;
      while (tail < most - head && same(words.length - 1 - tail, tokens.length - 1 - tail)) tail += 1;
    } else {
      head = words.length;
    }
    const middle = tokens.length - head - tail;
    const toToken = words.map((_, w) => {
      if (w < head) return w;
      if (w >= words.length - tail) return w - words.length + tokens.length;
      return middle > 0 ? head + Math.min(w - head, middle - 1) : -1;
    });
    const link = { text: region.text, tokens, toToken };
    maps.set(region, link);
    return link;
  }

  const textOf = (region) => document.querySelector(`#ocr-region-list .ocr-region[data-index="${region.index}"] .ocr-region-text`);

  //: Offsets in a section's text as a Range, across the marks Find puts in it.
  function rangeIn(el, start, end) {
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    let at = 0;
    let begun = false;
    for (let node = walk.nextNode(); node; node = walk.nextNode()) {
      const next = at + node.length;
      if (!begun && start < next) {
        range.setStart(node, start - at);
        begun = true;
      }
      if (begun && end <= next) {
        range.setEnd(node, end - at);
        return range;
      }
      at = next;
    }
    return null;
  }

  function offsetIn(el, node, offset) {
    const range = document.createRange();
    range.selectNodeContents(el);
    range.setEnd(node, offset);
    return range.toString().length;
  }

  //: **A redraw never takes the caret** from someone typing in the text: a page
  //: load asked for before the first key answers in the middle of a word, and
  //: the rest of that word went nowhere. Answers what puts it back.
  function ocrHoldCaret() {
    const el = document.activeElement;
    const row = el?.closest?.("#ocr-region-list .ocr-region");
    const chosen = window.getSelection();
    if (!row || !el.isContentEditable || !el.contains(chosen?.focusNode || null)) return () => {};
    const { index, page } = row.dataset;
    const at = offsetIn(el, chosen.focusNode, chosen.focusOffset);
    return () => {
      const now = document.querySelector(`#ocr-region-list .ocr-region[data-index="${index}"][data-page="${page}"] .ocr-region-text`);
      if (!now?.isContentEditable) return;
      now.focus({ preventScroll: true });
      const range = rangeIn(now, Math.max(0, at - 1), at);
      if (at && range) chosen.collapse(range.endContainer, range.endOffset);
      else chosen.collapse(now, 0);
    };
  }

  function wordRange(region, word) {
    const link = linkOf(region);
    const token = link.tokens[link.toToken[word]];
    const el = token && textOf(region);
    return el ? rangeIn(el, token.start, token.end) : null;
  }

  //: The region and the printed word at a caret position in the text.
  function wordAt(node, offset) {
    const el = (node?.nodeType === 3 ? node.parentElement : node)?.closest?.("#ocr-region-list .ocr-region-text");
    const index = Number(el?.closest(".ocr-region").dataset.index);
    const region = el && ocrPageRegions().find((item) => item.index === index);
    if (!region?.words?.length) return region ? { region, word: -1 } : null;
    const link = linkOf(region);
    const at = offsetIn(el, node, offset);
    const token = link.tokens.findIndex((item) => at <= item.end);
    return { region, word: link.toToken.indexOf(token) };
  }

  //: The mark in the picture: the word's own box, or the section's when the
  //: word cannot be told. `follow` brings it into view (a caret moved there,
  //: not a pointer passing over).
  function ocrMarkWord(hit, { follow = false } = {}) {
    const mark = $("ocr-word-mark");
    if (!mark) return;
    const box = hit && (hit.region.words?.[hit.word] || hit.region.box);
    const placed = Boolean(box) && ocrUi.reading.body?.source === "tesseract";
    mark.classList.toggle("hidden", !placed);
    if (!placed) return;
    mark.classList.toggle("is-whole", box === hit.region.box);
    mark.style.left = `${box.x * 100}%`;
    mark.style.top = `${box.y * 100}%`;
    mark.style.width = `${box.w * 100}%`;
    mark.style.height = `${box.h * 100}%`;
    if (follow) bringIntoView(mark);
  }

  //: Moves the picture only when the mark is outside it, and only the picture:
  //: `scrollIntoView` would scroll every ancestor too.
  function bringIntoView(mark) {
    const pane = $("ocr-page-pane");
    const box = mark.getBoundingClientRect();
    const frame = pane.getBoundingClientRect();
    const room = 24;
    const shift = (low, high, from, to) => (low < from + room || high > to - room ? (low + high) / 2 - (from + to) / 2 : 0);
    const dy = shift(box.top, box.bottom, frame.top, frame.top + pane.clientHeight);
    const dx = shift(box.left, box.right, frame.left, frame.left + pane.clientWidth);
    if (dx || dy) pane.scrollBy({ left: dx, top: dy, behavior: "auto" });
  }

  function caretMoved() {
    const list = $("ocr-region-list");
    const chosen = window.getSelection();
    if (!list?.contains(document.activeElement) || !chosen?.focusNode) return;
    const hit = wordAt(chosen.focusNode, chosen.focusOffset);
    if (hit) ocrMarkWord(hit, { follow: true });
  }

  //: The words the reader doubted and nobody has changed since.
  function ocrSyncChecks() {
    const layer = $("ocr-live-text");
    const checks = [];
    if (ocrUi.reading.body?.source === "tesseract") {
      for (const region of ocrPageRegions()) {
        const link = linkOf(region);
        (region.words || []).forEach((word, index) => {
          const unsure = word.confidence != null && word.confidence < OCR_SURE && /[\p{L}\p{N}]/u.test(word.text);
          if (unsure && link.tokens[link.toToken[index]]?.text === word.text) checks.push({ region, word: index });
        });
      }
    }
    state.checks = checks;
    const keys = new Set(checks.map((hit) => `${hit.region.index}:${hit.word}`));
    for (const span of layer?.children || []) span.classList.toggle("is-unsure", keys.has(`${span.dataset.region}:${span.dataset.word}`));
    paint("ocr-unsure", checks.map((hit) => wordRange(hit.region, hit.word)).filter(Boolean));
    if (state.at >= checks.length) state.at = -1;
    paintCheckButton();
  }

  function paintCheckButton() {
    const button = $("ocr-check");
    if (!button) return;
    const count = state.checks.length;
    button.classList.toggle("hidden", !count);
    if (!count) return;
    setLabel(button, state.at < 0 ? `ph:text-underline ${nounCount(count, "word")} to check` : `ph:text-underline ${state.at + 1} of ${count} to check`);
    button.title = "Go to the next unsure word (F8)";
  }

  //: The next doubtful word, selected in the text so typing replaces it, with
  //: its place marked in the picture.
  function ocrNextCheck(step = 1) {
    const count = state.checks.length;
    if (!count) {
      toast(ocrPageRegions().length ? "No words left to check on this page." : "Nothing has been read here yet.", "info");
      return;
    }
    state.at = state.at < 0 ? (step > 0 ? 0 : count - 1) : (state.at + step + count) % count;
    goToWord(state.checks[state.at], { select: true });
    paintCheckButton();
  }

  //: A caret in the text is a keyboard on a phone, over the very picture the
  //: word is being checked against: there the word is lit, and a tap on it types.
  const typesHere = () => !window.matchMedia("(pointer: coarse)").matches;

  function goToWord(hit, { select = false } = {}) {
    const range = wordRange(hit.region, hit.word);
    const el = textOf(hit.region);
    if (!range || !el) return;
    if (typesHere()) {
      el.focus({ preventScroll: true });
      const chosen = window.getSelection();
      chosen.removeAllRanges();
      if (!select) range.collapse(true);
      chosen.addRange(range);
    } else {
      paint("ocr-word", [range]);
    }
    ocrSelectRegion(hit.region.index, { scroll: false });
    const body = el.closest(".ocr-regions");
    const at = range.getBoundingClientRect();
    const frame = body.getBoundingClientRect();
    if (at.top < frame.top + 24 || at.bottom > frame.bottom - 24) body.scrollTop += at.top - (frame.top + frame.bottom) / 2;
    ocrMarkWord(hit, { follow: true });
  }

  const hitOf = (span) => {
    const region = span && ocrPageRegions().find((item) => item.index === Number(span.dataset.region));
    return region ? { region, word: Number(span.dataset.word) } : null;
  };

  //: Pointing at a word on either side marks the other. Text is only asked for
  //: the word under the pointer 25 times a second: the answer is a layout read.
  function wireHover() {
    $("ocr-live-text").addEventListener("pointerover", (event) => {
      const hit = hitOf(event.target.closest(".ocr-live-word"));
      const range = hit && wordRange(hit.region, hit.word);
      paint("ocr-word", range ? [range] : []);
    });
    $("ocr-live-text").addEventListener("pointerleave", () => paint("ocr-word", []));
    const list = $("ocr-region-list");
    list.addEventListener("pointermove", (event) => {
      if (event.pointerType === "touch" || event.buttons || event.timeStamp - state.hoverAt < 40) return;
      state.hoverAt = event.timeStamp;
      const at = document.caretPositionFromPoint?.(event.clientX, event.clientY);
      const range = at ? null : document.caretRangeFromPoint?.(event.clientX, event.clientY);
      const hit = wordAt(at?.offsetNode || range?.startContainer, at?.offset ?? range?.startOffset);
      if (hit) ocrMarkWord(hit);
    });
    list.addEventListener("pointerleave", () => {
      if (list.contains(document.activeElement)) caretMoved();
      else ocrMarkWord(null);
    });
  }

  function crossing(event, el) {
    const down = event.key === "ArrowDown";
    if ((!down && event.key !== "ArrowUp") || event.shiftKey || event.altKey || event.ctrlKey || event.metaKey) return null;
    const chosen = window.getSelection();
    if (!chosen.rangeCount || !chosen.isCollapsed) return null;
    const caret = chosen.getRangeAt(0).getClientRects()[0] || (el.textContent ? null : el.getBoundingClientRect());
    if (!caret) return null;
    const box = el.getBoundingClientRect();
    if (down ? caret.bottom < box.bottom - caret.height : caret.top > box.top + caret.height) return null;
    const texts = [...document.querySelectorAll('#ocr-region-list .ocr-region:not(.hidden) .ocr-region-text[contenteditable="plaintext-only"]')];
    return texts[texts.indexOf(el) + (down ? 1 : -1)] || null;
  }

  //: The sections are one text to the reader and many to the browser: the
  //: arrows walk off the last line of one into the next, and Tab stops once.
  function wireKeys() {
    const list = $("ocr-region-list");
    list.addEventListener("keydown", (event) => {
      const el = event.target.closest(".ocr-region-text");
      //: Enter on a section just reached with Tab means "let me write here": a line break before its first word is no correction.
      const chosenNow = window.getSelection();
      if (el?.textContent && event.key === "Enter" && chosenNow.isCollapsed && offsetIn(el, chosenNow.focusNode, chosenNow.focusOffset) === 0) {
        event.preventDefault();
        chosenNow.selectAllChildren(el);
        chosenNow.collapseToEnd();
        return;
      }
      const next = el && crossing(event, el);
      if (!next) return;
      event.preventDefault();
      next.focus();
      const chosen = window.getSelection();
      chosen.selectAllChildren(next);
      if (event.key === "ArrowDown") chosen.collapseToStart();
      else chosen.collapseToEnd();
    });
    list.addEventListener("focusin", (event) => {
      if (!event.target.matches(".ocr-region-text")) return;
      ocrRoveSync(list, '.ocr-region-text[contenteditable="plaintext-only"]');
      ocrSelectRegion(Number(event.target.closest(".ocr-region").dataset.index), { scroll: false });
    });
  }

  const HOSTS = '.ocr-region-text[contenteditable="plaintext-only"]';

  //: **A selection may run over several sections** (the owner, 2026-12-23: "impossible to highlight multiple lines").
  //: A browser never lets one leave the field it began in, and every section is a field. So while a selection runs
  //: past its own section they are all plain text, and they are fields again once it is let go of.
  let across = false;

  function openSections() {
    if (across) return;
    across = true;
    for (const el of $("ocr-region-list").querySelectorAll(HOSTS)) {
      el.contentEditable = "false";
      el.dataset.across = "1";
    }
  }

  function closeSections() {
    if (!across) return;
    across = false;
    for (const el of $("ocr-region-list").querySelectorAll("[data-across]")) {
      el.contentEditable = "plaintext-only";
      delete el.dataset.across;
    }
  }

  function selectAllSections() {
    openSections();
    const texts = [...$("ocr-region-list").querySelectorAll(".ocr-region:not(.hidden) .ocr-region-text")];
    const last = texts.at(-1);
    window.getSelection().setBaseAndExtent(texts[0], 0, last, last.childNodes.length);
  }

  //: Whether Shift with this arrow would take the selection's moving end out of its section.
  function leaving(event, el) {
    const chosen = window.getSelection();
    if (!event.shiftKey || !["ArrowDown", "ArrowUp"].includes(event.key) || !chosen.rangeCount) return false;
    const end = document.createRange();
    end.setStart(chosen.focusNode, chosen.focusOffset);
    const caret = end.getClientRects()[0];
    const box = el.getBoundingClientRect();
    if (!caret) return false;
    return event.key === "ArrowDown" ? caret.bottom >= box.bottom - caret.height : caret.top <= box.top + caret.height;
  }

  function wireAcross() {
    const list = $("ocr-region-list");
    let from = null;
    //: A press is a new selection or a caret, so it finds fields; Shift carries the old one on, wherever it is pressed.
    list.addEventListener("pointerdown", (event) => {
      if (event.pointerType === "touch" || event.button) return;
      const el = event.target.closest(".ocr-region-text");
      if (event.shiftKey && el && !el.contains(window.getSelection().anchorNode)) openSections();
      else if (!event.shiftKey) closeSections();
      from = el;
    });
    document.addEventListener("pointermove", (event) => {
      if (!from || across) return;
      if (!(event.buttons & 1)) from = null;
      else if (!from.contains(event.target) && list.contains(event.target)) openSections();
    });
    document.addEventListener("selectionchange", () => {
      const chosen = window.getSelection();
      if (across && (chosen.isCollapsed || !list.contains(chosen.anchorNode))) closeSections();
    });
    list.addEventListener("keydown", (event) => {
      const el = event.target.closest(".ocr-region-text");
      if (!el) return;
      const all = (event.ctrlKey || event.metaKey) && !event.shiftKey && !event.altKey && event.key.toLowerCase() === "a";
      //: The first press takes the section, as in any field, and the next the whole text.
      if (all && (across || !el.textContent || window.getSelection().toString().trim() === el.textContent.trim())) {
        event.preventDefault();
        selectAllSections();
      } else if (across && !event.shiftKey && event.key.startsWith("Arrow")) {
        //: An arrow lets the selection go at the end it points to; the window's own arrows would turn the page.
        event.preventDefault();
        event.stopPropagation();
        const chosen = window.getSelection();
        if (["ArrowLeft", "ArrowUp"].includes(event.key)) chosen.collapseToStart();
        else chosen.collapseToEnd();
        const at = [chosen.focusNode, chosen.focusOffset];
        closeSections();
        (at[0].nodeType === 3 ? at[0].parentElement : at[0]).closest(".ocr-region-text")?.focus({ preventScroll: true });
        chosen.collapse(...at);
      } else if (event.shiftKey && (across ? event.key.startsWith("Arrow") : leaving(event, el))) {
        event.preventDefault();
        event.stopPropagation();
        openSections();
        const back = ["ArrowLeft", "ArrowUp"].includes(event.key);
        window.getSelection().modify("extend", back ? "backward" : "forward", /Left|Right/.test(event.key) ? (event.ctrlKey || event.altKey ? "word" : "character") : "line");
      }
    });
  }

  function ocrWireLink() {
    wireHover();
    wireKeys();
    wireAcross();
    document.addEventListener("selectionchange", () => {
      if (!$("ocr-workspace").classList.contains("hidden")) caretMoved();
    });
    $("ocr-live-text").addEventListener("click", (event) => {
      const hit = hitOf(event.target.closest(".ocr-live-word"));
      if (hit && window.getSelection()?.isCollapsed) goToWord(hit);
    });
    $("ocr-check").addEventListener("click", () => ocrNextCheck(1));
  }

  Object.assign(window, { OCR_SURE, ocrHoldCaret, ocrMarkWord, ocrNextCheck, ocrSyncChecks, ocrWireLink });
})();
