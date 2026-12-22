# Audit 2, team b, gap 2: doing and seeing

Commit audited: 4df9217c (not moved after this). Server: fresh data dir, port 8791, no model, desktop 1440x900 unless said.

## Expected before looking (jobs a new person would try)

Home: 1 write a note from home; 2 see what is due today; 3 tick a task from home; 4 rearrange or hide home cards; 5 search from home.
Tasks: 6 add a task and press Enter for the next; 7 paste a list of tasks; 8 double-click to rename; 9 drag to reorder; 10 due date in words; 11 repeat; 12 priority; 13 sub-tasks; 14 see done tasks, un-tick; 15 select several and delete or move; 16 undo a delete; 17 sort and filter; 18 print.
Reminders: 19 "tomorrow 9am" reminder; 20 snooze; 21 edit time; 22 recurring; 23 be told when the tab is in the background.
Goals: 24 set a goal with progress; 25 link tasks to it.
Calendar/timeline: 26 month view; 27 click a day to add an event; 28 drag an event to another day; 29 event with start and end; 30 import .ics; 31 export .ics; 32 jump to a date; 33 week view.
Contacts: 34 add a person; 35 birthday shows in calendar; 36 import .vcf; 37 see notes that mention them.
Boards/maps: 38 double-click to add sticky; 39 paste list to make many; 40 duplicate, copy, paste; 41 undo/redo; 42 export image/PDF; 43 Tab/Enter in mind map; 44 search inside board.
Graph: 45 click a node opens note; 46 search a node; 47 right-click node; 48 export picture.
Chat/Ask: 49 ask what I know; 50 edit and resend; 51 copy answer; 52 new chat, rename, delete, search chats; 53 save answer as note.
Notifications/clock: 54 see past notifications; 55 timer/alarm/stopwatch.
Settings etc.: 56 search settings; 57 dark mode; 58 text size; 59 list of shortcuts; 60 rebind a key; 61 backup now and restore; 62 recover last week's version; 63 import from Obsidian/Notion/Evernote/OneNote; 64 use on two computers; 65 check for updates; 66 offline help; 67 phone width usable.

## First run and home
Drove: setup, onboarding card, dashboard, quick capture, Customise, Widgets. Read: first-run.js, dashboard-cards.js. Not reached: tour, sample notebook, Windows splash.

- [medium] [missing] Reminders on the home Reminders widget cannot be ticked or snoozed there; a press only jumps to the Reminders tab | repro: add a reminder for today, open Dashboard, look at the Reminders widget | measured: 0 checkboxes, rows are one button each | cause: frontend/js/dashboard-cards.js:555 | fix: give each row the reminder list's own done check (same Undo toast) | size: S
- [medium] [missing] First run has no way to bring a notebook from another computer: the setup card takes a password only, and restore is in Settings after a password and an empty notebook exist | repro: fresh data dir, read the setup and welcome cards | measured: setup card controls are password, repeat, button; welcome card has name, recovery key, Skip, Get started | cause: frontend/index.html:307 | fix: one quiet "Bring a notebook or backup in" link on the welcome card that opens Settings, Import & export | size: S

## Tasks (Notes, Tasks)
Drove: add, Enter for next, paste a list, task sheet, row menu, right-click, drag, filter. Read: tasks-view.js, list-kit.js, navigation.js. Not reached: projects, sub-task limits, print. (Retracted: an earlier "no drag reorder" line; the hover grip does drag, with Undo.)

