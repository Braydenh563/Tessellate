// notes-sync.js: a change made on another device shows here (`followNoteChanges`, its timer and the
// visibility listener). Moved out of notes-list.js (LEDGER L698, L639) to come off the boot file: lazy, the
// `notesSync` bundle, started by `ensureModule("notesSync")` where notes-list.js used to call it, so it begins
// as early as it did. Nothing else calls it.


//: **A change made on another device shows here** (INBOX 881, the owner
//: 2026-10-11: "what if I make a change on my phone?? does it live
//: update??"). Every `NOTE_CHANGES_MS` while the page is visible, and at once
//: when it comes back (the phone's browser brought forward), the list asks
//: `GET /entries/changes` which notes moved since its last answer and
//: patches those in with `refreshEntries`. The note being edited is left
//: alone: its Save sends `base_hash`, so a newer text from elsewhere still
//: gets the Keep mine / Take theirs prompt rather than being overwritten
//: under the person's cursor. `seen` drops an id already refreshed at the
//: same `updated_at` (the server's stamp overlaps by two seconds).
const NOTE_CHANGES_MS = 15_000;
const noteChanges = { since: "", seen: new Map(), timer: 0, busy: false, quiet: 0, again: false };
async function followNoteChanges() {
  clearTimeout(noteChanges.timer);
  if (document.hidden) return;
  noteChanges.timer = setTimeout(followNoteChanges, noteChanges.since ? NOTE_CHANGES_MS * (noteChanges.quiet >= 4 ? 2 : 1) : 2000);
  //: The first stamp is taken as soon as there is a session, before the list
  //: has finished loading, so a change made while it loads is not missed.
  if (noteChanges.busy || !authToken() || (noteChanges.since && !entriesComplete)) return;
  noteChanges.busy = true;
  try {
    const body = await apiJson(`/entries/changes?since=${encodeURIComponent(noteChanges.since)}`, { silent: true });
    const first = !noteChanges.since;
    noteChanges.since = body.since;
    if (first) return;
    //: More than one answer holds: an empty patch is `refreshEntries`'s full read.
    if (body.more) return void refreshEntries([]);
    const ids = body.ids.filter((id) => id !== appState.get("note") && noteChanges.seen.get(id) !== body.stamps[id]);
    if (noteChanges.seen.size > 500) noteChanges.seen.clear();
    for (const id of body.ids) noteChanges.seen.set(id, body.stamps[id]);
    //: Battery: four empty answers in a row slow the ask to 30 s; a change or a return to the tab restores 15 s.
    noteChanges.quiet = body.ids.length ? 0 : noteChanges.quiet + 1;
    if (!ids.length) return;
    //: Lists kept by `cacheMs` (Library, L-general-506) are asked again, not served stale.
    clearApiCache();
    await refreshEntries(ids);
    refreshNotePage(ids);
  } catch {
    /* offline or locked: the next tick asks again */
  } finally {
    noteChanges.busy = false;
    if (noteChanges.again) {
      noteChanges.again = false;
      followNoteChanges();
    }
  }
}
document.addEventListener("visibilitychange", () => {
  noteChanges.quiet = 0;
  followNoteChanges();
});
followNoteChanges();

//: **Another window of this notebook wrote a note** (LEDGER L585). The writing window posts a tick on a
//: BroadcastChannel once the server has answered (`api()` fires `notebook-written`); this one asks
//: `/entries/changes` at once instead of at its next 15 s tick, so a created, edited, binned or moved note shows
//: here within about a second. The note being edited here stays untouched: its Save still meets the
//: edit-conflict prompt. Lock and theme already ride `storage` (settings-wiring.js, ai-tools.js), the space
//: switch too (spaces-find.js): a prefs write is a storage event, which a channel would only repeat.
if (window.BroadcastChannel) {
  const noteChannel = new BroadcastChannel("memorymap-notes");
  document.addEventListener("notebook-written", () => noteChannel.postMessage(activeSpaceId()));
  noteChannel.onmessage = (event) => {
    if (event.data !== activeSpaceId()) return; // a write in another space moves nothing in this list
    noteChanges.quiet = 0;
    //: A tick during an answer in flight is asked again when it lands, not dropped.
    noteChanges.busy ? (noteChanges.again = true) : followNoteChanges();
  };
}

//: **Left open overnight**, "today" and "tomorrow" move: the tab on screen that says them is drawn again the
//: first minute of a new day, or when the window comes back. Not under a hand that is typing.
(() => {
  const dayShown = { day: new Date().toDateString(), tabs: ["dashboard", "library", "reminders", "timeline"] };
  function followDayChange() {
    const day = new Date().toDateString();
    const at = document.activeElement;
    //: Text entry only: a ticked box or a pressed button keeps the focus, and the day would wait on it for ever.
    const typing = at?.isContentEditable || at?.tagName === "TEXTAREA"
      || (at?.tagName === "INPUT" && !["checkbox", "radio", "button", "submit", "reset", "range", "color", "file", "image"].includes(at.type));
    if (day === dayShown.day || document.hidden || !authToken() || typing) return;
    dayShown.day = day;
    clearApiCache();
    const tab = document.body.dataset.tab || "dashboard";
    if (dayShown.tabs.includes(tab)) refreshActiveTab();
    //: Goals, Tasks and Promises say "due today" and roll a repeating list over; the chat list heads its days.
    else if (tab === "notes") showLazyNotesSection.again();
    else if (tab === "chat") loadConversationList();
  }
  setInterval(followDayChange, 60_000);
  document.addEventListener("visibilitychange", followDayChange);
})();

//: A deleted meeting takes its unsent words.
document.addEventListener("notebook-written", (e) => {
  const id = /E.entries.(\d+)(.p|$)/.exec(e.detail)?.[1];
  if (id) for (const key in localStorage) if (key.startsWith(`meeting-draft:${id}@`)) prefs.remove(key);
});
