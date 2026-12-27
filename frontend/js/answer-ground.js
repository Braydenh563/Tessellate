// Ask answers, part 3: grounding marks, figures and the answer object. Shares the AnswerKit object with answer-kit.js.
(() => {
  const Kit = window.AnswerKit;
  const PICTURE_ASK = /\b(picture|photo|image|screenshot|sketch|drawing|diagram|whiteboard|scan|show me|look(s|ed)? like)/i;

  function renderAnswerGrounding(
    target, sentences, rawResults, answerEl = null, question = "", orderedSources = null,
    support = null, pictureAlts = null, showPictures = true
  ) {
    if (!target) return;
    if (support?.digest) {
      //: A digest (CHAT_PLAN decision 70, INBOX 812): its own shape and offer; its sources are listed as any
      //: answer's are, without the notice.
      const numberFor = Kit.citationNumbers(sentences, orderedSources);
      Kit.addInlineCitations(answerEl, sentences, rawResults, orderedSources);
      Kit.numberMatchingRecords(target, numberFor);
      target.replaceChildren();
      target.classList.add("hidden");
      Kit.answerSources(target, { sentences, rawResults, answerEl, support, numberFor, question, pictureAlts, showPictures });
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
    const numberFor = Kit.citationNumbers(sentences || [], orderedSources);
    Kit.addInlineCitations(answerEl, sentences, rawResults, orderedSources);
    target.replaceChildren();
    //: The records column numbered from the same map (INBOX 299): a fourth
    //: loop deriving "the same" order is how the first three came to disagree.
    if (sentences?.length) Kit.numberMatchingRecords(target, numberFor);
    //: The holder keeps what else is offered there (patterns, related); empty, it draws nothing.
    target.classList.toggle("hidden", !sentences?.length);
    //: The notes and their quoted lines (answer-sources.js), in place of the chips and the evidence view.
    Kit.answerSources(target, { sentences: sentences || [], rawResults, answerEl, support, numberFor, question, pictureAlts, showPictures });
  }

  //: Whether an answer has anything for `renderAnswerGrounding`: rows, or a model's count of none.
  renderAnswerGrounding.due = (rows, support) => Boolean(rows.length || (support?.sentences && support.by_model !== false));
  renderAnswerGrounding.clear = (within) => Kit.answerSources.clear(within);
  renderAnswerGrounding.reserve = (scope) => Kit.answerSources.reserve(scope);
  renderAnswerGrounding.settle = (scope) => Kit.answerSources.settle(scope);
  renderAnswerGrounding.cited = (rows) => Kit.answerSources.cited(rows);
  //: The Evidence checks switch, read once (`evidenceChecksKnown`, capture-ask.js, cleared when Settings writes it).
  function drawChecks() {
    if (evidenceChecksKnown !== null) return Promise.resolve(evidenceChecksKnown);
    evidenceSwitchLoad ||= apiJson("/learned/switches")
      .then((switches) => (evidenceChecksKnown = switches?.evidence_checks !== false))
      .catch(() => {
        evidenceSwitchLoad = null;
        return true;
      });
    return evidenceSwitchLoad;
  }
  if (Kit.answerSources) Kit.answerSources.checks = drawChecks;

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
      //: The grounding rows as they came, for what the sources panel leaves to the column beside the answer.
      cites: grounding || [],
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
      ? Kit.chatSourcesPanel({ sources: elsewhere, meta, numberFrom: object.sources, sentences: object.cites })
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
  setAnsweredBy.from = async (meta, source) => {
    await ensureModule("replyKit");
    const { replyBylineFacts, replyFrom } = window.ReplyKit;
    $("ai-answer").classList.toggle("answer-composed", !!meta?.composed && source.used !== "app");
    if (meta?.answered_by) {
      //: No words when the answer's own last line says it ("general knowledge from the model, not from your notes").
      if (source.label) $("answered-by").after(replyFrom(source));
    } else setAnsweredBy(...replyBylineFacts({ composed: meta?.composed, engine: true, source }));
  };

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
  Object.assign(window, { answerObject, drawAnswerPanels, everyRowScored, finishReply, matchReasonBadge, placeAnswerFigures, renderAnswerGrounding, renderAskAnswerFoot, setAnsweredBy });
})();
