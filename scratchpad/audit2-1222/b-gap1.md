# Audit b-gap1: writing and keeping, seen by somebody new

Commit audited: aad67701a6c17ce7e868cd57c168fbaafc6ceddd. Empty data dir, Chromium 1366x850 unless said, no AI model (the state a new person is in).

## Expected before looking
A note from anywhere in one press; Enter continues a list; Enter or double-click renames; F2; drag to reorder and to file; paste a list; shift/ctrl select; Delete key; Ctrl+Z after any mistake; a bin; version history; right-click menus everywhere; middle-click opens aside; copy link; drop or paste files and pictures; record; clip a page; keep links; tags and folders that can be renamed, merged, deleted; search with filters and Ctrl+F inside; import from another app (folder of Markdown, zip, Evernote, Notion, Word); export one, several, all; print; templates; duplicate; sort; pin; archive; backup that moves to a second computer.

## Notes, categories, search (Notes tab)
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

## Library, documents, files, import, export, bin
Drove: drop of .md/.txt/.py/.csv/.docx/.png/.pdf on Notes, document editor (list, find, History, Download, Print or export to Word), card menus, selection bar, delete and restore, Ctrl+K, Settings > Import & export, Bookmarks. Read: reveal-targets.js, library-render.js, library-bulk.js, file-drop.js. Not reached: restore from a backup zip, a real Notion/Obsidian export, sync between two machines.
Has it, well: document list continuation, find, History, Markdown/Word export, dropped files land as notes/documents/pictures, full backup with password.

- [high] [bug] "Open the bin" leaves you on Pictures or Documents if that was the last Library tab; the URL says bin | repro: Library > Images, go to Dashboard, Ctrl+K "open the bin", Enter (same from Notes ⋯ > Open the bin) | measured: #/library/bin shows "No images" (from Documents: 3 live documents) | cause: frontend/js/reveal-targets.js "library-bin" never selects #library-subtab-all | fix: select the All sub-tab first | size: S
- [high] [data] A deleted picture or PDF never reaches the bin; after a reload there is no way back in the app (recordings do go to the bin; L-general-3330 lists bookmarks, goals, contacts but not pictures or files) | repro: add pic.png, delete it, reload | measured: "Nothing to undo", /media returns [], bin lists only documents; the file is left in data_dir/undo-bin | cause: media delete is undo-stack only | fix: list undo-bin media in the bin with Restore | size: M
- [medium] [bug] A tag added to a document is write-only: not shown, not searchable | repro: tick a document card > ⋯ > Tags, add "autumn" | measured: toast "Added “autumn” on 1 document"; database has ["autumn"]; card and editor show none; Library search "tag:autumn", "autumn", "#autumn" all "Nothing matches"; /search?q=tag:autumn total 0 | cause: /documents list omits tags; search does not read Document.tags | fix: return tags, show chips on card and editor, index them | size: M
- [medium] [missing] A single document can only be tagged, filed or given a property by ticking its card; neither the editor ⋯ nor the card menu offers it | repro: open a document, read both menus | measured: 0 tag/category items | cause: actions exist only in library-bulk.js | fix: add "Tags" and "Move to category" to both menus | size: S
- [low] [ux] The editor ⋯ menu lacks Duplicate, Rename, New sub-page and Move under, which the card menu has, and says "Delete document" for the card's "Move to bin" | repro: compare the two menus | measured: card 8 items, editor 15, none of those four | cause: two separately built menus | fix: share the object actions and one delete label | size: S
- [low] [ux] Deleting a document offers Undo only; a note offers Undo and Go to bin | repro: delete each | measured: toast buttons | cause: separate delete paths | fix: same toast | size: S
- [low] [copy] The bin counts documents as notes | repro: bin two documents only, open the bin | measured: "2 notes in the bin, kept for 30 days" for two documents; "3 notes" for two documents and a recording | cause: bin header string | fix: say "items" | size: S
- [low] [copy] Any dropped .md file is labelled "Imported from Obsidian" | repro: drop read.md on Notes | measured: that chip | cause: file-drop.js toNotes posts source=obsidian | fix: label dropped files by file name | size: S
- [low] [missing] Import from another app has no OneNote or Google Keep | repro: Settings > Import & export | measured: Notion, Obsidian, Evernote, Apple Notes, Readwise, Kindle, Tessellate folder | cause: importer list | fix: add Keep Takeout (JSON) and OneNote (exported docx/html) | size: M

