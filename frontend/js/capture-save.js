// capture-save.js: saving a note and watching it get filed (offerJumpToNewNote, watchFiling, the filed-by and
// outcome lines, heldOffline, saveEntry, saveEntryAsDraft), moved out of capture-ask.js so the capture tab's first
// paint does not parse them (L-general-153). Bundle `captureSave` (lazy-entries.js); `saveEntry`, `saveEntryAsDraft`
// and `watchFiling` are `installStandIns` stand-ins, so the first Save, Ctrl+Enter or filing watch loads it.

// Human explanations of how a note was filed ("visuals of what happened").
// A "go to it" link beside the save confirmation. Replaced each save, and
// cleared as soon as you start typing the next note.
function offerJumpToNewNote(saved, status) {
  if (!saved || !saved.id) return;
  const jump = document.createElement("button");
  jump.type = "button";
  jump.className = "ghost small jump-to-note";
  setLabel(jump, "ph:arrow-right Go to it");
  jump.title = "Open this note in your list";
  jump.addEventListener("click", () => flashEntry(saved.id));
  status.append(" ", jump);
  //: The way back to writing, on Capture itself: the Notes dock (and its
  //: New note) is hidden while Capture shows, so the line offers the box
  //: (blind test 2026-10-31, item 9). The same small button as "Go to it".
  status.append(" ", smallButton("ph:pencil-simple Write another", "Back to the box for the next note", focusCaptureBox));
  //: A notebook's first note: the first steps' third, asking, offered here (25c).
  if (allEntries.length === 1) status.append(" ", smallButton("ph:chat-circle Ask about it", "Ask your notes; the answer comes from your notes", openAskFromDashboard));
}

// A note's put-off filing runs after its POST returns, so the composer has
// to find out where it landed some other way. It polls this one endpoint, 
// three fields, no joins, on a widening interval, because the answer
// arrives either in well under a second (a semantic match, no model call)
// or in however long the local model takes, and a fixed 250ms poll would
// spend most of its requests on the gap between those two.
//
// Giving up is deliberately quiet. The note is already saved and already in
// the list; the only thing a timeout costs is the toast, and a notebook
// whose model has gone away should not accumulate error messages for notes
// that saved perfectly well.
const FILING_POLL_STEPS = [400, 600, 900, 1400, 2000, 3000, 4000, 6000, 8000];
//: **Watched until it settles, not for 26 seconds.** Filing waits its turn
//: in the one-at-a-time model queue (core/jobs.py), behind captions and a
//: model that may still be loading, so on a first launch it can take
//: minutes. The poller used to give up after its nine steps without
//: re-reading the list, and the card said "Filing…" forever even once the
//: note was filed (owner, 0.3.31). After the steps it keeps asking every
//: eight seconds for up to ten minutes, and whatever happens it re-reads
//: the list at the end so the card shows what the server says.
const FILING_WATCH_LIMIT_MS = 10 * 60 * 1000;
const filingWatches = new Set();

