// note-cards-late.js: functions of note-cards.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

// The row menu's "Move to bin", as one function, because the phone's swipe
// (`initRowSwipe`) is the same action from a different gesture and must not
// carry a second copy of it. Instant + one-click Undo, soft delete
// underneath (Wave J). Also on the global undo stack (status bar / Ctrl+Z),
// so it survives past the toast's own timeout.
//: Move to bin keeps keyboard focus (W8): the neighbour is taken before the delete and focused only if focus was lost.
async function binNoteWithUndo(entry) {
  const list = document.getElementById("entry-list");
  const rows = list ? entryListItems(list) : [];
  const at = rows.findIndex((row) => row.dataset.id === String(entry.id));
  //: A neighbour folded into a run (L-world-class-873) is opened for its edge row.
  const near = rows[at + 1] || rows[at - 1];
  const heirId = near && (near.dataset.id ?? noteWindow.fill(near, near === rows[at - 1]).dataset.id);
  //: **A row that goes fades out first** (L462, the removal half of ledger
  //: 1538): the list redraws whole, so the row it is leaving fades while the
  //: delete is sent, and the redraw takes it away. `--ui-slow` is 0s under
  //: reduced motion, so there nothing plays. Script, not a class: the boot
  //: sheet is at its cap.
  const leaving = rows[at];
  const leave = uiTiming("exit");
  const faded = leaving && leave.duration ? leaving.animate([{ opacity: 1 }, { opacity: 0 }], { ...leave, fill: "forwards" }).finished.catch(() => {}) : null;
  await api(`/entries/${entry.id}`, { method: "DELETE" });
  //: Before the fade, so Ctrl+Z during it is for this note.
  const restoreIt = async () => {
    await api(`/entries/${entry.id}/restore`, { method: "POST" });
    await refreshEntries([entry.id]);
  };
  const binIt = async () => {
    await api(`/entries/${entry.id}`, { method: "DELETE" });
    await refreshEntries([entry.id]);
  };
  const action = pushUndo("Moved a note to the bin", restoreIt, binIt);
  await faded;
  await refreshEntries([entry.id]);
  const held = document.activeElement;
  if (at >= 0 && (!held || held === document.body || !held.isConnected)) {
    const heir = heirId && list.querySelector(`:scope > li[data-id="${heirId}"]`);
    //: The last row of a filtered list leaves the list's own empty state to focus, not the capture box: a text
    //: field keeps Ctrl+Z for itself, so the undo could not be reached from there (L-general-463).
    const empty = ["no-match-message", "empty-message"].map((id) => document.getElementById(id)).find((el) => el && !el.classList.contains("hidden"));
    if (empty && !heir) empty.tabIndex = -1;
    (heir || empty || document.getElementById("capture-bar-input"))?.focus();
  }
  window.nameMarkBuddyReact?.("binned");
  toastAction(`Moved “${noteNamePlain(entry.content, 40) || "a note"}” to the bin.`, "Undo", async () => {
    settleUndoFromToast(action);
    await restoreIt();
    toast(`Restored “${noteNamePlain(entry.content, 40) || "a note"}”.`);
  }, { also: GO_TO_BIN });
}

//: **The star that says a note is a favourite, in both states.**
//:
//: Reported with a screenshot: the active one rendered as an **empty circle**
//:, no glyph at all. The cause is worth stating because it is a whole class
//: of bug, not one icon: the off state asked for `ph:star` and the on state
//: for `ph:star-slash`, and **`star-slash` is not in this app's vendored
//: Phosphor subset.** A missing glyph in an icon font is not an error, the
//: character simply has nothing to draw, so it fails silently, looks like a
//: styling problem, and nothing in the suite could see it. One icon name out
//: of 176 was wrong and there was no way to know. `tests/test_icon_names.py`
//: now checks every one against the font.
//:
//: The fix is also the better design. A slashed star means "remove", which is
//: a *verb* on a control whose job is to show *state*; every app the user has
//: ever used shows a favourite as a star that has changed colour. So both
//: states draw `ph:star` and the difference is `is-favourite`, plus
//: `aria-pressed`, which is what makes the state readable without the colour.
//: A meeting note (INBOX 644): typed Meeting, or tagged `meeting` as every
//: meeting is (`entry/meetings.py`'s `is_meeting`, the same two tests).
function noteIsMeeting(entry) {
  return entry.tags.includes("meeting") || /^meeting$/i.test(entry.properties?.type?.[0] || "");
}

