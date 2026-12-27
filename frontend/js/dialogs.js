// dialogs.js: the app's own confirm and prompt dialogs and the shared
// backdrop-click-to-close. Split out of app.js (the boot-script gzip budget,
// tests/test_static_compression.py) and loaded after prefs.js and store.js: nothing here
// runs at load, so every later script and app.js's own handlers find these
// names by the time a gesture calls them.

// --- asking before something irreversible (§35F) ----------------------------------
//
// `window.confirm` is not dependable in pywebview: a backend without it
// returns `undefined`, which `if (!confirm(...)) return;` reads as "no", so
// the button silently did nothing ("the recycle bin empty now button doesn't
// work either"). This dialog is styled like the app and can mark danger.
//: `checkbox` (`{label, title, checked}`) adds one optional second decision ("also take this picture out of the
//: notes that show it") and resolves to `{ok, checked}`; without it callers still get a plain boolean.
//: **The button says what it does**, never "OK": with no label, the question's verb, else "Continue".
//: A property, not a global (the scope ratchet).
confirmDialog.verb = (message) => {
  const verbs = new Set(
    "delete remove clear discard reset replace archive leave disconnect overwrite restore empty forget unlink stop merge move rename revert undo lock end restart revoke make reinstall switch".split(" ")
  );
  const words = String(message || "").trim().split(/\s+/).map((w) => w.replace(/[^A-Za-z]/g, "").toLowerCase());
  //: "Permanently delete 3 items?" is a delete.
  const word = words[0] === "permanently" ? words[1] : words[0];
  //: No verb to take from the question ("Add them anyway?"): "Continue" says it goes ahead, "OK" says nothing.
  return verbs.has(word) ? word[0].toUpperCase() + word.slice(1) : "Continue";
};

// One confirm at a time (HR20): a second ask waits for the first to close, so
// each takes focus and Esc answers the one the person can see.
//: `host`: inside the open modal `<dialog>` (top layer, makes the rest inert), else the page: a confirm on <body> sat beneath it (L453). A property, not a global (the scope ratchet).
confirmDialog.host = () => [...document.querySelectorAll("dialog:modal")].pop() || document.body;

function confirmDialog(message, options = {}) {
  confirmDialog.n = confirmDialog.n || 0;
  const {
    confirmLabel = confirmDialog.verb(message),
    cancelLabel = "Cancel",
    danger = true,
    checkbox = null,
    alt = "",
  } = options;
  const show = () => new Promise((resolve) => {
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay confirm-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    const card = document.createElement("div");
    card.className = "card modal-card confirm-card";
    const text = document.createElement("p");
    text.className = "confirm-text";
    // Blank lines in these messages are deliberate paragraphs, the second is
    // usually the consequence ("This cannot be undone"), which is the part
    // worth reading, so it is not run together with the first.
    //: With more than one paragraph the first is the question ("Quit Tessellate?", "Delete this note?") and is set as the dialog's title, the consequence under it in the body voice, the shape every native confirm has. One paragraph stays one paragraph.
    const parts = String(message).split(/\n{2,}/);
    parts.forEach((part, index) => {
      const line = document.createElement(index === 0 && parts.length > 1 ? "strong" : "span");
      if (index === 0 && parts.length > 1) line.className = "confirm-title";
      line.textContent = part;
      text.append(line, document.createElement("br"));
      //: Named and described as every reference dialog is (APG alert dialog, Radix AlertDialog): the question is the name, the whole text the description.
      if (index === 0) line.id = `confirm-name-${++confirmDialog.n}`;
    });
    text.id = `confirm-text-${confirmDialog.n}`;
    overlay.setAttribute("aria-labelledby", parts.length > 1 ? `confirm-name-${confirmDialog.n}` : text.id);
    overlay.setAttribute("aria-describedby", text.id);
    const row = document.createElement("div");
    row.className = "row confirm-actions";

    //: Built before `close`, which reads it.
    let extra = null;
    if (checkbox) {
      const label = document.createElement("label");
      label.className = "checkbox-label confirm-extra";
      extra = document.createElement("input");
      extra.type = "checkbox";
      extra.checked = Boolean(checkbox.checked);
      const caption = document.createElement("span");
      caption.textContent = checkbox.label;
      label.append(extra, caption);
      if (checkbox.title) label.title = checkbox.title;
      if (checkbox.description) label.setAttribute("aria-description", checkbox.description);
      card.appendChild(label);
    }

    //: Escape and the backdrop answer undefined, not false: leaving is not a "no" (X12).
    const { close, open } = dialogLife(overlay, (answer) => resolve(checkbox ? { ok: answer, checked: answer && !!extra?.checked } : answer), {
      keys: (event) => {
        if (event.key !== "Enter" || event.target.tagName === "BUTTON") return false;
        event.stopPropagation();
        close(true);
        return true;
      },
    });
    const cancel = smallButton(cancelLabel, cancelLabel, () => close(false));
    const go = smallButton(confirmLabel, confirmLabel, () => close(true), false);
    if (danger) go.classList.add("danger");
    //: `alt`: one plain choice between the two ("Save and open"); it answers "alt".
    row.append(cancel, ...(alt ? [smallButton(alt, alt, () => close("alt"))] : []), go);
    //: `insertBefore`, because the checkbox above was appended to the card already and the buttons belong under it.
    card.insertBefore(text, card.firstChild);
    card.appendChild(row);
    overlay.appendChild(card);
    open(confirmDialog.host());
    // Cancel takes focus, not the dangerous one: a stray Enter or Space
    // arriving with the dialog must not be the thing that deletes the notes.
    cancel.focus();
  });
  return (confirmDialog.q = (confirmDialog.q || Promise.resolve()).then(show, show));
}

