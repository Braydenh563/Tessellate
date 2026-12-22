# a-gap2: doing and seeing, from a new person's side

Commit audited: 4df9217c. Fresh data folder, Chromium 1440x900 unless said, no AI model.

## What I expected before looking (forty jobs)

Home: 1 see today at a glance; 2 rearrange or hide what is there; 3 start any new thing from one button; 4 get back to what I had open.
Tasks: 5 type a task and press Enter for the next; 6 paste a list and get one task a line; 7 tick, untick, undo; 8 drag to reorder; 9 sub-tasks; 10 due date and time in plain words; 11 repeat; 12 priority; 13 group into a list or project; 14 rename in place; 15 select several and move or finish them; 16 see what is finished; 17 print or export the list; 18 snooze.
Calendar: 19 month, week, day views; 20 click a day to add; 21 drag an event to another day; 22 stretch an event to make it longer; 23 all-day and several-day events; 24 import an .ics; 25 export or subscribe; 26 birthdays; 27 jump to a date; 28 print a month.
Goals: 29 a number to reach and a bar; 30 a date; 31 link tasks to a goal; 32 history of progress.
Contacts: 33 import a .vcf or CSV; 34 export; 35 birthdays remind me; 36 see everything about a person; 37 merge doubles.
Boards, maps, graph: 38 Miro basics (sticky by double-click, colour, group, align, lock, duplicate, undo, zoom to fit, export PNG or PDF); 39 Tab and Enter in a map; 40 export and import a map; 41 find a note in the graph, filter, open.
Chat and Ask: 42 ask, stop, edit my question, search old chats, rename, delete, export, copy; 43 start from a note.
Guide and help: 44 what is new, a shortcut list, search help. Clock: 45 timer, stopwatch, alarm, focus session.
Settings and look: 46 search settings, dark, text size, reset, language and date form. Safety: 47 back up, restore one thing from last week, move to a second computer, change the password.
Phone: 48 all of it at 390 wide. Keyboard: 49 everything without a mouse.

## Tasks (Notes, Tasks)

Drove: finding it (Reminders first, then Ctrl+K "tasks"; third place looked, 3 presses), Enter for the next one, words with a day, repeat and priority, paste a list, projects, details, menus, right-click, drag, tick, undo. Read: tasks-view.js, routes_note_tasks.py. Works as hoped: Enter keeps the box open, "tomorrow", "every day at 8am" and "high priority" are read, tick has Undo. Not reached: sub-task nesting past two levels.

- [high] [bug] Ticking a task that repeats finishes it for good: the box stays ticked, its due chip goes, the reminder is not moved on, and tomorrow the bell rings for a task that is shown as done | repro: Tasks, add "water plants every day at 8am", tick it | measured: the row loses "Wed, Dec 23, 8:00 AM", project says "1 of 4 done"; GET /reminders still has `Water plants, 2026-12-23T08:00, done false, daily` | cause: src/tessellate/api/routes_note_tasks.py:182 skips every repeating reminder and nothing unticks the line | fix: a tick on a repeating task rolls its reminder on (the /complete path) and leaves the box open with the next date and "Done, next on Thu" | size: M
- [medium] [data] A task's priority does not reach its reminder: High in Tasks, Normal in Reminders and in the bell | repro: add "mow lawn tomorrow high priority" in Tasks, open Reminders | measured: chip "High" on the task; reminder 4 `priority normal` | cause: frontend/js/tasks-view.js:94 types `priority: "normal"`; the Details change at :268 writes only the note | fix: send the task's priority when the reminder is made and when it changes | size: S
- [medium] [missing] A pasted list becomes one long task | repro: copy "- sand it / - prime it / - two coats" (three lines), paste in Add a task, Enter | measured: one row "- sand it - prime it - two coats" | cause: the add field is a one-line input with no paste handling (list-kit.js add line) | fix: a paste of more than one line adds one task a line, bullets and boxes stripped, one Undo for all; the same in a goal's steps and the Reminders box | size: S
- [medium] [missing] No "today" or "this week" over the projects, no order by date and no search: Tasks can only show Open, Someday or Done, project by project | repro: add dated tasks to two projects, look for what is due today | measured: the one filter has 3 choices; a task due tomorrow in the second card stays under the undated ones | cause: tasks-view.js inView | fix: add Due (today, next 7 days, overdue, in date order across projects) to the filter, and the shared find field | size: M
- [medium] [missing] Several tasks cannot be chosen at once to finish, move, date or delete | repro: Shift-click, Ctrl-click, long look in the menu | measured: a click always opens Details; no select row | fix: the list's select mode from Notes with Done, Move to project, Set a day, Delete | size: M
- [medium] [unexpected] A task cannot be dragged to another project though its grip lifts it: it drops back with no word. Only Details has Project | repro: drag "dig pond" from Garden on to Inbox | measured: both cards unchanged, no toast | cause: tasks-view.js:347 looks for siblings of its own card only | fix: let the row land in another card (the Details move does the write already), and add Move to... to the row's menu | size: S
- [medium] [ux] New project asks two questions one after the other, and Cancel on the second throws the project away without a word | repro: New project, "Kitchen", Next, Esc | measured: no Kitchen card, no toast | fix: make the project with its name and open its Add a task line | size: S
- [medium] [missing] A project cannot be renamed, finished, put in order, printed or deleted from Tasks: its menu is "Open the note" and "Add a task" | repro: the card's three dots | fix: Rename, Move up and down, Mark all done, Hide when done, Print or copy as a list, Delete (to the bin), all writes on the note | size: M

