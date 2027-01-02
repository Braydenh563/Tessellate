// chat-agent-late.js: functions of chat-agent.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

// One "the AI did something" chip in a bubble (Wave G).
// One line of a skill's result: what changed, a way to see it, and, where
// an inverse exists: a way to put it back. The undo is a tool call the
// server handed us, run through the same endpoint the confirm button uses.
function changeRow(change, options = {}) {
  const row = document.createElement("div");
  row.className = "skill-change";
  const label = document.createElement("span");
  label.className = "skill-change-label";
  // `setLabel`, not `.textContent`: a tool's own `label` carries this app's
  // "ph:icon-name Rest of the text" convention (see `_merge_categories` and
  // friends in ai/tools/categories.py, which write exactly that shape), and
  // assigning it raw printed the icon spec as visible text, reported with
  // a screenshot of three agent rows all reading "ph:folder Merged …".
  setLabel(label, change.label || change.tool);
  row.appendChild(label);

  if (change.note_id && change.tool === "delete_note") {
    // A binned note is not in the browse list flashEntry looks in, it is
    // reachable only through the Library's own Bin filter until it is
    // cleared or restored. See flashLibraryItem's own comment.
    row.appendChild(
      smallButton("View in bin", "Show this note in the bin", () =>
        flashLibraryItem("archived", change.note_id)
      )
    );
  } else if (change.note_id) {
    row.appendChild(
      smallButton("View", "Show this note", () => {
        switchTab("notes");
        showNotesSection("browse"); // focusing inside a hidden section does nothing
        flashEntry(change.note_id);
      })
    );
  }
  // The other half of "take me to the thing the agent just changed", the
  // groundwork (`agent._change_document_id`) has resolved a document's real
  // id on every write since §21, but this was the one place that data never
  // reached a button: `create_document`'s own change events carried it and
  // nothing here ever read it.
  if (change.document_id) {
    row.appendChild(
      smallButton("View", "Open this document", () => openDocumentFromNote(change.document_id))
    );
  }
  // ROADMAP.md Tier 2 §13: the same View button, extended to the two kinds
  // that never had a `_change_*_id` resolver at all: a reminder set or
  // completed this turn, and a category a note landed in.
  if (change.reminder_id) {
    row.appendChild(
      smallButton("View", "Show this reminder", () => flashReminder(change.reminder_id))
    );
  }
  if (change.category_name) {
    row.appendChild(
      smallButton("View", "Show this category", () => flashCategory(change.category_name))
    );
  }
  if (change.undo) {
    const undo = smallButton("Undo", "Put this back the way it was", async () => {
      undo.disabled = true;
      try {
        const result = await apiJson("/chat/tools/execute", {
          method: "POST",
          //: `steps` carries a batch undo (several notes or board items).
          body: JSON.stringify({
            name: change.undo.tool,
            arguments: change.undo.arguments,
            steps: change.undo.steps,
            sig: change.undo.sig,
          }),
        });
        if (result?.error) throw new Error(result.error);
        const action = agentUndoActions.get(JSON.stringify(change.undo));
        if (action) settleUndoFromToast(action);
        row.classList.add("skill-change-undone");
        setLabel(label, `${change.label || change.tool}, undone`);
        undo.remove();
        loadEntries();
      } catch (error) {
        undo.disabled = false;
        toast(error.message || voiceLine("failed", "undo that change"), true);
      }
    });
    undo.dataset.changeUndo = "1";
    row.appendChild(undo);
  }
  if (change.diff) row.appendChild(changeDiff(change.diff));
  return row;
}

function rememberDraftVersion(text) {
  const trimmed = (text || "").trim();
  if (!trimmed) return;
  if (draftVersions.length && draftVersions[draftVersions.length - 1].text === trimmed) return;
  draftVersions.push({
    text: trimmed,
    words: wordCount(trimmed),
    at: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", ...clockOptions() }),
  });
  if (draftVersions.length > MAX_DRAFT_VERSIONS) draftVersions.shift();
  renderDraftVersions();
}

function draftTranslateKind() {
  let code = "es";
  try {
    code = prefs.get("draft-translate", null) || "es";
  } catch {
    /* storage blocked: the default stands */
  }
  return `translate-${code}`;
}

function thinkingFoldIn(host) {
  return host.querySelector(".thinking-fold") || host.appendChild(thinkingFold(false));
}

