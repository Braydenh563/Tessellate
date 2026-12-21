// selection-popup.js: the selected-text popup menu, built when a selection first asks for it (boot gzip budget; a stand-in in app.js loads it).

//: The note a selection was made in, so its reminder links back to it: the
//: Notes list row holding the selection (or the editor field inside it), else
//: the note page on a phone. null elsewhere (chat, a document), where the
//: reminder stands alone.
function selectionNoteId() {
  const node = selectionPopupField?.el || window.getSelection()?.anchorNode;
  const el = node && (node.nodeType === 1 ? node : node.parentElement);
  const row = el?.closest?.("#entry-list li[data-id], .note-page-list li[data-id]");
  return row ? Number(row.dataset.id) || null : null;
}

function selectionMenuItems() {
  const text = selectionPopupText;
  const source = selectionPopupSource;
  //: Read now, while the selection stands: a press on the menu clears it.
  const noteId = selectionNoteId();
  const items = [];

  // **Where highlighting is discovered** ("I still dont know how to highlight
  // text"): select, pick a colour; what it writes is still plain `==text==`.
  if (selectionPopupField) {
    const field = selectionPopupField;
    items.push(
      makeMenuItem("ph:highlighter Highlight", "Mark this passage (yellow)", () =>
        wrapFieldSelection(field, "==", "==")
      ),
      //: UX-19: the colours are a menu to pick from, not a name to type.
      makeMenuItem("ph:palette Highlight in a colour…", "Green, blue, pink, purple or orange", () => {
        const at = document.querySelector(".selection-popup")?.getBoundingClientRect() || { left: 80, bottom: 80 };
        openMenuAtPoint(["green", "blue", "pink", "purple", "orange"].map((c) => ({
          label: `ph:highlighter ${c[0].toUpperCase()}${c.slice(1)}`,
          run: () => wrapFieldSelection(field, `==${c}|`, "=="),
        })), "Highlight colour", at.left, at.bottom);
      }),
      makeMenuItem("ph:text-b Bold", "Wrap this in **bold**", () =>
        wrapFieldSelection(field, "**", "**")
      ),
      makeMenuItem("ph:text-italic Italic", "Wrap this in *italic*", () =>
        wrapFieldSelection(field, "*", "*")
      )
    );
  }

  items.push(
    makeMenuItem("ph:note-pencil Save as a note", "File this straight into your notebook", () =>
      saveSelectionAsNote(text)
    ),
    makeMenuItem("ph:pencil-simple-line Save as a draft", "Keep it as an unfinished draft", () =>
      saveSelectionAsNote(text, { draft: true })
    ),
    makeMenuItem("ph:plus-circle Add to a note…", "Append this to a note you already have", () =>
      appendSelectionToNote(text)
    )
  );

  if (source) {
    items.push(
      makeMenuItem(
        "ph:quotes Save with its source",
        `Save as a quote, credited to ${source.title || source.url}`,
        () => saveSelectionAsNote(text, { source })
      )
    );
  }

  items.push(
    // Through the shared helper, not `navigator.clipboard` directly: it falls
    // back to a hidden textarea and then to showing the text pre-selected,
    // which is what makes copy work in the hardened webview the desktop build
    // runs in. (`tests/test_log_console.py` enforces this, and caught the
    // direct call that was here first.)
    makeMenuItem("ph:copy Copy", "Copy the selected text", async () => {
      if (await copyToClipboard(text)) toast(voiceLine("done", "Copied"));
    }),
    makeMenuItem("ph:magnifying-glass Search the notebook", "Find notes that match this", () => {
      switchTab("notes");
      showNotesSection("browse");
      noteSearch = text;
      $("note-search").value = text;
      $("save-search").classList.remove("hidden");
      renderEntries();
      if ($("semantic-search-toggle")?.checked) loadEntries();
      //: Said, with the way back (INBOX 446): on the Notes list already, the
      //: list filtered under the person with nothing to say it had.
      const shown = text.length > 40 ? `${text.slice(0, 40)}…` : text;
      toastAction(`Showing notes with “${shown}”.`, "Clear", () => {
        noteSearch = "";
        $("note-search").value = "";
        $("save-search").classList.add("hidden");
        renderEntries();
      });
    }),
    makeMenuItem("ph:bell Set a reminder", "Read a reminder out of the selection, linked to this note", () =>
      remindFromSelection(text, noteId)
    )
  );

  // Never gated on a model (owner-1026b K3): with none, the preview splits
  // the text by its own headings and paragraphs and says so.
  items.push(
    makeMenuItem("ph:scissors Extract notes…", "Split this into one or more linked notes, with a preview first", () =>
      openExtractPreview(text)
    ),
    makeMenuItem("ph:chat-circle Ask Atlas about this", "Start a chat about the selection", () => {
      switchTab("chat");
      const input = $("chat-input");
      input.value = `Tell me about this: "${text}"`;
      input.focus();
    })
  );
  return items;
}

