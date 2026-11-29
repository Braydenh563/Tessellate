// documents-prose.js: the prose tools (split out of documents.js on
// 2026-09-24).
//
// What is here: the PROSE-TOOLS region as it stood in documents.js, whole
// and verbatim: grammar (Harper, in the documents editor and in the note
// boxes), suggestion mode (DOC-SUGGEST), the accessibility check and read
// aloud, plus `docProseToolExtensions`, the one hook `docCmExtensions` calls
// for all of them. The rules they sit beside (the prose check, the status
// bar, the dictionary, the finding shapes) stayed in documents.js: they are
// shared with the code side and the note surfaces.
//
// **Loaded in the Library bundle, before documents.js**, for the same reason
// documents-code.js is (see its header): this file's top level reads nothing
// from documents.js, and documents.js's top-level wiring names functions
// defined here, so listing this file first means they exist before any of
// that wiring can run.

// PROSE-TOOLS-BEGIN
// =============================================================================
// Prose tools: grammar, accessibility (INBOX 401 and 404, prose side)
// =============================================================================
//
// The rules above read the shape of the text. What they cannot do, by their
// own header's admission, is grammar: its/it's, agreement, "a apple". Harper
// (Automattic, Apache-2.0, vendored in `frontend/vendor/harper/`) can, on this
// machine, in a worker (`harper-worker.js`), with no model and no network.
//
// **Measured before it was wired** (`scratchpad/ui-sweeps/p2-harper.js`):
// nothing of it is fetched at boot, so the boot budget (WORLD_CLASS_PLAN H7)
// does not move and it is not an install-it-yourself extra; the first check
// costs 1.75 s cold (fetch plus compile of the 15.9 MB binary, off the main
// thread) and every check after that about 100 ms for 1,400 words, in the
// worker. So it loads on the first prose document or note box that asks, and
// the editor never waits for it: until it answers, the rule findings stand on
// their own, exactly as they did before it existed.
//
// **Spelling stays with the dictionary.** Harper has its own spelling lints,
// and they are dropped: this app's dictionary is the one the reader can add
// to, and two checkers disagreeing about one word is the fastest way to teach
// a writer to ignore both.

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
  if (typeof WebAssembly !== "object") found.push("this browser has no WebAssembly");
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
  for (const lint of lints || []) {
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
    if (docProseIgnored.has(docProseKey(finding))) continue;
    if (taken.some((rule) => rule.start < finding.end && finding.start < rule.end)) continue;
    merged.push(finding);
  }
  return merged.sort((a, b) => a.start - b.start);
}

// --- grammar in the note boxes ------------------------------------------------
//
// The note editors have no findings plugin (see `noteSurfaceExtensions`): the
// document's list is at the document's offsets. This is the note's own, one
// list per view, checked by the same worker and drawn in the same underline.
// A press on one opens its answers at the pointer through `openMenuAtPoint`.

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
  openMenuAtPoint(items, finding.message, x, y);
}

// --- suggestion mode (tracked changes, INBOX 404) ------------------------------
//
// **Stored in the text, as CriticMarkup.** `{++inserted++}` and
// `{--deleted--}` are a published plain-text convention (MultiMarkdown,
// Obsidian and iA Writer read it), and the document's comments already live
// in the text the same way (`%%remark%%`, DOC-COMMENT). So a suggestion is
// saved, versioned, diffed, synced and exported with the document by every
// path that already carries its text, with no field and no migration, and a
// .md download still says what was suggested to anything that reads it. The
// alternative, offsets in a side table, has to be moved through every edit
// by every writer (autosave, restore, the AI, a formatting button), and the
// first writer that forgets moves every mark onto the wrong words.
//
// What is tracked: typing, deleting, pasting and dropping while the mode is
// on. What is not: edits a command makes (a formatting button, a fix from
// the word menu, the AI), which say so by not carrying a user event.
//
// The model between the two markers is pure string work, so
// `tests/test_prose_tools.py` runs it in node.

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

// --- the accessibility check (INBOX 404) ----------------------------------------
//
// Three things a screen reader user meets in a document and a sighted writer
// never sees: a heading level skipped (the outline a screen reader navigates
// by has a hole in it), an image with no description (it is read as its file
// name), and a link whose text means nothing out of context ("click here",
// read in a list of links). Each is a finding in the suggestions panel under
// Accessibility, with the same underline, menu and "Ignore" as the rest.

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

// --- read aloud (INBOX 404) -----------------------------------------------------
//
// The browser's own `speechSynthesis`, with the voices the operating system
// already has: nothing to download and nothing leaves the machine, so it is
// offline by construction. One sentence per utterance, for two reasons: the
// sentence being spoken can be highlighted (an utterance has no reliable
// "where am I" for markdown the voice never sees), and Chromium cuts a long
// utterance off after about fifteen seconds with no event, which a sentence
// never reaches. Voices marked `localService` are preferred: Chrome also
// lists network voices, and a network voice is exactly what this app does
// not use.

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
    toast(`Reading stopped: ${event.error || "the voice did not answer"}.`, "info");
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
    toast(`Reading stopped: ${error && error.message ? error.message : "the voice did not answer"}.`, true);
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