## Code files and pictures
Drove: New > Python, typed, commented, Run, renamed, Download, New again; pasted a picture into a note, linked with `[[`, saved, opened the viewer, Images tab card and right-click menus. Not reached: a run with the Python runner installed (a download), debugger, tests tab, OCR, resize/crop.
Has it, well: auto-indent, Ctrl+/, type list with filter, `[[` popup with create, backlink chip, picture viewer (zoom, details, used in), card menu rename/delete. Raw markdown for a pasted picture is already L-general-3345.

- [medium] [unexpected] Naming a file `app.js` leaves it Python; an editor user expects the ending to set the language | repro: New > Python, rename to app.js, Download | measured: status "Python", card "app.js · .py", download "app.js.py" (export naming follows L-documents-208; rename-sets-type is not decided anywhere) | cause: title and type are independent | fix: when a typed title ends in a known extension, switch the type, with Undo | size: S
- [low] [bug] A new empty document keeps the last file's cursor position | repro: put the caret on line 2 of a file, press New | measured: "0 chars · 0 words" beside "Ln 2, Col 13" | cause: status position not reset on new | fix: reset it when the editor content is swapped | size: S
- [low] [missing] The full-screen picture viewer cannot rename or delete; you must find the card in Library > Images | repro: click a picture in a note, open ⋯ | measured: Copy image, Open in a new tab, Describe with AI, Read text with AI, See text on the page | cause: viewer menu differs from the card menu | fix: reuse the card's Rename and Delete | size: S

## Import, links, tags, spaces, recordings, web clipper, history
Drove: Obsidian folder import (2 notes, 1 picture, folders, inline and front-matter tags, aliased links), import preview, space switcher and its ⋯, note menus, tag manager, note History, audio import, player menu, delete and bin, web clipper sample. Read: frontend/js/app-import.js, entry/app_import.py, routes_spaces.py. Not reached: a live microphone recording, transcription, restoring an old version.
Has it, well: import preview with tick boxes and Undo, wiki links and aliases resolve, checkboxes work, `[[` popup, tag rename/merge/remove, space rename/delete from the ⋯ beside it, recordings (trim, rename, download, bin with Undo), clipper with a sample to try.

