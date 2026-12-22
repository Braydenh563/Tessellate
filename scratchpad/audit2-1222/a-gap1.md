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
- [medium] [missing] Tagging or filing a document stops half way | repro: Library, Documents, tick one, "…", Tags…, type house; look at the card, open it, search `tag:house`, press the Library's "house" tag | measured: "Added “house” on 1 document."; the tag shows on no card and not in the open document; `/search?q=tag:house` returns the 2 notes and not the document; no single document's menu, and not the open document, can set a tag or a category | cause: frontend/js/library-bulk.js:17 is the only door, and src/tessellate/search/engine.py:957 filters notes only | fix: show the tags under the open document's title with the same editor a note has, and let `tag:` match them | size: M
- [medium] [unexpected] One document has four different menus, and what you can do depends on where you met it | repro: open the menu of the same document in Library All, Library Documents, the editor's list and the open page | measured: Archive is in two of the four, Duplicate in two, Rename missing from the open page, Remind me, Link to and Ask Atlas in one; the bulk bar and the open page say "Delete" where the rest say "Move to bin" | cause: frontend/js/library-render.js:343, library-docs lists and documents-wiring.js each build their own | fix: build all four from one list of document actions | size: M
