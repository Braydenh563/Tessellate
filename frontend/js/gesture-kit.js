// Gesture-only chat panels, moved out of the boot scripts on 2026-10-26 for the
// gzip budget (tests/test_static_compression.py): the active-model badge's
// spec panel (from ai-tools.js), editing an answer in place (from
// sheets-selects.js), a note's "Explain this note" menu row (from menus.js),
// the extract preview's Save (from chat-attach.js), the chat's Copy message
// (`chatTurnTranscript`, awaited by its button), dictation (from media.js,
// 2026-11-11), the phone ⋯ sheet (from sheets-selects.js, 2026-11-22) and the
// notifications' Clear all (from status.js, 2026-12-06).
// Each is reached only by a click, and no caller reads a return value, so
// `LAZY_ENTRY_POINTS`-style stand-ins (`gestureKit`, lazy-entries.js) fetch
// this file on first use and then call the real function.

//: **Copy copies the whole turn, not the last paragraph of it** (the owner:
//: "everything in the whole chat and assistant messages, including thinking
//: processes (if toggled), tool calls"). The bubble is walked in document
//: order: a thinking step only while open, a plan step as its text, a tool
//: chip as one "Tool:" line, every body as its text; `text` is the raw
//: Markdown of the final answer, so headings and links survive.
(() => {
  function chatTurnTranscript(bubble, text) {
    const parts = [];
    const seen = new Set();
    const nodes = bubble
      ? [...bubble.querySelectorAll(".agent-step, .tool-chip, .msg-body")]
      : [];
    const bodies = nodes.filter((n) => n.classList.contains("msg-body"));
    for (const node of nodes) {
      if ([...seen].some((s) => s.contains(node))) continue;
      seen.add(node);
      if (node.classList.contains("thinking-fold")) {
        if (!node.open) continue;
        const body = node.querySelector(".thinking")?.innerText.trim();
        if (body) parts.push(`Thinking:\n${body}`);
      } else if (node.classList.contains("step-plan")) {
        const body = node.innerText.replace(/^\s*Plan\s*/i, "").trim();
        if (body) parts.push(`Plan:\n${body}`);
      } else if (node.classList.contains("tool-chip")) {
        const label = node.querySelector("summary")?.innerText.trim() || node.innerText.trim();
        const args = node.querySelector(".tool-chip-args")?.textContent.trim();
        const result = node.querySelector(".tool-chip-result")?.textContent.trim();
        let line = `Tool: ${label}`;
        if (args) line += `\n${args}`;
        if (result) line += `\nResult: ${result}`;
        parts.push(line);
      } else if (node.classList.contains("msg-body")) {
        const last = node === bodies.at(-1);
        const body = last && text ? text : bodyTextWithCitations(node);
        if (body) parts.push(body);
      } else {
        const body = bodyTextWithCitations(node);
        if (body) parts.push(body);
      }
    }
    return parts.length ? parts.join("\n\n") : text || "";
  }

  //: The panel with no model: what answers instead, the model this chat would use, and the one action (L-chat-778).
  function showChatModelPanelOff(panel, name) {
    const note = document.createElement("p");
    note.className = "muted";
    note.textContent = `Answers come from your notes (the composer). ${name} is the model this chat would use.`;
    panel.appendChild(note);
    panel.appendChild(smallButton("ph:plugs Connect a model", "Open Settings, Models", () => {
      panel.classList.add("hidden");
      openSettingsModal("models");
    }));
    panel.classList.remove("hidden");
    placeChatModelPanel();
  }

  function wireChatModelPanelDismiss(panel) {
    //: Escape and a press outside shut it, and focus goes back to the badge
    //: (audit 1030 A27). One pair of listeners at a time, dropped on the first
    //: event that finds the panel closed, so reopening never stacks them.
    if (panel._dismiss) off(panel._dismiss);
    const dismiss = (event) => {
      if (panel.classList.contains("hidden")) return off(dismiss);
      const key = event.type === "keydown";
      if (key ? event.key !== "Escape" : panel.contains(event.target) || event.target.closest?.("#chat-active-model")) return;
      panel.classList.add("hidden");
      off(dismiss);
      if (key) $("chat-active-model")?.focus();
    };
    function off(fn) {
      document.removeEventListener("keydown", fn);
      document.removeEventListener("mousedown", fn);
      if (panel._dismiss === fn) panel._dismiss = null;
    }
    panel._dismiss = dismiss;
    document.addEventListener("keydown", dismiss);
    document.addEventListener("mousedown", dismiss);
  }

  async function openChatModelPanel() {
    const name = modelStatus && modelStatus.chat_model;
    const panel = $("chat-model-panel");
    if (!panel || !name) return;
    panel.replaceChildren();
    //: **Off is its own state** (L-chat-778): no model answers, so the panel says that and names the
    //: one this chat would use, never the window and tool numbers of a model that is not running.
    const noModel = aiIsOff();
    const head = document.createElement("div");
    head.className = "row space-between chat-model-panel-head";
    const title = document.createElement("strong");
    title.textContent = noModel ? "No model is connected" : name;
    title.className = "chat-model-panel-name";
    head.appendChild(title);
    const close = smallButton("ph:x", "Close", () => panel.classList.add("hidden"));
    close.classList.add("icon-only");
    head.appendChild(close);
    panel.appendChild(head);

    if (noModel) return showChatModelPanelOff(panel, name);
    const list = document.createElement("dl");
    list.className = "chat-model-facts";
    const loading = document.createElement("p");
    loading.className = "muted";
    setLabel(loading, "ph:spin Reading the model's own specification…");
    panel.append(list, loading);
    panel.classList.remove("hidden");
    placeChatModelPanel();
    wireChatModelPanelDismiss(panel);

    const spec = await apiJson(`/models/spec?name=${encodeURIComponent(name)}`).catch(() => null);
    //: The panel was measured empty a moment ago; it is a different height now.
    placeChatModelPanel();
    loading.remove();
    if (!spec) {
      const failed = document.createElement("p");
      failed.className = "muted";
      //: Named as a *backend* silence rather than a model fault: the usual cause
      //: is that Ollama is not running, and "unknown" with no reason sends
      //: people looking at the wrong thing.
      failed.textContent =
        "The model server didn't answer. Start it, then open this panel again.";
      panel.appendChild(failed);
      return;
    }
    const fact = (label, value, why) => {
      if (value === null || value === undefined || value === "") return;
      const dt = document.createElement("dt");
      appName.put(dt, label);
      const dd = document.createElement("dd");
      dd.textContent = String(value);
      if (why) dd.title = why;
      list.append(dt, dd);
    };
    fact("Family", spec.family, "The architecture this model is built on");
    fact("Size", spec.parameters, "How many parameters it has");
    fact("{name:compression}", spec.quantisation, "How much its weights were compressed to fit in memory");
    if (spec.context_length) {
      fact(
        "{name:readsAtOnceShort}",
        `${compactTokens(spec.context_length)} tokens`,
        "What the model says it can hold"
      );
    }
    if (spec.usable_context) {
      fact(
        "Used here",
        `${compactTokens(spec.usable_context)} tokens`,
        "What this app actually runs it at, often lower on purpose, to save memory"
      );
    }
    //: Tri-state, and rendered as three states. `null` means this backend does
    //: not say, and drawing that as "No" would be a confident lie about a model
    //: that works fine: the endpoint's own docstring makes the same point.
    const flag = (value) => (value === null || value === undefined ? "Not reported" : value ? "Yes" : "No");
    fact("Can call tools", flag(spec.supports_tools), "Whether agent mode can work with this model");
    fact("Can show its reasoning", flag(spec.supports_thinking));
    fact("Can see images", flag(spec.supports_vision), "Whether it can read a picture or a scanned page");

    const change = smallButton("ph:gear Change the model", "Open Settings, Models", () => {
      panel.classList.add("hidden");
      openSettingsModal("models", "chat-model-select");
    });
    panel.appendChild(change);
  }

  // Editing questions has worked for a while; answers were fixed forever, so a
  // model that got one detail wrong left you regenerating the whole thing and
  // hoping. Editing in place keeps the rest of the thread intact.
  function editChatAnswer(handles) {
    if (handles.bubble.querySelector(".answer-editor")) return; // already open
    //: An edit is of the answer as saved, its latest version, so the pager goes there first.
    const versions = handles.bubble.versions;
    if (versions?.length > 1) assistantMessageActions.pager(handles.bubble, versions);
    //: Read when they are used: an answer deleted above moves this one up, and an earlier edit changed its words.
    const current = handles.bubble.answerText;
    const turnNow = () => [...$("chat-messages").querySelectorAll(".msg.assistant:not([data-unsaved])")].indexOf(handles.bubble);
    const editor = document.createElement("div");
    editor.className = "answer-editor";
    const box = document.createElement("textarea");
    box.value = current;
    box.rows = Math.min(20, Math.max(4, current.split("\n").length + 1));
    box.setAttribute("aria-label", "Edit this answer");

    const target = handles.timeline.answerElement();
    const finish = (markdown) => {
      editor.remove();
      target.classList.remove("hidden");
      if (markdown !== null) handles.timeline.replaceAnswer(markdown);
    };

    const save = document.createElement("button");
    save.className = "small";
    save.type = "button";
    save.textContent = "Save";
    save.addEventListener("click", async () => {
      const next = box.value.trim();
      if (!next) {
        toast("An empty answer isn't a correction: delete the message instead.", "info");
        return;
      }
      const turnIndex = turnNow();
      const question = chatConv.turns[turnIndex]?.question;
      if (chatConv.id) {
        const chatId = chatConv.id;
        try {
          await apiJson(`/conversations/${chatConv.id}/turns/${turnIndex}/answer`, {
            method: "PUT",
            body: JSON.stringify({ content: next, question }),
          });
        } catch (error) {
          toast(error.message, true);
          return; // leave the editor open rather than losing the edit
        }
        pushRequestUndo(
          "Edited an answer",
          `/conversations/${chatId}/turns/${turnIndex}/answer`,
          "PUT",
          { content: current, question },
          { content: next, question },
          () => (chatConv?.id === chatId ? openConversation(chatId) : null)
        );
      }
      //: The turn is what the AI is told: a private answer keeps its stand-in there (`replaySavedAssistantMessage.turn`).
      if (chatConv.turns[turnIndex] && !handles.bubble.dataset.private) chatConv.turns[turnIndex].answer = next;
      handles.bubble.answerText = next;
      if (versions?.length) versions[versions.length - 1].text = next;
      finish(next);
      if (!handles.bubble.querySelector(".edited-marker")) {
        handles.bubble.insertBefore(
          editedMarker(),
          handles.bubble.querySelector(":scope > .msg-actions")
        );
      }
      toast("Answer updated.");
    });

    const cancel = document.createElement("button");
    cancel.className = "ghost small";
    cancel.type = "button";
    cancel.textContent = "Cancel";
    cancel.addEventListener("click", () => finish(null));

    const row = document.createElement("div");
    row.className = "row";
    row.append(save, cancel);
    editor.append(box, row);
    target.classList.add("hidden");
    target.after(editor);
    box.focus();
  }

  //: **Explain this note** (WORLD_CLASS_PLAN section 17 row 6, from the owner's
  //: first notes: "the AI reads answers aloud; explains what you entered"). The
  //: note's words, then each note it links to with the reason the link carries,
  //: read with the browser's own voices (`speakText`, which a second press stops)
  //: and shown in a sheet as it is read. From the note's own facts and the links'
  //: reasons, so it works with the model off; links nobody gave a reason share one line.
  function noteAccount(full) {
    const all = (list) => (list.length > 1 ? `${list.slice(0, -1).join(", ")} and ${list[list.length - 1]}` : list.join(""));
    const facts = [`Written ${shortDate(full.created_at)}`];
    if (full.category && full.category !== "Uncategorised") facts.push(`in ${full.category}`);
    if (full.tags?.length) facts.push(`tagged ${all(full.tags)}`);
    const boxes = (full.content || "").split("\n").map((line) => mdList.task(line)).filter(Boolean);
    const open = boxes.filter((box) => box[1] === " ").length;
    const tasks = open ? ` ${open} of ${nounCount(boxes.length, "task")} ${open === 1 ? "is" : "are"} still open.` : "";
    const links = full.links || [];
    const name = (link) => `“${noteNamePlain(link.preview).slice(0, 80) || "a note"}”`;
    const lines = links.filter((link) => link.reason).map((link) => `${name(link)}: ${link.reason}.`);
    const bare = links.filter((link) => !link.reason).map(name);
    if (bare.length) lines.push(`${all(bare)}, with no reason given.`);
    return { lead: `${facts.join(", ")}.${tasks}`, head: links.length ? `It links to ${nounCount(links.length, "note")}:` : "It links to no other notes yet.", lines };
  }

  async function explainNote(entry) {
    const full = await apiJson(`/entries/${entry.id}`).catch(() => null);
    if (!full) return toast(voiceLine("failed", "read this note"), true, { action: ["Try again", () => explainNote(entry)] });
    const words = stripFrontmatter(full.content || "").replace(/^#+\s*/gm, "").trim();
    const { lead, head: linksTo, lines } = noteAccount(full);
    const aloud = `${lead}\n\n${words}\n\n${linksTo.replace(/:$/, ".")} ${lines.join(" ")}`;
    speakText(aloud);
    openSheet({
      label: "Explain this note",
      name: "explain-note",
      onClose: () => {
        if ("speechSynthesis" in window) speechSynthesis.cancel();
      },
      build: (card) => {
        const body = document.createElement("div");
        body.className = "explain-note-body";
        const about = document.createElement("p");
        about.className = "explain-note-lead";
        about.textContent = lead;
        const text = document.createElement("p");
        text.className = "explain-note-text";
        text.textContent = words || "This note has no words of its own.";
        const head = document.createElement("p");
        head.className = "muted text-sm";
        head.textContent = linksTo;
        body.append(about, text, head);
        if (lines.length) {
          const list = document.createElement("ul");
          list.className = "explain-note-links";
          for (const line of lines) {
            const li = document.createElement("li");
            li.textContent = line;
            list.appendChild(li);
          }
          body.appendChild(list);
        }
        const again = smallButton("ph:speaker-high Read again", "Read it aloud again, or stop", () => speakText(aloud));
        body.appendChild(again);
        card.appendChild(body);
      },
    });
  }

  //: The extract preview's Save (from chat-attach.js, which keeps the preview itself):
  //: reached only by its button, which wiring.js binds to the stand-in.
  async function commitExtractPreview() {
    if (!extractProposal) return;
    const keptRefs = new Set();
    const notes = [];
    for (const card of $("extract-notes-list").querySelectorAll(".extract-note-card")) {
      if (!card.querySelector(".extract-note-keep").checked) continue;
      const ref = card.dataset.ref;
      const original = extractProposal.notes.find((n) => n.ref === ref);
      if (!original) continue;
      const content = card.querySelector(".extract-note-content").value.trim();
      if (!content) continue; // an edited-down-to-nothing note is dropped, not saved empty
      keptRefs.add(ref);
      notes.push({
        ref,
        title: card.querySelector(".extract-note-title").value.trim(),
        content,
        category: original.category,
        tags: card
          .querySelector(".extract-note-tags")
          .value.split(",")
          .map((t) => t.trim())
          .filter(Boolean),
      });
    }
    if (!notes.length) {
      toast("Keep at least one note to save.");
      return;
    }

    const links = [];
    for (const row of $("extract-links-list").querySelectorAll(".extract-link-row")) {
      if (!row.querySelector(".extract-link-keep").checked) continue;
      const sourceRef = row.dataset.sourceRef;
      const targetRef = row.dataset.targetRef;
      if (!keptRefs.has(sourceRef)) continue; // its source note was dropped
      if (!targetRef.startsWith("existing:") && !keptRefs.has(targetRef)) continue; // its sibling was dropped
      const original = extractProposal.links.find(
        (l) => l.source_ref === sourceRef && l.target_ref === targetRef
      );
      if (original) links.push({ source_ref: sourceRef, target_ref: targetRef, reason: original.reason });
    }

    $("extract-commit").disabled = true;
    const status = $("extract-status");
    status.classList.remove("error");
    setLabel(status, "ph:spin Saving…");
    try {
      const result = await apiJson("/entries/extract/commit", {
        method: "POST",
        body: JSON.stringify({
          notes,
          links,
          source_document_id: extractProposal.source_document_id || null,
          source_entry_ids: extractProposal.source_entry_ids || [],
          from_desk: extractProposal.from_desk,
        }),
      });
      closeExtractPreview();
      const madeIds = result.notes.map((n) => n.id).filter((id) => id != null);
      if (madeIds.length) {
        pushRoutePairUndo(
          `Saved ${madeIds.length} extracted note${madeIds.length === 1 ? "" : "s"}`,
          madeIds.map((id) => [`/entries/${id}`, "DELETE"]),
          madeIds.map((id) => [`/entries/${id}/restore`, "POST"]),
          () => refreshEntries(madeIds)
        );
      }
      const said = `Saved ${nounCount(result.notes.length, "note")}.`;
      if (madeIds.length) toastAction(said, madeIds.length === 1 ? "Open it" : "Open the first", () => flashEntry(madeIds[0]), { go: { open: "entry", id: madeIds[0] } });
      else toast(said);
      //: A link can end at a note already here ("existing:12"), whose own list of links it joins.
      await refreshEntries([...madeIds, ...links.map((l) => Number(l.target_ref.split(":")[1]))]);
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
      $("extract-commit").disabled = false;
    }
  }

  //: **Dictation** (Wave H, local Whisper), moved from media.js for the gzip
  //: budget: only a mic button's click reaches it, and nobody reads its return.
  //: The meter (`startMicLevelMeter`) and `voiceStatus` stay in media.js, which
  //: meetings.js shares.
  let recorder = null; // the active MediaRecorder, if any
  let recorderTarget = null; // which input gets the transcript

  //: Ask's "as of" line (moved from capture-ask.js for the gzip budget; row 23, H8). The slider runs back
  //: to the oldest note (L-world-class-352) and a typed day moves it.
  function showAskAsOf(on) {
    const row = $("ask-as-of-row");
    const box = $("ask-as-of");
    if (!row || !box) return;
    row.classList.toggle("hidden", !on);
    const travel = $("ask-time-travel");
    travel?.setAttribute("aria-pressed", on ? "true" : "false");
    //: The glyph says the state too (L457): a calendar while a day is picked.
    const glyph = travel?.querySelector("i");
    if (glyph) glyph.className = on ? "ph ph-calendar-check" : "ph ph-calendar-blank";
    if (on) {
      const slider = $("ask-as-of-slider");
      box.max = new Date().toLocaleDateString("sv");
      slider.value = "0";
      const back = (day) => Math.round((new Date().setHours(0, 0, 0, 0) - new Date(`${day}T00:00`)) / 864e5);
      box.oninput = () => {
        //: A typed future day was taken with nothing said (deep audit 1212 ai row 26): it is today's notebook.
        const later = box.value > box.max;
        if (later) box.value = box.max;
        const status = $("ask-status");
        if (status) status.textContent = later ? "That day has not come yet, so this reads your notes as they are today." : "";
        slider.value = back(box.value) || 0;
      };
      fetchDashStats().then((stats) => { slider.max = Math.max(stats.oldest_day ? back(stats.oldest_day) : 0, 1); }, () => {});
      box.focus();
    } else {
      box.value = "";
    }
  }

  async function toggleDictation(button, targetInput) {
    //: Inside the function: a top-level name would join the shared scope (the global names ratchet).
    const MIN_DICTATION_MS = 500;
    if (recorder) {
      recorder.stop(); // second press = stop → transcribe
      return;
    }
    if (typeof MediaRecorder === "undefined") {
      toast("This browser cannot record audio.", "info");
      return;
    }
    if (voiceStatus === null) {
      voiceStatus = await apiJson("/voice/status").catch(() => ({ available: false }));
    }
    if (!voiceStatus.available) {
      //: Capture offers the package where Dictate was pressed, not on every visit; it is asked about again next press.
      const offer = button.id === "mic-note" ? $("xn-voice") : null;
      if (offer) await extraNoticeMount(offer, "voice", { fresh: true });
      if (!offer?.querySelector(".extra-notice:not(.hidden)")) toast(voiceStatus.hint || "Voice capture isn't available.");
      voiceStatus = null;
      return;
    }
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: micAudioConstraints() });
    } catch {
      toast("Microphone access was blocked. Allow it in your browser.", "info");
      return;
    }
    //: **The button's resting label, read once and kept.** Reported: the word
    //: "Dictate" disappears the first time you record and never comes back.
    //: `setLabel` replaces every child of the button, so the two calls below
    //: were swapping the glyph and dropping the word with it; the stop handler
    //: then restored a bare microphone, which is the state the report describes.
    //:
    //: Read here rather than inside the stop handler because by then the only
    //: label on the button is "Stop", and kept on the element rather than in a
    //: closure because a second recording starts a new one. The chat mic
    //: (`#mic-chat`) is `icon-only` and has no `.ph-text` at all: it reads as an
    //: empty string and must stay that way, or it gains a word and stops being
    //: square.
    if (button.dataset.restLabel === undefined) {
      button.dataset.restLabel = button.querySelector(".ph-text")?.textContent?.trim() || "";
    }
    const resting = button.dataset.restLabel;
    const chunks = [];
    recorder = new MediaRecorder(stream);
    recorderTarget = targetInput;
    let stopLevelMeter = () => {};
    let startedAt = 0;
    //: `stop` fires after the recorder's last `dataavailable`, so the clip is built there and not at the press: a clip
    //: cut at the press has no end for the decoder (the owner's 16 s wait and 422, `av.error.EOFError`).
    recorder.addEventListener("dataavailable", (e) => e.data?.size && chunks.push(e.data));
    recorder.addEventListener("stop", async () => {
      stream.getTracks().forEach((t) => t.stop());
      stopLevelMeter();
      button.classList.remove("recording");
      setLabel(button, resting ? `ph:microphone ${resting}` : "ph:microphone");
      recorder = null;
      const blob = new Blob(chunks, { type: chunks[0]?.type || "audio/webm" });
      //: Under half a second holds no word, and its header may be all there is; say so now, not after the upload.
      if (performance.now() - startedAt < MIN_DICTATION_MS || !blob.size) {
        toast("That was too short. Hold on a little longer, then press Stop.", "info");
        return;
      }
      const form = new FormData();
      form.append("file", blob, "clip.webm");
      toast("Transcribing…");
      try {
        // `api.upload` (F5); a refusal throws the server's sentence.
        const body = await (await api.upload("/voice/transcribe", form)).json();
        const box = recorderTarget;
        box.value = box.value ? `${box.value.trimEnd()} ${body.text}` : body.text;
        box.focus();
      } catch (error) {
        toast(error.message, true);
      }
    });
    recorder.start();
    startedAt = performance.now();
    button.classList.add("recording");
    setLabel(button, resting ? "ph:stop Stop" : "ph:stop");
    // Appended after setLabel, not before: setLabel's replaceChildren() wipes
    // every child on the button, and the bar meter startMicLevelMeter() builds
    // is one: appending it earlier just got it discarded a line later.
    stopLevelMeter = startMicLevelMeter(stream, button);
  }

  //: From sheets-selects.js (2026-11-22, the gzip budget): a phone ⋯ tap is its only caller.
  function openKebabSheet(menu, opener, label) {
    closeActionMenus();
    //: A scroll already on its way (the list settling after a note opened) would
    //: reach `closeActionMenusOnScroll` and empty this sheet 100ms after it opened
    //: (traced in deepflows' Find at 390): stamped like `openActionMenu`, which
    //: gives a menu 200ms of grace from such a scroll.
    window._menuOpenedAt = performance.now();
    const home = menu.parentElement;
    //: A canvas may stand as the opener (a topic's sheet): it only takes the focus back.
    const kebab = opener.hasAttribute("aria-haspopup");
    let closeSheet = null;
    let sheetCard = null;
    // A group's row and a level's back row move inside the sheet (`buildMenuGroupButton`), so they leave it open.
    const onRow = (event) => {
      const row = event.target.closest(".menu-item");
      if (row && !row.matches(".has-submenu, .menu-back") && closeSheet) closeSheet();
    };
    closeSheet = openSheet({
      label,
      name: "action-menu",
      returnFocus: opener,
      build: (card) => {
        card.classList.add("action-menu-card");
        sheetCard = card;
        menu._inSheet = true;
        menu.style.left = "";
        menu.style.top = "";
        menu.classList.remove("hidden", "action-menu-flip", "action-menu-escaped");
        card.appendChild(menu);
        card.addEventListener("click", onRow, true);
      },
      onClose: () => {
        closeSheet = null;
        if (kebab) opener.setAttribute("aria-expanded", "false");
      },
      //: After the sheet's exit (`openSheet`'s `onGone`), so the card is not an
      //: empty rectangle while it leaves. Skipped when the menu has already
      //: been taken into a newer sheet (the same ⋯ pressed again inside the
      //: exit window): sending it home then would empty the sheet that is open.
      onGone: () => {
        if (menu.parentElement !== sheetCard) return;
        menu.classList.add("hidden");
        if (home) home.appendChild(menu);
        // After the observer has seen the class change above, so it does not
        // escape a menu that is on its way home.
        queueMicrotask(() => {
          menu._inSheet = false;
        });
      },
    });
    if (kebab) opener.setAttribute("aria-expanded", "true");
  }

  //: Clear all, undoable (L-ui-modernisation-355); the click handler is in phone-shell.js, and a
  //: click is the only way here (stand-in `gestureKit`), so it left the boot's status.js.
  function clearNotifications() {
    const kept = [prefs.get(NOTIFICATIONS_KEY, null), prefs.get(NOTIFICATIONS_READ_KEY, null), prefs.get(NOTIFICATIONS_DISMISSED_KEY, "[]")];
    const clear = () => {
      forgetNotification(...storedNotifications().map((n) => n.id));
      prefs.remove(NOTIFICATIONS_KEY);
    };
    clear();
    prefs.set(NOTIFICATIONS_READ_KEY, String(Date.now()));
    //: Clearing is undoable, as every other clearing act here is (L-ui-modernisation-355); focus
    //: goes to Close, since the Clear button has nothing left to act on.
    const back = async () => {
      if (kept[0] !== null) prefs.set(NOTIFICATIONS_KEY, kept[0]);
      if (kept[1] !== null) prefs.set(NOTIFICATIONS_READ_KEY, kept[1]);
      prefs.set(NOTIFICATIONS_DISMISSED_KEY, kept[2]);
      await openNotifications();
    };
    const action = pushUndo("Cleared the notifications", back, async () => {
      clear();
      await openNotifications();
    });
    if (kept[0] !== null) {
      toastAction("Notifications cleared.", "Undo", async () => {
        settleUndoFromToast(action);
        await back();
      });
    }
    openNotifications().then(() => $("notif-close")?.focus()); // redraw in place: the panel stays open, now empty
  }

  //: **Record a thought** (L-general-708): the dictation above with a sink in place of a text box. The words
  //: land as a note, filed in the background as Capture's are; run it again to stop. The button is never drawn:
  //: it only carries the recorder's resting label and meter.
  const thoughtButton = document.createElement("button");
  const thoughtSink = { focus() {}, get value() { return ""; }, set value(text) { saveThought(text); } };
  async function saveThought(text) {
    const content = String(text || "").trim();
    if (!content) {
      toast("Nothing was heard.", "info");
      return;
    }
    const make = () => apiJson("/entries", { method: "POST", body: JSON.stringify({ content, defer_filing: true }) });
    try {
      let created = await make();
      pushUndo(
        "Recorded a thought",
        async () => {
          await api(`/entries/${created.id}`, { method: "DELETE" });
          await refreshEntries([created.id]);
        },
        async () => {
          created = await make();
          await refreshEntries([created.id]);
        }
      );
      await refreshEntries([created.id]);
      toastAction("Saved your thought, filing it now.", "Open it", () => flashEntry(created.id), { go: { open: "entry", id: created.id } });
    } catch (error) {
      toast(error.message, true);
    }
  }
  async function recordThought() {
    const was = recorder;
    await toggleDictation(thoughtButton, thoughtSink);
    if (!was && recorder) toast("Listening. Run Record a thought again to stop and save.", "info");
  }

  //: **Paste a highlight** (L-general-704): a passage copied from elsewhere, with where it came from, saved as the
  //: quote note a web clipping makes (`saveSelectionAsNote` with a `source`, so `source_url` and `source_title` are real
  //: columns). The address is optional; when given it must be http(s), as the server's own check says.
  function pasteHighlight() {
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay confirm-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", "Paste a highlight");
    const card = document.createElement("div");
    card.className = "card modal-card confirm-card";
    //: The head is the app's `.dialog-head` recipe (title and Close), through `dialogHead`.
    const { close, open } = dialogLife(overlay);
    const field = (id, label, node) => {
      const name = document.createElement("label");
      name.className = "stacked-label";
      name.htmlFor = id;
      name.textContent = label;
      node.id = id;
      return [name, node];
    };
    const about = document.createElement("p");
    about.className = "muted";
    about.textContent = "Paste a passage, and where it came from. It is saved as a quote with its source.";
    const passage = document.createElement("textarea");
    passage.rows = 5;
    passage.dir = "auto";
    const address = Object.assign(document.createElement("input"), { type: "url", placeholder: "Starts with http" });
    const title = Object.assign(document.createElement("input"), { type: "text", maxLength: 300 });
    const problem = document.createElement("p");
    problem.className = "error hidden";
    problem.setAttribute("role", "alert");
    const row = document.createElement("div");
    row.className = "row confirm-actions";
    const save = smallButton("Save highlight", "Save it as a note", () => {
      const text = passage.value.trim();
      const url = address.value.trim();
      const bad = !text ? "Paste the passage first." : url && !/^https?:\/\//i.test(url) ? "The address has to be a web address, starting with http or https." : "";
      problem.textContent = bad;
      problem.classList.toggle("hidden", !bad);
      if (bad) return;
      close();
      saveSelectionAsNote(text, { source: url ? { url, title: title.value.trim() } : null });
    }, false);
    row.append(smallButton("Cancel", "Close without saving", close), save);
    card.append(dialogHead("Paste a highlight", close), about, ...field("highlight-text", "Passage", passage), ...field("highlight-url", "Address (optional)", address), ...field("highlight-title", "Title (optional)", title), problem, row);
    overlay.append(card);
    open();
    passage.focus();
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  toggleDictation.on = () => Boolean(recorder); // the screensaver asks (screensaver-control.js)
  Object.assign(window, { chatTurnTranscript, clearNotifications, commitExtractPreview, editChatAnswer, explainNote, openChatModelPanel, openKebabSheet, pasteHighlight, recordThought, showAskAsOf, toggleDictation });
})();
