# How the app's things work together (22 December 2026)

One row per pair. "works", "half" (what stops short) or "missing". **m** = measured in the running
app (one of each thing seeded, notes box, 1440 px); every other row is read in the code at file:line.
"Fixed" names the commit's CHANGELOG line, "row" a LEDGER row. Paths are under `frontend/js/` unless they
start with `src/`.

## 1. The / menu: does the row use the real thing?

| Row | State | What it does | Outcome |
|---|---|---|---|
| Contact | half **m** | pastes a template (capture-ask.js:405) | w-mention-1222 |
| Meeting | missing **m** | only "Insert this template" (capture-ask.js:397); `openNewMeeting` (meetings.js:137) is not offered | |
| Reminder | half **m** | documents only (editor.js `remind`); a note's / menu has no row | |
| Goal | missing **m** | no row | |
| Recording | missing **m** | no row | |
| Sketch | missing **m** | no row in a note | |
| Bookmark | works **m** | the picker (editor.js:235) | |
| Board or map | works | the picker (editor.js:248) | |
| Document | works **m** | embed, link and file rows | |
| Image | half **m** | the computer's file dialog only (documents-md-actions.js:180); never pictures already in the Library | |
| File attachment | half | opens the mixed `[[` list (editor.js:631) | |
| Saved search | half | writes the made-up name "Reading list" (editor.js:612) | |
| Notes table | half | writes `type: Book` whatever types exist (editor.js:611) | |
| Link card, link button, Ctrl+K | half | `[link text](https://)` (documents-md-actions.js:306, editor-selection-bar.js:135) | |
| Flowchart | half | pastes a sample; `chooseDiagram` exists (documents-mermaid.js:645) | |

## 2. `[[`, `![[` and @

| Thing | State | Evidence | Outcome |
|---|---|---|---|
| Note, document, code file, board, map | works **m** | editor.js:970 `editorLinkMatches` | |
| Meeting | half **m** | listed, as "note" with a note's icon | |
| Goal, reminder, bookmark, recording | missing **m** | a name that exists gives nothing | |
| Contact | missing in `[[` **m**; @ has people | editor-selection-bar.js:638 | w-mention-1222 |
| File, image | half | listed, but picked after `![[` leaves the `!` | |
| Nothing matches | half | "No match", and the typed words go nowhere (editor.js:1160) | |
| Private note | works | left out (`!e.is_private`) | |

## 3. Pickers: do they list every kind the reader expects?

| Picker | State | Lacks | Outcome |
|---|---|---|---|
| The one picker (`LIBRARY_PICK_SOURCES`, selection.js:272) | half | meeting, reminder, goal, recording, contact, chat | |
| Map reference (whiteboard-map-record.js:590) | half | board and map, uploads, contact | |
| Board "Link..." (whiteboard-comments.js:105) | half | bookmark, board, map, contact, meeting, reminder | |
| Chat attach (chat-attach.js:500) | half | whiteboard, bookmark, meeting, contact, recording | |
| Comment attach (documents-comments.js:413, whiteboard-comments.js:356) | half | files, images | |
| Cite (documents-prose-fill.js:388) | half | bookmark, document | |
| Contact's notes, link two notes (selection.js:211) | half | notes only | |
| Reminder "about" (reminder-edit.js:44) | missing | the sheet never says what the reminder is about | |
| Goal's links (goals-view.js:45) | missing | no picker; links are made from the note | |

## 4. A name you can press, everywhere it shows

| Place | State | Evidence | Outcome |
|---|---|---|---|
| Reminder row to its note, document, board | works | shell-reminders.js:1262, 1360 | |
| Goal row to its notes | works | goals-view.js:236 | |
| Note's chips, Referenced by; document backlinks; map nodes | works | note-panels.js:240, documents-backlinks.js:63, whiteboard-map-link.js:260 | |
| Search results, Find anything | works | search.js:97 | |
| Dashboard reminder rows | half | open the tab, not the reminder (dashboard-cards.js:560) | |
| Dashboard goal rows | half | open the list (dashboard-cards.js:595) | |
| Dashboard activity | half | only notes and documents open (dashboard-activity.js:117) | |
| Timeline reminder, goal | half | tab or list only (timeline-detail.js:47, 72; timeline-calendar.js:681) | |
| Due reminder notice | half | opens the tab (notifications.js:201) | |
| Meeting's "Reminder made: Show" | half | opens the tab (meetings.js:311) | |
| Recording to the note it is in | missing | the row never names it (meetings-recordings.js:211) | |
| Meeting's people | missing | plain text (meetings.js:366, entry-card.js:100) | |
| Contact sheet's meetings and reminders | missing | plain text (contacts.js:275) | |
| Tasks group heading (the note or document) | missing | plain heading (tasks-view.js:517) | |
| Library file card to its note | missing | library-cards.js:407 | |
| Entity page reminder | half | opens its note, not itself (entity-page.js:195) | |
| Activity panel history | missing | all text (activity-panel.js:130) | |
| Bin rows | half | a document or reminder must be restored to be read (library-cards.js:449) | |
| Find anything, a template | half | opens Settings in general (search.js:111) | |

