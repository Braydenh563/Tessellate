// capture-save.js: saving a note and watching it get filed (offerJumpToNewNote, watchFiling, the filed-by and
// outcome lines, heldOffline, saveEntry, saveEntryAsDraft), moved out of capture-ask.js so the capture tab's first
// paint does not parse them (L-general-153). Bundle `captureSave` (lazy-entries.js); `saveEntry`, `saveEntryAsDraft`
// and `watchFiling` are `installStandIns` stand-ins, so the first Save, Ctrl+Enter or filing watch loads it.

function clearStagedImages(left = "") {
  const kept = captureStagedImages.filter((image) => left.includes(stagedImageUrl(image.key))); // added while the save was away
  for (const image of captureStagedImages.filter((image) => !kept.includes(image))) {
    //: An object URL is a document-lifetime reference to the bytes; dropping
    //: the array alone leaks them for as long as the tab is open.
    if (image.objectUrl) URL.revokeObjectURL(image.objectUrl);
  }
  captureStagedImages = kept;
}

// Human explanations of how a note was filed ("visuals of what happened").
// A "go to it" link beside the save confirmation. Replaced each save, and
// cleared as soon as you start typing the next note.
//: Offered as the note is saved, before the list is read again (`listed`): a filing that settled while the list was
//: being read found no "Go to it" to turn into "Choose category" (`settleCaptureStatus`), and the line ended with none.
function offerJumpToNewNote(saved, status, listed) {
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
  const ask = () => {
    if (allEntries.length !== 1 || !status.querySelector(".jump-to-note")) return;
    status.append(" ", smallButton("ph:chat-circle Ask about it", "Ask your notes; the answer comes from your notes", openAskFromDashboard));
  };
  listed.then(ask, () => {}); // the save's own await reports a list that would not load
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
  try {
    while (Date.now() - started < FILING_WATCH_LIMIT_MS) {
      const wait = FILING_POLL_STEPS[Math.min(step, FILING_POLL_STEPS.length - 1)];
      step += 1;
      await new Promise((r) => setTimeout(r, wait));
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
        const before = filingOutcomeText(standIn);
        const changed = status.category !== standIn.category;
        settleCaptureStatus(status, before);
        if (!quiet) nameMarkBuddyFiled(status, entry.id);
        if (changed && !quiet) {
          const from = standIn.category;
          toastAction(
            `${aiNameNow()} read it and moved it from “${from}” to “${status.category}”.`,
            `Put it back in ${from}`,
            () => moveNotesToCategory([entry.id], from),
          );
        }
        return;
      }
      //: **Said once, where the person is looking** (INBOX 432). The
      //: composer's line and a toast both carried the same sentence, so a
      //: save from Capture read it twice; the toast is for someone who has
      //: left the composer since.
      const shown = settleCaptureStatus(status);
      if (quiet) return;
      nameMarkBuddyFiled(status, entry.id);
      const text = watchFiling.said(status);
      if (status.filed_by === "none" || status.filing_state === "failed") {
        //: The toast offers the same one-tap choices as the saved line, three at most (L-general-614).
        if (!shown) toastAction(text, "Choose category", () => chooseNoteCategory([entry.id], status.category), { also: filingChoices(status).slice(0, 3) });
      } else if (!shown) {
        toastAction(text, "Open it", () => flashEntry(entry.id), { go: { open: "entry", id: entry.id } });
      }
      // The near-duplicate search moved into the same background pass, so
      // this warning arrives here now rather than on the create response.
      // Still purely informational, still never blocking, the note saved.
      if (status.similar) {
        toastAction(`This is close to an existing note, “${status.similar.preview}”.`, "Open it", () => flashEntry(status.similar.id), { go: { open: "entry", id: status.similar.id } });
      }
      return;
    }
  } finally {
    filingWatches.delete(entry.id);
    // The card in the list still says "Filing…" and still shows the holding
    // category until something re-reads it.
    await refreshEntries([entry.id]);
  }
}

