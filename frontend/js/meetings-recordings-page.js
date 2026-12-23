// meetings-recordings-page.js: a recording's page: the player, its marks and its words, beside the Recordings list in a wide
// window (side-pane.js) and opened under its row in a narrow one (L-ui-modernisation-2950).
// Classic script, wrapped; loads right after meetings-recordings-more.js, sharing the `window.MeetingsKit` kit.

(() => {
  const kit = window.MeetingsKit;
  const { recordingFacts } = kit;
  const WIDE = "(min-width: 820px)";
  let pane = null;
  let drawn = 0;

  /** The page of the row `li`, made at its first opening and kept with it. */
  function recordingPage(li) {
    const own = li.recording;
    if (own.page) return own.page;
    const { rec, audio } = own;
    const label = rec.title || "this recording";
    const time = document.createElement("span");
    time.className = "muted recording-time";
    own.wave = kit.recordingWave(rec, audio, time);
    const speed = kit.recordingSpeed(audio);
    const pin = smallButton("ph:push-pin", `Mark this moment in ${label} (M)`, () => kit.addRecordingMark(li));
    pin.classList.add("recording-mark-add");
    own.act = document.createElement("div");
    own.act.className = "recording-act";
    own.act.append(kit.recordingPlayButton(audio, label), time, speed, pin);
    own.marks = document.createElement("ol");
    own.marks.className = "recording-marks";
    own.marks.setAttribute("aria-label", "Marks");
    own.page = document.createElement("div");
    own.page.className = "file-pane-words recording-page";
    own.page.append(own.wave, own.act, sidePane.part("Marks", own.marks, sidePane.line("None yet. Press the pin, or M, to mark a moment as it plays.", "muted recording-none")), words(own));
    kit.recordingMarksFill(li);
    kit.recordingRunLine(li);
    kit.recordingMarkKey(own.page, li);
    enhanceSelect(speed); // after it has a parent: the restyled opener goes beside it
    return own.page;
  }

  //: Its words, or the one press that gets them.
  function words(own) {
    const { rec, audio } = own;
    if (rec.transcribed) return sidePane.part("Transcript", (own.words = kit.recordingTranscript(rec, audio)));
    const failed = rec.transcription?.state === "failed";
    own.untold = sidePane.part(
      "Transcript",
      sidePane.line(failed ? "Transcribing it failed." : "Not transcribed yet."),
      sidePane.act(failed ? "ph:text-aa Try again" : "ph:text-aa Transcribe", "Transcribe it on this computer", () => kit.askTranscribe(rec))
    );
    return own.untold;
  }

  function draw(li) {
    const head = document.createElement("div");
    head.className = "file-pane-head";
    const name = document.createElement("h3");
    name.textContent = li.recording.rec.title || "Recording";
    const facts = document.createElement("p");
    facts.className = "muted recording-facts";
    recordingFacts(li.recording.rec, facts);
    li.recording.headFacts = facts;
    head.append(name, facts);
    const page = recordingPage(li);
    resizeNextFrame(kit.recordingsPaintJob);
    return [head, page];
  }

  //: Under its row, one at a time; the name says which way it is.
  function unfold(li, open) {
    for (const row of li.parentElement.querySelectorAll(".recording-row")) {
      const on = open && row === li;
      row.classList.toggle("is-open", on);
      row.querySelector(".recording-title").setAttribute("aria-expanded", String(on));
      if (!on && row.recording.page && row.contains(row.recording.page)) row.recording.page.remove();
    }
    if (!open || li.contains(li.recording.page || null)) return;
    li.append(recordingPage(li));
    resizeNextFrame(kit.recordingsPaintJob);
  }

  /** Opens the row's page where this window has it. `toggle`: a second press on a narrow window folds it away. */
  function recordingOpen(li, { byKey = false, toggle = false } = {}) {
    if (!matchMedia(WIDE).matches) return unfold(li, !toggle || !li.classList.contains("is-open"));
    pane.show(li);
    if (byKey) pane.root.querySelector("button")?.focus();
  }

  /** The list was drawn: `rows` are its rows, in order. */
  function recordingsDrawn(rows) {
    for (const li of rows) li.recording.serial ||= ++drawn;
    if (!pane) mount();
    pane.drawn(rows);
    if (matchMedia(WIDE).matches || !rows.length) return;
    const open = rows.find((li) => li.classList.contains("is-open"));
    unfold(open || rows[0], Boolean(open));
  }

  function mount() {
    const list = $("recordings-list");
    //: Before the pane's own listener: a page moves house, so the place it left is emptied first.
    matchMedia(WIDE).addEventListener("change", ({ matches }) => {
      for (const li of list.querySelectorAll(".recording-row")) {
        if (li.classList.contains("is-open")) unfold(li, false);
        if (matches) li.querySelector(".recording-title").removeAttribute("aria-expanded");
        else li.querySelector(".recording-title").setAttribute("aria-expanded", "false");
      }
      pane.root.replaceChildren();
    });
    pane = sidePane({
      after: list.parentElement,
      rows: list,
      id: "recordings-pane",
      label: "The chosen recording",
      wide: WIDE,
      refOf: (li) => li.dataset.recordingId,
      refAt: (node) => node.closest(".recording-row")?.dataset.recordingId,
      rowOf: (ref) => list.querySelector(`.recording-row[data-recording-id="${ref}"]`),
      sig: (li) => li.recording.serial,
      draw,
    });
    //: The rest of a row chooses it too.
    list.addEventListener("click", (event) => {
      const li = event.target.closest(".recording-row");
      if (li && pane.isOpen() && !event.target.closest("button, a, select, .menu-wrap")) pane.show(li);
    });
  }

  Object.assign(kit, { recordingOpen, recordingPage, recordingsDrawn });
})();
