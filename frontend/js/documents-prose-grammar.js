// documents-prose-grammar.js: grammar check worker, cache, link checks and the read aloud and prose tool extensions.
// Split out of documents-prose.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

const DOC_GRAMMAR_WORKER_URL = "/js/harper-worker.js";

//: Harper's lint kinds this app does not take (see above).
const DOC_GRAMMAR_SKIP_KINDS = new Set(["Spelling"]);

//: The quiet between keystrokes before a note box is checked. Longer than
//: the document's own pass because each ask costs the worker a whole lint.
const DOC_GRAMMAR_NOTE_DEBOUNCE_MS = 600;

let docGrammarWorker = null;

let docGrammarError = "";

//: The ask in flight: the next message's id, who waits for each answer, and the
//: text a grammar check is being asked about.
const docGrammarWire = { seq: 0, waiting: new Map(), asking: null };

//: The document's last answer: the text it was for and its findings.
let docGrammarCache = { text: null, findings: [] };

//: On unless the reader turned it off, and never once it has failed: a
//: binary that did not load will not load on the next keystroke either.
function docGrammarEnabled() {
  if (docGrammarError) return false;
  if (typeof Worker !== "function") return false;
  return !(typeof prefsCache === "object" && prefsCache && prefsCache.grammar_check === false);
}

function docGrammarFail(reason) {
  docGrammarError = reason || "the grammar checker did not load";
  console.warn("Grammar check off for this session:", docGrammarError);
  for (const resolve of docGrammarWire.waiting.values()) resolve(null);
  docGrammarWire.waiting.clear();
  if (docGrammarWorker) docGrammarWorker.terminate();
  docGrammarWorker = null;
}

//: The files the worker loads, in its own import order (harper-worker.js
//: names the two vendored modules; the binary is fetched by the second).
const DOC_GRAMMAR_FILES = [
  DOC_GRAMMAR_WORKER_URL,
  "/vendor/harper/BinaryModule-BmeyZWwZ.js",
  "/vendor/harper/slimBinary.js",
];

async function docGrammarWhy() {
  const found = [];
  if (typeof WebAssembly !== "object") found.push("this browser is too old to run it, so update it");
  for (const file of DOC_GRAMMAR_FILES) {
    try {
      //: `api()` throws on a refusal and carries its status, so a 404 here reads as one.
      const response = await api(file, { cache: "no-store", silent: true });
      const type = (response.headers.get("content-type") || "").split(";")[0].trim();
      if (!/javascript/i.test(type)) found.push(`${file} came as ${type || "no type"}, not JavaScript`);
    } catch (error) {
      found.push(error && error.status ? `${file} answered ${error.status}` : `${file} did not load: ${error && error.message ? error.message : error}`);
    }
  }
  return found.join("; ") || "every file it loads answered as JavaScript";
}

//: One lint of `text`, or null when there is no checker. `ignored` is the grammar
//: findings put away in this document (the worker keeps them dismissed, `ignore_lints`).
//: `early` is given Harper's lints the moment they are in, before LanguageTool
//: (which may be starting Java, 12.3 s cold) has answered. `stale`, when it says the text has
//: been typed past by the time Harper answers, keeps LanguageTool out of it (L342): its merge
//: splits and walks the whole text on whichever key the answer lands, for findings the pause
//: replaces anyway. Harper's lints come back alone.
function docGrammarAsk(text, early, stale) {
  const asked = docGrammarSend({ text, dialect: docSpellingVariant(text), ignored: docProseDismissed().filter((row) => row.rule === "grammar").map((row) => row.text), groupsOff: (prefsCache && prefsCache.prose_kinds_off) || [], bare: [...DOC_GRAMMAR_SKIP_KINDS] });
  //: LanguageTool, when installed (documents-languagetool.js), adds its findings.
  return asked.then((lints) => {
    if (early && lints !== null) early(lints);
    return stale && stale() ? lints : docSpell.languageTool(lints, text);
  });
}

