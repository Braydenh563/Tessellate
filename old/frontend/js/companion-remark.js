// companion-remark.js: what the companion says about the notebook, now and
// then (INBOX 743: "better popup messages and more varied"). The composer's
// remarks (`composer_voice.remarks`, no model) reach the page through
// `GET /insights/remarks`: a reminder due, a note from this day in an earlier
// year, an open item, a quiet day. Lazy: the boot carries only a stand-in
// (lazy-entries.js) that fetches this file when the mood tick first asks.
//
// Never twice in a week: each remark has a `fact` (what it is about) and the
// facts it has said are kept on this computer with their time; at most three a
// day, none within 20 s of a key press (CHAT_PLAN P11). Said in
// the speech bubble the poke lines use (`nameMarkSay`), held for as long as it
// takes to read, and only while it could act at all (`nameMarkBuddyReact`
// already refused under reduced motion, a hidden page, a menu, a carry).
(() => {
  //: The facts it has said and when ({fact: ms}), kept on this computer. A fact is what a remark is
  //: about (a note, a reminder), not its words, so rewording never says it twice (CHAT_PLAN P11).
  const NMB_REMARK_SAID = "nm-buddy-remarks-said";
  const NMB_REMARK_DAY = "nm-buddy-remarks-day";
  //: At most this many a day, none within this long of a key press, one switch (What it does).
  const NMB_REMARK_DAILY = 3;
  const NMB_REMARK_KEY_QUIET_MS = 20000;
  const NMB_REMARK_STORE = 200;
  const NMB_DAY_MS = 86400000;

  //: The first remark whose fact has not been said within its days (7, or ever for a tension).
  function nameMarkRemarkPick(remarks, said, now) {
    return (remarks || []).find((r) => r.text && !(said[r.fact || r.key] > now - (r.ttl_days || 7) * NMB_DAY_MS));
  }

  //: Whether a remark may be said now: under the day's count and not just after typing.
  function nameMarkRemarkMay(day, today, now, keyAt) {
    return (day.day !== today || day.n < NMB_REMARK_DAILY) && now - (keyAt || 0) >= NMB_REMARK_KEY_QUIET_MS;
  }

  //: One press on the bubble itself, its own row under the text (L-general-444: inline, the chip ran on from the full
  //: stop and its height pushed the last line down); `.nm-say-acts` gives the gap and takes the pointer the bubble ignores.
  function nameMarkSayChip(bubble, label, press) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "ghost small nm-say-act";
    chip.textContent = label;
    chip.addEventListener("click", () => press(chip));
    const row = document.createElement("span");
    row.className = "nm-say-acts";
    row.appendChild(chip);
    bubble.appendChild(row);
  }

  //: A dated plan's reminder, offered on the bubble itself and made on a press.
  function nameMarkRemarkAct(bubble, act) {
    if (!bubble || !act) return;
    nameMarkSayChip(bubble, act.label, async (chip) => {
      chip.disabled = true;
      try {
        const made = await apiJson("/reminders", { method: "POST", body: JSON.stringify({ text: act.text, due_at: act.due_at, entry_id: act.entry_id }) });
        reminderMadeUndo(made);
        chip.remove();
      } catch (error) {
        chip.disabled = false;
        toast(error.message || voiceLine("failed", "make that reminder"), true);
      }
    });
  }

  //: After a save (L-general-1103): once the note is filed, the figure says where, with Move (the category sheet the
  //: card's Move uses). Only for a filing somebody or something decided; a stand-in, a wait or a failure is the
  //: composer line's and the toast's to say. Quiet when the figure is off, asleep, being dragged, in a menu or on a
  //: hidden page, and under the "Say something from your notes" switch.
  function nameMarkBuddyFiled(status, entryId) {
    const buddy = document.getElementById("nm-buddy");
    if (!buddy?.isConnected || document.hidden || !status?.category || !entryId || status.is_draft) return false;
    if (status.filing_state === "pending" || status.filing_state === "standin" || status.filing_state === "failed" || status.filed_by === "none") return false;
    if (buddy.classList.contains("nm-buddy-dragging") || buddy.classList.contains("nmb-sleep")) return false;
    if (nameMarkBuddyActOff("remark") || window.nameMarkBuddyMenuOpen?.()) return false;
    nameMarkSay(buddy, `Filed under “${status.category}”.`, 9000);
    const bubble = buddy.querySelector(".nm-say");
    nameMarkSayChip(bubble, "Move", () => {
      bubble.remove();
      chooseNoteCategory([entryId], status.category);
    });
    return true;
  }

  //: Given a buddy it is a poke's answer (`nameMarkRemarkAsk`); with none, the unprompted remark.
  async function nameMarkBuddyRemark(poked) {
    if (poked) return nameMarkRemarkAsk(poked);
    const now = Date.now();
    const today = new Date(now).toLocaleDateString("en-CA");
    const day = prefs.json(NMB_REMARK_DAY, {});
    if (!nameMarkRemarkMay(day, today, now, nmb.keyAt)) return;
    let body;
    try {
      body = await apiJson("/insights/remarks?unprompted=1", { silent: true });
    } catch (e) {
      return;
    }
    const said = prefs.json(NMB_REMARK_SAID, {});
    const next = nameMarkRemarkPick(body.remarks, said, now);
    const buddy = document.getElementById("nm-buddy");
    //: It may have been picked up, hidden or put to sleep while the call ran.
    if (!next || !buddy?.isConnected || nameMarkBuddyStill() || document.hidden) return;
    if (buddy.classList.contains("nm-buddy-dragging") || buddy.classList.contains("nmb-sleep")) return;
    //: Typing began while the call ran: the remark waits for the next tick, unsaid.
    if (!nameMarkRemarkMay(day, today, Date.now(), nmb.keyAt)) return;
    const kept = Object.entries({ ...said, [next.fact || next.key]: now }).sort((a, b) => b[1] - a[1]).slice(0, NMB_REMARK_STORE);
    prefs.setJSON(NMB_REMARK_SAID, Object.fromEntries(kept));
    prefs.setJSON(NMB_REMARK_DAY, { day: today, n: (day.day === today ? day.n : 0) + 1 });
    //: After a frame has drawn the page (INBOX 1726: 213ms, 210 of it forced layout).
    nmb.afterClean(() => {
      if (!buddy.isConnected || nameMarkBuddyStill() || document.hidden) return;
      nameMarkBuddyExpress("happy", 2400);
      nameMarkRemarkShow(buddy, next);
    });
  }

  //: A remark in the bubble: held as long as it takes to read, its act (or, with none, its source note) as the tap.
  function nameMarkRemarkShow(buddy, next) {
    nameMarkSay(buddy, next.text, Math.min(12000, 2500 + 60 * next.text.length) + (next.act ? 8000 : 0));
    const bubble = buddy.querySelector(".nm-say");
    //: An act is the bubble's tap; without one, its source is (open the first note it names).
    const source = (next.sources || []).find((id) => Number.isInteger(id));
    if (next.act) nameMarkRemarkAct(bubble, next.act);
    else if (source && bubble) {
      bubble.classList.add("nm-say-source");
      bubble.title = "Open the note this is from";
      bubble.addEventListener("click", (event) => {
        event.stopPropagation();
        bubble.remove();
        switchTab("notes").then(() => flashEntry(source));
      });
    }
  }

  //: A poke asks it something: the notebook's own news (L-general-876), each press the next one and never the same
  //: twice running, the mood line only when nothing is due. The day's cap is for what it says unprompted, not for this.
  const NMB_ASK_FRESH_MS = 60000;
  let askRemarks = [];
  let askAt = 0;
  let askNext = 0;

  async function nameMarkRemarkAsk(buddy) {
    const mood = () => nameMarkSay(buddy, nameMarkLine(buddy.dataset.seed || ""));
    if (Date.now() - askAt > NMB_ASK_FRESH_MS) {
      try {
        const body = await apiJson("/insights/remarks", { silent: true });
        askRemarks = (body.remarks || []).filter((r) => r.text);
        askAt = Date.now();
        askNext = 0;
      } catch (e) {
        askRemarks = [];
      }
    }
    if (!buddy.isConnected) return;
    if (!askRemarks.length) return mood();
    //: Each remark once, then a mood line, round again: one fact is never said on every poke (L-chat-781).
    const turn = askNext % (askRemarks.length + 1);
    askNext += 1;
    if (turn === askRemarks.length) return mood();
    nameMarkRemarkShow(buddy, askRemarks[turn]);
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { nameMarkBuddyFiled, nameMarkBuddyRemark });
})();