## Reminders

Drove: adding in words, the undated case, three lines at once, list, menus, right-click, editing, snooze, undo, .ics rows, search. Not reached: a real system notification (blocked here).

- [high] [bug] An event cannot be moved to a later day from its edit form: Save answers "The event's end is before its start." and the form has no End field to mend it | repro: an event Tue 9:00 to 12:00, Reminders, Edit, When to Thu, Save | measured: 422, event unchanged; the form's fields are Reminder, When, Repeat, Alert, Priority, Importance, Place, People, Details | cause: reminder-edit.js:131 sends due_at alone | fix: show End in the form when it is an event and keep the length when only When moves (dragging in the calendar already does) | size: S
- [high] [data] Snoozing an event changes its length: a three-hour one became six days long | repro: the same event, right-click, Snooze to tomorrow | measured: 29 Dec 09:00 to 12:00 became 23 Dec 09:00 to 29 Dec 12:00 | cause: reminder-edit.js:200 snoozeReminderTo sends due_at alone | fix: move end_at by the same amount; do it in the PUT route so every caller is right | size: S
- [medium] [ux] The list never shows that a thing is an event: no end, no place, same row as a reminder | repro: make an event 9 to 12 | measured: "Tue, Dec 29, 9:00 AM · in 7 days" | fix: "9:00 AM to 12:00 PM", the calendar icon, and the place | size: S
- [medium] [missing] A thing to do with no date cannot be written in Reminders: it asks "Remind you when?" and the words stay unsaved; nothing says that Notes, Tasks takes it | repro: "water plants", Enter | measured: box still holds the words, no row | fix: next to the question offer "Keep without a date", which adds it to the Tasks Inbox | size: S
- [medium] [missing] Three reminders on three lines are refused as "That names two days. Which one is it? For both, add them one at a time." (there are three) | repro: paste "Email Ann friday 10am / Book dentist next monday 2pm / Pay rent 1 jan 9am" and Add | cause: ai/recognise_reminders.py:416 | fix: a line each in a many-line box is a reminder each, listed before saving, one Undo | size: S
- [medium] [missing] No choosing several reminders at once to finish, move to a day or bin (Files, Images and Notes have it) | repro: Shift-click, Ctrl-click, right-click, the three dots | measured: the page's menu holds two .ics rows and nothing else | fix: the shared select bar | size: M
- [low] [ux] "Import a calendar (.ics)" is behind three unlabelled dots and Ctrl+K cannot find it: "ics", "calendar" and "import" give Copy diagnostics, Statistics and markdown | repro: type them in Ctrl+K | cause: app-features.js has no row for reminders-import-ics | fix: a palette row for import and export of a calendar, one for Calendar itself, and the import listed in Settings, Import & export | size: S

## Calendar and timeline

Drove: month, week, day, click a day, double-click a time, both kinds in the add sheet, drag to another day and hour, undo, several-day events, options, jump to a date. Works as hoped: drag keeps the length and Ctrl+Z puts it back, holidays, double-click on a time fills the time.