// `confirmDialog`'s missing sibling: ask for a line of text.
//
// DESIGN.md bans `window.confirm` because the desktop shell does not reliably
// implement it, and a button gated behind one that returns `undefined`
// silently does nothing. `window.prompt` is the same trap with the same shell,
// and the app has been calling it for every rename, so this is not a new
// dialog for a new feature, it is the one the rule always implied.
//
// Resolves to the trimmed text, or "" for cancel/empty. "" rather than null so
// every caller's guard is the same shape as the confirm one.
//: `segment`, when given, adds **one** segmented control under the field: `{label, options: [{value, label, title}], value}`. The dialog then resolves `{text, choice}` instead of a bare string.  One extra control in the dialog that already exists, rather than a second dialog after this one. CLAUDE.md records why in as many words: bookmark URL editing was reported broken five times while working end-to-end every time, and the fault was never the handler, "a second modal that only appears *after* you commit the first is a bad way to expose a second field". Naming a new board and saying what kind of board it is are one decision.
//: `required: true` (L-general-135): a rename or a name is never blank. Save and Enter then keep the dialog open
//: with "Type a name first" on the field (spaces count as blank), and Cancel and Escape still answer "".
//: `leave`: the answer of Cancel, Escape and the backdrop. null where an emptied field means something (Cancel unfiled a bookmark).
function promptDialog(message, initial = "", { confirmLabel = "Save", segment = null, cancelLabel = "Cancel", type = "text", required = false, check = null, leave = "", note = "", mention = false } = {}) {
  return new Promise((resolve) => {
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay confirm-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");

    const card = document.createElement("div");
    card.className = "card modal-card confirm-card prompt-card";
    //: **A title row, not a sentence above a field.** Reported as one of two dialogs off the modal recipe: this card's first child was a `<p>`, so the "New board" dialog had no heading at all while every other dialog in the app leads with one. Every `promptDialog` message is a short prompt ("Name the new board", "Rename this chat", "Tag to add to the selected notes"), which is a title, so all twenty-odd callers are right to promote it rather than only this one.  `confirmDialog`'s message stays a `<p>`: that one really is a sentence, often two, and a question is body copy.
    const head = document.createElement("div");
    head.className = "row confirm-head";
    const text = document.createElement("h3");
    text.className = "confirm-title";
    text.textContent = message;
    text.id = `prompt-name-${promptDialog.n = (promptDialog.n || 0) + 1}`;
    overlay.setAttribute("aria-labelledby", text.id);
    head.appendChild(text);
    const input = document.createElement("input");
    //: `type: "date"` asks for a day: the page watcher gives it the date field recipe (`enhanceDateField`:
    //: a month grid, a typed phrase read by ai/when, Today and Clear).
    input.type = type;
    input.value = initial;
    input.setAttribute("aria-label", message);
    //: "@" names a contact in it (mention.js), for a name that is drawn where mentions are read.
    if (mention) input.dataset.mention = "";

    //: The optional segmented control. `.seg`, the app's own recipe: the same one the Library's Cards/Rows switch and the dashboard's range pickers use: so this is a control the user has already met.
    let chosen = segment?.value ?? segment?.options?.[0]?.value ?? null;
    //: The choice's builder is menus.js's `promptSegmentField` (its three callers are lazy files).
    const segField = segment?.options?.length ? promptSegmentField(segment, message, chosen, (value) => {
      chosen = value;
      input.focus();
    }) : null;

    const accept = () => {
      const text = input.value.trim();
      //: A blank required name, or the sentence `check(text)` returns, keeps the dialog open and is said on the page (L-world-class-948, menus.js).
      if (required && !text) input.setCustomValidity(type === "text" ? "Type a name first" : "Pick a day first");
      else if (check) input.setCustomValidity(check(text) || "");
      if (input.checkValidity()) close(text);
      else promptDialog.says(input);
    };
    // The shape changes only when a segment was asked for, so every existing
    // caller keeps the bare string it has always awaited.
    const { close, open } = dialogLife(overlay, (answer) => resolve(segment ? { text: answer, choice: chosen } : answer), {
      leave,
      keys: (event) => {
        //: **A key pressed in the date field's panel, or on a button, is not the dialog's** (the Goals Target day
        //: check, 2026-12-06): this capture listener took the Enter of the typed phrase ("next friday") and saved the
        //: unchanged day before ai/when answered, took the Enter that picks a day or opens the calendar, and an Escape
        //: that only meant to shut the calendar cancelled the whole dialog.
        const inPanel = !!event.target.closest?.(".timeline-monthpop");
        //: Already taken (the "@" list's Enter and Escape, editor-selection-bar.js, which answers first).
        if (event.defaultPrevented) return true;
        if (event.key !== "Enter") return inPanel;
        if (inPanel || event.target.closest?.("button")) return true;
        // preventDefault, not just stopPropagation: close() hands focus back to
        // the opener while this Enter is still in flight, and the browser would
        // then click that button again and open a second, blank dialog.
        event.preventDefault();
        event.stopPropagation();
        accept();
        return true;
      },
    });
    //: Create with nothing typed said nothing (dog2 item 15).
    const row = document.createElement("div");
    row.className = "row confirm-actions";
    row.append(
      smallButton(cancelLabel, cancelLabel, () => close(leave)),
      smallButton(confirmLabel, confirmLabel, accept, false)
    );
    card.append(head, input);
    //: `note`: one line under the title, what the answer will do.
    if (note) head.after(Object.assign(document.createElement("p"), { className: "muted", textContent: note, id: `${text.id}-note` }));
    if (note) input.setAttribute("aria-describedby", `${text.id}-note`);
    if (segField) card.append(segField);
    card.append(row);
    overlay.appendChild(card);
    open(confirmDialog.host());
    // The text, selected: a rename usually replaces the name rather than
    // editing it, and a caret at position 0 makes you clear it by hand first.
    input.focus();
    input.select();
  });
}

