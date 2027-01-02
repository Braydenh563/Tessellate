// moved-lines.js: what a later note changed ("Since then, 22 Dec: “launch has to be 23 February now”"), on the note
// it changed, on the note that changed it and on the reminder set for the old day. The server finds it
// (ai/moved_on.py, api/moved_out.py) and gives each side's own sentence. One line a change: the words open the
// other note, the reminder moves with one press, and "Not the same thing" is remembered.

(() => {
  const day = (when) => clockOptions.day(when, { day: "numeric", month: "short" });
  const written = (iso) => day(new Date(`${iso}T00:00`));

  /** The reminder to the new day, or to the bin when the thing is off. Undo puts it back, and the line that offered it. */
  async function moveReminder({ id, due_at: was, to }, redraw) {
    const send = (path, method, body) => async () => {
      await apiJson(`/reminders/${id}${path}`, { method, ...(body && { body: JSON.stringify({ ...body, restore: true }) }) });
      loadReminders();
      redraw?.();
    };
    const go = to ? send("", "PUT", { due_at: to }) : send("", "DELETE");
    await go();
    if (to) offerUndo("Moved a reminder", `Reminder moved to ${reminderDueText(to)}.`, send("", "PUT", { due_at: was }), go);
    else offerUndo("Moved a reminder to the bin", "Moved the reminder to the bin.", send("/restore", "POST"), go);
  }

  /** One change. `redraw` reads again what is showing it; `leave` closes the surface it stands on before the note opens. */
  function line(change, { reminder = change.reminder, redraw, leave, short }) {
    const box = Object.assign(document.createElement("div"), { className: "moved-line" });
    box.dataset.key = change.key;
    const icon = Object.assign(document.createElement("i"), { className: `ph ${change.way === "since" ? "ph-arrow-bend-up-right" : "ph-arrow-bend-up-left"}`, ariaHidden: "true" });
    const open = () => {
      leave?.();
      openThing("note", change.entry_id);
    };
    const words = Object.assign(document.createElement("span"), { className: "moved-line-words" });
    const end = Object.assign(document.createElement("span"), { className: "moved-line-end" });
    const said = Object.assign(document.createElement("button"), { type: "button", className: "link-button is-name", textContent: `“${change.said}”` });
    said.title = change.title ? `Open “${change.title}”` : "Open the note";
    said.addEventListener("click", open);
    words.append(`${change.way === "since" ? "Since then" : "Changes what you wrote"}, ${written(change.on)}: `, said);
    box.append(icon, words, end);

    if (reminder && change.done) {
      const tick = smallButton("ph:check Tick it", `Mark “${reminder.text}” done`, async () => {
        tick.disabled = true;
        await lazyScript("/js/reminder-follow.js").then(() => followReminder.done(reminder.id));
        tick.disabled = false;
      });
      end.append(tick);
    } else if (reminder) {
      const label = reminder.to ? `${short ? "Move" : "Move reminder"} to ${day(parseServerTime(reminder.to))}` : "Bin its reminder";
      const move = smallButton(label, reminder.to ? `“${reminder.text}”, ${reminderDueText(reminder.due_at)} to ${reminderDueText(reminder.to)}` : `“${reminder.text}”, ${reminderDueText(reminder.due_at)}`, async () => {
        move.disabled = true;
        await moveReminder(reminder, redraw).catch((error) => toast(error.message, true));
        move.disabled = false;
      });
      end.append(move);
    }

    const notSame = async () => {
      const send = async (undo) => {
        await apiJson("/entries/moved/not-now", { method: "POST", body: JSON.stringify({ key: change.key, undo }) });
        redraw?.(change);
        if (short) loadReminders();
      };
      try {
        await send(false);
      } catch (error) {
        return toast(error.message, true);
      }
      offerUndo("Set two notes apart", "Kept as two different things.", () => send(true), () => send(false));
    };
    end.append(
      kebabMenu(
        [
          { label: `${thingIcon("note")} Open the other note`, run: open },
          { label: "ph:not-equals Not the same thing", title: "These are about different things", run: notSame },
        ],
        "Actions for this change"
      )
    );
    return box;
  }

  /** The lines of a note (`entry.moved`) in one block, or null when nothing changed. */
  function movedLines(entry, options = {}) {
    if (!entry.moved?.length) return null;
    const block = Object.assign(document.createElement("div"), { className: "moved-lines" });
    const redraw = (change) => refreshEntries([entry.id, ...(change ? [change.entry_id] : [])]);
    block.append(...entry.moved.map((change) => line(change, { redraw, ...options })));
    return block;
  }

  /** The line under a reminder set for a day a later note moved or called off. */
  movedLines.reminder = (reminder) => line(reminder.moved, { reminder: { ...reminder, to: reminder.moved.to }, redraw: () => refreshEntries([reminder.entry_id, reminder.moved.entry_id]), short: true });

  /** On a note's card, above its foot (a run of cards to read only has no acts, so none of these). */
  movedLines.card = (foot, entry, { actions }) => {
    const block = actions ? movedLines(entry) : null;
    if (block) foot.before(block);
  };

  /** Under `words` on a surface that shows one note at a time: `still()` says it is that note yet, `after()` lays it out again. */
  movedLines.under = (words, entry, still, after) => {
    words.parentElement.querySelector(".moved-lines")?.remove();
    const redraw = async () => {
      const fresh = await apiJson(`/entries/${entry.id}`, { silent: true }).catch(() => null);
      if (fresh && still()) movedLines.under(words, fresh, still, after);
      refreshEntries([entry.id]);
    };
    const block = movedLines(entry, { redraw });
    if (block) words.after(block);
    after();
  };

  window.movedLines = movedLines;
})();
