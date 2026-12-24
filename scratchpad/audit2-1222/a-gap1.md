# Second audit, team a, gap 1: writing and keeping

Commit audited: aad67701a6c17ce7e868cd57c168fbaafc6ceddd. Fresh data folder, no model, no password reuse, 1440 by 900 Chromium, a new person's eyes first and the code only afterwards for the cause.

## What I expected before looking

Written before the first tab was opened, from what any notes app does:

- New note in one press; Enter starts the next line; a pasted list becomes a list; Ctrl+S saves; nothing typed is ever lost.
- Double-click renames; right-click gives the thing's own actions; middle-click or Ctrl+click opens beside; F2 renames; Delete deletes with an undo.
- Select several, then tag, move, delete, export, print or merge them.
- Drag to reorder, drag into a folder, drop a file anywhere to keep it.
- Folders or something like them, nested; tags that can be renamed, merged and removed everywhere.
- Copy a link to a thing, paste it in another thing, follow it, see what points back.
- Search as I type, search inside one thing, replace, filter by kind and date, keep a search.
- Old versions of anything I wrote, and a bin for anything I deleted.
- Bring in Markdown, Word, HTML, Evernote, Notion, OneNote, Keep, with folders, tags, pictures and dates; take everything out again the same way.
- Print or save as PDF anything I can read; hand one thing to another person as a file.
- The same actions, in the same place, under the same names, for a note, a document, a code file, a picture and a recording.

## Notes

Driven: New note, Capture box (typing, lists, paste, Ctrl+S, unsaved text over a tab change and a reload), the note list (search, sort, rows, cards, tick, shift-range, bulk bar, right-click, double-click, drops), the card's menu. Read: `documents-edit-keys.js`, `documents-save.js`, `file-drop.js`, the list's bulk code. Not reached: real speech, a real model filing.

- [high] [data] Pressing Tab to indent a list item in a note makes an empty "Untitled document" in the Library | repro: Notes, Capture, wait three seconds, type "- one", Enter, "two", Tab; open Library, Documents | measured: `POST /documents` logged with the stack `ensureDocumentExists < markDocDirty < indentDocSelection` and one "Untitled document, 0 words" row; twice, in two notebooks; none with Enter or paste alone | cause: frontend/js/documents-edit-keys.js:144 calls `markDocDirty()` for whichever box was indented, and frontend/js/documents-save.js:25 makes a document when none is open | fix: mark dirty only when the box being indented is the document's own | size: S
- [medium] [missing] A note cannot be printed or saved as a PDF | repro: open a note's menu, Share and export; then Ctrl+K "print"; then Ctrl+P | measured: the menu holds Download .md, Download as Word, Add to a document, Add to a board or map, Expand into a document and two copy links; Ctrl+K offers only "Export a document"; Ctrl+P opens the app's own search | cause: `window.print` is reached only from frontend/js/documents-export.js and the manual | fix: a "Print or save as PDF" item that sends the note through the document's print page | size: S
- [medium] [ux] The notes "Filter" button holds one switch and no filters | repro: Notes, press Filter | measured: one control, "Semantic: match by meaning"; tag, category, date, kind, has a file and favourite can only be typed as `tag:`, `before:` and so on | cause: frontend/index.html, the notes dock's filter menu | fix: put pickers for tag, date, kind and has a file in it that write the same words into the search box | size: M
- [low] [missing] Several ticked notes cannot be joined into one note, printed, sent out as Word or made private together | repro: tick three notes, read the bar and its "…" | measured: category, tags, bin, favourites, publish, archive, property, Write a document, space, Download .md; Merge exists only for pairs Tidy calls duplicates | cause: frontend/js/notes-list bulk bar | fix: add "Merge into one note" (the duplicates merge already joins two) and "Make private" | size: M

## Documents

Driven: new document by every door, title, typing, autosave, tabs, toolbar, single menus in four places, ticking and the bulk bar, tags, category, file drops. Read: `documents-templates.js`, `documents-toolbar.js`, `library-bulk.js`, `library-skills-docs.js`, `routes_library_meta.py`. Not reached: a real Word file with tracked changes.

- [medium] [ux] After "New document" in the Library the page opens with the keyboard on nothing, so the first words typed are lost | repro: Library, Documents, New document, type a title, Enter, type | measured: `document.activeElement` is the body at 16 ms, 452 ms and still at 2,999 ms; "Hello there" typed then left the page at "0 chars, 0 words" | cause: frontend/js/library-skills-docs.js:628 opens the document and focuses nothing | fix: focus the page's text after `openDocument` | size: S
- [medium] [unexpected] "New document" does two different things: the Library asks for a title in a dialog and makes the file, the editor's own New opens a blank page that is made by the first keystroke, and so does the Library's caret beside it | repro: Library, New document; then the "+" over the editor's list | measured: a dialog "Title for the new document, Cancel, Create" against no dialog with the title box focused | cause: frontend/js/library-skills-docs.js:625 (`createDocumentNamed`) against frontend/js/documents-templates.js:429 | fix: use the blank page everywhere and drop the dialog | size: S
- [medium] [bug] A document started from the editor's "+" has no Formatting button, so a person coming from Word sees no toolbar and no way to one | repro: open any document, press "+" over the list, type a title and a line, wait | measured: `#doc-format-show` has class `hidden` 2.5 s after typing, against shown on every opened document; three times | cause: frontend/js/documents-toolbar.js:290 hides it while there is no document and nothing calls it again when frontend/js/documents-templates.js:602 makes one | fix: call `docSyncFormatShow()` once the row exists | size: S
- [medium] [bug] Files dropped on the Library are added but the list in front of you does not change | repro: Library, All, drop a .md file | measured: "Added “second” to your documents."; the header still said "23 items" at 1.5, 3, 4.5 and 6 s, and "24 items" after the refresh button | cause: frontend/js/library-skills-docs.js:585 redraws the Documents list only | fix: redraw All as well when it is the one showing | size: S
- [medium] [unexpected] One document has four different menus, and what you can do depends on where you met it | repro: open the menu of the same document in Library All, Library Documents, the editor's list and the open page | measured: Archive is in two of the four, Duplicate in two, Rename missing from the open page, Remind me, Link to and Ask Atlas in one; the bulk bar and the open page say "Delete" where the rest say "Move to bin" | cause: frontend/js/library-render.js:343, library-docs lists and documents-wiring.js each build their own | fix: build all four from one list of document actions | size: M

## Library, pictures, files, recordings, bookmarks