- [high] [bug] The calendar will not add anything unless the words themselves hold a time: with Day and Time already filled in, "Dentist" and Add answers "Remind you when?" (Event tab: "When is it?") and saves nothing | repro: Timeline, calendar, Day, double-click 2 PM, type Dentist, Enter; then press Add; then "Call the dentist" | measured: sheet stays, 5 reminders before and after; "Call the dentist at 3pm" saves | cause: frontend/js/timeline-cal-add.js:161-162 stops on `slots.ask`, the question the Reminders form already ignores through QA_NOTHING_SAID (quickadd-edit.js:243) | fix: when no day or time is in the words, the sheet's own fields answer | size: S
- [high] [missing] A repeating reminder is on the calendar once: a daily one shows on tomorrow alone, so next week looks free | repro: "water plants every day at 8am", open Week and press Later week | measured: "Water plants" on 23 Dec only, 0 on the seven days after | fix: draw the coming times of a rule in the window shown (faint, the first one real), move or finish only the next | size: M
- [high] [bug] Times in words with a start and an end are ignored for an event: "Conference from 9am to 11am" is saved at the hour that was clicked, with the words left in its name and no end | repro: Day view, double-click 3 AM, Event, those words, Enter | measured: `7, Conference from 9am to 11am, 2026-12-29T03:00`, end null, toast "Event added." | cause: the event reading takes one time ("Lunch with Sam at 1pm") | fix: read "from X to Y", "9-11am" and "for 2 hours" into start and end | size: M
- [medium] [unexpected] A press on something in the calendar throws you out to the Reminders list with its tick box focused; there is no card with what, when and Edit, and the way back is lost | repro: Week, press "Call the dentist" | measured: the tab changes to Reminders | fix: a small card at the item: title, times, place, Edit, Done, Move to bin, Open in Reminders | size: M
- [medium] [ui] An event is not a block: three hours are three separate lines ("9:00 AM to 12:00 PM C...", "Conference", "Conference"), each 24 px in a 60 px hour, and its edge cannot be pulled to make it longer | repro: a 9 to 12 event in Week | measured: rows at y 306, 366, 426, height 24 | fix: one block from start to end, name first, side by side when two overlap, a handle at its foot | size: L
- [medium] [missing] No all-day: a holiday from Wed to Sat starts at "12:00 AM", so in Week the first day of it is out of sight above 8 AM while the other days show in the All day row | repro: an event 30 Dec to 2 Jan | measured: Wed 30's All day cell empty; the item at y -234 | fix: an All day tick in the add sheet and the edit form; anything covering a whole day goes in that row | size: M
- [medium] [missing] No jump to a date and no year: to reach March 2027 press Later three times; the month's name is not a button and "march 2027" in the find field does nothing | repro: calendar, press "December 2026" | measured: nothing opens | fix: the title opens the date picker the app has | size: S
- [low] [bug] Adding something in Day view scrolls the day back to midnight, so the thing just added is out of sight | repro: Day at 8 AM, add at 3 PM | measured: scrollTop 0 after | fix: keep the scroll, or bring the new one into view | size: S
- [low] [ux] The calendar add sheet has no repeat and no alert, the Reminders form has both | repro: open both | fix: the same More options fold | size: S

## Home, notifications and Ctrl+K

Drove: first run (password, "Your notebook is ready", name, folder, recovery key), the home page, Customise, the widget list (39), the bell, about thirty Ctrl+K searches. Read: `dash-*.js`, `app-features.js`. Not reached: a home page with months of notes, the tour from start to end. First run is short and good.

