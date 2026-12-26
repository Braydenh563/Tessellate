# The blend: the rules

One idea: **the app is grey, and colour belongs to your subjects.** A note is a tile, a subject is a patch of them, and
wherever a subject appears it is that colour. Everything else is type on one ground. The rules below are what
`frontend/css/blend.css` and `frontend/js/blend.js` do now; a new screen follows them or says why not.

## 1. What stays

| Kept | How the blend uses it |
| --- | --- |
| The seven places, in their order | The rail, each with its word. Nothing renamed. |
| The hexagon emblem | Top of the rail, over the name of the space you are in: it is the way to your spaces. |
| The hexagon itself | The floor on Dashboard: one tile a note. |
| The constellation, its glow and its colours | "Sky", beside "Tiles", on the same floor. Your choice is remembered. |
| Category colours | The only colour besides the one accent: tiles, sky, graph, the dot before a subject. |
| Atlas and the companions | In Chat by name, and wherever a companion sits today. Never as decoration on a page about notes. |
| The living greeting | One line at the head with the date; its own menu opens from it. |
| Graph and mind map scenes | Drawn as they are, to the edge of the window; their controls lose their boxes, not their function. |
| Themes, palettes, backgrounds | A theme still sets ink, accent and mode; the ground, rail and lines are worked out from it. |
| Alt and a letter | The same letters. Hold Alt and every key shows itself where it works. |

## 2. The frame

- **One rail, one line, one ground.** The rail (92 px) names every place. The line (56 px) holds, left to right: what this
  is, its own controls, Find, and one main button. The main button is always in the same corner and is what this page makes:
  New note, New document, New skill, Upload.
- A place with kinds in it (Library) or sections (Settings) lists them in one column beside the rail, by name.
  How many there are is said once, at the head of the kind you chose. Never a row of pills, never both.
- Settings and an open document are pages in the same frame, not boxes over it. A dialog is for one short decision.
- Two panes at most, three when the third is what you already know about the second.

| Width | Frame |
| --- | --- |
| under 600 | One head and one line of tools. The head: emblem, the page's name, Find, "…", and + for what this page makes. Five places at the foot, with words. One pane. |
| 600 to 819 | Rail and line, one pane. |
| 820 to 1099 | Rail, line, two panes; a page's controls on a second row. A control that has a picture everyone knows drops its word before anything wraps. |
| 1100 and up | Everything on one line. Where the page has a search of its own, Find is its glass and its key. |
| 600 and up, 540 tall or less | A phone held sideways: no emblem, tighter rail, the opening sentence at reading size, the composer one line, the week strip folded into the month. |

- **A phone is not a small window.** Its head carries what the bar's ends carry elsewhere: Alerts, Select and How this
  page works are named rows in "…". Parts of a page are one sliding line of words with a chevron at its end that lists them
  all. A row's whole width opens it. At 320 px a time control keeps to one line and the box's Send is its arrow.
- **A bar says less before it wraps**, in this order: the help glyph, the second-rank words, the count. Never the name, never
  the main button.

## 3. Type

- **Two voices.** The app speaks in Lexend. Your words are in Literata: the open note, a quoted line, the opening sentence.
  If it came from you it is in the serif; that is the only use of it.
- Sizes: 14 (facts), 15 (everything), 17 (reading, headings in a page), 20 to 24 (a page's name), 34 (the opening sentence).
  **Nothing under 14.** Weights 400, 500, 600. Large type is tightened (-0.015em), small type is not.
- A heading is 600 at its size, sentence case, no picture before it, no line of help after it.

## 4. Colour and surface

- Ground, a darker rail, ink, a muted ink, and lines at 13% ink. In the shipped theme: `#181817` / `#ffffff`.
- **The accent is for the main button and for links to act on.** Not for what is chosen, not for headings.
- **Chosen, two ways only:** solid ink for the place you are in; a 13% ink fill for one of a few. Never an outline, a side
  stripe, or a tint of the accent.
- No boxes round content. A list is rows with a line between. A surface has an edge only if it floats (menus, sheets) or
  you type in it.
- A shadow only on what floats. Blur only where something passes beneath.

## 5. Space

- 4 px steps. 8 inside a group, 16 between things of a kind, 32 between kinds. Page edge 36 px wide, 16 on a phone.
- Reading measure 46rem. Extra width becomes margin or a second pane, never longer lines.
- Rows 32 px or more; 44 on touch. Corners 5 px for controls, 8 for what floats.

## 6. Motion

- It answers on the press, not the release (scale 0.97, 100 ms). Menus grow from their button in 140 ms and leave faster.
- One thing may move to explain itself: a new tile is laid on the floor. Nothing loops, nothing slides in on arrival.
- Reduced motion: fades only. Reduced transparency: solid. More contrast: lines at full ink.

## 7. Controls and keys

- A control is a word. A glyph alone only for the seven everyone knows: close, back, more, search, help, settings, bell.
- One "…" a page, holding what is used less than weekly, every row by name. Nothing is reachable only by hovering.
- Every action has a pointer way and a key way, and the menu row shows the key.
- **One look per kind of control.** Selects, page searches and second-rank buttons are a quiet fill with no line. A box you
  write in keeps its line. The main button is the only solid accent on a page.
- **Three marks for "this one":** solid ink, the place you are in, today, and what you have selected; a 13% fill, one chosen
  among few; an underline in ink, the part of a page you are on.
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

## 12. How it is made

- One layer: `blend.css` and `blend.js`, loaded only when the look is chosen. Every control in it is the app's own, moved,
  not copied, so a feature added to the app appears here without work.
- One watcher (`blend.watch`) for everything the layer reacts to. Do not add another observer.
- Widths are the app's three (600, 820, 1100), and a panel asks its own container.

## 13. What a picture must pass

Contrast 4.5 to 1 for all words. Targets 32 px, 44 on touch. No sideways scroll from 360 up. No new long task on a change
of place. The look loads only when chosen, so the boot limit does not move. Then: could a stranger say what this page is for
in five seconds, and is there anything on it they would not miss?
