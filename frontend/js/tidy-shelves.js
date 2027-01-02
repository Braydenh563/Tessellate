// tidy-shelves.js: "Sort into categories", the unfiled pile proposed as groups.
//
// Lazy, in the tidy bundle (lazy-entries.js `LAZY_MODULES.tidy`), entered through
// `openTidySheet("shelves")`. With no model and no categories yet, nothing can file a
// note, so a new notebook stayed wholly Uncategorised. The server groups the
// pile by rule (`entry/shelves.py`, `/tidy/shelves`); this file shows the
// proposal (each group renamable and untickable, its notes and why behind one
// press) and files what stays ticked as one Undo. It also owns the Notes tab's
// one-line offer.

(() => {
  const SHELVES = { state: null };
  //: Fewer unfiled notes than this is filed faster by hand than reviewed.
  const OFFER_AT = 8;
  const DISMISSED = "shelvesOfferDismissed";

  const notesWord = (n) => nounCount(n, "note");

  //: The groups that would be filed, as the server takes them: named, with a
  //: ticked note.
  const picked = (state) =>
    state.groups
      .map((g) => ({ name: g.name.trim(), ids: g.notes.filter((n) => state.ticked.has(n.id)).map((n) => n.id), existing: g.existing }))
      //: "Uncategorised" is no category: the server would file nothing under it.
      .filter((g) => g.name && g.name.toLowerCase() !== "uncategorised" && g.ids.length);

  async function openShelvesSheet() {
    if (SHELVES.state) return;
    const state = { groups: [], ticked: new Set(), unfiled: 0 };
    SHELVES.state = state;
    state.close = openSheet({
      label: "Sort into categories",
      name: "shelves",
      onClose: () => {
        SHELVES.state = null;
      },
      build: (card) => {
        card.classList.add("inbox-card", "tidy-card", "shelves-card");
        const about = document.createElement("p");
        about.className = "muted inbox-desc";
        about.setAttribute("role", "status");
        about.textContent = "Reading your unfiled notes…";
        const list = document.createElement("ul");
        list.className = "tidy-list shelves-list";
        list.setAttribute("aria-label", "Proposed categories");
        const foot = document.createElement("div");
        foot.className = "tidy-foot";
        foot.hidden = true;
        Object.assign(state, { about, list, foot });
        card.append(about, list, foot);
      },
    });
    const body = await apiJson("/tidy/shelves", { silent: true }).catch(() => null);
    if (SHELVES.state !== state) return;
    if (!body) {
      state.about.textContent = "Couldn't read your notes. Try again in a moment.";
      return;
    }
    state.groups = body.groups;
    state.unfiled = body.unfiled;
    for (const g of state.groups) for (const n of g.notes) if (!n.sensitive) state.ticked.add(n.id);
    if (!state.groups.length) {
      state.about.textContent = body.unfiled
        ? `No groups stand out among your ${notesWord(body.unfiled)} without a category yet. Write a few more, or file one by hand and notes like it will follow.`
        : "Every note has a category.";
      return;
    }
    const groups = state.groups.length === 1 ? "one group" : `${state.groups.length} groups`;
    state.about.textContent = `${body.grouped} of ${notesWord(body.unfiled)} without a category fall into ${groups}. Rename or untick anything first. One Undo reverses it all.`;
    state.list.replaceChildren(...state.groups.map((group, i) => shelfRow(state, group, i)));
    shelvesFoot(state);
  }

  //: The Attach picker's check (`note-picker-check`): the real box is hidden
  //: but stays, so Space ticks it; the ring and tick are drawn.
  function tickBox(label) {
    const box = document.createElement("input");
    box.type = "checkbox";
    box.className = "visually-hidden note-picker-box";
    box.setAttribute("aria-label", label);
    const check = document.createElement("span");
    check.className = "note-picker-check";
    check.setAttribute("aria-hidden", "true");
    const icon = document.createElement("i");
    icon.className = "ph ph-check";
    check.appendChild(icon);
    return { box, check, icon };
  }

  //: A group's head: its name, how many are ticked and the group's own check.
  function shelfHead(state, group) {
    const head = document.createElement("div");
    head.className = "shelf-head";
    const { box: all, check, icon } = tickBox(`File the ${group.name} group`);
    const tick = document.createElement("label");
    tick.className = "shelf-tick";
    tick.append(all, check);
    const count = document.createElement("span");
    count.className = "muted shelf-count";
    let name;
    if (group.existing) {
      //: A category the person already has keeps its own name.
      name = document.createElement("span");
      name.className = "shelf-name shelf-name-fixed";
      name.textContent = group.name;
    } else {
      name = document.createElement("input");
      name.type = "text";
      name.className = "shelf-name";
      name.value = group.name;
      name.autocomplete = "off";
      name.setAttribute("aria-label", `Name for the ${group.name} category`);
      name.addEventListener("input", () => {
        group.name = name.value;
        name.setAttribute("aria-invalid", String(name.value.trim().toLowerCase() === "uncategorised" || !!categoryNameProblem(name.value)));
        shelvesFoot(state);
      });
    }
    head.append(name, count, tick);
    return { head, all, icon, count };
  }

  //: The titles on one line, pressed to show each note and why it is there.
  function shelfList(group, index) {
    const notes = document.createElement("ul");
    notes.className = "note-picker-list shelf-notes";
    notes.id = `shelf-notes-${index}`;
    notes.hidden = true;
    const peek = document.createElement("button");
    peek.type = "button";
    peek.className = "ghost disclosure-row shelf-peek";
    peek.setAttribute("aria-expanded", "false");
    peek.setAttribute("aria-controls", notes.id);
    const caret = document.createElement("i");
    caret.className = "ph ph-caret-down contents-caret";
    caret.setAttribute("aria-hidden", "true");
    const titles = document.createElement("span");
    titles.className = "muted shelf-titles";
    titles.textContent = group.notes.map((n) => n.title).join(", ");
    peek.append(caret, titles);
    peek.addEventListener("click", () => {
      notes.hidden = !notes.hidden;
      peek.setAttribute("aria-expanded", String(!notes.hidden));
    });
    return { peek, notes };
  }

  function shelfRow(state, group, index) {
    const li = document.createElement("li");
    li.className = "shelf";
    const { head, all, icon, count } = shelfHead(state, group);
    const { peek, notes } = shelfList(group, index);
    const boxes = [];
    const sync = () => {
      const on = group.notes.filter((n) => state.ticked.has(n.id)).length;
      all.checked = on > 0;
      all.indeterminate = on > 0 && on < group.notes.length;
      icon.className = all.indeterminate ? "ph ph-minus" : "ph ph-check";
      let size = notesWord(group.notes.length);
      if (on && on < group.notes.length) size = `${on} of ${size}`;
      else if (!on) size += group.notes.every((n) => n.sensitive) ? " waiting for your tick" : ", none ticked";
      count.textContent = group.existing ? `${size}, already yours` : size;
      li.classList.toggle("is-off", !on);
      for (const [note, box] of boxes) box.checked = state.ticked.has(note.id);
    };
    for (const note of group.notes) {
      const item = document.createElement("li");
      const row = document.createElement("label");
      row.className = "note-picker-row tidy-row";
      const { box, check: mark } = tickBox(note.title);
      const lines = document.createElement("span");
      lines.className = "note-picker-lines";
      const title = document.createElement("span");
      title.className = "note-picker-text";
      title.textContent = note.title;
      const why = document.createElement("span");
      why.className = "note-picker-meta";
      //: A sensitive note (WORLD_CLASS 23, decision 6) waits for its tick.
      why.textContent = note.sensitive ? `Waits for your tick. ${note.why}` : note.why;
      why.title = why.textContent;
      lines.append(title, why);
      row.append(box, lines, mark);
      item.appendChild(row);
      notes.appendChild(item);
      boxes.push([note, box]);
      box.addEventListener("change", () => {
        if (box.checked) state.ticked.add(note.id);
        else state.ticked.delete(note.id);
        sync();
        shelvesFoot(state);
      });
    }
    all.addEventListener("change", () => {
      //: Ticking a group never ticks its sensitive notes, unless that is all
      //: it holds.
      const safe = group.notes.filter((n) => !n.sensitive);
      for (const n of group.notes) state.ticked.delete(n.id);
      if (all.checked) for (const n of safe.length ? safe : group.notes) state.ticked.add(n.id);
      sync();
      shelvesFoot(state);
    });
    sync();
    li.append(head, peek, notes);
    //: Nothing ticked because each is sensitive: show them, with why.
    if (group.notes.every((n) => n.sensitive)) peek.click();
    return li;
  }

  function applyWords(chosen) {
    const notes = chosen.reduce((sum, g) => sum + g.ids.length, 0);
    const made = new Set(chosen.filter((g) => !g.existing).map((g) => g.name.toLowerCase())).size;
    if (!notes) return "File notes";
    if (!made) return `File ${notesWord(notes)}`;
    return `Make ${made} ${made === 1 ? "category" : "categories"} and file ${notesWord(notes)}`;
  }

  function shelvesFoot(state) {
    const chosen = picked(state);
    const filing = chosen.reduce((sum, g) => sum + g.ids.length, 0);
    const stay = document.createElement("span");
    stay.className = "muted tidy-count";
    stay.setAttribute("role", "status");
    //: A name over the cap is said here, not cut by the server.
    const long = chosen.filter((g) => !g.existing).map((g) => categoryNameProblem(g.name)).find(Boolean);
    stay.textContent = long || (state.unfiled > filing ? `${notesWord(state.unfiled - filing)} ${state.unfiled - filing === 1 ? "stays" : "stay"} unfiled` : "");
    const end = document.createElement("span");
    end.className = "tidy-foot-end";
    const apply = smallButton(`ph:check ${applyWords(chosen)}`, "Make the categories and file the ticked notes", () => shelvesApply(state, apply), false);
    apply.id = "shelves-apply";
    apply.disabled = !filing || !!long;
    end.appendChild(apply);
    state.foot.replaceChildren(stay, end);
    state.foot.hidden = false;
  }

  async function shelvesAfter(entryIds) {
    //: Patches the notes, re-reads the count (which redraws the offer) and an
    //: open Tidy sheet (tidy.js).
    await openTidySheet.after(entryIds);
  }

  async function shelvesApply(state, button) {
    const groups = picked(state).map(({ name, ids }) => ({ name, ids }));
    const send = () => apiJson("/tidy/shelves/apply", { method: "POST", body: JSON.stringify({ groups }) });
    setBusy(button, true, "Filing…");
    const result = await send().catch((e) => {
      toast(e.message, true);
      return null;
    });
    setBusy(button, false);
    if (!result) return;
    if (!result.applied) {
      toast(result.message || "Nothing to change.", "info");
      return;
    }
    state.close();
    let undoId = result.undo_id;
    const undo = async () => {
      const back = await apiJson(`/tidy/undo/${undoId}`, { method: "POST" });
      await shelvesAfter(back.entry_ids);
    };
    const redo = async () => {
      const again = await send();
      undoId = again.undo_id;
      await shelvesAfter(again.entry_ids);
    };
    const action = pushUndo(result.message, undo, redo);
    //: The payoff said once: from here on the categories file by themselves.
    toastAction(`${result.message}. New notes like these now file themselves.`, "Undo", async () => {
      settleUndoFromToast(action);
      await undo();
    });
    await shelvesAfter(result.entry_ids);
  }

  function dismissed() {
    try {
      return sessionStorage.getItem(DISMISSED) === "1";
    } catch {
      return SHELVES.dismissed === true;
    }
  }

  //: The offer is a row above the list, so it comes and goes only while the list is off screen (L-general-6362: a late
  //: `/tidy` answer pushed every row down under the pointer). True when it now waits for that.
  function waitsForList(list) {
    //: The class first: on another page, reading `offsetParent` laid that page out as it opened (160 ms in a 500 topic map).
    if (list.closest(".hidden") || !list.offsetParent || !list.querySelector(":scope > li[data-id]")) return false;
    waitsForList.watch ||= new IntersectionObserver(([seen]) => {
      if (seen.isIntersecting) return;
      waitsForList.watch.disconnect();
      waitsForList.watch = null;
      shelvesOffer(openTidySheet.unfiled || 0);
    });
    waitsForList.watch.observe(list);
    return true;
  }

  //: The Notes tab's offer, from the count `tidyBadge` already reads: shown
  //: while enough notes have no category, closed for the session by its cross.
  function shelvesOffer(unfiled) {
    openTidySheet.unfiled = unfiled;
    const list = document.getElementById("entry-list");
    let notice = document.getElementById("shelves-offer");
    if (!list || unfiled < OFFER_AT || dismissed()) {
      //: None left at all is the person's own filing: it goes at once, rather than saying "0 notes".
      if (notice && !(unfiled && !dismissed() && waitsForList(list))) notice.remove();
      else if (notice) notice.querySelector(":scope > span").textContent = `${notesWord(unfiled)} have no category.`;
      return;
    }
    if (!notice && waitsForList(list)) return;
    if (!notice) {
      notice = document.createElement("div");
      notice.id = "shelves-offer";
      notice.className = "notice";
      const words = document.createElement("span");
      const sort = smallButton("ph:folders Sort them", "See the categories they would make, before anything changes", () => openShelvesSheet());
      const close = smallButton("ph:x", "Hide this until you next open Tessellate", () => {
        SHELVES.dismissed = true;
        try {
          sessionStorage.setItem(DISMISSED, "1");
        } catch {
          /* a profile that refuses storage keeps the flag above */
        }
        notice.remove();
      });
      close.classList.add("icon-only");
      close.dataset.dismiss = "notice";
      close.setAttribute("aria-label", close.title);
      const icon = document.createElement("i");
      icon.className = "ph ph-folders";
      icon.setAttribute("aria-hidden", "true");
      notice.append(icon, words, sort, close);
      list.before(notice);
    }
    notice.querySelector(":scope > span").textContent = `${notesWord(unfiled)} have no category.`;
  }

  //: Reached through `openTidySheet("shelves")` and tidy.js's count, so this
  //: file adds no name to the shared scope.
  openTidySheet.shelves = openShelvesSheet;
  openTidySheet.offer = shelvesOffer;
  //: A count `tidyBadge` read before this file ran (tidy.js).
  shelvesOffer(openTidySheet.unfiled || 0);
})();