async function watchFiling(entry, { quiet = false } = {}) {
  if (!entry || filingWatches.has(entry.id)) return;
  filingWatches.add(entry.id);
  const started = Date.now();
  let step = 0;
  //: **A stand-in is followed to the model's answer**
  //: (tests/test_filing_standin_watch.py). A slow model's note is filed by
  //: its words first (`standin`) and the answer replaces it when it lands;
  //: the watch used to stop at the stand-in, so the line said "Health" and
  //: nothing said the model then moved it to Work.
  let standIn = null;
  //: The rest of the filing record (L-general-604): a title for a note with no heading and the notes it reads
  //: close to, each one tap and undoable (bar, Ctrl+Z); a long note's gist is the line. Nothing is written untaken.
  const offerRecord = (offer) => {
    const url = `/entries/${entry.id}`;
    const put = (content) => apiJson(url, { method: "PUT", body: JSON.stringify({ content }) }).then(() => refreshEntries([entry.id]));
    const takeTitle = async () => {
      const before = (await apiJson(url)).content;
      const after = (await apiJson(`${url}/filing/title`, { method: "POST" })).content;
      await refreshEntries([entry.id]);
      pushUndo("Titled a note", () => put(before), () => put(after));
    };
    const link = async (other, body) => {
      const both = () => refreshEntries([entry.id, other.id]);
      const make = async () => { made = await apiJson(`${url}/links`, { method: "POST", body }); await both(); };
      let made = null;
      await make();
      pushUndo("Linked two notes", () => api(`${url}/links/${made.links.find((l) => l.entry_id === other.id)?.link_id}`, { method: "DELETE" }).then(both), make);
    };
    const choices = offer.title ? [{ label: `Title it “${offer.title}”`, title: "Add this as the note's heading", run: takeTitle }] : [];
    for (const other of offer.related || []) {
      const body = JSON.stringify({ target_id: other.id, link_type: other.link_type, reason: other.reason });
      choices.push({ label: `Link “${other.preview}”`, title: `${other.type_label}: ${other.reason}`, run: () => link(other, body) });
    }
    //: A toast closes on a tap, so what is left is offered again: the record can be taken whole.
    const show = (left, words) => {
      if (!left.length) return;
      const [first, ...rest] = left.map((c) => ({ ...c, run: () => c.run().then(() => show(left.filter((x) => x !== c), "The rest filing found for it.")) }));
      toastAction(words, first.label, first.run, { also: rest });
    };
    show(choices, offer.gist ? `In short: ${offer.gist}` : "Filing also found these for it.");
  };
  try {
    while (Date.now() - started < FILING_WATCH_LIMIT_MS) {
      await new Promise((r) => setTimeout(r, FILING_POLL_STEPS[Math.min(step++, FILING_POLL_STEPS.length - 1)]));
      let status;
      try {
        status = await apiJson(`/entries/${entry.id}/filing`, { silent: true });
      } catch {
        return; // deleted, or the server went away, nothing to report
      }
      if (status.filing_state === "pending") continue;
      if (status.filing_state === "standin") {
        if (!standIn) {
          standIn = status;
          settleCaptureStatus(status);
        }
        continue;
      }
      if (standIn) {
        const from = standIn.category;
        settleCaptureStatus(status, filingOutcomeText(standIn));
        if (status.category !== from && !quiet) {
          toastAction(`${aiNameNow()} read it and moved it from “${from}” to “${status.category}”.`, `Put it back in ${from}`, () => moveNotesToCategory([entry.id], from));
        }
        return;
      }
      //: **Said once, where the person is looking** (INBOX 432). The
      //: composer's line and a toast both carried the same sentence, so a
      //: save from Capture read it twice; the toast is for someone who has
      //: left the composer since.
      const shown = settleCaptureStatus(status);
      if (quiet) return;
      const text = filingOutcomeText(status);
      if (status.filed_by === "none" || status.filing_state === "failed") {
        //: The toast offers the same one-tap choices as the saved line, three at most (L-general-614).
        if (!shown) toastAction(text, "Choose category", () => chooseNoteCategory([entry.id], status.category), { also: filingChoices(status).slice(0, 3) });
      } else if (!shown) {
        toastAction(text, "Go to it", () => flashEntry(entry.id), { go: { open: "entry", id: entry.id } });
      }
      // The near-duplicate search moved into the same background pass, so
      // this warning arrives here now rather than on the create response.
      // Still purely informational, still never blocking, the note saved.
      if (status.similar) {
        toastAction(`This is close to an existing note, “${status.similar.preview}”.`, "Open it", () => flashEntry(status.similar.id), { go: { open: "entry", id: status.similar.id } });
      }
      if (status.offer) offerRecord(status.offer);
      return;
    }
  } finally {
    filingWatches.delete(entry.id);
    // The card in the list still says "Filing…" and still shows the holding
    // category until something re-reads it.
    await refreshEntries([entry.id]);
  }
}

