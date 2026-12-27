// meetings-recordings-more.js: a recording's transcript, menu, speaker names, transcription watch and trim, out of meetings.js (L-world-class-914 size cap).
// Classic script, wrapped; loads right after meetings-recordings.js, sharing the `window.MeetingsKit` kit.

(() => {
  const kit = window.MeetingsKit;
  const { meetingBinPair, meetingClockText, meetingContainerName, meetingFormRow, openRecordings, recordingFacts, recordingReady, renderRecordings } = kit;

  //: **The transcript on its recording's page** (28.5 row 7): each line a button
  //: that plays from its moment, the line being spoken marked, as Otter's
  //: are. Read when the page is first opened: an hour is about 700 lines, and the shelf
  //: lists every recording.
  function recordingTranscript(rec, audio) {
    const list = document.createElement("ol");
    list.className = "recording-transcript";
    list.recordingRead = recordingTranscriptFill(rec, audio, list); // a mark waits for it (`recordingShowLine`)
    return list;
  }

  //: One line of a transcript, pressed to play or to pick: its time, who says it and the words.
  function recordingLineButton(seg) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "recording-line";
    button.dataset.start = String(seg.start);
    button.setAttribute("aria-pressed", "false");
    const at = document.createElement("span");
    at.className = "muted recording-line-at";
    at.textContent = meetingClockText(seg.start);
    const said = document.createElement("span");
    said.textContent = seg.text;
    //: A speaker only when the model named the turns (row 11).
    if (seg.speaker) {
      const who = document.createElement("span");
      who.className = "recording-line-who";
      who.textContent = seg.speaker;
      button.append(at, who, said);
    } else button.append(at, said);
    return button;
  }

  //: What the row above the lines says: how many are picked, or how to pick them here.
  function pickedLinesNote(count, picking) {
    if (count) return `${nounCount(count, "line")} picked`;
    if (picking) return "Press each line to pick it";
    if (matchMedia("(pointer: coarse)").matches) return "Copy lines or say who speaks them";
    return "Shift-click picks a run of lines to copy or give to a speaker";
  }

  async function recordingTranscriptFill(rec, audio, list) {
    let body = null;
    try {
      body = await apiJson(`/recordings/${rec.id}/transcript`);
    } catch (error) {
      //: A line inside the card, the small-panel recipe (`.empty-line`).
      const line = document.createElement("li");
      line.className = "muted empty-line";
      line.textContent = error.message || "Couldn't read the transcript.";
      list.replaceChildren(line);
      return;
    }
    //: **Copying lines** (INBOX 1300 C40, the owner: "no way to copy
    //: individual or multiple lines of the transcript"). A line's own copy
    //: button shows on hover and focus; Shift-click on a line picks the run
    //: from the last one clicked (Ctrl or Cmd-click adds one) and a plain click
    //: still plays; the row's ⋯ copies the picked lines or all of them, with
    //: the times or without. The keys work as the clicks do: Shift+Enter on a
    //: focused line is a Shift-click.
    const segs = body.segments;
    const picked = new Set();
    let anchor = -1;
    let picking = false; // a press picks instead of playing: how a phone, with no Shift, picks lines
    const lineText = (seg, times) =>
      `${times ? `[${meetingClockText(seg.start)}] ` : ""}${seg.speaker ? `${seg.speaker}: ` : ""}${seg.text}`;
    const copyLines = (indexes, times, button) => copyToClipboard(indexes.map((i) => lineText(segs[i], times)).join("\n"), button);
    const tools = document.createElement("li");
    tools.className = "recording-transcript-tools";
    const note = document.createElement("span");
    note.className = "muted";
    const buttons = [];
    const sync = () => {
      note.textContent = pickedLinesNote(picked.size, picking);
      buttons.forEach((button, i) => {
        const on = picked.has(i);
        button.classList.toggle("is-picked", on);
        button.setAttribute("aria-pressed", String(on));
      });
    };
    const pickFirst = () => {
      picking = true;
      sync();
      toast("Press the lines you want, then choose that again.", "info");
    };
    const chosen = () => [...picked].sort((a, b) => a - b);
    const copyPicked = (times) => (picked.size ? copyLines(chosen(), times) : pickFirst());
    const all = segs.map((_, i) => i);
    const menu = kebabMenu(
      [
        makeMenuItem("ph:copy Copy picked lines", "Copy the lines you picked, text only", () => copyPicked(false)),
        makeMenuItem("ph:clock Copy picked lines with times", "Copy the lines you picked, each starting with its time", () => copyPicked(true)),
        makeMenuItem("ph:user-switch Say who speaks the picked lines", "Give the lines you picked to a speaker", () => (picked.size ? nameRecordingLines(rec, segs, chosen()) : pickFirst())),
        makeMenuItem("ph:copy Copy all", "Copy the whole transcript, text only", () => copyLines(all, false)),
        makeMenuItem("ph:clock Copy all with times", "Copy the whole transcript, each line starting with its time", () => copyLines(all, true)),
        makeMenuItem("ph:x Clear the picked lines", "Let go of the lines you picked", () => (picked.clear(), (picking = false), sync())),
      ],
      "The transcript's lines"
    );
    tools.append(note, menu);
    const lines = segs.map((seg, i) => {
      const li = document.createElement("li");
      li.className = "recording-line-row";
      const button = recordingLineButton(seg);
      button.addEventListener("click", async (event) => {
        if (picking || event.shiftKey || event.ctrlKey || event.metaKey) {
          if (event.shiftKey && anchor >= 0) {
            for (let n = Math.min(anchor, i); n <= Math.max(anchor, i); n += 1) picked.add(n);
          } else if (picked.has(i)) picked.delete(i);
          else picked.add(i);
          anchor = i;
          return sync();
        }
        anchor = i;
        await recordingReady(audio);
        audio.currentTime = seg.start / 1000;
        recordingReady.play(audio);
      });
      buttons.push(button);
      const copy = smallButton("ph:copy", "Copy this line", () => copyLines([i], false, copy));
      copy.classList.add("recording-line-copy");
      copy.setAttribute("aria-label", `Copy the line at ${meetingClockText(seg.start)}`);
      li.append(button, copy);
      return li;
    });
    list.replaceChildren(tools, ...lines);
    sync();
    if (!list.recordingLines) audio.addEventListener("timeupdate", () => recordingTranscriptNow(list, list.recordingLines, audio.currentTime * 1000));
    list.recordingLines = segs;
  }

  function recordingTranscriptNow(list, segments, ms) {
    const now = segments.findLastIndex((seg) => seg.start <= ms);
    list.querySelectorAll(".recording-line").forEach((button, i) => {
      button.classList.toggle("is-now", i === now);
      if (i === now) button.setAttribute("aria-current", "true");
      else button.removeAttribute("aria-current");
    });
  }

  //: The file extension for a container name that is not one (an MP4 audio file
  //: is .m4a); webm, ogg and wav are their own.
  const RECORDING_EXTENSIONS = { mp4: "m4a" };

  async function askTranscribe(rec) {
    if (voiceStatus === null) voiceStatus = await apiJson("/voice/status").catch(() => ({ available: false }));
    if (!voiceStatus.available) return toast(voiceStatus.hint || "Transcribing needs the Voice notes package, in Settings, Packages.", "info");
    transcribeRecording(rec);
  }

  function recordingMenu(rec) {
    const items = [
      makeMenuItem("ph:pencil-simple Rename", "Give this recording a name", () => renameRecording(rec)),
      ...(rec.note?.id ? [makeMenuItem("ph:note Open its note", "Open the note this recording is in", () => flashEntry(rec.note.id))] : []),
      makeMenuItem("ph:arrow-u-up-left Referenced by", "Notes, documents, boards and maps that point at this recording", () => referencedBy("recording", rec.id, rec.title || "Untitled recording")),
      makeMenuItem("ph:download-simple Download audio", "Save the recording as an audio file", () => downloadFromApi(`/media/recordings/${rec.id}`, `${(rec.title || "recording").replace(/[^A-Za-z0-9._ -]/g, "_")}.${RECORDING_EXTENSIONS[meetingContainerName(rec.mime)] || meetingContainerName(rec.mime)}`)),
      makeMenuItem("ph:scissors Trim", "Keep part of it as a new recording; the original stays until the bin is emptied", () => openRecordingTrim(rec)),
      ...filedLine.menu("recording", rec.id, renderRecordings),
    ];
    //: Always offered. It used to appear only when `voiceStatus` said the add-on
    //: was there, and that is fetched by the recorder alone: a library opened
    //: first had no Transcribe even with the add-on installed, and one without
    //: the add-on had no row to say why. Pressed, it asks once and either runs
    //: or says what is missing.
    items.push(makeMenuItem("ph:text-aa Transcribe", "Transcribe it on this computer", () => askTranscribe(rec)));
    if (rec.transcribed) {
      const name = (rec.title || "recording").replace(/[^A-Za-z0-9._ -]/g, "_");
      //: By voice, from the audio: behind the optional Speakers bundle, which the action points to when it is missing.
      //: Speaker 1, 2, 3 from the audio, as a background run on the card. It replaces the names the transcript has, so it asks first when there are any.
      items.push(makeMenuItem("ph:waveform Label speakers by voice", "Tell who speaks each line from their voice, on this computer", async () => {
        try {
          voiceStatus = await apiJson("/voice/status").catch(() => voiceStatus || { available: false });
          if (!voiceStatus.speakers_by_voice) {
            toast(appName.fill("Telling voices apart needs “Speaker labels” in Settings, Packages. Install the {name:speakersPackage|low}, then try again."), "info");
            extraNoticeMount($("xn-speakers"), "speakers", { fresh: true });
            return;
          }
          const body = await apiJson(`/recordings/${rec.id}/transcript`);
          if (body.speakers && !(await confirmDialog(REPLACES_NAMES, { confirmLabel: "Label by voice" }))) return;
          const started = await apiJson(`/recordings/${rec.id}/speakers/voice`, { method: "POST" });
          watchRecordingTranscription(rec, { was: body.segments.map((seg) => seg.speaker) });
          recordingCardsRun(rec.id, started.transcription);
        } catch (error) {
          toast(error.message || voiceLine("failed", "label the speakers"), true);
        }
      }));
      //: Row 11: offered only with a model on; with none, no label is shown.
      if (!aiIsOff()) items.push(makeMenuItem("ph:users-three Name the speakers", "Let the local AI name who speaks each turn, from what is said", () => nameRecordingSpeakers(rec)));
      items.push(makeMenuItem("ph:user-switch Rename a speaker", "Change a speaker's name everywhere in this transcript", () => renameRecordingSpeaker(rec)));
      items.push(
        makeMenuItem("ph:closed-captioning Subtitles (SRT)", "Download the transcript with its times as an SRT file", () => downloadFromApi(`/recordings/${rec.id}/transcript.srt`, `${name}.srt`)),
        makeMenuItem("ph:closed-captioning Subtitles (VTT)", "Download the transcript with its times as a WebVTT file", () => downloadFromApi(`/recordings/${rec.id}/transcript.vtt`, `${name}.vtt`))
      );
    }
    items.push(makeMenuItem("ph:trash Move to bin", "Put it in the bin", () => binRecording(rec)));
    return items;
  }

  //: The transcript on this recording's page drawn again, if it is open.
  function speakersShown(rec) {
    for (const li of document.querySelectorAll(`#recordings-list [data-recording-id="${Number(rec.id)}"]`)) {
      const { words, audio } = li.recording || {};
      if (words) words.recordingRead = recordingTranscriptFill(rec, audio, words);
    }
  }

  const putSpeakers = async (rec, was, now) => {
    const kept = await apiJson(`/recordings/${rec.id}/speakers/lines`, { method: "PUT", body: JSON.stringify({ was, now }) });
    speakersShown(rec);
    return kept;
  };

  //: **Every change of who speaks has one Undo**: each line's speaker as it was, put back only while the lines still say
  //: what this change wrote. By name it could not be: "Sam" renamed to a "Priya" already there came back as Sam throughout.
  function undoSpeakers(rec, { was, now }, label, message) {
    const lines = now.filter((who, i) => who !== was[i]).length;
    if (!lines) return toast("Every line already says that.", "info");
    offerUndo(label, `${message} on ${nounCount(lines, "line")}.`, () => putSpeakers(rec, now, was), () => putSpeakers(rec, was, now));
  }

  //: The speakers of a transcript, each with how much they say and how they begin.
  async function pickSpeaker(segs, title, extra = []) {
    const lines = new Map();
    for (const seg of segs) if (seg.speaker) lines.set(seg.speaker, [...(lines.get(seg.speaker) || []), seg.text]);
    const people = [...lines].map(([name, said]) => ({ icon: "ph:user", label: name, about: `${nounCount(said.length, "line")} · ${said[0].slice(0, 80)}`, value: name }));
    if (people.length + extra.length < 2) return people[0]?.value ?? extra[0]?.value;
    const shell = pickerDialog({ title, placeholder: "Find a speaker", searchLabel: "Find a speaker" });
    const box = pickerListbox(shell, "Speakers");
    const paint = () => {
      const term = shell.search.value.trim().toLowerCase();
      box.fill([...people.filter((one) => one.label.toLowerCase().includes(term)), ...extra], term, pickerEmpty("speakers", term, "ph:user", ""));
    };
    shell.search.addEventListener("input", paint);
    paint();
    return new Promise((resolve) => shell.open(resolve));
  }

  //: Ledger 1514: speaker names are the person's to correct: which speaker (only asked when there are several), then the
  //: new name. Blank takes the name off.
  async function renameRecordingSpeaker(rec) {
    try {
      const { segments } = await apiJson(`/recordings/${rec.id}/transcript`);
      if (!segments.some((seg) => seg.speaker)) {
        toast("This transcript has no speaker labels yet. Label the speakers first.", "info");
        return;
      }
      const from = await pickSpeaker(segments, "Rename which speaker?");
      if (!from) return;
      const typed = await promptDialog(`New name for ${from}`, from, { confirmLabel: "Save", leave: null, note: "Leave it blank to take the name off." });
      const to = typed?.trim();
      if (to === undefined || to === from) return;
      const kept = await apiJson(`/recordings/${rec.id}/speakers`, { method: "PUT", body: JSON.stringify({ from_name: from, to_name: to }) });
      speakersShown(rec);
      undoSpeakers(rec, kept, "Renamed a speaker", to ? `“${from}” is now “${to}”` : `Took “${from}” off`);
    } catch (error) {
      toast(error.message || voiceLine("failed", "rename that speaker"), true);
    }
  }

  //: One line heard as the wrong person, or a run of them: the picked lines, and nobody else's.
  async function nameRecordingLines(rec, segs, picked) {
    try {
      let who = await pickSpeaker(segs, `Who says ${picked.length === 1 ? "this line" : `these ${picked.length} lines`}?`, [
        { icon: "ph:user-plus", label: "Somebody else…", about: "Type their name", value: { fresh: true } },
        { icon: "ph:user-minus", label: "Nobody", about: "Take the name off", value: { none: true } },
      ]);
      if (who?.fresh) who = await promptDialog("Who says it?", "", { confirmLabel: "Name them", required: true, leave: null });
      if (!who) return;
      const was = segs.map((seg) => seg.speaker);
      const now = [...was];
      for (const i of picked) now[i] = who.none ? null : who;
      const kept = await putSpeakers(rec, was, now);
      undoSpeakers(rec, kept, "Named who speaks", who.none ? "Took the name off" : `“${who}”`);
    } catch (error) {
      toast(error.message || voiceLine("failed", "name those lines"), true);
    }
  }

  const REPLACES_NAMES = "This replaces the speaker names in this transcript, including any you renamed.";

  async function nameRecordingSpeakers(rec) {
    try {
      const { speakers } = await apiJson(`/recordings/${rec.id}/transcript`);
      if (speakers && !(await confirmDialog(REPLACES_NAMES, { confirmLabel: "Name the speakers" }))) return;
      const kept = await apiJson(`/recordings/${rec.id}/speakers`, { method: "POST" });
      speakersShown(rec);
      if (!kept.speakers) return void toast("The local AI could not tell the speakers apart.", "info");
      undoSpeakers(rec, kept, "Named the speakers", "Speakers named");
    } catch (error) {
      toast(error.message || voiceLine("failed", "name the speakers"), true);
    }
  }

  async function renameRecording(rec) {
    const title = await promptDialog("Name this recording", rec.title || "", { confirmLabel: "Rename", required: true, leave: null });
    if (title === null || title === undefined || title.trim() === (rec.title || "")) return;
    const before = rec.title || "";
    const put = (value) => apiJson(`/recordings/${rec.id}`, { method: "PATCH", body: JSON.stringify({ title: value }) }).then(renderRecordings);
    try {
      await put(title.trim());
    } catch (error) {
      return void toast(error.message, true);
    }
    pushUndo("Renamed a recording", () => put(before), () => put(title.trim()));
    if (before) offerWikiRename(null, { renamed_from: before }, `/recordings/${rec.id}`);
  }

  async function binRecording(rec) {
    const undo = () => apiJson(`/recordings/${rec.id}/restore`, { method: "POST" }).then(renderRecordings);
    const redo = () => apiJson(`/recordings/${rec.id}`, { method: "DELETE" }).then(renderRecordings);
    try {
      await redo();
    } catch (error) {
      toast(error.message || voiceLine("failed", "delete that recording"), true);
      return;
    }
    offerUndo("Deleted a recording", `“${rec.title || "Recording"}” is in the bin.`, undo, redo, { also: GO_TO_BIN });
  }

  //: The ⋯'s Transcribe: a background run (V1), its progress on the card and
  //: in the running panel; when it ends the transcript is saved as a note and
  //: a notification says so, with Open.
  async function transcribeRecording(rec) {
    const done = async () => {
      const body = await apiJson(`/recordings/${rec.id}/transcript`).catch(() => null);
      if (!body) return toast(voiceLine("failed", "read that transcript"), true, { action: ["Try again", done] });
      const text = (body.lines || body.segments.map((seg) => seg.text).join(" ")).trim(); //: timed lines, so the note keeps when each thing was said (L578)
      if (!text) return toast(`Nothing was heard in “${rec.title || "Recording"}”.`, "info");
      const made = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: `${rec.title || "Recording"}\n\n${text}`, defer_filing: true, from_note_id: rec.entry_id }) });
      const binned = meetingBinPair("note", made.id);
      pushUndo("Saved a transcript as a note", binned.undo, binned.redo);
      await refreshEntries([made.id]).catch(() => {});
    };
    try {
      await startRecordingTranscription(rec, { done });
      toast("Transcribing in the background; you will be told when it is done.", "info");
    } catch (error) {
      toast(error.message || voiceLine("failed", "transcribe that recording"), true);
    }
  }

  // --- background transcription (UI_MODERNISATION V1, INBOX 828) ---------------
  //
  // The run is the server's (`POST /recordings/{id}/transcribe/start`); this
  // page watches it, once per recording, from the moment it starts until it
  // ends, whatever is on screen. Every card of that recording shows its
  // progress and a Stop; the ending is a notification with Open, so it is
  // found after the dialog, the tab or the panel that started it has gone.
  // A reload loses the watch, not the run: the card still reads its state.

  const RECORDING_WATCH_MS = 1500;
  const recordingWatches = new Map();

  async function startRecordingTranscription(rec, hooks = {}) {
    const body = await apiJson(`/recordings/${rec.id}/transcribe/start`, { method: "POST" });
    watchRecordingTranscription(rec, hooks);
    recordingCardsRun(rec.id, body.transcription);
    return body;
  }

  async function stopRecordingTranscription(id) {
    try {
      const body = await apiJson(`/recordings/${id}/transcribe/stop`, { method: "POST" });
      if (!body.stopped) toast(body.detail, "info");
    } catch (error) {
      toast(error.message || voiceLine("failed", "stop that"), true);
    }
  }

  function watchRecordingTranscription(rec, hooks) {
    clearTimeout(recordingWatches.get(rec.id));
    const poll = async () => {
      const now = await apiJson(`/recordings/${rec.id}`, { silent: true }).catch(() => null);
      const run = now?.transcription;
      if (!run || run.state === "running") {
        if (run) {
          hooks.progress?.(run);
          recordingCardsRun(rec.id, run);
        }
        recordingWatches.set(rec.id, setTimeout(poll, RECORDING_WATCH_MS));
        return;
      }
      recordingWatches.delete(rec.id);
      await recordingTranscriptionEnded(now, run, hooks);
    };
    recordingWatches.set(rec.id, setTimeout(poll, RECORDING_WATCH_MS));
  }

  async function recordingTranscriptionEnded(rec, run, hooks) {
    const name = rec.title || "Recording";
    for (const li of document.querySelectorAll(`#recordings-list [data-recording-id="${Number(rec.id)}"]`)) {
      if (li.recording) li.recording.rec.transcribed = rec.transcribed;
    }
    recordingCardsRun(rec.id, run);
    const here = hooks.here?.() || false;
    if (run.task === "voices") {
      if (run.state === "done" && run.speakers) {
        speakersShown(rec);
        const now = hooks.was && (await apiJson(`/recordings/${rec.id}/transcript`).catch(() => null))?.segments.map((seg) => seg.speaker);
        if (now) pushUndo("Labelled the speakers by voice", () => putSpeakers(rec, now, hooks.was), () => putSpeakers(rec, hooks.was, now));
        recordNotification({ kind: "task", title: `Speakers labelled: “${name}”`, detail: nounCount(run.speakers, "speaker"), key: `voices:${rec.id}:${Date.now()}`, action: { open: "recording", id: rec.id } });
        toastAction(`Speakers labelled: “${name}”.`, "Open it", () => openRecordings(rec.id));
      } else if (run.state === "done") toast(`“${name}” sounds like one voice, so nothing was labelled.`, "info");
      else {
        recordNotification({ kind: "error", title: `Couldn't label the speakers in “${name}”`, detail: run.error, key: `voices:${rec.id}:${Date.now()}`, action: { open: "recording", id: rec.id } });
        toastAction(voiceLine("failed", `label the speakers in “${name}”`, run.error), "Open it", () => openRecordings(rec.id));
      }
    } else if (run.state === "done") {
      await hooks.done?.(run);
      if (!here) {
        recordNotification({ kind: "task", title: `Transcript ready: “${name}”`, detail: nounCount(run.words, "word"), key: `transcription:${rec.id}:${Date.now()}`, action: { open: "recording", id: rec.id } });
        toastAction(`Transcript ready: “${name}”.`, "Open it", () => openRecordings(rec.id));
      }
    } else if (run.state === "failed") {
      hooks.ended?.(run);
      recordNotification({ kind: "error", title: `Couldn't transcribe “${name}”`, detail: run.error, key: `transcription:${rec.id}:${Date.now()}`, action: { open: "recording", id: rec.id } });
      if (!here) toastAction(voiceLine("failed", `transcribe “${name}”`, run.error), "Open it", () => openRecordings(rec.id));
    } else {
      hooks.ended?.(run);
      if (!here) toast(`Stopped transcribing “${name}”.`, "info");
    }
    if (!$("library-view-recordings")?.classList.contains("hidden")) renderRecordings();
  }

  //: The recording's row, and its page when that is drawn, told how its run is going: the facts line, and a bar with Stop.
  function recordingCardsRun(id, run) {
    for (const li of document.querySelectorAll(`#recordings-list [data-recording-id="${Number(id)}"]`)) {
      if (!li.recording) continue;
      const { rec, facts, headFacts } = li.recording;
      rec.transcription = run;
      recordingFacts(rec, facts);
      if (headFacts) recordingFacts(rec, headFacts);
      recordingRunLine(li);
    }
  }

  function recordingRunLine(li) {
    const { rec, act, untold } = li.recording;
    if (!act) return;
    const running = rec.transcription?.state === "running";
    untold?.classList.toggle("hidden", running);
    let { run: line } = li.recording;
    if (!running) return (delete li.recording.run, line?.remove());
    if (!line) {
      line = li.recording.run = document.createElement("div");
      line.className = "recording-run";
      const bar = document.createElement("progress");
      bar.className = "recording-run-bar";
      const voices = rec.transcription.task === "voices";
      bar.setAttribute("aria-label", `${voices ? "Labelling the speakers in" : "Transcribing"} ${rec.title || "this recording"}`);
      line.append(bar);
      //: Telling voices apart cannot be stopped half way, so it has no Stop.
      if (!voices) {
        const stop = smallButton("ph:stop Stop", "Stop transcribing; nothing is kept", () => stopRecordingTranscription(rec.id));
        stop.classList.add("quiet");
        line.append(stop);
      }
      act.after(line);
    }
    const bar = line.querySelector("progress");
    if (rec.transcription.progress == null) bar.removeAttribute("value");
    else {
      bar.max = 1;
      bar.value = rec.transcription.progress;
    }
  }

  //: **Trim**: a sheet with the waveform and the two ends; Save writes the
  //: part kept as a new recording, cut on the server.
  function openRecordingTrim(rec) {
    openSheet({
      label: "Trim the recording",
      sub: `${rec.title || "Recording"} · ${meetingClockText(rec.duration_ms)}`,
      name: "recording-trim",
      build: (card, close) => {
        card.classList.add("recording-trim");
        const total = rec.duration_ms;
        const start = recordingTrimField("Start", 0, total, "recording-trim-start");
        const end = recordingTrimField("End", total, total, "recording-trim-end");
        const kept = document.createElement("p");
        kept.className = "status";
        kept.setAttribute("role", "status");
        //: A status line is rewritten whole, its error style with it (L-world-class-947): a fault said once is not still red after a good choice.
        const say = (text, bad = false) => {
          kept.textContent = text;
          kept.classList.toggle("error", bad);
        };
        const sync = () => {
          const [a, b] = [start, end].map(recordingTrimAt);
          if (b > a) say(`Keeps ${meetingClockText(a)} to ${meetingClockText(b)} (${meetingClockText(b - a)}) as a new recording.`);
          else say("The end must come after the start.", true);
          //: Unchanged is within one slider step of each end: a "trim" of less than a step is a near copy, not a trim.
          save.disabled = !(b > a) || (a < RECORDING_TRIM_STEP && total - b < RECORDING_TRIM_STEP);
        };
        const bar = document.createElement("div");
        bar.className = "row right space-dialog-actions";
        const cancel = smallButton("Cancel", "Keep the recording as it is", close);
        const save = smallButton("ph:scissors Save the trim", "Save the part kept as a new recording", async () => {
          save.disabled = true;
          say("");
          setLabel(kept, "ph:spin Trimming…");
          try {
            const made = await trimRecording(rec, recordingTrimAt(start), recordingTrimAt(end));
            close();
            await renderRecordings();
            toastAction(`Saved “${made.title}”. The original is kept.`, "Show it", () => openRecordings(made.id));
          } catch (error) {
            say(error.message || "Couldn't trim that recording.", true);
            save.disabled = false;
          }
        }, false);
        save.id = "recording-trim-save";
        for (const field of [start, end]) field.input.addEventListener("input", sync);
        bar.append(cancel, save);
        card.append(start.row, end.row, kept, bar);
        sync();
      },
    });
  }

  //: **The last stop is the true end** (L-world-class-947): the slider steps in tenths of a second, so its max is the
  //: length rounded up to a step and a value read past the length is the length (a 4950 ms take kept 4900 before).
  const RECORDING_TRIM_STEP = 100;
  const recordingTrimAt = (field) => Math.min(Number(field.input.value), field.total);
  function recordingTrimField(label, value, total, id) {
    const input = document.createElement("input");
    input.type = "range";
    input.min = "0";
    input.max = String(Math.ceil(total / RECORDING_TRIM_STEP) * RECORDING_TRIM_STEP);
    input.step = String(RECORDING_TRIM_STEP);
    input.value = String(value >= total ? input.max : value);
    const out = document.createElement("output");
    out.className = "recording-trim-at";
    out.htmlFor = id;
    const field = { input, total };
    const show = () => {
      out.textContent = meetingClockText(recordingTrimAt(field));
    };
    input.addEventListener("input", show);
    show();
    field.row = meetingFormRow(label, input, id);
    field.row.appendChild(out);
    return field;
  }

  //: The cut is made on the server (L632): the page sends the two ends and
  //: never decodes the take, so a two-hour recording costs it no memory.
  async function trimRecording(rec, startMs, endMs) {
    const done = await apiJson(`/recordings/${rec.id}/trim`, { method: "POST", body: JSON.stringify({ start_ms: startMs, end_ms: endMs }) });
    const binned = { undo: () => apiJson(`/recordings/${done.id}`, { method: "DELETE" }).then(renderRecordings), redo: () => apiJson(`/recordings/${done.id}/restore`, { method: "POST" }).then(renderRecordings) };
    pushUndo("Trimmed a recording", binned.undo, binned.redo);
    return done;
  }

  //: The decoded audio from `from` to `to` seconds, mixed to one channel, as
  //: 16-bit PCM wav: a header of 44 bytes and the samples.
  function recordingWav(decoded, from, to) {
    const rate = decoded.sampleRate;
    const first = Math.max(0, Math.floor(from * rate));
    const last = Math.min(decoded.length, Math.ceil(to * rate));
    const count = Math.max(0, last - first);
    const channels = [...Array(decoded.numberOfChannels).keys()].map((c) => decoded.getChannelData(c));
    const view = new DataView(new ArrayBuffer(44 + count * 2));
    const text = (at, word) => [...word].forEach((ch, i) => view.setUint8(at + i, ch.charCodeAt(0)));
    text(0, "RIFF");
    view.setUint32(4, 36 + count * 2, true);
    text(8, "WAVE");
    text(12, "fmt ");
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);
    view.setUint16(22, 1, true);
    view.setUint32(24, rate, true);
    view.setUint32(28, rate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    text(36, "data");
    view.setUint32(40, count * 2, true);
    for (let i = 0; i < count; i++) {
      let sum = 0;
      for (const data of channels) sum += data[first + i];
      const sample = Math.max(-1, Math.min(1, sum / channels.length));
      view.setInt16(44 + i * 2, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true);
    }
    return new Blob([view], { type: "audio/wav" });
  }
  Object.assign(kit, { askTranscribe, recordingMenu, recordingRunLine, recordingTranscript, recordingWatches, recordingWav, startRecordingTranscription, stopRecordingTranscription, watchRecordingTranscription });
})();