//: How a dialog built in a script opens and ends: over the page with the keyboard its own, then once only, by a button,
//: Escape or the backdrop, with the focus back where it was. `done` gets the answer, `leave` is what Escape and the
//: backdrop answer, and `keys(event)` sees each key first and returns true for one it dealt with.
//: Captured, so a shortcut elsewhere cannot fire underneath the dialog.
function dialogLife(overlay, done = () => {}, { leave, keys = () => false } = {}) {
  const returnFocus = document.activeElement;
  let ended = false;
  const close = (answer) => {
    if (ended) return;
    ended = true;
    document.removeEventListener("keydown", onKey, true);
    overlay.remove();
    returnFocus?.focus?.();
    done(answer);
  };
  const onKey = (event) => {
    if (keys(event) || event.key !== "Escape") return;
    event.preventDefault();
    event.stopPropagation();
    close(leave);
  };
  const open = (host = document.body) => {
    wireBackdropClose(overlay, () => close(leave));
    document.addEventListener("keydown", onKey, true);
    host.appendChild(overlay);
  };
  return { close, open };
}

//: Shared by every overlay's backdrop-click-to-close.  Reported directly: "when I try to highlight text in text boxes in popup displays, the popup often just closes." `click` fires wherever the mouse went *up*, not where it went down, so starting a text selection inside the card and releasing outside it (a completely normal way to select the last word or two) fires a click whose target is the backdrop, which every one of these listeners used to read as "the backdrop was clicked" and close on. Recording where the *mousedown* started tells the two apart: a real backdrop click starts and ends on the backdrop; a selection drag starts inside the card. `alsoBackdrop` is a selector for elements that *look* like empty space even though they are not the overlay itself, a full-width layout column whose own box extends well past the thing it is centring.  Reported: "I cant click off the documents or images to close the lightbox and the close button doesnt work all the time." Measured with the viewer open on a 1440x900 window: `.lightbox-column` is **1396px wide and 134px tall**, so the whole horizontal band either side of the picture belongs to the column, not the backdrop. The four screen edges did close it, which is why this reads as intermittent rather than broken: whether a click "off the image" works depends on whether it landed above or beside it.  The elements named by the caller are the ones with no content of their own. `e.target === el` still has to hold for each: a click that lands on the picture, the caption, a button or any other real child is a click on that child, and closes nothing.
function wireBackdropClose(overlay, close, alsoBackdrop = "") {
  const isBackdrop = (target) =>
    target === overlay || (alsoBackdrop && target instanceof Element && target.matches(alsoBackdrop));
  let downOnBackdrop = false;
  overlay._backdropWired = true;
  overlay.addEventListener("mousedown", (e) => {
    downOnBackdrop = isBackdrop(e.target);
  });
  overlay.addEventListener("click", (e) => {
    if (isBackdrop(e.target) && downOnBackdrop) close();
  });
}