//: **The one-tap choices for a note that waits or was filed unsurely**, one list for the saved
//: line and the toast (L-general-614: the toast, the quick-capture card's only word, offered
//: just "Choose category" where the Capture tab offered the categories themselves). The
//: categories its words lean to, then the ones used last (INBOX 434); each carries its why
//: (WORLD_CLASS 23, decision 3). A guess shown as a choice costs a glance; a guess filed is a
//: note lost. Then the standing rule out of the sensitive hold (L-general-599), and last a new
//: category the topic list proposes, made only when pressed (decision 2).
function filingChoices(status) {
  const move = (name) => moveNotesToCategory([status.id], name);
  const choices = (status.suggestions || []).slice(0, 3).map((name) => {
    const why = status.suggestion_reasons?.[name];
    return { icon: "ph:folder", label: name, title: why ? `File it under ${name}. ${why}` : `File it under ${name}`, done: `Filed by you under “${name}”.`, run: () => move(name) };
  });
  const rule = status.held_sensitive?.offer;
  if (rule) {
    const topic = status.held_sensitive.topic;
    choices.push({
      icon: "ph:folders",
      label: `File ${topic} notes into ${rule} from now on`,
      title: `Notes that read as ${topic} file themselves into ${rule}. Settings, Background tasks lists this rule and can stop it.`,
      done: `Filed under “${rule}”. ${topic} notes go there from now on.`,
      run: async () => {
        await setPreference("sensitive_filing", { ...(prefsCache.sensitive_filing || {}), [topic]: rule });
        return move(rule);
      },
    });
  }
  const made = status.proposal?.name;
  if (made) {
    choices.push({ icon: "ph:folder-plus", label: `New: ${made}`, title: `Make the category ${made} and file it there. ${status.proposal.why}`, done: `Filed by you under “${made}”.`, run: () => move(made) });
  }
  return choices;
}

//: The composer's line said "Filing it in the background" until the next
//: save, long after the note had been filed. Replaced only while it still
//: says that, so a newer save's own status is never overwritten.
//: `from` is the text it may replace: the pending line, or the stand-in's
//: line when the model's answer follows it.
function settleCaptureStatus(status, from = filedByText({ filing_state: "pending" })) {
  //: The line's first node is the text; `offerJumpToNewNote` appends its
  //: "Go to it" button after it, and that button stays. Answers whether the
  //: line said it on screen, so the caller knows a toast would repeat it.
  const line = $("save-status");
  const text = line?.firstChild;
  if (!text || text.nodeType !== Node.TEXT_NODE) return false;
  if (text.nodeValue !== from) return false;
  if (line.dataset.entryId && line.dataset.entryId !== String(status.id)) return false;
  text.nodeValue = filingOutcomeText(status);
  //: A pick the app is not sure of (its number under the review line, after
  //: the calibration in `ai/filing_certainty.py`) keeps its "Go to it" and
  //: gets the same one-tap alternatives; a pick nothing could make is
  //: replaced by "Choose category".
  const unsurePick = status.filed_by === "ai" && status.ai_confidence > 0
    && status.ai_confidence < REVIEW_THRESHOLD && (status.suggestions || []).length > 0;
  const nothingFiled = status.filed_by === "none" || status.filing_state === "failed";
  if (nothingFiled || unsurePick) {
    const jump = nothingFiled ? line.querySelector(".jump-to-note") : null;
    if (jump) {
      const choose = jump.cloneNode(false);
      setLabel(choose, "ph:folder-open Choose category");
      choose.title = "Pick this note's category yourself";
      choose.addEventListener("click", () => chooseNoteCategory([status.id], status.category));
      jump.replaceWith(choose);
    }
    //: **One tap to file it** (INBOX 434): the same choices the toast offers (`filingChoices`).
    for (const choice of filingChoices(status)) {
      const pick = smallButton(`${choice.icon} ${choice.label}`, choice.title, async () => {
        if (!(await choice.run())) return;
        for (const other of line.querySelectorAll(".capture-suggest")) other.remove();
        line.querySelector(".jump-to-note")?.remove();
        text.nodeValue = choice.done;
      });
      pick.classList.add("capture-suggest");
      line.appendChild(pick);
    }
  }
  return line.offsetParent !== null;
}