//: One message to the worker and its answer, or null when there is no checker
//: (`reply` false: a message with no answer, the person's own words). The
//: worker is started here, on first use. Never rejects: a caller that has to
//: catch is a caller that one day will not.
function docGrammarSend(message, reply = true) {
  if (!docGrammarEnabled()) return Promise.resolve(null);
  if (!docGrammarWorker) {
    try {
      //: Stamped like every other local script, so a new release never
      //: runs last release's worker; the vendored files it imports are not,
      //: by the cache-busting rule for `vendor/`.
      const stamp = typeof lazyAssetStamp === "function" ? lazyAssetStamp(DOC_GRAMMAR_WORKER_URL) : "";
      docGrammarWorker = new Worker(`${DOC_GRAMMAR_WORKER_URL}${stamp}`, { type: "module" });
    } catch (error) {
      docGrammarFail(String(error && error.message ? error.message : error));
      return Promise.resolve(null);
    }
    docGrammarWorker.addEventListener("message", (event) => {
      const data = event.data || {};
      const resolve = docGrammarWire.waiting.get(data.id);
      if (!data.ok) return docGrammarFail(data.error);
      if (!resolve) return;
      docGrammarWire.waiting.delete(data.id);
      resolve(data.spell || data.lints || []);
    });
    //: A worker whose script fails to load says so here and nowhere else,
    //: and with no message: a module worker refused for its type, its CSP or
    //: a 404 on one of its imports fires a bare event (INBOX 804, the
    //: owner's Windows log said only "did not start"). So the reason is
    //: looked for: each file it loads, fetched the way the worker fetches it
    //: (through the service worker), with its status and type.
    docGrammarWorker.addEventListener("error", (event) => {
      event.preventDefault?.();
      if (event.message) return docGrammarFail(event.message);
      docGrammarWhy().then((why) => docGrammarFail(`the grammar worker did not start (${why})`));
    });
    //: Its first message is the person's own words (documents-spell.js).
    setTimeout(docSpell.ownWordsSend, 0);
  }
  if (!reply) {
    docGrammarWorker.postMessage(message);
    return Promise.resolve(null);
  }
  const id = ++docGrammarWire.seq;
  return new Promise((resolve) => {
    docGrammarWire.waiting.set(id, resolve);
    docGrammarWorker.postMessage({ ...message, id });
  });
}

//: Harper writes code in backticks and, now and then, a dash this app's copy
//: rule does not allow. Said in the app's own voice instead. The dash is
//: built from its code point so the no-dash lint still reads this file clean.
const DOC_GRAMMAR_DASH = new RegExp(`\\s*${String.fromCharCode(0x2014)}\\s*`, "g");

function docGrammarMessage(message) {
  return String(message || "")
    //: Harper's "The canonical dictionary spelling is `GitHub`." is its word list talking: said in plain words (L-documents-268).
    .replace(/^The canonical dictionary spelling is (title case: )?`([^`]+)`\.?$/, (_, kind, word) => `Usually written ${kind ? "in title case: " : ""}\u201c${word}\u201d.`)
    .replace(/`([^`]+)`/g, "“$1”")
    .replace(DOC_GRAMMAR_DASH, ": ")
    .trim();
}

//: **A wiki link is this app's syntax, not prose.** Harper reads markdown and
//: skips code, but `[[Another doc]]` is not markdown to it: "a [[Another
//: doc]] chip" came back as a redundancy ("Use another on its own") whose
//: only fix was "aNother", measured in the live view 2026-10-04. A lint that
//: touches a link or an embed (`![[...]]`) is dropped; one beside it is kept.
const DOC_GRAMMAR_WIKI = /!?\[\[[^\]\n]{1,99}\]\]/g;

function docGrammarOutside(text) {
  const spans = [];
  for (const match of String(text).matchAll(DOC_GRAMMAR_WIKI)) {
    spans.push([match.index, match.index + match[0].length]);
  }
  return (lint) => !spans.some(([from, to]) => lint.start < to && lint.end > from);
}

//: **The writer's switch for the words of a link** (Settings, Writing, "Check
//: link text"; the dictionary dialog). Off unless turned on: a link's label is
//: a name or a pasted title more often than a sentence (K11).
function docCheckLinkText() {
  return typeof prefsCache === "object" && prefsCache !== null && prefsCache.check_link_text === true;
}