//: A deduced link reason's confidence as a word, not a percentage (ledger
//: 943): a percentage claimed a precision the guess does not have. Used
//: by the card's link chips and the graph's line tooltip and peek.
function deducedStrength(confidence) {
  if (confidence >= 0.75) return "a strong guess";
  if (confidence >= 0.5) return "a fair guess";
  return "a loose guess";
}

//: Take, discard or restore a suggested tag: tag-suggest.js's
//: `answerSuggestedTags` (lazy: the boot gzip ratchet), fetched on the press.
function answerTags(entry, body) {
  ensureModule("tagSuggest").then(() => answerSuggestedTags(entry, body));
}

//: Take or dismiss part of what filing offered beside the tags (L-general-604):
//: the title (written as the note's first line) or a related note (linked with
//: its type). A dismissal is kept on the note, so it is not offered again; each
//: answer is a step on the stack, its Undo posting `undo` (the title or link
//: offered again, a take's heading or link removed) and its redo the answer.
async function answerFilingOffer(entry, body, undo, label, done) {
  const post = (answer) => () => apiJson(`/entries/${entry.id}/filing-offer`, { method: "POST", body: JSON.stringify(answer) }).then(() => refreshEntries([entry.id]));
  try {
    await post(body)();
    offerUndo(label, done, post(undo), post(body), { record: false });
  } catch (error) {
    toast(error.message || voiceLine("failed", "answer the suggestion"), true);
  }
}

//: The filing offer's parts as split-chip items: the title first, then each related note with its link type and why.
answerFilingOffer.items = (offer) => [
  ...(offer.title ? [{
    key: "title", label: `ph:plus Title: ${offer.title}`, name: `Use the title ${offer.title}`,
    title: `Use "${offer.title}" as the title`, take: { take_title: true },
    drop: { drop_title: true }, undo: { restore_title: true }, done: "Title added.", dropped: "Won't suggest this title again.",
    dismissName: "Dismiss the title", dismissTitle: "Don't suggest a title for this note",
  }] : []),
  ...(offer.links || []).map((link) => {
    const kind = (link.type_label || "Related").toLowerCase();
    return {
      key: `link-${link.id}`, label: `ph:link Link: ${link.name}`, name: `Link to ${link.name} as ${kind}`,
      title: `Link to "${link.name}" as ${kind}. ${link.why}.`, take: { take_link: link.id },
      drop: { drop_link: link.id }, undo: { restore_link: link.id }, done: `Linked to ${link.name}.`,
      dropped: `Won't suggest linking ${link.name} again.`, dismissName: `Dismiss the link to ${link.name}`,
      dismissTitle: `Don't suggest linking ${link.name}`,
    };
  }),
];

answerFilingOffer.take = (entry, item) => answerFilingOffer(entry, item.take, { ...item.undo, unlink: true }, `Took a suggestion: ${item.name}`, item.done);

//: A card's offer chips (entry-card.js, after the suggested tags): each the same split chip as a suggested tag,
//: folded into "+N" with them when the line is full. `rowOn` is the card's own delegated listener.
answerFilingOffer.chips = (entry, meta, rowOn, options) => {
  if (!options.actions || entry.is_board || !entry.filing_offer) return;
  for (const item of answerFilingOffer.items(entry.filing_offer)) {
    const group = chip("", "tag suggested-tag filing-offer");
    group.replaceChildren();
    group.dataset.offer = item.key;
    group.offerItem = item;
    group.menuItem = { label: item.label, title: item.title, group: "Suggested", run: () => answerFilingOffer.take(entry, item) };
    const half = (cls, label, title, name, run) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = cls;
      setLabel(button, label);
      button.title = title;
      button.setAttribute("aria-label", name);
      rowOn(button, "click", (event) => {
        event.stopPropagation();
        run();
      });
      group.appendChild(button);
    };
    half("suggested-tag-take", item.label, item.title, item.name, () => answerFilingOffer.take(entry, item));
    half("suggested-tag-dismiss", "ph:x", item.dismissTitle, item.dismissName,
      () => answerFilingOffer(entry, item.drop, item.undo, `Turned down a suggestion: ${item.name}`, item.dropped));
    meta.appendChild(group);
  }
};