//: With no model, why a note waits is said once a session, not per note (L-general-4656).
watchFiling.said = (status) => {
  if (status.filed_by !== "none" || status.held_sensitive || !aiIsOff()) return filingOutcomeText(status);
  const text = watchFiling.explained ? `Saved in “${status.category}”.` : filingOutcomeText(status);
  watchFiling.explained = true;
  return text;
};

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
    return { mark: name, label: name, title: why ? `File it under ${name}. ${why}` : `File it under ${name}`, done: `Filed by you under “${name}”.`, run: () => move(name) };
  });
  const rule = status.held_sensitive?.offer;
  if (rule) {
    const topic = status.held_sensitive.topic;
    choices.push({
      icon: "ph:folders",
      label: `File ${topic} notes into ${rule} from now on`,
      title: `Files ${topic} notes into ${rule}`,
      detail: `Notes that read as ${topic} file themselves into ${rule}. Settings, Filing and pictures lists this rule and can stop it.`,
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
  queueMicrotask(() => saveEntry.seen(line)); // once the line has its buttons
  //: A pick the app is not sure of (`manager.needs_check`) keeps its "Go to it" and
  //: gets the same one-tap alternatives; a pick nothing could make is
  //: replaced by "Choose category".
  const unsurePick = status.filing_check && (status.suggestions || []).length > 0;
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
      const pick = smallButton(`${choice.icon || ""} ${choice.label}`.trim(), choice.title, async () => {
        if (!(await choice.run())) return;
        for (const other of line.querySelectorAll(".capture-suggest")) other.remove();
        line.querySelector(".jump-to-note")?.remove();
        text.nodeValue = choice.done;
      });
      if (choice.mark) pick.prepend(categoryMark(choice.mark));
      if (choice.detail) pick.setAttribute("aria-description", choice.detail);
      pick.classList.add("capture-suggest");
      line.appendChild(pick);
    }
  }
  return line.offsetParent !== null;
}

//: Where a filed note landed, in words that are true for every way it can
//: land. How sure it was is said as doubt or not at all, never as a number (L-general-3201).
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
      ? `Saved in “${status.category}”: no filed notes read like it yet.`
      : `Saved in “${status.category}”: ${aiNameNow()} couldn't decide where it goes.`;
  }
  if (status.filed_by === "user") return `Filed by you under “${status.category}”.`;
  //: **An unsure pick is said as doubt, not as a verdict**, whoever made it: the reason to look, with the
  //: alternatives beside it (`manager.needs_check`, the card's "Check this").
  if (status.filing_check) return `Filed under “${status.category}”, but check it. ${status.why}`;
  //: Filed with no model, from the notes already filed (INBOX 434): said as
  //: what it is, so it is never mistaken for the AI's judgement.
  //: With its why (WORLD_CLASS 23, decision 3): the words shared, the notes
  //: it joins.
  if (status.filed_by === "words") {
    return status.why ? `Filed under “${status.category}”. ${status.why}` : `Filed under “${status.category}”: it reads like your other notes there.`;
  }
  //: A model's filing says why too (L-general-603): the notebook's own evidence for the same category.
  const why = status.filed_by === "ai" && status.why ? ` ${status.why}` : "";
  return `Filed under “${status.category}”.${why}`;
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
      return `Filed under “${saved.category}”: matched by meaning, without a model`;
    case "llm":
      //: **"Atlas, running qwen2.5:7b"**, the form the owner's own decision
      //: names (INBOX 225): the librarian's name is what the app calls
      //: itself, and the model's name stays beside it, because "which model
      //: decided this" is the question this line exists to answer and a
      //: persona name alone would stop answering it.
      return `Filed under “${saved.category}”: decided by ${aiNameNow()}${
        modelStatus && modelStatus.chat_model ? `, running ${modelStatus.chat_model}` : ""
      }`;
    case "user":
      return `Filed by you under “${saved.category}”: ${aiNameNow()} stayed out of it`;
    default:
      return `Saved as “${saved.category}”: ${aiNameNow()} wasn't available to file it`;
  }
}