- [high] [bug] Pasting a list of lines into "Add a task" (or a list's "Add a line") makes one item with the lines run together | repro: copy "alpha\nbravo\ncharlie", Ctrl+V in the add box, Enter | measured: one task "alpha bravo charlie"; a goals list gave one line "eggs flour sugar" | cause: frontend/js/list-kit.js:88 (a text input joins the lines) | fix: on paste of several lines, add one item per line, with one Undo | size: S
- [medium] [ux] A task row has no right-click menu, while reminder, note and library rows do | repro: right-click a task | measured: no menu opens; the same actions are behind the row's ... | cause: frontend/js/navigation.js:117 (task rows not in ROW_MENU_HOSTS) | fix: add `.task-row` to the hosts | size: S
- [medium] [missing] No way to select several tasks, goals lines or reminders to finish, move or delete together (notes have Select) | repro: Ctrl+click and Shift+click rows in Tasks and Reminders | measured: nothing is selected, no bulk bar | cause: frontend/js/tasks-view.js, shell-reminders.js | fix: reuse the notes list's selection bar with Done, Move, Delete | size: M
- [low] [missing] The Tasks list cannot be searched or sorted by date or priority; its only control is Open, Someday, Done | repro: open Notes, Tasks | measured: one select, no search field | cause: frontend/js/tasks-view.js | fix: a filter box and "Sort by" in the head, as Contacts has | size: S

## Reminders
Drove: sentence entry, repeats, right-click, tick, Ctrl+Z, list menu, calendar link. Read: quickadd.js. Not reached: firing while hidden (notifications blocked headless), alerts, .ics round trip.

- [high] [ux] A reminder with a day and no time is not accepted ("What time on Fri, Jan 1?"), and typing the next sentence throws the first away | repro: type "pay rent every month on the 1st", Enter; then type "water plants every tuesday and friday", Enter | measured: neither is saved; toast "Left out “pay rent every month on the 1st”: it had no time." | cause: frontend/js/quickadd.js:377, :428 | fix: save a day-only reminder at a default time (an all-day or 9:00, shown and editable), as a second Enter | size: M
- [low] [unexpected] Double-clicking a reminder's words does nothing | repro: double-click "Call mum" | measured: no editor, focus stays on the page | cause: frontend/js/shell-reminders.js | fix: double-click opens Edit | size: S

## Goals and lists (Notes, Goals)
Drove: new list, add lines, double-click, right-click. Read: goals-view.js, routes_goals.py. Not reached: goal steps with a target day, repeats, Use again.

- [high] [missing] A list line or goal step cannot be renamed: the row has only a checkbox and a remove cross, though the server accepts new text | repro: New list, add "bread", try to change it | measured: no edit control; `ItemUpdate.text` exists (routes_goals.py:66), the only PATCH from the page sends `done` | cause: frontend/js/goals-view.js:179 (itemRow) | fix: press or double-click the words to edit in place, Enter saves, with Undo | size: S
- [medium] [unexpected] Double-clicking a line's words to fix it ticks it off instead | repro: double-click "bread" in a list | measured: checked false before, true after | cause: frontend/js/goals-view.js:187 (the words are the checkbox's label) | fix: with renaming added, give the words to editing and leave ticking to the box | size: S

## Calendar (Timeline tab)
Drove: month, day, double-click add, drag a reminder to a past day (refused with a clear toast). Not reached: week view, events with an end, drag to create.

- [medium] [misplaced] Somebody looking for a calendar finds no tab of that name: it is the third icon inside "Timeline", or the Calendar button in Reminders | repro: read the top tabs on first run | measured: tabs are Dashboard, Notes, Chat, Graph, Library, Timeline, Reminders | cause: frontend/index.html (tab label) | fix: name the tab "Calendar" or "Timeline and calendar", and add a "Calendar" palette row if absent | size: S

## Contacts (Library, Contacts)
Drove: new contact, add a field, the card's menu, calendar. Read: contacts.js. Not reached: private contact, interactions log, events naming them.