//: Lines that are structure rather than sentences: a heading, a list item (also
//: a task) and a table row. A list item is a fragment by design, so the rules
//: that judge sentences (length, "does not start with a capital letter",
//: house-style nags) have nothing to say about one (K4b: a pasted list had its
//: lines underlined whole). A grammar error inside one is still an error.
const DOC_STRUCTURAL_LINE = /^[ \t]*(?:#{1,6}[ \t]|(?:[-*+]|\d+[.)])[ \t]|\|)[^\n]*/gm;

function docStructuralMask(text) {
  const mask = new Uint8Array(text.length);
  const pattern = new RegExp(DOC_STRUCTURAL_LINE.source, DOC_STRUCTURAL_LINE.flags);
  let match;
  while ((match = pattern.exec(text)) !== null) mask.fill(1, match.index, match.index + match[0].length);
  return mask;
}

//: The text with every structural line blanked to spaces, same length, so an
//: offset into it is an offset into the text.
function docStructuralBlank(text) {
  const pattern = new RegExp(DOC_STRUCTURAL_LINE.source, DOC_STRUCTURAL_LINE.flags);
  return text.replace(pattern, (line) => " ".repeat(line.length));
}

//: Harper kinds that judge a sentence, dropped inside a structural line.
const DOC_GRAMMAR_SENTENCE_KINDS = new Set(["Readability", "Style", "Formatting", "Miscellaneous"]);

//: A sentence that opens with a lower-case abbreviation is fine: "e.g. the".
const DOC_GRAMMAR_ABBREVIATION = /^(?:e\.g|i\.e|etc|vs|cf|approx|ca|resp)\b/i;

//: **The notebook's own words** (L-general-1009): the words in note titles and the tags are names the person
//: coined ("Tessellate", "kanban"), so a Typo lint on one is Harper not knowing them. A private note adds none.
//: Cached by the entry list and its length, so a new note is seen without a rebuild per lint.
function docNoteWords() {
  const list = typeof allEntries !== "undefined" && Array.isArray(allEntries) ? allEntries : [];
  const kept = docNoteWords.cache;
  if (kept && kept.list === list && kept.size === list.length) return kept.words;
  const words = new Set();
  for (const entry of list) {
    if (entry.is_private) continue;
    const text = `${noteNamePlain(entry.content, 120)} ${(entry.tags || []).join(" ")}`;
    for (const word of text.toLowerCase().match(/[a-z]{3,}/g) || []) words.add(word);
  }
  docNoteWords.cache = { list, size: list.length, words };
  return words;
}

//: Whether one of Harper's lints is worth showing. Each line is a class the
//: fixture measured, not a case (`tests/test_grammar_classes_1026.py`).
function docGrammarKeeps(lint, span, structural, text) {
  //: An identifier in prose: `docSurface`, `parse_document`, `getItems`.
  if (lint.kind === "Typo" && /[a-z][A-Z]|[_\d]/.test(span)) return false;
  //: A word this app already knows (its list, its extra words, the writer's
  //: dictionary) is not a typo whatever Harper's smaller list says:
  //: "draggable" was offered as "drag gable" (INBOX 1407). Before the first
  //: list loads `docWordKnown` says yes, which drops these too; Harper's
  //: Typo lints come back with the next pass.
  if (lint.kind === "Typo" && /^[A-Za-z]+$/.test(span) && docWordKnown(span)) return false;
  //: A word the person added to the dictionary is theirs (INBOX 1731), in the
  //: kinds that judge a word and not a sentence.
  if (lint.kind === "Typo" && /^[A-Za-z]{3,}$/.test(span) && docNoteWords().has(span.toLowerCase())) return false;
  if (["Spelling", "Typo", "Regionalism"].includes(lint.kind) && /^[A-Za-z']+$/.test(span) && docDictionary().has(span.toLowerCase())) return false;
  const message = String(lint.message || "");
  //: A file name's extension is not a new sentence: "start.bat", "run.bat.".
  if (/does not start with a capital letter/i.test(message) && /[A-Za-z0-9]\./.test(text.slice(Math.max(0, lint.start - 2), lint.start))) {
    return false;
  }
  //: A dotfile after a space (" .gitignore") reads to Harper as the end of a
  //: sentence with a stray space.
  if (/unnecessary space/i.test(message) && /^\.[A-Za-z0-9]/.test(text.slice(lint.end))) return false;
  //: **Two Harper guesses that read a phrase as a different part of speech**
  //: (audit 1102 DX19). "it's colour coded" is a contraction before a compound
  //: adjective, not a possessive. "Callout kinds" or "Backup files" is a noun
  //: starting a sentence, not a phrasal verb: the verb has an object next, a
  //: determiner or a pronoun ("Callout the problem"), and that one stays.
  if (/possessive pronoun/i.test(message) && /^[ \t]+[A-Za-z]+[ -](?:coded|blind|themed|based|aware|safe|friendly|proof|ready)\b/i.test(text.slice(lint.end))) return false;
  if (/phrasal verb, not a compound noun/i.test(message) && !/^[ \t]+(?:the|an?|this|that|these|those|it|them|him|her|us|me|my|your|our|their|his|its|any|each|every|all|some|to|for|in|on|at|with|by|and|or)\b/i.test(text.slice(lint.end))) return false;
  //: "These words would go better together" asks to join a tech term
  //: ("cron job" to "cronjob"); a style nag, and the writer's term is theirs.
  if (/go better together/i.test(message)) return false;
  //: Harper's "use too" for "to": right when "to" ends the clause ("me to,"),
  //: wrong when a word follows it ("back to normal", "back to the start").
  if (/use\W+too\b/i.test(message) && /^to$/i.test(span) && /^[ \t]*[A-Za-z0-9]/.test(text.slice(lint.end))) return false;
  //: "Sam" is not S.A.M.: the dictionary lists some names as all-caps words.
  if (/all-caps/i.test(message) && /^[A-Z][a-z]/.test(span)) return false;
  if (/does not start with a capital letter/i.test(message)) {
    if (structural || DOC_GRAMMAR_ABBREVIATION.test(span)) return false;
  }
  if (structural && DOC_GRAMMAR_SENTENCE_KINDS.has(lint.kind)) return false;
  return true;
}

//: **Slips Harper's rules pass** (audit b2: none of them raised a thing). Each needs the words around it,
//: so that "sent it to many people" and "between him and I will not" are left alone.
function docGrammarSlips(text) {
  //: Inside the function: one name in the shared scope, not two.
  const slips = [
    [/\b(?:is|was|are|were|it's|that's|far|way) (to)(?= (?:late|much|many)\b(?!-))/gi, "too", "“Too” means more than enough."],
    [/(?<!\bcare )\b(less)(?= (?:people|things|items|notes|words|meetings|options|errors|steps|cars|pages|files)\b)/gi, "fewer", "Use “fewer” for things you can count."],
    [/\bbetween (?:you|him|her|them|us) and (I)\b(?![’']| (?:am|will|would|can|could|should|think|was|have|had|do|did|know|want|need|believe|guess|feel)\b)/gi, "me", "Use “me” after “between”."],
  ];
  return slips.flatMap(([pattern, word, message]) =>
    [...text.matchAll(pattern)].map((hit) => {
      const start = hit.index + hit[0].lastIndexOf(hit[1]);
      const option = /^[A-Z][a-z]/.test(hit[1]) ? word[0].toUpperCase() + word.slice(1) : word;
      return { kind: "WordChoice", start, end: start + hit[1].length, message, suggestions: [{ kind: "ReplaceWith", text: option }] };
    }));
}

//: Harper's lints as this app's findings. `replacement` stays null on
//: purpose: "Fix all" applies without asking, and a grammar suggestion is a
//: judgement, so it is always offered and never applied in bulk.
//:
//: The skip mask is applied here, not by each caller, so the document and the
//: note boxes drop the same things: a lint that starts in code, an address, a
//: path, an email, a unit after a number, or (unless "Check link text" is on)
//: the words of a link.
function docGrammarFindings(lints, text) {
  const out = [];
  const outside = docGrammarOutside(text);
  const skip = docProseSkipMask(text);
  const structure = docStructuralMask(text);
  for (const lint of [...(lints || []), ...docGrammarSlips(text)]) {
    if (DOC_GRAMMAR_SKIP_KINDS.has(lint.kind)) continue;
    if (!(lint.end > lint.start) || lint.end > text.length) continue;
    if (!outside(lint) || skip[lint.start] === 1) continue;
    const span = text.slice(lint.start, lint.end);
    if (!docGrammarKeeps(lint, span, structure[lint.start] === 1, text)) continue;
    const alternatives = [];
    for (const suggestion of lint.suggestions || []) {
      const option = suggestion.kind === "InsertAfter" ? span + suggestion.text : suggestion.text;
      if (option !== span && !alternatives.includes(option)) alternatives.push(option);
    }
    out.push({
      rule: "grammar",
      source: "harper",
      harperKind: lint.kind,
      message: docGrammarMessage(lint.message),
      start: lint.start,
      end: lint.end,
      text: span,
      replacement: null,
      alternatives,
    });
  }
  return out;
}

//: **Last answer, moved with the edits since.** A check is ~100 ms behind the
//: text, so between a keystroke and its answer the old findings are carried
//: across rather than dropped: everything before the first changed character
//: keeps its offset, everything after the last one moves by the length
//: difference, and anything the edit touched is let go. Without this every
//: grammar underline would blink out on each keystroke and back a beat later.
function docProseRemap(findings, from, to) {
  if (from === to) return findings;
  let head = 0;
  const limit = Math.min(from.length, to.length);
  while (head < limit && from.charCodeAt(head) === to.charCodeAt(head)) head += 1;
  let tail = 0;
  while (
    tail < limit - head &&
    from.charCodeAt(from.length - 1 - tail) === to.charCodeAt(to.length - 1 - tail)
  ) {
    tail += 1;
  }
  const shift = to.length - from.length;
  const cut = from.length - tail;
  const out = [];
  for (const finding of findings) {
    if (finding.end <= head) out.push(finding);
    else if (finding.start >= cut) out.push({ ...finding, start: finding.start + shift, end: finding.end + shift });
  }
  return out;
}

//: Ask for the document's text unless it is already asked for or answered.
//: One ask in flight: the answer to a stale ask repaints and the repaint asks
//: again, so a burst of typing costs one lint per pause, not one per key.
//: Nothing to check is no reason to start the checker (audit 2026-10-05,
//: FE-03): the load-time paint of an empty editor started the worker and
//: compiled the 15.9 MB grammar WASM on every first Library visit. It starts
//: on the first document opened (or typed into) with grammar on.
function docGrammarRequest(text) {
  if (!text || !text.trim()) return;
  if (!docGrammarEnabled() || docGrammarWire.asking !== null || (docGrammarCache.text === text && docGrammarCache.linkText === docCheckLinkText() && !docGrammarCache.partial)) return;
  docGrammarWire.asking = text;
  const asked = performance.now();
  //: **Findings worked out when first read** (L342): an answer that lands
  //: while keys keep coming is read only at the pause, and working it out
  //: on arrival put a whole-document pass (4.3 ms at 4x CPU) on a key.
  //: `partial`: Harper's alone, so the same text is asked again (typed past, then typed back).
  const cached = (lints, partial) => {
    let findings = null;
    return { text, linkText: docCheckLinkText(), partial, get findings() { return findings || (findings = docGrammarFindings(lints, text)); } };
  };
  const typedPast = () => (docProse.typedAt || 0) > asked;
  //: Harper's findings are drawn at once; the merged ones replace them.
  const early = (first) => {
    docGrammarCache = cached(first, true);
    if (!typedPast()) renderDocProse(true);
  };
  docGrammarAsk(text, early, typedPast).then((lints) => {
    docGrammarWire.asking = null;
    //: **Typed into since the ask: the pause will draw it** (DX1). Repainting
    //: here asked again, so while keys kept coming every answer started a
    //: prose pass of its own (37 passes in 60 keys at 4x CPU).
    const typed = typedPast();
    if (lints === null) return typed ? undefined : renderDocProse(true);
    docGrammarCache = cached(lints, typed);
    if (!typed) renderDocProse(true);
  });
}

// --- link offers (DOCUMENTS_PLAN VC5) ---------------------------------------
//
// Where the text names another note or document, the server (`link_offers.py`,
// the vendored FlashText) answers the first mention of each; the offer is a
// finding like any other, with the `[[link]]` as its one answer. It is never
// applied by "Fix all": a link is the writer's choice, not a correction.
//: The quiet before the text is sent: one ask per pause, not one per key. A
//: sentence or a line just ended is the natural place to ask (700 ms); in the
//: middle of one the writer is still going, so it waits 2 s (perf 1031 row 23,
//: DC12: one typed line sent three POSTs, one per 700 ms pause).
const DOC_LINK_OFFER_QUIET_MS = 700;

const DOC_LINK_OFFER_MIDWAY_MS = 2000;

//: Only the tail is read: the text can be 400,000 characters.
function docLinkOfferQuiet(text) {
  const tail = text.slice(-40);
  return /[.!?]\s*$/.test(tail) || /\n\s*$/.test(tail) ? DOC_LINK_OFFER_QUIET_MS : DOC_LINK_OFFER_MIDWAY_MS;
}

//: The server's own cap on the text it will scan.
const DOC_LINK_OFFER_MAX_CHARS = 400000;

//: The last answer, for the document and text it was for. `timer` is the
//: pending ask; a newer keystroke replaces it.
const DOC_LINK_OFFERS = { doc: null, text: null, findings: [], asking: null, timer: 0 };

//: The switch (Settings, Writing; the dictionary dialog) and the names the
//: writer put away for good. On unless turned off, like the grammar check.
function docLinkOfferEnabled() {
  return !(typeof prefsCache === "object" && prefsCache && prefsCache.link_offers === false);
}

function docLinkOfferIgnoredNames() {
  const kept = typeof prefsCache === "object" && prefsCache ? prefsCache.link_offer_ignored : null;
  return new Set((Array.isArray(kept) ? kept : []).map((name) => String(name).toLowerCase()));
}

//: "Not this name, ever": kept on the notebook, because an offer to link a
//: common word is wrong in every document, not only this one. Settings, Writing
//: lists how many are kept and lets them all come back. Undo puts it back.
async function docLinkOfferIgnore(name) {
  const clean = String(name || "").trim();
  if (!clean) return;
  const save = async (names) => {
    prefsCache = await apiJson("/preferences", {
      method: "PUT",
      noHistory: true,
      body: JSON.stringify({ link_offer_ignored: names }),
    }).catch(() => prefsCache);
    renderDocProse();
    if (typeof renderDocProsePanel === "function") renderDocProsePanel();
  };
  const before = [...docLinkOfferIgnoredNames()];
  const lower = clean.toLowerCase();
  if (before.includes(lower)) return;
  await save([...before, lower]);
  offerUndo(
    `No more link offers for “${clean}”`,
    `Link offers for “${clean}” are off.`,
    () => save(before),
    () => save([...before, lower])
  );
}

function docLinkOfferFindings(offers) {
  return offers.map((offer) => ({
    rule: "link-offer",
    source: "notes",
    name: offer.name,
    message: `This names the ${offer.kind} “${offer.name}”. Turn it into a link`,
    start: offer.start,
    end: offer.end,
    text: offer.text,
    replacement: offer.link,
    alternatives: [],
  }));
}

async function docLinkOfferAsk(text, docId) {
  const state = DOC_LINK_OFFERS;
  state.asking = text;
  let body = null;
  try {
    const response = await api("/documents/link-offers", {
      method: "POST",
      body: JSON.stringify({ text, document_id: docId }),
      silent: true,
      readOnly: true,
    });
    body = await response.json();
  } catch (error) {
    body = null;
  }
  state.asking = null;
  if (!body || !Array.isArray(body.offers)) return;
  state.doc = docId;
  state.text = text;
  state.findings = docLinkOfferFindings(body.offers);
  renderDocProse(true);
}

//: Ask once the writer pauses, unless this text is already answered or on its
//: way. Nothing to scan is no reason to ask.
function docLinkOfferRequest(text) {
  const state = DOC_LINK_OFFERS;
  const docId = currentDoc && currentDoc.id ? currentDoc.id : null;
  if (!docLinkOfferEnabled()) return;
  if (!text || !text.trim() || text.length > DOC_LINK_OFFER_MAX_CHARS) return;
  if (state.asking === text || (state.text === text && state.doc === docId)) return;
  clearTimeout(state.timer);
  state.timer = setTimeout(() => docLinkOfferAsk(text, docId), docLinkOfferQuiet(text));
}

//: The last answer moved with the edits since, and only for the document it
//: was asked about.
function docLinkOfferCurrent(text) {
  const state = DOC_LINK_OFFERS;
  const docId = currentDoc && currentDoc.id ? currentDoc.id : null;
  if (!docLinkOfferEnabled() || state.text === null || state.doc !== docId) return [];
  const ignored = docLinkOfferIgnoredNames();
  return docProseRemap(state.findings, state.text, text).filter(
    (finding) => !ignored.has(String(finding.name || "").toLowerCase())
  );
}

//: The findings the prose tools add, merged into the rules' own list. A span
//: a rule already holds keeps the rule's finding: the rule is the one with a
//: dictionary and an "always correct" behind it.
function docProseExtras(text, found) {
  const extra = [];
  if (docGrammarEnabled() && docProse.langOf(text) === "en") {
    docGrammarRequest(text);
    if (docGrammarCache.text !== null) {
      extra.push(...docProseRemap(docGrammarCache.findings, docGrammarCache.text, text));
    }
  }
  //: Accessibility is about the document's structure rather than its words,
  //: so it neither yields to a rule's finding on the same span nor is
  //: skipped where a link's address or a tag starts: that is where it looks.
  const access = docAccessFindings(text).filter((finding) => !docProseIgnored.has(docProseKey(finding)));
  docLinkOfferRequest(text);
  const offered = docLinkOfferCurrent(text);
  if (!extra.length && !access.length && !offered.length) return found;
  const skip = docProseSkipMask(text);
  const offers = offered.filter(
    (finding) =>
      skip[finding.start] !== 1 &&
      text.slice(finding.start, finding.end) === finding.text &&
      !docProseIgnored.has(docProseKey(finding))
  );
  const taken = found.filter((finding) => !DOC_FINDING_SKIP.has(finding.rule));
  //: A note's name is often a proper noun the dictionary has never seen: the
  //: offer to link it replaces the "likely typo" on the same span.
  const named = (finding) => offers.some((offer) => offer.start <= finding.start && finding.end <= offer.end);
  const merged = found.filter((finding) => finding.rule !== "spelling" || !named(finding)).concat(access, offers);
  for (const finding of extra) {
    if (skip[finding.start] === 1) continue;
    if (text.slice(finding.start, finding.end) !== finding.text) continue;
    //: A word the spelling rule had and Ignore put away does not come back as grammar (blind test 2026-12-23: "alot").
    if (docProseIgnored.has(docProseKey(finding)) || docProseIgnored.has(docProseKey({ ...finding, rule: "spelling" }))) continue;
    if (taken.some((rule) => rule.start < finding.end && finding.start < rule.end)) continue;
    merged.push(finding);
  }
  return merged.sort((a, b) => a.start - b.start);
}

let noteGrammarEffect = null;

function noteGrammarPlugin(CM) {
  const { Decoration, ViewPlugin } = CM.view;
  if (!noteGrammarEffect) noteGrammarEffect = CM.state.StateEffect.define();
  const effect = noteGrammarEffect;

  function build(view, findings) {
    const text = docStr(view.state.doc);
    const ranges = [];
    findings.forEach((finding, index) => {
      if (text.slice(finding.start, finding.end) !== finding.text) return;
      ranges.push(
        Decoration.mark({
          class: "cm-finding cm-finding-grammar",
          attributes: { "data-note-grammar": String(index), title: finding.message },
        }).range(finding.start, finding.end)
      );
    });
    return Decoration.set(ranges, true);
  }

  return ViewPlugin.fromClass(
    class {
      constructor(view) {
        this.view = view;
        this.findings = [];
        this.checked = null;
        this.timer = 0;
        this.decorations = Decoration.none;
        this.schedule();
      }
      schedule() {
        clearTimeout(this.timer);
        if (!docGrammarEnabled()) return;
        this.timer = setTimeout(() => this.check(), DOC_GRAMMAR_NOTE_DEBOUNCE_MS);
      }
      check() {
        const text = docStr(this.view.state.doc);
        if (!text.trim() || text === this.checked) return;
        //: Harper's findings are drawn first (`early`), LanguageTool's join and replace them.
        const draw = (lints, final) => {
          if (lints === null || this.destroyed) return;
          if (docStr(this.view.state.doc) !== text) return final ? this.schedule() : undefined;
          const skip = docProseSkipMask(text);
          if (final) this.checked = text;
          this.findings = docGrammarFindings(lints, text).filter((finding) => skip[finding.start] !== 1);
          this.view.dispatch({ effects: effect.of(null) });
        };
        docGrammarAsk(text, (first) => draw(first, false)).then((lints) => draw(lints, true));
      }
      update(update) {
        if (update.docChanged) {
          const before = docStr(update.startState.doc);
          this.findings = docProseRemap(this.findings, before, docStr(update.state.doc));
          this.schedule();
        }
        const told = update.transactions.some((tr) => tr.effects.some((e) => e.is(effect)));
        if (update.docChanged || told) this.decorations = build(update.view, this.findings);
      }
      destroy() {
        this.destroyed = true;
        clearTimeout(this.timer);
      }
    },
    {
      decorations: (plugin) => plugin.decorations,
      eventHandlers: {
        mousedown(event, view) {
          const mark = event.target instanceof Element && event.target.closest("[data-note-grammar]");
          if (!mark || event.button !== 0) return false;
          const finding = this.findings[Number(mark.getAttribute("data-note-grammar"))];
          if (!finding) return false;
          event.preventDefault();
          noteGrammarMenu(view, this, finding, event.clientX, event.clientY);
          return true;
        },
      },
    }
  );
}

//: The answers to one grammar finding in a note: each suggestion as a row,
//: then "Ignore". Recomputed against the text as it is at the press, for the
//: reason `docProseFix` gives.
function noteGrammarMenu(view, plugin, finding, x, y) {
  if (typeof openMenuAtPoint !== "function") return;
  //: A note box is a CodeMirror view; the chat box and the Ask box (composer-lint.js) hand a `noteHost`
  //: of the same three moves instead, so one popover serves a textarea as well as the editor.
  const host = view.noteHost || {
    text: () => docStr(view.state.doc),
    replace: (option) => {
      view.dispatch({ changes: { from: finding.start, to: finding.end, insert: option } });
      view.focus();
    },
    refresh: () => view.dispatch({ effects: noteGrammarEffect.of(null) }),
  };
  const apply = (option) => {
    if (host.text().slice(finding.start, finding.end) !== finding.text) {
      return toast("That text has changed since it was checked.", "info");
    }
    host.replace(option, finding);
  };
  const items = finding.alternatives.slice(0, DOC_SUGGEST_MAX).map((option) => ({
    group: "fix",
    label: option === "" ? `ph:eraser Remove “${finding.text}”` : option,
    title: finding.message,
    run: () => apply(option),
  }));
  if (!items.length) {
    items.push({ group: "fix", label: `ph:info ${finding.message}`, disabled: true, run: () => {} });
  }
  //: **Beside "Ignore this one"** (INBOX 1731): a word Harper does not know
  //: can be added to the notebook's dictionary, which is the Settings
  //: preference the document editor already reads, so one add answers both.
  const word = /^[A-Za-z]+(?:'[A-Za-z]+)*$/.test(finding.text) && (["Spelling", "Typo", "Regionalism"].includes(finding.harperKind) || /negative word/i.test(finding.message));
  if (word) {
    const add = docSpell.dictionaryRow(finding.text);
    items.push({
      group: "ignore",
      label: add.label,
      title: add.title,
      run: () => {
        plugin.findings = plugin.findings.filter((other) => other.text.toLowerCase() !== finding.text.toLowerCase());
        host.refresh();
        add.run();
      },
    });
  }
  items.push({
    group: "ignore",
    label: "ph:eye-slash Ignore this one",
    run: () => {
      plugin.findings = plugin.findings.filter((other) => other !== finding);
      host.refresh();
    },
  });
  //: The box the menu is over: focus goes back to it, and Ctrl+F still finds there (L-documents-9300).
  openMenuAtPoint(items, finding.message, x, y, view.contentDOM || host.el);
}
//: The highlight, and the queue kept in step with typing while it reads: the
//: sentences still to come are moved through each edit, so reading carries
//: on over the words as they now are.
function docReadAloudExtension(CM) {
  const { Decoration, EditorView } = CM.view;
  if (!docReadAloudEffect) docReadAloudEffect = CM.state.StateEffect.define();
  const effect = docReadAloudEffect;
  const field = CM.state.StateField.define({
    create: () => Decoration.none,
    update(deco, tr) {
      let next = deco.map(tr.changes);
      for (const e of tr.effects) {
        if (!e.is(effect)) continue;
        next = e.value && e.value.to > e.value.from
          ? Decoration.set([Decoration.mark({ class: "cm-read-aloud" }).range(e.value.from, e.value.to)])
          : Decoration.none;
      }
      return next;
    },
    provide: (f) => EditorView.decorations.from(f),
  });
  return [
    field,
    EditorView.updateListener.of((update) => {
      if (!update.docChanged || !docReadAloud) return;
      //: Sentences of another text (`setState` maps nothing): `mapPos` throws past its end (L-general-1122).
      if (docReadAloud.queue.some((sentence) => sentence.to > update.changes.length)) {
        docReadAloud.queue = [];
        setTimeout(docReadAloudStop);
        return;
      }
      for (const sentence of docReadAloud.queue) {
        sentence.from = update.changes.mapPos(sentence.from, 1);
        sentence.to = update.changes.mapPos(sentence.to, -1);
      }
    }),
    CM.state.Prec.high(
      CM.view.keymap.of([{ key: "Escape", run: () => (docReadAloud ? (docReadAloudStop(), true) : false) }])
    ),
  ];
}

$("doc-read-aloud")?.addEventListener("click", () => {
  const menu = $("doc-dock-menu");
  if (menu) menu.open = false;
  if (docReadAloud) docReadAloudStop();
  else docReadAloudStart();
});

$("doc-read-stop")?.addEventListener("click", () => docReadAloudStop());

//: Leaving the page stops the voice: speech outlives the tab otherwise.
window.addEventListener("pagehide", () => docReadAloudStop());

//: One hook in `docCmExtensions` for every tool in this region.
function docProseToolExtensions(CM) {
  //: Autofill's pairs, smart punctuation and ghost text (the section after
  //: this region).
  return [docSuggestExtensions(CM), docReadAloudExtension(CM), docProseFillExtensions(CM)];
}
// PROSE-TOOLS-END