Driven: dropping three pictures, a PDF, a zip, a video, a sound and a spreadsheet on the Library and on a note; the Upload button; picture menu, viewer, Details, ticking and bulk tags; Import audio; adding a bookmark by its address; Library All after a reload. Read: `file-drop.js`, `routes_files.py`, `routes_library.py`, `index_kinds.py`. Not reached: reading words out of pictures (the package is not installed), speech to text, the web clipper from a real browser bar. Known and skipped: L-general-3329, 3330, 3342 to 3345.

- [high] [missing] A tag, category or property put on a picture, file or document disappears: nothing shows it and nothing finds it | repro: Library, Images, tick two pictures, "…", Tags…, holiday, Apply; type "holiday" in the box above; open a picture, Details; look for "holiday" in Library All; the same with a document and `tag:house` | measured: "Added “holiday” on 2 files." then "0 of 3 images, No images match “holiday”"; `/search?q=holiday`, `tag:holiday` and `#holiday` all 0; `GET /tags` has no holiday; Details lists dimensions, size, added and used in, no tags; the "house" tag says "2 notes" with a third thing tagged | cause: src/tessellate/search/index_kinds.py:48 and :89 index the file type as the tags, src/tessellate/api/routes_library.py `_tags` counts notes, and no card, viewer or page reads `/library/meta` | fix: index the library tags with each kind, count them in `/tags`, and show them as chips on the card, in Details and under a document's title, with the same editor there for one thing | size: M
- [high] [missing] The Library will not keep an ordinary file: a zip, a video, a sound or a spreadsheet dropped on it is refused | repro: Library, drop plan.zip, trip.mp4, talk.wav and sheet.xlsx one by one | measured: "Couldn't import “plan.zip”: Can't read a .zip. This takes documents, spreadsheets, PDFs, and anything that is text."; the same for .mp4 and .wav; .xlsx asks for a package and a restart; the same .mp4 goes in by the Upload button and the same .wav by Recordings, Import audio, and the same .zip as a note's attachment | cause: frontend/js/file-drop.js:13 sends everything that is not a picture or PDF to the document importer | fix: send sound to Recordings, video to the media upload, and anything the importer cannot read to Files as it is, downloadable | size: M
- [medium] [unexpected] "All" and "Everything 35" leave out recordings, bookmarks and files not attached to a note | repro: import talk.wav, add a bookmark, upload trip.mp4, reload, Library, All | measured: `GET /library` gives note 12, document 11, file 2, image 3, tag 7 and no recording or bookmark; Files says "4 files", Recordings "1 recording", Bookmarks "1 bookmark"; searching the same page does find them | cause: src/tessellate/api/routes_library.py:828 adds recordings and links only through the search helpers | fix: list them without a search too, or name the tab for what it holds | size: S
- [medium] [ux] Attaching a sound or video to a note is refused only after the note is saved | repro: Capture, Attach files, choose a zip, an mp4, a wav and a PDF, Save | measured: "4 files will be attached when you save.", then after the save "trip.mp4: '.mp4' can't be attached ... video and audio attachments aren't yet" with a Try again that cannot work | cause: frontend `entry-attach-file-input` has an empty `accept` and the check is only at src/tessellate/api/routes_files.py:166 | fix: say so when the file is chosen; for sound, offer to keep it as a recording linked from the note (the wider wish is WORLD_CLASS_PLAN's audio decision) | size: S
- [medium] [missing] There is no way to group pictures: no album, no folder, and the category and tags that could stand in for one are not shown or filterable | repro: Library, Images; read the bar: search, Kinds, mark, sort | measured: no tag, category, date or note filter; bulk has "Move to category…" with nowhere to see the result | cause: frontend/js/library-docs-images.js filters by kind and mark only | fix: once the tags are shown (above), a tag and category picker in the Images bar | size: S
- [low] [ux] A picture's own menu cannot put it anywhere: only "Copy markdown reference" | repro: Images, a picture's "…" | measured: Copy image, Rate, Flag, Open full size, Copy markdown reference, Rename, Save a copy, Text and description, Copy and arrange, Delete; no "Add to a note", "New note with this", Link to or Remind me, which a document has | cause: frontend/js/library-docs-images.js menu list | fix: reuse the note's "Add to" picker for a picture | size: S
- [low] [unexpected] Undo after dropping several files takes them away one at a time | repro: drop three pictures at once, look at the undo button | measured: "Undo: Added “cat.jpg”", three presses for one drop, while three dropped notes are one step | cause: frontend/js/file-drop.js pushes one undo per file | fix: one undo for the drop | size: S

## Tags, categories and spaces

Drove: making, renaming, colouring and deleting a category; dragging a note on to one; the category menu; the Tags sheet; nested tags; tags typed in Capture, in an edit, by import and by drop; the space menu; the Library inside another space; bulk bars for notes and documents. Read: tagnames.py, capture.py, routes_tags.py, routes_spaces.py, moving.py, batch-more.js. Not reached: a private space with a password, merging two categories with rules on both.
Did what I assumed: drag a note by its grip on to a category (one Undo), right-click on a category, deleting a category asks where its notes go, `tag:uni` finds uni/bio and uni/history.

- [high] [bug] A #tag typed while editing a note is not a tag | repro: Capture "Swam a mile today #fitness", Save, then edit any older note, add " #laterday", Save | measured: the new note gets tags ["fitness", "health"], the edited one keeps `#laterday` in its words and tags [] ; `#swim` in search finds 0 of the 3 notes that say it | cause: src/tessellate/entry/capture.py:131 reads tags from the words only when a note is made (`inline_tags`), the edit route never does | fix: read inline tags on every save of a note's words, adding new ones and dropping one whose word was removed | size: S
- [medium] [missing] Only notes can change space: a document, picture, file, bookmark or recording stays for good in the space it was made in | repro: Library, tick two documents, open each menu of the bar; then switch to Work | measured: the bar holds Tags, Move to category, Set a property; Work shows 0 documents, 0 images, 0 files, 0 bookmarks, and the one route is `POST /spaces/{id}/move-notes` | cause: src/tessellate/api/routes_spaces.py:389; nothing writes `workspace_id` on a document | fix: smallest version, "Move to space..." in the document menu and the Library bar, on the same route with a kind beside each id, taking a document's pictures along | size: M
- [medium] [missing] One note cannot be moved to a space from its own menu | repro: a note's "...", every submenu; then tick the note and open More | measured: Move to category is there, Move to space only in the bulk bar | cause: frontend/js/batch-more.js:44 | fix: add "Move to space..." beside "Move to category" in the note menu, calling `moveNotesToSpace` with one id | size: S
- [medium] [ux] A category just made is hidden at once, so nothing can be dragged on to it | repro: make a category, look at the sidebar | measured: it sits behind "Show 1 empty" straight away | cause: frontend/js/categories-panel.js:1109 to 1126 | fix: keep a category made this session in view until it is a day old or has had a note | size: S
- [medium] [misplaced] "Tags" sits among the places in the sidebar but opens a tool for managing tags | repro: press Tags, then press a tag's name | measured: a "Manage tags" sheet; the name ticks the tag for Remove or Merge, only the small number opens its notes | cause: frontend/js/notes-sidebar.js:133 | fix: the name opens the tag's notes, a tick box selects, and the sidebar row unfolds to the most used tags | size: M
- [low] [missing] Nested tags stop half way: search knows the family, nothing else does | repro: tag two notes uni/bio and uni/history, open Tags, rename "uni" | measured: listed flat, no "uni" row, `POST /tags/rename` uni to school answers changed 0 | cause: src/tessellate/api/routes_tags.py:82 | fix: a parent row with the family's total, and rename and merge carry the children | size: M
- [medium] [missing] Categories cannot nest and a note has one, so Uni, Biology, Lectures from any other app arrives flat | repro: category menu; import `Uni/Biology/Cells.md` | measured: no parent in the menu or the record (core/database.py:466); Groups come nearest but are a separate row, filled one note at a time | fix: smallest version, a "/" in a category name draws as a fold in the sidebar, the way tag families would, with no schema change | size: M

## History, undo and the bin

Drove: delete and undo of a note, document, recording, picture, file; the Library's bin; restoring; note history with "Then and now" and "Put this back"; Ctrl+K "open the bin". Read: undo_bin.py, routes_files.py, library-cards.js, library-render.js. Not reached: the 30 day clearing itself.
Known and skipped: L-general-3330 (bookmark, goal and contact are not in the bin).

- [high] [data] A deleted picture or Library file never reaches the bin | repro: Library, Images, beach.jpg, Delete, confirm, let the Undo toast go, open the bin | measured: the dialog says only `Delete "beach.jpg"?`; `/media` no longer lists it and the bin holds only the document and the recording, though its bytes are kept 14 days where only Undo reaches them | cause: src/tessellate/api/routes_files.py:1788 (`delete_media`); core/undo_bin.py:42 | fix: list what the undo bin holds in the Library's bin with Restore, and say in the dialog how long it is kept | size: M
- [medium] [ux] The bin has no place a person can see | repro: Library, look for a bin after deleting a document | measured: no chip, tab or button until Filter, "Include the bin" is switched on; then a "Bin 2" chip appears | cause: frontend/js/library-cards.js:570, 705 to 711; library-render.js:38 | fix: always show the Bin chip at the end of the row (and a Bin row under the note categories) when it holds anything | size: S
- [low] [copy] The bin counts everything as notes | repro: delete one document and one recording, open the bin | measured: "2 notes in the bin" and "Deleted notes are kept here for 30 days" | cause: frontend/js/library-render.js:631 | fix: say "2 items" | size: S
- [low] [bug] The Library's All list keeps showing a picture and a file after they are deleted | repro: delete beach.jpg and trip.mp4 on their tabs, press All | measured: both still listed (40 items) until the page is reloaded | cause: frontend/js/library-render.js keeps the last `GET /library` answer | fix: drop the cached list when `/media` changes | size: S

## Import and export

Drove: an Obsidian vault (4 notes with front matter, nested folders, a picture, a PDF, inline tags, a heading link) picked as a folder and again as a zip; a notebook folder export from one notebook read into a second one; Markdown, JSON; a Markdown file dropped on Notes; one document as zip. Read: app_import.py, export_folder.py, app-import.js. Not reached: Notion, Evernote, Apple Notes, Readwise and Kindle files, a full backup restored.
Did what I assumed: a preview before anything is written, a report after, created date, title, aliases, front matter tags, callouts, tasks and `[[links]]` survive.

- [high] [data] The notebook folder export leaves out every picture kept in the Library, so documents come back with dead pictures | repro: a document with a picture in it, Settings, Import & export, Export notebook folder; read the zip into a second notebook | measured: 0 .jpg or .png in the zip, "missing": 0 in index.json, the .md still says `![the cat](/media/9a87....jpg)`, and in the second notebook that address answers "That media file could not be found."; the same document's own export.zip does carry `assets/9a87....jpg` | cause: src/tessellate/entry/export_folder.py never reads the media table (nor bookmarks); the card says "plus documents, boards, chats and reminders" | fix: write `media/` with a sidecar each, point the words at it, read it back; add bookmarks the same way, and count what is left out | size: M
- [high] [data] An Obsidian vault picked as a folder loses every picture and PDF without a word, and importing again does not mend it | repro: Import & export, From Obsidian, choose the vault folder, Import 4 | measured: "Imported 4 notes from Obsidian", 0 attachments, `/media` empty; the same vault as a zip gives "attachments": 2; the zip after the folder gives "already": 4 and still 0 | cause: frontend/js/app-import.js:138 (`keep: /\.(md|markdown|txt)$/`) drops them in the browser, though app_import.py:295 would attach them | fix: keep files the notes point at (all but `.obsidian/`), say how many files came, and let a second import attach what is missing | size: S
- [high] [data] Inline #tags are lost on every import | repro: import a note saying "Went to the pool. #swim", or drop swimlog.md with "#swim #pool" on Notes | measured: tags [] on both, while front matter tags arrive; `tag:swim` finds 0 | cause: src/tessellate/entry/app_import.py:258 reads front matter only; `inline_tags` is called by capture.py alone | fix: call `inline_tags` on each imported body | size: S
- [medium] [bug] A picture or PDF embedded by name shows as "!cell.png Create" above its own attachment | repro: import the vault as a zip, look at Cells | measured: the words read "!cell.png" with a Create button that offers a new note called cell.png, while the card for cell.png sits just below | cause: frontend/js/notes-list.js:1555 (`appendMissingLinkChip`) looks for notes, documents and boards only | fix: resolve `![[name]]` against the note's own attachments first and draw it in place (row L-general-3323 covers picks of a goal or reminder, not this) | size: M
- [medium] [bug] A link to a heading in another note says the note does not exist | repro: a note "Osmosis" with "## Water", another with `[[Osmosis#Water|water part]]` | measured: "Osmosis" is a link, "water part" gets a Create button | cause: frontend/js/notes-list.js:1555 with `wikiLinkTarget` (shell-reminders.js:854), which keeps "#Water" in the name | fix: drop "#heading" before looking up, then scroll to it | size: S
- [medium] [data] The folders of a vault are dropped when no model is there to file | repro: import Uni/Biology/Cells.md | measured: all 4 in Uncategorised, and nothing on the card says Uni or Biology (only `source_path` in the record); an Apple Notes folder is used as the category | cause: src/tessellate/entry/app_import.py:258 passes no `hint` for Obsidian | fix: use the last folder as the category as Apple Notes does, with a switch in the preview | size: S
- [low] [data] A zip kept with a note does not come back from a notebook folder export | repro: export a note holding plan.zip, import it | measured: "attachment missing from the folder" and "a.md: not part of a Tessellate folder export" | cause: src/tessellate/entry/app_import.py:115 opens every zip it meets | fix: do not open zips inside a Tessellate folder | size: S
- [medium] [bug] A note from another year shows no year | repro: import a note dated 2024-05-01, look at its card | measured: "May 1" and "Mar 2" for notes from 2024, on 22 December 2026 | cause: frontend/js/sheets-selects.js:1137, the last line of `relativeTime` | fix: add the year when it is not this one, as chat-time.js:27 does | size: S
- [medium] [missing] Nothing takes one category, one tag or one search out of the notebook as a file or a printout | repro: category menu; Settings, Import & export | measured: exports are the whole notebook, one space, or notes ticked by hand | cause: frontend/js/categories-panel.js (menu) | fix: "Export these notes" on the category and tag menus, on the bulk bar's export with its ids | size: S
- [low] [missing] Word files come in one at a time and OneNote, Google Keep and Bear are not named | repro: Settings, Import & export, Import a document, pick two files | measured: the input takes one; the list holds Notion, Obsidian, Evernote, Apple Notes, Readwise, Kindle | fix: let "Import a document" take many, and one line on what to export from the others | size: S

## Search, links, two things at once

Drove: the two search boxes, Ctrl+K, Ctrl+P, fifteen kinds of query (typo, half remembered words, quotes, OR, minus, star, has:, tag:, before:, type:), Ctrl+F in a note, a document and on a page; following links from notes and documents, Ctrl+click, middle-click, back; a second browser window on the same notebook; properties; saved searches in a document. Read: search/query.py, notes-list.js (the filter), documents-base.js (query block). Not reached: search by meaning, which needs a download.
Did what I assumed: "ursla" finds Ursula and says so, "dana quote" finds the quote, `kitch*`, `"left hand"`, `has:file` and `before:` work, file names are found, a change in one window shows in the other within 4 seconds, renaming a note offers to mend its links.

- [medium] [missing] A property can be put on a note but never used to find, sort or list notes | repro: give two book notes status and rating through Properties; type `status:reading` in Filter notes, then in Find anything | measured: 0 of 15 in the filter although one note has it; Find anything gives 3 hits, matched as loose words, and `rating:4` gives 4 for two rated notes; no list, column or sort shows a property | cause: frontend/js/notes-list.js:403 to 420 and src/tessellate/search/query.py:52 know a fixed list of filter words, `EntryProperty` is indexed but not asked | fix: any `name:value` whose name is a property in use filters by it, in both boxes; then a "Table" view of the notes list with one column per property, which is the reading list, the job hunt and the project tracker people make in Notion (WORLD_CLASS_PLAN line 237 marks database views partial) | size: M then L
- [medium] [missing] Two things cannot be looked at together: no document beside a note, no two documents | repro: open a document, Ctrl+K "split", "side by side"; Ctrl+click and middle-click a link in it | measured: nothing in the palette for a document (a code file can be split with itself only); Ctrl+click replaces the page, middle-click does nothing, still 1 window; opening the address by hand in a second window does work | cause: frontend/js/documents-commands.js:365; notes-list.js:1530 builds links as buttons with no address | fix: smallest version, Ctrl+click and middle-click open `#/notes/6` or `#/docs/12` in a new window; then "Open beside" in the note and document menus, in the pane Connections uses | size: S then M
- [medium] [unexpected] Ctrl+P opens Find anything, also inside a document, so the key everyone prints with does not print | repro: open Trip report, click in the text, Ctrl+P | measured: `#finder-overlay` opens, no print dialog; documents-print.js says "A plain Ctrl+P prints the document" and prepares a page for it that can no longer be asked for by key | cause: frontend/js/settings-wiring.js:976 | fix: with a document, board or note open for editing, Ctrl+P opens "Print or export"; elsewhere it stays the finder | size: S
- [low] [unexpected] A filter word the app does not know is quietly matched as something else | repro: Find anything, `created:today`, then `date:today` | measured: one hit each, "Biology 101 lecture 3" and "Essay plan", no notice, though all 15 notes were made today and `after:` works | cause: src/tessellate/search/query.py:278 falls through to plain words | fix: say "created: is not a filter; try after:2026-12-21" and accept created, date and on as names for it | size: S
- [low] [copy] Ctrl+K does not know everyday words for things it has | repro: type "bold", "move to another space", "share", "copy link", "groups" | measured: the first answers are "Fold every block in a code file", Rename space, Settings Privacy, Copy diagnostics and "Group the chat list"; a note's own "Copy app link" and the sidebar's Groups are not among them | cause: the keyword lists in frontend/js/app-features.js | fix: add those words to the rows that do the job | size: S
- [low] [missing] Pasting a list into a to-do makes one to-do | repro: Capture, "- [ ] ", paste three lines milk, eggs, bread | measured: `- [ ] milk\neggs\nbread`, one box and two loose lines, and Tasks then counts "0 of 1" | cause: no paste handler for several lines in the note editor | fix: give each pasted line the mark of the line it lands on | size: S

## Code files

Drove: New code file from Ctrl+K and from the template list, typing, automatic indent, Run, the runner's offer, the type list, tabs. Read: documents-templates.js. Not reached: a real run (the Python runner is a download), the debugger; tasks L-documents-2687 and 2690 already cover checks and completion.
Did what I assumed: indent after a colon, name selected for typing on creation, Run says what is missing and offers it.

- [medium] [bug] "New code file" opens with an empty language list the first time | repro: reload, Ctrl+K, New code file, Enter | measured: the Language box has 0 options and no value, "Use this template" then always makes untitled.py; opened again it has 40 | cause: frontend/js/documents-templates.js:388 fills it from `docFileTypes` before the types have been fetched | fix: wait for the types before drawing the row, or redraw it when they come | size: S

## Backups and a mistake a week old

Drove: the backup list, restore row, note and document history, Ctrl+K "restore". Read: routes_backups.py, core/backup.py. Restored twice for real in a scratch notebook, and pressed Delete everything there. Not reached: a restore on a big notebook, the second-folder copy of the desktop app.
Did what I assumed: Restore says how many notes and documents each side holds, saves the present state first, and asks for the password again; a note's and a document's own history put an older text back.

- [medium] [missing] A backup can only replace everything; one note, document or picture cannot be taken out of it | repro: Settings, Import & export, Backups, a kept copy | measured: its only action is Restore, which swaps the whole database and signs everyone out, so last week's note costs this week's work | cause: src/tessellate/api/routes_backups.py:223 | fix: "Look inside": list the copy's notes and documents that are gone or different now, with "Bring back" on each, reusing the import preview sheet | size: M
- [high] [data] The daily backup does not hold pictures, files or recordings, and nothing on the screen says so: after Restore they are gone for good | repro: upload roof.png, Back up now (it says "Verified"), delete the picture, Restore that backup, sign in, Library, Images | measured: the header says "1 image" over an empty page, `data/media` has 0 files, the picture's address answers "That media file could not be found."; neither the backup row, the help behind "?", nor the question "Restore this backup? It holds 41 notes and 14 documents" mentions it | cause: src/tessellate/core/backup.py copies the database only; src/tessellate/api/routes_backups.py:223 swaps only that | fix: keep files a kept backup still names (move them to a store the backups share, cleared when the last such backup goes); until then say "Pictures, files and recordings are not in these; use Export full backup" on the list and in the question | size: M, words S
- [high] [data] "Delete everything" promises "One is saved for you anyway", but that copy has none of the pictures, files or recordings it deletes | repro: a note with a picture, Settings, Import & export, Delete everything, type DELETE and the password | measured: "Deleted. A copy was saved first."; `data/media` went from 1 file to 0; that the copy leaves files out is said only behind the "?" of the block; the line in view lists "file" among what goes and then promises a copy | cause: src/tessellate/api/routes_erase.py:54 (its own docstring says it) with the line in frontend/surfaces/settings.html | fix: save the full backup (POST /backups/bundle already makes one) instead of the database copy, or say it in the line in view | size: S
- [low] [bug] After a restore the panel says the daily backup never ran | repro: restore a copy made after today's automatic one | measured: "It has not run on this notebook yet. Next due Wednesday, December 23" above a list that shows "Automatic daily backup, 1:25 PM" | cause: frontend/js/settings-data.js:291 reads the job record, not the list | fix: when the list holds a daily copy, take the time from it | size: S

## Jobs

Presses are clicks and chords from the open app, typing not counted. "Looked" is first, then second, then third place.

| # | Job | Looked | What I assumed? | Presses |
| --- | --- | --- | --- | --- |
| 1 | Write a note | New note | yes | 2 |
| 2 | Enter for the next line, list goes on | the box | yes | 1 |
| 3 | Indent a list item | Tab | indents, and leaves an empty document in the Library | 1 |
| 4 | Paste a list after a tick box | the box | no, one box only | 1 |
| 5 | Drop a text file on Notes | the list | yes, with Undo | 1 drag |
| 6 | Tick several, add a tag | Select, click, shift+click | yes, one Undo | 4 |
| 7 | Join three notes into one | bar, "...", Ctrl+K | no | - |
| 8 | Rename a note, document | F2, right-click | yes, offers to mend links | 2 |
| 9 | Double-click a card to edit | the card | no, selects a word; pencil or Enter edits | 1 |
| 10 | Put notes in my own order | drag the handle | yes, with Undo; the handle shows only on hover | 1 drag |
| 11 | Sort by last edited | "...", Sort and view | yes | 2 |
| 12 | Show only tagged notes of last month | Filter, help, typing words | not by pressing; by typing `tag:` and `after:` | 1 |
| 13 | File a note under a category | drag to the sidebar | yes; not to a category just made, which is hidden | 1 drag |
| 14 | A category inside a category | right-click | no | - |
| 15 | Move a note to another space | its menu, right-click, Select, "..." | only the third way | 5 |
| 16 | Move a document to another space | menu, right-click, Ctrl+K | no | - |
| 17 | Add a tag to a picture and find it again | picture, search, filter | the tag is kept and shown nowhere | - |
| 18 | Keep a zip or a video in the Library | drop, Upload | refused | - |
| 19 | Keep a sound file with a note | Attach files | refused after Save | 3 |
| 20 | Make an album | Images, menu, Select | no | - |
| 21 | Turn a photo, zoom it, next one | click it | yes | 2 |
| 22 | Undo | Ctrl+Z, the toast, status bar | yes; several dropped files one by one | 1 |
| 23 | Bring back a deleted note | toast, Library, Ctrl+K "bin" | yes; the bin itself was the third place | 3 |
| 24 | Bring back a deleted picture | the same | no once the toast has gone | - |
| 25 | See last week's text of a note | menu, Manage, History | yes | 3 |
| 26 | See last week's text of a document | "...", History | yes, with names and changes | 2 |
| 27 | One lost note out of last week's backup | Settings, Backups | no, all or nothing | - |
| 28 | Print a note | Ctrl+P, menu, Ctrl+K | no | - |
| 29 | Print a document | Ctrl+P, "...", Print or export | second place | 2 |
| 30 | Send a report as Word or PDF | "...", Print or export | yes, with page size, margins, numbers | 3 |
| 31 | Copy a link to a note | right-click, menu, Ctrl+K | third level of the menu, two kinds | 3 |
| 32 | Follow a link and come back | click, back arrow | yes | 2 |
| 33 | Open a link in a new window | Ctrl+click, middle-click, right-click | no | - |
| 34 | A note and a document side by side | drag, menu, Ctrl+K | no; two browser windows do it and stay in step | - |
| 35 | Search inside a note, a document | Ctrl+F | yes, with replace | 1 |
| 36 | Find a thing half remembered, misspelt | Search everything | yes ("ursla", "dana quote"), after Enter | 1 |
| 37 | See and remove a tag everywhere | sidebar, Tags | yes | 3 |
| 38 | Today's note | Ctrl+D | yes | 1 |
| 39 | Start from a template | Capture, Template; Ctrl+K | yes | 2 |
| 40 | Save a web page | Ctrl+K "clip" | yes, a bookmark button to set up once | 3 |
| 41 | Keep a bookmark | Library, Bookmarks | yes | 3 |
| 42 | Move over from Obsidian | Settings, Import | text, dates, links yes; folder pick loses pictures; inline tags lost | 4 |
| 43 | Move over from OneNote or Keep | Settings, Import | not named | - |
| 44 | Take everything out | Settings, Export notebook folder | all but Library pictures | 3 |
| 45 | Take one subject out | category menu, Settings | one space, or tick by hand | 5 |
| 46 | Keep a reading list with status and marks | note, Properties | can be written, not listed or sorted by; a tag and a search block do half | 6 |
| 47 | Run a project (move house) | Tasks, New project | yes, days and repeats read from the words, cursor stays for the next | 3 |
| 48 | Plan a term | Timeline, Tasks | reminders and tasks by date yes; no table of notes by week | 4 |
| 49 | Write and run a small script | Ctrl+K, New code file | file yes; language list empty the first time; running needs a download | 3 |
| 50 | Use it on two computers | Settings, Sync | found, worded clearly; not driven with two machines | 3 |

## Compared with

From knowledge of the apps, no account made and no page opened. "Has": as good. "Weaker": there, but harder to find or less. "Miss": people would miss it. "Right": rightly left out.

| Everyday feature | Best known from | Here |
| --- | --- | --- |
| Links both ways, unlinked mentions, graph, aliases | Obsidian | has |
| Panes side by side | Obsidian, VS Code | miss |
| Properties | Obsidian, Notion | weaker: written and shown, not searched |
| Tables and boards made of notes | Notion, Obsidian | miss |
| Nested folders or pages | Obsidian, Notion, OneNote, Apple Notes | weaker: documents nest, categories do not |
| Any file kept in the notebook | OneNote, Obsidian | miss in the Library; with a note, not sound or video |
| Slash menu, callouts, columns, toggles | Notion | has |
| Templates | Notion, Obsidian | has |
| Daily note | Obsidian | has |
| Web clipper | OneNote, Notion | has, as a bookmark button |
| Text in pictures found by search | Apple Notes, OneNote | has |
| Smart folders, saved searches | Apple Notes | has: Save this filter, shown once a filter is typed |
| Locked notes | Apple Notes | has |
| Version history | Notion, Word | has |
| Bin for everything, 30 days | Apple Notes, Notion | weaker: not pictures and files |
| Tasks with natural dates and repeats | Todoist | has |
| Paste lines, get a task each | Todoist | miss |
| Drag a day, week and month views | Google Calendar | has views; dragging not driven here |
| Page setup, contents, Word in and out | Word | has |
| Print anything in view | Word, Apple Notes | weaker: documents only, not by Ctrl+P |
| Comments and changes from other people | Word, Notion | right: one person, one computer |
| Share by web link | Notion, Google Calendar | right: offline; a file is the honest way |
| Hand one thing to the phone's or computer's share sheet | Apple Notes | weaker: Download .md or Word only |
| Tabs, command palette, rebinding, snippets | VS Code | has |
| Extensions | VS Code, Obsidian | right: a plugin could read every note |
| Endless canvas, frames, sticky notes | Miro | has |
| Merge notes | Apple Notes (by hand), Notion (move blocks) | weaker: duplicates only |

## Fit

Driven while doing the jobs; findings already on a line above are only named here.

- Wrong place: Tags among the places (it is a tool); the bin, found only by search; the two copy links under "Share and export" while "Copy card" is under "Copy and arrange".
- Two ways that differ: New document in the Library and in the editor; the four menus of one document; importing an Obsidian vault as a folder and as a zip; `tag:` typed in a note at first and in an edit.
- Stops half way: properties, nested tags, tags on pictures and files, folders on import, spaces (notes only), the bin (not files), merge (duplicates only), backups (not files).
- Names that promise something else: "Filter" (no filters), "Verified" backup (its pictures are not in it), "All" in the Library (not everything), "Restore" (more than one lost thing).
- [low] [ux] Two search boxes sit side by side on Notes and act differently | repro: type "dana" in "Search everything", then in "Filter notes"; then `type:note` in the second | measured: the first shows nothing until Enter, the second narrows as you type; `kind:note` lists 16 notes in the filter and `type:note` lists 0 | cause: frontend/js/notes-list.js:395 and src/tessellate/search/query.py:52 each read the filter words themselves | fix: results while typing in both, and one list of words and spellings for both | size: M
- [low] [unexpected] Ctrl+Shift+V does one thing outside a document and another inside it | repro: press it on Notes, then in a document | measured: outside it saves the clipboard as a note, inside it pastes without formatting | cause: the chord is given to both in frontend/js/settings-wiring.js and the document editor | fix: keep the paste everywhere and give clipping another chord | size: S

## Smallest version of what is missing

- Files in backups: a shared store beside `backups/`, filled when a picture or file is deleted while a kept backup names it. Reuses: the undo bin's move, the retention sweep. The bin for pictures and files uses the same store.
- Take one thing out of a backup: "Look inside" on the row. Reuses: the import preview sheet and its tick list.
- Search by property: `name:value` in both boxes. Reuses: the property index and the chips already drawn on the card. Table view after that. Reuses: the Timeline's table.
- Two things at once: Ctrl+click opens a window; then "Open beside" in the Connections pane. Reuses: `#/notes/6` addresses, the live updates between windows that already work.
- Any file in the Library: keep it as a card with its name and size. Reuses: the file card notes already show for plan.zip.
- Print a note: "Print or save as PDF" under Share and export, and Ctrl+P. Reuses: the document's Print or export dialog.
- Tags and category on pictures, files and documents: a chip row on the tile and in the viewer. Reuses: the note card's chips; the tag page lists them beside notes. Albums come free, as a category.
- Categories inside categories: a parent on the category, one level of fold in the sidebar. Reuses: Uni/Biology names, which the import already sees.
- Move anything to a space: "Move to space" in every object menu. Reuses: the bulk bar's chooser.
- Take one subject out: "Export" and "Print" on a category, tag and saved filter. Reuses: the notebook folder export, given a list of notes.

## Top fifteen

1. A daily backup has no pictures, files or recordings, and says "Verified": restore it and they are gone (Backups).
2. "Delete everything" promises a copy that leaves them out too (Backups).
3. A deleted picture or file never reaches the bin (Bin).
4. The notebook folder export leaves out Library pictures, so documents come back with dead ones (Export).
5. An Obsidian vault picked as a folder loses its pictures and PDFs without a word (Import).
6. Inline #tags are lost on every import, and a #tag typed while editing is only text (Import, Tags).
7. Tab in a note leaves an empty "Untitled document" in the Library (Notes).
8. Tags and categories given to pictures, files and documents are shown and found nowhere (Library).
9. The Library refuses ordinary files: zip, video, sound, spreadsheet (Library).
10. A note cannot be printed, and Ctrl+P does not print a document either (Notes, Search).
11. One lost note cannot be taken out of a backup (Backups).
12. Properties cannot be searched, sorted or listed, so no reading list or tracker (Search).
13. Nothing opens side by side, nor in a new window from a link (Search).
14. The first words typed in a new Library document are lost, and the Library list does not show what was just dropped (Documents).
15. Only notes can change space, and categories cannot nest, so a big notebook cannot be put in order (Tags).

## Second reader, b-gap1: writing and keeping, seen by somebody new

Commit audited: aad67701a6c17ce7e868cd57c168fbaafc6ceddd. Empty data dir, Chromium 1366x850 unless said, no AI model (the state a new person is in).

### Expected before looking
A note from anywhere in one press; Enter continues a list; Enter or double-click renames; F2; drag to reorder and to file; paste a list; shift/ctrl select; Delete key; Ctrl+Z after any mistake; a bin; version history; right-click menus everywhere; middle-click opens aside; copy link; drop or paste files and pictures; record; clip a page; keep links; tags and folders that can be renamed, merged, deleted; search with filters and Ctrl+F inside; import from another app (folder of Markdown, zip, Evernote, Notion, Word); export one, several, all; print; templates; duplicate; sort; pin; archive; backup that moves to a second computer.

### Notes, categories, search (Notes tab)
Drove: capture card, list typing, save, click, double-click, Enter, F2, e, Delete, undo, right-click and every submenu, Ctrl/Shift-click, Select mode with Ctrl+A, header menus, filter box (13 queries) and its help, Ctrl+K, Manage categories, a new category, print. Read: categories-panel.js, quick-note.js, capture-save.js. Not reached: drag to file and reorder, tag manager, Groups, saved searches, swipe on touch.
Has it, well: right-click menu, undo/redo with history, bin with Undo, Alt+arrows reorder, select range and all, typo-tolerant search with operators, copy link, duplicate, history. Lacks and rightly so: nested categories (decided against; tags nest).

- [high] [unexpected] A note added while looking at a category (or Favourites) does not go there: it lands in Uncategorised and is not in the list you are looking at, so it seems to be lost | repro: make category Cooking, click it in the sidebar, "Add a note", type, Ctrl+Enter | measured: list stays at 0 rows; under All the note shows "Needs a category" | cause: frontend/js/capture-save.js:394 posts no category; `activeCategory` (app.js:106) is never read by capture | fix: when a category, tag or Favourites view is open, preset it on the card (a removable chip) and file as "Filed by you" | size: S
- [medium] [missing] A note cannot be printed or saved as PDF: no menu item, and the browser's Ctrl+P prints one screenful of the app with its toolbar | repro: 6 notes, print media, page.pdf A4 (what Ctrl+P prints); right-click a note | measured: 1 page holding "Notes, Your notes, Capture, ... Filter notes, New note, Needs a category" and 5 of 6 notes; the menu offers only .md and Word | cause: no print path for notes (documents-export.js:635 is documents only) | fix: "Print" under Share and export, reusing the document print preview on the note's Markdown, and Ctrl+P for the selected note(s) | size: M
- [medium] [ux] A category you have just made does not appear in the sidebar: it is folded behind "Show 1 empty" | repro: Manage categories, New category "Cooking", close | measured: treeitems are All, Drafts, Favourites, Meetings, Private, Tags, Groups, Uncategorised, then a "Show 1 empty" row | cause: frontend/js/categories-panel.js:1104-1127 removes every zero-count row | fix: keep categories the person made by hand (at least those made this session) listed | size: S
- [medium] [ux] Double-click does nothing on a note card (no editor) or a sidebar category (no rename); only F2, the pencil or the menu work | repro: double-click either | measured: activeElement unchanged (li / BODY), no textarea or input appears; F2 does both | cause: no dblclick handler on note rows or `#category-list` | fix: double-click a card's words opens the editor, a category name renames it | size: S
- [medium] [ux] Enter does not continue a list in a note: "- milk", Enter, "eggs" leaves "eggs" outside the list (documents do continue) | repro: new note card, type "- milk", Enter, "eggs" | measured: textarea value "- milk\neggs" | cause: capture card body and note editor are plain textareas; the list rules in the document editor are not shared | fix: the document editor's Enter rule (bullets, numbers, checkboxes, empty item ends it) on both note textareas | size: S
- [medium] [ux] Each note saved with no AI model raises two notifications, the first saying "Filing it now" which never happens; six notes left 12 unread and a "+11 more" stack | repro: empty notebook, save 6 notes from the Add a note card, open the bell | measured: badge 12; pairs "Saved. Filing it now." and "Saved in Uncategorised: no AI model is running to file it." | cause: frontend/js/quick-note.js:381 and capture-save.js:240 both post | fix: with no model, one message, and say it once per session rather than per note | size: S
- [low] [copy] An empty category says "No notes match your filter. Try a different word, or clear the search box" with nothing typed | repro: click a new category | measured: that text, with "Clear the filter" | cause: `#no-match-message` is used for category views | fix: "Nothing in Cooking yet" with Add a note | size: S
- [low] [ux] Ctrl+click and Shift+click on notes select text, not notes, until the Select button is pressed | repro: Ctrl+click one card, Shift+click another | measured: 0 selected, page text highlighted | cause: selection exists only in select mode | fix: a Ctrl or Shift click on a card enters select mode with that range | size: S
- [low] [ui] The funnel button beside the filter box holds one switch ("match by meaning"), no filters | repro: press it with an empty box | measured: menu has 1 control | cause: `notes-filter-menu` | fix: add category, tag and date pickers that write the operators, or show the switch inline | size: M

### Library, documents, files, import, export, bin
Drove: drop of .md/.txt/.py/.csv/.docx/.png/.pdf on Notes, document editor (list, find, History, Download, Print or export to Word), card menus, selection bar, delete and restore, Ctrl+K, Settings > Import & export, Bookmarks. Read: reveal-targets.js, library-render.js, library-bulk.js, file-drop.js. Not reached: restore from a backup zip, a real Notion/Obsidian export, sync between two machines.
Has it, well: document list continuation, find, History, Markdown/Word export, dropped files land as notes/documents/pictures, full backup with password.

- [high] [bug] "Open the bin" leaves you on Pictures or Documents if that was the last Library tab; the URL says bin | repro: Library > Images, go to Dashboard, Ctrl+K "open the bin", Enter | measured: #/library/bin shows "No images" (from Documents: 3 live documents) | cause: frontend/js/reveal-targets.js "library-bin" never selects #library-subtab-all | fix: select the All sub-tab first | size: S
- [high] [data] A deleted picture or PDF never reaches the bin; after a reload there is no way back in the app (L-general-3330 lists bookmarks, goals, contacts but not media) | repro: add pic.png, delete it, reload | measured: "Nothing to undo", /media returns [], bin lists only documents; the file is left in data_dir/undo-bin | cause: media delete is undo-stack only | fix: list undo-bin media in the bin with Restore | size: M
- [medium] [bug] A tag added to a document is write-only: not shown, not searchable | repro: tick a document card > ⋯ > Tags, add "autumn" | measured: toast "Added “autumn” on 1 document"; database has ["autumn"]; card and editor show none; Library search "tag:autumn", "autumn", "#autumn" all "Nothing matches"; /search?q=tag:autumn total 0 | cause: /documents list omits tags; search does not read Document.tags | fix: return tags, show chips on card and editor, index them | size: M
- [medium] [missing] A single document can only be tagged, filed or given a property by ticking its card; neither the editor ⋯ nor the card menu offers it | repro: open a document, read both menus | measured: 0 tag/category items | cause: actions exist only in library-bulk.js | fix: add "Tags" and "Move to category" to both menus | size: S
- [low] [ux] The editor ⋯ menu lacks Duplicate, Rename, New sub-page and Move under, which the card menu has, and says "Delete document" for the card's "Move to bin" | repro: compare the two menus | measured: card 8 items, editor 15, none of those four | cause: two separately built menus | fix: share the object actions and one delete label | size: S
- [low] [ux] Deleting a document offers Undo only; a note offers Undo and Go to bin | repro: delete each | measured: toast buttons | cause: separate delete paths | fix: same toast | size: S
- [low] [copy] The bin counts documents as notes | repro: bin two documents only, open the bin | measured: "2 notes in the bin, kept for 30 days" for two documents; "3 notes" for two documents and a recording | cause: bin header string | fix: say "items" | size: S
- [low] [copy] Any dropped .md file is labelled "Imported from Obsidian" | repro: drop read.md on Notes | measured: that chip | cause: file-drop.js toNotes posts source=obsidian | fix: label dropped files by file name | size: S
- [low] [missing] Import from another app has no OneNote or Google Keep | repro: Settings > Import & export | measured: Notion, Obsidian, Evernote, Apple Notes, Readwise, Kindle, Tessellate folder | cause: importer list | fix: add Keep Takeout (JSON) and OneNote (exported docx/html) | size: M

### Code files and pictures
Drove: New > Python, typed, commented, Run, renamed, Download, New again; pasted a picture into a note, linked with `[[`, saved, opened the viewer, Images tab card and right-click menus. Not reached: a run with the Python runner installed (a download), debugger, tests tab, OCR, resize/crop.
Has it, well: auto-indent, Ctrl+/, type list with filter, `[[` popup with create, backlink chip, picture viewer (zoom, details, used in), card menu rename/delete. Raw markdown for a pasted picture is already L-general-3345.

- [medium] [unexpected] Naming a file `app.js` leaves it Python; an editor user expects the ending to set the language | repro: New > Python, rename to app.js, Download | measured: status "Python", card "app.js · .py", download "app.js.py" (export naming follows L-documents-208; rename-sets-type is not decided anywhere) | cause: title and type are independent | fix: when a typed title ends in a known extension, switch the type, with Undo | size: S
- [low] [bug] A new empty document keeps the last file's cursor position | repro: put the caret on line 2 of a file, press New | measured: "0 chars · 0 words" beside "Ln 2, Col 13" | cause: status position not reset on new | fix: reset it when the editor content is swapped | size: S
- [low] [missing] The full-screen picture viewer cannot rename or delete; you must find the card in Library > Images | repro: click a picture in a note, open ⋯ | measured: Copy image, Open in a new tab, Describe with AI, Read text with AI, See text on the page | cause: viewer menu differs from the card menu | fix: reuse the card's Rename and Delete | size: S

### Import, links, tags, spaces, recordings, web clipper, history
Drove: Obsidian folder import (2 notes, 1 picture, folders, inline and front-matter tags, aliased links), import preview, space switcher and its ⋯, note menus, tag manager, note History, audio import, player menu, delete and bin, web clipper sample. Read: frontend/js/app-import.js, entry/app_import.py, routes_spaces.py. Not reached: a live microphone recording, transcription, restoring an old version.
Has it, well: import preview with tick boxes and Undo, wiki links and aliases resolve, checkboxes work, `[[` popup, tag rename/merge/remove, space rename/delete from the ⋯ beside it, recordings (trim, rename, download, bin with Undo), clipper with a sample to try.

- [high] [data] Importing an Obsidian vault (and Apple Notes) leaves every picture and PDF behind: the page strips them before sending, so the server's attachment copy (L-general-716, marked built) never runs | repro: Settings > Import & export > From Obsidian on a folder with `![[bed.png]]` and attachments/bed.png | measured: note shows "!bed.png" with a Create button; attachments table empty | cause: frontend/js/app-import.js:138 and :140 `keep` admits only md/txt/html | fix: also send files a kept note refers to (images, audio, PDF), and cover it with a browser-side test | size: S
- [medium] [bug] Inline #tags in imported notes do not become tags, though the same text typed in the app does | repro: import a note containing "#garden" with no front matter | measured: tags [] (front-matter note: ["garden","plan"]) | cause: app_import.py read_obsidian reads front matter only | fix: run the capture hashtag reader on imported bodies | size: S
- [medium] [missing] Vault folders are lost when no model is running: everything lands in Uncategorised | repro: import vault/Projects/*.md | measured: both "Uncategorised", suggestions "Gardening" and "Cooking", nothing says Projects | cause: app_import.py `folder_hint` only feeds the model filer | fix: offer "Use folder names as categories" in the preview | size: S
- [medium] [missing] Only notes can move to another space; documents, boards, recordings and files cannot | repro: look in their card, selection and editor menus | measured: no such item; the only move route is /spaces/{id}/move-notes | cause: routes_spaces.py:389 | fix: add the same move for documents and boards first | size: M
- [low] [ux] One note cannot be moved to another space from its own menu; you must press Select, tick it, then ⋯ > Move to space | repro: right-click a note, open each submenu | measured: no space item in Manage, Add, Share or Copy and arrange | cause: batch-more.js:44 is the only entry | fix: add "Move to space" under Manage | size: S