//: Where a filed note landed, in words that are true for every way it can
//: land. A confidence is only quoted when something actually decided.
function filingOutcomeText(status) {
  if (status.filing_state === "failed") {
    return `Saved in “${status.category}”: ${aiNameNow()} couldn't file it.`;
  }
  //: Filed by its words while the model is still reading it: said as a
  //: holding place, since the model's answer may move it.
  if (status.filing_state === "standin") {
    return `Filed under “${status.category}” for now: ${aiNameNow()} is still reading it.`;
  }
  //: Health, money, family, the law and identity wait for the person
  //: (WORLD_CLASS 23, decision 6; Settings can let them file).
  if (status.filed_by === "none" && status.held_sensitive?.topic && !status.waits_why) {
    return `Saved in “${status.category}”: it reads as ${status.held_sensitive.topic}, so it waits for you to choose.`;
  }
  //: The words' own reason for waiting, the same line the hint said
  //: (INBOX 1583: "A close call between Hobbies and Study, ...").
  //: The line starts "It", "A" or "Not", never a name, so the lower case is safe.
  if (status.filed_by === "none" && status.waits_why) {
    return `Saved in “${status.category}”: ${status.waits_why[0].toLowerCase()}${status.waits_why.slice(1)}`;
  }
  if (status.filed_by === "none") {
    return aiIsOff()
      ? `Saved in “${status.category}”: no AI model is running to file it.`
      : `Saved in “${status.category}”: ${aiNameNow()} couldn't decide where it goes.`;
  }
  if (status.filed_by === "user") return `Filed by you under “${status.category}”.`;
  //: Filed with no model, from the notes already filed (INBOX 434): said as
  //: what it is, so it is never mistaken for the AI's judgement.
  //: With its why (WORLD_CLASS 23, decision 3): the words shared, the notes
  //: it joins.
  if (status.filed_by === "words") {
    return status.why ? `Filed under “${status.category}”. ${status.why}` : `Filed under “${status.category}”: it reads like your other notes there.`;
  }
  //: **A low number is said as doubt, not as a verdict.** The number is the
  //: app's calibrated estimate (a small model's own figure is never shown as
  //: it said it), so under the review line the line asks for a look and the
  //: alternatives come beside it.
  if (status.ai_confidence > 0 && status.ai_confidence < REVIEW_THRESHOLD) {
    return `Filed under “${status.category}”, but only ${status.ai_confidence}% sure. Pick another if it is wrong.`;
  }
  //: A model's filing says why too (L-general-603): the notebook's own evidence for the same category.
  const why = status.filed_by === "ai" && status.why ? ` ${status.why}` : "";
  return status.ai_confidence
    ? `Filed under “${status.category}” (${status.ai_confidence}% sure).${why}`
    : `Filed under “${status.category}”.${why}`;
}

function filedByText(saved) {
  if (saved.filing_state === "pending") {
    //: UX-17 (audit 2026-10-05): with no model known to be running, the
    //: background filing is by the notes already filed, so it says so rather
    //: than promising the AI the status bar says is off.
    return modelStatus?.model_ready
      ? "Saved. Filing it in the background, keep writing."
      : "Saved. Filing it by your other notes, keep writing.";
  }
  switch (saved.filed_by) {
    case "semantic-match":
      return `Filed under “${saved.category}” (${saved.ai_confidence}% sure): matched by meaning, no AI call needed`;
    case "llm":
      //: **"Atlas, running qwen2.5:7b"**, the form the owner's own decision
      //: names (INBOX 225): the librarian's name is what the app calls
      //: itself, and the model's name stays beside it, because "which model
      //: decided this" is the question this line exists to answer and a
      //: persona name alone would stop answering it.
      return `Filed under “${saved.category}” (${saved.ai_confidence}% sure): decided by ${aiNameNow()}${
        modelStatus && modelStatus.chat_model ? `, running ${modelStatus.chat_model}` : ""
      }`;
    case "user":
      return `Filed by you under “${saved.category}”: ${aiNameNow()} stayed out of it`;
    default:
      return `Saved as “${saved.category}”: ${aiNameNow()} wasn't available to file it`;
  }
}


//: **The server is gone, not the note** (INBOX 434): held in the outbox
//: (quick-note.js) and the box cleared; staged pictures and files go with it
//: (IndexedDB, L-world-class-115). When storage refuses, the words stay, saying
//: why. Answers whether it said anything.
async function heldOffline(error, body, contentBox, titleBox) {
  if (!(error instanceof TypeError)) return false;
  const status = $("save-status");
  if (!(await noteOutboxAdd(body, { images: captureStagedImages, files: captureStagedFiles }))) {
    status.textContent = "The server is not answering. Your note is kept here; save again when it is back.";
    status.classList.add("error");
    return true;
  }
  clearStagedImages();
  captureStagedFiles = [];
  resetCaptureForm(contentBox, titleBox);
  focusCaptureBox();
  status.textContent = "Saved on this device. It goes into your notebook as soon as the server answers.";
  return true;
}