- [medium] [missing] The home page cannot show the day: of 39 widgets none is a calendar or today's agenda, and none is Tasks ("Unfinished" lists notes with open ticks, not the tasks) | repro: Customise, Widgets, look for calendar, today, tasks | measured: 0 of 39 | fix: a Today widget fed by the same list Reminders and Tasks use, in time order, each row with its tick | size: M
- [medium] [ux] A reminder on the home page can only be opened, not ticked, and opening it leaves for the Reminders tab | repro: make a reminder for tomorrow, go Home, press it | measured: lands on Reminders, 2 presses and a change of tab to finish one thing | fix: a tick box on the row, the same one Reminders has | size: S
- [medium] [copy] The raw mark for priority is read back to the person: home's Recently added and chat's answer to "What do I need to do tomorrow?" both print "Mow lawn !high" | repro: add a task with High, look at Home, ask the chat | measured: "Mow lawn !high" in both, while Tasks and Reminders show a chip | cause: the note's text is shown without the task-mark cleaning Tasks does | fix: one shared clean-up for a task line wherever a note is quoted | size: S
- [low] [copy] The bell says "Ticked a task." with no name, twice in a row, so the list cannot be used to find what was ticked by mistake | repro: tick two tasks, open the bell | measured: two identical rows | cause: frontend/js/tasks-view.js:204, 398 and frontend/js/read-tasks.js:212 | fix: "Ticked Order seeds" | size: S
- [medium] [ux] Ctrl+K cannot find some plain words for things the app has: "ics" and "calendar" miss the calendar import, "restore" gives chat sentences and no "Restore a full backup", "startup" and "what's new" give nothing or five rows starting with New | repro: Ctrl+K, type each | measured: 5 of about 30 everyday words | cause: frontend/js/app-features.js holds the names, not these words | fix: add the words people use as keywords; put a setting or a page above "Say it in Chat" rows | size: S
- [low] [unexpected] "1 run" in the bottom bar opens the agent's activity and shows "Loading the search model": a new user with no model has never run anything | repro: first start, press "1 run" | measured: 1 run after no act by the person | fix: count only work the person asked for, and leave the chip out at nought | size: S

## Goals and lists (Notes, Goals)

Drove: a goal with steps, a list, finish, repeat, use again, delete, filters. Read: `goals-view.js`, `routes_goals.py`. Not reached: a repeating list over a week's end. The bigger gap (goals hold no numbers) is L-general-3070, which only speaks of the chat: the Goals page has no number either, so "read 24 books" is a tick box.