//: An edit's lines out and in (`agent._change_diff`), on the diff recipe
//: the confirm card already draws (`.diff-viewer`).
function changeDiff(diff) {
  const viewer = document.createElement("div");
  viewer.className = "diff-viewer";
  for (const [kind, sign] of [["removed", "-"], ["added", "+"]]) {
    for (const line of diff[kind] || []) {
      const el = document.createElement("div");
      el.className = `diff-${kind}`;
      el.textContent = `${sign} ${line}`;
      viewer.appendChild(el);
    }
  }
  if (diff.more) viewer.append(`${nounCount(diff.more, "more line", "more lines")} changed`);
  return viewer;
}

//: Fill a writing guide picker (L-chat-842) from GET /guides, keeping the
//: current choice when that guide still exists. The doc AI panel and the
//: writing room share it (both bundles load this file first).
async function fillGuideSelect(select) {
  if (!select) return;
  const kept = select.value;
  const { guides = [] } = await apiJson("/guides", { silent: true }).catch(() => ({}));
  select.replaceChildren(new Option("No writing guide", ""), ...guides.map((g) => new Option(g.name, g.name)));
  select.value = guides.some((g) => g.name === kept) ? kept : "";
}

//: **The one Thinking fold** (INBOX 457), on every surface that shows
//: reasoning; `tests/test_ui_recipes.py` holds it to this builder.
function thinkingFold(open = true) {
  const el = document.createElement("details");
  el.className = "agent-step thinking-fold";
  el.open = open;
  const summary = document.createElement("summary");
  summary.className = "fold-summary";
  setLabel(summary, "ph:sparkle Thinking");
  const body = document.createElement("div");
  body.className = "thinking";
  el.append(summary, body);
  return el;
}

//: Reasoning as Markdown, data fences out, newest line in view (INBOX 489).
function thinkingPaint(fold, raw) {
  const body = fold.querySelector(".thinking");
  if (!body.paint) body.paint = liveMarkdownRenderer(body, () => keepAtBottom(body));
  body.paint(String(raw || "").replace(/<<<(?:end )?data[^<>]{0,40}>>>/g, ""));
}

//: **What "the open note" means** (decision 9's "Use the open note" toggle,
//: which scopes a run to the entry on screen). In order: the document open in
//: the editor while the Library's document pane is showing, then the note
//: being edited, then the last note opened in this session. The palette floats
//: over every tab, so "on screen" has to be answered from what the app knows
//: rather than from what happens to be scrolled into view.
function agentOpenSubject() {
  //: `getElementById`, not `$`: `$` builds the surface holding an id it cannot find, and a chat
  //: send asking whether the board view showed built it every time (51 ms of the Enter at 4x).
  //: A page never built is not on screen.
  const shown = (id) => {
    const el = document.getElementById(id);
    return Boolean(el) && !el.classList.contains("hidden");
  };
  const showing = (name) => shown(`tab-${name}`);
  if (showing("documents") && typeof currentDoc !== "undefined" && currentDoc?.id) {
    return { kind: "document", id: currentDoc.id, label: currentDoc.title || "this document" };
  }
  //: **A board is not a note, and saying so was the whole report** (INBOX
  //: 189, the owner: "I think the test note the popup agent is referring to
  //: is the mind map I just made called test"). A board and a mind map are
  //: `Entry` rows like everything else here, so the last thing opened can be
  //: one of them, and this called it a note: the toggle offered "Use test",
  //: the run sent it as `note_ids`, and the model was handed a note whose
  //: whole content is `# test`. `mapBoardById` is the one place that knows
  //: which entry ids are boards, and a board row carries its own `type`, so a
  //: map is named a map and a board a board.
  const asBoard = (id) => {
    const board = mapBoardById(id);
    if (!board) return null;
    const kind = (board.type || "map") === "map" ? "map" : "board";
    return { kind, id, label: board.title || `${kind} ${id}` };
  };
  //: The canvas first: a board open in front of you is more "the thing on
  //: screen" than whichever note was last opened before you came here.
  const openBoardId = typeof window !== "undefined" ? window.currentBoardId : null;
  if (openBoardId && shown("library-view-whiteboard") && showing("library")) {
    return asBoard(openBoardId) || { kind: "board", id: openBoardId, label: `board ${openBoardId}` };
  }
  const noteId = prefs.noteShown?.() || appState.get("note") || lastOpenedEntryId; //: the new design's page beside the wall first
  if (!noteId) return null;
  const board = asBoard(noteId);
  if (board) return board;
  const entry = (typeof allEntries !== "undefined" ? allEntries : []).find(
    (row) => row.id === noteId
  );
  return { kind: "note", id: noteId, label: entry ? noteLabel(entry, 40) : `note ${noteId}` };
}
