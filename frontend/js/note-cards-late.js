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
  //: Its reminders are not binned with it (L-general-10051), so the toast says so; a count that fails says nothing.
  const open = await apiJson(`/reminders/counts?ids=${entry.id}`, { silent: true }).then((r) => r.counts?.[entry.id] || 0).catch(() => 0);
  const stays = open === 1 ? " Its reminder stays set." : open ? ` Its ${open} reminders stay set.` : "";
  toastAction(`Moved “${noteNamePlain(entry.content, 40) || "a note"}” to the bin.${stays}`, "Undo", async () => {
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
//: The numbered lines of a note, for its steps chip and Follow along (follow-along.js); its checklist when it has none
//: and `tasks` asks. A clipped row carries the server's counts of the whole text (`step_count`, entry_out.py).
noteIsMeeting.steps = (entry, tasks = true) => {
  const count = (re) => {
    let [fenced, found] = [false, 0];
    for (const line of stripFrontmatter(entry.content || "").split("\n")) {
      if (/^[ \t]*(?:```|~~~)/.test(line)) fenced = !fenced;
      else if (!fenced && re.test(line)) found++;
    }
    return found;
  };
  const steps = entry.step_count ?? count(/^ ?\d{1,3}[.)][ \t]+\S/);
  if (steps > 1 || !tasks) return steps;
  const ticks = entry.tasks_open == null ? count({ test: (line) => /^ ?[-*+]/.test(line) && mdList.task(line)?.[2] }) : entry.tasks_open + entry.tasks_done;
  return ticks > 1 ? ticks : 0;
};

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
    title: `Use “${offer.title}” as the title`, take: { take_title: true },
    drop: { drop_title: true }, undo: { restore_title: true }, done: "Title added.", dropped: "Won't suggest this title again.",
    dismissName: "Dismiss the title", dismissTitle: "Don't suggest a title for this note",
  }] : []),
  ...(offer.links || []).map((link) => {
    const kind = (link.type_label || "Related").toLowerCase();
    return {
      key: `link-${link.id}`, label: `ph:link Link: ${link.name}`, name: `Link to ${link.name} as ${kind}`,
      title: `Link to “${link.name}” as ${kind}. ${link.why}.`, take: { take_link: link.id },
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
  filingChoiceChips.due ||= setTimeout(() => pageArrives.soon($("entry-list"), filingChoiceChips.read()), Math.max(0, filingChoiceChips.again - performance.now()));
}
Object.assign(filingChoiceChips, {
  waiting: new Map(),
  due: 0,
  //: The first draw asks at once; cards a scroll draws two a frame then share a read each quarter second (a request a frame, L-general-10950).
  again: 0,
  //: One note's offers, for a menu: the card's own when the list has asked, else asked here. A read that fails is asked again.
  async of(entry) {
    if (entry.filing_choices === undefined) {
      const got = await apiJson(`/entries/filing-offer/choices?ids=${entry.id}`, { silent: true }).catch(() => null);
      if (got) entry.filing_choices = got[entry.id] || null;
    }
    return entry.filing_choices;
  },
  //: The cards of one draw are one read. A read that fails is asked again by the next draw.
  async read() {
    filingChoiceChips.due = 0;
    filingChoiceChips.again = performance.now() + 250;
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
  if (!answerFilingOffer.rest.due) answerFilingOffer.rest.due = setTimeout(() => pageArrives.soon($("entry-list"), answerFilingOffer.rest.read()), 0);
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
      //: A link shows the words it was given (`[[@Sam Lee#12|@Sam Lee]]`); the search asks for the whole of it.
      const whole = wikiLinks.name(value);
      const shown = /^\[\[.*\]\]$/.test(value) ? whole.split("|").at(-1) : whole;
      const find = chip(shown, "refs", (event) => (event.stopPropagation(), press(key, whole)));
      find.title = `${verb} the notes whose ${key} is ${shown}`;
      dd.append(find);
    }
    if (!dd.firstChild) dd.textContent = "–";
    table.append(dt, dd);
  }
}

//: **A note's details line is one line** (INBOX 455 (1), the owner: "note
//: metadata wraps now and needs a better redesign"). Measured at 1100 before:
//: six of ten seeded cards wrapped, and the time sat on a line of its own on
//: some and beside the facts on others. The line is `nowrap`; what does not
//: fit folds, from the end, into one "+N" chip: suggestions first, then tags.
//: The other facts ellipsise if it is still too long (a component file (08-consistency.css until UI plan 13b)).
//: Every line on a resize is reset in one pass, read in one layout and folded
//: in a third, so a list of a hundred cards costs two layouts, not a hundred.
//: The observer's own box says what a read would: a width of 0 is a row not drawn yet (it reports again when
//: drawn), and the width a line was last fitted at needs no refit. The fit itself waits for a timer past the
//: frame, all lines in one pass: inside the callback, while the row window was building rows, `checkVisibility`
//: and then the width reads each paid a whole style pass, 476 ms in ten wheel steps at 4x CPU
//: (L-ui-modernisation-334).
const noteMetaFitWidth = new WeakMap();
const noteMetaFitDue = new Set();
const noteMetaFit = new ResizeObserver((seen) => {
  for (const { target, contentRect: { width } } of seen) {
    //: A line still measuring was never fitted (its list hid before the fit): shown again, it is fitted then.
    if (!width || (noteMetaFitWidth.get(target) === width && !target.classList.contains("is-measuring"))) continue;
    noteMetaFitWidth.set(target, width);
    if (noteMetaFitDue.size === 0) afterFrames(() => setTimeout(fitNoteMetasDue), 1);
    noteMetaFitDue.add(target);
  }
});
//: **A line is born measuring** (L-general-508): built in the state the fit measures in (`is-measuring`, every tag
//: shown, the "+N" counting them all but not seen), so its first fit reads the frame's own layout and writes once.
//: Reset first, as a refit is, every fit in a 30-step wheel forced a layout of the rows the window had just built
//: (28 to 38 fits, 726 to 1,228 ms at 4x CPU). A line with no "+N" is never fitted, so it is born as it is drawn.
//: **A phone's is born folded** (L-general-6362): it wraps, so born open each long suggestion took a row of the card
//: until the fit, and 212px of it went under the pointer a frame later.
//: What may fold into the "+N". A closed row shows no suggestions, so it counts tags
//: alone: a suggested tag, not drawn, measured -1088px, and every tag folded for it.
noteMetaFit.folds = (meta) => [...meta.querySelectorAll(meta.closest(".is-rows > li:not(.row-expanded)") ? ":scope > [data-tag]:not(.suggested-tag)" : ":scope > :is([data-tag], [data-offer])")];
noteMetaFit.observe = (meta) => {
  const more = meta.querySelector(":scope > .note-meta-more");
  if (more && !noteMetaFitWidth.has(meta)) {
    const phone = matchMedia("(max-width: 599.98px)").matches;
    const folds = phone ? noteMetaFit.folds(meta) : meta.querySelectorAll(":scope > :is([data-tag], [data-offer])");
    more.hidden = !folds.length;
    more.firstChild.textContent = `+${folds.length}`;
    if (phone) for (const el of folds) el.hidden = true;
    else {
      more.style.visibility = "hidden";
      meta.classList.add("is-measuring");
    }
  }
  ResizeObserver.prototype.observe.call(noteMetaFit, meta);
};
//: What sizes a chip besides its words: the window, the fonts, the root's look and density, the list's view.
noteMetaFit.key = () => {
  const root = document.documentElement;
  return [innerWidth, document.fonts?.status, ...[...root.attributes].map((a) => `${a.name}=${a.value}`)].join("|");
};
//: The line's words but the "+N", which the fit itself rewrites.
noteMetaFit.text = (meta, more) => [...meta.children].map((el) => (el === more ? "" : el.textContent + (el.dataset.categoryDot ? el.firstElementChild?.className : ""))).join("\u0001");
//: Every width the fit asks of a line, read once in the state it measures in (every tag shown, the "+N" counting them).
//: A line's kept fit is good while the sizing key, its card's view and its words are the same (L-general-1114).
//: Measured with its date hidden (pointed at), it is not kept.
noteMetaFit.keyOf = (meta, key, date) => (date === null ? "" : key + meta.parentElement?.parentElement?.className);
noteMetaFit.keptFor = (meta, more, key) => meta.fitKept?.key === noteMetaFit.keyOf(meta, key) && meta.fitKept.text === noteMetaFit.text(meta, more) && meta.fitKept;
//: A replayed line folds as it already shows: its tags, its " · edited" and its worded facts are as kept.
noteMetaFit.asWas = ({ folds, fold, icons, kept, edited }, iconNow) => folds.every((el) => el.hidden === fold.includes(el))
  && (!kept.edited || kept.edited.hidden === (edited === kept.edited))
  && iconNow.length === icons.length && icons.every((el) => iconNow.includes(el));
noteMetaFit.measure = (line, right, before) => {
  const { meta, more, folds } = line;
  const fitAt = meta.clientWidth;
  const scroll = meta.scrollWidth;
  const end = right([...meta.querySelectorAll(":scope > .chip")].at(-1) || more) - meta.getBoundingClientRect().left;
  const date = meta.querySelector(":scope > .entry-date") || undefined;
  const edited = date?.querySelector(":scope > .entry-edited");
  const first = meta.querySelector(":scope > .hashtag");
  const gap = (el) => el.getBoundingClientRect().left - before(el);
  //: The "+N" is never one of them: its words are all it has, and folded it was a blank square (the owner, 2026-12-14).
  //: Still too long (a phone, with its ⋯ on the line): the facts after
  //: the tags keep their icon and lose their words, the words on the
  //: title, from the end; the low-score warning goes last.
  //: Ask's match reason folds last too (INBOX 728): an icon-only "70%
  //: similar" beside a worded one read as two different facts.
  //: The "Tag with Atlas" offer is an action named by its words (INBOX
  //: 292): a gallery card folded it to a lone sparkle beside a worded
  //: "Untagged" (L-ui-modernisation-414), so the status folds first.
  const isLast = (text) => text.parentElement.matches(".review, .result-reason-chip, .untagged-ai");
  const words = [...meta.querySelectorAll(":scope > .chip:not(.category, [data-tag], [data-offer], .note-meta-more) > .ph-text")]
    .reverse().sort((x, y) => isLast(x) - isLast(y));
  //: The category folds to its dot after every other fact and before those last ones: on a 273px card the offer
  //: could not keep its words otherwise (L-ui-modernisation-454); its aria-label survives (below). A closed row's
  //: category is a column of its own width, so it never folds.
  const lastAt = words.findIndex(isLast);
  words.splice(lastAt < 0 ? words.length : lastAt, 0, ...[...meta.querySelectorAll(":scope > .chip.category > .ph-text")].reverse().filter(() => !meta.closest(".is-rows > li:not(.row-expanded)")));
  return {
    fitAt,
    natural: scroll > fitAt ? scroll : end > fitAt - 12 ? end : null,
    date: date && (date.getClientRects().length ? date.getBoundingClientRect().width + 12 : null),
    edited,
    editedWidth: edited?.getBoundingClientRect().width ?? 0,
    spans: folds.map((el) => right(el) - before(el)),
    first,
    gap: first && folds.length ? gap(first) - gap(more) : 0,
    words: words.map((text) => [text, right(text) - before(text)]),
  };
};
//: The width a replay folds to: a pointed-at row keeps its end for the strip and drops its date (07-whiteboard-misc.css),
//: which a kept line knows nothing of, so its "+N" ran 6px under the star.
noteMetaFit.room = (meta, kept) => {
  const date = meta.querySelector(":scope > .entry-date");
  return meta.clientWidth - (parseFloat(getComputedStyle(meta).paddingInlineEnd) || 0) + (date && !date.getClientRects().length ? kept.date : 0);
};
//: The chips whose words go after the last tag, not before it.
noteMetaFit.lastWords = ".tag-add, .category, .review, .result-reason-chip, .untagged-ai";
//: What folds at `width`: the line's `fold`, `icons` and `edited`.
noteMetaFit.decide = (line, kept, width) => {
  //: 12px spare: the end padding is not in the overflow, and folding moves the gaps left by a few px. Without
  //: it a gallery line, which may wrap, dropped a lone "+" onto a second row.
  let over = kept.natural + 12 - width;
  line.fold = [];
  line.icons = [];
  //: The time's " · edited" goes first, on any width (the phone's rule, UX-13):
  //: its title says it too. Kept, it cost the Atlas offer its words in a 362px
  //: line 4px over (tagoffer.js in CI, where system-ui is DejaVu Sans).
  line.edited = over > 0 ? kept.edited : null;
  if (line.edited) over -= kept.editedWidth;
  const phone = matchMedia("(max-width: 599.98px)").matches;
  //: An open row on a phone wraps and says every tag: it was opened to be read.
  if (phone && line.meta.closest(".is-rows > li.row-expanded")) return line;
  //: Under a finger "+ Tag" keeps its word: it is no wider than the 44px its icon alone takes. Elsewhere the offer
  //: gives its word up before a tag the note has goes.
  const keep = matchMedia("(max-width: 819.98px), (pointer: coarse)").matches;
  const shrink = (which) => {
    for (const [text, w] of kept.words.filter(([word]) => which(word.parentElement))) {
      if (over <= 0) break;
      over -= w;
      line.icons.push(text.parentElement);
    }
  };
  if (!keep) shrink((chip) => chip.matches(".tag-add"));
  for (let i = line.folds.length - 1; i >= 0 && over > 0; i--) {
    //: The last tag by name outlasts a plain fact's words, whose icon still says what they are: a gallery card read
    //: "+3" and a calendar (blind test, w-dsgn-notes-1222).
    if (line.folds[i] === kept.first && !phone) shrink((chip) => !chip.matches(noteMetaFit.lastWords));
    if (over <= 0) break;
    over -= kept.spans[i];
    line.fold.push(line.folds[i]);
  }
  //: With every tag gone the "+N" stands alone, a group's gap from the
  //: score rather than a tag's from the tag before it.
  if (kept.first && line.fold.includes(kept.first)) over += kept.gap;
  //: On a phone the line wraps, so a fact keeps its words: as bare icons (a dot, a glyph, three circles) they
  //: named nothing (audit 1222 c2). Tags still fold into the "+N".
  if (phone) return line;
  shrink((chip) => !line.icons.includes(chip) && !chip.matches(".tag-add"));
  return line;
};
function fitNoteMetasDue() {
  const due = [...noteMetaFitDue];
  noteMetaFitDue.clear();
  fitNoteMetas(due);
}
//: On a page still on its way every late reader (links, offers, counts) asked for a fit of its own: one, as it is shown.
fitNoteMetasDue.none = (metas) => {
  if (!metas.length) return true;
  const arriving = pageArrives.over(metas[0]);
  if (!arriving?.held) return false;
  if (!noteMetaFitDue.size) arriving.last.push(fitNoteMetasDue);
  for (const meta of metas) noteMetaFitDue.add(meta);
  return true;
};
//: The icon font landing changes a chip's width but not the line's.
document.fonts?.addEventListener("loadingdone", () => fitNoteMetas([...document.querySelectorAll(".note-meta")]));
//: Nor does a category's icon taking its dot's place.
document.addEventListener("categorycolours", () => fitNoteMetas([...document.querySelectorAll(".note-meta")]));

function fitNoteMetas(metas) {
  if (fitNoteMetasDue.none(metas)) return;
  const drawn = [];
  for (const meta of metas) {
    const more = meta.querySelector(":scope > .note-meta-more");
    if (!meta.isConnected) noteMetaFit.unobserve(meta);
    else if (!more) continue;
    //: A card a window off screen is not laid out (`content-visibility`,
    //: 07-whiteboard-misc.css), and measuring it lays it out alone: 60 of
    //: them cost 90ms. It is fitted when it is drawn.
    else if (!meta.checkVisibility({ contentVisibilityAuto: true })) {
      const row = meta.closest("li");
      if (row && !row.metaWait) {
        row.metaWait = 1;
        //: One shot: it unhooks when the row is drawn, and a fit that finds the row off screen again re-arms it, so
        //: scrolling a fitted row in and out measures nothing (L-ui-modernisation-334).
        const drawnAgain = (event) => {
          if (event.skipped) return;
          row.removeEventListener("contentvisibilityautostatechange", drawnAgain);
          row.metaWait = 0;
          fitNoteMetas([meta]);
        };
        row.addEventListener("contentvisibilityautostatechange", drawnAgain);
      }
    } else drawn.push({ meta, more, folds: noteMetaFit.folds(meta) });
  }
  const right = (el) => el.getBoundingClientRect().right;
  //: A first child has no left neighbour (a phone resize, seen in the perch
  //: sweep): measure from its parent's left edge instead.
  //: A fact the view does not draw (a closed row's suggestions) has no box: its neighbour is the one before it.
  const before = (el) => {
    let near = el.previousElementSibling;
    while (near && !near.getClientRects().length) near = near.previousElementSibling;
    return near ? right(near) : el.parentElement.getBoundingClientRect().left;
  };
  const span = (el) => right(el) - before(el);
  const foldNoun = (fold) => (fold.some((el) => el.dataset.offer) ? nounCount(fold.length, "more suggestion", "more suggestions") : nounCount(fold.length, "more tag", "more tags"));
  //: Most lines fit as drawn: nothing folded, nothing cut, nothing over.
  //: Those are left alone (one shared read), and only the rest are refitted.
  //: A line born measuring is over only by more than its "+N", and one that is not is settled with the writes.
  const born = new Set();
  const settled = [];
  const cut = (meta) => [...meta.querySelectorAll(":scope > .chip > .ph-text")].some((t) => t.scrollWidth > t.clientWidth) || wrapped(meta);
  //: A gallery line may wrap (07-whiteboard-misc.css), so its scrollWidth never exceeds its width: a line fitted before
  //: the icon font landed then took a second row and was never refolded (the filing offer's chips, L-general-604).
  const wrapped = (meta) => {
    const chips = meta.querySelectorAll(":scope > .chip:not([hidden])");
    return chips.length > 1 && chips[chips.length - 1].offsetTop > chips[0].offsetTop + 4;
  };
  //: **A refit replays the line's kept widths** (L-general-1114): its chips do not wrap, so their widths and the line's
  //: own do not change with the card's (kept while its text is the same); a view switch refitted 22 to 41 fitted lines by showing every tag again and
  //: measuring, a forced style and layout of the list (1,075 elements, 152 ms style and 117 ms layout over 6 switches
  //: at 4x). Kept while nothing that sizes a chip changed (`noteMetaFit.key`); a new width is one read.
  const key = noteMetaFit.key();
  const replays = [];
  const lines = drawn.filter((line) => {
    const { meta, more } = line;
    if (!meta.classList.contains("is-measuring")) {
      const kept = noteMetaFit.keptFor(meta, more, key);
      const width = kept && noteMetaFit.room(meta, kept);
      if (kept && (kept.natural !== null || width >= kept.fitAt)) return void replays.push(Object.assign(noteMetaFit.decide(line, kept, width), { kept }));
      return meta.scrollWidth > meta.clientWidth
        || meta.querySelector(":scope > :is([data-tag], [data-offer])[hidden], :scope > .is-icon, :scope > .entry-date > .entry-edited[hidden]") || cut(meta);
    }
    born.add(meta);
    if (meta.scrollWidth - (more.hidden ? 0 : span(more)) > meta.clientWidth) return true;
    settled.push({ meta, more, fits: true });
    return false;
  });
  for (const { meta, more, folds } of lines) {
    if (born.has(meta)) continue;
    for (const el of folds) el.hidden = false;
    const edited = meta.querySelector(":scope > .entry-date > .entry-edited");
    if (edited) edited.hidden = false;
    for (const el of meta.querySelectorAll(":scope > .is-icon")) el.classList.remove("is-icon");
    more.hidden = !folds.length;
    more.firstChild.textContent = `+${folds.length}`;
    meta.classList.add("is-measuring");
  }
  for (const line of lines) {
    const kept = noteMetaFit.measure(line, right, before);
    line.meta.fitKept = Object.assign(kept, { key: noteMetaFit.keyOf(line.meta, key, kept.date), text: noteMetaFit.text(line.meta, line.more) });
    noteMetaFit.decide(line, kept, kept.fitAt);
  }
  //: A replay writes only what changed: most lines fold as they were, and write nothing.
  for (const line of replays) {
    const { meta, more, folds, fold, icons, kept } = line;
    const iconNow = [...meta.querySelectorAll(":scope > .is-icon")];
    if (noteMetaFit.asWas(line, iconNow)) continue;
    for (const el of folds) if (el.hidden !== fold.includes(el)) el.hidden = fold.includes(el);
    if (kept.edited) kept.edited.hidden = line.edited === kept.edited;
    for (const el of iconNow) if (!icons.includes(el)) el.classList.remove("is-icon");
    lines.push(line);
  }
  for (const line of lines) {
    const { meta, more, fold, icons } = line;
    if (line.edited) line.edited.hidden = true;
    for (const el of fold) el.hidden = true;
    for (const el of icons) {
      el.classList.add("is-icon");
      el.title ||= el.textContent;
      //: Its words are hidden now, so the title alone named it.
      if (el.getAttribute("role") === "button" && !el.matches(".category[aria-label]")) el.setAttribute("aria-label", el.title);
    }
    more.hidden = !fold.length;
    more.firstChild.textContent = `+${fold.length}`;
    more.setAttribute("aria-label", foldNoun(fold));
    more.title = fold.map((el) => (el.dataset.tag ? `#${el.dataset.tag}` : el.offerItem?.name || "")).reverse().join(" ");
    settled.push(line);
  }
  for (const { meta, more, fits } of settled) {
    if (fits) more.hidden = true;
    more.style.visibility = "";
    meta.classList.remove("is-measuring");
  }
}

//: **What a reminder about a note says**, the one way: the note's words, never its
//: Markdown ("# Sourdough logLoaf 6"), and nothing of a private note's (a
//: reminder's text is stored unencrypted).
noteNamePlain.followUp = (entry) => {
  if (entry.is_private) return "Follow up: private note";
  return `Follow up: ${noteNamePlain(entry.title || entry.content, 60) || "a note"}`;
};