- [high] [data] Importing an Obsidian vault (and Apple Notes) leaves every picture and PDF behind: the page strips them before sending, so the server's attachment copy (L-general-716, marked built) never runs | repro: Settings > Import & export > From Obsidian on a folder with `![[bed.png]]` and attachments/bed.png | measured: note shows "!bed.png" with a Create button; attachments table empty | cause: frontend/js/app-import.js:138 and :140 `keep` admits only md/txt/html | fix: also send files a kept note refers to (images, audio, PDF), and cover it with a browser-side test | size: S
- [medium] [bug] Inline #tags in imported notes do not become tags, though the same text typed in the app does | repro: import a note containing "#garden" with no front matter | measured: tags [] (front-matter note: ["garden","plan"]) | cause: app_import.py read_obsidian reads front matter only | fix: run the capture hashtag reader on imported bodies | size: S
- [medium] [missing] Vault folders are lost when no model is running: everything lands in Uncategorised | repro: import vault/Projects/*.md | measured: both "Uncategorised", suggestions "Gardening" and "Cooking", nothing says Projects | cause: app_import.py `folder_hint` only feeds the model filer | fix: offer "Use folder names as categories" in the preview | size: S
- [medium] [missing] Only notes can move to another space; documents, boards, recordings and files cannot | repro: look in their card, selection and editor menus | measured: no such item; the only move route is /spaces/{id}/move-notes | cause: routes_spaces.py:389 | fix: add the same move for documents and boards first | size: M
- [low] [ux] One note cannot be moved to another space from its own menu; you must press Select, tick it, then ⋯ > Move to space | repro: right-click a note, open each submenu | measured: no space item in Manage, Add, Share or Copy and arrange | cause: batch-more.js:44 is the only entry | fix: add "Move to space" under Manage | size: S

## Jobs tried
P = presses, typing not counted. "found" = located, not run.

| # | Job | Looked (in order) | Result | P |
|---|---|---|---|---|
|1|Add a note|Notes > Add a note|yes|2|
|2|Add the next one|same box|yes|2|
|3|Add a note inside a category|category > Add a note|lands in Uncategorised|3|
|4|Make a category|sidebar menu|made but hidden behind "Show 1 empty"|-|
|5|Double-click to rename a category|sidebar|nothing|2|
|6|Double-click to edit a note|card|nothing|2|
|7|Enter continues a list in a note|note box|no|0|
|8|Paste a list|note box|kept as typed|1|
|9|Paste a picture|note box|yes|1|
|10|Link to a note|typed `[[`|yes, with create|1|
|11|See what links here|card chip, Connections|yes|1|
|12|Open a picture big|click|yes|1|
|13|Rename or delete that picture|viewer ⋯, then Images card ⋯|card only|4|
|14|Delete a picture, get it back later|toast, undo, bin|lost after reload|-|
|15|Select several|Ctrl+click, Shift+click, Select|Select only; Ctrl+A works|2|
|16|Drag to reorder|card handle|yes, Undo, kept|1|
|17|Sort|notes ⋯|yes|3|
|18|Search with a typo|filter box|yes|0|
|19|Find a half-remembered thing|Ctrl+K|yes, notes, documents, code|2|
|20|Print notes|card ⋯, Ctrl+P|one screen only|-|
|21|Delete a note and undo|card ⋯|yes|3|
|22|Open the bin|Ctrl+K, notes ⋯|wrong tab if last was not All|2|
|23|Earlier version of a note|card ⋯ > Manage > History|yes (restore not run)|3|
|24|Drop files on the window|Notes|yes, by type|1|
|25|Write a document with lists|Library > New document|yes|2|
|26|Find inside it|Ctrl+F|yes|1|
|27|Send a report as Word|editor ⋯ > Download or print|yes|4|
|28|Tag a document|editor ⋯, card ⋯, selection ⋯|selection only, then invisible|5|
|29|New code file and run|New type list|yes; run needs the runner download|3|
|30|Make it JavaScript by naming it|title|no|1|
|31|Download the code file|editor ⋯|yes, `app.js.py`|3|
|32|Import a recording|Library > Recordings|yes|2|
|33|Delete it and find it|player ⋯, bin|yes|2|
|34|Keep a reading list|Library > Bookmarks|yes, Unread and folders|-|
|35|Clip a web page|Ctrl+K "web clipper"|found, sample window works|3|
|36|Bring an Obsidian vault|Settings > Import & export|text and links yes; pictures, inline tags, folders no|5|
|37|Rename or merge tags|sidebar Tags|found|2|
|38|New space, rename it|space switcher, row ⋯|found|2|
|39|Move one note to a space|note ⋯, then Select|Select route only|4|
|40|Move a document to a space|card, editor, selection|not possible|-|
|41|Back up everything|Settings > Import & export|found (not restored)|3|
|42|Use on two computers|same page > Sync|found (not run)|3|
|43|Middle-click a link to open beside|wiki link, main tabs|buttons, not links|1|
|44|Copy a link to a note|card ⋯ > Share and export|found|3|
|45|Duplicate a note|card ⋯ > Manage|found|3|

## Compared
| App, feature | Verdict |
|---|---|
|Obsidian: wiki links, backlinks, graph, properties, templates, daily note, embeds|has|
|Obsidian: folders tree|flat categories and nesting tags: rightly (decided)|
|Obsidian: vault import with attachments|weaker: pictures dropped (finding)|
|Notion: sub-pages, slash menu, callouts, comments|has|
|Notion: properties on documents, shown and filterable|weaker: tags set but unseen (finding)|
|Notion: share a page by link|lacks, rightly (local; export instead)|
|OneNote: freeform page, ink|has, as boards and sketch|
|OneNote: import|lacks and missed|
|Apple Notes: checklists, tables, lock a note, pin|has|
|Apple Notes: print a note|lacks and missed|
|Apple Notes: Recently Deleted holds attachments|lacks and missed for pictures and files|
|Apple Notes: scan with camera|lacks, rightly (desktop)|
|Word: export, page setup, track changes, comments, footnotes, spell, word goal|has|
|VS Code: highlight, find and replace, problems, debug, tests|has|
|VS Code: extension sets language|weaker (finding)|
|VS Code: open a folder, git|lacks, rightly (a notebook, not an IDE)|

## Top fifteen
1. Obsidian and Apple Notes import drops every picture and PDF.
2. Deleted pictures and files cannot be recovered after a reload.
3. A note added inside a category lands elsewhere and vanishes from view.
4. "Open the bin" shows Pictures or Documents instead.
5. Tags on documents are invisible and unsearchable.
6. Notes cannot be printed.
7. Documents, boards and files cannot move between spaces.
8. Imported inline #tags are not tags.
9. Imported folders are lost without a model.
10. Enter does not continue a list in a note.
11. Documents cannot be tagged or filed from their own menus.
12. Two notifications per note, one untrue.
13. A new category is hidden at once.
14. Double-click does nothing on notes and categories.
15. Naming a file `.js` leaves it Python.

Not reached: live microphone, transcription, OCR, Python runner, backup restore, two-machine sync, version restore, touch and phone width, dark theme.