async function saveEntry() {
  const contentBox = $("entry-content");
  const titleBox = $("entry-title");
  const status = $("save-status");
  const button = $("save-btn");

  const content = withTitle(contentBox.value.trim(), titleBox?.value);
  if (!content) {
    //: No exclamation mark (the copy rule), and it clears itself the moment
    //: anything is typed. Reported on 2026-09-09: "the words 'write something
    //: first' is at the bottom of the note capture tab when I didnt do
    //: anything?? maybe I fumbled a button." Nothing ever cleared this line,
    //: so one press of Save (or of Ctrl+S, which reaches the same button) on
    //: an empty box left an error sitting under the composer for the rest of
    //: the session, long after it had stopped being true.
    captureNeedsWords();
    return;
  }
  if (captureNeedsWords.overLimit(content)) return;
  //: One save at a time, Save and Save as draft together (L-ui-modernisation-436):
  //: a double-click reached the POST twice because the button was only disabled after awaits.
  if (saveEntry.busy) return;
  saveEntry.busy = true;
  const tags = $("entry-tags").value.split(",").map((t) => t.trim()).filter(Boolean);
  const category = await resolveCategoryChoice($("entry-category"));
  if (category === undefined) {
    saveEntry.busy = false;
    return;
  }

  // Filing in the background is the default, and the reason is the whole
  // point of the preference: filing asks a local model, so on a small
  // machine this form used to sit disabled behind "Filing…" for seconds
  // per note: reported as "the making of new notes was slow and annoying…
  // I feel like the note panels should disappear while filing and
  // continuing in the backend with a popup notification so I dont have to
  // wait twiddling my thumbs". Choosing a category yourself skips it
  // either way: there is nothing to wait for.
  const deferFiling = !category && (prefsCache?.background_filing ?? true);

  const payload = { content, tags, category, document_ids: [...captureDocuments], defer_filing: deferFiling, inline_tags: true, ...createNoteSafely.lock?.ask() };
  button.disabled = true;
  status.classList.remove("error");
  //: Saving settles at once, so it stays words; the model's wait has the ring.
  if (category || deferFiling) {
    setLabel(status, "ph:spin Saving…");
  } else {
    setLabel(
      status,
      modelStatus && !modelStatus.embedding_ready
        ? "ph:spin Filing… (the search AI is still warming up, this first one can take longer)"
        : "ph:spin Filing… (Atlas is reading and categorising your note)",
    );
  }
  try {
    //: **The pictures go up before the note does.** They were staged as
    //: `staged:<key>` urls while the note had no id (see `captureStagedImages`);
    //: this is the moment the user commits, so the bytes are uploaded and every
    //: placeholder in the text is replaced with the url the upload returned.
    //: A failure throws out of here and the save stops with the reason, a note
    //: saved with a dead `staged:` url in it would be a broken picture forever,
    //: and dropping the picture silently would be worse.
    const stagedUrls = await commitCaptureImages();
    payload.content = rewriteStagedUrls(content, stagedUrls);
    const saved = await apiJson("/entries", { method: "POST", body: JSON.stringify(payload) });
    clearStagedImages();
    status.textContent = filedByText(saved);
    //: Which note this line is about: three notes saved in a row each poll
    //: for their own filing, and the first answer used to overwrite the
    //: line the third save had just written (measured, INBOX 432).
    status.dataset.entryId = String(saved.id);
    //: Undo is on the stack the moment the note exists, not after the list
    //: refreshes below: Ctrl+Z pressed in that gap found an empty stack and did
    //: nothing (e2e capture-filing "Undo takes a new note back").
    pushUndo(
      "Created a note",
      async () => {
        await api(`/entries/${saved.id}`, { method: "DELETE" });
        await refreshEntries([saved.id]);
      },
      async () => {
        await api(`/entries/${saved.id}/restore`, { method: "POST" });
        await refreshEntries([saved.id]);
      }
    );
    if (saved.filing_state === "pending") watchFiling(saved);
    // The note finally has an id, which is the only thing the staged files
    // were ever waiting for. Not awaited: the composer is already clear and
    // the toasts report per file, making Save wait on N uploads would put
    // back exactly the blocking this session removed from filing.
    uploadStagedFiles(saved.id);
    if (saved.similar) {
      // Duplicate detection (Wave B): informational, never blocking.
      toast(
        `Heads up: this is ${Math.round(saved.similar.similarity * 100)}% similar ` +
          `to an existing note, “${saved.similar.preview}”`
      );
    }
    resetCaptureForm(contentBox, titleBox);
    focusCaptureBox();
    await refreshEntries([saved.id]);
    loadSuggestions(); // new categories → fresher recommended questions
    // Saving from Capture leaves you on Capture, with the note you just wrote
    // now somewhere in a list on another sub-tab. Offer to go to it rather
    // than making you switch tabs and hunt (user request). An offer, not a
    // jump: capturing several thoughts in a row is the common case, and
    // teleporting away after each one would fight that.
    offerJumpToNewNote(saved, status);
  } catch (error) {
    if (await heldOffline(error, payload, contentBox, titleBox)) return;
    status.textContent = error.message;
    status.classList.add("error");
  } finally {
    button.disabled = false;
    saveEntry.busy = false;
  }
}