//: **The note cannot land yet, and is not lost** (INBOX 434, `heldUntil`): held in the outbox
//: (quick-note.js) and the box cleared; staged pictures and files go with it
//: (IndexedDB, L-world-class-115). When storage refuses, the words stay, saying
//: why. Answers whether it said anything.
async function heldOffline(error, body, contentBox, titleBox, sent) {
  if (!heldUntil(error)) return false;
  const status = $("save-status");
  if (!(await noteOutboxAdd(body, { images: captureStagedImages, files: captureStagedFiles }, error, sent.space))) {
    status.textContent = `This could not be saved. Your note is kept here. Save again as soon as ${heldUntil(error)}.`;
    status.classList.add("error");
    return true;
  }
  nextCapture(sent, contentBox, titleBox);
  captureStagedFiles = [];
  renderCaptureFiles();
  //: Said once, by the notice above the box, which has the way to try again (L-general-4800).
  status.textContent = "";
  return true;
}

//: What the form holds as a save starts, for `heldOffline.left` when it ends.
heldOffline.form = () => ({ space: globalThis.activeSpaceId?.(), content: $("entry-content").value, title: $("entry-title")?.value || "", tags: $("entry-tags").value });

//: What is in the form beside what was `sent`. The box takes keys while the save is away, so words added after
//: the sent ones stay as the next note, and text changed any other way stays whole: nothing typed is dropped.
heldOffline.left = (sent) => {
  const now = heldOffline.form();
  const left = Object.fromEntries(Object.keys(now).map((key) => [key, now[key] === sent[key] ? "" : now[key]]));
  if (left.content.startsWith(sent.content)) left.content = left.content.slice(sent.content.length).trimStart();
  return left;
};

//: The form made ready for the next note, whichever way this one went: kept, a draft or held. The caret goes back to
//: the box unless the next note is already begun in the title or the tags, where it stays.
function nextCapture(sent, contentBox, titleBox) {
  const left = heldOffline.left(sent);
  clearStagedImages(left.content);
  resetCaptureForm(contentBox, titleBox, left);
  if (!left.title && !left.tags) focusCaptureBox();
}

//: What a note takes with it when it is saved: its pictures, uploaded, and the reminders its own chips made.
async function captureCarries(payload, content) {
  payload.content = rewriteStagedUrls(content, await commitCaptureImages(content));
  payload.reminder_ids = (await window.noteRings?.ids()) || [];
}

