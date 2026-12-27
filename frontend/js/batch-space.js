// batch-space.js: a selection's Move to space (WORLD_CLASS_PLAN row 30,
// section 5), its space picker and its Undo. Out of skills.js on 2026-10-05
// to leave the boot (tests/test_boot_budget.py): it runs only from the
// selection bar's More menu. Loaded by `LAZY_MODULES.batchSpace` (lazy-entries.js),
// whose stand-ins for `batchMoveToSpace` and `rmSpace` fetch it and calls the real one.

//: **Move the selection to another space** (WORLD_CLASS_PLAN 5 item 5, INBOX
//: 1: a note filed into the wrong space could only leave it with the space).
//: The server moves what hangs off each note too and answers with where each
//: one was, which is what the Undo sends back. Each request names the space
//: the notes are in now, since a note moved out of the space on screen is
//: one this window's own space filter no longer sees.
(() => {
  //: A locked private space answers 423: the password is asked for there, and the move goes on.
  async function opened(send) {
    try {
      return await send();
    } catch (error) {
      if (error.status !== 423 || !(await privateSpaces("unlock"))) throw error;
      return send();
    }
  }

  function batchSpaceRequest(spaceId, ids, from, keepPrivate = true) {
    return opened(() => apiJson(`/spaces/${encodeURIComponent(spaceId)}/move-notes`, {
      method: "POST",
      headers: { "X-Workspace-ID": from },
      body: JSON.stringify({ ids, keep_private: keepPrivate }),
    }));
  }

  function pickSpaceDialog(title) {
    return new Promise((resolve) => {
      const shell = pickerDialog({ title, placeholder: "Search your spaces…", searchLabel: "Search your spaces" });
      const box = pickerListbox(shell, "Your spaces");
      const paint = () => {
        const needle = shell.search.value.trim().toLowerCase();
        const items = spacesCache
          .filter((s) => !needle || s.name.toLowerCase().includes(needle))
          .map((s) => ({
            icon: `ph:${String(s.icon || "ph-folder").replace(/^ph-/, "")}`,
            label: s.name,
            about: s.id === activeSpaceId() ? "The space you are in" : "",
            value: s,
          }));
        box.fill(items, needle, needle ? "No space has that name." : "No spaces yet.");
      };
      shell.search.addEventListener("input", paint);
      paint();
      shell.open(resolve);
    });
  }

  async function askSpace(what) {
    if (!spacesCache.length) await loadSpaces().catch(() => {});
    return pickSpaceDialog(`Move ${what} to which space?`);
  }

  async function batchMoveToSpace() {
    const ids = batchSelection();
    if (!ids.length) return;
    const space = await askSpace(batchNoun(ids));
    if (!space) return;
    if (await moveNotesToSpace(ids, space)) exitSelectMode();
  }

  //: The move itself, for the picker above and for a card carried onto a space in
  //: the switcher's menu (obj-carry.js): one request, one toast, one Undo. Null
  //: when it failed; the answer when it did (`moved` 0: all there already).
  async function moveNotesToSpace(ids, chosen = null) {
    const space = chosen || (await askSpace(ids.length === 1 ? "this note" : batchNoun(ids)));
    if (!space) return null;
    let moved;
    //: Out of a private space it asks once: keep it private (the default) or make it ordinary (INBOX 1727).
    const fromPrivate = spacesCache.find((s) => s.id === activeSpaceId())?.is_private && !space.is_private;
    const keep = fromPrivate ? await privateSpaces("askKeep", ids.length === 1 ? "this note" : "these notes") : true;
    if (keep === null) return null;
    try {
      moved = await batchSpaceRequest(space.id, ids, activeSpaceId(), keep);
    } catch (error) {
      toast(error.message, true);
      return null;
    }
    await refreshEntries(ids);
    if (!moved.moved) {
      toast(`They are all in ${space.name} already.`);
      return moved;
    }
    //: **Its links kept** (WORLD_CLASS_PLAN 27.1, Spaces): a link to a note left
    //: behind stays in the old space, out of view in both. Asked once, before the
    //: Undo is made, so one Undo sends every note back.
    if (moved.linked?.length) {
      const n = moved.linked.length;
      const these = ids.length === 1 ? "this one" : "these";
      const bring = await confirmDialog(
        `${n === 1 ? `A note linked to ${these} stays` : `${n} notes linked to ${these} stay`} where ${n === 1 ? "it is" : "they are"}, so the links show only under All spaces. Move ${n === 1 ? "it" : "them"} to ${space.name} as well?`,
        { confirmLabel: n === 1 ? "Bring it too" : "Bring them too", cancelLabel: n === 1 ? "Leave it" : "Leave them", danger: false }
      );
      const more = bring ? await batchSpaceRequest(space.id, moved.linked, activeSpaceId(), keep).catch((error) => void toast(error.message, true)) : null;
      if (more?.moved) {
        Object.assign(moved.from, more.from);
        moved.moved += more.moved;
        ids = [...ids, ...moved.linked];
        await refreshEntries(moved.linked);
      }
    }
    const back = async () => {
      const groups = new Map();
      for (const [id, from] of Object.entries(moved.from)) groups.set(from, [...(groups.get(from) || []), Number(id)]);
      for (const [from, group] of groups) await batchSpaceRequest(from, group, space.id);
      await refreshEntries(ids);
    };
    const again = async () => {
      await batchSpaceRequest(space.id, Object.keys(moved.from).map(Number), SPACE_ALL);
      await refreshEntries(ids);
    };
    const action = pushUndo(`Moved ${batchNoun(ids)} to ${space.name}`, back, again);
    toastAction(`Moved ${moved.moved} to ${space.name}.${hides(space)}`, "Undo", async () => {
      settleUndoFromToast(action);
      await back();
    });
    return moved;
  }

  //: **Anything but a note into another space** (L-general-4617), one or a selection of one kind (`moving_things.KINDS`).
  //: The answer names everything that went, a document's pages and pictures too, so Undo sends each back where it was.
  const THING_WORDS = { document: "document", media: "file", attachment: "file", recording: "recording", bookmark: "link", reminder: "reminder", contact: "contact", chat: "chat", goal: "goal" };
  async function moveThingsToSpace(kind, ids, after) {
    const noun = THING_WORDS[kind];
    const space = await askSpace(ids.length === 1 ? `this ${noun}` : nounCount(ids.length, noun));
    if (!space) return null;
    const send = (to, what, which, from, keep = true) => opened(() => apiJson(`/spaces/${encodeURIComponent(to)}/move`, {
      method: "POST",
      headers: { "X-Workspace-ID": from },
      body: JSON.stringify({ kind: what, ids: which, keep_private: keep }),
    }));
    const fromPrivate = spacesCache.find((s) => s.id === activeSpaceId())?.is_private && !space.is_private;
    //: Only a document, a contact and a goal can be private outside a private space.
    const asks = fromPrivate && ["document", "contact", "goal"].includes(kind);
    const keep = asks ? await privateSpaces("askKeep", ids.length === 1 ? `this ${noun}` : `these ${noun}s`) : true;
    if (keep === null) return null;
    let moved;
    try {
      moved = await send(space.id, kind, ids, activeSpaceId(), keep);
    } catch (error) {
      toast(error.message, true);
      return null;
    }
    if (!moved.moved) {
      toast(moved.held ? `${moved.held === 1 ? "It goes" : "They go"} with the note, document or goal that has ${moved.held === 1 ? "it" : "them"}. Move that instead.` : `Already in ${space.name}.`, "info");
      return moved;
    }
    const each = async (one) => {
      for (const [what, rows] of Object.entries(moved.from)) await one(what, rows);
      await after?.();
    };
    const back = () => each(async (what, rows) => {
      const groups = new Map();
      for (const [id, from] of Object.entries(rows)) groups.set(from, [...(groups.get(from) || []), Number(id)]);
      for (const [from, group] of groups) {
        //: "" is no space, which only a goal can be in: there is no space to move it into.
        if (from) await send(from, what, group, space.id);
        else for (const id of group) await apiJson(`/goals/${id}`, { method: "PATCH", headers: { "X-Workspace-ID": space.id }, body: JSON.stringify({ space: "" }) });
      }
    });
    const again = () => each((what, rows) => send(space.id, what, Object.keys(rows).map(Number), SPACE_ALL, keep));
    await after?.();
    const words = `Moved ${nounCount(moved.moved, noun)} to ${space.name}`;
    const action = pushUndo(words, back, again);
    toastAction(`${words}.${hides(space)}`, "Undo", async () => {
      settleUndoFromToast(action);
      await back();
    });
    return moved;
  }

  // --- delete a space (audit 1029 X5; out of spaces-find.js to keep the boot small) ---

  //: Typing the name is asked unless the count came back as zero (a failed
  //: count asks too: the safe side).
  const spaceDeleteCount = { loaded: false, empty: false };
  function spaceDeleteNeedsName() {
    return !$("space-delete-fate").value && !(spaceDeleteCount.loaded && spaceDeleteCount.empty);
  }

  function rmSpace(id) {
    surfaceBuild("spaceDelete");
    $("space-delete-id").value = id;
    $("space-delete-error").textContent = "";
    //: Delete everything, or move it all to another space first (owner,
    //: 0.3.31). The safe option is selected (audit 1029 X5): the move to the
    //: default space, with the count of what the other option would take.
    const fate = $("space-delete-fate");
    fate.replaceChildren();
    const wipe = document.createElement("option");
    wipe.value = "";
    wipe.textContent = "Delete everything in it";
    fate.appendChild(wipe);
    for (const space of spacesCache) {
      if (space.id === id || space.id === "all") continue;
      const option = document.createElement("option");
      option.value = space.id;
      option.textContent = `Move everything to ${space.name}`;
      fate.appendChild(option);
    }
    const safe = [...fate.options].find((o) => o.value === "default") || fate.options[1];
    if (safe) fate.value = safe.value;
    const count = $("space-delete-count");
    count.textContent = "Counting what is in it.";
    const purge = $("space-delete-purge");
    const confirmBox = $("space-delete-confirm");
    confirmBox.value = "";
    spaceDeleteCount.loaded = false;
    const spaceName = spacesCache.find((s) => s.id === id)?.name || "";
    $("space-delete-confirm-label").textContent = `Type “${spaceName}” to confirm`;
    //: **An empty space has no contents to choose about** (INBOX 2026-12-13): the choice hides
    //: and the button is a plain delete, undoable (the server keeps an empty space's restore).
    const fateLabel = document.querySelector('label[for="space-delete-fate"]');
    const sync = () => {
      const empty = spaceDeleteCount.loaded && spaceDeleteCount.empty;
      if (empty) fate.value = "";
      const shell = fate.closest(".select-shell") || fate;
      //: The opener held the focus; a hidden one would drop it to the page.
      if (empty && (shell.contains(document.activeElement) || document.activeElement === document.body)) $("space-delete-submit").focus();
      shell.hidden = empty;
      if (fateLabel) fateLabel.hidden = empty;
      $("space-delete-submit").textContent = empty ? "Delete space" : fate.value ? "Move and delete space" : "Delete space and contents";
      //: The destructive option says so, and asks for the name (Z20, 1031).
      purge.hidden = !!fate.value || empty;
      $("space-delete-confirm-label").hidden = !spaceDeleteNeedsName();
      confirmBox.hidden = !spaceDeleteNeedsName();
    };
    fate.onchange = sync;
    sync();
    $("space-delete-submit").onclick = spaceDeleteSubmit;
    $("space-delete-dialog").showModal();
    //: Its opener takes focus (`focusSelect`, DESIGN.md): a plain focus landed on the native
    //: select a tick before the shared observer wrapped it, which dropped the focus to the page.
    focusSelect(fate);
    apiJson(`/spaces/${encodeURIComponent(id)}/counts`).then((c) => {
      spaceDeleteCount.loaded = true;
      spaceDeleteCount.empty = c.empty === true;
      sync();
      const part = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`;
      const text = `${part(c.notes, "note")}, ${part(c.documents, "document")}`;
      count.textContent = c.empty ? "This space is empty." : `In this space: ${text}.`;
      wipe.textContent = `Delete everything in it (${text})`;
    }).catch(() => { count.textContent = ""; });
  }

  async function spaceDeleteSubmit() {
    const id = $("space-delete-id").value;
    const error = $("space-delete-error");
    error.textContent = "";
    try {
      const moveTo = $("space-delete-fate").value;
      if (spaceDeleteNeedsName()) {
        const name = spacesCache.find((s) => s.id === id)?.name || "";
        if ($("space-delete-confirm").value.trim() !== name) {
          error.textContent = "Type the space's name to delete everything in it.";
          $("space-delete-confirm").focus();
          return;
        }
      }
      const query = moveTo ? `?move_to=${encodeURIComponent(moveTo)}` : "?purge=1";
      //: A locked private space answers 423: ask for the password, then send it again (L697).
      const send = () => api(`/spaces/${encodeURIComponent(id)}${query}`, { method: "DELETE" });
      let answered = await send();
      if (answered.status === 423 && (await privateSpaces("unlock"))) answered = await send();
      if (!answered.ok) {
        const said = await answered.json().catch(() => ({}));
        throw new Error(said.detail?.detail || said.detail || "Couldn't delete that space.");
      }
      const gone = await answered.json();
      //: The moved notes by id (`refreshEntries` reads the notebook whole
      //: if it cannot patch them in safely).
      if (moveTo) await refreshEntries(gone?.restore?.moved?.entries || []);
      $("space-delete-dialog").close();
      // Standing in the space you just deleted has to move you somewhere real.
      if (activeSpaceId() === id) await setActiveSpace("default");
      else await loadSpaces();
      //: Undo (undo-1005) when the delete lost nothing: an empty space, or one
      //: whose contents moved, which go back row by row. A delete that took
      //: the contents with it has no Undo (`restore` is null): its files are
      //: gone from the disk, which is why the dialog asks first. The open space too:
      //: the switch to the default space keeps the stack (space-swap.js).
      let restore = gone?.restore;
      if (restore) {
        const remake = async () => {
          await apiJson("/spaces/restore", { method: "POST", body: JSON.stringify(restore) });
          await loadSpaces();
          if (moveTo) await refreshEntries(restore.moved?.entries || []);
        };
        const action = pushUndo(`Deleted the space “${gone.name}”`, remake, async () => {
          restore = (await apiJson(`/spaces/${encodeURIComponent(id)}${query}`, { method: "DELETE" })).restore || restore;
          await loadSpaces();
          if (moveTo) await refreshEntries(restore.moved?.entries || []);
        });
        toastAction(`Deleted “${gone.name}”.`, "Undo", async () => {
          settleUndoFromToast(action);
          await remake().catch((e) => toast(e.message, true));
        });
      }
    } catch (err) {
      error.textContent = err.message;
    }
  }

  //: Said at the move, where it is news: what goes into a private space goes from sight with it.
  const hides = (space) => (space.is_private ? " Hidden whenever it is locked." : "");

  //: Every space's list and the Notes sub-tab last shown (its goals and tasks carry the spaces' own).
  const allSpacesAgain = () => activeSpaceId() === SPACE_ALL && Promise.all([loadEntries(), showLazyNotesSection.again()]);

  //: Flip a space in or out of the everything-view. A view filter, not a
  //: privacy boundary: the space stays completely usable when selected.
  async function toggleSpaceHidden(id, hidden) {
    try {
      await apiJson(`/spaces/${id}`, {
        method: "PUT",
        body: JSON.stringify({ hidden_from_all: hidden }),
      });
      pushRequestUndo(
        hidden ? "Hid a space from All spaces" : "Showed a space in All spaces",
        `/spaces/${id}`,
        "PUT",
        { hidden_from_all: !hidden },
        { hidden_from_all: hidden },
        async () => {
          await loadSpaces();
          renderSpaceMenu();
          await allSpacesAgain();
        }
      );
      await loadSpaces();
      renderSpaceMenu();
      toast(
        hidden
          ? "Hidden from All spaces. It still opens normally when you pick it."
          : "Showing in All spaces again."
      );
      // The everything-view's contents just changed under whatever is on
      // screen, so it has to be re-read rather than left stale.
      await allSpacesAgain();
    } catch (error) {
      toast(error.message || voiceLine("failed", "change that space"), true);
    }
  }

  Object.assign(window, { batchMoveToSpace, moveNotesToSpace, moveThingsToSpace, rmSpace, toggleSpaceHidden });
})();