- [medium] [ux] "Contact details" says "No phone, email, address or link yet" with no button to add one; it is under the card's ..., Edit | repro: New contact, read the card | measured: the section has no control | cause: frontend/js/contacts.js:419 | fix: an "Add a phone or email" button like "Add a field" | size: S
- [low] [ux] "Add a field" disappears once one field exists, so the second field is found only through ..., Edit | repro: add a Birthday field, look for a second | measured: the button is made only when `page.fields.length` is 0 | cause: frontend/js/contacts.js:421 | fix: keep the button always | size: S
- [medium] [missing] A contact's birthday never shows in the calendar or home | repro: contact field Birthday "28 December", open December month view | measured: 28 December is empty (reminders on 22 and 23 show) | cause: frontend/js/contacts.js (fields are free text, nothing reads them) | fix: a "Birthday" field with a date picker that the calendar draws each year | size: M
- [medium] [missing] Contacts cannot be imported or exported as vCard; a person with a phone address book types each one | repro: Library, Contacts, look for Import | measured: head has search and sort only; no `vcf` or `vcard` in frontend or routes | cause: frontend/js/contacts.js | fix: "Import a .vcf" and "Export" in the list's ... menu, as the reminders list has for .ics | size: M

## Boards and mind maps
Drove: new board and map, double-click text, paste a list, duplicate, undo, select all, copy and paste, find, canvas and card right-click, menus, drop picture and text file, outline paste into a map, map export dialog, search for a topic. Read: boards-gallery.js. Not reached: touch drawing, present mode, snapshots restore, middle-click pan.
Has and works: list paste to stickies or an outline, Tab/Enter map entry, templates, right-click menus, export to many formats including OPML/FreeMind/XMind, map import, topics found by Ctrl+P, drop picture or PDF.

- [low] [unexpected] double-clicking a board card (the habit for "open") opens the board with a new text box being typed into where the second click landed | repro: Library, Boards & maps, double-click the middle of a card | measured: document.activeElement is `div.wb-text-content`, contentEditable (2 of 2 runs; the empty box is dropped on leaving) | cause: frontend/js/boards-gallery.js:260 opens on the first click, the second reaches the canvas | fix: ignore canvas double-click for ~500 ms after opening from the gallery | size: S

## Graph
Drove: 7 notes with 3 links: click, double-click, right-click, hover, highlight search, Options, ⋯ menu, note card and its ⋯. Read: graph-canvas-select.js. Not reached: drag to pin, lasso, path trace, large graphs, keyboard only.
Has and works: highlight search centres the hit, note card with edit tags and links, filters, layouts, minimap, saved views, PNG export.

- [low] [ux] a dot has two menus that differ: right-click gives Open, Pin, Focus, Add to selection, Hide; the card's ⋯ has Link to, Remind me, Favourite, Move to the bin, so binning or linking from a right-click is not possible | repro: Graph, right-click a dot; then click the dot and open ⋯ | measured: 5 items against 8, none of link/remind/favourite/bin in the first | cause: frontend/js/graph-canvas-select.js:535 builds its own list; graph-popup-more.js:461 builds the other | fix: build the right-click list from the card's list plus the map-only items | size: S
- [medium] [bug] a right-click or ⋯ menu left open survives Back (and mouse back button): it floats over the next page with its "Move to bin" and Snooze still aimed at the hidden item | repro: Reminders, right-click a row, press the browser Back button; same with a graph card's ⋯ | measured: `.action-menu:not(.hidden)` 1 before and 1 after, page now #/chat, 2 of 2 surfaces | cause: frontend/js/router.js:235 popstate closes overlays (routerBackHook) but never `closeActionMenus` | fix: close action menus on every view change | size: S

## Chat and Ask
Drove (no model): ten questions incl. reminders, to-dos, birthday, lists, goals, yesterday, export help, two write asks; ArrowUp recall, draft across reload, message and answer actions, chat row and header menus, delete with Undo. Read: composer_goals.py, markdown.js. Not reached: a real model, attachments, voice, Ask page, Agent and Plan.
Has and works: answers reminders/to-dos/birthdays from the data, confirm before writing, recall, edit/copy/regenerate/fork/speak, export as Markdown, save as document.

