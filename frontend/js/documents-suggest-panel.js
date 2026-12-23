// documents-suggest-panel.js: the spelling variants, the dictionary reads, and where the suggestions panel sits.
// Moved out of documents.js whole (L335) and wrapped: only what other files call goes on `window`; nothing here runs at load but putting the two popups in their holders.
(() => {
  //: State that moved here from documents.js (L-documents-118).
  //: Built once from the pairs above, in whichever direction the setting names.
  //: A map rather than a scan, because this runs per word of the document.
  let docVariantFor = null;
  //: **The popup, and the four answers a person actually has.** Fix it, this is
  //: a word, not this time, and, for a spelling, always correct it. Anchored
  //: at the thing it is about, because a menu that opens somewhere else makes
  //: you re-find the word you were looking at.
  let docSuggestOpenFor = null;
  //: Kept so the menu can be re-placed after it changes size, the AI wordings
  //: arrive seconds after it opens and make it taller, and a menu that grew
  //: downwards off the bottom of the window is a menu whose best suggestion is
  //: unreachable.
  let docSuggestAnchor = null;
  //: Painted once on load so the bar is not blank before the first keystroke,
  //: and again whenever a document is opened, `openDocument` calls this.
  //:
  //: **The call that runs it at load time is the last line of this file**, not
  //: this one. `const`/`let` at module scope are hoisted into a temporal dead
  //: zone, so calling this here threw `Cannot access 'docDictionarySet' before
  //: initialization` the moment the dictionary and the spelling tables were
  //: added below: a real crash, caught in the browser, that no amount of
  //: reading the function would have shown.
  //: `stillOpen`, from an open: the prose pass runs in idle, if that document is still the one on screen.
  function renderDocTools(stillOpen = null) {
    docCompleteWords = null;
    renderDocStatusBar();
    if (!stillOpen) renderDocProse();
    else requestIdleCallback(() => stillOpen() && renderDocProse(), { timeout: 500 });
  }
  //: **US and UK, as an explicit list rather than a rule.** The rules everyone
  //: reaches for are wrong often enough to be useless: `-ise/-ize` turns "size"
  //: into "sise", `-our/-or` turns "four" into "for". Every pair here is a word
  //: whose two spellings are both real and mean the same thing, which is the only
  //: case where suggesting the other one is safe.
  //:
  //: UK on the left, US on the right, and the direction is chosen by the setting
  //:, the checker never has an opinion about which is correct, only about which
  //: one this notebook was told to use.
  const DOC_SPELLING_PAIRS = [
    ["colour", "color"], ["colours", "colors"], ["coloured", "colored"],
    ["favourite", "favorite"], ["favourites", "favorites"], ["favour", "favor"],
    ["behaviour", "behavior"], ["behaviours", "behaviors"],
    ["honour", "honor"], ["labour", "labor"], ["neighbour", "neighbor"],
    ["humour", "humor"], ["rumour", "rumor"], ["flavour", "flavor"],
    ["harbour", "harbor"], ["endeavour", "endeavor"], ["armour", "armor"],
    ["centre", "center"], ["centres", "centers"], ["metre", "meter"],
    ["metres", "meters"], ["litre", "liter"], ["litres", "liters"],
    ["theatre", "theater"], ["fibre", "fiber"], ["calibre", "caliber"],
    ["organise", "organize"], ["organised", "organized"], ["organising", "organizing"],
    ["organisation", "organization"], ["organisations", "organizations"],
    ["recognise", "recognize"], ["recognised", "recognized"],
    ["realise", "realize"], ["realised", "realized"],
    ["apologise", "apologize"], ["analyse", "analyze"], ["analysed", "analyzed"],
    ["prioritise", "prioritize"], ["summarise", "summarize"],
    ["specialise", "specialize"], ["categorise", "categorize"],
    ["catalogue", "catalog"], ["dialogue", "dialog"], ["programme", "program"],
    ["licence", "license"], ["defence", "defense"], ["offence", "offense"],
    ["practise", "practice"], ["grey", "gray"], ["cheque", "check"],
    ["travelling", "traveling"], ["travelled", "traveled"], ["traveller", "traveler"],
    ["cancelled", "canceled"], ["cancelling", "canceling"], ["modelling", "modeling"],
    ["labelled", "labeled"], ["fulfil", "fulfill"], ["enrol", "enroll"],
    ["storey", "story"], ["tyre", "tire"], ["kerb", "curb"], ["plough", "plow"],
    ["aluminium", "aluminum"], ["sceptical", "skeptical"], ["moustache", "mustache"],
    ["draught", "draft"], ["pyjamas", "pajamas"], ["jewellery", "jewelry"],
    ["marvellous", "marvelous"], ["towards", "toward"],
  ];
  const DOC_VARIANT_FAMILY = { us: "us", uk: "uk", au: "uk", in: "uk", ca: "ca" };
  const DOC_VARIANT_LABEL = { us: "US", uk: "UK", au: "Australian", ca: "Canadian", in: "Indian" };
  //: Canada spells -our, -re, -ce, grey, cheque and the doubled l the British
  //: way and -ize and the rest the American way ("tyre" is "tire" there).
  const DOC_CA_KEEPS_UK =
    /^(?!tyre$)([a-z]*(our(s|ed|ite|ites)?|re|res|ce|ces|ll(ed|ing|er))|grey|cheque|jewellery|marvellous|catalogue)$/;
  let docVariantMap = null;
  //: **"auto" is the default** (INBOX 1731): the dialect of the computer's own
  //: language, so an Australian notebook is checked as Australian without the
  //: owner finding the select first. Anything not English, or a tag with no
  //: dialect of its own, is "off" (no preference); the rest of the English-
  //: speaking world that spells the British way reads as British.
  function docSpellingVariant(text) {
    //: The document's own language tag (en-GB, en-US) is the writer's choice for it: it wins.
    const own = text ? docProse.variantOf(text) : null;
    if (own) return own;
    const set = (prefsCache && prefsCache.spelling_variant) || "auto";
    if (set !== "auto") return set;
    const tag = String((typeof navigator === "object" && navigator && navigator.language) || "").toLowerCase();
    const byTag = { "en-au": "au", "en-nz": "au", "en-gb": "uk", "en-us": "us", "en-ca": "ca", "en-in": "in" };
    return byTag[tag] || (/^en-(ie|za|sg|my)$/.test(tag) ? "uk" : "off");
  }
  function docVariantLookup(text) {
    const variant = docSpellingVariant(text);
    if (docVariantFor === variant && docVariantMap) return docVariantMap;
    docVariantFor = variant;
    docVariantMap = new Map();
    const family = DOC_VARIANT_FAMILY[variant];
    if (!family) return docVariantMap;
    for (const [uk, us] of DOC_SPELLING_PAIRS) {
      //: Canada keeps some of each side: -our, -re, -ce and the doubled l from
      //: the left, -ize and the rest from the right.
      const british = family === "uk" || (family === "ca" && DOC_CA_KEEPS_UK.test(uk));
      if (british) docVariantMap.set(us, uk);
      else docVariantMap.set(uk, us);
    }
    return docVariantMap;
  }
  //: The words the reader has told this to accept. A Set, lowercased, because a
  //: word added at the start of a sentence must not have to be added again in
  //: the middle of one.
  let docDictionarySet = null;
  //: **The array the set was last built from, compared by identity.** This pair
  //: is the fix for a report that was worse than it read: *"I swear I added
  //: 'idk' to the dictionary last night, make sure it is persistent."*
  //:
  //: The set used to be memoised with `if (!docDictionarySet)`, and an empty
  //: `Set` is truthy, so the first call won for the rest of the session. The
  //: first call happens at the bottom of this file, which runs `renderDocTools`
  //: at parse time; `prefsCache` is filled by an async fetch in app.js that has
  //: not resolved yet. So the dictionary was built empty, every saved word was
  //: unknown for the whole session, and, worse, `docDictionaryWrite` below sends
  //: `[...docDictionary(), newWord]`: the first word you added after a reload
  //: replaced your entire saved dictionary with that one word. Silent data loss,
  //: and it is why a word added last night was being offered again today.
  //:
  //: Identity rather than a dirty flag, because `apiJson` returns a fresh object
  //: on every read and `prefsCache` is reassigned in a dozen places across
  //: app.js. Anything that reloads preferences therefore rebuilds this set
  //: without having to know it exists, which is the property that stops the same
  //: bug coming back through a new caller.
  let docDictionarySource = null;
  function docDictionary() {
    const source = (prefsCache && prefsCache.writing_dictionary) || null;
    if (!docDictionarySet || docDictionarySource !== source) {
      docDictionarySource = source;
      docDictionarySet = new Set((source || []).map((word) => String(word).toLowerCase()));
      //: A rebuilt dictionary means every cached per-word answer was answered
      //: against the old one, including the "not a word" answers that put the
      //: underlines on screen.
      docKnownWordsCache = null;
      docSpellCache = new Map();
    }
    return docDictionarySet;
  }
  async function docDictionaryWrite(words) {
    docDictionarySet = new Set(words.map((word) => word.toLowerCase()));
    //: Pinned to the preferences this set now speaks for, so the optimistic add
    //: above survives any read between here and the response: without it, the
    //: next `docDictionary()` would see the old array still on `prefsCache`,
    //: decide the set was stale and rebuild it without the word just added. When
    //: the PUT below replaces `prefsCache`, the identity changes and the set is
    //: rebuilt from what the server actually stored, which is the right answer.
    docDictionarySource = (prefsCache && prefsCache.writing_dictionary) || null;
    //: The ranked suggestions are drawn from this list, so a word added here has
    //: to be offerable on the very next menu rather than after a reload, and
    //: the per-word answers have to forget the word that has just been accepted.
    docKnownWordsCache = null;
    docSpellCache = new Map();
    prefsCache = await apiJson("/preferences", {
      method: "PUT",
      body: JSON.stringify({ writing_dictionary: [...docDictionarySet].sort() }),
    }).catch(() => prefsCache);
    docSpell.ownWordsSend();
    renderDocProse();
  }
  async function docDictionaryAdd(word) {
    const clean = String(word || "").trim();
    if (!clean) return;
    const lower = clean.toLowerCase();
    const without = () => docDictionaryWrite([...docDictionary()].filter((other) => other !== lower));
    const add = () => docDictionaryWrite([...docDictionary(), lower]);
    await add();
    offerUndo(`Added “${clean}” to the dictionary`, `“${clean}” added to your dictionary.`, without, add);
  }
  //: Findings dismissed for this sitting only. Not kept past it, deliberately:
  //: "not this time" is a statement about one sentence, and remembering it
  //: forever would quietly turn a check off with no way to see that it is off.
  //: The sitting is the tab's, so a reload keeps them: the row says "in this document" (blind test 2026-12-23).
  const DOC_IGNORED_KEY = "doc-prose-ignored";
  const docProseIgnored = new Set();
  try {
    for (const key of JSON.parse(sessionStorage.getItem(DOC_IGNORED_KEY)) || []) docProseIgnored.add(key);
  } catch {
    //: No storage, or not ours: nothing is ignored yet.
  }
  for (const act of ["add", "delete"]) {
    docProseIgnored[act] = function (key) {
      const done = Set.prototype[act].call(this, key);
      try {
        sessionStorage.setItem(DOC_IGNORED_KEY, JSON.stringify([...this]));
      } catch {
        //: No storage: it holds until the page is loaded again.
      }
      return done;
    };
  }
  function docProseKey(finding) {
    //: Scoped to the document, because the row says "in this document" and a
    //: dismissal that silently applied to the next document you opened would be
    //: the checker turning itself off with no way to see that it had.
    const scope = currentDoc && currentDoc.id ? currentDoc.id : "unsaved";
    return `${scope}:${finding.rule}:${finding.text.toLowerCase()}`;
  }
  function closeDocSuggest() {
    const menu = $("doc-suggest-menu");
    menu?.classList.add("hidden");
    docReturnFromViewport(menu);
    docSuggestOpenFor = null;
  }
  const DOC_SUGGEST_MAX = 5;
  //: Two edits. Three matches almost anything at these word lengths, and the
  //: third suggestion for a five-letter word is noise a reader has to read
  //: before dismissing.
  const DOC_SUGGEST_DISTANCE = 2;
  //: The vocabulary of a big notebook is tens of thousands of words and this
  //: runs while a menu is opening, so the scan is bounded. `docCompleteWords`
  //: is sorted by how often you use a word, so the cap keeps the words most
  //: likely to be the one you meant.
  const DOC_SUGGEST_CANDIDATES = 3000;
  //: **Optimal string alignment**, which is Damerau-Levenshtein restricted to
  //: adjacent transpositions. The restriction is the right one here: the typos
  //: this is for are a swapped pair (`teh`), a doubled or dropped letter, or a
  //: neighbouring key, and full Damerau's extra bookkeeping buys nothing for
  //: those while costing more per candidate on a list scanned thousands of
  //: times.
  //:
  //: `cap` is not an optimisation detail, it is what keeps the answer sensible:
  //: a row whose minimum is already past the cap cannot produce a distance
  //: under it, so the rest of the matrix is not computed, and any word more
  //: than `cap` edits away is not a suggestion at all.
  function docEditDistance(a, b, cap) {
    if (Math.abs(a.length - b.length) > cap) return cap + 1;
    if (a === b) return 0;
    let previous = Array.from({ length: b.length + 1 }, (_, i) => i);
    let beforePrevious = null;
    for (let i = 1; i <= a.length; i += 1) {
      const row = new Array(b.length + 1);
      row[0] = i;
      let best = row[0];
      for (let j = 1; j <= b.length; j += 1) {
        const cost = a[i - 1] === b[j - 1] ? 0 : 1;
        let value = Math.min(row[j - 1] + 1, previous[j] + 1, previous[j - 1] + cost);
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
          value = Math.min(value, beforePrevious[j - 2] + 1);
        }
        row[j] = value;
        if (value < best) best = value;
      }
      if (best > cap) return cap + 1;
      beforePrevious = previous;
      previous = row;
    }
    return previous[b.length];
  }
  function docKnownWords() {
    if (docKnownWordsCache) return docKnownWordsCache;
    const pool = new Set(docDictionary());
    for (const correction of Object.values(DOC_AUTOCORRECT)) pool.add(correction.toLowerCase());
    for (const [uk, us] of DOC_SPELLING_PAIRS) {
      pool.add(uk);
      pool.add(us);
    }
    docKnownWordsCache = [...pool];
    return docKnownWordsCache;
  }
  //: A typo at the start of a sentence must not be corrected into a lowercase
  //: word, and a suggestion for `Recieve` that comes back as `receive` reads as
  //: a second mistake. The same rule the built-in fixes already follow, pulled
  //: out so every source of a suggestion follows it too.
  function docMatchCase(sample, word) {
    if (!sample || !word) return word;
    if (sample[0] !== sample[0].toUpperCase()) return word;
    return word[0].toUpperCase() + word.slice(1);
  }
  //: `skip` is read, never written. It held the words already offered, and an
  //: earlier draft also *added* each result to it as a way of not repeating
  //: itself between the two candidate lists. That silently returned nothing at
  //: all: the caller's own de-duplicating `push` reads the same set, so every
  //: word this function found had already been marked as seen by the time it
  //: was offered. Measured, not reasoned: the ranked list came back empty for a
  //: word one edit from `environment` while `docNearestWords` on its own
  //: returned it.
  function docNearestWords(word, candidates, limit, skip) {
    const lower = word.toLowerCase();
    const scored = [];
    let scanned = 0;
    for (const candidate of candidates) {
      if (scanned >= DOC_SUGGEST_CANDIDATES) break;
      scanned += 1;
      const clean = String(candidate).toLowerCase();
      if (clean === lower || skip.has(clean)) continue;
      if (Math.abs(clean.length - lower.length) > DOC_SUGGEST_DISTANCE) continue;
      const distance = docEditDistance(lower, clean, DOC_SUGGEST_DISTANCE);
      if (distance <= DOC_SUGGEST_DISTANCE) scored.push([clean, distance]);
    }
    //: Distance first, then alphabetically, so the same word always sorts to
    //: the same place. A menu whose rows move between two openings of the same
    //: word is one nobody learns the shape of.
    scored.sort((a, b) => a[1] - b[1] || (a[0] < b[0] ? -1 : 1));
    return scored.slice(0, limit).map(([candidate]) => candidate);
  }
  //: Word-level rules only. "The nearest word to `,,` by edit distance" is not
  //: a question with an answer, and the punctuation rules already carry the one
  //: correct fix in `replacement`.
  const DOC_WORD_RULES = new Set(["spelling", "variant"]);
  //: What the menu calls the thing it is about. Visible text wherever there is
  //: any, and a description of the whitespace wherever there is not.
  function docFindingLabel(finding) {
    const text = finding.text || "";
    if (text.trim()) return text.replace(/\s+/g, " ").slice(0, 48);
    if (/^\n+$/.test(text)) return `${text.length} blank line${text.length === 1 ? "" : "s"}`;
    return nounCount(text.length, "space");
  }
  function docSuggestAlternatives(finding) {
    //: More than one plausible answer, where there is one. A single suggestion
    //: presented as *the* answer is how a checker quietly rewrites someone's
    //: voice; two or three make it a choice.
    const out = [];
    const seen = new Set();
    const push = (word) => {
      const clean = String(word);
      const key = clean.toLowerCase();
      if (!clean || seen.has(key) || key === finding.text.toLowerCase()) return;
      seen.add(key);
      out.push(clean);
    };
    if (finding.replacement !== null && finding.replacement !== undefined) {
      push(finding.replacement);
    }
    //: A grammar finding carries its checker's own answers, in its order. An
    //: empty one means "remove it", which `push` would drop as blank.
    if (Array.isArray(finding.alternatives)) {
      for (const option of finding.alternatives) {
        if (out.length >= DOC_SUGGEST_MAX) break;
        if (option === "") {
          if (!out.includes("")) out.push("");
        } else {
          push(option);
        }
      }
    }
    if (DOC_WORD_RULES.has(finding.rule)) {
      const lower = finding.text.toLowerCase();
      //: The other direction of the variant table, so a document set to UK still
      //: offers the US spelling as the second option rather than pretending it
      //: does not exist.
      for (const [uk, us] of DOC_SPELLING_PAIRS) {
        if (uk === lower) push(docMatchCase(finding.text, us));
        if (us === lower) push(docMatchCase(finding.text, uk));
      }
      //: **The dictionary's own answer, first.** These are real words one or
      //: two edits from what was typed, which is what a person means by "what
      //: did I mean to write". The two pools below stay underneath it because
      //: they still answer the cases it cannot: a word the reader added, and a
      //: word that appears in their own notes and in no dictionary.
      //: **The dictionary's answers, most common first** (INBOX 1731): the
      //: worker's, already ranked by how common the word is. Every pool here
      //: drops a suggestion that changes more than a third of a short word.
      const second = docSpell.answer(docSpellRoot(finding.text));
      for (const word of second ? second.suggestions : []) push(docMatchCase(finding.text, word));
      const near = (word) => docEditDistance(docSpellRoot(finding.text), word.toLowerCase(), 99) <= Math.max(1, Math.floor(finding.text.length / 3));
      if (out.length < DOC_SUGGEST_MAX) {
        const guesses = finding.guesses || docSpellGuesses(finding.text, DOC_SUGGEST_MAX);
        for (const word of guesses) {
          if (out.length >= DOC_SUGGEST_MAX) break;
          if (near(word)) push(docMatchCase(finding.text, word));
        }
      }
      if (out.length < DOC_SUGGEST_MAX) {
        for (const word of docNearestWords(finding.text, docKnownWords(), DOC_SUGGEST_MAX - out.length, seen)) {
          if (near(word)) push(docMatchCase(finding.text, word));
        }
      }
      if (out.length < DOC_SUGGEST_MAX) {
        //: Built on demand rather than kept warm: this is the only caller that
        //: needs it before the first completion popup, and building it walks the
        //: document and four hundred notes.
        if (!docCompleteWords) docBuildVocabulary();
        const vocabulary = (docCompleteWords || []).map(([word]) => word);
        for (const word of docNearestWords(finding.text, vocabulary, DOC_SUGGEST_MAX - out.length, seen)) {
          if (near(word)) push(docMatchCase(finding.text, word));
        }
      }
    }
    //: A checker that named one replacement in quotes in its message, with no
    //: list: that is the fix (L-documents-177). Not the lowercase-folded `push`,
    //: since a case change ("markdown" to "Markdown") is the whole answer.
    if (!out.length && !finding.alternatives?.length) {
      const quoted = [...String(finding.message || "").matchAll(/\u201c([^\u201d]{1,60})\u201d/g)].map((m) => m[1]);
      if (quoted.length === 1 && quoted[0] !== finding.text) out.push(quoted[0]);
    }
    return out.slice(0, DOC_SUGGEST_MAX);
  }
  //: **One drawing of a finding, wherever one is drawn** (DOCUMENTS_PLAN 12 D1).
  //: The panel row said the reason and then the words, the menu's head said the
  //: words and then the reason, and the underline said neither, so one object was
  //: described three ways and a reader had to re-read the list to match a row to
  //: the word it was about. Here it is one line in one order: a dot in the same
  //: colour as that kind's underline, the words, the reason. The dot is the link
  //: back to the text, and it is the one mark the three surfaces share.
  function docFindingLine(finding, variant = "row") {
    const line = document.createElement("span");
    line.className = `doc-finding-line doc-finding-line-${variant}`;
    const dot = document.createElement("span");
    dot.className = "doc-finding-dot";
    //: The kind is a data attribute, so the dot is built here alone and its colours are named in CSS.
    dot.dataset.kind = docFindingKind(finding);
    dot.setAttribute("aria-hidden", "true");
    const words = document.createElement("span");
    words.className = "doc-finding-words";
    //: A spacing finding's text *is* whitespace, so a heading built from it
    //: rendered as an empty bold nothing. Said in words instead: "three spaces"
    //: is a thing you can look for in the line, an empty heading is not.
    words.textContent = docFindingLabel(finding);
    const why = document.createElement("span");
    why.className = "doc-finding-why";
    const hint = variant === "row" ? docSpellGuesses.hint(finding) : "";
    why.textContent = hint ? `Did you mean \u201c${hint}\u201d?` : finding.message;
    //: Both halves ellipsise in a narrow panel (INBOX 426 b), so each carries
    //: its whole text as a title: the nearest title is the one the pointer
    //: shows, so these win over the row button's "show me this" hint only
    //: where the words themselves are under it.
    words.title = words.textContent;
    why.title = why.textContent;
    line.append(dot, words, why);
    return line;
  }
  //: **Is this finding a passage or a word?** (DOCUMENTS_PLAN 12 D2.) A
  //: misspelling's other wordings *are* the candidate list above it, and
  //: "translate this passage" over one word is a dictionary lookup wearing the
  //: wrong label: both rows belong to a finding that is a run of words (a
  //: repeat, a long sentence), and offering them on every spelling made the
  //: common menu nine rows deep. Whitespace-only findings (a double space) are
  //: not passages either: there is nothing in them to rephrase.
  function docFindingIsPassage(finding) {
    //: A link offer's answer is the link; asking a model to reword a title
    //: would be a different question.
    return finding.rule !== "link-offer" && /\s/.test(String(finding.text || "").trim());
  }
  async function docFindingAnswerRows(...args) {
    if (!(await lazyScript("/js/documents-suggest.js"))) return toast("The suggestions could not be loaded.", true, { action: ["Try again", () => docFindingAnswerRows(...args)] }), [];
    return docSuggestPiece.docFindingAnswerRows(...args);
  }
  async function docSuggestAnswers(...args) {
    if (!(await lazyScript("/js/documents-suggest.js"))) return toast("The suggestions could not be loaded.", true, { action: ["Try again", () => docSuggestAnswers(...args)] }), document.createDocumentFragment();
    return docSuggestPiece.docSuggestAnswers(...args);
  }
  async function openDocSuggest(...args) {
    if (!(await lazyScript("/js/documents-suggest.js"))) return toast("The suggestions could not be loaded.", true, { action: ["Try again", () => openDocSuggest(...args)] });
    return docSuggestPiece.openDocSuggest(...args);
  }
  async function docTranslatePassage(...args) {
    if (!(await lazyScript("/js/documents-suggest.js"))) return toast("The suggestions could not be loaded.", true, { action: ["Try again", () => docTranslatePassage(...args)] });
    return docSuggestPiece.docTranslatePassage(...args);
  }
  async function docAiDiscussInChat(...args) {
    if (!(await lazyScript("/js/documents-suggest.js"))) return toast("The suggestions could not be loaded.", true, { action: ["Try again", () => docAiDiscussInChat(...args)] });
    return docSuggestPiece.docAiDiscussInChat(...args);
  }
  async function docAiReview(...args) {
    if (!(await lazyScript("/js/documents-suggest.js"))) return toast("The suggestions could not be loaded.", true, { action: ["Try again", () => docAiReview(...args)] });
    return docSuggestPiece.docAiReview(...args);
  }
  //: **A popup placed in viewport coordinates has to live in the viewport's own
  //: frame, and inside this tab it did not.** INBOX 168, with a screenshot: the
  //: word menu for "tets" drawn at the right edge of the window with its column
  //: cut off past it and its list under the bottom bar. Every clamp in
  //: `placeDocSuggest` is unconditional, so the menu cannot leave the viewport
  //: by arithmetic; what it can do is be laid out against something that is not
  //: the viewport. A `position: fixed` element is laid out against the nearest
  //: ancestor carrying a `filter`, `transform` or `backdrop-filter`, and
  //: `.card.doc-main` is exactly that whenever the background art is on
  //: (`:root[data-bg-art="on"]:not([data-glass="off"]) .card`, which is the
  //: default pair of settings the moment someone turns the art on). Measured at
  //: 1440x900 with the art on, before this: the menu asked for `left 952, top
  //: 322` and rendered at `1245..1485, 399`, 45px past the right edge of the
  //: window and 53px away from the word it belongs to, which is also INBOX 128's
  //: "wide gap". The same blur makes the card a stacking context, so no z-index
  //: could lift the menu over the bars outside it either.
  //:
  //: So the popup leaves the card while it is open and goes back on a comment
  //: placeholder on the way out, the same move `buildTableBlock`'s full view
  //: makes for the same reason. It has to be a move rather than a stylesheet
  //: change: the card's blur is a deliberate part of the background-art look,
  //: and a viewport popup has no business being a descendant of a surface that
  //: can be blurred, transformed or scaled at any time.
  const docLiftedHome = new WeakMap();
  //: **Home in a hidden holder of its own** (L342): a popup taken out of `.card.doc-main` or put
  //: back restyled the card's whole subtree through its children's sibling rules (310 elements,
  //: 19.5 ms at 4x CPU, on the key that opened the word list after a pause, typegate.js). So each
  //: popup sits in a `hidden` div of its own, put there when this file loads, off the keys; its
  //: moves come and go inside it and leave the card's children as they are.
  const docLiftNests = new WeakSet();
  function docLiftNest(el) {
    if (!el?.parentNode || el.parentNode === document.body || docLiftNests.has(el.parentNode)) return;
    const nest = document.createElement("div");
    nest.hidden = true;
    docLiftNests.add(nest);
    el.replaceWith(nest);
    nest.append(el);
  }
  function docLiftToViewport(el) {
    if (!el || el.parentElement === document.body) return el;
    docLiftNest(el);
    const home = document.createComment(`${el.id || "popup"} while it is open`);
    el.replaceWith(home);
    docLiftedHome.set(el, home);
    document.body.appendChild(el);
    return el;
  }
  function docReturnFromViewport(el) {
    const home = el && docLiftedHome.get(el);
    if (!home || !home.parentNode) return;
    home.replaceWith(el);
    docLiftedHome.delete(el);
  }
  for (const id of ["doc-complete-list", "doc-suggest-menu"]) docLiftNest(document.getElementById(id));
  //: **Ask for a viewport position, then check the popup landed there.** The
  //: belt to the braces above: body itself can carry a transform (a page
  //: animation, a future shell), and one ancestor with a filter anywhere in the
  //: chain silently turns every number here into an offset from somewhere else.
  //: Measuring what was drawn and correcting by the difference costs one rect
  //: read and is exact for any containing block that only translates the frame,
  //: which is what a filter, a backdrop-filter and a translate all do. It is a
  //: no-op, and reads as one, when the frame is the viewport.
  function docPlaceFixed(el, left, top) {
    el.style.left = `${Math.round(left)}px`;
    el.style.top = `${Math.round(top)}px`;
    const at = el.getBoundingClientRect();
    const dx = left - at.left;
    const dy = top - at.top;
    if (Math.abs(dx) > 0.5 || Math.abs(dy) > 0.5) {
      el.style.left = `${Math.round(left + dx)}px`;
      el.style.top = `${Math.round(top + dy)}px`;
    }
  }
  //: The gap the menu keeps from the word, and from every edge it is clamped to.
  const DOC_SUGGEST_GAP = 4;
  const DOC_SUGGEST_EDGE = 8;
  //: **The band the menu is allowed to occupy: the editor's own box first, the
  //: window second** (DOCUMENTS_PLAN 12 D4).
  //:
  //: Reported as "the popup edit suggestions menu screws upn the screen and make
  //: sit go out of bounds", and measured: a flagged word at the end of a long
  //: line sits at `left 1161` in a card whose right edge is `1255`, and clamping
  //: to the *window* put the menu at `1161..1401`, so 146 of its 240px hung past
  //: the card into the window's own gutter, pointing at a document it was no
  //: longer over. The window is not the frame this menu belongs to; the text is.
  //:
  //: Only when the card is actually wide enough to hold it: below that the band
  //: would be narrower than the menu and every placement inside it would be a
  //: lie, so a narrow window falls back to the viewport, which is the one frame
  //: that always exists.
  function docSuggestBand(width) {
    const band = {
      min: DOC_SUGGEST_EDGE,
      max: window.innerWidth - DOC_SUGGEST_EDGE,
    };
    const host = docCmView ? docCmView.dom.getBoundingClientRect() : docSurface()?.rect?.();
    if (host && host.right - host.left >= width + 2) {
      band.min = Math.max(band.min, host.left);
      band.max = Math.min(band.max, host.right);
    }
    return band;
  }
  function placeDocSuggest() {
    const menu = $("doc-suggest-menu");
    if (!menu || !docSuggestAnchor || menu.classList.contains("hidden")) return;
    //: Measured after it is visible, because a hidden element measures zero and
    //: a menu positioned against zero opens in the corner. And measured parked
    //: at the window's left edge, not wherever the last open left it: a fixed
    //: box with `left` and no `right` is shrink-to-fit against the room to its
    //: right, so a short menu left near the right edge and then filled with a
    //: long candidate measured 256px of its 316 at 390 wide and was placed
    //: from that, its right edge on the window's (`wordmenuwidth.js`).
    docPlaceFixed(menu, DOC_SUGGEST_EDGE, DOC_SUGGEST_EDGE);
    const width = menu.offsetWidth;
    const height = menu.offsetHeight;
    const band = docSuggestBand(width);

    //: Left edge against the word's left edge, which is where a menu about a word
    //: reads from. When that would cross the band's right edge the menu is
    //: *right-aligned to the word* instead of slid back along it: the two boxes
    //: then share an edge, which still reads as "this belongs to that word", and
    //: the menu ends up beside the word rather than hanging off the card.
    let left = docSuggestAnchor.left;
    if (left + width > band.max) left = (docSuggestAnchor.right ?? docSuggestAnchor.left) - width;
    left = Math.max(band.min, Math.min(left, band.max - width));

    //: Below the word, above it when there is no room below, and clamped to the
    //: window in both directions. The old version clamped the *top* only, so an
    //: anchor low in a short window flipped to a negative top, was pulled back to
    //: 8, and drew its bottom rows off the end of the screen.
    let top = docSuggestAnchor.bottom + DOC_SUGGEST_GAP;
    if (top + height > window.innerHeight - DOC_SUGGEST_EDGE) {
      const above = docSuggestAnchor.top - height - DOC_SUGGEST_GAP;
      top = above >= DOC_SUGGEST_EDGE ? above : top;
    }
    top = Math.max(
      DOC_SUGGEST_EDGE,
      Math.min(top, window.innerHeight - DOC_SUGGEST_EDGE - height)
    );

    docPlaceFixed(menu, left, top);
  }
  //: **A menu about a word goes where the word goes, or it goes away.** The
  //: anchor is copied at open time, so anything that moves the text under an
  //: open menu leaves it pointing at whatever has scrolled into that spot: the
  //: editor scrolled with the wheel, the window resized, the sidebar or the chat
  //: dock opened beside it. None of those reach the mousedown and input
  //: listeners that close this menu, which is why it could be left stranded.
  //:
  //: Re-measured rather than re-clamped: the stored rect is the stale thing, so
  //: placing it again would only move a wrong answer. The mark is found again
  //: from the finding the menu is open on, and when it has left the editor's
  //: visible box, or is no longer drawn at all, the menu closes, which is
  //: DOCUMENTS_PLAN 12 D4's rule ("a menu that points at a word that is off
  //: screen is a menu pointing at nothing") applied after the open rather than
  //: only during it.
  function docSuggestFollowAnchor(event) {
    const menu = $("doc-suggest-menu");
    if (!menu || menu.classList.contains("hidden") || !docSuggestOpenFor) return;
    //: The menu scrolls its own overflow, and that scroll reaches this listener
    //: in the capture phase like any other. Following the word because someone
    //: is reading the last row of the menu would be absurd.
    if (event && event.target instanceof Node && menu.contains(event.target)) return;
    const rect = docFindingAnchor(docSuggestOpenFor, null);
    const host = docCmView ? docCmView.dom.getBoundingClientRect() : docSurface()?.rect?.();
    if (!rect || (host && (rect.bottom <= host.top + 1 || rect.top >= host.bottom - 1))) {
      return closeDocSuggest();
    }
    docSuggestAnchor = {
      left: rect.left,
      right: rect.right ?? rect.left,
      top: rect.top,
      bottom: rect.bottom,
    };
    placeDocSuggest();
  }
  let docSuggestFollowFrame = 0;
  function docScheduleSuggestFollow() {
    if (docSuggestFollowFrame) return;
    docSuggestFollowFrame = requestAnimationFrame(() => {
      docSuggestFollowFrame = 0;
      docSuggestFollowAnchor(null);
    });
  }

  //: The file's surface: what other files call (L335).
  Object.assign(window, { renderDocTools, DOC_VARIANT_LABEL, docSpellingVariant, docVariantLookup, docDictionary, docDictionaryWrite, docDictionaryAdd, docProseIgnored, docProseKey, closeDocSuggest, DOC_SUGGEST_MAX, docMatchCase, docSuggestAlternatives, docFindingLine, docFindingIsPassage, docFindingAnswerRows, docSuggestAnswers, openDocSuggest, docTranslatePassage, docAiDiscussInChat, docAiReview, docLiftToViewport, docReturnFromViewport, docPlaceFixed, placeDocSuggest, docScheduleSuggestFollow });

  //: These lets keep their bare names for the other files as window accessors, so one store answers every reader and writer (L-documents-118).
  for (const [name, get, set] of [
    ["docVariantFor", () => docVariantFor, (value) => { docVariantFor = value; }],
    ["docSuggestOpenFor", () => docSuggestOpenFor, (value) => { docSuggestOpenFor = value; }],
    ["docSuggestAnchor", () => docSuggestAnchor, (value) => { docSuggestAnchor = value; }],
  ]) Object.defineProperty(window, name, { get, set, configurable: true });

  onViewportResize({ write: docSuggestFollowAnchor });

  //: Capture, because the scroll that matters is the editor's own and a scroll
  //: event does not bubble.
  window.addEventListener("scroll", docSuggestFollowAnchor, true);
})();