//: The same chips on a card already drawn (`rest`), where a whole draw puts them: after the suggested tags.
answerFilingOffer.late = (entry, meta, rowOn, options) => {
  const chips = document.createDocumentFragment();
  answerFilingOffer.chips(entry, chips, rowOn, options);
  if (!chips.childElementCount) return;
  [...meta.querySelectorAll(":scope > :is(.suggested-tag, .note-meta-more)")].pop().after(chips);
  return meta; // a longer line: `rest.read` fits every one it drew together
};

//: **The app asks about a filing it is not sure of** (L-general-3201): one "Check this" beside the category, its menu the
//: reason, the runner-up, keep it or choose another. The verdict is the server's (`manager.needs_check`), so no line is
//: typed here; a row that only shows a note asks nothing, since nothing could be answered there.
filingChoiceChips.check = function filingCheckChip(entry, options) {
  if (!options.actions || !entry.filing_check) return null;
  const mark = chip("ph:warning Check this", "review", (event) => {
    event.stopPropagation();
    openFilingCheckMenu(mark, entry);
  });
  mark.setAttribute("aria-haspopup", "menu");
  mark.setAttribute("aria-label", `Check this: not sure ${entry.category} is right`);
  mark.title = `Not sure ${entry.category} is right`;
  return mark;
};

//: Keep the category a note is in: it becomes the person's, and the note is not asked about again.
filingChoiceChips.keep = async function keepFiling(entry) {
  const where = entry.category || "Uncategorised";
  const set = async (accepted) => {
    await apiJson(`/entries/${entry.id}/filing`, { method: "POST", body: JSON.stringify({ accepted }) });
    await refreshEntries([entry.id]);
  };
  try {
    await set(true);
  } catch (error) {
    toast(error.message, true);
    return false;
  }
  const message = `Kept in ${where}.`;
  const action = pushUndo(message, () => set(false), () => set(true));
  toastAction(message, "Undo", async () => {
    settleUndoFromToast(action);
    await set(false).catch((error) => toast(error.message, true));
  });
  return true;
};

//: **A card that waits for a category offers it in one press** (owner, 2026-12-22): up to two categories the
//: note's words point to, and a new one where they point to none, right after "Needs a category"; a filing the app is
//: not sure of offers its runner-up the same way, right after "Check this". Nothing is made until a chip is pressed;
//: a move's own Undo takes a new category away again.
function filingChoiceChips(entry, categoryChip, rowOn, options) {
  if (!options.actions || !categoryChip?.matches(".held-mark, .review")) return;
  const draw = () => {
    const kept = entry.filing_choices;
    if (!kept || !categoryChip.parentElement) return;
    if (kept.check) categoryChip.title = kept.check;
    const items = kept.categories.map((c) => ({ name: c.name, lead: () => categoryMark(c.name), label: `File in ${c.name}`, title: `File it under ${c.name}. ${c.why}` }));
    if (kept.new) items.push({ name: kept.new.name, label: `ph:folder-plus New: ${kept.new.name}`, title: `Make the category ${kept.new.name} and file it there. ${kept.new.why}` });
    categoryChip.after(...items.map((item) => {
      const group = chip("", "tag suggested-tag filing-offer filing-choice");
      const take = document.createElement("button");
      take.type = "button";
      take.className = "suggested-tag-take";
      setLabel(take, item.label);
      if (item.lead) take.prepend(item.lead());
      take.title = item.title;
      const run = () => moveNotesToCategory([entry.id], item.name);
      rowOn(take, "click", (event) => {
        event.stopPropagation();
        run();
      });
      group.replaceChildren(take);
      group.menuItem = { label: item.label, lead: item.lead, title: item.title, group: "Suggested", run };
      return group;
    }));
  };
  if (entry.filing_choices !== undefined) return draw();
  filingChoiceChips.waiting.set(entry, draw);
  filingChoiceChips.due ||= setTimeout(filingChoiceChips.read, 0);
}
Object.assign(filingChoiceChips, {
  waiting: new Map(),
  due: 0,
  //: The cards of one draw are one read. A read that fails is asked again by the next draw.
  async read() {
    filingChoiceChips.due = 0;
    const rows = [...filingChoiceChips.waiting];
    filingChoiceChips.waiting = new Map();
    for (let from = 0; from < rows.length; from += 100) {
      const batch = rows.slice(from, from + 100);
      const got = await apiJson(`/entries/filing-offer/choices?ids=${batch.map(([entry]) => entry.id).join(",")}`, { silent: true }).catch(() => null);
      if (!got) continue;
      for (const [entry, draw] of batch) {
        entry.filing_choices = got[entry.id] || null;
        draw();
      }
      //: The rows on the page: one folded into a run is fitted as its run opens.
      const ids = new Set(batch.map(([entry]) => String(entry.id)));
      const drawn = [...document.querySelectorAll("#entry-list li[data-id]")].filter((row) => ids.has(row.dataset.id));
      fitNoteMetas(drawn.map((row) => row.querySelector(".entry-meta")).filter(Boolean));
    }
  },
});

