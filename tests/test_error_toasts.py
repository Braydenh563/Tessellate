"""An error toast is for a fault, and only a fault (the owner's end-to-end pass,
INBOX 648 and its sweep: about a hundred calls showed the red style and
"Report this" for a normal situation, so a person pressing Dictate without the
voice add-on, Compress on an empty chat or Add on an empty reminder thought the
app was broken; the classification table is
docs/roadmap/archive/agent-remaining/toasts-1006.md).

The rule, enforced here because nothing else can see it:

- `toast(message, true)` is the red toast with "Report this", which mails the
  owner a support bundle. It is for a real fault: a failed request, a network
  error, an exception. A failed request that the server refused with a 4xx is
  shown plain at run time by the helper itself (`toast.refused`), so the many
  `toast(error.message, true)` catch blocks need no per-site edit.
- `toast(message, "info")` is the plain toast for a situation the app expects:
  a check on what the person entered or picked, an empty state, an add-on or
  model that is off, a limit set on purpose, a capability the browser lacks.
  It never carries "Report this" and it ignores "mute notifications", because
  it answers something the person just pressed.

So a call that passes `true` with a message of its own (a literal, not a
failed request's `.message`) must be listed in `FAULTS` below with the reason
it is a fault. Adding a new one without a reason fails; the usual right answer
is `"info"`.
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"

#: Calls whose message is an expected situation: each must be an "info" toast.
#: Keyed by file, then the first argument's source text (whitespace folded).
EXPECTED = {
    'ai-tools.js': [
    ],
    'app.js': [
    ],
    'ask-history.js': [
        '"That question is no longer in your history."',
    ],
    'attachment-actions.js': [
        '`Describing a file needs the local AI. ${AI_OFFLINE_HINT}.`',
    ],
    'capture-ask-late.js': [
        '"Reading is paused in Settings, What it knows about you."',
    ],
    'capture-ask-more.js': [
        'voiceLine("failed", "read the clipboard") + " That part of the template is empty."',
    ],
    'companion-menu.js': [
        '"Give the companion a name first."',
        '`You can keep ${NMB_PRESET_MAX} saved companions: delete one first.`',
    ],
    'categories-panel.js': [
        '"Name the new category first."',
        '"Tick the notes to move first."',
    ],
    'chat-turn-after.js': [
        # `askSkillInputs` moved here from chat-turn.js (its line cap, L-chat-831); the same toast.
        '`“${skill.name}” needs ${item.label || item.name}.`',
        '"The model returned nothing that time. Try again."',
    ],
    'web-panel.js': [
        '"Turn on Web search first, reading a page needs it."',
    ],
    'documents-code-format.js': [
        '"Formatting is for code documents."',
        '"Select the lines to format first."',
        'refusal',
        '"The text changed while it was being checked. Format again."',
        'result.error',
    ],
    'documents-code-emmet.js': [
        '`Emmet cannot read “${abbr}” as an abbreviation.`',
    ],
    'documents-code.js': [
        '"That fix no longer applies: the text has changed since it was offered."',
    ],
    'documents-prose-suggest.js': [
        '"Save the document first."',
    ],
    'documents-prose-fill.js': [
        '"This window has no speech voices to read with."',
    ],
    'documents-prose-grammar.js': [
        '"That text has changed since it was checked."',
    ],
    'graph-popup-more.js': [
        '`That ${isDocument ? "document" : "note"} is not on the graph right now: a filter or the view may be hiding it.`',
    ],
    'graph-minimap.js': [
        '"Nothing to export yet."',
    ],
    'whiteboard-render.js': [
        '"Drop a note from the Library onto the board. That was not a note."',
    ],
    'documents-embeds.js': [
        '`Nothing called “${name}” yet.`',
    ],
    'documents-history.js': [
        '"Open a document first."',
    ],
    'documents.js': [
        '`${what} is not available here.`',
    ],
    'documents-focus.js': [
        '"Full screen is not available in this window."',
    ],
    'documents-commands.js': [
        '"That section cannot go inside itself."',
    ],
    'documents-prose-check.js': [
        '"That text has changed, so the list was refreshed."',
        '"Nothing left to fix."',
    ],
    'documents-blockref.js': [
        '"Give the document a title first. A block link is named after it."',
        '"Put the cursor in a paragraph first."',
        '"That block is not in this document any more."',
    ],
    'documents-suggest.js': [
        '"Save the document first."',
        '(body && body.message) || "No other wordings came back for that one."',
        '"Nothing to discuss yet."',
        '"Nothing to check yet."',
    ],
    'documents-dictionary.js': [
        '"One word at a time: letters, with an apostrophe or hyphen inside."',
        '"No words found in that file. One word per line."',
        '"The dictionary is empty, so there is nothing to export."',
    ],
    'library-render.js': [
        '"A note can\'t be linked to itself."',
    ],
    'library-ocr-actions.js': [
        '"There is nothing to ask about yet. Read the page first."',
        '"There is nothing to save yet."',
    ],
    'library.js': [
        'updated.message || (image._isImage ? "No description was written. Check that a vision model is running in Settings, Models." : "No description was written. Check a model is running in Settings, Models.")',
    ],
    'library-bookmark-page.js': [
        '"A bookmark needs an address."',
    ],
    'lightbox-actions.js': [
        '"Nothing in the Library gallery yet, upload one from Library → Files & Images first."',
    ],
    'media.js': [
        '"This browser has no text-to-speech voices."',
    ],
    'note-edit-panels.js': [
        '"A note needs some text. To remove it, use Move to bin in its menu."',
    ],
    'note-panels.js': [
        'draftFirst ? "A draft can\'t be linked to a saved note. Save the draft first." : "A saved note can\'t be linked to a draft. Save the draft first."',
    ],
    'pick-row.js': [
        'shape.full || "That\'s as many as one message can carry."',
    ],
    'settings-controls.js': [
        '"No skills found in that file."',
        '"No personas found in that file."',
        '"Restart isn\'t available in this version. Close and reopen Tessellate yourself."',
    ],
    'settings-controls-appearance.js': [
        '"Nothing to copy: the filters above are hiding every record."',
    ],
    'settings-controls-about.js': [
        '"Pick a model for search by meaning first, for example nomic-embed-text."',
    ],
    'settings-models.js': [
        'voiceLine("failed", "copy it from here")',
        '`${state.installed} is in use for ${state.roles.join(" and ")}. Choose another model there first.`',
    ],
    'settings-packages.js': [
        'body.running ? busy : "Nothing here is installed yet."',
        'body.running ? busy : extra.unavailable',
        'busy',
    ],
    'quick-note.js': [
        'voiceLine("failed", "read the clipboard here", "paste into Capture instead")',
        '"There is no text on the clipboard to save."',
    ],
    'settings-looks.js': [
        '"Give the look a name first."',
        '`You can keep ${MAX_CUSTOM_THEMES} saved looks: delete one first.`',
    ],
    'gesture-kit.js': [
        '"An empty answer isn\'t a correction: delete the message instead."',
        '"Microphone access was blocked. Allow it in your browser."',
    ],
    'skills-boot.js': [  # with batchSelection, L-general-153
        '"Tick some notes first."',
    ],
    'suggestions-inbox.js': [
        '"Marked what I could. Atlas isn\'t running, so no reasons could be written yet."',
        '"Atlas isn\'t running, so no reasons could be guessed."',
    ],
    'tag-manager.js': [
        '"Type a tag to add, or tick one to remove."',
    ],
    'usage-ledger.js': [
        'voiceLine("failed", "copy here", "select the command and copy it")',
    ],
    'whiteboard-interchange.js': [
        '"That SVG was not exported from a board here, so it has no board inside it. Insert it as a picture instead."',
    ],
    'whiteboard-library.js': [
        "`That file is too large to be a library (${mb} MB at most).`",
        '"That file is not a Tessellate library."',
    ],
    'whiteboard-map-marks.js': [
        '"That time has gone: pick a later due date for a reminder."',
    ],
    'whiteboard-map-notes.js': [
        '"That topic\'s link is not a web address."',
    ],
    'whiteboard-map-strip.js': [
        '"That file is not a picture."',
    ],
    'whiteboard-map-record.js': [
        '`That branch has ${nounCount(subtree.length, "topic")}: copying stops at ${WB_MAP_COPY_MAX}.`',
    ],
    #: The cross-link commands moved on (L624), folded into whiteboard-map-stamps.js (L-general-111).
    'whiteboard-map-stamps.js': [
        '`“${wbMapLabel(source)}” is already under “${wbMapLabel(target)}”: turn the cross-link around first.`',
    ],
    'whiteboard-map.js': [
        '"A summary covers topics side by side under one parent."',
    ],
    'whiteboard-comments.js': [
        '`A thread holds ${WB_COMMENTS_MAX} comments. Delete one first.`',
    ],
    'whiteboard-present.js': [
        '"There is nothing in the outline to build."',
    ],
    'whiteboard-export.js': [
        '"That file is empty."',
        '`That outline is ${content.length.toLocaleString()} characters: the limit is ${WB_MAX_IMPORT_CHARS.toLocaleString()}.`',
    ],
    'whiteboard-paint.js': [
        '"The default board keeps the theme\'s look. Make a board of your own to give it one."',
    ],
    'whiteboard-menus.js': [
        '"The default board cannot change kind. Make a new board to start a mind map."',
    ],
    'whiteboard.js': [
        '"Drop an outline to import it: OPML, FreeMind, XMind, Markdown or plain text."',
    ],
}

#: Rule 4 (2026-10-10): situations the app expects, moved here from FAULTS.
EXPECTED_RULE4 = {'settings-wiring.js': ['body.warning'], 'attachment-actions.js': ['"That upload is no longer in the Library; it may have been deleted."',
        '"That file is no longer in the Library; it may have been deleted."'], 'documents-code-format.js': ['"Formatting needs the code editor, which has not loaded."'], 'whiteboard-library.js': ['"That icon is not in the library\'s set."'], 'documents-suggest.js': ['"The chat isn\'t available right now. Reload the page and try again."'], 'documents-prose-fill.js': ['`Reading stopped: ${said[event.error] || "the voice did not answer"}.`', '"Reading stopped: the voice did not answer."']}
for _name, _messages in EXPECTED_RULE4.items():
    EXPECTED.setdefault(_name, []).extend(_messages)

#: Calls that keep the error style with a literal message, with why each is a
#: fault. Anything that passes `true` and is not a failed request's own
#: `.message` has to appear here.
FAULTS = {
    'documents-refs-menu.js': {'"Sources could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch'},
    'lazy-back.js': {'"Part of the app did not load."': 'a file still fails to load with the server answering: missing from the install'},
    'theme-boot.js': {
        '"That palette could not load."': 'the palettes file failed to load: missing from the install or a broken fetch',
    },
    'timeline-detail.js': {
        'voiceLine("failed", "open that note")': 'a note the strip had just listed could not be read; the one on screen stays, and it offers Try again',
    },
    "captions.js": {
        "message": "the captions helper never started or stopped, so words that were heard could not be read",
    },
    'meetings-recordings-more.js': {
        'voiceLine("failed", "read that transcript")': 'the transcript was made and its read was refused or failed',
    },
    'diagram-embed.js': {
        '"The part that saves files could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'sketch-host.js': {
        '"The part that saves files could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'mermaid-figure-menu.js': {
        '"The part that saves files could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'whiteboard-map-more.js': {
        '"The part that saves files could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'ask-chart.js': {
        '"The part that saves files could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'navigation.js': {
        '"The part that saves files could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'table-block.js': {
        '"The part that saves files could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'citation-peek.js': {
        'voiceLine("failed", "load the Library")': "the list of uploads was not read, so a file's absence is unknown",
    },
    'mention.js': {
        '"Your contacts could not be read. Try again."': 'the contacts request failed',
    },
    'dash-hero.js': {
        'voiceLine("failed", "write a new greeting", "the old one stays")': 'the greeting request failed',
        '"The clock\'s look was not saved. Try again."': 'the preferences write failed',
        '"The dashboard greeting was not saved. Try again."': 'the preferences write failed',
    },
    'graph-popup-more.js': {
        'voiceLine("failed", "load the similar notes")': "the read of a note's nearest notes by meaning failed (a server error, not an empty result)",
    },
    'goals-view.js': {
        'voiceLine("failed", "load that history")': "the read of a repeating list's past periods failed (L-chat-303)",
    },
    'shared-intake.js': {
        'voiceLine("failed", "take the shared image", "share it again")': 'the share target\'s cached files could not be read back or uploaded',
    },
    'whiteboard-format.js': {
        'err?.message || "The picture could not be saved to the Library."': 'the Save to Library request failed (the server gave no message)',
    },
    'kept-numbers.js': {
        'voiceLine("failed", "read the numbers in your notes")': 'the numbers request failed',
    },
    'entity-page.js': {
        'voiceLine("failed", "load the people and things in your notes")': 'the entities request failed',
    },
    'media.js': {
        'voiceLine("failed", "open the sketch pad")': 'the pad\'s lazy script or stylesheet failed to load: a broken asset',
    },
    'statistics.js': {
        'voiceLine("failed", "open that")': 'opening what a chart point or tile counts failed',
        'voiceLine("failed", "read the rest")': 'the next fifty rows of a counted list failed to load',
    },
    'statistics-ask.js': {
        'voiceLine("failed", "answer that")': 'the Statistics Ask request failed',
    },
    'skills.js': {
        '"The Word writer could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
        '"The print dialog could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'app.js': {
        '"Part of the app did not load."': 'a file of the app threw while loading, so its control is dead',
        '"Can\'t reach the Tessellate server. Is it running?"': 'network failure: the server cannot be reached',
    },
    'chat-turn.js': {
        'voiceLine("failed", "delete that message")': 'delete request failed',
        '"The picture could not be added to the Library."': "the request filing a chat picture failed (a server error); Try again repeats it",
    },
    'chat-turn-after.js': {
        'voiceLine("failed", "save this chat turn")': 'saving a chat turn failed after the model answered: lost data',
    },
    'chat-undo.js': {
        'voiceLine("failed", "delete this chat")': 'delete request failed',
    },
    'whiteboard-pdf.js': {
        'voiceLine("failed", "open that file")': 'reading the Library\'s list to open a linked file failed; it offers Try again',
    },
    'documents-code-emmet.js': {
        '"Emmet could not be loaded, so nothing was wrapped."': 'the Emmet module failed to load: a broken asset',
    },
    'documents-code.js': {
        '"The formatter could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'documents-history.js': {
        'voiceLine("failed", "open that version")': 'fetching a saved version failed',
    },
    'documents-export-ops.js': {
        'voiceLine("failed", "open that document", "the one on screen is unchanged")': 'fetching a document failed (audit 1028 D35); the editor keeps the one it had',
        '"Replace in every document could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
        '"The export could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'compare-notes.js': {
        '"Those two notes could not be compared."': 'a note could not be read, or a lazy script failed to load',
    },
    'web-copy.js': {
        '"The web page could not be made."': 'a lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'print-lists.js': {
        '"The print dialog could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
        '"The reminders could not be read."': 'the reminders request failed',
    },
    'manual.js': {
        '"The print dialog could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'documents-export.js': {
        '"The print dialog could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
        '"The Word writer could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'documents-md-actions.js': {
        'voiceLine("failed", "upload that picture", "add its address by hand")': 'the picture upload to the media store failed (audit 1028 U10)',
    },
    'documents-wiring.js': {
        '"The code panel could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'documents-ai-edit.js': {
        '"The history could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
        '"The Atlas panel could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'documents-check-ai.js': {
        '"The dictionary could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'documents-cm-load.js': {
        '"The PHP highlighter could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'documents-links-panels.js': {
        '"The links panel could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'documents-cite.js': {
        '"The form could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'documents-block-ids.js': {
        '"The block references could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'documents-suggest-panel.js': {
        '"The suggestions could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
    },
    'graph-canvas-pointer.js': {
        '"The moved notes were not pinned where you left them."': 'the pin save after a group drag failed: the places shown are not the places kept',
    },
    'graph-canvas-select.js': {
        '"The pins were not saved."': 'the selection bar\'s Pin or Unpin write failed: the pins shown are not the pins kept',
        '"Those notes could not be tagged."': 'every note refused the tag: none of the picked notes carries it',
        '"Those notes could not be linked."': 'every Link to one write failed: the map shows no new link and none was made',
    },
    'graph-canvas-regions.js': {
        '`The topics were not changed: ${e?.message || e}`': 'a topic merge, removal or reset request failed: the grouping shown is not the grouping kept',
    },
    'library-contents-more.js': {
        '`The topic was not renamed: ${e?.message || e}.`': 'the rename request failed: the name shown is not the name kept',
    },
    'library-create-skills.js': {
        '`${nounCount(failed, "item")} couldn\'t be restored.`': 'a bulk restore partly failed',
        '`${nounCount(failed, "item")} couldn\'t be deleted.`': 'a bulk delete partly failed',
    },
    'library-docs-images.js': {
        '`${nounCount(failed, "document")} couldn\'t be moved to the bin.`': 'a bulk delete partly failed',
    },
    'library-ocr-actions.js': {
        'words': 'a read that failed after its file was closed',
    },
    'library-ocr-regions.js': {
        '"That region couldn\'t be cut out of the page."': 'cutting the region out of the page image failed',
    },
    'library-selectbars.js': {
        '`${nounCount(failed, "board")} couldn\'t be deleted.`': 'a bulk delete partly failed',
        '`${nounCount(failed, "bookmark")} couldn\'t be deleted.`': 'a bulk delete partly failed',
    },
    'lightbox-view.js': {
        'voiceLine("failed", "save that file")': 'saving the file failed',
    },
    'lightbox-actions.js': {
        'voiceLine("failed", "load the Library gallery")': 'loading the gallery failed',
    },
    'gesture-kit.js': {
        'voiceLine("failed", "read this note")': 'reading a note failed',
    },
    'note-properties.js': {
        'voiceLine("failed", "read this note\'s properties")': "reading a note's properties failed",
    },
    'settings-controls.js': {
        '"The last review was not cleared. Try again."': 'the clear-review request failed',
        '(status && status.textContent) || voiceLine("failed", "apply the update")': "the update step failed; the text is the step's own error",
        'status.textContent || voiceLine("failed", "install that version")': "the install step failed; the text is the step's own error",
        'wentAway ? "The app hasn\'t come back yet. Start it again by hand." : "The app didn\'t restart. Close and reopen it by hand."': "the restart did not happen or the app did not return; Try again restarts it",
    },
    'settings-controls-appearance.js': {
        '"Your own palette could not load."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
        'voiceLine("failed", "reset those settings")': 'resetting settings failed',
    },
    'settings-health.js': {
        'voiceLine("failed", "save that setting")': 'saving a setting failed',
        'voiceLine("failed", "reset that setting")': 'resetting a setting failed',
    },
    'reminder-triage.js': {
        'voiceLine("failed", "load your reminders")': 'the reminders request failed before clearing the done ones',
        "voiceLine(\"failed\", `delete ${left.length} of the reminders`)": 'a bulk delete partly failed',
        "voiceLine(\"failed\", `bring back ${left.length} of the reminders`)": 'a bulk restore partly failed',
    },
    'update-dialogs.js': {
        'text.textContent || voiceLine("failed", "apply the update")': "the update step failed; the text is the step's own error",
    },
    'whiteboard-textedit.js': {
        'voiceLine("failed", "undo that")': 'undo threw an exception',
        'voiceLine("failed", "redo that")': 'redo threw an exception',
    },
    #: A bulk delete (selection or Clear) is one request that can fail whole (L-whiteboard-108).
    'whiteboard-items.js': {
        'voiceLine("failed", "delete that")': 'the bulk delete request failed (it offers Try again)',
    },
    'whiteboard-export.js': {
        '"The part that saves files could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
        '"The export dialog could not be loaded."': 'the lazy script failed to load: a file missing from the install or a broken fetch',
        'voiceLine("failed", "read that file")': 'reading the chosen file threw',
    },
    'whiteboard-undo.js': {
        'voiceLine("failed", "delete that")': 'the delete request failed (it offers Try again)',
    },
    #: Moved with the board list, item saves and the drag out of whiteboard.js (L634).
    'whiteboard-boards.js': {
        'voiceLine("failed", "add that note to the board", why)': 'creating the node on the server failed',
    },
    'whiteboard-items-drag.js': {
        'voiceLine("failed", "save the move", "the item went back where it was")': "the move's save request failed (offline or the item is gone); it offers Reload the board",
    },
    'whiteboard-drag.js': {
        'voiceLine("failed", "save the move", "the item went back where it was")': "the move's save request failed (offline or the item is gone); it offers Reload the board",
    },
}

#: Calls whose second argument is computed. Each is pinned to what it computes.
DYNAMIC = {
    "status.js": {"isError"},  # agentActivityNotice and toast(): passes the caller's flag through
    "sketch-host.js": {"isError"},  # the sketch pad's host toast: passes the pad's flag through (a failed save is red)
    "status-settings.js": {"error.status !== 409"},  # a 409 (it is already under way) is plain
    #: A failed request is red; the server's own refusal (started or removed false) is a plain notice.
    "settings-packages.js": {'result.failed ? true : result.started ? false : "info"', 'result.failed ? true : result.removed ? false : "info"'},
    "suggestions-inbox.js": {"linked < sure.length"},  # a partial link run
    #: The re-read's closing line (L-general-129): "no model" is a plain notice, a done job no flag.
    "lightbox-actions.js": {'result.outcome === "no_model" ? "info" : false'},
    "whiteboard-clipboard.js": {"Boolean(left)"},  # a clear that left items behind
}


def _calls(src: str):
    """(line, [argument source, ...]) for every `toast(` call, parens balanced,
    strings and template literals skipped."""
    out = []
    for m in re.finditer(r"(?<![\w.$])toast\(", src):
        if src[max(0, m.start() - 9) : m.start()] == "function ":
            continue
        i, depth, cur, args, n = m.end(), 1, m.end(), [], len(src)
        while i < n and depth:
            c = src[i]
            if c in "'\"":
                q = c
                i += 1
                while i < n and src[i] != q:
                    i += 2 if src[i] == "\\" else 1
            elif c == "`":
                i += 1
                tdepth = 0
                while i < n:
                    if src[i] == "\\":
                        i += 2
                        continue
                    if src[i] == "`" and tdepth == 0:
                        break
                    if src[i : i + 2] == "${":
                        tdepth += 1
                        i += 2
                        continue
                    if src[i] == "}" and tdepth:
                        tdepth -= 1
                    i += 1
            elif c in "([{":
                depth += 1
            elif c in ")]}":
                depth -= 1
                if depth == 0:
                    args.append(src[cur:i])
                    break
            elif c == "," and depth == 1:
                args.append(src[cur:i])
                cur = i + 1
            i += 1
        args = [re.sub(r"\s+", " ", a).strip() for a in args]
        out.append((src.count("\n", 0, m.start()) + 1, args))
    return out


#: A failure said through the app's voice (decision 55, `voiceLine("failed", ...)`)
#: is read as the sentence it makes, so FAULTS and EXPECTED keep naming the words.
_VOICED = re.compile(r'voiceLine\("failed", (["`])(.*?)\1(?:, (.+?))?\)')


def _said(text: str) -> str:
    def plain(m):
        if m.group(3):
            return f"`Couldn't {m.group(2)}: ${{{m.group(3)}}}`"
        return f"{m.group(1)}Couldn't {m.group(2)}.{m.group(1)}"

    return _VOICED.sub(plain, text)


def _all_calls():
    for path in sorted(JS.glob("*.js")):
        for line, args in _calls(path.read_text(encoding="utf-8")):
            known = set(FAULTS.get(path.name, {})) | set(EXPECTED.get(path.name, ()))
            #: Only a sentence the tables already name is read back; a voiced failure they never listed stays as written.
            yield path.name, line, [_said(a) if _said(a) in known else a for a in args]


def _flag(args):
    return args[1] if len(args) > 1 else ""


def test_expected_situations_are_plain_toasts():
    seen = {name: set() for name in EXPECTED}
    for name, line, args in _all_calls():
        if name in EXPECTED and args and args[0] in EXPECTED[name]:
            seen[name].add(args[0])
            assert _flag(args) == '"info"', (
                f"{name}:{line} {args[0][:60]}: an expected situation must be "
                'toast(message, "info"), not the red error toast with Report this'
            )
    for name, messages in EXPECTED.items():
        missing = set(messages) - seen[name]
        assert not missing, f"{name}: stale entry in EXPECTED (renamed or removed): {sorted(missing)[:3]}"


def test_a_red_toast_with_its_own_message_names_its_fault():
    """The only `true` calls that need no entry are a failed request's own
    message (`error.message`, `err.message`, `e.message`): those are faults, and
    a 4xx refusal among them is shown plain by the helper."""
    unlisted = []
    for name, line, args in _all_calls():
        flag = _flag(args)
        if flag != "true":
            continue
        message = args[0]
        if re.search(r"\b(?:e|err|error)\.message\b", message):
            continue
        if message in FAULTS.get(name, {}):
            continue
        unlisted.append(f"{name}:{line} {message[:70]}")
    assert not unlisted, (
        "an error toast (red, with Report this) is for a fault only. If this is a "
        'situation the app expects (an entry check, an empty state, an add-on that is '
        'off), use toast(message, "info"). If it really is a fault, add it to FAULTS '
        "in this file with the reason:\n  " + "\n  ".join(unlisted)
    )


def test_every_fault_entry_still_exists_and_has_a_reason():
    live = {(n, a[0]) for n, _l, a in _all_calls() if _flag(a) == "true"}
    for name, entries in FAULTS.items():
        for message, reason in entries.items():
            assert reason.strip(), f"{name}: {message[:50]} has no reason"
            assert (name, message) in live, f"{name}: stale FAULTS entry {message[:60]}"


def test_a_computed_flag_is_one_of_the_known_ones():
    for name, line, args in _all_calls():
        flag = _flag(args)
        if flag in ("", "true", "false", '"info"') or flag.startswith("{"):
            continue
        assert flag in DYNAMIC.get(name, set()), (
            f"{name}:{line}: toast(..., {flag[:60]}) computes its error flag; "
            "list it in DYNAMIC with why, or make it a plain info toast"
        )


def test_report_this_has_one_home_and_the_helper_gates_it():
    homes = [p.name for p in JS.glob("*.js") if '"Report this"' in p.read_text(encoding="utf-8")]
    assert homes == ["status.js"], homes
    status = frontend_text("status.js")
    body = status[status.index("function toast(") : status.index("\n}\n", status.index("function toast(")) + 3]
    # "info" and a refused (4xx) message both downgrade to a plain, mute-proof toast
    # before the error branch that adds the button.
    assert 'isError === "info"' in body and "toast.refused" in body
    assert body.index("toast.refused") < body.index('"Report this"')
    assert "toast.refused = new Set();" in status
    app = (JS / "app.js").read_text(encoding="utf-8")
    assert "if (response.status < 500) toast.refused.add(errMsg);" in app


# --- Rule 4: an error explains and offers (WORLD_CLASS_PLAN 28.1) -----------

#: Literal faults whose one action is the default, Open the logs (Settings,
#: Logs, where the why is written), because no retry or alternative fits the
#: call site yet. A ratchet: it only shrinks. Every other literal fault passes
#: `{ action: [label, fn] }` of its own.
LOGS_ACTION_CAP = 0


def test_every_error_toast_offers_one_action():
    status = frontend_text("status.js")
    body = status[status.index("function toast(") : status.index("\n}\n", status.index("function toast(")) + 3]
    assert 'action || ["Open the logs", () => openSettingsModal("logs")]' in body, (
        "an error toast without a caller's action must get Open the logs"
    )
    assert body.index("toastActionButton(note, label") < body.index('"Report this"')


def test_a_literal_fault_carries_its_own_action_or_is_counted():
    defaulted = []
    for name, line, args in _all_calls():
        if _flag(args) != "true" or re.search(r"\b(?:e|err|error)\.message\b", args[0]):
            continue
        if len(args) > 2 and re.search(r"\b(?:action|retry):", args[2]):
            continue
        defaulted.append(f"{name}:{line}")
    assert len(defaulted) <= LOGS_ACTION_CAP, (
        f"{len(defaulted)} literal error toasts fall back to Open the logs (cap {LOGS_ACTION_CAP}): "
        "give the new one { action: [\"Try again\", fn] } or an alternative:\n  " + "\n  ".join(defaulted)
    )


def test_api_retries_a_network_failure_of_a_read_before_saying_so():
    app = (JS / "app.js").read_text(encoding="utf-8")
    body = app[app.index("async function api(") : app.index("\napi.retries = 0;")]
    assert "attempt < 2 && networkErr instanceof TypeError" in body
    assert "/^(GET|HEAD)$/.test(fetchOptions.method" in body, "a write must never be resent"
    assert "api.retries++" in body


def test_toast_retry_is_the_try_again_action():
    """L633: `{ retry: fn }` is `{ action: ["Try again", fn] }` for a failed read or reload;
    an explicit action wins, and a plain toast ignores it."""
    status = frontend_text("status.js")
    body = status[status.index("function toast(") : status.index("\n}\n", status.index("function toast(")) + 3]
    assert 'retry, action = retry && ["Try again", retry] }' in body


def test_retry_sites_are_reads_or_reloads():
    """A retry re-runs the call: never beside a write (POST, PUT, PATCH, DELETE) in the same try."""
    found = 0
    for name, line, args in _all_calls():
        if len(args) > 2 and re.search(r"\bretry:", args[2]):
            found += 1
            lines = (JS / name).read_text(encoding="utf-8").split("\n")
            window = "\n".join(lines[max(0, line - 12) : line])
            tail = window[window.rfind("try {") :] if "try {" in window else window
            #: reminder-triage.js's Clear completed retries only the rows that failed (`left`), never the whole batch.
            if name == "reminder-triage.js":
                continue
            assert not re.search(r'method: "(POST|PUT|PATCH|DELETE)"', tail), f"{name}:{line}: a retry beside a write"
    assert found >= 7, found
