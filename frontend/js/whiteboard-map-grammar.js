(() => {
  // whiteboard-map-grammar.js: grammar on a map topic's label (VC12), joined to `wbMapLazy`.
  // Split out of whiteboard-map-more.js (LEDGER L624, the 800-line bar); loads right after it.
  // --- Grammar on labels (VC12) --------------------------------------------
  //
  //: The documents' Harper worker (`docGrammarAsk`, documents-prose.js) takes
  //: any string, so a topic's label is asked once per distinct text and the
  //: answer is kept by text (a bounded map). Only agreement lints are kept: a
  //: label is a fragment, and Harper's capital-letter and sentence rules would
  //: flag nearly every one. The ask is made after a quiet pause and never
  //: while a pointer is down, so a drag, which repaints every frame, costs no
  //: lint call; the paint itself only reads the kept answers. A flagged label
  //: wears a double line and the topic menu offers each suggestion, applied
  //: through `wbMapSetNodeStyle` as one Undo step.
  const WB_GRAMMAR_QUIET_MS = 900;
  const WB_GRAMMAR_KEPT = 400;
  const WB_GRAMMAR_PER_PASS = 24;
  const wbGrammar = { found: new Map(), queue: new Set(), timer: 0, down: false, asks: 0 };
  document.addEventListener("pointerdown", () => { wbGrammar.down = true; }, true);
  document.addEventListener("pointerup", () => { wbGrammar.down = false; }, true);
  document.addEventListener("pointercancel", () => { wbGrammar.down = false; }, true);

  function wbGrammarAvailable() {
    //: documents-prose.js is in the `library` files this bundle starts with, so no guard.
    return docGrammarEnabled();
  }

  async function wbGrammarRun() {
    wbGrammar.timer = 0;
    if (wbGrammar.down) return wbGrammarSoon();
    if (!wbGrammarAvailable()) return wbGrammar.queue.clear();
    const texts = [...wbGrammar.queue].slice(0, WB_GRAMMAR_PER_PASS);
    for (const text of texts) wbGrammar.queue.delete(text);
    if (wbGrammar.found.size > WB_GRAMMAR_KEPT) wbGrammar.found.clear();
    for (const text of texts) {
      wbGrammar.asks += 1;
      //: Harper's answer is kept at once and repainted; LanguageTool's replaces it when it joins.
      const keep = (lints) => {
        const hits = docGrammarFindings(lints, text).filter((f) => f.harperKind === "Agreement" && f.alternatives.length);
        wbGrammar.found.set(text, hits[0] || null);
      };
      const lints = await docGrammarAsk(text, (first) => { keep(first); wbGrammarRepaint(new Set([text])); }).catch(() => null);
      //: No answer (the worker is off or failed): leave the text unasked so the next check asks again.
      if (lints === null) continue;
      keep(lints);
    }
    wbGrammarRepaint(new Set(texts));
    if (wbGrammar.queue.size) wbGrammarSoon();
  }

  function wbGrammarSoon() {
    clearTimeout(wbGrammar.timer);
    wbGrammar.timer = setTimeout(wbGrammarRun, WB_GRAMMAR_QUIET_MS);
  }

  //: Wear (or drop) the mark on one drawn label from the kept answer; a text
  //: with no answer yet is queued, and nothing else is done here.
  //:
  //: **A label with no finding and no mark is not read** (L-mindmap-27). Each
  //: Harper answer repaints every drawn topic, and the label's lookup and its
  //: `isContentEditable` (a style read) cost the first pan frame of a
  //: 500-topic map 40 to 46ms. `_wbGrammarMark` says this node's label wears
  //: one; a node drawn afresh starts without it, and so does its label.
  function wbGrammarPaint(node, datum) {
    if (datum.kind !== "topic") return;
    const text = String(datum.data?.content || "").trim();
    const kept = text.length > 3 ? wbGrammar.found.get(text) : null;
    const el = kept || node._wbGrammarMark ? node.querySelector(".wb-map-text") : null;
    const hit = el && !el.isContentEditable ? wbGrammar.found.get(text) : null;
    if (hit) {
      el.dataset.grammar = hit.message;
      node._wbGrammarMark = true;
      return;
    }
    if (el?.dataset.grammar) delete el.dataset.grammar;
    node._wbGrammarMark = false;
    if (text.length > 3 && !wbGrammar.found.has(text) && wbGrammarAvailable()) {
      wbGrammar.queue.add(text);
      if (!wbGrammar.timer) wbGrammarSoon();
    }
  }

  //: `texts`: the labels just answered, so one answer repaints the topics that
  //: wear it, not all 500 (mapcpu: a 60ms zoom task at 4x). The objects are
  //: indexed once a pass; a `find` per label was 250,000 compares at 500.
  function wbGrammarRepaint(texts) {
    const byId = new Map((wbState.objects || []).map((o) => [String(o.id), o]));
    for (const el of wbInstances.queryAll(".wb-map-node")) {
      const datum = byId.get(el.dataset.id);
      if (!datum || (texts && !texts.has(String(datum.data?.content || "").trim()))) continue;
      wbGrammarPaint(el, datum);
    }
  }

  //: The menu rows for one topic: a suggestion each, "Use “has”" style.
  function wbGrammarFixes(node) {
    const text = String(node?.data?.content || "").trim();
    const hit = node?.kind === "topic" ? wbGrammar.found.get(text) : null;
    if (!hit) return [];
    return hit.alternatives.slice(0, 3).map((option) => ({
      label: option === "" ? `Remove “${hit.text}”` : `Use “${text.slice(0, hit.start) + option + text.slice(hit.end)}”`,
      title: hit.message,
      run: () => wbGrammarApply(node, hit, option),
    }));
  }

  async function wbGrammarApply(node, hit, option) {
    const live = (wbState.objects || []).find((o) => o.id === node.id) || node;
    const text = String(live.data?.content || "").trim();
    if (text.slice(hit.start, hit.end) !== hit.text) return toast("That label has changed since it was checked.", "info");
    await wbMapSetNodeStyle(live, { content: text.slice(0, hit.start) + option + text.slice(hit.end) });
    renderWhiteboardNow();
    wbAnnounce("Label corrected.");
  }
  Object.assign(wbMapLazy, { paintGrammar: wbGrammarPaint, grammarFixes: wbGrammarFixes, grammarState: wbGrammar });
})();