- [high] [bug] every answer that names a goal or goal list shows raw link syntax, e.g. "[Shopping](#/notes/goals/1): 2 items." | repro: make a goal and a list, ask Chat "what are my goals?" or "what is on my Shopping list?" | measured: `<strong>` text is `[Run 100 km](#/notes/goals/2)` and `[Shopping](#/notes/goals/1)`, 2 of 2 goals, not clickable | cause: src/tessellate/ai/composer_goals.py:97 (also :74, :84, :103) bolds the title, chat_named_links then links inside the bold, and frontend/js/markdown.js bold text is not re-read for links | fix: emit `[**title**](address)` as composer_sources.py:30 does | size: S
- [low] [copy] "what did I write yesterday?" says "Nothing I found was written yesterday." and then shows a card for an unrelated note written today, with no sentence saying why | repro: ask it in a notebook with notes written today only | measured: card "Buy milk · Written 22 December 2026 · Words 2" under the sentence | cause: src/tessellate/ai/composer_phrases.py:224 (recall_none) has no line introducing the card | fix: say "The newest is from today:" or drop the card | size: S

## Guide, help, notifications, clock
Drove (no model): ten how-do-I questions in the Guide, the bell, a reminder coming due, a 10 minute timer across a reload, bulk select. Not reached: the Help overlay pages, alarm and stopwatch, sound, companion.
Has and works: Guide answers with a place and a button; bell keeps Undo; clock does timers, stopwatch, alarms, takes "timer 10 minutes" in Ctrl+K and survives reload.

- [medium] [ai] the Guide answers "how do I rename a task?" with "Say it in Chat: rename the gym note to Strength plan", a note rename; a task is renamed by clicking its title | repro: status bar Guide, ask it | measured: answer text "Say it in Chat: “rename the gym note to Strength plan”. Go to Chat"; topics shown "Rename a note, Reminders, Editor offers" | cause: the Guide answers from the note-rename chat act (src/tessellate/ai/act_registry.py:176); the Tasks topic lists rename without saying how | fix: add the click-the-title step to the Tasks topic and match it for task questions | size: S
- [low] [ai] "how do I add a tag to many notes?" is answered with the one-note way only, though Notes, Select has a Tags button for all ticked | repro: ask the Guide; then Notes, Select, Ctrl+A | measured: answer names a note's own row or Capture; the bar shows "7 selected · Tags". (Its "type #word to tag" line is also untrue while editing, L-general-4616.) | cause: src/tessellate/ai/help_topics_core_mid.py:430 | fix: add the Select, Tags sentence | size: S
- [low] [missing] the bell's "Came due" notice offers Open and Done, no Snooze, though the system notification and the reminder's menu both snooze | repro: make a reminder a minute ahead, open the bell when it is due | measured: buttons "Open", "Done" | cause: frontend/js/status.js:625 | fix: add Snooze 10 min beside Done | size: S

## Settings, appearance, keyboard, backup, sync
Drove: settings search (18 words), Import & export expanded, shortcuts list (?), theme and text size rows. Not reached: restore from a file, pairing a second computer, screensaver. Updates: Ctrl+K "update" leads to Settings, About (no check run, offline).
Has and works: searchable settings, rebindable shortcuts with a filter, full backup, daily backup with Restore, imports from Notion, Obsidian, Evernote, Apple Notes, Readwise, Kindle, two ways to sync.

- [low] [ux] searching settings for "dark" lists Night shift, "check what it learned each night", a night cap and Dim after above the dark mode switch (named "Mode"), and the pane jumps to "What it knows about you" | repro: Settings, type "dark" | measured: Mode is 6th of 8 results | cause: frontend/js/settings-find.js:122 treats "night" and "dark" as one word and scores them alike | fix: score the typed word above its synonyms | size: S

## Phone width and companion
Drove: 11 views at 390x844 (notes, tasks, goals, reminders, timeline, graph, chat, library, contacts, a board, settings); companion shown with Ctrl+Shift+Y and right-clicked. Not reached: touch gestures, soft keyboard, companion on the desktop.
No finding: page width 390 on all 11 views; the companion has a full menu (stay, tuck, reset, size, quieter, hide).