// =============================================================================
// Autofill for prose (the owner, 2026-09-24)
// =============================================================================
//
// "I want cool features for autofill and easy life stuff in the documents
// editor like if I type lorem and press enter or a popup that appears, then it
// will autofill the lorem ipsum filler text and stuff."
//
// The code side already had this (Emmet, snippets, the list and its ghost text
// in documents-code.js). Prose had word suggestions and nothing that *made*
// text. What is added, all offered through the one popup prose already had
// (`#doc-complete-list`, `renderDocComplete` in documents.js), so there is
// still one list at the caret, never two:
//
// - **Expansions**: `lorem` (a paragraph), `lorem20` (twenty words),
//   `table 3x4` (three columns, four rows; `/table 3x4` too), and, on a line of
//   their own, `today`, `date`, `now`, `time`, `iso`, the task word, `callout`, `hr`,
//   `toc` (the headings as links) and `sig` (the name from Settings). Tab or
//   Enter takes the chosen row; its first line is drawn after the caret in
//   muted ink first, as the code side's ghost text is.
// - **`:emoji:` shortcodes**: a colon and two letters open the list with the
//   glyphs, which is the picker.
// - **Pairs as you type**: `**`, `_`, backticks and brackets close themselves,
//   step over their closer and wrap a selection; Backspace in an empty pair
//   takes both halves.
// - **Smart quotes and dashes**, off unless switched on in Settings,
//   Preferences (the app's own no-em-dash rule is about the app's copy, not the
//   writer's).
//
// **Why a bare word only counts on a line of its own.** `now`, `date`, the task word
// and `hr` are words people write. Offered after any occurrence, Enter at the
// end of "I will do it now" would stamp a time into the sentence. A line that
// is nothing but `now` is somebody asking. `lorem` and the shortcodes are not
// words anyone writes by accident, so they count anywhere.
//
// List continuation on Enter and outdent on an empty item were already there:
// the markdown package's own keymap (`insertNewlineContinueMarkup`,
// `deleteMarkupBackward`), which `markdown()` installs by default. Measured,
// not rebuilt (`scratchpad/ui-sweeps/proseautofill.js`).
//
// The pure half is the region below: `tests/test_prose_autofill.py` runs it in
// node and holds every expansion to the exact text it must produce.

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
  let m = /(^|[\s(])(:([a-z0-9_+-]{2,}))$/i.exec(before);
  if (m) return { kind: "emoji", start: before.length - m[2].length, query: m[3] };
  m = /(^|\s)(lorem(\d{0,4}))$/.exec(before);
  if (m) return { kind: "lorem", start: before.length - m[2].length, count: Number(m[3]) || 0, token: m[2] };
  if (!after.trim()) {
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
//: model with another sigil. Read view turns them into footnotes (`citeFootnotes`), so the numbers follow the order
//: of first use and the list at the end renumbers itself when a paragraph moves. Properties of `docPairInput`, not
//: globals (the scope ratchet).
docPairInput.citeKey = (source, taken) => {
  const text = String(source || "").trim();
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

//: The text with each defined citation written as a footnote, which the renderer already numbers and lists.
//: A key with no definition stays as typed, and fenced code is left alone.
docPairInput.citeFootnotes = (text) => {
  const keys = docPairInput.citeKeys(text);
  if (!keys.length) return text;
  let fenced = false;
  return String(text)
    .split("\n")
    .map((line) => {
      if (/^\s*(```|~~~)/.test(line)) fenced = !fenced;
      if (fenced) return line;
      return line.replace(/\[@([^\]\s]{1,40})\]/g, (whole, key) => (keys.includes(key) ? `[^${key}]` : whole));
    })
    .join("\n");
};

//: What the box holds once a source is cited at the caret: the reference there, the definition at the foot (a
//: source cited before keeps its key). Returns the new value and where the caret goes.
docPairInput.citeInsert = (value, start, end, source) => {
  const wanted = docPairInput.citeText(source);
  const keys = docPairInput.citeKeys(value);
  const known = keys.find((key) => value.split("\n").includes(`[@${key}]: ${wanted}`));
  const key = known || docPairInput.citeKey(source, keys);
  const mark = `[@${key}]`;
  let next = value.slice(0, start) + mark + value.slice(end);
  if (!known) {
    const gap = keys.length ? "\n" : "\n\n";
    next = `${next.replace(/\s+$/, "")}${gap}${mark}: ${wanted}\n`;
  }
  return { value: next, caret: start + mark.length };
};

//: A note cited by its title: `[[title]]`, which Read draws as a link to the note. Brackets, the alias bar and line
//: breaks cannot sit inside the pair, so they go; nothing left means nothing to cite.
docPairInput.citeNote = (title) => {
  const name = String(title || "").replace(/[[\]|]/g, "").replace(/\s+/g, " ").trim();
  return name ? `[[${name}]]` : "";
};

//: What the picker lists for the typed words: the notes (not drafts, deleted or private ones) whose name holds them,
//: each as its `[[title]]` source, then what was typed as it stands (an address, or words for a book). `nameOf` is the
//: note's name where the app has one (`noteNamePlain`); the title, else the first line, is the fallback.
docPairInput.citeChoices = (entries, term, nameOf = null) => {
  const typed = String(term || "").trim();
  const needle = typed.toLowerCase();
  const name = (entry) =>
    String(entry.title || (nameOf ? nameOf(entry.content) : String(entry.content || "").split("\n").find((l) => l.trim()) || ""))
      .replace(/^[#>\s]+/, "")
      .trim();
  const picks = [];
  for (const entry of entries || []) {
    if (entry.is_draft || entry.is_deleted || entry.is_private || entry.is_board) continue;
    const label = name(entry);
    const source = docPairInput.citeNote(label);
    if (!source || (needle && !label.toLowerCase().includes(needle))) continue;
    picks.push({ label, source, entry });
    if (picks.length === 40) break;
  }
  return typed ? [...picks, { label: typed, source: typed, entry: null }] : picks;
};
// DOC-CITE-END

//: The Cite row's picker, on the app's picker recipe (`pickerDialog`): the notes whose name holds the words, then the
//: words themselves as the source, so an address or a book is one Enter away. Resolves with the source text, or null.
docPairInput.citePick = () =>
  new Promise((resolve) => {
    const shell = pickerDialog({ title: "Cite a source", placeholder: "Search your notes, or type an address…", searchLabel: "Cite a note, an address or a title" });
    const box = pickerListbox(shell, "Sources");
    const paint = () => {
      const term = shell.search.value.trim();
      const items = docPairInput.citeChoices(allEntries, term, noteNamePlain).map((choice) => ({
        icon: choice.entry ? "ph:note" : /^https?:\/\//i.test(choice.source) ? "ph:link" : "ph:quotes",
        label: choice.label,
        about: choice.entry ? pickerNoteAbout(choice.entry) : "Cite as typed",
        value: choice.source,
      }));
      box.fill(items, term, pickerEmpty("notes", term, "ph:note", "Type an address or a title to cite it."));
    };
    shell.search.addEventListener("input", paint);
    paint();
    shell.open(resolve);
  });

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
docListEnter.backspace = (line) => (/^(\s*)(?:[-*+]|\d{1,9}[.)])(?: \[[ xX]\])? ?$/.test(line) ? "" : null);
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
//: the space. Returns the line to keep ("- "), or null.
function docBulletRetype(before, typed) {
  if (typed !== " ") return null;
  const m = /^(\s*)([-*+]) [-*+]$/.exec(before);
  return m ? `${m[1]}${m[2]} ` : null;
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

//: The Settings switch; off unless turned on.
function docSmartPunctOn() {
  return typeof prefsCache === "object" && !!prefsCache && prefsCache.smart_punctuation === true;
}

//: Inside a fenced or indented code block, inline code or raw HTML, by the
//: parse. The pure functions above see one line; this is the part only the
//: tree knows.
function docInCodeAt(CM, state, pos, anyHost = false) {
  if (!anyHost && docFileType().ext !== "md") return false;
  let node = CM.language.syntaxTree(state).resolveInner(pos, -1);
  //: Deep enough to climb out of a fenced block's own language tree (a
  //: Python string sits twelve levels under its `FencedCode`).
  for (let k = 0; node && k < 48; node = node.parent, k += 1) {
    if (/^(FencedCode|CodeBlock|InlineCode|CodeText|HTMLBlock)$/.test(node.name)) return true;
  }
  return false;
}

//: **The one typed-character hook for the pairs and the smart punctuation.**
//: An input handler rather than a keymap because it has to see the character
//: after the keyboard layout has made it (a `"` is Shift+2 on some layouts and
//: its own key on others). Never during an IME composition, never in a code
//: file, never inside code.
function docProseInputHandler(CM) {
  return CM.view.EditorView.inputHandler.of((view, from, to, text) => {
    if (view.composing || text.length !== 1 || !docProseFillOn()) return false;
    const state = view.state;
    if (state.selection.ranges.length > 1) return false;
    const line = state.doc.lineAt(from);
    if (to > line.to) return false;
    const before = line.text.slice(0, from - line.from);
    const after = line.text.slice(to - line.from);
    const markdown = docFileType().ext === "md";
    if (markdown && docInCodeAt(CM, state, from)) return false;
    const pair = docPairInput(before, after, text, state.sliceDoc(from, to), markdown);
    if (pair) {
      if (pair.step) {
        view.dispatch({ selection: { anchor: from + pair.step }, userEvent: "input.type" });
        return true;
      }
      const selection = pair.select
        ? { anchor: from + pair.select[0], head: from + pair.select[1] }
        : { anchor: from + pair.caret };
      view.dispatch({
        changes: { from, to: to + (pair.removeAfter || 0), insert: pair.insert },
        selection,
        userEvent: "input.type",
      });
      return true;
    }
    if (from === to && docSmartPunctOn()) {
      const smart = docSmartPunct(before, text);
      if (smart) {
        const start = from - smart.back;
        view.dispatch({
          changes: { from: start, to, insert: smart.insert },
          selection: { anchor: start + smart.insert.length },
          userEvent: "input.type",
        });
        return true;
      }
    }
    return false;
  });
}

//: The ghost after the caret: the rest of the chosen word, or the first line
//: of what the chosen expansion would write. Set by `renderDocComplete` in
//: documents.js through `docProseGhostSet`, which asks the view to repaint on
//: the next microtask (it is called from inside the view's own update, where a
//: dispatch is refused).
let docProseGhost = null;
let docProseGhostEffect = null;
let docProseGhostCache = null;

function docProseGhostSet(pos, text) {
  const next = pos === null || !text ? null : { pos, text };
  const same = (a, b) => (!a && !b) || (a && b && a.pos === b.pos && a.text === b.text);
  if (same(docProseGhost, next)) return;
  docProseGhost = next;
  if (!docProseGhostEffect || typeof docCmView === "undefined" || !docCmView) return;
  queueMicrotask(() => {
    try {
      docCmView?.dispatch({ effects: docProseGhostEffect.of(null) });
    } catch {
      /* the view was swapped between the call and the microtask */
    }
  });
}

function docProseGhostPlugin(CM) {
  if (docProseGhostCache) return docProseGhostCache;
  docProseGhostEffect = CM.state.StateEffect.define();
  docProseGhostCache = docGhostPlugin.make(CM, (state, ghost) => {
    //: When the text changed, the ghost is worked out here, in the key's own update
    //: (`docToolsOnInput.ghostAt`, L342); `docProseGhostSet` then finds it the same and dispatches
    //: nothing.
    if (state.doc !== docProseGhostPlugin.doc) {
      const fresh = docProseGhostPlugin.doc !== undefined;
      docProseGhostPlugin.doc = state.doc;
      const at = window.docToolsOnInput?.ghostAt;
      if (fresh && at) docProseGhost = at(state);
    }
    const g = docProseGhost;
    const range = state.selection.main;
    if (!g || !range.empty || range.head !== g.pos || g.pos > state.doc.length) return null;
    return ghost(g.text, g.pos);
  });
  return docProseGhostCache;
}

//: Backspace in an empty pair, and Enter on an empty list item, ahead of the
//: editor's own.
function docProsePairKeymap(CM, anyHost = false) {
  return CM.state.Prec.high(CM.view.keymap.of([{
    key: "Enter",
    run: (view) => {
      if (!anyHost && (!docProseFillOn() || docFileType().ext !== "md")) return false;
      const range = view.state.selection.main;
      if (!range.empty || view.state.selection.ranges.length > 1) return false;
      const line = view.state.doc.lineAt(range.head);
      if (range.head !== line.to || docInCodeAt(CM, view.state, range.head, anyHost)) return false;
      let exit = docListEnter(line.text);
      if (exit === null) {
        //: Letter, roman and dash items: the keymap does not continue them (`docLists.enter`).
        const rows = [];
        for (let n = Math.max(1, line.number - 200); n <= line.number; n += 1) rows.push(view.state.doc.line(n).text);
        const more = docLists.enter(rows);
        if (!more) return false;
        if (more.insert) {
          view.dispatch({ changes: { from: range.head, insert: more.insert }, selection: { anchor: range.head + more.insert.length }, userEvent: "input" });
          return true;
        }
        exit = docListEnter(more.exit);
      }
      const next = docListExitText(exit, line.number > 1 ? view.state.doc.line(line.number - 1).text : null);
      view.dispatch({
        changes: { from: line.from, to: line.to, insert: next },
        selection: { anchor: line.from + next.length },
        userEvent: "input",
      });
      return true;
    },
  }, {
    key: "Backspace",
    run: (view) => {
      if (!docProseFillOn()) return false;
      const range = view.state.selection.main;
      if (!range.empty || view.state.selection.ranges.length > 1) return false;
      const line = view.state.doc.lineAt(range.head);
      const col = range.head - line.from;
      //: An empty list item goes whole (DX14), in markdown only and never in a fence.
      if (range.head === line.to && line.text && (anyHost || docFileType().ext === "md") && docListEnter.backspace(line.text) === "" && !docInCodeAt(CM, view.state, range.head, anyHost)) {
        view.dispatch({ changes: { from: line.from, to: line.to }, selection: { anchor: line.from }, userEvent: "delete.backward" });
        return true;
      }
      const n = docPairBackspace(line.text.slice(0, col), line.text.slice(col));
      if (!n) return false;
      view.dispatch({
        changes: { from: range.head - n, to: range.head + n },
        selection: { anchor: range.head - n },
        userEvent: "delete.backward",
      });
      return true;
    },
  }]));
}

//: **List and fence typing, for documents and note boxes.** A note has no file
//: type, and a fence being closed is inside the block the parse sees as open,
//: so neither guard applies. Enter on an empty item is the document's own
//: (`docProsePairKeymap`); notes get it here.
function docListFenceExtensions(CM, inDocument) {
  //: A document only in markdown; a note box always (it has no file type).
  const on = () => !inDocument || (docProseFillOn() && docFileType().ext === "md");
  const input = CM.view.EditorView.inputHandler.of((view, from, to, text) => {
    if (view.composing || text.length !== 1 || !on()) return false;
    const state = view.state;
    if (state.selection.ranges.length > 1 || from !== to) return false;
    const line = state.doc.lineAt(from);
    if (to !== line.to) return false;
    const before = line.text.slice(0, from - line.from);
    const dup = docBulletRetype(before, text);
    if (dup !== null && !docInCodeAt(CM, state, from, true)) {
      view.dispatch({
        changes: { from: line.from + dup.length, to: from },
        selection: { anchor: line.from + dup.length },
        userEvent: "input.type",
      });
      return true;
    }
    if (text === "`" || text === "~") {
      const above = [];
      for (let n = 1; n < line.number; n += 1) above.push(state.doc.line(n).text);
      const indent = docFenceCloseIndent(above, before + text);
      if (indent !== null) {
        const lead = /^\s*/.exec(line.text)[0].length;
        view.dispatch({
          changes: [{ from: line.from, to: line.from + lead, insert: indent }, { from, insert: text }],
          selection: { anchor: from + indent.length - lead + 1 },
          userEvent: "input.type",
        });
        return true;
      }
    }
    return false;
  });
  return inDocument ? [input] : [input, docProsePairKeymap(CM, true)];
}

//: Everything above, as one set of extensions for `docProseToolExtensions`.
function docProseFillExtensions(CM) {
  //: Appended to the same transaction as a sequential spec, so one Ctrl+Z
  //: undoes the edit and the renumbering together (DX15,
  //: `docListEnter.renumber`). A filter, not an extender: an extender's
  //: changes are dropped by the library.
  const renumber = CM.state.EditorState.transactionFilter.of((tr) => {
    if (!tr.docChanged || tr.newDoc.lines === tr.startState.doc.lines) return tr;
    if (!["input", "delete", "move"].some((event) => tr.isUserEvent(event))) return tr;
    if (!docProseFillOn() || docFileType().ext !== "md") return tr;
    const doc = tr.newDoc;
    const touched = new Set();
    tr.changes.iterChangedRanges((_a, _b, from, to) => {
      for (let n = doc.lineAt(from).number - 1; n <= doc.lineAt(to).number + 1; n += 1) touched.add(n - 1);
    });
    const near = [...touched].some((n) => n >= 0 && n < doc.lines && /^\s*\d{1,9}[.)]\s/.test(doc.line(n + 1).text));
    if (!near) return tr;
    const edits = docListEnter.renumber(docStr(doc).split("\n"), [...touched]);
    if (!edits.length) return tr;
    const at = (line) => doc.line(line + 1).from;
    return [tr, { changes: edits.map(([line, from, to, insert]) => ({ from: at(line) + from, to: at(line) + to, insert })), sequential: true }];
  });
  return [docProseInputHandler(CM), docProseGhostPlugin(CM), docProsePairKeymap(CM), docListFenceExtensions(CM, true), renumber];
}

// -----------------------------------------------------------------------------
// Text tools: change case, sort and de-duplicate lines, number the headings,
// the date, and the document's statistics (DOCUMENTS_PLAN, docs3-1026)
// -----------------------------------------------------------------------------
//
// The owner: "did you improve and upgrade the documents editor?" Read against
// Google Docs and Word, the editor had no Change case, no Sort, no heading
// numbers, no date insert and no Word-count dialog (readability, speaking time,
// the words a draft leans on). All are pure functions over text; the editor
// reaches them through `DOC_COMMANDS` (palette) and the status bar's count.

const DOC_STOP_WORDS = new Set(
  ("that this with from have were been they them then than their there what when which would could should about into " +
    "your will just also more some very only over such each other these those while where being because").split(" ")
);

//: Small words a title leaves lower-case unless first or last.
const DOC_TITLE_SMALL = new Set("a an and as at but by for in nor of on or the to up via vs".split(" "));

function docTitleCase(text) {
  const parts = text.split(/(\s+)/);
  const wordIdx = parts.map((p, i) => (/\S/.test(p) ? i : -1)).filter((i) => i >= 0);
  const last = wordIdx[wordIdx.length - 1];
  return parts
    .map((part, i) => {
      if (!/\S/.test(part)) return part;
      const lower = part.toLowerCase();
      if (i !== wordIdx[0] && i !== last && DOC_TITLE_SMALL.has(lower)) return lower;
      return lower.replace(/[a-zÀ-ɏ]/, (c) => c.toUpperCase());
    })
    .join("");
}

function docSentenceCase(text) {
  let start = true;
  let out = "";
  for (const ch of text.toLowerCase()) {
    if (start && /[a-zÀ-ɏ]/.test(ch)) {
      out += ch.toUpperCase();
      start = false;
    } else {
      out += ch;
      if (/[.!?\n]/.test(ch)) start = true;
      else if (/[^\s"'(\[*_]/.test(ch)) start = false;
    }
  }
  return out;
}

//: Lines sorted for a person, not a machine: "item 2" before "item 10", and
//: accents beside their letters. Blank lines sort first and stay.
function docSortLines(text, descending) {
  const lines = text.split("\n");
  const sorted = lines.slice().sort((a, b) => a.localeCompare(b, undefined, { numeric: true, sensitivity: "base" }));
  return (descending ? sorted.reverse() : sorted).join("\n");
}

function docUniqueLines(text) {
  const seen = new Set();
  return text
    .split("\n")
    .filter((line) => {
      const key = line.trim().toLowerCase();
      if (!key) return true;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    })
    .join("\n");
}

const DOC_TEXT_TRANSFORMS = {
  upper: (t) => t.toUpperCase(),
  lower: (t) => t.toLowerCase(),
  title: docTitleCase,
  sentence: docSentenceCase,
  "sort-asc": (t) => docSortLines(t, false),
  "sort-desc": (t) => docSortLines(t, true),
  unique: docUniqueLines,
};

//: Numbers the headings "1", "1.1", "1.2.1", or takes the numbers off again.
//: The words are the text, so the numbers are written into it: they survive
//: export, print and a Word file, which a display-only counter would not. A
//: lone first `#` is the document's title and keeps no number. Fenced code and
//: the frontmatter are left alone. Idempotent: running it twice renumbers.
const DOC_HEADING_NUMBER = /^(#{1,6})\s+(?:\d+(?:\.\d+)*\.?\s+)?(.*\S.*)$/;

function docNumberHeadings(text, on) {
  const lines = text.split("\n");
  const rows = docHeadingRows(lines);
  const levels = rows.map((r) => r.level);
  const skipTitle = levels.filter((l) => l === 1).length === 1 && levels[0] === 1;
  const floor = skipTitle ? 2 : 1;
  const counters = [0, 0, 0, 0, 0, 0];
  for (const row of rows) {
    if (row.level < floor) {
      lines[row.index] = `${"#".repeat(row.level)} ${row.title}`;
      continue;
    }
    counters[row.level - 1] += 1;
    for (let d = row.level; d < 6; d += 1) counters[d] = 0;
    const path = counters.slice(floor - 1, row.level).map((n) => n || 1).join(".");
    lines[row.index] = `${"#".repeat(row.level)} ${on ? `${path} ` : ""}${row.title}`;
  }
  return lines.join("\n");
}

function docHeadingRows(lines) {
  const rows = [];
  let fence = "";
  let front = lines[0] === "---";
  lines.forEach((line, index) => {
    if (front) {
      if (index > 0 && line === "---") front = false;
      return;
    }
    const mark = /^\s*(```|~~~)/.exec(line);
    if (mark) fence = !fence ? mark[1] : fence === mark[1] ? "" : fence;
    if (fence || mark) return;
    const m = DOC_HEADING_NUMBER.exec(line);
    if (m) rows.push({ index, level: m[1].length, title: m[2] });
  });
  return rows;
}

function docDateText(kind, now = new Date()) {
  const pad = (n) => String(n).padStart(2, "0");
  if (kind === "time") return `${pad(now.getHours())}:${pad(now.getMinutes())}`;
  if (kind === "long") return now.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

//: Prose only: fences, frontmatter, comments, images, link targets, bare URLs
//: and the markers that are not words, so the statistics describe what is read.
function docPlainText(text) {
  return String(text || "")
    .replace(/^---\n[\s\S]*?\n---\n/, "")
    .replace(/(```|~~~)[\s\S]*?(\1|$)/g, " ")
    .replace(/%%[\s\S]*?%%/g, " ")
    .replace(/!\[[^[\]\n]*\]\([^()\n]*\)/g, " ")
    .replace(/\[([^[\]\n]*)\]\([^()\n]*\)/g, "$1")
    .replace(/https?:\/\/\S+/g, " ")
    //: A rule or a table's alignment row is marks, not words (DX10, audit 1102).
    .replace(/^[ \t]*(?:[|:\- \t]{3,}|(?:[*_][ \t]*){3,})$/gm, " ")
    .replace(/^\s{0,3}(#{1,6}|[-*+>]|\d+[.)])\s+(\[[ xX]\]\s+)?/gm, "")
    //: A callout's head is a marker, then its title (`> [!note] Title`).
    .replace(/^\s{0,3}(?:>\s*)*\[![\w-]+\][+-]?/gm, "")
    .replace(/[*_~`=|]+/g, " ");
}

//: **The one word count** (DX10, audit 1102): the status bar said 98 words and
//: Document statistics 57 on the same page, because the bar counted the raw
//: Markdown (pipes, `---` and list marks were words) and the dialog counted the
//: prose. Every surface asks this: the status bar, the word goal, the selection
//: and the statistics read the plain text's words and the one reading speed
//: (`TEXT_READING_WPM`, settings-wiring.js). Callers strip the document's
//: comments first (`docCommentStrip`).
docPlainText.counts = (text) => textCounts(docPlainText(text));

function docSyllables(word) {
  const w = word.toLowerCase().replace(/[^a-z]/g, "");
  if (!w) return 0;
  if (w.length <= 3) return 1;
  const groups = w.replace(/(?:[^laeiouy]es|ed|[^laeiouy]e)$/, "").replace(/^y/, "").match(/[aeiouy]{1,2}/g);
  return Math.max(1, groups ? groups.length : 1);
}

function docTopWords(words, limit) {
  const tally = new Map();
  for (const word of words) {
    const w = word.toLowerCase();
    if (w.length < 4 || DOC_STOP_WORDS.has(w) || /\d/.test(w)) continue;
    tally.set(w, (tally.get(w) || 0) + 1);
  }
  return [...tally].filter(([, n]) => n > 1).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, limit);
}

const DOC_WORD_RE = /[\p{L}\p{N}][\p{L}\p{N}'’-]*/gu;

function docStatistics(text) {
  const raw = String(text || "");
  const plain = docPlainText(raw);
  const total = textCounts(plain);
  const words = plain.match(DOC_WORD_RE) || [];
  const sentences = plain.split(/(?<=[.!?])\s+|\n{2,}/).filter((s) => /[\p{L}\p{N}]/u.test(s));
  const sentenceWords = sentences.map((s) => (s.match(DOC_WORD_RE) || []).length);
  const syllables = words.reduce((n, w) => n + docSyllables(w), 0);
  const perSentence = sentences.length ? words.length / sentences.length : 0;
  const perWord = words.length ? syllables / words.length : 0;
  const ease = words.length ? Math.max(0, Math.min(100, 206.835 - 1.015 * perSentence - 84.6 * perWord)) : 0;
  const grade = words.length ? Math.max(0, 0.39 * perSentence + 11.8 * perWord - 15.59) : 0;
  return {
    words: total.words,
    chars: [...raw].length,
    charsNoSpaces: [...raw.replace(/\s/g, "")].length,
    sentences: sentences.length,
    paragraphs: plain.split(/\n{2,}/).filter((p) => p.trim()).length,
    headings: docHeadingRows(raw.split("\n")).length,
    readMinutes: total.minutes,
    speakMinutes: total.words / 130,
    longest: sentenceWords.length ? Math.max(...sentenceWords) : 0,
    perSentence,
    ease,
    grade,
    top: docTopWords(words, 5),
  };
}

function docMinutesLabel(minutes) {
  if (!minutes) return "0 min";
  if (minutes < 1) return "under a min";
  return minutes < 60 ? `${Math.round(minutes)} min` : `${Math.floor(minutes / 60)} h ${Math.round(minutes % 60)} min`;
}

function docEaseLabel(ease) {
  const bands = [[90, "very easy"], [70, "easy"], [60, "plain"], [50, "fairly hard"], [30, "hard"], [0, "very hard"]];
  return bands.find(([floor]) => ease >= floor)[1];
}

function docStatsRows(s) {
  const n = (v) => v.toLocaleString();
  const rows = [
    ["Words", n(s.words)],
    ["Characters", `${n(s.chars)} (${n(s.charsNoSpaces)} without spaces)`],
    ["Sentences", n(s.sentences)],
    ["Paragraphs", n(s.paragraphs)],
    ["Headings", n(s.headings)],
    ["Reading time", docMinutesLabel(s.readMinutes)],
    ["Speaking time", docMinutesLabel(s.speakMinutes)],
  ];
  if (s.words >= 30) {
    rows.push(
      ["Reading ease", `${Math.round(s.ease)} of 100, ${docEaseLabel(s.ease)}`],
      ["Grade level", s.grade.toFixed(1)],
      ["Longest sentence", `${n(s.longest)} words`]
    );
  }
  if (s.top.length) rows.push(["Most repeated", s.top.map(([w, c]) => `${w} (${c})`).join(", ")]);
  return rows;
}

function docOpenStatistics() {
  const dialog = $("doc-stats-dialog");
  const list = $("doc-stats-list");
  if (!dialog || !list) return;
  const box = docSurface();
  const whole = docCommentStrip(box?.text ?? "");
  const picked = box && box.selectionEnd > box.selectionStart ? box.text.slice(box.selectionStart, box.selectionEnd) : "";
  $("doc-stats-scope").textContent = picked ? "The selection" : "The whole document";
  list.replaceChildren();
  for (const [label, value] of docStatsRows(docStatistics(picked || whole))) {
    const dt = document.createElement("dt");
    dt.textContent = label;
    const dd = document.createElement("dd");
    dd.textContent = value;
    list.append(dt, dd);
  }
  dialog.showModal();
}

//: Replaces only the span that differs, so the caret and the undo step stay
//: small and a whole-document tool does not jump the page.
function docApplyWholeText(box, next) {
  const before = box.text;
  if (next === before) return false;
  let head = 0;
  while (head < before.length && head < next.length && before[head] === next[head]) head += 1;
  let tail = 0;
  while (tail < before.length - head && tail < next.length - head && before[before.length - 1 - tail] === next[next.length - 1 - tail]) tail += 1;
  docReplaceRange(box, head, before.length - tail, next.slice(head, next.length - tail));
  return true;
}

function docRunTextTool(id) {
  const box = docSurface();
  if (!box) return;
  if (id === "stats") return docOpenStatistics();
  if (id.startsWith("date-") || id === "time") {
    docReplaceRange(box, box.selectionStart, box.selectionEnd, docDateText(id === "time" ? "time" : id.slice(5)));
    return;
  }
  if (id === "number-headings" || id === "unnumber-headings") {
    const on = id === "number-headings";
    const changed = docApplyWholeText(box, docNumberHeadings(box.text, on));
    toast(changed ? (on ? "Headings numbered." : "Heading numbers removed.") : "No headings to change.", "info");
    return;
  }
  const from = box.selectionStart;
  const to = box.selectionEnd;
  if (to <= from) {
    toast("Select some text first.", "info");
    return;
  }
  const next = DOC_TEXT_TRANSFORMS[id](box.text.slice(from, to));
  docReplaceRange(box, from, to, next);
  box.setSelectionRange?.(from, from + next.length);
}

//: **Copy as formatted text.** A plain copy of a note puts Markdown on the
//: clipboard, which Word, Gmail and Canvas paste as asterisks and hashes. This
//: renders the selection (or the whole page) the way Read view does, strips
//: what the HTML download strips, and puts both forms on the clipboard: the
//: rich one for an editor that understands it, the Markdown for one that does
//: not. Local images are not carried (their addresses mean nothing outside the
//: app); the HTML download embeds them.
async function docCopyFormatted() {
  const box = docSurface();
  if (!box) return;
  const picked = box.selectionEnd > box.selectionStart ? box.text.slice(box.selectionStart, box.selectionEnd) : "";
  const source = docCommentStrip(picked || box.text);
  const holder = document.createElement("div");
  renderMarkdown(holder, source);
  docExportClean(holder);
  for (const img of holder.querySelectorAll("img")) {
    if (!/^(https?:|data:)/i.test(img.getAttribute("src") || "")) img.remove();
  }
  const html = holder.innerHTML;
  try {
    await navigator.clipboard.write([
      new ClipboardItem({
        "text/html": new Blob([html], { type: "text/html" }),
        "text/plain": new Blob([source], { type: "text/plain" }),
      }),
    ]);
    toast(picked ? "Selection copied with its formatting." : "Document copied with its formatting.", "info");
  } catch {
    toast("The browser would not let the app write to the clipboard.", "info");
  }
}

// --- Shared clipboard readings --------------------------------------------------
//
// The reading of a clipboard's text that does not depend on where it lands:
// rows and columns, a web address, list marks, an indented outline. The
// document editor's paste options use them below and the board's use them from
// whiteboard-commands.js (wbpaste-1026); they live here because this file loads
// before both in the `library` bundle and app.js's gzip cap leaves no room for
// another script line. Pure, so node tests them (tests/test_doc_paste.py).

// PASTE-CORE-START
const PASTE_URL = /^(?:https?:\/\/[^\s<>]+|mailto:[^\s<>]+)$/i;
const PASTE_BULLET = /^\s*(?:[-*+•·▪●○◦]|\d+[.)]|\[[ xX]\])\s+/;

//: A clipboard's text with the line ends and spaces a web page or Word leaves
//: behind taken out: CRLF to LF, non-breaking spaces to spaces, no trailing
//: spaces, no trailing newline.
function pasteClean(text) {
  return String(text || "").replace(/\r\n?/g, "\n").replace(/ /g, " ").replace(/[ \t]+$/gm, "").replace(/\n+$/, "");
}

function pasteUrl(text) {
  const value = String(text || "").trim();
  return PASTE_URL.test(value) ? value : "";
}

function pasteLines(text) {
  return pasteClean(text).split("\n").filter((line) => line.trim());
}

//: Rows from comma- or tab-separated text, quotes honoured (a quoted cell may
//: hold the delimiter, a doubled quote and a line break).
function pasteParseDelimited(text, delim) {
  const rows = [[]];
  let cell = "";
  let quoted = false;
  const body = String(text).replace(/\r\n?/g, "\n");
  for (let i = 0; i < body.length; i++) {
    const ch = body[i];
    if (quoted) {
      if (ch !== '"') cell += ch;
      else if (body[i + 1] === '"') { cell += '"'; i++; }
      else quoted = false;
    } else if (ch === '"' && !cell) quoted = true;
    else if (ch === delim) { rows[rows.length - 1].push(cell); cell = ""; }
    else if (ch === "\n") { rows[rows.length - 1].push(cell); cell = ""; rows.push([]); }
    else cell += ch;
  }
  if (cell || rows[rows.length - 1].length) rows[rows.length - 1].push(cell);
  while (rows.length && !rows[rows.length - 1].length) rows.pop();
  return rows.map((row) => row.map((c) => c.replace(/\s*\n\s*/g, " ").trim()));
}

//: A Markdown (pipe) table: a header line, a `| --- | :-: |` rule, then rows.
//: The rule is dropped, a `\|` stays a pipe inside a cell, short rows are
//: padded to the header. Null for anything that is not one.
//: Hung on pasteGrid (hoisted) so the shared scope gains no name (global-scope ratchet).
pasteGrid.pipe = function (text) {
  const lines = String(text || "").replace(/\r\n?/g, "\n").split("\n").map((l) => l.trim()).filter(Boolean);
  const cells = (line) => line.replace(/^\|/, "").replace(/(?<!\\)\|$/, "").split(/(?<!\\)\|/).map((c) => c.replace(/\\\|/g, "|").trim());
  if (lines.length < 2 || !lines.every((l) => l.includes("|")) || !/^\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?$/.test(lines[1])) return null;
  const head = cells(lines[0]);
  if (head.length < 2 || cells(lines[1]).length !== head.length) return null;
  return [head, ...lines.slice(2).map((l) => {
    const row = cells(l);
    return Array.from({ length: head.length }, (_, i) => row[i] || "");
  })];
};

//: Rows and columns from a spreadsheet copy (tabs) or a CSV (commas, and then
//: only when every row has the same number of cells). Null for anything else.
function pasteGrid(text) {
  const clean = String(text || "").replace(/\r\n?/g, "\n").replace(/\n+$/, "");
  if (!clean.trim()) return null;
  const piped = pasteGrid.pipe(clean);
  if (piped) return piped;
  const tabbed = clean.includes("\t");
  const rows = pasteParseDelimited(clean, tabbed ? "\t" : ",");
  if (!tabbed && (rows.length < 2 || rows[0].length < 2 || rows.some((r) => r.length !== rows[0].length))) return null;
  return rows.some((r) => r.length > 1) ? rows : null;
}

//: A line's list mark taken off: a bullet, a number or a checkbox.
function pasteStripMark(line) {
  return String(line || "").replace(PASTE_BULLET, "").trim();
}

//: Lines with their depth, for an indented list: a tab is one level, and
//: leading spaces count by the smallest step the text uses (2 or 4), so a
//: copy from an editor with either indent reads the same. Depth never jumps
//: by more than one below its parent. Marks are taken off.
function pasteOutline(text) {
  const rows = pasteClean(text).split("\n").filter((line) => line.trim()).map((line) => {
    const lead = /^[ \t]*/.exec(line)[0];
    return { cols: lead.replace(/\t/g, "    ").length, text: pasteStripMark(line) };
  }).filter((row) => row.text);
  const steps = rows.map((r) => r.cols).filter((c) => c > 0);
  const unit = steps.length ? Math.min(...steps) : 4;
  const out = [];
  for (const row of rows) {
    const want = Math.round(row.cols / unit);
    const cap = out.length ? out[out.length - 1].depth + 1 : 0;
    out.push({ depth: Math.max(0, Math.min(want, cap)), text: row.text });
  }
  return out;
}
// PASTE-CORE-END

// --- paste options and Paste special (docpaste-1026) --------------------------
//
// **Paste is as good as Word's.** The owner: "What about different paste
// options on the document editor??" Before this a paste was one thing: rich
// HTML became Markdown, everything else went in as typed, and the only
// alternative was Ctrl+Shift+V beforehand. Now a paste that changed form (rich
// to Markdown, several lines, rows and columns, a web address) leaves a small
// chip at the caret offering the other readings of the same clipboard, and
// Paste special in the document menu and the palette applies one on purpose.
// The pure half runs in node (tests/test_doc_paste.py); the wiring is checked
// as text and driven by scratchpad/ui-sweeps/docpaste.js.

// DOC-PASTE-PURE-START
const DOC_PASTE_LANGS = [
  ["json", /^\s*[[{][\s\S]*[\]}]\s*$/],
  ["python", /^\s*(?:def |import |from \w+ import |class \w+.*:|if __name__)/m],
  ["sql", /^\s*(?:select|insert into|update|delete from|create table)\b/i],
  ["bash", /^\s*(?:\$ |#!\/bin\/|sudo |git |npm |pip |cd )/m],
  ["html", /^\s*<(?:!doctype|html|div|p|span|ul|a)\b[\s\S]*>/i],
  ["css", /[\w.#-]+\s*\{[^}]*:[^}]*\}/],
  ["javascript", /\b(?:const|let|function|console\.log)\b|=>/],
];

function docPasteGuessLang(text) {
  const hit = DOC_PASTE_LANGS.find(([lang, re]) => {
    if (lang !== "json") return re.test(text);
    try { return re.test(text) && Boolean(JSON.parse(text)); } catch { return false; }
  });
  return hit ? hit[0] : "";
}

//: A fence longer than any run of backticks inside, so code that holds a fence
//: stays whole.
function docPasteFence(text, lang) {
  let size = 3;
  for (const run of text.match(/`+/g) || []) size = Math.max(size, run.length + 1);
  const fence = "`".repeat(size);
  return `${fence}${lang || ""}\n${text}\n${fence}`;
}

//: The prefix of the line the caret is on that a pasted second line should
//: carry: a quote's ">" or a list item's hanging indent.
function docPasteMatch(text, linePrefix) {
  const lines = pasteClean(text).split("\n");
  const m = /^(\s*(?:>\s?)+)|^(\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?)/.exec(linePrefix || "");
  if (!m) return lines.join("\n");
  const lead = m[1] ? m[1].replace(/\s*$/, " ") : " ".repeat(m[2].length);
  return lines.map((line, i) => (i && line.trim() ? lead + line : line)).join("\n");
}

const DOC_PASTE_MODES = {
  plain: (text) => pasteClean(text),
  source: (text) => String(text || "").replace(/\r\n?/g, "\n"),
  code: (text) => {
    const body = pasteClean(text);
    return body ? docPasteFence(body, docPasteGuessLang(body)) : "";
  },
  quote: (text) => pasteLines(text).map((line) => `> ${line}`).join("\n"),
  checklist: (text) => pasteLines(text).map((line) => `- [ ] ${line.replace(PASTE_BULLET, "").trim()}`).join("\n"),
  table: (text) => {
    const grid = pasteGrid(text);
    return grid ? docTableFromGrid(grid.map((row) => row.map(docTableEscapeCell))) : "";
  },
  link: (text, ctx) => {
    const url = pasteUrl(text);
    if (!url) return "";
    //: The label: the selection, else the address without its scheme (a host, or a mail address).
    const host = /^https?:\/\/(?:www\.)?([^/?#]+)/i.exec(url);
    const label = ctx.selected || (/^mailto:/i.test(url) ? url.slice(7) : host ? host[1] : url);
    return `[${label}](${url})`;
  },
  match: (text, ctx) => docPasteMatch(text, ctx.linePrefix),
};

//: Block modes get their own lines; the rest go in where the caret is.
const DOC_PASTE_PAD = { code: "block", table: "block", quote: "lines", checklist: "lines" };

//: What `mode` writes for this clipboard text, padded for the document around
//: the range it replaces. Empty when the clipboard cannot be read that way.
function docPasteTransform(mode, text, doc, from, to) {
  //: Block spacing: a table, a fence or a list needs its own lines. `kind` is
  //: "block" (a blank line either side) or "lines" (a line break either side).
  function docPasteBlockPad(doc, from, to, kind) {
    const lineStart = doc.lastIndexOf("\n", from - 1) + 1;
    const lineEnd = doc.indexOf("\n", to) === -1 ? doc.length : doc.indexOf("\n", to);
    const textBefore = doc.slice(lineStart, from).trim();
    const textAfter = doc.slice(to, lineEnd).trim();
    const above = lineStart > 0 ? doc.slice(doc.lastIndexOf("\n", lineStart - 2) + 1, lineStart - 1).trim() : "";
    const below = lineEnd < doc.length ? doc.slice(lineEnd + 1, doc.indexOf("\n", lineEnd + 1) === -1 ? doc.length : doc.indexOf("\n", lineEnd + 1)).trim() : "";
    const gap = kind === "block" ? "\n\n" : "\n";
    return {
      before: textBefore ? gap : above && kind === "block" ? "\n" : "",
      after: textAfter ? gap : below && kind === "block" ? "\n" : "",
    };
  }

  const ctx = {
    selected: doc.slice(from, to).replace(/\s+/g, " ").trim(),
    linePrefix: doc.slice(doc.lastIndexOf("\n", from - 1) + 1, from),
  };
  const out = DOC_PASTE_MODES[mode]?.(text, ctx) || "";
  if (!out || !DOC_PASTE_PAD[mode]) return out;
  const pad = docPasteBlockPad(doc, from, to, DOC_PASTE_PAD[mode]);
  return pad.before + out + pad.after;
}
// DOC-PASTE-PURE-END

const DOC_PASTE_LABELS = {
  keep: "Keep formatting",
  text: "Text only",
  match: "Match surrounding",
  asis: "Keep as pasted",
  table: "As a table",
  checklist: "As a checklist",
  quote: "As a quote",
  code: "As a code block",
  link: "As a link",
  url: "Web address only",
};
const DOC_PASTE_KEYS = { keep: "k", text: "t", match: "m", asis: "k", table: "a", checklist: "c", quote: "q", code: "b", link: "l", url: "u" };
const DOC_PASTE_SPECIAL = [
  ["plain", "Paste as plain text"],
  ["source", "Paste as Markdown source, no conversion"],
  ["match", "Paste matching the surrounding text"],
  ["code", "Paste as a code block"],
  ["quote", "Paste as a quote"],
  ["table", "Paste as a table, from a spreadsheet or CSV"],
  ["link", "Paste as a link"],
  ["checklist", "Paste as a checklist, one line per item"],
];

//: The mode the next real paste applies (Paste special when the browser would
//: not let the app read the clipboard itself).
let docPasteArmed = "";
//: The open chip: {view, from, to, current, variants, el, ctrl}.
let docPasteChip = null;

function docPasteVariant(id, text) {
  return { id, key: DOC_PASTE_KEYS[id], label: DOC_PASTE_LABELS[id], text };
}

function docPasteChipClose() {
  const chip = docPasteChip;
  if (!chip) return;
  docPasteChip = null;
  chip.el.remove();
  document.removeEventListener("keydown", chip.onKey, true);
  document.removeEventListener("keyup", chip.onKeyUp, true);
  document.removeEventListener("mousedown", chip.onMouse, true);
  chip.view.scrollDOM.removeEventListener("scroll", chip.onScroll);
  window.removeEventListener("resize", chip.onScroll);
}

function docPasteChipPlace(chip) {
  const at = chip.view.coordsAtPos(chip.to);
  const box = chip.view.scrollDOM.getBoundingClientRect();
  if (!at || at.bottom < box.top || at.top > box.bottom) {
    chip.el.classList.add("hidden");
    return;
  }
  chip.el.classList.remove("hidden");
  const w = chip.el.offsetWidth;
  const h = chip.el.offsetHeight;
  const left = Math.max(8, Math.min(at.left, window.innerWidth - w - 8));
  const below = at.bottom + 6;
  const top = below + h > window.innerHeight - 8 ? Math.max(8, at.top - h - 6) : below;
  chip.el.style.left = `${left}px`;
  chip.el.style.top = `${top}px`;
}

//: Swap the pasted range for another reading. One undo step; the chip stays so
//: the writer can try another. A range that no longer holds what was pasted
//: (the document moved under it) closes the chip instead of guessing.
function docPasteChoose(chip, variant) {
  const { view } = chip;
  const now = chip.variants.find((v) => v.id === chip.current);
  if (!now || view.state.doc.sliceString(chip.from, chip.to) !== now.text) {
    docPasteChipClose();
    return;
  }
  docUndoBreak();
  view.dispatch({
    changes: { from: chip.from, to: chip.to, insert: variant.text },
    selection: { anchor: chip.from + variant.text.length },
    userEvent: "input.paste",
    scrollIntoView: true,
  });
  chip.to = chip.from + variant.text.length;
  chip.current = variant.id;
  view.focus();
  docPasteChipPlace(chip);
}

function docPasteChipMenu(chip) {
  const rect = chip.el.getBoundingClientRect();
  const items = chip.variants
    .filter((v) => v.id !== chip.current)
    .map((v) => ({ label: `${v.label} (${v.key.toUpperCase()})`, run: () => docPasteChoose(chip, v) }));
  openMenuAtPoint(items, "Paste options", rect.left, rect.bottom + 2);
}

function docPasteMenuOpen() {
  return Boolean(document.querySelector(".pointer-menu-host .action-menu:not(.hidden)"));
}

//: Keys while the chip is up. Ctrl on its own opens the menu (as Word's does);
//: with the menu open a variant's letter picks it; Escape or any other key is
//: the writer going back to writing.
function docPasteChipKey(chip, event) {
  if (event.key === "Control") {
    chip.ctrl = !event.repeat;
    return;
  }
  chip.ctrl = false;
  if (["Shift", "Alt", "Meta"].includes(event.key)) return;
  const inMenu = event.target instanceof Element && event.target.closest(".action-menu");
  if (inMenu || docPasteMenuOpen()) {
    const hit = !event.ctrlKey && !event.metaKey && chip.variants.find((v) => v.id !== chip.current && v.key === event.key.toLowerCase());
    if (hit) {
      event.preventDefault();
      closeActionMenus();
      docPasteChoose(chip, hit);
    }
    return;
  }
  docPasteChipClose();
}

function docPasteOffer(view, from, to, current, variants) {
  docPasteChipClose();
  if (variants.length < 2) return;
  const el = document.createElement("div");
  el.className = "doc-paste-chip";
  const opener = smallButton("ph:clipboard-text Paste options", "Paste options: other ways to paste this (Ctrl)", () => docPasteChipMenu(chip));
  opener.setAttribute("aria-haspopup", "menu");
  el.appendChild(opener);
  document.body.appendChild(el);
  const chip = { view, from, to, current, variants, el, ctrl: false };
  chip.onKey = (event) => docPasteChipKey(chip, event);
  chip.onKeyUp = (event) => {
    if (event.key === "Control" && chip.ctrl) docPasteChipMenu(chip);
    chip.ctrl = false;
  };
  chip.onMouse = (event) => {
    if (!el.contains(event.target) && !(event.target instanceof Element && event.target.closest(".action-menu"))) docPasteChipClose();
  };
  chip.onScroll = () => docPasteChipPlace(chip);
  document.addEventListener("keydown", chip.onKey, true);
  document.addEventListener("keyup", chip.onKeyUp, true);
  document.addEventListener("mousedown", chip.onMouse, true);
  view.scrollDOM.addEventListener("scroll", chip.onScroll, { passive: true });
  window.addEventListener("resize", chip.onScroll);
  docPasteChip = chip;
  docPasteChipPlace(chip);
}

function docPasteWrite(view, from, to, text) {
  docUndoBreak();
  view.dispatch({
    changes: { from, to, insert: text },
    selection: { anchor: from + text.length },
    userEvent: "input.paste",
    scrollIntoView: true,
  });
}

//: The variants a multi-line or tabular clipboard offers, in the order a
//: writer reaches for them. Each is the text that would replace the pasted
//: range, already padded for the document around it.
function docPasteTextVariants(plain, doc, from, to) {
  const asis = String(plain).replace(/\r\n?/g, "\n");
  const out = [docPasteVariant("asis", asis)];
  for (const mode of ["table", "checklist", "quote", "code"]) {
    const text = docPasteTransform(mode, plain, doc, from, to);
    if (text && text !== asis) out.push(docPasteVariant(mode, text));
  }
  return out;
}

//: Two or more rows of the same two or more tab-separated cells, and not
//: every row led by a tab (that is indented code, not a sheet).
function docPasteIsTsvGrid(plain) {
  const rows = String(plain).replace(/\r\n?/g, "\n").replace(/\n+$/, "").split("\n").map((r) => r.split("\t"));
  return rows.length >= 2 && rows[0].length >= 2 && rows.every((r) => r.length === rows[0].length) && !rows.every((r) => r[0] === "");
}

function docPasteIsLinewise(plain) {
  return typeof DOC_LINE_CLIP !== "undefined" && DOC_LINE_CLIP.text && plain === DOC_LINE_CLIP.text;
}

//: A web address over selected words makes a link; with nothing selected it is
//: pasted bare and the chip offers the link form.
function docPasteUrlEvent(event, view, url, plain) {
  const sel = view.state.selection.main;
  const doc = docStr(view.state.doc);
  const selected = doc.slice(sel.from, sel.to);
  event.preventDefault();
  if (selected.trim() && !selected.includes("\n")) {
    const link = docPasteTransform("link", url, doc, sel.from, sel.to);
    docPasteWrite(view, sel.from, sel.to, link);
    docPasteOffer(view, sel.from, sel.from + link.length, "link", [docPasteVariant("link", link), docPasteVariant("url", plain.trim())]);
    return true;
  }
  docPasteWrite(view, sel.from, sel.to, plain.trim());
  const link = docPasteTransform("link", url, doc, sel.from, sel.to);
  docPasteOffer(view, sel.from, sel.from + plain.trim().length, "url", [docPasteVariant("url", plain.trim()), docPasteVariant("link", link)]);
  return true;
}

//: The handler between the table's and the rich one's: Paste special's armed
//: mode, a web address, and plain text of several lines or rows.
function docSmartPasteEvent(event, view) {
  const armed = docPasteArmed;
  docPasteArmed = "";
  const data = event.clipboardData;
  const plain = data?.getData("text/plain") || "";
  const sel = view.state.selection;
  if (!plain || view.state.readOnly || sel.ranges.length !== 1 || view.dom.classList.contains("doc-content-code")) return false;
  if (armed) {
    docPasteSpecialApply(view, armed, plain);
    event.preventDefault();
    return true;
  }
  if (docPastePlain || docPasteIsLinewise(plain)) return false;
  const url = pasteUrl(plain);
  if (url) return docPasteUrlEvent(event, view, url, plain);
  const html = data.getData("text/html") || "";
  if (html && docHtmlIsRich(html)) return false;
  if (pasteLines(plain).length < 2) return false;
  const { from, to } = sel.main;
  let variants = docPasteTextVariants(plain, docStr(view.state.doc), from, to);
  //: Tab-separated rows in a rectangle (a spreadsheet copied with no HTML
  //: table) become the table; the chip's other rows put the text back.
  const tabbed = docPasteIsTsvGrid(plain) && variants.find((v) => v.id === "table");
  if (tabbed) variants = [tabbed, ...variants.filter((v) => v !== tabbed)];
  event.preventDefault();
  docPasteWrite(view, from, to, variants[0].text);
  docPasteOffer(view, from, from + variants[0].text.length, tabbed ? "table" : "asis", variants);
  return true;
}

//: After a rich paste became Markdown (documents.js): the other two readings.
function docPasteOfferRich(view, from, markdown, plain) {
  const doc = docStr(view.state.doc);
  const prefix = doc.slice(doc.lastIndexOf("\n", from - 1) + 1, from);
  const text = pasteClean(plain || "");
  const match = docPasteMatch(text, prefix);
  const variants = [docPasteVariant("keep", markdown)];
  if (text && text !== markdown) variants.push(docPasteVariant("text", text));
  if (match && match !== text && match !== markdown) variants.push(docPasteVariant("match", match));
  docPasteOffer(view, from, from + markdown.length, "keep", variants);
}

//: After a spreadsheet's rows became a table outside one (documents.js).
function docPasteOfferTable(view, from, inserted, plain) {
  const raw = String(plain).replace(/\r\n?/g, "\n");
  docPasteOffer(view, from, from + inserted.length, "table", [docPasteVariant("table", inserted), docPasteVariant("text", raw)]);
}

function docPasteSpecialApply(view, mode, text) {
  const sel = view.state.selection.main;
  const doc = docStr(view.state.doc);
  const out = docPasteTransform(mode, text, doc, sel.from, sel.to);
  if (!out) {
    const why = { table: "Nothing on the clipboard reads as rows and columns.", link: "The clipboard does not hold a web address." };
    toast(why[mode] || "Nothing to paste.", "info");
    return false;
  }
  docPasteChipClose();
  docPasteWrite(view, sel.from, sel.to, out);
  return true;
}

//: Paste special. Reads the clipboard when the browser allows it; otherwise the
//: next Ctrl+V applies the mode, so it works with no permission at all.
async function docPasteSpecial(mode) {
  const view = docSurface()?.view;
  if (!view || view.dom.classList.contains("doc-content-code")) {
    toast("Paste special works in a document, not in a code file.", "info");
    return;
  }
  let text = "";
  try {
    text = await navigator.clipboard.readText();
  } catch {
    text = "";
  }
  view.focus();
  if (text) {
    docPasteSpecialApply(view, mode, text);
    return;
  }
  docPasteArmed = mode;
  const label = DOC_PASTE_SPECIAL.find(([id]) => id === mode)?.[1] || "Paste special";
  toast(`Press Ctrl+V: ${label.toLowerCase()}.`, "info");
}

//: The document menu's Paste special row: the seven modes as one menu, opened
//: at the caret (the document menu has closed by the time it draws).
function docPasteSpecialMenu() {
  const view = docSurface()?.view;
  const at = view?.coordsAtPos(view.state.selection.main.head);
  openMenuAtPoint(
    DOC_PASTE_SPECIAL.map(([id, label]) => ({ label, run: () => docPasteSpecial(id) })),
    "Paste special",
    at ? at.left : window.innerWidth / 2,
    at ? at.bottom + 4 : window.innerHeight / 3
  );
}

//: **Turn into** (Notion's block menu): the block at the caret, or every line
//: the selection touches, becomes a paragraph, heading, list, task, quote,
//: callout or code block from one place. The markers come from `MD_ACTIONS`
//: (the one table that decides what `#` and `- [ ]` mean); what this adds is
//: the step the toolbar buttons lack, taking the old marker off first, so a
//: heading turned into a list is a list and not `- ## text`. One edit, so
//: one undo.
const DOC_TURN_INTO = [
  ["paragraph", "ph:text-t Paragraph"],
  ["h1", "ph:text-h-one Heading 1"],
  ["h2", "ph:text-h-two Heading 2"],
  ["h3", "ph:text-h-three Heading 3"],
  ["ul", "ph:list-bullets Bulleted list"],
  ["ol", "ph:list-numbers Numbered list"],
  ["task", "ph:check-square To-do list"],
  ["quote", "ph:quotes Quote"],
  ["callout", "ph:warning-circle Callout"],
  ["codeblock", "ph:code-block Code block"],
];
const DOC_BLOCK_MARK = /^(\s*)(?:#{1,6} |[-*+] \[[ xX]\] |[-*+] |\d+[.)] |> \[![\w-]+\][+-]? ?|>+ ?)/;

function docTurnIntoLines(lines, kind) {
  const plain = lines.map((line) => line.replace(DOC_BLOCK_MARK, "$1"));
  const spec = MD_ACTIONS[kind === "callout" ? "quote" : kind];
  if (kind === "paragraph") return plain;
  if (kind === "codeblock") return ["```", ...plain, "```"];
  const marked = plain.map((line) => (line.trim() ? spec.line + line : line));
  if (kind === "callout") {
    const at = marked.findIndex((line) => line.trim());
    //: The title line of `> [!note] `, taken from the callout row of the table.
    if (at >= 0) marked[at] = MD_ACTIONS.callout.block + marked[at].slice(spec.line.length);
    else marked.push(MD_ACTIONS.callout.block.trimEnd());
  }
  return marked;
}

function docTurnInto(kind, boxId = "doc-content") {
  const box = docSurfaceById(boxId);
  if (!box || !DOC_TURN_INTO.some(([id]) => id === kind)) return;
  const { selectionStart: from, selectionEnd: to, value } = box;
  const start = value.lastIndexOf("\n", from - 1) + 1;
  const stop = value.indexOf("\n", to > from && value[to - 1] === "\n" ? to - 1 : to);
  const end = stop === -1 ? value.length : stop;
  const before = value.slice(0, start).split("\n").filter((line) => /^\s*(```|~~~)/.test(line)).length;
  if (before % 2 || /^\s*(```|~~~)/.test(value.slice(start, end))) {
    toast("Move out of the code block first.", "info");
    return;
  }
  docUndoBreak();
  const next = docTurnIntoLines(value.slice(start, end).split("\n"), kind).join("\n");
  box.value = value.slice(0, start) + next + value.slice(end);
  box.setSelectionRange(start, start + next.length);
  finishMarkdownEdit(box, boxId);
}

//: The menu, from the app's pointer-menu recipe. Opened from the selection
//: bar (under its button), the palette (at the caret) or the right-click menu.
function docTurnIntoMenu(boxId = "doc-content", x = null, y = null) {
  const box = docSurfaceById(boxId);
  //: A button as the anchor: hung under it, or above it on the phone's foot bar.
  if (x instanceof Element) {
    const rect = x.getBoundingClientRect();
    const foot = Boolean(x.closest(".doc-phone-bar"));
    [x, y] = [rect.left, foot ? rect.top - 8 : rect.bottom + 4];
  }
  let at = null;
  if (x == null && box?.view) at = box.view.coordsAtPos(box.view.state.selection.main.head);
  openMenuAtPoint(
    DOC_TURN_INTO.map(([id, label]) => ({ label, run: () => docTurnInto(id, boxId) })),
    "Turn into",
    x ?? (at ? at.left : window.innerWidth / 2),
    y ?? (at ? at.bottom + 4 : window.innerHeight / 3)
  );
}

//: **The editor's own right-click menu** (docs6-1026: "paste options on right-click").
//: Cut, Copy, Paste, Paste as (the Paste special modes), Turn into, Select all. Opened by
//: `docEditorMenuAtPoint` (documents.js) after the table's menu and the
//: suggestion popover have declined; Shift+right-click keeps the browser's.
async function docEditorPaste(view) {
  let text = "";
  try {
    text = await navigator.clipboard.readText();
  } catch {
    toast("The browser blocked reading the clipboard. Press Ctrl+V instead.", "info");
    view.focus();
    return;
  }
  view.focus();
  if (!text) return;
  //: One undo step: the break keeps this paste from merging into typing.
  docUndoBreak();
  view.dispatch(view.state.replaceSelection(text.replace(/\r\n?/g, "\n")));
}

(() => {
  //: **Selection to a note** (INBOX 1728, the owner: "highlight sections in a document and turn them into or
  //: append them to a new or existing note"). One body for the selection bar, the right-click menu and the
  //: code editor. The text goes in as a quote (a fenced block in a code file) with a `[[Title]]` line under it,
  //: the back link the notes' wiki-link resolver and the document's backlinks already read. Both ends are one
  //: Undo step: the new note is binned, the appended note gets its old text back.
  function docSelectionNoteBlock(text, doc) {
    const title = String(doc?.title || "this document").replace(/[[\]|\n]/g, " ").replace(/\s+/g, " ").trim() || "this document";
    const code = doc && doc.file_type && doc.file_type !== "md" && doc.file_type !== "txt";
    const body = code
      ? `\`\`\`${doc.file_type}\n${text.replace(/\s+$/, "")}\n\`\`\``
      : text.trim().split("\n").map((line) => (line ? `> ${line}` : ">")).join("\n");
    return `${body}\n\nFrom [[${title}]]`;
  }

  async function docSelectionToNote(surface, mode) {
    const text = surface.value.slice(surface.selectionStart, surface.selectionEnd);
    if (!text.trim()) return void toast("Select some text first.", "info");
    const block = docSelectionNoteBlock(text, currentDoc);
    try {
      if (mode === "new") {
        const entry = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: block, defer_filing: true }) });
        await refreshEntries([entry.id]);
        const action = pushEntryCreateUndo(entry, "Made a note from a selection");
        toastAction("Made a note from the selection.", "Undo", async () => {
          settleUndoFromToast(action);
          await action.undo();
        }, { also: { label: "Open", run: () => flashEntry(entry.id) } });
        return;
      }
      if (typeof pickLibraryItemDialog !== "function") return;
      const chosen = await pickLibraryItemDialog("Add to which note?", { sources: ["note"] });
      if (!chosen) return;
      const whole = await fullEntry(chosen.id);
      const before = { content: whole.content };
      const after = { content: `${whole.content.replace(/\s+$/, "")}\n\n${block}` };
      await apiJson(`/entries/${chosen.id}`, { method: "PUT", body: JSON.stringify(after) });
      const put = (body) => async () => {
        await api(`/entries/${chosen.id}`, { method: "PUT", body: JSON.stringify(body) });
        await refreshEntries([chosen.id]);
      };
      const action = pushUndo("Added a selection to a note", put(before), put(after));
      await refreshEntries([chosen.id]);
      toastAction(`Added to \u201c${chosen.label}\u201d.`, "Undo", async () => {
        settleUndoFromToast(action);
        await action.undo();
      }, { also: { label: "Open", run: () => flashEntry(chosen.id) } });
    } catch (error) {
      toast(error.message || voiceLine("failed", "save that to a note"), true);
    }
  }

  function docSelectionNoteItems(surface) {
    const none = surface.selectionStart === surface.selectionEnd;
    const group = "Selection";
    return [
      { label: "New note from selection", group, disabled: none, title: "Start a note from the selected text, linked back here", run: () => docSelectionToNote(surface, "new") },
      { label: "Add to note\u2026", group, disabled: none, title: "Append the selected text to a note you choose, linked back here", run: () => docSelectionToNote(surface, "add") },
    ];
  }

  //: Under the selection bar's note button: a snapshot of the selection, because the menu takes focus.
  function docSelectionNoteMenu(textarea, button) {
    const frozen = { value: textarea.value, selectionStart: textarea.selectionStart, selectionEnd: textarea.selectionEnd };
    const at = button.getBoundingClientRect();
    openMenuAtPoint(docSelectionNoteItems(frozen), "Selection to a note", at.left, at.bottom);
  }

  //: The block's whole surface (ranked row 37a): what the bar, the menu and the code editor call.
  Object.assign(window, { docSelectionNoteItems, docSelectionNoteMenu });

})();

function docEditorMenuItems(view, x, y) {
  const [cut, copy] = docClipboardMenuItems(view);
  return [
    { ...cut, label: "Cut" },
    { ...copy, label: "Copy" },
    { label: "Paste", group: "Clipboard", title: "Paste the clipboard as plain text", run: () => docEditorPaste(view) },
    //: One "Paste as" row that flies out (owner, 2026-11-10: "I feel like paste should be a submenu"):
    //: eight "Paste as ..." rows made the clipboard group the whole menu. Inside, the rows drop the "Paste".
    {
      label: "Paste as",
      group: "Clipboard",
      items: DOC_PASTE_SPECIAL.map(([id, label]) => ({
        label: label.replace(/^Paste (as (a )?)?(\w)/, (...m) => m[3].toUpperCase()),
        run: () => docPasteSpecial(id),
      })),
    },
    ...docSelectionNoteItems(docSurface()),
    { label: "Turn into", group: "Block", title: "Change the block to a heading, list, quote or code", run: () => docTurnIntoMenu("doc-content", x, y) },
    {
      label: "Select all",
      group: "Block",
      run: () => {
        view.dispatch({ selection: { anchor: 0, head: view.state.doc.length } });
        view.focus();
      },
    },
  ];
}