- [medium] [missing] A step cannot be changed once written: no rename, no day, no order, no move to another goal; a spelling slip means remove and type again, and a double-click ticks it instead | repro: new goal, add "Run 5k", try to change it to "Run 6k" | measured: controls on a step: tick and remove | cause: frontend/js/goals-view.js:212 sends only `done`; the PATCH in src/tessellate/api/routes_goals.py already takes `text` | fix: click the words to edit, the grip Tasks has to reorder | size: S
- [medium] [unexpected] A day in a goal's name or step is not read, though Tasks and Reminders read the same words: "Run a half marathon by 30 april" has no target day and "Run 10k by 1 march" never reminds | repro: New goal with those words | measured: `target_date` "" in GET /goals | fix: run the same date reader the task box uses and offer the day as a chip | size: S
- [medium] [bug] Three lines pasted into a list become one item | repro: New list Groceries, copy eggs, flour, butter on three lines, paste, Enter | measured: one item "eggs flour butter" | fix: one item for each line, as boards already do ("Pasted 3 stickies") | size: S
- [medium] [misplaced] Five places hold things to do (Reminders, Tasks, Goals' lists, Promises and ticks in notes) and none names the others; a shopping list lives under Goals, where nobody looks | repro: as a new user, look for a place for a shopping list | measured: looked in Tasks, Library, New menu, then Goals; the chat calls it "the goal Groceries" | fix: name the sub-tab "Goals and lists", say list for a list, and add one line in Tasks' empty state pointing there | size: S

## Contacts (Library, Contacts)

Drove: new contact, details, fields, log, search, sort, asking the chat for a number (right in 600 ms). Read: `contacts*.js`, `routes_contacts.py`. Not reached: a book of hundreds. The "next birthday" line on a person's page is already briefed (w-libpages-1222); these two are not.

- [high] [missing] An address book cannot be brought in or taken out: no vCard and no CSV, so a person with 200 contacts on their phone must type each one | repro: Contacts, every menu; Ctrl+K "import contacts"; Settings, Import & export | measured: no match for vcard, .vcf or BEGIN:VCARD in src or frontend | fix: read and write .vcf (every phone and mail app exports it) with the "what it found" step the other imports have, in Contacts' menu and in Settings | size: M
- [medium] [missing] A birthday on a contact does nothing: it is not on the calendar and makes no reminder | repro: Ann Lee, field Birthday "28 December 1990", open December in the calendar with only reminders off | measured: nothing on 28 December | fix: a Birthday field with a day, drawn each year on the calendar under a Birthdays kind, with "Remind me" on it | size: M
- [medium] [missing] Two contacts with the same name are kept side by side with no word, and nothing joins them into one | repro: New contact, "Ann Lee", Keep contact, with an Ann Lee already there | measured: GET /contacts returns three named Ann Lee, no notice in the form or after | cause: no name check in src/tessellate/api/routes_contacts.py; no merge anywhere in frontend/js/contacts.js | fix: "Ann Lee is already here: open, or keep both" in the form, and "Join with another contact" in the row's menu | size: M

## Clock

Drove: a 10-second timer to its end, the stopwatch, the alarm sheet, a timer asked for in chat. No fault in the clock itself.

- [medium] [ui] The clock opened from the chat covers the chat's own Send button, and stays on top of Settings when that opens | repro: 1440 wide, ask "Set a timer for 5 minutes", then try Send or the persona button | measured: clock from x 977 to 1424 and y 208 to 847, Send at x 1254 to 1313, y 796; elementFromPoint there is `clock-pane` | cause: the corner panel always takes the bottom right | fix: when opened from Chat, take the side the message box is not on, or stop above the box; drop behind a window that opens later | size: S
- [low] [ux] "Set a timer for 5 minutes" in chat only fills the clock in and waits for Start, two more presses than any other clock | repro: ask it | measured: "Opening the Clock with 5 minutes ready. Press Start to begin." | fix: start it, with Undo, since a timer harms nothing | size: S

## Boards and mind maps

Drove: a board from nothing (text, stickies, paste of three lines, lock, delete all, undo, delete the board, bring it back), every board menu, the export dialog; a mind map by keyboard only, paste of an indented outline, right-click, exports. Read: `whiteboard-*.js` where named. Not reached: real pens, present mode, boards of hundreds. Both are the strongest part of the app against Miro and XMind: 12 kinds of export, votes, timer, templates, history.

- [high] [bug] Ctrl+Shift+L does two things at once: it locks the sticky and turns the whole app dark | repro: board, select a sticky, Ctrl+Shift+L (the key its menu shows) | measured: "Locked it." and `data-theme` light to dark in one press, every time | cause: frontend/js/whiteboard-commands.js:322 and frontend/js/settings-wiring.js:940 own the same key; whiteboard-menus-keys.js:91 does not stop the event | fix: the board takes the key when it is in front, or the theme gets another | size: S
- [high] [data] The same key still reaches a board you have left: in the Library's list, with no board open, it unlocks everything on the last one | repro: open Trip plan with one locked sticky, press Boards, Ctrl+Shift+L | measured: toast "Unlocked 1 item." on the Library page, and the theme changed too | cause: whiteboard-menus-keys.js:91 does not check that the board is on screen | fix: leave at once when no board is shown; check the other keys there the same way (Ctrl+Shift+G) | size: S
- [medium] [missing] What was worked out on a board cannot become things to do: a sticky has no "Make a task", "Remind me" or "Make a note" | repro: right-click a sticky | measured: Copy, Cut, Duplicate, Comment, Link, Export, Save to the library, Lock, Order, Delete | fix: "Remind me" and "Make a note" on one or more stickies, reusing the reminder sheet a board's card already opens | size: M
- [low] [unexpected] Right-click on a mind map topic opens a wheel of six while every other right-click in the app opens a list; Copy, colour and stamps need "More", and Shift+F10 on the same topic gives the list | repro: both on one topic | measured: wheel 406 px across, over the topics beside it | fix: the list on right-click, the wheel on touch hold | size: S
- [low] [ux] A mind map from another app can be brought in only by dropping the file: New offers Whiteboard, Mind map and From a template | repro: Library, Boards & maps, the arrow beside New | measured: 3 rows, no import, though OPML, FreeMind and XMind are read | cause: frontend/js/whiteboard.js:1338 | fix: "From a file" as the fourth row | size: S
- [low] [ui] A board's picture in the Library keeps the look it was last seen in: a black card in a light Library | repro: draw in dark, go back in light | measured: seen at 1440, one card of one | fix: draw it on paper colour in both looks | size: S

## Graph

Drove: 2 and then 10 notes with links, find, open, right-click, Options. Read: nothing. Not reached: hundreds of notes. Find, step through matches and open are clear.

- [medium] [ux] With hashtags and no categories the whole map is one grey, so it says nothing until Options is found | repro: 8 notes with #house, #travel, #food, #money, open Graph | measured: 10 of 10 dots grey, the key says "Uncategorised" | fix: when fewer than two categories are in use, colour by first tag, which Options already has | size: S
- [low] [idea] Options asks a new user to choose among 10 layouts and 9 colourings before any of them has been explained | repro: Graph, Options | measured: Force, Tree, Radial, Arc, Map of meaning, Treemap, Tessellation, Matrix, Timeline, Subway | fix: show Force, Tree and Timeline, the rest under More | size: S

## Chat and Ask (no model)

Drove: about 25 questions and acts at 1440 and 390, message menu, chat menu, side list, search in chats, a note as the start. Works as hoped: right dates, phone numbers and sums; every change asks first and can be undone; copy, edit my question, delete, regenerate, fork, read aloud, rename, pin, folder, archive, export. Not reached: any answer from a model.

- [medium] [bug] "What is on my calendar next week?" leaves out what repeats: a daily reminder is not among the "three dated items" | repro: "Water plants" every day at 8, ask it | measured: three items named, Water plants not one of them, GET /reminders has it as daily | cause: not traced; the calendar shows the same gap | fix: count each day a repeat falls on, or say "and Water plants every day" | size: M
- [medium] [bug] "What did I write today?" counts boards and maps as notes | repro: 10 notes, one board, one map, ask it | measured: "You wrote twelve notes"; the bottom bar and "How many notes do I have?" say 10 | cause: src/tessellate/ai/composer_voice.py:719-721 counts every view | fix: count notes as notes and name the board and the map apart | size: S
- [medium] [ux] An event is told as a reminder and its end is never said | repro: Conference 9 to 12, Holiday in Rome over several days, ask when each is | measured: "Conference (reminder, 9am)"; "Your reminder for Holiday in Rome is Wednesday 30 December at 00:00" | cause: not traced | fix: "Conference is on Tuesday 29 December, 9 to 12", and "from 30 December to 2 January" | size: S
- [low] [copy] Marks and other names leak into answers: "[[Garden]]", "#house", "goal Groceries" for a list, and two date shapes in one answer ("22 December 2026" and "Dec 22, 2026") | repro: ask about notes with a link and a hashtag, ask about the Groceries list | measured: as quoted | fix: write the link's words, call a list a list, use one date form | size: S
- [low] [ai] A question for one amount gets the whole line: "How much flour do I need for the pizza?" reads out every ingredient | repro: a note with "500 g flour, 325 g water, 10 g salt, 7 g yeast" | measured: whole line, not "500 g" | fix: when the question names one thing on a list of amounts, answer with that amount | size: S

## Guide and help

Drove: 12 questions to the Guide, `?`, Ctrl+K, Settings Help and About. Works as hoped: printing, phone, password, calendar import, birthdays and repeats are answered well; `?` lists every key and lets it be changed. Not reached: the whole tour.

- [medium] [ux] "How do I change the text size?" tells only how to size text in a document, not the app's own Text size | repro: Guide, ask it | measured: no mention of Settings, Appearance, Typography & layout, Text size | cause: not traced to a topic | fix: lead with the app's setting, then the document's | size: S
- [medium] [missing] After an update nobody is told what changed: the Guide says "I don't have help on that" to "What is new in this version?", and Ctrl+K and Settings have no such page; About has the version number and a link to GitHub | repro: ask it; open About, Updates | measured: version 0.8.0, no list of changes in the app | fix: a "What is new" fold in About, Updates, read from the changelog that ships with the app, and a Guide topic pointing to it | size: S

## Settings and appearance

Drove: every pane opened, about 20 searches, clock form, day order, reset, simple mode seen but not used. Works as hoped: search finds font, text size, week, backup, accent; week start, day order, 12 or 24 hours, reset of the look, export of settings. Not reached: "Reset all settings".

- [medium] [bug] Changing Clock to 24 or 12 hour leaves the Reminders list on the old form, even after going to another tab and back | repro: Reminders open, Settings, General, Clock, change, close, Notes, Reminders | measured: list "08:00, 18:00, 15:00" while the app's own formatter already gives "6:00 PM"; right after a reload | cause: frontend/js/settings-controls.js:708 only saves the value, nothing redraws the lists | fix: redraw the open lists when the clock form changes | size: S
- [medium] [ux] Settings search misses plain words, two of them for things that are there: "24 hour" (words of the option itself) and "date format"; "startup" also gives nothing | repro: type each in Settings, Search | measured: "24 hour" lists three help topics and not the Clock row, "date format" six about documents and diagrams, "startup" none; the text indexed for the row is only "clock clock" | cause: the row text built at frontend/js/settings-find.js:112 holds the label, not the choices of its list | fix: add each list's choices and a few plain words per row | size: S
- [low] [ux] No default time or snooze lengths to choose, and no quiet hours | repro: look in General and search "snooze", "quiet" | measured: no such row; nothing about it in the ledger or backlog | fix: one row in General, "Reminders with no time ring at", and one for quiet hours | size: M

## Backup, import, sync, updates and starting

Drove: Import & export, Back up now, list of backups, Updates, first-start questions. Read: the backup routes. Not reached: a real restore, a second computer, an installed copy on Windows or a Mac.

- [high] [missing] The app cannot start with the computer, so reminders are silent until somebody opens it; Maintenance offers a desktop shortcut and nothing else | repro: Settings, About, Maintenance; search "startup" | measured: no such row, and no start-up entry is written anywhere in src or scripts; not in the ledger or backlog (WORLD_CLASS_PLAN has only "delivery when the window is closed", which is smaller) | fix: "Start with this computer, in the background" beside Desktop shortcut, off at first, offered once after the first reminder is made; reuses the shortcut maker | size: M
- [medium] [missing] One note cannot be taken back from a backup: Restore replaces the whole notebook, so mending one spoiled note loses the week since | repro: Import & export, Backups | measured: one button per backup, Restore; "Replaces this notebook with the one in a full backup file" | cause: src/tessellate/api/routes_backups.py has only whole restores | fix: "Look inside": open the backup to read, search it, "Bring this note back" as a copy | size: L
- [low] [missing] A Todoist list cannot be brought in, though notes from seven other places can | repro: Import & export | measured: Markdown, Notion, Obsidian, Evernote, Apple Notes, Readwise, Kindle; none for tasks | fix: read a CSV with a name, a date and a project into Tasks | size: M
- [low] [misplaced] The page called Import & export does not name the calendar import, which is only in the Reminders menu | repro: open the page, look for a calendar | measured: no row | fix: a row that opens the same import | size: S
- [low] [ux] The offer to download search by meaning stays over the bottom right corner until answered and is back at the next start | repro: start, do not answer, start again | measured: covers about 480 by 120 px, over the last week of the month view | fix: show it once, then keep it in Settings, Search and index | size: S

## Phone width

Drove at 390 by 844 with touch: home, notes, reminders and the add sheet, timeline and its month, chat, More, Settings, browser Back. Works as hoped: "Remind me" is the best form in the app (date chips, repeat, priority); Back closes Settings and sheets; nothing scrolls sideways. Not reached: a real phone, 360 wide.

- [medium] [ux] The phone's calendar runs backwards: the last day of the month is on top and the days count down | repro: More, Timeline, Options, Calendar | measured: Dec 30, 29, 28, 27, 26, 25, 24, 23 from top to bottom | cause: frontend/js/timeline-calendar.js:246 sorts newest first for the agenda as for the feed | fix: oldest first in the calendar, opened at today | size: S
- [medium] [ux] The calendar is hard to find on a phone, and the strip of days above the list stops at today, so what is coming looks missing | repro: More, Timeline; press the arrow for later days | measured: later-days button off at 22 December with six things ahead; Calendar is inside Options | cause: frontend/js/timeline.js:1348 | fix: let the strip go on while something is ahead, and put Calendar on the bar | size: S
- [medium] [ux] Home shows a star picture first and Reminders last | repro: home at 390 | measured: "Notebook constellation" at y 412, Reminders at y 1649, two screens down | fix: on a phone put what is due first | size: S
- [low] [ux] Goals, Tasks and Promises are off the right edge of the Notes bar with nothing to say so | repro: Notes at 390 | measured: they sit at x 456 to 590 of 390 | fix: a fade or an arrow at the edge | size: S

## Keyboard and companion

Drove: Tab from the top of home and Reminders, `?`, Ctrl+K, Ctrl+P, the companion's settings. Works as hoped: Tab order is sensible, every key is listed and can be changed, the companion is off until asked for. Not reached: the companion's acts, a screen reader.

- [low] [unexpected] Ctrl+P opens Find anything, not printing, and the calendar, Tasks and Reminders have no Print anywhere | repro: calendar, Ctrl+P; look in Options | measured: the finder opens, the browser's print is not called; no print call in the timeline or reminders files | fix: Print in the calendar's Options and the Tasks menu, on the documents' print page | size: M

## The jobs, in short

Where I looked first and what it took. "Yes" is as I assumed.

| Job | Looked first | Result |
| --- | --- | --- |
| 1 see today | Home | partly: due list, no day view |
| 2, 3, 4 arrange home, one new button, go back | Home | yes |
| 5, 7, 9, 10, 12 write, tick, sub-task, date, priority | Tasks | yes, 1 to 2 presses |
| 6 paste a list | Tasks | no: one long task |
| 8, 13 order, group | Tasks | order yes; not to another project by dragging |
| 11 repeat | Tasks | no: the tick ends it |
| 14, 16 rename, finished list | Tasks | yes |
| 15, 17 several at once, print | Tasks, Reminders | no |
| 18 snooze | the bell | yes for a reminder; harms an event |
| 19, 21 views, drag to a day | Timeline | yes |
| 20 click a day to add | Timeline | yes only if the words hold the time |
| 22 stretch an event | its edge | no |
| 23 all-day | the add sheet | no |
| 24, 25 .ics in and out | Settings, then Reminders' dots | yes, hard to find |
| 26 birthdays | Contacts | no |
| 27, 28 jump to a date, print a month | the month's name | no |
| 29 to 32 goals | Notes, Goals | yes; steps cannot be edited |
| 33, 34, 37 contacts in, out, joined | Contacts | no |
| 35, 36 birthday reminds, all about a person | Contacts | no; yes |
| 38 board basics | Library | yes |
| 39, 40 map keys, map files | Library | yes; import only by dropping |
| 41 find in the graph | Graph | yes |
| 42, 43 chat | Chat | yes |
| 44 what is new, keys, help | Guide | no; yes; yes |
| 45 clocks | Ctrl+K | yes |
| 46 settings and look | Settings | yes; search misses some words |
| 47 back up, one thing back | Settings | yes; no. Second computer not tried |
| 48 phone | More | mostly; calendar runs backwards |
| 49 no mouse | Tab | yes where tried |

## Beside the well-known apps

Has it: sub-tasks, plain-word dates, priority, repeats, month, week and day views, drag to a day, holidays, .ics both ways, board basics, map keys, links and graph, command list, changeable keys, themes, version history, daily backups, chat over notes with sources, timers.

Has it, weaker or hard to find: Todoist's repeats (Tasks ends them) and Today view (none); Google Calendar's quick add ("from 9am to 11am" is not read), agenda on a phone (backwards), event card (none); Notion's calendar import (behind three dots); Apple Reminders' lists (under Goals).

Lacks it, would be missed: all-day events, stretching an event, several chosen at once, jump to a date, pasted lines as tasks, contacts in and out, birthdays on the calendar, printing a month or a task list, start with the computer, one note back from a backup, what is new.

Lacks it, rightly: accounts, live co-editing, comments from others, invitations with replies, shared calendars, e-mail reminders, a plugin shop. Each needs a server or other people's machines; this is one person's private notebook.

## Fit

- Things to do live in five places (see Goals and lists). Smallest mend: Reminders and Tasks each name the other, and Lists moves beside Tasks.
- Two ways that differ: the same words with a date work in Tasks and Reminders, not in Goals or the calendar's end time; Repeat and alert are in the Reminders form, not the calendar's.
- Stops half way: birthday fields that remind nobody, boards that cannot hand on a task, a repeat shown once.
- Should just work: search by meaning asking at each start; the clock form needing a reload.
- Nobody would miss, as first choices: most of the graph's 10 layouts and 9 colourings.

## Top fifteen

1. A repeating task ticked once is finished for good (Tasks).
2. The app cannot start with the computer, so reminders stay silent (Starting).
3. A repeating reminder is on the calendar once, and chat leaves it out of next week (Calendar, Chat).
4. The calendar's add form refuses words without a time though the time is filled in (Calendar).
5. An event cannot be moved to a later day from its form (Reminders).
6. Snoozing an event makes it days long (Reminders).
7. "From 9am to 11am" is ignored for an event (Calendar).
8. Ctrl+Shift+L locks a sticky and flips the theme, and still unlocks a board already left (Boards).
9. Contacts cannot be brought in or taken out (Contacts).
10. One note cannot be taken back from a backup (Backup).
11. No all-day events, and no stretching (Calendar).
12. Pasted lines become one task, one list item, or a refusal (Tasks, Lists, Reminders).
13. No Today or This week in Tasks, and no day on home (Tasks, Home).
14. The phone's calendar runs backwards and is hidden in Options (Phone).
15. Things to do are in five places that do not name each other (Goals and lists).