## 5. "New": are the words already typed kept?

| Place | State | Evidence | Outcome |
|---|---|---|---|
| A missing `[[link]]`, Create | works | editor-inline-ai.js:52 | |
| Palette, new note and reminder | works | quickadd.js:590 | |
| `[[` with no match | missing | editor.js:1160 | |
| Find anything, nothing matched | missing | search.js:318 | |
| Library search, New | missing | library-create-skills.js:148 | |
| New category, New space from a filtered list | missing | categories-panel.js:895, spaces-find.js:365 | |

## 6. Kept right through its life

Columns: a rename follows | bin and restore | backlinks | search | Timeline | Graph | Atlas with a model | without.
W works, H half, M missing.

| Thing | Rename | Bin | Backlinks | Search | Timeline | Graph | With | Without |
|---|---|---|---|---|---|---|---|---|
| Note | H | W | W | W | W | W | W | W |
| Document, code file | H | W | W | W | W | W | W | W |
| Board | H | W | H | W | W | H | H | W |
| Map | H | W | H | W | W | W | W | W |
| Meeting | H | W | W | W | W | W | W | W |
| Reminder | M | H | M | W | W | M | W | W |
| Task | by its note | W | W | W | W | W | W | W |
| Goal | W | M | M | W | W | M | W | W |
| Bookmark | M | M | M | W | M | M | read | read |
| Recording | M | W | M | W | M | M | list | M |
| Image | M | H | M | W | H | H | read | M |
| File | M | W | H | W | M | W | read | M |
| Chat | W | M | M | W | M | M | W | M |
| Contact | H | M | H | W | M | M | W | W |
| Category | H | M | M | M | - | H | W | W |
| Tag | H | M | M | M | - | W | W | W |
| Space | W | M | M | M | - | M | W | M |
| Skill, persona, template | M | M | M | finder | - | M | read | M |

What the H and M cells are:

- `[[board:12|Title]]` is known to the browser only (notes-list.js:1322); src/tessellate/core/manager_wiki.py:69 has no such form, so a board named that way has no backlink and no graph edge.
- A renamed recording, image or file breaks `![[name]]` (documents-embeds.js:46).
- Merging or deleting a category moves notes only (src/tessellate/core/manager_categories.py:171); documents and uploads keep the old id.
- Renaming, merging or deleting a tag touches notes only (src/tessellate/core/repo/tags.py:177); documents, bookmarks and uploads keep the old word.
- Bookmarks, goals and contacts delete for good (repo/bookmarks.py:248, goals.py:198, repo/contacts.py).
- Purging a note leaves a map's reference node pointing at nothing (manager_purge.py:190).
- Saved searches and ```query blocks keep an old category or tag name.

## 7. Same thing, two looks

| Thing | Where it differs |
|---|---|
| Note icon | `ph:note-pencil` (search.js:40, palette-objects.js:21, shell-reminders.js:1371) or `ph:note` everywhere else |
| Reminder icon | `ph:alarm` (search.js), `ph:bell` (reply-kit.js:78, quickadd.js:604), `ph:bell-simple` (quickadd.js:720) |
| Sketch icon | `ph:palette` (dashboard.js:1012), `ph:scribble-loop` (library.js:199) |
| Pictures | "Images" everywhere, "Photos" in Timeline (timeline.js:299) |
| Palette search | drops contacts, meetings, spaces, saved views and templates that Find anything shows (app-palette.js:45) |

## 8. What contacts lack elsewhere (for w-mention-1222)

Not in the palette's results, the one picker, chat attach, a map's reference node, the Graph or Timeline; a
meeting's people are plain text; the contact sheet's meetings and reminders cannot be pressed; deleting is for good;
a rename leaves the entity's old name.