function showSelectionPopupAt(rect, text, source, point) {
  const box = selectionPopup();
  //: Reported: "I have to click it twice for it to actually properly
  //: expand". The click on the ⋯ opener ends in a `selectionchange` (the
  //: selection is unchanged, the event still fires), which re-entered here
  //: and rebuilt the popup, closed, over the menu that had just opened. The
  //: same selection with its menu open is left exactly as it is.
  if (
    !box.classList.contains("hidden") &&
    selectionPopupText === text &&
    selectionPopupSource === source &&
    box.querySelector(".action-menu:not(.hidden)")
  ) {
    return;
  }
  selectionPopupText = text;
  selectionPopupSource = source;

  // Rebuilt per selection: the item list depends on whether this passage has
  // a source and on whether the model is up.
  box.replaceChildren();
  const kebab = kebabMenu(selectionMenuItems(), "Actions for the selected text");
  box.appendChild(kebab);
  const opener = kebab.querySelector("[aria-haspopup]");
  const menu = kebab.querySelector(".action-menu");
  // Clicking the opener must not clear the selection underneath it. The old
  // three-button bar did this per button for the same reason; the text itself
  // is already captured above, but keeping the visible selection is what makes
  // the menu feel attached to it rather than to nothing.
  opener?.addEventListener("mousedown", (e) => e.preventDefault());
  opener?.addEventListener("click", () => {
    if (!menu.classList.contains("hidden")) clampSelectionMenu(menu);
  });

  // Position *before* revealing. Removing `hidden` first: which is what this
  // used to do: paints one frame of a `position: fixed` element that has no
  // left/top yet, i.e. at the bottom of `<body>`, as a visible flash.
  box.style.visibility = "hidden";
  box.classList.remove("hidden");
  const margin = 8;
  const boxRect = box.getBoundingClientRect();
  // Note the bound order: `max(margin, min(wanted, limit))`. Written the other
  // way round (`min(max(...), limit)`) a box wider than the viewport produces
  // a limit below the floor, `min` wins, and the popup lands off-screen left.
  // Anchored to the selection's top-right corner, just clear of the last
  // character. Asked for directly ("appear to the top right of the selection
  // while still remaining within the screen/window"), and it is the better
  // anchor than the centre this used to use: centred, the kebab drifts as the
  // selection grows, so it is never in the same place twice and it sits over
  // the middle of what you just highlighted. The right-hand end is where the
  // cursor already is when a left-to-right drag finishes.
  //
  // Both clamps keep the bound order `max(margin, min(wanted, limit))`, see
  // the note below on why the other way round puts it off-screen.
  // The cursor when we have one, the selection's right-hand end when we do
  // not (keyboard selections, and any caller without a pointer event).
  const anchorX = point ? point.x : rect.right;
  const anchorY = point ? point.y : rect.top;
  const left = Math.max(
    margin,
    Math.min(anchorX + 4, window.innerWidth - boxRect.width - margin)
  );
  let wantedTop = anchorY - boxRect.height - margin;
  // No room above the anchor, drop below it instead.
  if (wantedTop < margin) wantedTop = (point ? point.y : rect.bottom) + margin;
  const top = Math.max(
    margin,
    Math.min(wantedTop, window.innerHeight - boxRect.height - margin)
  );
  box.style.left = `${left}px`;
  box.style.top = `${top}px`;
  box.style.visibility = "";
}
