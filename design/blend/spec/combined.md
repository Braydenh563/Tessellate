# The combined design, ready to build

The tiles are the notes. One sentence says what matters, the map shows everything, and only the open subject takes colour. All 16 parts were marked yes; this file fixes the values. Sources: `mix.css`, `lib.js`, `map.js`, `t2.js` to `t5.js`; `node t5.js` writes `pages/`, `node shoot.js '.' .` takes the pictures.
## Decisions
- One main thing a screen, three groups at most in the first view. Rail and wall share one grey ground; the page is paper.
- The six-sided tile means a note everywhere. Three small ones mean a subject; in outline, not filed; one hollow, similar but not linked; a dot, due.
- One box. Its button names what it does: Write at rest, Keep once there is text, Find, Ask, Add. The computer has the menu at the left; only the phone has a bar at the foot.
- View switches are plain words. The person's own words are Literata, the app's are Lexend. A quoted name gets a marker stroke under it, never a filled box.
- The quiet sentence: "Nothing is due, and nothing is left open. You last wrote Porto: where to sleep." First day: "Nothing is written here yet. A note takes one line, and it files itself."
## Three Dashboards, three Notes (`tries/three-dashboards.png`, `tries/three-notes.png`)
- **Sentence and map (chosen).** Says one thing and shows all 79 notes at once. It asks for one lesson, what a tile is, so the caption stays for good.
- **Sentence and folders** (`home-folders-desktop.png`). Warmer, and names real notes, but it repeats the Notes page and the seven bands outweigh the sentence. Kept as a maybe.
- **Quiet wall.** Calm and quick to read, and plain: it could be any app, and it says nothing the Notes page does not.
- **Notes, one field of colour (chosen).** The open row turns to paper and joins the page, so where you are is plain. It is quiet with every subject closed.
- **Notes, every subject tinted.** Cheerful at seven, noise at fourteen, and the open subject no longer stands out.
- **Notes, the whole frame in colour.** Strong for a minute, tiring for an hour; the menu's grey words lose contrast.
## Colours (light | dark)
ground (rail, wall, box) | #f0f1f2 | #121314
ground2 (pressed, loading bars) | #e5e6e8 | #2a2b2e
paper (page, open row) | #ffffff | #1c1d1f
ink (text) | #181a1c | #ebedef
dim (second text) | #585b5f | #a7a9ad
line (rules in menus only) | #d9dbdd | #343538
act (the one button) | #1d1f23 | #edeef0
on-act (its text) | #ffffff | #151618
on-field-dim (second text on a field) | #2a313b | #d3d8e0

Each subject, hue then field, marker stroke, old tile, new tile, sign. First seven, then their in-betweens for subjects 8 to 14:
travel 180 | #5dc1af #96e6d6 #c0ede3 #5dc1af #00a18c | #054f45 #0f6054 #163932 #006e60 #3ebfaa
work 128 | #accf81 #c3e09f #d8e9c4 #accf81 #70982f | #495d2d #455b25 #2b361b #56722e #90b75a
cooking 252 | #87b5e9 #b1d8ff #cde5ff #87b5e9 #528dcd | #2e4a69 #355578 #233345 #3c638e #75ace8
house 38 | #f29579 #ffbea5 #ffd5c6 #f29579 #d4623e | #6d3625 #7c3e2b #48281e #94472f #f18664
health 297 | #b7a5e4 #d9cbff #e4dcfd #b7a5e4 #9179c6 | #4b4065 #564a74 #332d43 #65568a #af99e2
reading 346 | #e3a5c6 #f7c2de #f7d8e8 #e3a5c6 #b76e97 | #674356 #6c445a #3f2a35 #84526e #d58fb5
ideas 73 | #efb973 #f9cb92 #f8ddbc #efb973 #ba7900 | #715124 #6e4a15 #402e15 #8b5f1b #d89a42
d1 274 | #8d9de2 #b2c1fd #b7c4f6 #8898e7 #5361b0 | #2f375f #38416f #343c60 #4e5a9d #7f8fdc
d2 12 | #d98690 #f6adb5 #f1b4ba #dd7e8b #a44556 | #5a2930 #68313a #5b3035 #934350 #d27682
d3 100 | #b0a353 #d1c684 #d1c892 #b0a03f #7a6900 | #433b02 #4f4504 #463f12 #6f6100 #a69638
d4 154 | #6bb484 #98d5ab #a2d5b1 #5db47c #127d46 | #164529 #1b5131 #20482f #1f7243 #56aa74
d5 216 | #46b1ca #7fd3e8 #8fd3e4 #23b0cd #007996 | #004352 #004f60 #044654 #006e87 #18a6c2
d6 55 | #d39061 #f0b68f #ecbb9a #d68a53 #9e5209 | #562f11 #653816 #58351c #8e4d18 #cb814c
d7 321 | #bf8cc9 #deb2e6 #dcb8e3 #c085cb #894e94 | #4b2d51 #58365e #4d3353 #7c4a85 #b57dc0

