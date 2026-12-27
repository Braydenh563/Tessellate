# The blend: the rules

One idea: **the tiles are the notes, and colour belongs to your subjects.** A note is a six-sided tile, a subject is a
patch of them, and wherever a subject appears it is that colour. Everything else is type on one ground. These are the rules
`frontend/css/blend.css` and `frontend/js/blend*.js` follow now; a new screen follows them or says why not. The values the
approved pictures were drawn with, and why each was picked over its rivals, are in `spec/combined.md`.

**Building something new?** Read 2 (which part of the page it goes on), 3 (whose words they are), 7 (which control), 8 (what
not to reach for), then 14 (the list to go down before you call it done).

## 1. What stays

| Kept | How the blend uses it |
| --- | --- |
| The seven places, in their order | The rail, each with its word. Nothing renamed. |
| The hexagon emblem | Top of the rail: the way to your spaces. |
| The hexagon itself | A note, everywhere: the Dashboard's map, Graph, a row's mark, a source under an answer. |
| Category colours | The only colour besides the one accent. |
| Atlas and the companions | In Chat by name, and wherever a companion sits today. |
| Every feature | It may move, never go. A control the blend hides has its new home written in `homes.json`. |
| Themes, palettes, backgrounds | A theme still sets ink, accent and mode; the ground, rail and lines are worked out from it. |
| Alt and a letter | The same letters. Hold Alt and every key shows itself where it works. |

## 2. The frame

- **Grey is the frame, white is the page.** The rail (96) and the column beside it, where a page has one, share one grey
  ground; what you read or work on is on the page's own ground. The row you are on turns to page ground and joins it.
- **The line** (88 high) holds, left to right: the ways to see this page, its controls, "…", then the box. A page has no
  title on a computer: the rail says where you are.
- **One box, always top right, 328 wide**, on a phone in the slab at the foot. Its placeholder and its dark button name this
  page's own act: Write, Find in the graph, Remind me to. Open, it does all four: write, find, ask, add. A page does not get
  a second search where the box can do it.
- **The side** (328, under the box) is about what is in hand: with nothing chosen, what the page is made of; with something
  chosen, that thing; while finding or tracing, the answer. One thing at a time, never a panel over a panel.

| Width | Frame |
| --- | --- |
| under 600 | Large title at 20, a magnifier only if the page has its own search, "…". One line of words. The page. The box in its slab. Five places at the foot. |
| 600 to 1099 | Rail; the box may take its own row above the words. The side is a panel over the page's right edge. |
| 1100 and up | Rail, page, side. |
| 600 and up, 540 tall or less | Tighter rail, everything on one line. |

- **A phone is not a small window.** Details come up from the foot; a press names a thing before it opens it; menus are
  sheets of named rows. A row's whole width opens it.

## 3. Type

- **Two voices.** The app speaks in Lexend (`--ui-font`). Your words are in Literata (`--own-words`): a note's text and its
  name, wherever the name appears. A subject's name is a label, so it is the app's.
- Sizes: 14 (facts), 15 (everything), 16 to 17 (a note's name, reading), 22 (a name at the head of a panel), 28 to 34 (the
  title on a phone, the sentence). **Nothing under 14**, but for names inside a drawing, 12.
- Weights 400 and 600. Bold is what you are on, or the heading; never both beside each other.
- A heading is 600 at its size, sentence case, no picture before it, no line of help after it.

## 4. Colour and surface

- Tokens: `--ground` page, `--rail-ground` frame, `--field` quiet fill, `--ink`, `--muted`, `--line`. Light and dark are both
  worked out from the theme; never write a hex.
- A subject's colour is set in script as `--subject`; read it as `var(--subject, var(--muted))`. Three strengths of it:
  `--tile-old` (at rest), `--tile-new` (lit), the colour itself (chosen, or as a small mark).
- **The main button is ink**, one a page. The accent is for a link you can follow and for the focus ring.
- No boxes round content, no stripes, no glow. A surface has an edge only if it floats or you type in it; a shadow only on
  what floats.

## 5. Space

- 8 inside a group, 24 to 32 between groups, 64 at the page edge (20 on a phone). Space first, a line only where space fails.
- A name and its facts stand within 40rem of each other, whatever the window.
- Rows 36 on a computer, 44 in the frame's column and on touch. Targets 32, 44 on touch. Corners `--radius`, 8 for a
  quiet fill, 16 for a phone's sheet.
- Three groups at most in the first view.

## 6. Motion

- It answers on the press (scale 0.97, 100 ms). A thing comes from where it was asked for and goes back there.
- **Things move, pages do not.** Changing how notes are seen moves the same tiles to their new places; nothing fades out to
  be drawn again. 420 ms at most, and it can be turned round half way.
- Nothing loops, nothing slides in on arrival. Reduced motion: the new state at once.

## 7. Controls and keys