//: **A line under Save that nobody sees confirms nothing** (a tester, 390px: it was at y 848 of 844). Brought on
//: screen whenever it says something; not while the next note is being typed, unless it is an error.
saveEntry.seen = (line) => {
  if (!line.textContent || (!line.classList.contains("error") && $("entry-content")?.value)) return;
  line.scrollIntoView({ block: "nearest" });
};
async function saveEntry() {
  const contentBox = $("entry-content");
  const titleBox = $("entry-title");
  const status = $("save-status");
  const button = $("save-btn");

  const sent = heldOffline.form();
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
    return saveEntry.seen(status);
  }
  if (captureNeedsWords.overLimit(content)) return lazyScript("/js/note-over-limit.js").then(
    async (ok) => ok && (await captureNeedsWords.offerDocument(content, status), saveEntry.seen(status)));
  //: One save at a time, Save and Save as draft together (L-ui-modernisation-436):
  //: a double-click reached the POST twice because the button was only disabled after awaits.
  if (saveEntry.busy) return;
  saveEntry.busy = true;
  const tags = $("entry-tags").value.split(",").map((t) => t.trim()).filter(Boolean);
  let category = await resolveCategoryChoice($("entry-category"));
  if (category === undefined) {
    saveEntry.busy = false;
    return;
  }

  const view = drawSidebar.viewTaken?.($("capture-defaults")) || {};
  category = category || view.category || null;
  if (view.tag && !tags.includes(view.tag)) tags.push(view.tag);

  // Filing in the background is the default, and the reason is the whole
  // point of the preference: filing asks a local model, so on a small
  // machine this form used to sit disabled behind "Filing…" for seconds
  // per note: reported as "the making of new notes was slow and annoying…
  // I feel like the note panels should disappear while filing and
  // continuing in the backend with a popup notification so I dont have to
  // wait twiddling my thumbs". Choosing a category yourself skips it
  // either way: there is nothing to wait for.
  const deferFiling = !category && (prefsCache?.background_filing ?? true);

  const guessed = [...$("capture-defaults").children].filter((c) => c.offsetParent).map((c) => c.value);

  //: Named from the first send: a resend of a lost answer is then the same note, not a second (L-world-class-960).
  const payload = { content, tags, client_key: `n${Math.random()}`,
    category, guessed, document_ids: [...captureDocuments], defer_filing: deferFiling,
    inline_tags: true, ...(view.pinned && { pinned: true }), ...createNoteSafely.lock?.ask() };
  button.disabled = true;
  status.classList.remove("error");
  //: Saving settles at once, so it stays words; the model's wait has the ring.
  if (category || deferFiling) {
    setLabel(status, "ph:spin Saving…");
  } else {
    setLabel(
      status,
      modelStatus && !modelStatus.embedding_ready
        ? "ph:spin Filing… (search by meaning is still starting, so this first one can take longer)"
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
    await captureCarries(payload, content);
    const saved = await apiJson("/entries", { method: "POST", body: JSON.stringify(payload) });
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
    //: Filed at once (a category picked, or the filing ran inline): the companion says where it went now.
    if (saved.filing_state === "pending") watchFiling(saved);
    else nameMarkBuddyFiled(saved, saved.id);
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
    nextCapture(sent, contentBox, titleBox);
    const listed = refreshEntries([saved.id]);
    // Saving from Capture leaves you on Capture, with the note you just wrote
    // now somewhere in a list on another sub-tab. Offer to go to it rather
    // than making you switch tabs and hunt (user request). An offer, not a
    // jump: capturing several thoughts in a row is the common case, and
    // teleporting away after each one would fight that.
    offerJumpToNewNote(saved, status, listed);
    await listed;
    loadSuggestions(); // new categories → fresher recommended questions
  } catch (error) {
    if (await heldOffline(error, payload, contentBox, titleBox, sent)) return;
    status.textContent = error.message;
    status.classList.add("error");
  } finally {
    button.disabled = false;
    saveEntry.busy = false;
    saveEntry.seen(status);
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

  const sent = heldOffline.form();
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
    return saveEntry.seen(status);
  }
  if (captureNeedsWords.overLimit(content)) return lazyScript("/js/note-over-limit.js").then(
    async (ok) => ok && (await captureNeedsWords.offerDocument(content, status), saveEntry.seen(status)));
  const tags = $("entry-tags").value.split(",").map((t) => t.trim()).filter(Boolean);

  if (saveEntry.busy) return;
  saveEntry.busy = true;
  const payload = { content, tags, client_key: `n${Math.random()}`,
    document_ids: [...captureDocuments], is_draft: true, inline_tags: true, defer_filing: true, ...createNoteSafely.lock?.ask() };
  button.disabled = true;
  status.classList.remove("error");
  status.textContent = "Saving as draft…";
  try {
    //: Same commit-then-write order as a full save, a draft is a note with
    //: an id, so its pictures are real from the same moment.
    await captureCarries(payload, content);
    const saved = await apiJson("/entries", { method: "POST", body: JSON.stringify(payload) });
    status.textContent = "Saved as a draft, find it later under Drafts in the sidebar.";
    nextCapture(sent, contentBox, titleBox);
    // A draft is still a note with an id, so staged files attach to it the
    // same way. Doing this here rather than in `resetCaptureForm` is what
    // keeps that function from having to know which of its two callers has
    // already taken the list, see its own comment.
    uploadStagedFiles(saved.id);
    pushEntryCreateUndo(saved, "Saved a draft note");
    await refreshEntries([saved.id]);
  } catch (error) {
    if (await heldOffline(error, payload, contentBox, titleBox, sent)) return;
    status.textContent = error.message;
    status.classList.add("error");
  } finally {
    button.disabled = false;
    saveEntry.busy = false;
    saveEntry.seen(status);
  }
}