A tile of middle age is 46% new mixed into old (oklab). `mix.css` holds the oklch rules these come from; build from the rules, not the hex.
## Sizes and spacing
- Spacing 8 in a group, 24 to 32 between, 64 at the page edge (20 on a phone). Text 14, 17, 22, 34; the sentence 36, 44 at 1920, 25 on a phone; phone title 28.
- Rail 96 wide, rows 55. Wall 280 (320 at 1920, 256 tablet). Subject row 40 (44 tablet, 52 phone). Box 48 (56 phone and tablet). Phone foot 152, of which the bar is 80.
- Corners: button 10, box and open row 14, menu 16, field 18, phone paper 22, sheet 24. Only menus and sheets have a shadow. Targets 32, 44 on touch.
- A title ends at least 12 before its time: it wraps on a phone, cuts with dots in one-line rows.
## The map
- **Label rule.** Take subjects largest first. A name goes inside only if every point of its box (sampled 9 by 3) lies on its own tiles, none of them the chosen or a linked one, and it is 8 clear of dots, 4 clear of lines and of other names. Of the places that pass, take the nearest to the middle. Try one line, then two. Else set it on empty ground just outside its own coast, 5 or more from any tile, with a short line if its own tile is not clearly the nearest. Else, on a phone, a two-letter code in its middle tile; a press gives the name.
- **Place.** The largest subject in the middle, the others round it in wall order, so the land shifts little. Borders are 6 wide, gaps inside 3.
- **Notes to a tile.** The smallest of 1, 5, 10, 25, 50, 100 that keeps the land near 120 tiles. One each to about 120 notes; 600 is five each, and the caption says so. A tile is strong if any note in it is new, dotted if any is due. Every subject has at least one.
- **Fourteen subjects.** Past seven, colour alone is not relied on: name, border and place carry it (`stress-600-nocolour-desktop.png`).
## Long lists, empty things, loading
- 300 in one subject: the field scrolls inside itself, its head stays, and "November, 41" jumps by month (a strip of months on the phone). Other subjects stay pinned under it, the rest in "Eleven more subjects", which opens the full list.
- A note with no title starts with its line at 22. With no links the margin is empty, and "Remind me" and "Link a note" stand under the text. Not filed stands first while it holds anything. Sub-subjects open in place, one step in.
- Loading keeps the layout: outlines fill with colour as notes are read, and a count says how far. Nothing pulses. With reduced motion tiles change at once, sheets appear in place, the wall does not slide.
## Where each control lives (every feature by name: `../../walk/homes.txt`; menus drawn in the picture named)
| Place | Holds |
| --- | --- |
| Box, open (`box-plus`) | Keep, Ask, Find, Speak; templates, meeting, paste, file, sketch, diagram, symbols, voice note, recording, captions, calculator, units, timer |
| Dashboard, below (`home-below`) | This week with Statistics, Keeping up with Customise, A year ago; every other card from Customise |
| "Every note" (`notes-wallmenu`) | Questions, tasks, promises, goals, tensions, filings to check, filter, layout, select several, writing room, tidy and tags, print, archived and bin |
| "Newest first" (not drawn) | Newest, forgotten first, by name, your own order, note groups |
| A note (`notes-menu`) | Pin, remind, subject, tags; read aloud, improve or translate, view, about (type, threads, follow along); copy, print, private; archive, bin; help |
| Hold on a phone (`notes-hold-phone`), several (`notes-select-desktop`) | Pin, Move, Remind, Link; the usual menu stays |
| Document (`document-menu`, `document-sources`) | Find, focus, width, read aloud, word goal; insert, References (cite, list, style), improve, edits, code; versions, template, link; slides, export, bin; help |
| Graph, Show (`graph-menu`); Free, Web (`graph-free`) | People, links, pull and spacing, suggested links; Web, Tree, Radial, Matrix, Timeline, Subway, Galaxy |
| Library, New (`library-new`) | Kinds at the left, Bin at their foot; document, code, board, map, templates, upload, today's note, skill, your quick list |
| Chat | Persona, skill, agent mode, web search in the box's +; new and private chat over the list; Cite on an answer |
| Timeline (`timeline-year-desktop`) | Feed, Table, Calendar, Year; years at the right |
| Reminders (`still-open`) | To do, Still open, Done; calendar in and out in its menu |
| Settings | You, Appearance, Accessibility, Notes, Assistant, Your data, Packages, Help |
| More (`more`) | Undo, back, tray, what Atlas is doing, what leaves this computer, theme, full screen, screensaver, phone, help, lock, quit |
| New lines | "Since then" under an older note's title; "Earlier notes" by the box, three at most; "Similar, not linked" after the links; one small tab at the foot, a running recording first |
## Rows in homes.txt to change
- Timeline: add Year. Still open: its list is a view in Reminders. Workspaces: the phone has no emblem, so it is "Space" in More. Dictation: a word, Speak, in the open box, not a microphone at rest.
- Loose ends and Unfinished repeat Still open: make them one. Greeting: only the date is drawn; a greeting would be a fourth voice above the sentence.
- Review due cards: show it in place of Still open, not as well. "Every note" carries thirteen features; it is the one overfull menu.
## Measured, all pages in `pages/` except the tries
- 94 pages. Lowest text contrast 5.03 (dates on the 300-note field); 6.04 or better on nearly all. Ink on any subject colour: 6.18 light, 4.66 dark. A sign on paper: 3.24 light.
- Smallest text 14. Four sizes a screen at most, bar the rejected folder phone, which has five. Longest name to its facts: 620 px (chat title), under 40rem.
- Targets pass but for tick boxes inside rows (20 to 36 square): the build must make the row the target. No title nearer than 12 to its time. No menu or sheet leaves the screen.
- Label positions were checked by the rule in `map.js` and by eye. Not measured: speed, the app itself, real notes, tablet in dark, 14 subjects on a tablet.
## What I would not defend
- Colour as identity: for red-green blindness the old tiles of Cooking and Health, and Travel and Reading in dark, come out the same. Names and borders must never be optional.
- "Family and school runs" crosses tiles of three strengths and reads less easily than one on a single tone. Two-letter codes on the phone need a press.
- The river is handsome and answers few questions. It earns one word, not a place in the menu.
- The month strip on the phone, and holding to select, need a real thumb. Nothing here was used, only drawn: no key, screen reader or movement was tried.
