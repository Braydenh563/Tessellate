// Ask answers, part 3: grounding, the evidence strip and verification panels. Shares the AnswerKit object with answer-kit.js.
(() => {
  let evidenceViewCount = 0;

  const Kit = window.AnswerKit;


  function renderAnswerGrounding(
    target, sentences, rawResults, answerEl = null, question = "", orderedSources = null,
    support = null, pictureAlts = null, showPictures = true
  ) {
    if (!target) return;
    if (support?.digest) {
      //: A digest (CHAT_PLAN decision 70, INBOX 812): one mark a line, the
      //: records numbered to match, and no chips or count under the answer,
      //: because the column on the right already is the sources.
      Kit.addInlineCitations(answerEl, sentences, rawResults, orderedSources);
      Kit.numberMatchingRecords(target, Kit.citationNumbers(sentences, orderedSources));
      target.replaceChildren();
      target.classList.add("hidden");
      ensureModule("askCompose").then(() => {
        digestShape(answerEl, support.shape, support.figure);
        digestMore(answerEl, support.more);
        digestOffer(answerEl, support.offer);
        digestMore.threads(support.threads);
      }).catch(() => {});
      return;
    }
    Kit.renderAnswerSupport(answerEl, support);
    //: A model's answer sends the threads of the notes it cited too (L-chat-277, decision 75); the chips filter the
    //: same Matching records column, and the row clears when the next question is asked.
    if (support?.threads?.length) ensureModule("askCompose").then(() => digestMore.threads?.(support.threads)).catch(() => {});
    // The markers go in the answer itself; the chip row below is their key.
    // Both are built from the same `sentences` and the same numbering
    // (`citationNumbers`), so they cannot disagree about which note is number 2,
    // and passing the panel's order in makes the third thing on screen agree too.
    Kit.addInlineCitations(answerEl, sentences, rawResults, orderedSources);
    target.replaceChildren();
    if (!sentences?.length) return noneBacked(target, rawResults, answerEl, support);
    //: Notes only: a document or recording in `rawResults` has its own table's id, and note 1 is not document 1.
    const byId = new Map((rawResults || []).filter((entry) => !Kit.isItemRow(entry)).map((entry) => [entry.id, entry]));
    const byNote = new Map(); // citeKey -> { noteId, kind, said: sentences[] }
    const labelFor = new Map(); // citeKey -> backend label, for touched notes
    for (const g of sentences) {
      const key = Kit.citeKey(g.kind, g.note_id);
      if (!byNote.has(key)) byNote.set(key, { noteId: g.note_id, kind: g.kind, source: g.kind_source, title: g.title, line: g.line, said: [] });
      byNote.get(key).said.push(g.sentence);
      if (g.label && !labelFor.has(key)) labelFor.set(key, g.label);
    }
    ensureModule("replyKit");
    const fold = target.appendChild(document.createElement("details"));
    fold.className = "agent-step grounding-fold";
    fold.open = prefs.get("grounding-fold") !== "0";
    fold.ontoggle = () => prefs.set("grounding-fold", +fold.open);
    const summary = fold.appendChild(document.createElement("summary"));
    summary.className = "fold-summary answer-grounding-label";
    summary.textContent = "Grounded in";
    const body = fold.appendChild(document.createElement("div"));
    body.className = "grounding-body";
    const numberFor = Kit.citationNumbers(sentences, orderedSources);
    //: The records column numbered from the same map (INBOX 299): a fourth
    //: loop deriving "the same" order is how the first three came to disagree.
    Kit.numberMatchingRecords(target, numberFor);
    //: In the order the digits run: a key reading 2, 1, 3 has to be searched.
    const chips = [...byNote.entries()].sort(
      (a, b) => (numberFor.get(a[0]) || 0) - (numberFor.get(b[0]) || 0)
    );
    for (const [key, { noteId, kind, source, title, line, said: forSentences }] of chips) {
      const entry = Kit.isItemRow({ kind }) ? undefined : byId.get(noteId);
      const n = numberFor.get(key) || 0;
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "chip result-reason-chip result-reason-connected answer-grounding-chip";
      chip.dataset.cite = key;
      setNoteLabel(chip, `ph:file-text ${n}`, noteNamePlain(entry?.content) || labelFor.get(key) || "", 40);
      // A tooltip prints characters: `plainText` (chat-attach.js, run at render).
      chip.title = plainText(forSentences.join(" "));
      chip.addEventListener("click", () => {
        //: A document, recording or other item opens itself, never the note that shares its id (L-chat-666).
        if (Kit.isItemRow({ kind })) return void Kit.openRecordItem({ kind, id: noteId, kind_source: source, title, line });
        if (question) {
          apiJson("/learned/corrections", {
            method: "POST",
            silent: true,
            body: JSON.stringify({
              kind: "open_after_ask",
              subject: { question, entry_id: noteId },
            }),
          }).catch(() => {});
        }
        flashEntry(noteId);
      });
      //: The items grid beside the answer already draws them (`showPictures` false), so a chip carries no thumbs.
      const pictures = showPictures ? Kit.notePictures(entry) : [];
      if (pictures.length) {
        const item = document.createElement("span");
        item.className = "answer-grounding-item";
        item.append(chip, Kit.groundingThumbs(pictures, n, pictureAlts));
        body.appendChild(item);
      } else {
        body.appendChild(chip);
      }
    }
    evidenceFoot(target, sentences, rawResults, answerEl, support, numberFor);
  }

  //: Whether an answer has anything for `renderAnswerGrounding`: rows, or a model's count of none.
  renderAnswerGrounding.due = (rows, support) => Boolean(rows.length || (support?.sentences && support.by_model !== false));

  //: None of it backed is a count too: the evidence view with every sentence marked.
  function noneBacked(target, rawResults, answerEl, support) {
    if (support?.sentences) return evidenceFoot(target, [], rawResults, answerEl, support, new Map());
    target.classList.add("hidden");
  }

  function evidenceFoot(target, sentences, rawResults, answerEl, support, numberFor) {
    const foot = document.createElement("div");
    foot.className = "ev-foot";
    foot.appendChild(evidenceToggle(target, sentences, rawResults, answerEl, support, numberFor));
    //: Settings, What the notebook learned, Evidence checks (WORLD_CLASS I6,
    //: OPEN 1073): off, the answer has no evidence view to open.
    foot.classList.toggle("hidden", evidenceChecksKnown === false);
    evidenceChecksOn().then((on) => foot.classList.toggle("hidden", !on));
    target.appendChild(foot);
    target.classList.remove("hidden");
  }

  function evidenceChecksOn() {
    if (!evidenceSwitchLoad) {
      evidenceSwitchLoad = apiJson("/learned/switches")
        .then((switches) => (evidenceChecksKnown = switches?.evidence_checks !== false))
        .catch(() => {
          evidenceSwitchLoad = null;
          return true;
        });
    }
    return evidenceSwitchLoad;
  }

  //: Show the evidence (I6, row 6): each sentence beside its passages, the
  //: unsupported ones included; the toggle carries the trust count.
  function evidenceToggle(target, sentences, rawResults, answerEl, support, numberFor) {
    target.parentElement?.querySelector(":scope > .answer-evidence")?.remove();
    const counted = support && Number.isInteger(support.sentences) && support.sentences > 0;
    const none = counted && !support.supported;
    const label = none ? "ph:list-checks None of this is from your notes" : counted
      ? `ph:list-checks ${support.supported} of ${support.sentences} from your notes`
      : "ph:list-checks Show the evidence";
    const button = smallButton(label, "Show each sentence beside the passage it came from", () => {
      const open = button.getAttribute("aria-expanded") === "true";
      let view = target.parentElement?.querySelector(":scope > .answer-evidence");
      if (open) {
        view?.classList.add("hidden");
        button.setAttribute("aria-expanded", "false");
        return;
      }
      if (!view) {
        view = document.createElement("section");
        view.className = "answer-evidence";
        view.id = `answer-evidence-${++evidenceViewCount}`;
        view.setAttribute("aria-label", "Evidence for this answer");
        target.after(view);
        button.setAttribute("aria-controls", view.id);
      }
      renderEvidenceView(view, sentences, support, rawResults, answerEl, numberFor);
      view.classList.remove("hidden");
      button.setAttribute("aria-expanded", "true");
    });
    button.classList.add("answer-evidence-toggle");
    button.classList.toggle("answer-evidence-zero", Boolean(none));
    button.setAttribute("aria-expanded", "false");
    return button;
  }

  //: Sentences in answer order, an unsupported one placed by its letters.
  function evidenceRows(sentences, support, answerEl) {
    const targets = answerEl && !answerEl.nodeType ? [...answerEl] : answerEl ? [answerEl] : [];
    const text = targets.length ? Kit.citationTextIndex(targets).text : "";
    const rows = new Map();
    for (const g of sentences || []) {
      const key = Kit.citationKey(g.sentence);
      if (!rows.has(key)) rows.set(key, { sentence: g.sentence, sources: [] });
      if (!rows.get(key).sources.some((row) => row.note_id === g.note_id)) rows.get(key).sources.push(g);
    }
    for (const sentence of (support && support.unsupported) || []) {
      const key = Kit.citationKey(sentence);
      if (!rows.has(key)) rows.set(key, { sentence, sources: [] });
    }
    const at = (key) => {
      const found = text ? text.indexOf(key) : -1;
      return found === -1 ? Number.MAX_SAFE_INTEGER : found;
    };
    return [...rows.entries()]
      .map(([key, row], order) => ({ ...row, order, place: at(key) }))
      .sort((a, b) => a.place - b.place || a.order - b.order);
  }

  function renderEvidenceView(view, sentences, support, rawResults, answerEl, numberFor) {
    //: Notes only: a document or recording in `rawResults` has its own table's id, and note 1 is not document 1.
    const byId = new Map((rawResults || []).filter((entry) => !Kit.isItemRow(entry)).map((entry) => [entry.id, entry]));
    const list = evidenceSpan("answer-evidence-list", "", "ol");
    for (const row of evidenceRows(sentences, support, answerEl)) {
      const item = evidenceSpan("answer-evidence-row", "", "li");
      const sources = evidenceSpan("answer-evidence-sources", "", "div");
      //: I6: said in words, in the lighter tone.
      if (!row.sources.length) {
        item.classList.add("answer-evidence-unsupported");
        sources.append(evidenceSpan("muted answer-evidence-none", "No note says this", "p"));
      }
      for (const g of row.sources) {
        //: A document, recording or other item keys by its own table's id: never the note that shares it (L-chat-666).
        const item = Kit.isItemRow(g);
        const entry = item ? null : byId.get(g.note_id) || allEntries.find((e) => e.id === g.note_id) || null;
        const content = entry?.content || g.label || "";
        const card = evidenceSpan("answer-evidence-card", "", "button");
        card.type = "button";
        const head = evidenceSpan("citation-peek-head");
        const number = String(numberFor.get(Kit.citeKey(g.kind, g.note_id)) || "");
        //: The note's name, never its words run together (the owner: "random ahh sketch random ahh sketch").
        const title = g.title || noteNamePlain(content, 60);
        head.append(evidenceSpan("citation-peek-number", number), evidenceSpan("citation-peek-title", title));
        const quote = evidenceSpan("citation-peek-body answer-evidence-quote");
        const fill = (text) => {
          const { before, passage, after } = citationPeekText(text, g.start, g.end, title);
          quote.replaceChildren(before, ...(passage ? [evidenceSpan("", passage, "mark")] : []), after);
          return passage;
        };
        let passage = fill(content);
        //: The offsets are into the whole note; a clipped list row holds its first 300 characters (INBOX 1525 review).
        if (entry?.content_truncated) fullEntry(g.note_id).then((whole) => (passage = fill(whole.content)), () => {});
        card.append(head, quote);
        const evidence = evidenceBlock(g);
        if (evidence) card.append(evidence);
        const facts = [entry?.category, entry?.created_at ? relativeTime(entry.created_at) : ""].filter(Boolean);
        const said = evidenceSpan("library-file-meta answer-evidence-meta", facts.join(" · "));
        if (entry?.category) paintCategoryDot(said, entry.category);
        if (facts.length) card.append(said);
        //: No `aria-label`: it replaced the passage and the verdict for a screen reader (audit 1222). The press is the title's.
        card.title = "Open this source";
        const board = g.kind === "board" || g.kind === "map";
        card.addEventListener("click", () => (item || board ? Kit.openRecordItem({ kind: g.kind, id: g.note_id, kind_source: g.kind_source, title: g.title, line: g.line }) : openBeside("note", g.note_id, passage)));
        //: I7: the card and its verdict pair side by side, never a button in a button.
        const holder = evidenceSpan("answer-evidence-item", "", "div");
        holder.append(card);
        if (!item) evidenceCardVerdict(holder, g, content, row.sentence);
        sources.append(holder);
      }
      item.append(evidenceSpan("answer-evidence-sentence", plainText(row.sentence), "p"), sources);
      list.append(item);
    }
    view.replaceChildren(list);
  }

  //: **Wrong on an evidence card** (WORLD_CLASS I7): the verdict pair a cited
  //: line's peek carries (`citationVerdictRow`), on the passage the card shows.
  //: Not right is a correction the next answer and the next filing leave out;
  //: Confirm pins it; each is a row in What the notebook learned, whose Delete
  //: is the toast's Undo.
  function evidenceCardVerdict(holder, g, content, line) {
    ensureModule("askCompose").then(() => {
      const verdicts = citationVerdictRow({ ...g, noteId: g.note_id, line: plainText(line) }, content);
      if (verdicts) holder.append(verdicts);
    }).catch(() => {});
  }

  function answerFigure(entry, n, k, alts, sizes) {
    const pictures = Kit.notePictures(entry);
    const picture = pictures[k];
    if (!picture) return null;
    const words = (alts && alts[picture.url]) || picture.alt || "";
    const node = (tag, className, parent, text = "") => {
      const el = document.createElement(tag);
      el.className = className;
      el.textContent = text;
      parent.append(el);
      return el;
    };
    const figure = node("figure", "answer-figure", document.createDocumentFragment());
    const open = node("button", "answer-figure-open", figure);
    open.type = "button";
    open.addEventListener("click", () => openLightbox(pictureItems(pictures), k));
    const img = node("img", "", open);
    img.src = mediaSrc(picture.url);
    img.alt = words || `Picture ${k + 1} from note ${n}`;
    img.loading = "lazy";
    const [w, h] = (sizes && sizes[picture.url]) || [];
    if (w > 0 && h > 0) {
      //: Fitted to the 320px cap here, so the box is the picture's own shape.
      img.width = Math.round(w * Math.min(1, 320 / h));
      img.height = Math.min(h, 320);
    }
    img.addEventListener("error", () => figure.remove());
    const caption = node("figcaption", "answer-figure-caption", figure);
    if (words) node("span", "muted answer-figure-words", caption, words.split("\n")[0]);
    const from = node("button", "link-button answer-figure-from", caption, `From note ${n}: ${noteNamePlain(entry.content, 40)}`);
    from.type = "button";
    from.addEventListener("click", () => flashEntry(entry.id));
    return figure;
  }

  //: `itemsPanel`: the reply carries its own pictures as the "From your notes" grid, the one presentation, so an answer with no
  //: `[picture]` token adds no figure of its own after a citation (the owner, 2026-12-21: every image three times).
  function placeAnswerFigures(answerEl, meta, question, itemsPanel = false) {
    const targets = answerEl && !answerEl.nodeType ? [...answerEl] : answerEl ? [answerEl] : [];
    if (!targets.length || targets.some((t) => t.querySelector(".answer-figure"))) return;
    const notes = meta?.raw_results || [];
    const { picture_alts: alts, picture_sizes: sizes } = meta || {};
    const last = new Map(); // top-level block -> the figure last put after it
    const drawn = new Set();
    const put = (target, from, n, k) => {
      const entry = notes[n - 1];
      if (!entry || drawn.has(`${n}.${k}`) || drawn.size >= FIGURES_MAX) return;
      const figure = answerFigure(entry, n, k, alts, sizes);
      if (!figure) return;
      drawn.add(`${n}.${k}`);
      let block = from;
      while (block && block.parentNode !== target) block = block.parentNode;
      if (block) (last.get(block) || block).after(figure);
      else target.append(figure);
      last.set(block, figure);
    };
    let wrote = false;
    //: A token is drawn only for a question about a picture (INBOX 533): a
    //: small model wrote them unasked. It is always stripped from the text.
    const asked = PICTURE_ASK.test(question || "");
    for (const target of targets) {
      const walker = document.createTreeWalker(target, NodeFilter.SHOW_TEXT);
      const nodes = [];
      while (walker.nextNode()) nodes.push(walker.currentNode);
      for (const node of nodes) {
        const found = [...node.data.matchAll(PICTURE_TOKEN)];
        if (!found.length) continue;
        wrote = true;
        node.data = node.data.replace(PICTURE_TOKEN, "");
        if (asked) for (const m of found) put(target, node.parentElement, Number(m[1]), m[2] ? Number(m[2]) - 1 : 0);
      }
    }
    if (wrote || !asked) return;
    if (itemsPanel) return;
    //: Without a token, a picture is drawn only when the question is about
    //: one (INBOX 532, the owner: "make sure that images are used ...
    //: intentionally and not just to have it there"). A cited note that is
    //: mostly pictures no longer earns one on its own.
    for (const target of targets) {
      for (const mark of target.querySelectorAll(".answer-citation")) {
        const n = notes.findIndex((e) => e.id === Number(mark.dataset.noteId)) + 1;
        const entry = notes[n - 1];
        if (!entry) continue;
        if (Kit.notePictures(entry).length) put(target, mark, n, 0);
      }
    }
  }

  //: **The answer object** (CHAT_PLAN.md decision 3, Phase 3). One shape for an
  //: answer whichever surface produced it: `{question, text, sentences, sources,
  //: related, next, stats, verification}`, a sentence being `{text, marks:
  //: [{note_id, start, end, score}]}`. Grounding arrives one row per (sentence,
  //: note) pair and is folded here, so a sentence backed by two notes is drawn
  //: once with two marks. `start`/`end` (CHAT_PLAN decision 2) are carried when
  //: the backend sends them and left `null` otherwise, never 0: a start of 0
  //: claims the passage begins at the note's first word.
  function answerObject({
    question = "",
    text = "",
    grounding = [],
    meta = null,
    related = [],
    next = [],
    stats = null,
    verification = null,
    touched = [],
    toolEvents = [],
  } = {}) {
    const bySentence = new Map();
    for (const row of grounding || []) {
      const sentence = row.sentence || "";
      if (!sentence) continue;
      if (!bySentence.has(sentence)) bySentence.set(sentence, { text: sentence, marks: [] });
      bySentence.get(sentence).marks.push({
        note_id: row.note_id,
        start: typeof row.start === "number" ? row.start : null,
        end: typeof row.end === "number" ? row.end : null,
        score: typeof row.score === "number" ? row.score : null,
        label: row.label || "",
      });
    }
    return {
      question,
      text,
      sentences: [...bySentence.values()],
      //: The same builder the Chat tab's bubble uses, so the two surfaces cannot
      //: disagree about what counts as a source or about the order they are
      //: numbered in.
      sources: Kit.chatSourcesFrom({ meta, toolEvents, touched, sentences: grounding }),
      related: related || [],
      next: next || [],
      stats: stats || null,
      verification: verification || null,
    };
  }

  function renderAskAnswerFoot(object, meta) {
    const foot = $("ask-answer-foot");
    if (!foot) return;

    const related = $("ask-answer-related");
    related.replaceChildren();
    related.classList.toggle("hidden", !object.related.length);
    if (object.related.length) ensureModule("replyKit").then(() => renderRelatedElsewhere(related, object.related)).catch(() => {});

    const sources = $("ask-answer-sources");
    sources.replaceChildren();
    //: **The notes are on the right, so they are not also under the answer.**
    //: The owner, 2026-09-20, with a screenshot: "having the notes appear as
    //: sources below the ai response in the notes tab ask subtab is
    //: uncnecessary when they are shown already on the right next to the ai
    //: response". Measured on that screen: five numbered source cards under the
    //: answer and the same five notes, same ids, same order, as rows in
    //: Matching records beside it. The whole point of the two-column Ask layout
    //: is that the records are already in view; a second copy of them is the
    //: column's own content pushed down the page by a picture of itself.
    //:
    //: The Chat tab keeps its panel, and that is not an inconsistency: Chat has
    //: no column beside it, so the panel is the only place its sources can be.
    //: This is the same components arranged for a layout that already shows
    //: them.
    const onRight = askNotesOnTheRight();
    const here = object.sources.filter(
      (source) => source.id != null && source.kind !== "web" && onRight.has(Kit.citeKey(source.kind, source.id))
    );
    //: Anything the column does not hold still needs somewhere to be: a web
    //: result or an item the search did not list is a source of this answer.
    //: Those keep the panel, and keep their own numbers, so a citation marker
    //: in the answer still points at the row it names.
    const elsewhere = object.sources.filter((source) => !here.includes(source));
    //: **No control for the notes the column is already showing** (the owner,
    //: 2026-09-21: "remove the show x notes used button in the ask subtab as
    //: well, it isnt needed"). It counted them and scrolled to the first one
    //: cited, which is a second door to a list that is already on screen beside
    //: the answer and carries the answer's own numbers on its rows. A control
    //: that leads to what you can already see is furniture.
    const panel = elsewhere.length
      ? Kit.chatSourcesPanel({ sources: elsewhere, meta, numberFrom: object.sources })
      : null;
    if (panel) sources.appendChild(panel);
    sources.classList.toggle("hidden", !panel);

    foot.classList.toggle(
      "hidden",
      !object.related.length && !panel && $("ask-followups").classList.contains("hidden")
    );
  }

  //: What the Matching records column is showing right now, keyed by kind and
  //: id (`citeKey`): it lists documents, recordings and other items as well as
  //: notes, and a document's id is another table's.
  function askNotesOnTheRight() {
    const rows = document.querySelectorAll("#raw-results li[data-id]");
    return new Set([...rows].map((row) => Kit.citeKey(row.dataset.kind, row.dataset.id)));
  }

  //: The app's panels under an answer (INBOX 1300 C06), in the order they
  //: came: the web pages read and the notebook's cards or the calculator. One
  //: drawer for Chat, Ask and the popup agent (reply-kit.js `replyDrawAll`).
  function drawAnswerPanels(holder, panels, before = null) {
    return ensureModule("replyKit")
      .then(() => replyDrawAll(holder, panels, before))
      .catch(() => {});
  }

  //: A reply whose words are final (INBOX 1300 C07): reply-kit.js `replyFinish`.
  function finishReply(answers, opts) {
    ensureModule("replyKit").then(() => replyFinish(answers, opts)).catch(() => {});
  }

  //: **The badge in the answer head, and the sentence behind it.**
  //: The chip ellipsises now rather than wrapping the head onto a second line
  //: (01-forms-settings.css, `.answer-model`, records the measurements), and an
  //: ellipsis cuts the end off a model id, which is where the useful part of one
  //: lives: `…Qwen2.5-14B-Instruct-GGUF:Q4_K_M`. So the full phrase always goes
  //: on the `title` even when the visible text is complete, and the visible text
  //: is as short as the fact allows: "answered by" spent about 100px of a 356px
  //: column saying what a chip beside the words "AI answer" already says.
  //:
  //: **A badge no model wrote opens its explanation** (the owner, 2026-12-13:
  //: "the ask tab composer badge isnt clickable for the tooltip like the
  //: composer badges on the chat"). With a `kind` (reply-kit.js
  //: `REPLY_BY_WHAT`) the chip is remade as a button and handed to
  //: `ReplyKit.replyByBadge`, Chat's own builder, so the panel and the hover
  //: are the same code; a model's name or "asked <time>" goes back to a plain
  //: span. Remade rather than rewired: a panel is wired once per trigger.
  function setAnsweredBy(text, full, kind = "") {
    let chip = $("answered-by");
    chip.parentElement.querySelector(":scope > .reply-from")?.remove();
    if (kind || chip.tagName === "BUTTON") {
      document.getElementById(chip.getAttribute("aria-controls"))?.remove();
      const next = document.createElement(kind ? "button" : "span");
      next.id = "answered-by";
      next.className = "chip item-label answer-model";
      chip.replaceWith(next);
      chip = next;
    }
    chip.textContent = text;
    const name = document.querySelector(".answer-title > .msg-role-name"); //: not "Atlas  Atlas, qwen" (chatpass)
    if (name) name.hidden = text.startsWith(`${name.textContent},`);
    //: Removed rather than emptied: an empty `title` is still a title, and a
    //: tooltip that opens blank reads as a broken one.
    if (full) chip.title = full;
    else chip.removeAttribute("title");
    if (kind) ensureModule("replyKit").then(() => chip.isConnected && window.ReplyKit.replyByBadge(chip, kind, text)).catch(() => {});
  }

  //: What this answer drew on, once it is known (L-general-3110): Chat's own words and chip (`replyBylineFacts`).
  async function setAnsweredFrom(meta, source) {
    await ensureModule("replyKit");
    const { replyBylineFacts, replyFrom } = window.ReplyKit;
    $("ai-answer").classList.toggle("answer-composed", !!meta?.composed && source.used !== "app");
    if (meta?.answered_by) $("answered-by").after(replyFrom(source));
    else setAnsweredBy(...replyBylineFacts({ composed: meta?.composed, engine: true, source }));
  }

  //: Whether every row has its number (or is a linked row, which says Linked).
  function everyRowScored(rows, info, connected) {
    //: An item row (a document, a recording) has no score of its own: `info` is keyed by note id.
    return rows.every((e) => Kit.isItemRow(e) || connected.has(e.id) || typeof info[e.id]?.score === "number");
  }

  function matchReasonBadge(info, scored = true) {
    if (!info || !Kit.MATCH_REASON_LABEL[info.type]) return null;
    const { text, title, detail } = Kit.MATCH_REASON_LABEL[info.type](info);
    const badge = document.createElement("span");
    badge.className = `chip result-reason-chip result-reason-${info.type}`;
    setLabel(badge, scored ? text : text.replace(/\d+% similar/, "Similar"));
    badge.title = title;
    if (detail) badge.setAttribute("aria-description", detail);
    return badge;
  }

  //: **No match numbers while an answer is being written** (L736, the owner, 2026-11-12: "Hide them while thinking"). Found
  //: notes show without a percentage until the turn is done; the number stays in the hover text, and `.reveal`
  //: puts it back when the stream ends. Hung on `matchReasonBadge` and block-scoped, so no name joins the shared scope.
  {
    const held = new Map();
    const percent = /\b(\d+)% (similar|match)\b/;
    matchReasonBadge.hold = (root) => {
      if (!chatController && !askController) return;
      for (const el of root.querySelectorAll(".result-reason-chip, .record-score")) {
        for (const node of [...el.childNodes].filter((n) => n.nodeType === 3 && percent.test(n.textContent))) {
          const word = percent.exec(node.textContent)[2];
          held.set(node, node.textContent);
          node.textContent = node.textContent.replace(percent, word[0].toUpperCase() + word.slice(1));
        }
      }
    };
    matchReasonBadge.reveal = () => {
      for (const [node, text] of held) node.textContent = text;
      held.clear();
    };
  }
  Object.assign(window, { answerObject, drawAnswerPanels, everyRowScored, finishReply, matchReasonBadge, placeAnswerFigures, renderAnswerGrounding, renderAskAnswerFoot, setAnsweredBy, setAnsweredFrom });
})();