- A control is a word. A glyph alone only for the seven everyone knows: close, back, more, search, help, settings, bell.
- One "…" a page, holding what is used less than weekly, every row by name. Nothing is reachable only by hovering.
- Every action has a pointer way and a key way, and the menu row shows the key.
- **One look per kind of control.** Ways to see a page: plain words in a row (`.blend-words`), the one you are on 600 in
  ink, the rest muted, no pill and no underline. A choice from many: the word and a caret. A second-rank act: a word. The one
  main act: dark, with its verb.
- **A menu** (`blend.menu`) is named rows; a tick for what is on; a line between kinds. On a phone it is a sheet.
- Tab goes rail, line, list, page, beside. Escape closes the nearest thing and puts you back on what opened it.
- Enter does the obvious thing; the button beside the field says which.

## 8. What each habit is replaced by

| Habit (each found in today's app) | In its place |
| --- | --- |
| A boxed hero: emblem, name, greeting, counts | One sentence from your own notes, each part a link |
| Cards of shortcuts with captions | One box you write in, and a New menu |
| A picture before every heading | The heading |
| Pills and rows of filters | One column of names, one Filter field |
| A tinted, outlined, chosen card | A 13% fill |
| A helper sentence under a heading | A better heading; the rest behind "?" |
| Three bars plus boxed panels | One rail, one line, one ground |
| The same fact in three places | The place you act on it |
| A coloured stripe down a side | A dot in the subject's colour, before its name |
| Small capitals over a heading | Nothing |
| Strips of unlabelled glyphs | "More", by name |
| An empty page with a slogan and three cards | What you can start from: your own subjects, as questions |
| Sparkles on anything the AI does | The words for what it will do |

## 9. From your notes, beside your notes

The rule that makes it one product. Whatever the app already knows stands **beside the line it bears on**, in your own
words, with where it came from.

- In a note: a past note stands level with the phrase it bears on, and both light when you point at either. What matches no
  line goes under "Also linked". On a phone it folds under the line.
- In an answer: each claim has its source beside it, quoted. The answer says what your notes do not cover.
- Each has a way to say it is wrong.

## 10. For the people building the rest

| Piece | How it looks here |
| --- | --- |
| Whisper (past notes as you write) | Section 9. At most three, after a pause, never moving what you are typing. |
| Room (everything about one thing) | A page like a note: name, then its lines by date, your words in serif, people and dates in the third column. |
| Find | One box over the page, 40rem. Your notebook first, commands after, one list, the matching words in 600. |
| Ask | Question at 20 px, answer in the reading measure, sources beside it. No bubbles. |
| Still open (loops) | One list, every row a tick box, the words, and the note it came from. Grouped by when, not by kind. |
| Contact | A page: name, how to reach them, then what happened, newest first. A field is a line you click, not a form. |
| Meeting | Your notes left in serif; what was said beside, level by time; what was agreed at the end, as Still open rows. |
| Brief | The opening sentence, longer. Prose, not a dashboard. Each part a link. |
| Code | Tool names as words on the line; output below, the same ground, no second colour scheme. |
| Map | Branches in subject colours, words at 14 or more, no boxes round words, controls in one "…". |

## 11. Lists, places and times

- **A row starts with what it is:** a picture if it has one, else its kind's glyph. Then its name, one line of its words, its
  subject in its colour, and when. The date gives way to the row's buttons only while they are used, never for good.
- **Subjects as lanes** (Timeline): a coloured line each, named at the head, dotted ahead of now and solid behind it, with a
  ring where something happened. "Now" is a word on a line, not only a line.
- **Tiles age.** A new note's tile is vivid and settles toward the ground over weeks. A dot is something due. Pointing at a
  subject lights its patch; its name opens its room.
- **Days are calendar days:** two reminders on the same Monday are both "in 2 days".
- A name you wrote is never cut where a second line fits. A question you asked is shown whole.

## 12. Pictures of the notebook

- **One drawing, many arrangements.** Dashboard, Land and every other way of seeing the graph use one set of parts: a tile
  for a note, its subject's colour, its name in the serif, a subject's name in the sans at 600. A new view is a new
  arrangement of those tiles, not a new style.
- **Lines are quiet.** Thin and muted at rest; ink from the note in hand to those it joins. Never coloured, never thicker
  than 2.
- **A name is whole or it is not there.** Names are written where they fit and shown on pointing where they do not. They
  never lie over each other, a line or a tile of another subject.
- The whole notebook is in view on arrival. Fit brings it back.
- What a view shows is said in the side, once, in a sentence; not in a card over the picture.
- **Where a name fills its piece** (treemap, tessellation) no line crosses it: those joined to the note in hand wear an ink
  ring, and the side lists them. On a phone these two are as tall as their names need and scroll.
- **What the app draws on a canvas** (Web, the six scenes, trails, traces) takes the same parts through one hook,
  `GraphCanvasKit.look`: a flat hexagon for a note, a flat ground in the subject's tint, names in the serif, ink for what
  is in hand. No glow, no gradient, no outline round a subject.
- **Words about a picture have one place a width:** the side from 1100, a strip under the picture below that.

## 12b. A document

- The words stand at the left of the page at their own width, never centred between two empty sides; what is said about them stands at their right where there is room, and folds to one line at the foot where there is none.
- Above the words there are two views and one sentence (how much, when kept). Every tool is in one "…", in groups of a few, each group under a plain name.
- A callout is a tint, code one quiet ground, a table ruled lines. None has a border as well.
- Nothing floats over the words. What a selection needs comes with the selection.

## 12a. How it is made

- One layer: `blend.css` and `blend.js`, loaded only when the look is chosen. Every control in it is the app's own, moved,
  not copied, so a feature added to the app appears here without work.
- One watcher (`blend.watch`) for everything the layer reacts to. Do not add another observer.
- Widths are the app's three (600, 820, 1100), and a panel asks its own container.

## 12c. Forms, windows, and what speaks from the edge

- **A window** is one ground, a large corner, a soft shadow and no edge. Its name is the largest word on it (`--text-h2`),
  1.5rem in from every side; its sign is left out. A question is named by its own first words (`--text-h3`), and the
  answer that does it is the last button.
- **A field** is a tint of ink with no edge. The one being written in wears a single 2px ring of ink, a search field
  around its whole box, sign included. Its name stands at the left on the same line, so a form is read down one edge;
  there is one full column of answers, and Save is ink at its foot.
- **Chosen** is a tint of ink with ink words, in windows as on pages. The blue is for a link and for the keyboard's ring.
- **A corner** follows the person's own Corner radius: `--radius-sm`, `--radius`, `--radius-md`, `--radius-lg`,
  `--radius-choice` all grow from it. No corner is typed as a number, except where it draws a picture.
- **A message** is one dark line at the bottom right, its action underlined, its close at the end; two actions stand under
  the words. On a phone it stands just above the one box and never on it.
- **A list of choices** opens under its word, and on a phone as a sheet from the bottom edge, named, square at the foot.
  What is chosen has one tick, at the row's end; a choice that already stands as a word on the page is not repeated in it.
- **A count** on a tab is a small ink circle on the sign's corner.
- **Choosing several**: a press anywhere on a row picks it, Escape ends it, and the picked row is a round tick and a tint.
  What can be done to them is in words: how many and the cross on one line, the acts under it, or down the side column.
- **What is read against a picture** (a path on the map) stands beside it or under it and the picture grows smaller. It
  never lies over the thing it explains.

## 12d. Small parts that every page shares

- **A tick** is 20px, ink on ground, one mark cut by `clip-path` in the middle of its box; the words beside it start on the same line everywhere. A list that scrolls keeps 6px at its sides, so a ring is never cut.
- **A notice** stands over whatever is open. On a phone it is as wide as its words and in the middle; "+N more" stays on its line.
- **A row that scrolls sideways** goes through `blend.slides(row)`: the app's `edge-fade scroll-row`, with arrows to press, on touch as well.
- **A panel put aside** is a pill in `.blend-busy` on the rail, under the panel's own name.
- **The recorder** has one line for time and level, one button for what comes next, and no border round its parts.
- **Counts over time** are tiles in rows of a week, darker the more there is, the number on each: no row of thin bars. Few counts (ten days or fewer) stay bars.
- **The agent** is Chat's smaller self: the question, what it can do as lines, the box at the foot with attach, this note, "…" and Send inside it. An answer stands on the card with no box round it.
- **Two panes over one thing** (a picture and its words) are two columns from 820 and one under the other below it, no frame round either.
- **A bar that sticks** takes `--layer-stuck`, never a number.

## 13. What a picture must pass

Contrast 4.5 to 1 for all words. Targets 32 px, 44 on touch. No sideways scroll from 360 up. No new long task on a change
of place. The look loads only when chosen, so the boot limit does not move. Then: could a stranger say what this page is for
in five seconds, and is there anything on it they would not miss?

## 14. Before a new page or part is done

1. Every control on it is one from section 7, in the place section 2 gives it.
2. Seen at 390, 820, 1366 and 1920, light and dark, at real size, with one thing, 80 things and none.
3. Used by keys alone and by thumb alone.
4. Nothing on it is said twice, and nothing would go unmissed if it were taken off.
5. Anything moved or hidden has its row in `homes.json`; anything new has its row in section 10.

## A background, and glass

- The picture lies under the whole window; the page is one sheet over it (`--sheet`: 76% ground in light, 80% in dark). Measured at the strongest pixel: muted words 5.7 to 1 in light, 5.1 to 1 in dark.
- The rail and a page's column are the same sheet, a little thicker. A phone's foot stays solid.
- What a page scrolls under fades out over its last rem. It has no blur and no lower edge, so no line is drawn across the picture.
- Glass is only for what floats: menus, windows and the box. It is the app's own `--glass-filter-float`, over at least 78% ground, with one hairline.
- No pane is drawn behind a part of a page: words never stand flush at the edge of a coloured slab.
- Each file of the design is listed on theme-boot.js's own tag in `index.html`, where the server gives it its own stamp.