//: **A row of the list's background pages says how many links it has, not which** (`trimmed`: `/entries?light=1`; links
//: and offers were half of what a start downloaded, for cards nobody scrolled to). The card that draws one asks here:
//: the cards of one draw are one read, with the list's next rows on both sides so a scroll finds theirs in. The
//: answer fills the row itself, so a redraw asks nothing; a read that fails is asked again by the next draw.
answerFilingOffer.rest = (entry, draw) => {
  const { waiting } = answerFilingOffer.rest;
  if (waiting.has(entry)) return waiting.get(entry).push(draw);
  waiting.set(entry, [draw]);
  if (!answerFilingOffer.rest.due) answerFilingOffer.rest.due = setTimeout(answerFilingOffer.rest.read, 0);
};
Object.assign(answerFilingOffer.rest, {
  waiting: new Map(),
  asked: new Set(),
  ahead: 50,
  async read() {
    const { waiting, asked, ahead } = answerFilingOffer.rest;
    answerFilingOffer.rest.due = 0;
    const rows = [...waiting.keys()].filter((entry) => !asked.has(entry)).slice(0, REFRESH_ENTRIES_MAX - ahead);
    if (!rows.length) return;
    const list = (noteWindow.items || []).map(([entry]) => entry);
    const at = new Set(rows);
    const first = list.findIndex((entry) => at.has(entry));
    const bare = (entry) => entry.trimmed && !waiting.has(entry);
    const near = first < 0 ? [] : [...list.slice(0, first).filter(bare).slice(-ahead / 2), ...list.slice(first).filter(bare).slice(0, ahead / 2)];
    for (const entry of near) rows.push(entry), waiting.set(entry, []);
    for (const entry of rows) asked.add(entry);
    const whole = await apiJson(`/entries?ids=${rows.map((entry) => entry.id).join(",")}&preview=300`, { silent: true }).catch(() => []);
    const byId = new Map(whole.map((row) => [row.id, row]));
    const longer = [];
    for (const entry of rows) {
      const draws = waiting.get(entry);
      waiting.delete(entry);
      asked.delete(entry);
      const row = byId.get(entry.id);
      if (!row) continue;
      Object.assign(entry, { links: row.links, filing_offer: row.filing_offer });
      delete entry.trimmed;
      delete entry.links_total;
      for (const draw of draws) longer.push(draw());
    }
    fitNoteMetas(longer.filter(Boolean));
    if (waiting.size > asked.size) answerFilingOffer.rest.read();
  },
});

//: True when a card's gist is just the note's own opening (compared as plain words), so it is drawn once (L-ui-modernisation-495).
function gistRepeatsOpening(gist, content) {
  const plain = (t) => stripMarkdownPreview(String(t || "")).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  const g = plain(gist);
  const opens = (text) => plain(text.slice(0, g.length * 3 + 40)).startsWith(g);
  //: The card draws a titled note's body without its title line, so the text under that line is an opening too (L-chat-711).
  const whole = stripFrontmatter(String(content || "")).trimStart();
  return g.length > 0 && (opens(whole) || opens(whole.replace(/^[^\n]*\n+/, "")));
}

