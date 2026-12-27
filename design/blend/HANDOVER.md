# The blend: start here (2026-12-27, 06:10Z)

One design for the whole app behind `data-design="blend"` (`?design=blend`, back with `?design=now`). The ordinary look is untouched and stays the default until the owner has seen before and after pictures.
Branch `claude/w-design-blend-1226`, the only push target, no pull request. Questions go to the hub, never to the owner. The owner's words outrank everything here.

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

## Built, surface by surface

| Surface | State | Still to check or fix |
| --- | --- | --- |
| Rail, shell, one box, one menu | built (`blend.js`) | rail foot at 768, 900, 1080; menus by keyboard; crossing 600, 820, 1100 while open |
| Dashboard | built | "Launch risks" three times, streak floats alone, greeting beside date wraps on a phone, tile names on hover and to a reader |
| Notes | built (`blend-wall.js`) | at 700: switch floats mid page, "Still open" and "Also here" not inset, "Every note" cut; "…" has 17 rows; contrast and target numbers |
| Library | built (`blend-library.js`) | subject filter, 1024, Select mode, dead `.blend-all` rules |
| Reminders | built | Clock in "…" from 1100, Overdue, edit in place, Select |
| Timeline | built (`blend-days.js`, `blend-time.js`) | Week and Day, opened row, keyboard |
| Graph, every view and trace | built (`blend-land.js`, `blend-ways.js`, `blend-graph.js`) | saved views, tour and reveal targets that need the map, 3,000 tiles, selection dock, minimap on Web, phone trace strip near the box |
| Ask | built (`blend-ask.js`) | 820, 1024, 1920, with a model on, 844x390 |
| Chat | built (`blend-chat.js`) | attachments, folders, web panel, Select; an eye icon on the offline line since the last hub merge |
| Settings | built (`blend-settings.js`) | contrast and target numbers, keyboard walk |
| **Document** | **half built** (`blend-doc.js`, the block at the end of `blend.css`) | below |
| Motion, perches, skeletons, splash | not begun | drawings `spec/pages/loading-*`, `start-desktop` |
| Glass, animated backgrounds | not begun, last | |

## Document: what works and what does not

Works, seen at 1366x768, light, a prose page, no page errors: the grey column with "‹ Documents", the white row and the outline; Write and Read; words and saved time on the line; the name rides with the text; the "…" button is drawn.
**Never opened or tested:** the "…" menu and its submenus, code, CSV, diagram, split, Focus, the formatting strip, an empty document, dark, every other width.
**Broken or wrong now:**
1. **390 (and probably all under 820): the page is empty and "‹" with "…" sits mid screen.** `up` and the line are placed in `lay()`; the old phone rules were removed and none replace them yet. Wanted: `spec/pages/document-phone.webp`: "‹ Documents" with "…" at the right, name, then Write, Read and "Four parts ⌄" riding with the text; box says "Add, or ask about it".
2. A second "‹ Documents" chip (`#doc-back`) stands over the name at 820 and up: hide it there, keep only the parents trail (`.doc-crumbs`).
3. The words Write and Read sit 4px higher than the count; the first word starts at 431, not 424.
4. The outline is the old one: hide its head and count, drop the row that repeats the name, serif headings 36px apart, the current one bold, no blue row.
5. "Saved 06:03 AM" should read as part of the sentence ("225 words, saved 06:03").
6. Read, against Write: lines are 25px apart where Write has 29 (the drawing has 28; the line height lint allows only 1.3, 1.4 and 1.5, so set it with a length or a token), and the fold arrows beside headings stand on grey blocks.
7. Not written: "Also open" list styling (`#doc-tabs-row` was moved under the outline), list state, comments and margin notes at the right (needs `marginRoom` in `margin-reader.js` to measure from the text's right edge, and the drag in `doc-view.js:135` to allow a left aligned column), box words (`blend.says.documents`, `blend.one.here.documents`), prose panel and find bar places.
The menu's groups are in `blend-doc.js` (`rows`); `rest()` gives any row nobody named a place. The hidden `.doc-dock` must stay in the page: menus and help press it. `documents-view.js:65` hides `#doc-view-seg`'s parent, so move `.doc-view-cluster` whole. If Document must wait, the call is one line in `blend.js` (`name === "documents"`).

## Order of what is left

1. Finish Document. 2. Merge `claude/hub-1219-ledger` (at every step boundary, then `scripts/merge_lost.py`) and look at every page: the last merge changed 151 frontend files; since then each page has only had a glance at 1366 in light, which showed no damage. 3. The table's right hand column, Notes at 700 first. 4. Phone frame leftovers, toasts over the phone box and Settings' foot. 5. Homes and blend styling for the hubs' new things: References menu, Styles, Sources, Word in and out, movable panels and the minimised pill, Meetings page, locked spaces, companion studio, new screensavers. 6. Motion, perches, skeletons per layout, splash and lock as one family. 7. Glass, then backgrounds. 8. Fresh pictures in `pics` and `blend.json`, a reader who has never seen it, the 30 second test. 9. `system.md` into `docs/DESIGN.md` with its tests when it lands.
Write into `system.md` as you go: Ask's, Chat's, Settings' and Document's rules, and "one kind of menu everywhere".

## Parity

`homes.json` and `homes.txt` hold 152 features with a home each (195 rows: 93 stay, 69 move, 25 redrawn, 8 new). `src/check/parity.js w` compares controls by hand. **There is no repo test yet**: wanted is a static test that every control `blend.css` hides, and every `featureCatalog` name, has a row in `homes.json`, and a browser sweep. Not yet in the homes list, though each has a place: Timeline's day strip, streak, recall, year and density controls; Graph's legend strip, stats and phone zoom; Ask's length, as of and search mode; Chat's mode, persona and turn count (no place found for the count); Settings' head strip; Document's bar and foot.

## Run it, picture it

- `export SCRATCH=<empty folder>; . design/blend/src/check/env.sh`, then `bash scratchpad/ui-sweeps/serve.sh 8871 $SCRATCH/data`. Password `testpassword123`. Invented notes only: `seed4.js`, `seedmore.js`. The old server and its notes were in a scratch folder that ends with that session.
- `sh1 blend light 1366 dash|note|lib|rem|time|graph|chat|set|find|doc` makes one picture; `doc.js w h tag "Title" edit|read|-` a document; `e.js '<json {vp,phone,tab,steps}>'` drives anything; `audit.js` contrast and targets; `mn.js w h` menus. `cat.py` joins pictures. `pics` was shot fresh at this head, dark and light, 1366 and 390; `blend.json` words were not rewritten, and the `answer` picture has Find open over it (`shoot.js answer` needs mending).
- Settings and Document styles are written in `src/check/css/set.css` and `doc.css` and put into `blend.css` by `sb.py` and `db.py` (first copy both css files to `$SCRATCH`; they replace their own block): edit the source, not the block.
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