// "No option to save a note as a draft in the capture section" (user-
// reported). is_draft already existed as a note field, the text-selection
// popup, the Writing Room, and "save this answer as a draft note" in chat
// all set it: but the primary capture box had no path to it. Deliberately
// skips category resolution: a draft is "save this fast, decide later", the
// same reasoning the other three draft-creating call sites already use, 
// none of them file a category either.
async function saveEntryAsDraft() {
  const contentBox = $("entry-content");
  const titleBox = $("entry-title");
  const status = $("save-status");
  const button = $("save-draft-btn");

  const content = withTitle(contentBox.value.trim(), titleBox?.value);
  if (!content) {
    //: No exclamation mark (the copy rule), and it clears itself the moment
    //: anything is typed. Reported on 2026-09-09: "the words 'write something
    //: first' is at the bottom of the note capture tab when I didnt do
    //: anything?? maybe I fumbled a button." Nothing ever cleared this line,
    //: so one press of Save (or of Ctrl+S, which reaches the same button) on
    //: an empty box left an error sitting under the composer for the rest of
    //: the session, long after it had stopped being true.
    captureNeedsWords();
    return;
  }
  if (captureNeedsWords.overLimit(content)) return;
  const tags = $("entry-tags").value.split(",").map((t) => t.trim()).filter(Boolean);

  if (saveEntry.busy) return;
  saveEntry.busy = true;
  const payload = { content, tags, document_ids: [...captureDocuments], is_draft: true, inline_tags: true, defer_filing: true, ...createNoteSafely.lock?.ask() };
  button.disabled = true;
  status.classList.remove("error");
  status.textContent = "Saving as draft…";
  try {
    //: Same commit-then-write order as a full save, a draft is a note with
    //: an id, so its pictures are real from the same moment.
    const stagedUrls = await commitCaptureImages();
    payload.content = rewriteStagedUrls(content, stagedUrls);
    const saved = await apiJson("/entries", { method: "POST", body: JSON.stringify(payload) });
    clearStagedImages();
    status.textContent = "Saved as a draft, find it later under Drafts in the sidebar.";
    resetCaptureForm(contentBox, titleBox);
    focusCaptureBox();
    // A draft is still a note with an id, so staged files attach to it the
    // same way. Doing this here rather than in `resetCaptureForm` is what
    // keeps that function from having to know which of its two callers has
    // already taken the list, see its own comment.
    uploadStagedFiles(saved.id);
    pushEntryCreateUndo(saved, "Saved a draft note");
    await refreshEntries([saved.id]);
  } catch (error) {
    if (await heldOffline(error, payload, contentBox, titleBox)) return;
    status.textContent = error.message;
    status.classList.add("error");
  } finally {
    button.disabled = false;
    saveEntry.busy = false;
  }
}