//: **Tags are chips with one input** (INBOX 606, the owner: the edit form
//: "still feels off", with a long comma field in the screenshot). One field for
//: the note's edit form and the graph's card (owner, 2026-12-22: the card had a
//: bordered box holding "university" beside chips and small capitals).
//: The comma string the save reads stays in `store`, a hidden input; Enter, a
//: comma or leaving the field makes a chip of what was typed; Backspace in an
//: empty field takes the last. Used names come from the tag list (tag-suggest.js).
//: **No well, no leading '#'** (INBOX 616: a boxed field with a '#' icon beside
//: chips that each say '#', and no room inside it): chips and input on one line.
//: `open(tag)`: a chip's words open the tag and its x removes it; without it a
//: press on the chip removes it. `plus`: the input waits behind a small +.
//: `done()`: Enter with nothing typed.
function tagChipsField(store, { changed, typed = null, open = null, plus = false, done = null }) {
  const field = document.createElement("div");
  field.className = "tag-field note-edit-tags";
  const input = document.createElement("input");
  input.type = "text";
  input.className = "note-edit-tag-input";
  input.placeholder = "Add tag";
  input.setAttribute("aria-label", "Add a tag");
  input.autocomplete = "off";
  field.append(input);
  const names = (text) => text.split(",").map((t) => t.trim().replace(/^#/, "")).filter(Boolean);
  const list = () => names(store.value);
  input.heldTags = list;
  const set = (tags) => {
    store.value = [...new Set(tags)].join(", ");
    changed();
    draw();
  };
  const commit = () => {
    const words = names(input.value);
    input.value = "";
    if (!words.length) return;
    set([...list(), ...words]);
    //: A tag just entered: the tag list (tag-suggest.js) stays shut until the
    //: next key or press in the field, rather than opening every tag over Save.
    input.dataset.tagged = "1";
  };
  const add = plus ? smallButton("ph:plus", "Add a tag", () => shut(false)) : null;
  const shut = (closed) => {
    input.classList.toggle("hidden", closed);
    add.classList.toggle("hidden", !closed);
    (closed ? add : input).focus({ preventScroll: true });
  };
  if (add) {
    add.classList.add("tag-field-plus");
    field.append(add);
    input.classList.add("hidden");
  }
  const remove = (tag) => {
    set(list().filter((t) => t !== tag));
    (add && !add.classList.contains("hidden") ? add : input).focus();
  };
  const chipFor = (tag) => {
    const mark = Object.assign(document.createElement("i"), { className: "ph ph-x" });
    if (!open) {
      const whole = chip(`#${tag}`, "tag", () => remove(tag));
      whole.append(mark);
      whole.title = `Remove #${tag}`;
      whole.setAttribute("aria-label", `Remove tag ${tag}`);
      return whole;
    }
    //: Two sibling buttons in one chip, as a suggested tag is: never a button holding a button.
    const pair = document.createElement("span");
    pair.className = "chip tag tag-pair";
    const words = Object.assign(document.createElement("button"), { type: "button", className: "tag-pair-open", textContent: `#${tag}`, title: `Notes tagged #${tag}` });
    words.addEventListener("click", () => open(tag));
    const drop = Object.assign(document.createElement("button"), { type: "button", className: "tag-pair-drop", title: `Remove #${tag}` });
    drop.setAttribute("aria-label", `Remove tag ${tag}`);
    drop.append(mark);
    drop.addEventListener("click", () => remove(tag));
    pair.append(words, drop);
    return pair;
  };
  function draw() {
    for (const old of field.querySelectorAll(".chip")) old.remove();
    for (const tag of list()) field.insertBefore(chipFor(tag), input);
    if (add) setLabel(add, list().length ? "ph:plus" : "ph:plus Tag");
  }
  //: The app giving focus back after a redraw is no press (1682).
  for (const type of ["focus", "pointerdown"]) input.addEventListener(type, (e) => (e.type === "focus" && restoreFocusTo.giving) || delete input.dataset.tagged);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !input.value.trim() && done) {
      event.preventDefault();
      done();
    } else if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      commit();
    } else if (event.key === "Backspace" && !input.value && list().length) {
      set(list().slice(0, -1));
    } else if (event.key === "Escape" && add) {
      event.stopPropagation();
      input.value = "";
      shut(true);
    }
  });
  //: A suggestion taken from the tag list (tag-suggest.js) arrives as "tag, ".
  input.addEventListener("input", () => {
    typed?.();
    if (input.value.includes(",")) commit();
  });
  input.addEventListener("blur", () => {
    commit();
    if (!add) return;
    input.classList.add("hidden");
    add.classList.remove("hidden");
  });
  draw();
  return { field, input, commit, draw };
}

//: A note's properties as rows of a `.note-props` table, each value a press: this card's and the graph's card's.
function notePropRows(table, props, press, verb) {
  for (const [key, values] of props.slice(0, 8)) {
    const dt = Object.assign(document.createElement("dt"), { textContent: key });
    const dd = document.createElement("dd");
    for (const value of (values || []).filter(Boolean)) {
      const shown = wikiLinks.name(value);
      const find = chip(shown, "refs", (event) => (event.stopPropagation(), press(key, shown)));
      find.title = `${verb} the notes whose ${key} is ${shown}`;
      dd.append(find);
    }
    if (!dd.firstChild) dd.textContent = "–";
    table.append(dt, dd);
  }
}