## The jobs, as driven
Format: job: first place looked, result, presses. "read" = seen in the page or code, not driven.
- Home: 1 quick access, New note, yes, 1 to start; 2 Reminders widget, yes, 0; 3 same widget, no; 4 Customise/Widgets, yes; 5 home search box, yes, 1.
- Tasks: 6 add box, yes, Enter; 7 add box, no (one item); 8 click the words, details sheet, yes, 1; 9 hover grip, yes, 1 drag; 10 and 11 reminder sentence, yes; 12 not verified; 13 row menu, read; 14 Done filter, read; 15 Ctrl/Shift+click, no; 16 toast Undo, yes, 1; 17 list head, no search or sort; 18 not tried.
- Reminders: 19 sentence, yes; 20 row menu yes, bell no; 21 row menu Edit, read; 22 sentence, yes if a time is given; 23 not verifiable headless.
- Goals: 24 Goals tab, yes; 25 not tried.
- Calendar: 26 Timeline, third icon, yes, 2; 27 double-click a day, yes; 28 drag, yes; 29 event fields in the form, read; 30 and 31 list menu, read; 32 month/year head, read; 33 week span, read.
- Contacts: 34 New contact, yes; 35 no; 36 no; 37 not tried.
- Boards: 38 double-click, yes; 39 paste, yes; 40 Ctrl+C/V, yes; 41 Ctrl+Z, yes; 42 export dialog, yes; 43 Tab/Enter, yes; 44 Ctrl+P, yes.
- Graph: 45 click then card, yes; 46 highlight search, yes; 47 right-click, yes (short menu); 48 export PNG, read.
- Chat: 49 yes; 50 and 51 message actions, read; 52 rename/delete yes, search read; 53 Save as document, read.
- Bell, clock: 54 header bell, yes, 1; 55 Ctrl+K "timer 10 minutes", yes.
- Settings and the rest: 56 yes; 57 header moon, yes, 1; 58 Appearance, read; 59 "?", yes, 1; 60 pencil, read; 61 Import & export, read; 62 note history and daily backups, read; 63 Import from another app, read (OneNote unnamed, L-general-4636); 64 Sync panel, read; 65 About, read; 66 status bar Guide, yes; 67 yes.

## Compared with the apps people come from
From my own knowledge of them; their help pages were not fetched.
| Feature (app) | Here |
|---|---|
| Command palette, quick open (VS Code, Obsidian) | has |
| Wiki links, graph, templates, daily note, web clipper (Obsidian, Notion) | has |
| Natural-language and repeating reminders, sub-tasks, drag order (Todoist) | has |
| Paste lines as separate tasks, multi-select, task search and filters (Todoist) | lacks, missed |
| Rename a checklist line in place (Apple Notes, Todoist) | lacks, missed |
| Month, week, drag to move, .ics in and out (Google Calendar) | has, hard to find (no calendar tab) |
| Birthdays on the calendar, vCard (Google Calendar, phone contacts) | lacks, missed |
| Stickies, connectors, mind map, export (Miro) | has |
| Version history, bin, undo (Word, Notion) | has |
| Open an existing notebook on first launch (Obsidian) | weaker: only after setup |
| Right-click everywhere (VS Code, OneNote) | weaker on task rows and graph dots |
| Shared calendars, invites, live co-editing, cloud sync, plugin market | lacks, rightly: offline, local, one person |

## Top fifteen
1. [high] Pasted list becomes one task or line (tasks, goals).
2. [high] Chat answers about goals and lists show raw link syntax.
3. [high] A list line or goal step cannot be renamed.
4. [high] A reminder with a day and no time is dropped by the next sentence.
5. [medium] An open right-click menu survives Back and floats over the next page with Move to bin.
6. [medium] A contact's birthday never reaches the calendar or home.
7. [medium] The home Reminders widget cannot tick or snooze.
8. [medium] Double-clicking a list line to fix it ticks it.
9. [medium] No multi-select for tasks, lines or reminders.
10. [medium] First run cannot restore a notebook from another computer.
11. [medium] Task rows have no right-click menu.
12. [medium] No vCard import or export.
13. [medium] No tab or obvious door called Calendar.
14. [medium] Guide answers "rename a task" with a note rename.
15. [medium] Empty contact details have no add button.
