# The blend: start here (2026-12-27, resting for the weekly limit until 2 January 07:00Z)

One design for the whole app behind `data-design="blend"` (`?design=blend`, back with `?design=now`). The ordinary look is untouched and stays the default until the owner has seen before and after pictures.
**The owner, 07:40Z today: "please go ahead with the new design. push to finish everything left open"** (L-ui-modernisation-12053): finish every page, land it, then make it the look, with the old one a press away.
Branch `claude/w-design-blend2-1227`, the only push target, no pull request. Questions go to the hub, never to the owner. The owner's words outrank everything here.

**Read in this order:** this file, `system.md` (the rules every page obeys), `spec/combined.md`, the approved drawings in `spec/pages/*.webp` (look at the page's drawing before touching the page), `homes.txt` (where every feature goes), `cuts.md`.

## What the owner decided

- **The combined design is approved**: all sixteen pages Yes, "Its great!". "I think the designs are really really good, they should be blended."
- Marks: shelves, phone, answers in your own words, hold and the bar becomes actions, writing finds things, the graph as land, the year as a river: Yes. Library as full rows: **No**. Folders, paper on its subject, near is large, black bar, view lines, one box naming the act: Maybe.
- "the only thing Im iffy about is the bottom menu bar" on a computer: the menu stays at the left there, at the foot only on a phone.
- "I want to know how these designs will impact all the other features and menus"; "just make sure you dont remove any features ok lol?"
- "design down to the very last detail, make sure to critically ensure the design remains consistent across the whole app... I want no stone unturned and do it properly with multiple iterations... dont stop until evryhign is perfect"
- "dont clutter screens too much, think of spacing and goruping"; "Look at Apple design standards"; "tight around words"; same quality at every size.
- "The trace and other things need a redesign as well"; every graph view included and improved.
- "the new designs will also need new transition and ui animations. new companion perches, and new skeleton loaders and the like"; splash too, skeletons "dynamic". After that: "how glass will look and how the animated backgrounds will come into play".
- Rejected before, do not bring back: a ten icon foot strip, a Library bar with a row of pills, the composer's mixed row, stacked control rows on a phone, Ask's box at the top of a phone, rows that cross the whole page, gold rings, stars, navy.
- Liked: Chat, Timeline, Reminders, Settings' direction, tiles, shelves.

**The switch exists:** Settings, Appearance, "New design, preview", off by default (`prefs.design`, status-late.js; `blend.js` says the way back once). The wider lint set (`scripts/gate.sh --list-lints`) was run over the whole layer on 2026-12-27 and its 21 reds were fixed at the cause, no cap raised.

## Built, surface by surface

| Surface | State | Still to check or fix |
| --- | --- | --- |
| Rail, shell, one box, one menu | built (`blend.js`) | nothing known: foot seen at 545 to 1080, crossings walked with a panel open |
| Dashboard | built, done at every width: the day's line stays over the page from 1100 and stands under its name below that; half and half from 820; the parts below fill their columns; Sky has its own words; Edit layout shows the parts, the constellation and Quick access again (all three could not be reached in this look); least contrast 6.29 light, 7.17 dark, sideways 0; a tile is named under the picture for a pointer and said aloud for the arrows | the scroll to top button lies over a row's last words on a phone |
| Notes | built (`blend-wall.js`), done at every width: 600 to 819 is the wall whole, a note and its writing page over it from the rail; the "…" is 11 rows, the seldom ones folded (`blend.fold`); choosing makes room for its boxes and the bar stands over the page; least contrast 5.30, dark and light, sideways 0 | nothing known |
| Library | built (`blend-library.js`), done at every width: every list is one recipe of row, every card one of tile; Select is in the "…" at every width and by touch; a filter that is on stays on the line with its number (with it on, the shelves give way to the list it filters); Files offers Upload; least contrast 6.29 light, 7.17 dark, sideways 0 | subjects are in the Images filter and in Contents, as in the ordinary look |
| Reminders | built (`blend-days.js`), done at every width: the whole form is one press from the one box ("Set the time, repeat and alert"), its words are a box of several lines, what they say fills When, Repeat and Alert, and "Keep without a date" stands at its foot; Clock is in the "…"; the edit form and the sheet are one column of names and answers; a press on a row picks it while choosing; least contrast 6.29, sideways 0, light and dark | events with a place and people |
| Windows, forms, messages | built (`system.md` 12c), 20 windows seen at 1366, 4 at 390 | note's colour picker, print, first run, import sheet, quick access |
| Timeline | built (`blend-days.js`, `blend-time.js`), done at every width: the river is named Trends, since Calendar has a Year of its own; a phone's names take a second line before they lose their end; now is ink in the calendar too; on a tablet a day's words have its whole width; arrows walk the rows, Enter opens, Escape closes; least contrast 6.29 light, 6.17 dark, sideways 0 | a calendar's chips are 24 tall (spaced, the app's own), Month is offered from 1024 as in the ordinary look |
| Graph, every view and trace | built (`blend-land.js`, `blend-ways.js`, `blend-graph.js`), done at every width: one count of notes and links in every view; its loading picture leaves as soon as the tiles stand (6.6 s before, 0.4 to 0.6 s now); several notes chosen are a column of words at the side, or two lines at the foot; a path is read beside the map, or under it below 820, never over it; the small map is on the margin; 3,000 notes: middle frame 17 ms, 95th 33 ms; least contrast 6.29 light, 7.17 dark, sideways 0 | saved views, the tour of a scene on a phone; its loading picture is still the old one (step 7) |
| Ask | built (`blend-ask.js`), done at every width: the note about no model stands as Chat's does; a passing word and the back to top arrow stay over the box; a source's quote is left out where the answer already says it; marks are 12px; only questions that stand alone come back under Ask again (the server's rule, both looks); least contrast 6.29, no sideways scroll | with a model on |
| Chat | built (`blend-chat.js`); its foot note stands in the box's own width, its dots beside the one box; by touch a chat's dots are always there; attachments, folders and the web panel are in the new look at every width (least contrast 6.29, no sideways scroll) | the context meter with a model on, the answer's long menu |
| Settings | built (`blend-settings.js`), all 21 pages seen at 1366, 820 and 390: "Find a setting" heads the list at every desktop width and its results take the list's place; values stand at the right from 820; a skill's facts and a log's words have a line of their own below 1100; links are ink; a package's notice is one plain strip; arrows walk the list and the results, Enter opens on the thing itself; least contrast 5.61 (Logs), 6.29 elsewhere, sideways 0 | links inside a sentence are 29 to 42 tall by touch, the sentence's own line; "Light" and "Dark" are 39 and 35 wide by touch |
| Document | built (`blend-doc.js`; `src/check/css/doc.css` is only where its styles began), split view stacked below 1100, a base as a table, a board or a month at three widths | resolved remarks by touch |
| Loading, opening, perches | built: `blend-wait.js` draws each page's own shape while it comes (and keeps the last one it saw), lists wait as lines of words, library faces as faces; splash and lock are the three tiles in the subject colours, light and dark; the companion hangs from the one box, or stands on the foot bar or Chat's box, whole at 1366, 820 and 390 (`nameMarkBuddyLedges`) | motion between pages, first run |
| A notebook with nothing in it, first run | built (`blend.land.bare`): the Dashboard and the Graph show the land as outlines with one tile to write on; the Timeline's empty words stand at its top; the update question stands at the page's foot, at the top on a phone; seen at 1366, 820 and 390 in light, 1366 in dark | at 1366 by 768 the line under the Dashboard's land stands tight over the update question; Notes' reading side is blank |
| Glass, animated backgrounds | not begun, last | |

## Document: how it is made

- The column holds the outline, remarks and what else is open; its first word is the way back, its "…" the list's own tools. Under 820 it is a sheet, opened from the document's "…".
- The line says Write, Read, how much there is and when it was kept, and rides with the text under 600. Everything else is in one "…" (`rows` in `blend-doc.js`; `rest()` gives a row nobody named a place). The hidden `.doc-dock` stays in the page: menus and help press it.
- Remarks and the notes you once wrote stand beside the words from 1100, in one line over the foot below that. `prefs.docPage()` tells older files where the words stand; `blend` itself is a `const` and is not on `window`.
- The one box offers "Add to the end of this page" (`blend.one.here.documents`).
- Measured with `src/check/measure.js` at 390, 700, 820, 1024, 1366, 1920 and 844x390, light and dark: contrast at least 5.8, no sideways scroll, targets 44 by touch and 32 else; the edge drags the width and a double press puts it back; 26 stops by Tab all wear the ring.

## Next, first thing

The hub branch has 40 and more commits this one lacks; merging it conflicts in `status-late.js` and `timeline-calendar.js`. It was not begun, so that nothing is left half merged. Do it first, `scripts/merge_lost.py`, restart the server, then look at every page, "the same words in Find, the Library and the Timeline" and the calendar's head above all. Then `blend-parity.js` at 1366, 820 and 390.

Seen on the way and still to look at:
- Notes: the "+ Title" line starts 7px in; a note open at 390 after crossing shows a stray focus ring on its subject and a dash at the right of its head.
- Chat: Ask with a model on, and its context meter at 820 (needs a model).
- Phone: several reminders at once; Edit layout; the graph's saved views and scene tour; the "1 running" strip. The "..." menus at 390 were not measured (`dots.js` way: press each, compare its box with the window); at 1366x768 and 820x1180 all fit.
- Colour picker: its content stands 6px from the window's edge, where every other window has 1.5rem.
- Windows unseen: a minimised panel's pill, Word in and out, the import's Undo, Meeting notes' Record band.
- A row marker that slides in Library, Chat and Documents as it does in Settings: their lists are drawn afresh or stand in two boxes, so they fade.
- Before and after pictures (1440 and 390, both themes), then a blind reader; the new look stays off until the owner has seen them.

Done 2026-12-27 (second half): side lists have whole rounded rows (Settings' slides); arrows on strips cut off at an edge, on touch too; Styles with one pencil a row; Styles and Print as sheets on a phone; a meeting as a page; portrait tablet's Dashboard; the screensaver's scenes; the companion's builder; the clock, New space and Quick note; Reminders' box, time and title on one line. Parity: 1366 and 820, 0 wrong; 390 named one (`manage-categories-foot`), which is there when pressed by hand (Notes, "...", Manage subjects): run it again on the final head. The copies in `src/check/css` are older than `blend.css`: `blend.css` is the source now, do not run `sb.py` or `db.py`.

## Order of what is left

1. Done: Document. 2. Merge `claude/hub-1219-ledger` (at every step boundary, then `scripts/merge_lost.py`) and look at every page: the last merge changed 151 frontend files; since then each page has only had a glance at 1366 in light, which showed no damage. 3. The table's right hand column, the Library first (Notes and the Dashboard are done). 4. Phone frame leftovers, toasts over the phone box and Settings' foot. 5. Homes and blend styling for the hubs' new things: References menu, Styles, Sources, Word in and out, movable panels and the minimised pill, Meetings page, locked spaces, companion studio, new screensavers. 6. Motion, perches, skeletons per layout, splash and lock as one family. 7. Glass, then backgrounds. 8. Fresh pictures in `pics` and `blend.json`, a reader who has never seen it, the 30 second test. 9. `system.md` into `docs/DESIGN.md` with its tests when it lands.
Write into `system.md` as you go: Ask's, Chat's, Settings' and Document's rules, and "one kind of menu everywhere".

## Parity

`homes.json` and `homes.txt` hold every feature with its home (205 rows). `moved.json` says, for each control the ordinary look shows and this one does not, the presses that find it (`phone` where a phone differs), or why it only stands there at times. `tests/test_blend_homes.py` holds both to `blend.css` and `featureCatalog`: hide a control without a row and it fails. `scratchpad/ui-sweeps/blend-parity.js [width]` opens both looks, compares page by page and walks every path (4 to 10 minutes; `ONLY=part` for some). Run it at 1366, 820 and 390 after every merge. Before the merge of the hub it found nothing lost (1366: 121 paths, 820: 79; the few wrong ones were put right and walked again alone).

## Run it, picture it

- `export SCRATCH=<empty folder>; . design/blend/src/check/env.sh`, then `bash scratchpad/ui-sweeps/serve.sh 8871 $SCRATCH/data`. Password `testpassword123`. Invented notes only: `seed4.js`, `seedmore.js`. The old server and its notes were in a scratch folder that ends with that session.
- `sh1 blend light 1366 dash|note|lib|rem|time|graph|chat|set|find|doc` makes one picture; `doc.js w h tag "Title" edit|read|-` a document; `e.js '<json {vp,phone,tab,steps}>'` drives anything; `audit.js` contrast and targets; `mn.js w h` menus. `cat.py` joins pictures. `pics` was shot fresh at this head, dark and light, 1366 and 390; `blend.json` words were not rewritten, and the `answer` picture has Find open over it (`shoot.js answer` needs mending).
- `lint.sh` before each push; the full list is `scripts/gate.sh --list-lints`, 25 minutes, in the background.

## Traps

- The theme is kept on the server: never shoot light and dark at once.
- 418 custom properties is the ceiling and it is reached: redefine, never add. Literal heights at most 22, universal rule buckets 29 (28 used), line heights 1.3, 1.4, 1.5, `typeof x === "function"` guards 270.
- Lazy css loads after `blend.css`: raise the weight with `:not(#glide)`.
- `blend` is a `const`, not on `window`. A node must be in the page before `$()` finds it.
- Width queries: 600, 820, 1100 only.
- `button` has an accent ground by default; `.has-glide::before` draws the sliding pill.
- An icon must already be in the subset font (`scripts/subset_phosphor.py`).

## App faults seen on the way, for a hub

Read only questions announced as writes; the entity page's Contact button; `TRACE` route 1 called shortest with 5 steps against 3; "Every sentence came from these 13 notes" when one is cited; a note's link count against the graph's (87, 69); a rare `sizeDashWidgets.letGo is not a function` at 390; 141 ms frame opening Settings' Appearance; `test_library_failed_acts_1222.py` was red on the hub's own `library.js`.
