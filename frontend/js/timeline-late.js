// timeline-late.js: functions of timeline.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

//: **The day before and the day after, in a daily note's head** (D6). The
//: notes list calls this for a note whose title is the ISO day
//: (`note-cards.js`); each button is `openDayPage` for its neighbour, which
//: opens that day's page or starts it. Labelled by the neighbour's weekday and
//: date rather than "Yesterday" and "Tomorrow", because the note being read
//: is rarely today's.
function dailyNotePair(key) {
  const wrap = document.createElement("div");
  wrap.className = "entry-daypair";
  const side = (delta, icon) => {
    const other = timelineDayShift(key, delta);
    const day = new Date(`${other}T00:00:00`);
    const short = day.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
    const long = day.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
    const verb = delta < 0 ? "The day before" : "The day after";
    return smallButton(
      delta < 0 ? `${icon} ${short}` : `${short} ${icon}`,
      `${verb}: open or start ${long}`,
      () => openDayPage(other)
    );
  };
  wrap.append(side(-1, "ph:caret-left"), side(1, "ph:caret-right"));
  return wrap;
}

//: The journal note itself: an ordinary note whose first line is the day
//: (`dailyNoteTitle`). Nothing else about it is special, which is the point:
//: it is searchable, it is in the graph, it exports, and a notebook opened in
//: another editor still has it.
//: **The button opens the composer, it does not write the note.** Asked for
//: directly: "if I click on the 'start today's note' button in the timeline,
//: it shouldnt make the note yet, it should open the capture tab and put in
//: the date text in the title and focus on the main text area". It used to
//: `POST /entries/daily/{day}` on the press, so a press you thought better of
//: left an empty note dated today in the notebook, in the graph and in every
//: export, and the day then had a note, which is what the button beside it
//: checks: pressing it once took the offer away and gave you nothing to
//: write in.
//:
//: Nothing is saved until the composer's own Save, which is also what makes
//: the duplicate guard unnecessary: five presses now fill the same two fields
//: five times rather than making five notes (INBOX 199). The endpoint stays
//: for the agent's own `add to today's note` tool, which has no composer.
//: `Ctrl+D` (WORLD_CLASS_PLAN D6): today's page if the day has one, else the
//: composer with the day's title, exactly what the Timeline's own button does
//: on today's bucket. Asked of `/timeline` for today, so the answer is the one
//: the Timeline itself would give (a note or a document titled with the day,
//: `timelineDailyNote`), and opened where that kind lives.
async function openTodaysPage() {
  return openDayPage(timelineBucketKey(new Date(), "day"));
}
