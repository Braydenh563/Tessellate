// meetings-recordings.js: the Recordings list: rows, waveform, marks and import, out of meetings.js (L-world-class-914 size cap).
// Classic script, wrapped; loads right after meetings.js, sharing the `window.MeetingsKit` kit.

(() => {
  const kit = window.MeetingsKit;
  const { meetingClockText, meetingContainerName, noteRecoveredRecordings, openVoiceNote, syncCaptionsDoors } = kit;

  // --- the recordings library (WORLD_CLASS_PLAN 28.5 row 6) --------------------
  //
  // After Apple Voice Memos: every kept recording a row with play, a speed from
  // 0.5 to 2x, the waveform the recorder drew (its peaks kept with the object),
  // the markers pressed while recording, trim and delete. A trim decodes the
  // audio in the page, keeps the chosen part as wav (the one container a page
  // can write without an encoder: decision 3) and saves it as a new recording
  // pointing at its original, which stays until the bin is emptied.

  const RECORDING_SPEEDS = [0.5, 0.75, 1, 1.25, 1.5, 2];

  //: The Library's Recordings sub-tab, or a row on it (`id`): from the palette,
  //: the Audio section and "Recording recovered".
  async function openRecordings(id = null) {
    await switchTab("library");
    const tab = document.querySelector('#library-subtabs [data-target="library-view-recordings"]');
    //: The sub-tab's press draws the list; pressed again it would not.
    if (tab && tab.getAttribute("aria-selected") !== "true") tab.click();
    else await renderRecordings();
    if (!id) return;
    const selector = `#recordings-list [data-recording-id="${Number(id)}"]`;
    for (let i = 0; i < 30 && !document.querySelector(selector); i++) await new Promise((r) => setTimeout(r, 100));
    const row = document.querySelector(selector);
    if (!row) return;
    row.scrollIntoView({ block: "center" });
    row.classList.add("flash");
    kit.recordingOpen(row);
  }

  let recordingsAsk = 0;
  let recordingsTotal = 0;

  async function renderRecordings() {
    const list = $("recordings-list");
    if (!list) return;
    syncCaptionsDoors();
    let body = null;
    const q = ($("recordings-search")?.value || "").trim();
    try {
      //: The server reads names and transcripts (`match` is the line that had
      //: the words); asked again for each answer, so a late reply to an older
      //: query cannot overwrite the list for the newer one.
      const ask = ++recordingsAsk;
      const sort = prefs.get("recordings-sort", "newest");
      if ($("recordings-sort")) $("recordings-sort").value = sort;
      body = await apiJson(`/recordings?limit=500&sort=${sort}${q ? `&q=${encodeURIComponent(q)}` : ""}`);
      if (ask !== recordingsAsk) return;
    } catch {
      clearSkeletons(list);
      const failed = list.appendChild(document.createElement("li"));
      list.replaceChildren(failed);
      failed.className = "empty-state recordings-empty";
      surfaceFailed(failed, "your recordings", renderRecordings);
      kit.recordingsDrawn([]);
      return;
    }
    noteRecoveredRecordings(body.recovered);
    const rows = body.recordings;
    //: Speaker labels are an optional package: the notice shows where transcripts are, until it is installed or hidden.
    if (rows.some((row) => row.transcribed)) extraNoticeMount($("xn-speakers"), "speakers");
    if (!q) recordingsTotal = rows.length;
    nounCount.dock?.("library-recordings", rows.length, "recording", undefined, Math.max(recordingsTotal, rows.length));
    //: With none, the empty state's Open recorder is the one button (as on Documents and Images).
    if (!q) $("recordings-record")?.classList.toggle("hidden", !rows.length);
    const was = document.activeElement;
    const refocus = recordingsFocus && (was === document.body || list.contains(was) || was?.closest(".toast")); // a toast's Undo goes with its toast
    clearSkeletons(list);
    const before = new Map([...list.querySelectorAll(".recording-row")].map((row) => [row.dataset.recordingId, row]));
    list.replaceChildren(...rows.map((rec) => recordingRowAgain(rec, before)));
    //: What left the list has no button to stop it by.
    for (const [id, row] of before) if (!rows.some((rec) => String(rec.id) === id)) row.recording.audio.pause();
    list.closest(".beside").classList.toggle("is-bare", !recordingsTotal);
    kit.recordingsDrawn([...list.querySelectorAll(".recording-row")]);
    resizeNextFrame(recordingsPaintJob);
    if (!rows.length) list.appendChild(recordingsEmpty(q));
    if (refocus) {
      const drawn = [...list.querySelectorAll(".recording-row")];
      const row = drawn.find((each) => each.dataset.recordingId === recordingsFocus.id) || drawn[Math.min(recordingsFocus.index, drawn.length - 1)];
      focusBackTo(row?.querySelector(".kebab-opener"), "#recordings-search");
    }
  }
  //: **A redrawn list keeps its place** (L-world-class-935, WCAG 2.4.3): the row focus was last in, so a redraw (a
  //: delete, its Undo from the toast, a rename) hands focus to that row, or the one now in its place, never the page
  //: body. Forgotten once focus settles anywhere else but a toast.
  let recordingsFocus = null;
  document.addEventListener("focusin", (event) => {
    const row = event.target.closest?.("#recordings-list .recording-row");
    if (row) recordingsFocus = { id: row.dataset.recordingId, index: [...row.parentNode.children].indexOf(row) };
    else if (!event.target.closest?.(".toast")) recordingsFocus = null;
  });

  //: **Import audio** (L2): a file already on this computer becomes a recording the
  //: same way a take does (create, one slice, finish), so it plays, transcribes and
  //: trims like any other. The browser decodes it for its length; a type the
  //: server will not keep says so in a toast.
  async function importAudioFiles(files) {
    let made = 0;
    const ids = [];
    for (const file of files) {
      try {
        let duration = 0;
        try {
          const ctx = new (window.OfflineAudioContext || window.webkitOfflineAudioContext)(1, 1, 44100);
          duration = Math.round((await ctx.decodeAudioData(await file.arrayBuffer())).duration * 1000);
        } catch {
          duration = 0;
        }
        const row = await apiJson("/recordings", {
          method: "POST",
          body: JSON.stringify({ title: file.name.replace(/\.[^.]+$/, "").slice(0, 200), mime: file.type }),
        });
        const form = new FormData();
        form.append("file", file, file.name);
        form.append("duration_ms", String(duration));
        await api.upload(`/recordings/${row.id}/chunk`, form);
        await apiJson(`/recordings/${row.id}/finish`, { method: "POST", body: JSON.stringify({ duration_ms: duration }) });
        made++;
        ids.push(row.id);
      } catch (error) {
        toast(error.message || voiceLine("failed", `keep ${file.name}`), true);
      }
    }
    if (made) {
      toast(`Imported ${nounCount(made, "recording")}.`);
      //: One Undo bins the whole import, one Redo brings it back.
      const each = (path, method) => () => Promise.all(ids.map((id) => apiJson(`/recordings/${id}${path}`, { method }))).then(renderRecordings);
      pushUndo(`Imported ${nounCount(made, "recording")}`, each("", "DELETE"), each("/restore", "POST"));
    }
    renderRecordings();
  }
  onDomReady(() => {
    const input = $("recordings-import-file");
    const door = $("recordings-import");
    door?.addEventListener("click", () => input?.click());
    input?.addEventListener("change", () => {
      const picked = [...input.files];
      input.value = "";
      if (picked.length) importAudioFiles(picked);
    });
  });

  //: **The empty state recipe** (DESIGN.md: icon, title, one sentence, one
  //: action), not a grey line: the owner, 2026-10-11, of the bare sentence that
  //: was here, "can you add like an icon or smth to this page so it doesnt look
  //: so empty??". With a search (`q`), the shared "nothing matched" block.
  function recordingsEmpty(q) {
    const li = document.createElement("li");
    li.className = "empty-state recordings-empty";
    if (q) return nounCount.noMatch(li, `No recordings match “${q}”`, "recordings-search");
    const icon = document.createElement("span");
    icon.className = "empty-icon";
    icon.setAttribute("aria-hidden", "true");
    const glyph = document.createElement("i");
    glyph.className = "ph ph-microphone ph-lead";
    icon.appendChild(glyph);
    const title = document.createElement("p");
    title.className = "empty-title";
    title.textContent = "Nothing recorded yet";
    const line = document.createElement("p");
    line.textContent = "Record a voice note, or import audio you already have.";
    li.append(icon, title, line);
    //: Two actions (L2): Open recorder, as the header's button says, labelled by outcome; Import audio keeps a file already on this computer.
    const actions = document.createElement("div");
    actions.className = "row empty-actions";
    const record = document.createElement("button");
    record.type = "button";
    record.className = "ghost small";
    const mic = document.createElement("i");
    mic.className = "ph ph-microphone ph-lead";
    mic.setAttribute("aria-hidden", "true");
    record.append(mic, " Open recorder");
    record.addEventListener("click", () => openVoiceNote());
    const pick = document.createElement("button");
    pick.type = "button";
    pick.className = "ghost small";
    const up = document.createElement("i");
    up.className = "ph ph-upload-simple ph-lead";
    up.setAttribute("aria-hidden", "true");
    pick.append(up, " Import audio");
    pick.addEventListener("click", () => $("recordings-import-file")?.click());
    actions.append(record, pick);
    const more = document.createElement("p");
    more.className = "muted text-sm";
    more.textContent = "A meeting's recording and its transcript land here too.";
    li.append(actions, more);
    return li;
  }

  //: Written `into` the row, and the page's head: the facts, then the note that holds it as a way there. A private note is said, never named.
  function recordingFacts(rec, into) {
    const when = parseServerTime(rec.created_at) || new Date(rec.created_at);
    const facts = [when.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }), meetingClockText(rec.duration_ms), recordingTranscriptState(rec)].filter(Boolean);
    if (rec.derived === "enhanced") facts.push("enhanced");
    else if (rec.derived === "overview" || rec.derived === "brief") facts.push(rec.derived);
    else if (rec.source_id) facts.push("trimmed");
    if (rec.recovered) facts.push("recovered");
    if (rec.note?.private) facts.push("in a private note");
    if (filedLine.words(rec)) facts.push(filedLine.words(rec));
    into.textContent = facts.join(" · ");
    if (!rec.note?.id || rec.note.private) return;
    const open = document.createElement("button");
    open.type = "button";
    open.className = "linklike recording-note";
    open.textContent = noteNamePlain(rec.note.title) || "Untitled note";
    open.title = "Open the note this recording is in";
    open.addEventListener("click", () => flashEntry(rec.note.id));
    into.append(" · in ", open);
  }

  //: The transcript's state in words, on the card's one line of facts.
  function recordingTranscriptState(rec) {
    const run = rec.transcription;
    if (run?.state === "running" && run.task === "voices") return "labelling speakers";
    if (run?.state === "running") return run.progress == null ? "transcribing" : `transcribing ${Math.round(run.progress * 100)}%`;
    if (rec.transcribed) return "transcribed";
    if (run?.state === "failed") return "transcription failed";
    return "";
  }

  //: Play and pause, wherever it is drawn: the row's and the page's are the same press on the same sound.
  function recordingPlayButton(audio, label) {
    const play = smallButton(audio.paused ? "ph:play" : "ph:pause", `Play ${label}`, async () => {
      if (!audio.paused) return audio.pause();
      await recordingReady(audio);
      recordingReady.play(audio);
    });
    play.className = "recording-play";
    audio.addEventListener("play", () => setLabel(play, "ph:pause"));
    audio.addEventListener("pause", () => setLabel(play, "ph:play"));
    return play;
  }

  //: One recording is heard at a time.
  document.addEventListener("play", (event) => {
    if (!event.target.closest?.(".recording-row")) return;
    for (const { recording } of document.querySelectorAll("#recordings-list .recording-row")) if (recording.audio !== event.target) recording.audio.pause();
  }, true);

  //: **One recording, one short row**: play, its name over its facts, the ⋯. What is heard and read of it (the waveform,
  //: the marks, the words) is its page (`kit.recordingPage`, meetings-recordings-page.js): beside the list in a wide window,
  //: opened under the row in a narrow one.
  function recordingRow(rec, was) {
    const li = document.createElement("li");
    li.className = "recording-row";
    li.dataset.recordingId = String(rec.id);
    const audio = was?.audio || document.createElement("audio"); // a list drawn again does not cut off what is playing
    if (!was) {
      audio.preload = "none";
      audio.src = `/media/recordings/${rec.id}`;
    }
    const label = rec.title || "this recording";
    const play = recordingPlayButton(audio, label);
    const name = document.createElement("button");
    name.type = "button";
    name.className = "recording-title";
    name.textContent = rec.title || "Recording";
    name.title = `${rec.title || "Recording"} (${meetingContainerName(rec.mime)})`;
    name.addEventListener("click", (event) => kit.recordingOpen(li, { byKey: !event.detail, toggle: true }));
    const facts = document.createElement("span");
    facts.className = "muted recording-facts";
    recordingFacts(rec, facts);
    const more = kebabMenu(kit.recordingMenu(rec), `More actions for ${label}`);
    more.classList.add("recording-more");
    li.recording = { rec, audio, facts, from: JSON.stringify(rec) };
    li.append(play, name, facts, more);
    //: A search that found its words in the talk shows the line and when it was
    //: said; pressing it plays from there.
    if (rec.match) {
      const found = document.createElement("button");
      found.type = "button";
      found.className = "ghost small recording-match";
      found.title = "Play from this line";
      const at = document.createElement("span");
      at.className = "muted";
      at.textContent = meetingClockText(rec.match.start);
      found.append(at, ` ${rec.match.text}`);
      found.addEventListener("click", () => playRecordingFrom(li, rec.match.start));
      li.append(found);
    }
    li.append(audio);
    audio.addEventListener("play", () => li.isConnected && kit.recordingOpen(li));
    if (rec.transcription?.state === "running" && !kit.recordingWatches.has(rec.id)) kit.watchRecordingTranscription(rec, {});
    recordingMarkKey(li, li);
    return li;
  }

  //: The row drawn before for this recording, when nothing the server says of it changed; else a new one, with its sound.
  function recordingRowAgain(rec, before) {
    const was = before.get(String(rec.id));
    if (was && was.recording.from === JSON.stringify(rec)) return was;
    const li = recordingRow(rec, was?.recording);
    li.classList.toggle("is-open", Boolean(was?.classList.contains("is-open")));
    return li;
  }

  //: M on the row or its page marks the playhead, as M marks the moment while
  //: recording; stopped here because M also opens the app's chords.
  function recordingMarkKey(node, li) {
    node.addEventListener("keydown", (event) => {
      if (event.key.toLowerCase() !== "m" || event.ctrlKey || event.metaKey || event.altKey) return;
      if (event.target.closest("input, textarea, select, [contenteditable]")) return;
      event.preventDefault();
      event.stopPropagation();
      addRecordingMark(li);
    });
  }

  //: **Seekable before the first seek.** A MediaRecorder file carries no
  //: length and no index, so Chromium reads its duration as Infinity and seeks
  //: only inside what it has buffered (measured: a press at the middle of a
  //: 4.7 s take landed at 1.1 s). Asking for a time past the end makes it read
  //: the file through once and learn the length; then every seek lands
  //: (measured: 4.0 s asked, 4.0 s reached). Done on the first play or seek,
  //: so a shelf of recordings costs no request until one is used.
  function recordingReady(audio) {
    if (audio.recordingReady) return audio.recordingReady;
    audio.preload = "metadata";
    audio.recordingReady = new Promise((resolve) => {
      let settled = false;
      const done = () => {
        if (settled) return;
        settled = true;
        audio.currentTime = 0;
        resolve();
      };
      audio.addEventListener("loadedmetadata", () => {
        if (Number.isFinite(audio.duration)) return done();
        audio.addEventListener("durationchange", () => Number.isFinite(audio.duration) && done());
        audio.currentTime = 1e101;
      }, { once: true });
      audio.addEventListener("error", done, { once: true });
      audio.load();
    });
    return audio.recordingReady;
  }
  //: A file that cannot be decoded, or is gone, refuses to play: said, and loaded afresh on the next press. A pause that
  //: lands while it loads refuses too (`AbortError`), and that is the person's own.
  recordingReady.play = async (audio) => {
    try {
      await audio.play();
    } catch (error) {
      if (error.name === "AbortError") return;
      audio.recordingReady = null;
      toast("That recording can't be played. Its file may be damaged or missing.", "info");
    }
  };

  function recordingSpeed(audio) {
    const select = document.createElement("select");
    select.className = "recording-speed";
    select.setAttribute("aria-label", "Playback speed");
    select.title = "Playback speed";
    for (const speed of RECORDING_SPEEDS) {
      const option = new Option(`${speed}x`, String(speed), speed === 1, speed === audio.playbackRate);
      select.appendChild(option);
    }
    select.addEventListener("change", () => {
      audio.playbackRate = Number(select.value);
      audio.defaultPlaybackRate = audio.playbackRate;
    });
    return select;
  }

  //: The saved peaks as bars, the played part in the accent, the playhead as
  //: a line in the ink, a tick per mark; a press or a drag seeks, the arrows
  //: step a tenth of the clip, one to five seconds. A canvas, as the recorder's own line is.
  function recordingWave(rec, audio, time) {
    const canvas = document.createElement("canvas");
    canvas.className = "recording-wave";
    canvas.setAttribute("role", "slider");
    canvas.setAttribute("aria-label", "Position");
    canvas.setAttribute("aria-valuemin", "0");
    canvas.tabIndex = 0;
    const total = () => (Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : rec.duration_ms / 1000);
    const draw = (box) => {
      if (box?.width) canvas.recordingBox = box;
      const length = total();
      const now = Math.min(audio.currentTime, length || 0);
      recordingPaint(canvas, rec, now / (length || 1));
      const text = `${meetingClockText(now * 1000)} / ${meetingClockText(length * 1000)}`;
      time.textContent = text;
      canvas.setAttribute("aria-valuemax", String(Math.round(length)));
      canvas.setAttribute("aria-valuenow", String(Math.round(now)));
      canvas.setAttribute("aria-valuetext", text);
    };
    const seek = async (fraction) => {
      await recordingReady(audio);
      audio.currentTime = Math.max(0, Math.min(1, fraction)) * total();
      draw();
    };
    const at = (event) => {
      const box = canvas.getBoundingClientRect();
      //: The same inset as the bars (`recordingPaint`), so a press lands where it is drawn.
      const inset = parseFloat(getComputedStyle(canvas).borderTopLeftRadius) || 0;
      return (event.clientX - box.left - inset) / (box.width - 2 * inset || 1);
    };
    //: Press and drag: the pointer is captured so a drag past the end still
    //: seeks, and the playhead follows the finger before the audio has caught up.
    canvas.addEventListener("pointerdown", (event) => {
      if (event.button !== 0) return;
      canvas.setPointerCapture?.(event.pointerId);
      canvas.dataset.dragging = "true";
      seek(at(event));
    });
    canvas.addEventListener("pointermove", (event) => {
      if (canvas.dataset.dragging !== "true") return;
      const fraction = Math.max(0, Math.min(1, at(event)));
      recordingPaint(canvas, rec, fraction);
      time.textContent = `${meetingClockText(fraction * total() * 1000)} / ${meetingClockText(total() * 1000)}`;
    });
    const drop = (event) => {
      if (canvas.dataset.dragging !== "true") return;
      delete canvas.dataset.dragging;
      seek(at(event));
    };
    canvas.addEventListener("pointerup", drop);
    canvas.addEventListener("pointercancel", () => delete canvas.dataset.dragging);
    canvas.addEventListener("keydown", (event) => {
      //: The step is a tenth of a short clip (1 s on 10 s), never over five seconds (L-ui-modernisation-342).
      const jump = Math.max(1, Math.min(5, Math.round((total() || 10) / 10)));
      const keys = { ArrowRight: jump, ArrowLeft: -jump, Home: -Infinity, End: Infinity };
      if (!(event.key in keys)) return;
      event.preventDefault();
      const step = keys[event.key];
      seek(Number.isFinite(step) ? (audio.currentTime + step) / (total() || 1) : step > 0 ? 1 : 0);
    });
    audio.addEventListener("timeupdate", () => draw());
    audio.addEventListener("durationchange", () => draw());
    //: A recovered take was never measured (its peaks are []): read them from the audio once.
    if (!rec.peaks.length && audio.src) recordingMeasurePeaks(audio.src).then((peaks) => peaks.length && ((rec.peaks = peaks), draw()));
    canvas.recordingSeek = seek;
    canvas.recordingDraw = draw;
    return canvas;
  }

  //: **One layout for the whole list** (L-world-class-946): each wave measured and painted in its own frame read the
  //: layout the wave before had just written, once per row (139 to 162 ms forced for five). Now every wave is read in
  //: one pass and then painted (prefs.js resize phase), after a redraw, a window resize or a theme change; a wave
  //: repainted by its own audio keeps that box.
  const recordingsPaintJob = {
    read: () => [...document.querySelectorAll("#library-view-recordings .recording-wave")].map((canvas) => [canvas, recordingMeasure(canvas)]),
    write: (waves) => waves.forEach(([canvas, box]) => canvas.recordingDraw(box)),
  };
  onViewportResize(recordingsPaintJob);
  document.addEventListener("appearance-changed", () => resizeNextFrame(recordingsPaintJob));

  //: A wave's size, corner and colours: what `recordingPaint` needs, read before any wave is written.
  function recordingMeasure(canvas) {
    const { width, height } = canvas.getBoundingClientRect();
    const style = getComputedStyle(document.documentElement);
    const colour = (name, fallback) => style.getPropertyValue(name).trim() || fallback;
    const inset = parseFloat(getComputedStyle(canvas).borderTopLeftRadius) || 0;
    return { width, height, inset, accent: colour("--accent", "#4664f0"), rest: colour("--muted", "#888"), ink: colour("--text", "#222") };
  }

  //: 100 loudness bars (0 to 100) of the audio at `src`, the shape the recorder keeps; [] when it will not decode.
  async function recordingMeasurePeaks(src) {
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const data = (await ctx.decodeAudioData(await (await api(new URL(src, location.href).pathname)).arrayBuffer())).getChannelData(0);
      ctx.close?.();
      const size = Math.floor(data.length / 100) || 1;
      const bars = Array.from({ length: 100 }, (_, i) => data.subarray(i * size, (i + 1) * size).reduce((top, v) => Math.max(top, Math.abs(v)), 0));
      const loud = Math.max(...bars) || 1;
      return bars.map((v) => Math.round((v / loud) * 100));
    } catch {
      return [];
    }
  }

  function recordingPaint(canvas, rec, played) {
    const box = canvas.recordingBox || recordingMeasure(canvas); // read alone: only this wave is written in its task
    if (!box.width) return;
    const { accent, rest, ink } = box;
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(box.width * ratio);
    canvas.height = Math.round(box.height * ratio);
    const paint = canvas.getContext("2d");
    const peaks = rec.peaks.length ? rec.peaks : [8];
    //: Bars stay off the rounded ends: inset by the track's own corner.
    const inset = box.inset * ratio;
    const bar = (canvas.width - 2 * inset) / peaks.length;
    const mid = canvas.height / 2;
    //: Bars no thinner than 2 device pixels with a gap, so a long recording
    //: reads as a shape rather than a grey slab.
    const width = Math.max(ratio, bar * 0.6);
    peaks.forEach((peak, i) => {
      const h = Math.max(2 * ratio, (peak / 100) * (canvas.height - 8 * ratio));
      paint.globalAlpha = i / peaks.length < played ? 1 : 0.55;
      paint.fillStyle = i / peaks.length < played ? accent : rest;
      paint.fillRect(inset + i * bar, mid - h / 2, width, h);
    });
    paint.globalAlpha = 1;
    //: A mark is a short tick from the top with a dot, so it never reads as
    //: the playhead, which runs the full height.
    paint.fillStyle = accent;
    for (const mark of rec.marks || []) {
      const x = inset + (mark.at / (rec.duration_ms || 1)) * (canvas.width - 2 * inset);
      paint.fillRect(x - ratio / 2, 0, ratio, canvas.height * 0.35);
      paint.beginPath();
      paint.arc(x, 3 * ratio, 3 * ratio, 0, Math.PI * 2);
      paint.fill();
    }
    const x = Math.max(ratio, Math.min(canvas.width - ratio, inset + played * (canvas.width - 2 * inset)));
    paint.fillStyle = ink;
    paint.fillRect(x - ratio, 0, 2 * ratio, canvas.height);
  }

  //: The marks of its page: each its time and its comment, pressing it
  //: plays from there and lights the transcript line said at that moment.
  function recordingMarksFill(li) {
    const { rec, marks } = li.recording;
    marks.replaceChildren(...(rec.marks || []).map((mark, i) => {
      const item = document.createElement("li");
      item.className = "recording-mark";
      const go = document.createElement("button");
      go.type = "button";
      go.className = "recording-mark-go";
      go.title = `Play from ${meetingClockText(mark.at)}`;
      const at = document.createElement("span");
      at.className = "recording-mark-at";
      at.textContent = meetingClockText(mark.at);
      const note = document.createElement("span");
      note.className = mark.note ? "recording-mark-note" : "recording-mark-note muted";
      note.textContent = mark.note || `Mark ${i + 1}`;
      go.append(at, note);
      go.addEventListener("click", () => playRecordingFrom(li, mark.at));
      item.append(go, rowActions([
        { label: mark.note ? "Edit" : "Comment", title: mark.note ? "Change this mark's comment" : "Add a comment to this mark", run: () => editRecordingMark(li, mark) },
        { label: "Remove", title: "Remove this mark", danger: true, run: () => removeRecordingMark(li, mark) },
      ], `Actions for the mark at ${meetingClockText(mark.at)}`));
      return item;
    }));
  }

  async function playRecordingFrom(li, ms) {
    const { audio } = li.recording;
    await recordingReady(audio);
    audio.currentTime = ms / 1000;
    recordingReady.play(audio);
    recordingShowLine(li, ms);
  }

  //: A mark links into the transcript: the line being said at that moment is lit.
  async function recordingShowLine(li, ms) {
    kit.recordingOpen(li);
    const list = li.recording.words;
    if (!list) return;
    await list.recordingRead;
    const lines = [...list.querySelectorAll(".recording-line")];
    const line = lines.findLast((button) => Number(button.dataset.start) <= ms) || lines[0];
    if (!line) return;
    lines.forEach((button) => button.classList.toggle("is-now", button === line));
    line.scrollIntoView({ block: "nearest" });
  }

  //: The marks saved as the server keeps them: a number, or `{at, note}`.
  async function saveRecordingMarks(li, marks) {
    const { rec } = li.recording;
    const body = await apiJson(`/recordings/${rec.id}`, {
      method: "PATCH",
      body: JSON.stringify({ markers: marks.map((m) => (m.note ? { at: m.at, note: m.note } : m.at)) }),
    });
    Object.assign(rec, { markers: body.markers, marks: body.marks });
    kit.recordingPage(li); // M works on a row whose page was never opened
    recordingMarksFill(li);
    li.recording.wave.recordingDraw();
  }

  //: M or the pin: a mark at the playhead, with a comment if one is typed.
  async function addRecordingMark(li) {
    const { rec, audio } = li.recording;
    const at = Math.round(audio.currentTime * 1000);
    const note = await promptDialog(`Comment on the mark at ${meetingClockText(at)} (optional)`, "", { confirmLabel: "Add the mark" });
    if (note === null || note === undefined) return;
    const before = (rec.marks || []).map((m) => ({ ...m }));
    const after = [...before.filter((m) => m.at !== at), { at, note: note.trim() }];
    try {
      await saveRecordingMarks(li, after);
      kit.recordingOpen(li);
    } catch (error) {
      return toast(error.message || voiceLine("failed", "add that mark"), true);
    }
    pushUndo("Added a mark", () => saveRecordingMarks(li, before), () => saveRecordingMarks(li, after));
  }

  async function editRecordingMark(li, mark) {
    const { rec } = li.recording;
    const note = await promptDialog(`Comment on the mark at ${meetingClockText(mark.at)}`, mark.note, { confirmLabel: "Save" });
    if (note === null || note === undefined || note.trim() === mark.note) return;
    const before = rec.marks.map((m) => ({ ...m }));
    const after = before.map((m) => (m.at === mark.at ? { ...m, note: note.trim() } : m));
    await saveRecordingMarks(li, after).catch((error) => toast(error.message, true));
    pushUndo("Changed a mark", () => saveRecordingMarks(li, before), () => saveRecordingMarks(li, after));
  }

  async function removeRecordingMark(li, mark) {
    const { rec } = li.recording;
    const before = rec.marks.map((m) => ({ ...m }));
    const after = before.filter((m) => m.at !== mark.at);
    try {
      await saveRecordingMarks(li, after);
    } catch (error) {
      return toast(error.message || voiceLine("failed", "remove that mark"), true);
    }
    pushUndo("Removed a mark", () => saveRecordingMarks(li, before), () => saveRecordingMarks(li, after));
    toastAction(`Removed the mark at ${meetingClockText(mark.at)}.`, "Undo", () => saveRecordingMarks(li, before));
  }
  SURFACES.wire("recordings-sort", "change", (event) => {
    prefs.set("recordings-sort", event.target.value);
    renderRecordings();
  });

  Object.assign(kit, { addRecordingMark, openRecordings, recordingFacts, recordingMarkKey, recordingMarksFill, recordingPlayButton, recordingReady, recordingSpeed, recordingWave, recordingsPaintJob, renderRecordings });
  renderRecordings.importAudio = importAudioFiles; //: For the Library's drop (library-add-files.js); no name of its own in the shared scope.
  Object.assign(window, { openRecordings, renderRecordings });
})();
