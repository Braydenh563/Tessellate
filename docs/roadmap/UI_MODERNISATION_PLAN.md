# UI modernisation: the dev plan

> Companions: [ROADMAP.md](../ROADMAP.md) (live list: this plan is its top
> priority) · [HANDOVER.md](HANDOVER.md) (what the last session measured and
> left) · [../DESIGN.md](../DESIGN.md) (the rules this plan extends) ·
> [BACKLOG.md](BACKLOG.md) · [HISTORY.md](HISTORY.md) · the retired analysis doc

## The instruction, verbatim

> fix instances like this where there are hard rectangle box background
> colours behind rows. and there are still a lot of inconsistencies in ui
> style, sizing, alignment, positioning, spacing, gaps, margins, colour, style
> aesthetic etc. also sometimes when oeping dropdown menus or panels like for
> tooltips or in the formatting toolbars, the panels will flicker somewhere
> else on the screen then appear in the right place. now that you have done
> the structure fix. I need you to do a consistency fix, and also adjust the
> larger mass spacing and panels for the app. it needs to be professional and
> usable, not overly performative. the aesthetic needs to fit, not just be a
> crude imitation of modern aesthetics. I need you to modernise the ui.

And: "the ui needs to be modernised and proffesionalised for the whole
application ... the application still feels fake, vibe coded and not ready
for professional use. some things feel performative and not at professional
standards in the ui and ux."

## What "fake / vibe coded / performative" means here, concretely

Read against the measurements the last session took (HANDOVER.md, "This
session"), the feeling has five measurable causes. Every phase below attacks
one of them and is judged by a count, not by looking at a screenshot.

1. **Many recipes for one thing.** 17–21 button signatures on a tab; two
   eyebrow recipes; three seg recipes; row gaps of 4/6.4/8/9.6/16px; head
   rows 28/38/40px tall; two card radii. A professional UI has one of each,
   and the eye reads the difference as "assembled from parts".
2. **Decoration doing the work of structure.** Borders inside borders,
   sheen, blobs, shadows and glass everywhere, because tone and whitespace
   were never trusted to group things. Surface tiers started this; it is not
   finished (chips, fields, popovers, the whiteboard panels, the chat dock).
3. **Uneven mass.** 18px card padding on a 1100px card; 12/10/18px shell
   gaps (now one gutter); a hero that is 150px tall for a greeting; widgets
   with 47px of head for one line. Modern layouts are generous at the shell
   and dense inside the component, not the other way round.
4. **Things that move when they should not.** Menus that paint before they
   are placed (fixed for toolbar menus; audit the rest), rows that change
   shape on hover, transitions on layout properties.
5. **Copy and states that are not designed.** Empty states as one grey line,
   errors as toasts, loading as nothing, labels in three tones of voice.

## Rules for the whole plan

- **Measure, change, re-measure.** `scratchpad/ui-sweeps/` holds the sweep
  scripts from the last session (`buttons.js`, `borders.js`, `caps.js`,
  `segs.js`, `rows.js`, `space.js`, `heads.js`, `lib.js`). Each prints a
  signature table per tab. A phase is done when its count is what the phase
  says, in both themes, on the default palette. Run:
  `SCRATCH=<dir> BASE=http://127.0.0.1:<port> PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers node scratchpad/ui-sweeps/<x>.js`
- **Tokens only.** No new px/rem values; `tests/test_style_scale.py` fails
  otherwise. If a phase needs a value the scale lacks, add the token with a
  comment saying which measurement asked for it.
- **Subtract before adding.** Every phase first removes a recipe, a border,
  a shadow, a size, and only then adjusts what is left.
- **One commit per phase, pushed, with the before/after counts in the
  message.** The user's usage is finite; a session that ends mid-phase must
  leave a green, pushed head.
- **Not performative:** no new gradients, glows, animations, badges or
  "AI sparkle" anywhere in this plan. The glass stays where it reads as
  material (the shell, a floating panel) and goes where it reads as effect.

## Decisions made

Standing order 3: a decision recorded here is not re-opened. A missing one
becomes an INBOX entry with a one-line recommendation, which is then taken.

- **The constellation is for seeing where notes gather and what is fresh, and for reading them there** (L-ui-modernisation-6600, 2026-12-26).
  The Graph is where every note and link is worked on; this is a calm picture, read in seconds. A star is a note:
  bigger is longer, brighter is newer (on the slider's day), a ring is this week, dust is older notes. Every line is a
  real link; a note with none is a dot alone. **Categories that share more links stand nearer** and one with more notes
  goes further (L-ui-modernisation-6400): the names are seated by the rank of what each pair shares, so a new
  note moves nothing and only Regenerate does. The larger view names the week's notes and the most linked at
  rest, the rest near the pointer; a one-line key says only what is in this sky. A press reads the note over the sky, a
  second press or Open note leaves for Notes, and the sky comes back at that note. By keyboard: arrows walk, Enter reads,
  Space looks closer, Escape goes back a step; Find a note dims the rest. A screen reader has the same notes as a list.
  The card says in words how many notes are new and which is the newest.
- **The formatting bar stays at the bottom of the editor card** (owner, 2026-12-05, via the hub): the same place as the phone's bottom dock (HISTORY 2840) and the chat composer; it does not move to the top. Folded or open it keeps one control order, mode switch, then outline, then the fold chevron last at the far right (L-ui-modernisation-34).
- **A note's time ends its details line, and the line never wraps** (INBOX
  455 (1), 2026-10-03). Chosen over the head row beside the actions: Linear
  and Notion draw a row's date as its last property on the one line of
  facts, and Apple Notes puts it on the details line under the title; the
  head row's corner belongs to the card's actions, and a time that faded
  there on hover is exactly what INBOX 446 reported. What does not fit folds
  into "+N", then to icons, then ellipsis (DESIGN.md, the recipe index), so
  the time is at one x and one distance from the card's bottom on every card.

- **The default look is Quiet utilitarian; the old default is a palette**
  (the owner, 2026-09-23, asked against the unslop audit, which found the
  identity itself to be the tell: indigo accent, purple-blue emblem, lavender
  pastel page gradient and glass panels by default). Chosen: "go the quiet
  utilitarian, but also have the editorial paper, technical mono and the
  current look as ui appearance options". Quiet utilitarian: a neutral warm
  grey ground with no gradient or blobs, solid panels (glass off unless
  chosen), one ink-blue accent, tighter spacing; the content is the colour.
  Editorial paper: off-white paper, strong black type, a single red-orange
  accent for actions, hairline rules in place of card fills. Technical mono:
  a cool graphite ground, monospace for metadata and numbers, a green signal
  accent, square corners. Classic: today's look, kept exactly, as a palette
  anyone can choose. All four ship light and dark sets, like every palette.

- **A picker that adds to a list is an adder, not a `<select>`** (the owner,
  2026-09-12, on the capture form's "Add to document" box, INBOX 116). A
  `<select>` is the right control for choosing *a* value in a form: it shows
  what it holds. Where the answer is a set rather than a value, the picked
  items are chips and the control that adds one is a button that opens the
  app's own menu (`labelledMenu`, DESIGN.md's recipe index), so the control
  never has to lie about holding a value it cannot show. The failure this
  replaces is exactly that lie: the old handler wrote `value = ""` after
  every pick, so the box snapped back to "None" and read as broken.
  Applies wherever the same shape appears next, not only to this row.

- **Two writing columns are two of the same column** (Brief 22, the Write
  with AI panel, 2026-09-12). Where a panel puts two editors side by side,
  each column is a label, the box, one optional field and one line of
  actions, in that order, and the box is the only thing that stretches. What
  it replaces, measured at 1440x900: boxes of 189.2 and 330.3px from
  `rows="7"` and `rows="14"`, a left column ending 107px above the right one
  with nothing in the gap, an instruction input wedged between two buttons
  that do not read it, and an action row of four weights with a text field
  among the buttons. The two optional fields ride the `.ask-composer`
  recipe, which is also what makes the two rows the same height and so the
  two boxes equal: a row that is the same recipe in both columns is the same
  height in both.

**Paragraphs to '?' popovers: the decisions.** Copied whole from
`help-popovers.md` (git history) on 2026-09-14 (INBOX 220) so they
survive its archiving; the numbering is that file's.

1. **Section/group-level intros ("why does this area exist") convert.
   Field-level hints (attached to one specific control) and
   destructive/safety-critical warnings stay inline.** First stated in
   the Appearance/Custom CSS commit `6f31b6b`: hiding "what does turning
   this on do" behind a click, right where the control is, is worse than
   the extra line; hiding a section's own "why does this area exist" text
   is not, since nobody needs it to operate the section moment to moment.
   Governs every item below.

2. **The Tesseract OCR per-package caveat (Packages settings) stays
   inline, decided now.** It is a different shape from every other item
   on this list, and was kept back deliberately in an earlier pass rather
   than converted blind: the caveat text is built by `renderExtras()` in
   `frontend/js/app.js`, one row at a time from server data (`caveat=` on the
   extra's own definition), not static markup in `index.html`, so
   `count.py` structurally cannot see it either way. Decision: leave it
   inline. It reads as a field-level warning attached to one specific
   row's Install/Reinstall/Remove action ("what happens if I click this"),
   not a section-level "why does Packages exist" aside, so decision 1
   already covers it; the different shape (JS-generated per row) is a
   reason the fix would look different, not a reason to weigh the
   question differently. A per-row `data-help-for` pair generated
   dynamically is possible if a future session wants the audit script to
   see it too, but is not needed for the copy rule itself: the caveat is
   already one or two sentences, not a wall of prose.

3. **Account & security's "If you forget your password" pair (the two
   paragraphs around `python -m tessellate --reset-password`) stays
   inline, decided in commit `9f32b22`.** Same reasoning as decision 2,
   applied to a destructive command instead of a per-row caveat: the text
   describes irrecoverable private-note loss right next to the command
   that triggers it, so it is a safety-critical warning attached to one
   action, not a section intro.

4. **Five more items decided the same way, this pass, once
   `count.py`'s remaining list was checked against what actually renders
   around each:**
   - Command palette intro (`#command-palette-intro`, ~line 315): the
     comment directly above it in the markup argues for keeping it
     visible ("What it can do, said out loud... These are real examples...
     they are replaced by the conversation the moment there is one"). The
     paragraph's whole purpose is to be seen before anything else is
     typed; a popover would undo that.
   - Documents' "Where are my documents kept?" dialog (`#doc-storage-dialog`,
     ~line 425), Tensions' "Where you disagreed with yourself" dialog
     (`#tensions-dialog`, ~line 477), Ask's idle screen
     (`#ask-idle`, ~line 956), the document history dialog
     (`#doc-history-dialog`, ~line 3049), and Meeting notes'
     (`#meeting-overlay`, ~line 8223) own intro: all five are already
     inside a `<dialog>` opened from a link-styled button, or (Ask's case)
     a one-time idle screen replaced the moment it is used. Each is
     already the progressive-disclosure step decision 1 asks for; putting
     a `data-help-for` popover inside a dialog that is itself the
     click-to-reveal step would hide the content twice.
   - About's hero tagline ("A 100% offline, local-first notebook...",
     `.about-hero`, ~line 7706): this is the app's own one-line identity
     statement directly under its name and emblem, the shortest and most
     essential text on the page, not an explanatory aside about why the
     About section exists. Converting an app's own tagline on its own
     About page into something the reader has to click to see would be
     backwards.

5. **Field-level hints already decided inline in earlier passes, listed
   here so nobody re-checks them:** the settings-tools sub-group hints
   (`tool-focus-help`/`small-model-help`, already popovers via `e6e48a9`),
   `#progress-motion-row`'s inline hint, the model-latency `<small>`
   under Diagnostics ("How long each kind of job has been taking...",
   ~line 6059 in the old numbering), the thinking-dots motion hint
   (~6439), `#log-terminal-hint`, `#desktop-console-hint`, and
   `#desktop-tray-hint`. Each sits directly beside, or is toggled by, the
   one control it explains.

6. **The two JS strings (`countjs.py`) checked this pass, both decided
   inline, for the same reason as decision 2 (Tesseract):** the
   dashboard's Tensions widget explain line
   (`frontend/js/dashboard.js:3156`, "Similar-notes search finds what
   belongs together...") and the Library skills panel's Background
   workers hint (`frontend/js/library.js:1649`, "Lets the AI work through
   your notebook on its own..."). Both are one or two sentences built
   with `document.createElement`, the same JS-generated shape as the
   Tesseract caveat, and both are short enough that they are not the
   wall-of-prose problem this task targeted. Converting either properly
   needs the trigger and panel created and inserted into the live DOM
   before `initHelpToggles(root)` runs against that subtree (it is only
   ever called once, at load, against the whole document today; no
   dynamic render anywhere in the app calls it a second time yet), which
   is a real behaviour change worth its own render-path regression check
   rather than a same-session, same-commit add. Left inline. Both strings are gone from the JS (grep, 2026-11-29),
   so `countjs.py` has nothing left to report and no future pass is owed.

7. **The desk frames bake one arrangement per pose, the app's first
   authored row (L-ui-modernisation-57, judge rung, 2026-11-14):** each
   frame carries its pose's lower body, wisps, tail box, hair and nebula
   as the app draws them under reduced motion (`atlasRigLower` not live:
   row 0 of the state, no drift path), the streams' redraw held at its
   drawn shapes and `--nmb-scale` held at 1, so two runs of a frame agree
   on all 51 lower, wisp, nebula and hair elements. No frame per variant:
   the asset budget has about 39 KB left against 11 to 13 KB a frame, and
   six rows a pose would need 300 or more frames. No lower-layer variant
   files: the engine (outside this row) would have to pick and cross-fade
   them, and per-frame streams blinked (INBOX 1670). The variation inside
   a pose stays live on `behaviour.Flow` (5 to 9 s holds eased over 2.4 s,
   FLOW_POSE and FLOW_LOWER, within 4 degrees of the torso, row 103).
   Measured numbers are on the row; shipping the frames is
   L-ui-modernisation-152 (a full render fails 39 tests). The frames are per
   look, not themed: one capture per look serves both themes.
8. **The contact book is a Library sub-tab, a contact a sheet (L-general-747,
   2026-12-21):** a list of people is browsed like Bookmarks, so Contacts sits
   beside it on the one glass card; a contact opens in `openSheet` with a
   kebab, as the entity page does, not a pop-up workspace (nothing is drawn).
   A contact is its person entity's stored form (`entity_id`), so the entity
   page opens it. Contacts stay out of the search index (a private one's
   words are sealed like a private note's); the tab's own filter finds them.
   rather than a same-session, same-commit add. Left inline then; the
   later pass is built (briefs-1011, 2026-10-11: countjs 1+1 to 0, HISTORY).
9. **The free designs become one blend (L-ui-modernisation-8502, hub 15,
   2026-12-26, from the owner's marks):** no whole-app jump and no pile of
   separate tweaks. Today's design is the base and every feature and theme is
   kept; the yeses are ledger rows, the maybes are drawn and judged inside the
   blend (`data-design="blend"`), the noes are not built under any name. The
   blend is shown to the owner page by page before anything lands.

## Phases 0 to 6: built

Moved whole to HISTORY.md ("Moved from the plans, 2026-10-05 (docs hygiene before 0.4.0: UI_MODERNISATION_PLAN)"): a plan holds open work only.

## Verification, every phase

- Sweep tables before/after in the commit message.
- Screenshots, light and dark, both widths, looked at *and* measured (pixel
  samples for any colour claim, `scrollHeight` for any clipping claim).
- `python -m pytest tests/` green; `ruff`; `node --check`.
- The four traps in CLAUDE.md still apply: stale server, stale `app.js`, a
  screenshot is not a measurement, "already exists" is where triage starts.

## Phase 7: the reports from the v0.2.2 round

Items 1 to 5 are built (below). Item 6, the agent activity panel, is owned by the retired agent-skills plan Phase C.

### Built: items 1, 3, 4 and 5

Moved to HISTORY.md ("Moved from the plans, 2026-09-09", UI_MODERNISATION_PLAN.md) on 2026-09-09: a plan holds open work only.

### Decided, 2026-09-13: how the page reader is reached (do not remake)

From INBOX 125: "alsi I want an easier and more accessible way to access the
ocr workspace as a proper and more central feature." Triaged against the
running app first, because "already exists" is where triage starts, and four
doors were already there: the Files row's own filled "Read this" / "Open
reader" (the 2026-09-12 decision above), the image card's kebab, the
lightbox's "Read text with AI" and its kebab's "See text on the page", and the
toast that offers the way back while a read is still running.

What every one of them has in common is the answer: **each door starts from a
file you have already found.** There is no way in from "I want to read
something", and the reader is absent from both of the app's own "what can this
do" surfaces. That is the same gap, in the same words, as the meeting
recorder's ("I would also like the meeting notes popup to be expanded as a
proper feature ... which is also accessible throughout the app, not just from
the dashboard"), and it gets the same answer, because inventing a second
pattern for the same shape is what DESIGN.md's recipe index exists to stop.

- **The command palette and Tools & features, and nothing new.** Ctrl/Cmd-K
  reaches "Read a document or image with AI" from any tab, and the features
  browser lists it beside Attachments, which is the entry a person who does
  not know the reader exists will actually meet. Those two are the app's
  answer to "make X reachable from anywhere"; a fifth per-file door, a nav
  item or a dock button would each be a new pattern for a feature that already
  has four.
- **It opens on a file rather than on a picker**, in this order: the file you
  last had open in it, else the most recently added readable file, else the
  Files sub-tab with a line saying there is nothing to read yet. The reader's
  own rail already lists every image and file in the notebook (it learned to
  load them itself when "if I open it from the lightbox when viewing an image,
  no other files or images show" was reported), so a picker in front of it
  would be a second list of the list it already has.
- **No new markup.** Both entries are rows in existing catalogues, so there is
  no new id, no new surface and nothing for the recipe index to cover.

### Decided, 2026-09-12: what a Files row is for (do not remake)

From INBOX 115, "the files rows in files still needs some ui improvement and
redesign, and better function". The row had grown by accretion: five
full-width blocks in a 1218px column, each carrying one short string, 257px
tall at 1440. The question "what should a file row let you do without opening
anything" is settled here so the next pass adds to a shape rather than
restacking it.

- **Two ranks, not five.** The name is the row. Under it, one wrapping line of
  facts at one rank: what the file is (kind, size, pages, added), whether it
  has been read and how much came out, and where it is used. Under that, the
  description, which is the only prose and the only thing that may take two
  lines. Anything new joins one of those three or it does not go on the row.
- **Four verbs, without opening anything**: open it in the reader (the row's
  one filled control), save a copy of the original, rename, delete. The last
  three live in the kebab, which is where every other list in this app puts
  them. "Save a copy" is the one a file list must have and this one did not:
  nothing in the Library could get a file back out of the notebook.
- **A fact is not a control and a control is not a chip.** The reading badge
  states; the "Used in" chips open the note they name; the kebab acts. A row
  that draws all three the same way is the report this decision answers.

### Decided, 2026-09-12: what the bottom of a picture card is (do not remake)

From INBOX 115 ("the bottom of the image cards in the library images
subsaection needs a desperate redesign and funection") and INBOX 118 after the
first pass ("still poorly designed and look unprofessional"). The Files row
decision above settles a row; this settles the card, which is a different
shape and was being restacked every pass.

- **The card is a picture and one paragraph about it.** Its name is on the
  photograph, its description under it, clamped to two lines, and nothing else
  is a permanent row. A card with nothing in it is short.
- **A fact is a line of text, a disclosure is a control, and neither is the
  other.** Where the picture is used is a count you read (`Used in 2 places`,
  the smallest type on the card, no ground, nothing to press). Whether text
  was found in it is a fold, present only when something is folded. One
  control holding both is what INBOX 118 called unprofessional.
- **Everything you can do to a picture is a row of the card's kebab**, not a
  control on it: open full size, copy the markdown reference, write a
  description, type the text in it, rename, save a copy, the two AI readers,
  and one row per place it is used. Two to three controls on a card at rest,
  against nine to ten before this work.
- **The grid wants equal heights, and the photograph pays for them.** The tile
  is a column, the frame is the one child that grows, with a 9rem floor and a
  16rem ceiling. Measured on six seeded cards at 1440: 261.5px each, bottoms
  within 0.1px, pictures 144 to 249.9px, and 1.0px of slack under the
  emptiest card against 54.5px before. The cost, and it is the accepted one:
  the six descriptions start at six different heights, because the only other
  places to put the difference are a hole under the short cards (what the
  owner reported) or reserved empty rows (what the owner reported first).
- **Provenance is inside the fold**, with the reading it describes. "Described
  by X, read by Y" has been called noise twice (INBOX 56 and the second design
  batch) and is not coming back to the outside of the card.

Built in `75a1d62`, `65cf876` and `4dd3f57`; probed by `scratchpad/ui-sweeps/imagecardfoot.js`
(shape and, with `pixelcontrast.py`, contrast from the rendered pixels) and
`imagecardmenu.js` (the menu rows, run rather than assumed).

**Reported a third time, 2026-09-13, and the decision above is not what was
wrong.** "redesign the bottom text area of the image cards in the library
images subtab again ... the block reads as four unrelated rows of different
weights, and the cards are uneven in height because some have the disclosure
and some do not." Measured before touching anything: the cards were already
equal (261.5px, bottoms within 0.1px), so what reads as uneven is what is
*inside* them, and it was three rows under the picture at three adjacent type
sizes (13.6 / 12 / 11.2px) with a foot running 9.6px to 115.5px across one row.
Three amendments, none of which reopens a bullet above:

- **The count and the fold share one line of facts**, which is the Files rows'
  own `.library-file-meta` shape rather than a new one. They are still two
  objects, one you read and one you press, which is what "a fact is a line of
  text, a disclosure is a control" asks for; they simply no longer take a row
  each. The fold's label on a card is "Text" (the full phrase is its tooltip
  and the heading inside it) because "Used in 2 places" plus a 128.8px chip
  does not fit the 161px a tile has, and a wrapped facts line puts the
  unevenness straight back.
- **The description holds its second line open** (`min-height: 2lh` while
  clamped, picture cards only). A one-line caption left the card 21.8px
  shorter inside than its neighbour, and the grid pays that out as a taller
  photograph, which is the unevenness the report names.
- **A two-row subgrid was built, measured, and taken out**, and this is the
  bullet above being confirmed rather than remade: it does equalise every
  picture (144px) and every foot (118.5px), and it puts the difference back
  as a hole, 75px under the shortest card. The three places to put that
  difference are still a bigger picture, a hole, or unequal cards, and the
  first is still the least bad.

Measured after, at 1440 on the same six seeded cards, in both themes: every
card with a caption and a fact is 240.7px with a 144px picture and a 95.7px
foot, the facts line is 32px whether it carries a chip or a word, the tail
under the last line is 0px, an opened fold takes the card's full width (159px
of 180px, no overflow) and the row grows with it, and contrast is 7.48 / 7.53 /
6.56 in light and 6.47 / 6.44 / 5.06 in dark.

## Phase 8: control docks: one grammar for every tab's head (2 sessions)

**The instruction, verbatim** (after Phases 0–7 were built):

> I would like you to go through the tabs and subtabs and features and
> redesign the controls and elements often in the top docks or bottom docks
> professionally. A lot of them just feel like buttons and elements chucked
> at the top of the main panels. […] So many of the main control elements at
> the top of each tab or subtab feel soo fake and rudimentary, not
> professional, they aren't aligned, they just feel like features there and
> note intentionally designed. Use all your ui and ux skills, features need
> to be properly grouped, use drop downs if you see fit but don't over use
> them, think spacing, alignment, hierarchy, learnability (A MUST! ALL
> ELEMENTS AND CONTTOLS OF THE SAME TYPE AND FUNCTION NEED TO BE, ACT, AND
> PLACED THE SAME APP-WIDE), accessibility.

**Measured at 1440 before this phase** (`scratchpad/…/docks.js`, one row
per dock: controls, distinct control heights, kinds):

| Dock | Controls | Heights | What the eye reads |
| --- | --- | --- | --- |
| Graph toolbar | 28 | 1 / 24 / 25 / 32 | two segments, a select, five buttons, a filled "New note" *and* "Concept maps" in the head row, a count and a legend below, every feature the tab has, in a row |
| Library head + toolbar | 2 + 16 | 18 / 30 / 36 | two switches, a segmented sort **and** a sort select saying the same thing, a view segment, a filter select, then eleven chips |
| Notes toolbar | 14 | 32 / 36 | title, refresh, Select, view segment, search, Semantic, help, sort, page size |
| Whiteboard top bar | 17 | 32 / 36 | back, board select, rename, add, layout select, then search, minimap, five menus, Library, fullscreen |
| Documents header + strip | 9 + 26 | 28 / 32 / 36 | see DOCUMENTS_PLAN.md §3.2 |
| Timeline toolbar | 9 | 24 / 32 | View, a select, Today, Options, Highlight, a filter, a count, help |
| Reminders | 1 + 8 + 4 | 28 / 44 | a magic row, eight presets, four due buttons, three rows of ghost buttons |
| Chat | 1 + 6 | 28 / 36 | a filled New, then a toolbar of six at a different height |

Seven docks, seven layouts. Phases 1–5 fixed the *recipes* (heights,
radii, gaps); what they did not fix is the **grammar**, what goes where,
in what order, in what kind of control, and that is what "chucked at the
top" means.

### The dock grammar (the rule the whole phase enforces)

One dock, three zones, read left to right, the same on every tab and every
sub-tab:

```
[ Title · context ]  [ Search ]  [ Filter ▾ ] [ Sort ▾ ] [ View ⋮⋮ ]   ·   [ Primary ] [ ⋯ ]
   identity            find        narrow       order      how          ·     act      more
```

1. **Identity first**: the title (or breadcrumb) and, when the surface has
   one, its context chip (the board's name, the space, a count). Never a
   control.
2. **Find, narrow, order, view, in that order, always.** Search is the
   first control after the title on every list surface. Filters are one
   `Filter ▾` popover (the Notes sheet from Phase 5 is the model) or a chip
   row *below* the dock, never both. Sort is one select, never a segment
   and a select. View is one segmented control with icons (rows / cards /
   grid), never text.
3. **One primary action, at the right, filled.** `New note`, `New
   document`, `New board`, `Send`. A second filled button in a dock is a
   defect. Everything else is ghost or icon-only.
4. **Utilities at the far right, in a fixed order**: refresh, help, ⋯.
   Refresh is always the same icon in the same place; help is always last.
5. **Seven visible controls per row, then overflow.** An eighth goes into
   `⋯` or a named popover (`Options ▾`, `Insert ▾`). Menus are for verbs
   that are used sometimes; a verb used every minute stays in the row.
6. **One height, one baseline, two gaps.** `--control-h-lg` for every
   control in a dock, `--space-3` inside a group, `--space-4` between
   groups (Phase 2's numbers), the group boundary drawn by gap alone,
   never by a rule or a border.
7. **The same control does the same thing everywhere.** A segmented
   control changes *view*; a select changes *sort or filter*; a switch is a
   *setting* and lives in a popover or in Settings, not in a dock; a chip
   is a *filter you can see*. A control that breaks this on one tab is
   moved, not styled.
8. **Accessible by construction**: every dock is `role="toolbar"` with
   roving tabindex (arrow keys move between controls), every icon-only
   control has `aria-label` and a tooltip, every popover is
   `aria-expanded`/`aria-controls`, focus returns to the opener on close,
   contrast ≥ 4.5:1 measured with `pngpixel.py`.

Phase 8's surface-by-surface work list and its acceptance are built (`tests/test_dock_grammar.py`, `docks.js`); moved to HISTORY.md, "Moved from the plans, 2026-11-09 (book5-1109: UI_MODERNISATION_PLAN)".

### The two bars that are not docks (added by direct instruction)

- **The top bar** (`#top-bar`: logo, space switcher, notifications, theme,
  settings, lock, quit) and **the tab bar**: one height, one gap, utilities
  in the same order as every dock's, the space switcher as a select-shaped
  control rather than a button that looks like a tab. Phone: the tab bar
  moves to the bottom (Phase 9).
- **The whiteboard top bar** (`#wb-topbar`): a menu bar is its own valid
  pattern (Insert · Edit · Arrange · View · Board) but it follows the
  dock's zones: identity (Boards ‹, board select, rename, new; the Map
  chip, layout, Tidy), find (search, navigator), the menus, actions
  (Library, fullscreen): one height, and its menus on the `.dock-menu`
  recipe so they close on pick, outside click and Escape like every other
  menu. The floating tool palette and the properties panel take the
  popover shell. Nothing on the board may feel like a different app.
### Built, second sitting

Moved to HISTORY.md ("Moved from the plans, 2026-09-09", UI_MODERNISATION_PLAN.md) on 2026-09-09: a plan holds open work only.

## Phase 9: responsive by device, on purpose (1 session)

**The instruction, verbatim:** "Also intentional and adjusted design that
alters specifically for smaller resolutions like for iPad, tablet, iPhone
etc."

Phase 5's phone work was reactive, each 390px finding fixed where it was
found. This phase makes the breakpoints a design, stated once:

(Corrected 2026-10-05, audit FE-11: built as a design but not held. The
audit counted 58 distinct width queries, with `max-width: 600px` and
`min-width: 600px` both matching a 600px window, and 720 the same.
`tests/test_breakpoints.py` now fails on a width on both sides and on any
new width outside the set below; the double matches are gone and the count
is 48. The 720, 640 and 900 groups were moved onto the bands on 2026-10-05:
HISTORY.md, "Moved from the plans, 2026-10-05 (UI_MODERNISATION_PLAN Phase 9,
the off-band widths)"; the whiteboard file's last ten followed (HISTORY.md,
"Moved from the plans, 2026-10-05 (the whiteboard file's off-band widths,
op5)"), and the three groups are empty.)

| Width | Device | What changes, app-wide |
| --- | --- | --- |
| ≥ 1100 | desktop, iPad landscape with a sidebar | the layout above; sidebars open |
| 820–1100 | iPad landscape, small laptop | sidebars collapse to icons; docks keep seven controls; whiteboard properties panel becomes a sheet |
| 600–820 | iPad portrait | one column; sidebars are sheets from the left; docks keep identity + search + `Filter ▾` + primary, the rest in `⋯`; two-up card grids |
| < 600 | iPhone | the phone rules from Phase 5, applied to every tab: strips scroll, one control row, the primary action pinned bottom-right as a floating button, bottom docks (chat composer, the documents formatting bar) above the on-screen keyboard |

Rules: touch targets 44 × 44 CSS px at < 820 (`--target-min` steps up in
the 820 media block, not per component); `env(safe-area-inset-*)` on the
top bar, the status bar and every bottom dock; `hover:` styles gated behind
`@media (hover: hover)`; the tab bar becomes a bottom tab bar at < 600
(thumb reach), with the top bar keeping identity and utilities only;
`prefers-reduced-motion` honoured in the same block.

Acceptance: `errors.js` at **390, 820, 1024 and 1440**, 0 findings on
every tab and sub-tab; `all.sh` gains `WIDTH=820`; a `touch.js` sweep
(Playwright `hasTouch`, `isMobile`) taps every dock control on Notes,
Library and Chat at 390 and asserts each hit target ≥ 44px and that no tap
lands on two controls; screenshots at all four widths in the shots set.

## Built: Phase 9

Moved to HISTORY.md ("Moved from the plans, 2026-09-09", UI_MODERNISATION_PLAN.md) on 2026-09-09: a plan holds open work only.

## Not in this plan

New features. The plan is subtraction and alignment; the feature backlog
(BACKLOG.md) waits until the shell is quiet.

## Phase 10: the Liquid Glass adoptions (½ session)

DESIGN.md's "Taken from Liquid Glass and the HIG" rules 2, 3, 4, 8, 10 and
12, as the placed items below (INBOX 100 to 104). Rules 2, 3 and 12 are
built (100, 101, 103; moved to HISTORY.md, "Moved from the plans,
2026-09-09"). Rule 4's clear variant (102) is built too, as the `--glass-filter-clear`
token and a ratchet (HISTORY.md, "Moved from the plans, 2026-10-04 (the
top bar mode and the glass recipe)"). Rule 10's receding tab bar (104)
is phone work and moves to Phase 11 with the rest of it. Deliberately not taken: refraction and lensing (measured too costly),
title-case headers.

## Phase 11: the phone, done properly

The owner, 2026-09-09: "the mobile view still needs quite a lot of work but
that isn't for this PR, scope and plan it for later sessions." Phase 9's
under-600 rules are moved here whole; this PR ships desktop and tablet.

**Decisions (made here).** The phone is a design of its own, not the
desktop squeezed: one column, one thing at a time, the primary action
within thumb reach, every panel a sheet, every list a full-width row.
Standalone (installed) mode and the browser tab get the same layout;
`env(safe-area-inset-*)` on every fixed edge. Nothing is hidden that the
desktop has; it is reached through a sheet or a ⋯ menu instead.

1. **Navigation.** The five-item bar and its More sheet are built (2026-09-13;
   the block, with its numbers, is in HISTORY.md, "Moved from the plans,
   2026-09-13"). What is left of item 1, in order:

   - The recede (INBOX 104) and the top bar's own reduction are built;
     both blocks are in HISTORY.md ("Moved from the plans, 2026-10-19
     (mobile1314)"). The bar's rework for INBOX 1314 is under "Placed from
     INBOX, 2026-10-19" at the end of this plan.

2. **Notes.** Capture as a full-height sheet from the floating + button;
   the list as full-width rows with swipe actions (pin, bin) matched to
   the row's menu (the HIG rule); filters in a sheet; the note view as a
   page with a back button, its actions in a bottom bar.
Phase 11 item 2 (Notes on a phone) is built, 2026-09-20: the rail gone below 600, filters as the fold, the floating +, swipe actions, the note page. Decision kept: the Capture sub-tab is the sheet (a sheet over it would be a second capture surface). Moved to HISTORY.md, "Moved from the plans, 2026-11-09 (book5-1109: UI_MODERNISATION_PLAN)".
3. **Chat: built** (2026-09-20). Moved to HISTORY.md ("Moved from the plans, 2026-10-10 (Brief 72b)").
4. **Graph: built** (2026-09-20). Moved to HISTORY.md, the same section.
Phase 11 item 5 (Library and Files on a phone) is built, 2026-09-20: the share sheet and the reader full screen with a bottom bar. Decision kept: two-up cards were decided the other way, one full-width column at 600 stands. Sharing a file (an image from the camera roll) is built 2026-11-12 (L-ui-modernisation-7, HISTORY). Moved to HISTORY.md, "Moved from the plans, 2026-11-09 (book5-1109: UI_MODERNISATION_PLAN)".
Phase 11 item 6 (Documents on a phone) is built, 2026-09-20. Decision kept: Edit is the page, not a sheet over it. Moved to HISTORY.md, "Moved from the plans, 2026-11-09 (book5-1109: UI_MODERNISATION_PLAN)".
Phase 11 item 7 (Whiteboard and maps on a phone) is built, 2026-09-20. Decision kept: the board's top bar is not reduced to a kebab (a menu bar is the dock grammar's exception; a phone-shaped board bar is WHITEBOARD_PLAN's). Moved to HISTORY.md, "Moved from the plans, 2026-11-09 (book5-1109: UI_MODERNISATION_PLAN)".
Phase 11 item 8 (Settings, dashboard, timeline, reminders) is built or decided, 2026-09-20: Settings keeps its phone shape. Moved to HISTORY.md, "Moved from the plans, 2026-11-09 (book5-1109: UI_MODERNISATION_PLAN)".
Phase 11 item 9 (Touch: the 44px floor and no hover-only affordance) is built, 2026-09-20. Moved to HISTORY.md, "Moved from the plans, 2026-11-09 (book5-1109: UI_MODERNISATION_PLAN)".
10. **The status bar at 320: taken, the first way.** Measured 2026-09-12,
    after the header was made to fit: at 320 x 844 the page still scrolled
    sideways, 355 in 320, and the bar was the cause (its six surviving items
    need 355px: the AI dot 28, reminders 18, the nav group 147, undo 44, redo
    44, the agent dot 18, plus gaps). The bar is deliberately `nowrap`, since
    a wrapped status bar changes the height of the window's furniture as its
    own text changes, so of the two options here it took the scroller: below
    400 the bar scrolls with the `edge-fade` recipe every other overflowing
    strip uses, and nothing is hidden. Measured after: the page is 320 in 320
    and 360 in 360, and every width from 320 to 1024 is clean. The second
    option, one action and a sheet, is still the right end state and is this
    phase's own item 1.

**What is actually open here, measured (2026-09-13, at 360, 390 and 820).**
Before building any of the ten items above, the running app was measured, because
two of them turned out to be mostly done and one of them turned out to be a
different problem than the list says.

- **The bottom tab bar exists and is five columns** (`#phone-tab-dock`,
  10-responsive.css; `dockTabBar`, app.js). Measured at 390, 360 and 320: five
  columns, every caption whole, one row, flush to the bottom edge, no sideways
  scroll. The block is in HISTORY.md.
- **Touch is clean across the band.** `touch.js` with `hasTouch` and
  `isMobile`: 17 surfaces, 0 findings at 390, 360 and 320. The last of them was
  the settings sheet's head being squashed to 36px around a 44px control row
  (fixed 2026-09-13, 10-responsive.css); the same squash is there at every
  width and is invisible above 360 because the head does not wrap, so the
  general fix is open work for whoever owns that surface.
- **The sheets: one recipe, two in place, and the boundary between them is now
  written down** (2026-09-13). `openSheet` builds a *modal bottom* sheet out of
  nothing; the two that predate it are *in-place* sheets, elements already on
  the page that become one inside a band. They are not being moved onto
  `openSheet`, and that is a decision rather than a postponement: each would
  lose the thing it was built for (the sidebar keeps a rail on screen carrying
  its own opener, which is the way back; the graph's is deliberately not modal,
  so the map it came from stays visible as the sheet's origin), and it would
  mean moving a live subtree in and out of a dialog on every open. What they do
  share, from this session, is the dismissal: `wireInPlaceSheetDismissal` in
  app.js gives both a captured Escape, a press outside and focus back on the
  opener. DESIGN.md's "A sheet" row carries the boundary;
  `tests/test_ui_recipes.py` holds the ratchet at two and the shared dismissal.
  Measured at 390: the sidebar
  sheet opens from its rail, a captured Escape closes it past a handler on
  `document.body` that stops Escape (the bubbling one it had never saw that
  event at all), a press outside closes it, and focus lands back on the toggle
  with `aria-expanded="false"`; the More sheet the same.
- **A finding at 820, which is not a phone at all: fixed** (2026-09-13). The
  header was 112px there, two rows, on a band whose own rule says "the tabs are
  icons, and the header is one row", and the buttons were 36px tall. The block,
  with its arithmetic, is in HISTORY.md ("Moved from the plans, 2026-09-13").

11. **Gates.** `scratchpad/ui-sweeps/phone.js` exists (2026-09-13) and holds
    four of them per tab at 390x844 and 430x932: no horizontal scroll (page and
    inside every surface), no control under 44px, one column, and the primary
    action's y reported. Two of the list are not in it, for reasons worth
    keeping: **the primary action's position is reported and not failed**,
    because four of the seven tabs have no filled action at all (the graph's is
    a menu row) and inventing one is a design decision a sweep does not get to
    make; and **the composer above a simulated keyboard cannot be measured
    here**, because the sandbox has no soft keyboard and Playwright does not
    fake one, so `visualViewport` never shrinks. Two taps to anything is in
    `phonetabs.js` and `phonemore.js` already.

    **errors.js and contrast.js at 390: done** (2026-09-20). errors.js already
    took a width and is clean at 1024, 820 and 390 (0 errors, 0 layout
    findings each). contrast.js took **no viewport at all** and had therefore
    only ever run at `boot`'s default 1440x900, which is the whole reason this
    line was open. It takes WIDTH/HEIGHT now, a touch context below 600, and
    two things it had to learn to reach a phone: Settings opens through
    `openSettingsModal` rather than `#settings-btn` (hidden below 600, where
    Settings is a row in the header's `...` menu) and its sections are reached
    the same way (the section strip is hidden below 600), so every one of the
    twelve had been "ok" at phone width by never being looked at. It also
    reports **how many text elements it measured**, because "ok" and "nothing
    rendered" printed the same line before, and that count caught one on its
    first run: `whiteboard` was in its tab list with no `#tab-whiteboard` to
    open, so `revealTab` hid every page and the sweep measured an empty window
    at every width it has ever run at. A board is opened from Boards & maps now
    and measures 88 text elements at 390. Result: 33 surfaces per run, 0
    low-contrast, at 390, 820 and 1440 in light and dark.

    The owner screenshot set was dropped (owner 2026-11-12, LEDGER L762):
    anything needing the owner's eye is asked as its own question with numbers.

12. **Content gets the screen: built** (2026-09-23, INBOX 392: "the mobile
    view is still very broken, takes up a lot of the screen"). Gate:
    `scratchpad/ui-sweeps/phonechrome.js` (chrome at most 25% of the height,
    content in the top 40%, no sideways scroll, no cut picker, 44px targets,
    no row drawing over its own text, nothing fixed on the tab bar), PASS at
    390x844, 768x1024 and 1024x768 in the new default look. Before and after
    at 390: chat chrome 266 to 170px, notes 206 to 164, the reminders list
    from y=836 to 188, the library's first card from 407 to 304. The block
    with its numbers is in HISTORY.md ("Moved from the plans, 2026-09-23").

    **What each surface is for on a phone** (the owner, 2026-09-23: "actually
    intentionally designing for those resolutions, and not just adapting to
    them"), which decides what is first on its screen:
    - Dashboard: see what is due and start something; the greeting, search
      and the two launch rows, then the widgets.
    - Notes: find a note and read it; the row is the note (swipe to star or
      bin, tap to open, ⋯ for the rest), capture is the floating +.
    - Chat: ask and read the answer; one head row, the transcript, and a
      composer whose second row is mode, attach and the gear; the model and
      tools live in the gear's sheet.
    - Library: find a thing and open it; one head row, the kind chips in
      one sideways row, cards of three lines.
    - Timeline: scan what happened when; the table, the floating Today.
    - Reminders: see what is due and tick it off; the list is the page,
      adding is the floating + and a sheet.
    - A board: look and move around; the canvas under one bar, two fingers
      for the camera, the tool sheet at the foot.

    **Decisions (made here).** Below 600 the status bar is not a bar: Back,
    Undo and the AI dot move into the header and every other control is a row
    of the header menu, returning as a bar only for a running job, offline or
    power saver (this moves the AI dot out of the status bar item 1 left it
    in, because the bar itself left the screen). A coarse pointer gets the
    44px floor at every width, not only below 820 (supersedes band 2's
    tab-strip-only floor; an iPad in landscape is 1024). A form that fills a
    narrow first screen is a sheet from the list's own filled action (below
    1100, Reminders). Below 600 a ⋯ menu is an action sheet
    (`openKebabSheet`); a menu at the pointer stays at the pointer.

    The two items left open here are closed: HISTORY.md, "Moved from the plans, 2026-12-05 (wc-lane-d: UI_MODERNISATION)".

## Phase 12: density, refinement and WCAG 2.2 (the owner, 2026-10-10; Brief 41)

The owner's words, verbatim: "the ui still needs a more modern and professional
polish. I think an issue might be that some of the ui elements, controls and
dropdowns are too large and bulky and have too large spacing and margins around
them and gaps around panels?? like the vs code ui is a lot more cleaner and
refined and the sidebar is still floating but its more subtle, the controls are
smaller and intentional, not wierdly bunched. I think a lot of surfaces need this
modern redesign. also on microsoft teams I noticed on the sub menu bars, there
are grey underlined hover states, and when I hover over icons, no semi
highlighted border box appears behind them, I just hover over or click on them
and the icons themselves change to the highlighted colour." "also I think the
topbar is a little large but idk maybe not. maybe research design principles or
standards?? ensure wcag 2.2 accessibility is followed and complied with." "all
the controls and docks on each page and dropdown menus and popup menus and
stuff just need a major polish and refinement and they all need to be
consistent across the app. think maximum learnability, minimalist and
instinctive to use." "the reminder dropdowns for setting datetimes and stuff,
they need a custom style. I also think there needs to be a better and more
primary calendar feature paired with the reminders." "on vs code selected lines
have their line number bolded, the line subtly bordered and there are also
indentation lines." "Note metadata and chat bubble metadata still feels
incredibly messy, not modern, and unrefined." "Some tooltip buttons are circles
and some are rounded squares."


### Decisions, 2026-10-10 (do not re-decide)
1. **A density scale in tokens.** Control heights 28px (dense: docks, toolbars,
   sub-menu bars), 32px (default: forms, menus), 40px (touch, phone); icon
   buttons square at the row's height; gaps on a 4px grid (4, 8, 12, 16); panel
   padding 12px; the sidebar gutter 8px; the topbar 44px measured (today's
   number recorded first). One token set in `00-tokens-shell.css`; no literal
   heights in the other files (`test_style_scale.py` extends to heights).
2. **The hover grammar.** An icon button changes its icon colour on hover and
   focus (no box behind it); a sub-menu bar item takes a 2px underline (Teams);
   a text button keeps its box; a row takes a tint. Active states keep a box
   with the accent at low alpha. Recorded in DESIGN.md with a lint in
   `test_ui_recipes.py` (no `.ghost:hover { background` on icon-only buttons).
   **Amended 2026-10-10 (INBOX 784/788, the owner: "not all buttons have the
   same hover states"):** an icon button takes the same quiet box as a text
   button, glyph to full ink, never an accent tint; DESIGN.md rule 4 and the
   "One hover for every button" recipe hold it.
3. **One radius per class** from tokens: pill for segments and chips, the
   button radius for buttons (circles only for the companion and avatars),
   the panel radius for panels and menus. Tooltips and help triggers are the
   same shape everywhere (the owner's "circles and rounded squares").
4. **WCAG 2.2 AA as a sweep** (`scratchpad/ui-sweeps/axe.js`, tag wcag22aa):
   target size at least 24 by 24 CSS px (2.5.8); focus visible with a 2px ring
   at 3:1 against its background (2.4.11, 2.4.13); text contrast 4.5:1 and UI
   contrast 3:1; every drag action has a non-drag alternative (2.5.7: boards
   and maps move by arrow keys and menus; reorders have Move up and down);
   help in a consistent place (3.2.6: the ? popover at the section head);
   redundant entry avoided (3.3.7); the lock screen allows paste and a password
   manager (3.3.8). The sweep runs per surface and its counts go in this phase.
5. **Custom pickers.** Date and time (reminders, the timeline, documents'
   properties) on the sheets-selects recipe: a month grid with keyboard
   navigation, a time list in the person's clock format, typed entry accepted
   (`when.py` parses it), today and clear actions, measured at 1440 and 390.
6. **A calendar view** of reminders and dated notes: TIMELINE_PLAN's Calendar
   mode (month and week), not a new tab; reminders draggable between days with
   a keyboard alternative; the day strip (INBOX 561) becomes its week row.
7. **Metadata rows**: one muted line per card or bubble, chips only for state
   (pinned, due, unsaved), the kind icon first, the time last and pinned to the
   card's corner (INBOX 745 (a)); the same rule on note cards, chat bubbles,
   library cards and timeline rows; a census before and after
   (`perf2-1005-census.js` counts and heights).
8. **The code editor's active line** (DOCUMENTS 21): bold line number, a subtle
   full-width border, indent guides; the writing checks everywhere rule is
   DOCUMENTS 21's.
9. **Research is recorded, then applied.** The agent reads the ui-ux-pro-max
   skill's UX guidelines and styles, the Apple HIG and Fluent 2 density and
   hover sections, VS Code's workbench metrics and WCAG 2.2's new criteria, and
   records the ten rules it takes (with the number each sets) in DESIGN.md
   before changing CSS. "Reasoned UI is not observed UI": every change is
   measured in Chromium at 1440, 1024 and 390, light and dark, and the sweeps
   (errors, docks, contrast, touch, axe) pass on the head.

### Steps
1. The census: today's control heights, gaps, radii, hover boxes, topbar height,
   per surface (the numbers in this phase).
2. Tokens and the scale (1), topbar and docks first.
3. The hover grammar and radius classes (2, 3) with their lints.
4. The WCAG 2.2 sweep (4) and its fixes, surface by surface.
5. Pickers (5), then the calendar mode (6).
6. Metadata rows (7); the editor's active line (8).
7. DESIGN.md, help, CHANGELOG; the Built block to HISTORY.

Steps 1 to 4 and 6, and step 5's pickers, built 2026-10-10 (Brief 41): moved to HISTORY.md ("Moved from the plans, 2026-10-10 (UI_MODERNISATION Phase 12)"). The three left open (5b, 7 on bubbles and cards, 1's padding and gutter) are closed: HISTORY.md, "Moved from the plans, 2026-12-05 (wc-lane-d: UI_MODERNISATION)".

## Settings information architecture (INBOX 444)

The owner, 2026-10-03: "a major expansion, improvement and modern/professional
ui/ux redesign of the models settings page suggested downloads section ... the
settings needs better designing, rearrangement, better internal navigation and
cleaning up." Measured first with `scratchpad/ui-sweeps/settingsia.js`
(1440x900 and 390x844, a fake Ollama so Models is whole: `scratchpad/
fake_ollama_server.py`).

**Before:** 20 sections; 30,557px of settings at desktop width and 51,331px at
390; 65 groups, 1,097 controls (253 of them Logs rows), 44 help popovers; 47
one-line descriptions that wrap at 1440, 170 at 390. Models 4,737px at 1440
and 10,275px at 390, with the search engine, the search index and (two
sections away, in General) the search relevance floor that tunes them. Nine
concerns set from two or three sections (a background job's model: Models and
Tasks; web search: Tools and Web search; search relevance and the index:
Models and General; clearing old data: General and Import & export; how Atlas
answers: Models, Tools and General). Suggested downloads: 31 rows, 29
identical filled Download buttons, a 2,237px box (6,313px at 390), no
mention of memory or of whether a model fits this computer. The nav had four
groups, a search that only hid nav buttons, arrow-key walking, and no index
inside a 4,000px section.

### Decisions made

1. **Six nav groups, by what the person is doing:** AI (Models, Search and
   index, Personas, Skills, Tools it can use, What it remembers, What it
   learned, Web search); Notebook (Profile, General, Templates, Import &
   export); Look and feel (Appearance, Keyboard shortcuts); Privacy and
   security (Account & security, Privacy); System (Packages, Background
   tasks, Logs); Help and About. Profile sits with the notebook, not the AI:
   it is the person's own record. `tests/test_settings_ia.py` pins the order.
2. **One new section, `searchindex` ("Search and index"):** the search
   engine, the search index and the search relevance floor, which were in
   Models (two) and General (one). Measured reason: Models was the second
   longest pane and the three are one concern.
3. **Answer style moves from General to Personas:** it is Atlas's voice, and
   the Personas pane already says so. General is left with the recycle bin,
   chat history, notifications and writing.
4. **Settings that guard something stay beside it.** "Keep Atlas on this
   machine" stays with the backend address it guards; the Privacy pane
   reports, it does not duplicate.
5. **Every existing id and `data-section` is kept.** A deep link that names a
   control is resolved to the section that holds the control now
   (`openSettingsModal` reads `closest(".settings-section")`), so a later move
   cannot strand a link; callers were also updated, and a lint
   (`test_a_link_names_the_section_that_holds_its_target`) keeps them honest.
6. **No section is merged away this round.** Templates, Skills and Personas
   list rows and the sampling sliders were fixed and are guarded by
   `tests/test_badge_recipe.py`; they are not touched.
7. **Internal navigation is one lazy file, `settings-find.js`** (loaded with
   the first open of Settings, so outside the boot gzip budget, which sits
   842 bytes under its cap). The nav search existed (it hid the sections whose
   text lacked the word); it now also lists the matching settings (a group
   head or a control's label, with the section and group), capped at eight,
   and a press opens the section and rings the setting. A long section (four
   group heads or more, at least 1.5 windows tall) gets a sticky index of its
   heads with the current one in `aria-current="location"`. The hash route
   `#/settings/<section>` already existed (router.js) and is kept as the only
   deep link; no per-setting hash. Enter on a nav entry (or a click) puts the
   focus on the section heading; the arrow keys still walk the list and keep
   the focus in it. Recipes: two rows in DESIGN.md, linted.
8. **Suggested downloads are model cards**, grouped by purpose (chat and
   filing, bigger machines, search, images, reading text), `settings-models.js`.
   One starting pick per group, in the catalogue's own words, labelled "our
   starting pick" and not a benchmark; it is the one filled button in its
   group. The server owns the numbers: the memory a model asks for
   (`ram_gb`: stated where the catalogue says "Needs ~16 GB", else the
   download size x 1.15 + 0.7 GB rounded up to a half), what it is good at,
   and the fit verdict against this computer's memory (`GET /models/hardware`,
   standard library only): Fits under 60% of memory, Tight to 85%, Too big
   above. System memory only; a GPU's own memory is not measured, and the page
   says so behind its '?'. A too-big download asks first. "Hide models too big
   for this computer" is a per-viewer switch.
9. **Download another model** takes an Ollama name or a Hugging Face link or
   `hf.co/` name, says what it is before anything downloads
   (`POST /models/inspect`, no network, no claim of a size), and then it is a
   card like the others, with the same progress and Cancel. `/models/pull`
   refuses what the check refuses. Only ollama.com and Hugging Face names are
   accepted; a name carrying another registry's address is refused.
10. **Closed 2026-12-05 (wc-lane-d): the Tools and Appearance panes stay one indexed pane each, not split;** moved to HISTORY.md ("W34 gap5, Back off the manual or Statistics").

### The arrangement of 2026-12-22 (the design pass, L-general-4521)

- **Old rail:** AI (Models, Search and index, Personas, Skills, Tools it can use, What it knows about you, Web search);
  Notebook (Profile, General, Templates, Import & export); Look and feel (Appearance, Keyboard shortcuts); Privacy and
  security; System (Packages, Background tasks, Logs); Help and About. Seven AI pages stood above the first everyday one, and
  the switches that decide where a note is filed were two groups inside Background tasks, the 18th page of 20.
- **New rail:** Everyday (General, Appearance, Keyboard shortcuts, Profile); Notebook (Filing and pictures, Search and
  index, Templates, Import & export); AI (Models, Personas, Skills, Tools it can use, What it knows about you, Web
  search); Privacy and security, System and Help and About as they were. This replaces decision 1's order.
- **One new page, `filing` ("Filing and pictures"):** both groups of Background tasks that act on what you save, open.
  Background tasks keeps what runs, its schedule, battery and Quit. The search boxes' two switches move from General to
  Search and index, where the rest of search is. Every id and fold key is kept, so links and stored choices hold.
- **Every row ends in its control:** switches moved to the edge the menus and buttons end on. A group that saves a value
  has one way back, "Reset to default", with Undo.
- **Kept for a reason:** six groups and the tab row in each page; both are how a page is found, and the presses below
  did not improve by removing them.

### What appears over every page, 2026-12-23 (w-dsgn-overlays-1222)

Notices, before: one place (bottom right, a phone's foot), up to three cards stacked, over whatever was there; a press
within 400px made it step aside, its own Undo with it; no key reached it; a new thing offered Undo alone.
After: one card at rest, the rest counted on it; it is placed clear of the open menu, the dialog's controls and the
focus, and stays pressable; Alt+T goes to its first button and back; a new thing offers Open it or Show it.
Sheets, before: every sheet rose from the bottom edge at every width. After: under 600px the bottom edge, from 600px
the middle of the window with the dialog's radius and room; only a panel read beside the page (`panel`) stays low.
Menus of one choice, before: a tint, a drawn tick or a dot, per file. After: `radio` and `current`, one look, said aloud.
`⋯` in a bar and `⋮` at a row's end stay two glyphs: the owner's rule (INBOX 706), pinned by its test.

## Placed from INBOX, 2026-11-11 (tray at its cap)

- compalive-1109: built but for three desk acts, now L-ui-modernisation-287; text moved to HISTORY.md ("UI plan task 17 recount, 2026-12-05").

## Placed from INBOX, 2026-10-05 (ledger triage)

460: closed with L904 (HISTORY.md, "UI plan task 17 recount, 2026-12-05").

## Placed from the owner's list, 2026-10-10

Entries are the owner's words, then the recommendation. Bugs come first, then design requests.

### Bugs

- Twelve owner-list items verified built 2026-12-05 (Done starts the tour, Settings tabs do not overlap, Done removes the first-steps card, package progress, PDF install button, custom metadata, metadata rows, help-button shape, density, topbar and WCAG, background logs, OCR in quick access): HISTORY.md, "Moved from the plans, 2026-12-05 (wc-lane-d: UI_MODERNISATION)".
- The first-run popups bullet is built (uiset): HISTORY.md, "Moved from the plans, 2026-10-11 (uiset, the first-run queue)".
- Box in the corner: L-ui-modernisation-288.

### Design requests

- "very messy"
  Done 2026-11-14 (L-ui-modernisation-53): the census's alignment column found Home worst (the first-steps card 3px off the widget column); fixed.
- The panel like a demo: L-ui-modernisation-289.
- No vertical gap: L-ui-modernisation-290.
- Controls polish: built by Phase 12 (Brief 41) and Phase 8; moved to HISTORY.md ("UI plan task 17 recount, 2026-12-05").
- Quick access meatball: L-ui-modernisation-291.
- First-run workflow: queue built; the spotlight is L-ui-modernisation-292.
- Packages progress: built (the twelve verified 2026-12-05); moved to HISTORY.md ("UI plan task 17 recount, 2026-12-05").
- More utility: the utilities, statistics and palette tables below are built; moved to HISTORY.md ("UI plan task 17 recount, 2026-12-05").

### 12z Learnability, 2026-10-10 (INBOX 749)

Measured and met 2026-12-05 (wc-lane-d): see HISTORY.md, "Moved from the plans, 2026-12-05 (wc-lane-d: UI_MODERNISATION)". The decision stands: learnability work is a row here, measured by `scratchpad/ui-sweeps/learn.js`, never a new plan.

## Phase 13: the design review, every surface against the principles (Fable, 2026-10-10)

The owner, 2026-10-10: "do the same thing for the apps design, learnability,
structure, accessibility, usability, hierarchy, how tools and elements are
arranged, styled, bundled, positioned, spaced, colour ... what is poorly
designed ... for all surfaces." Phase 12 took the owner's observations
(density, hover, pickers, metadata, circles). This phase takes the
principles, measures the stylesheet and the markup against each, and names
what is poorly designed with its number.

**Method and limit.** The stylesheet was measured (16 files, 73,672 lines,
2,603 selectors, 412 custom properties) and `index.html` parsed (1,015
buttons, 15 dialogs, 110 selects, 278 inputs, 22 textareas, 347 dock
classes, 98 help popovers, 7 tabs). Brief 56 then observed the rendering
(2026-10-10; Chromium at 1440x900 and 390x844 touch; a notebook of 38 notes,
5 documents, a board and a map): `scratchpad/ui-sweeps/hierarchy.js` for the
counts, `contrast.js` (46 surfaces, both widths, both themes), `axe.js` (axe-core
with the wcag22aa tag; there is no `axe.js`, this is the sweep the plan
meant) and `a11yname.js`. "Visible" is `checkVisibility()` with a box of at
least 4 px; "in view" is also inside the first viewport. Each "Today" below is
an observed number unless it says "markup".

### 13.1 The principles, each as a rule with a measurement

DESIGN.md already carries contrast, alignment, repetition and proximity
(its "principles" section) and the recipe index. These are the rest, in
the order a person meets them, with what the code says today.

| # | Principle | The rule here | Today, measured | Judgement |
| --- | --- | --- | --- | --- |
| 1 | Hierarchy | one primary action per surface; three levels of emphasis (primary, quiet, ghost); the eye lands on the content, then the one action | 1,015 buttons in the markup. Visible at rest at 1440 (390): Notes list 316 (268; 63 and 24 in the first view, 38 note cards), capture 19, writing room 27, Ask 19, Chat 26 (19), Graph 11 (9), Timeline 17 (16), Reminders 20 (14), Documents 22 (10), a Library section 14 to 99 (the Skills list 99), an open board 35 (8), an open map 30 (10), a Settings section 28 to 167 (4 to 141), the Dashboard 24; the chrome adds 25 (11). Filled (accent) buttons: exactly one on 16 of 20 surfaces at 1440; two on the Dashboard (Save, Generate this week's dig) and the writing room (Compose, Save); none on Boards and Contents; at 390 the floating New note makes it two on Ask and three on the writing room. `.primary` is on 0 visible buttons (the fill is the base `button` rule) | one primary is nearly met (decision 20 holds on 16 of 20); the count of doors is the problem: Notes 316, Settings help 167, Skills 99 |
| 2 | Grouping (proximity, common region) | related controls share a container; a dock folds by width, never by count; unrelated groups are two spacing steps apart | 347 dock classes; `test_dock_grammar` holds the grammar. Of 14 content docks at 1440, 6 show more than seven items: Notes 10, Graph 9, Library 9, Chat 8, Timeline 8, Boards 8 (Library docs and media 7); at 390 none does, because 4 to 21 rows per dock sit in the folded menu | built 2026-11-01 (INBOX 1520): every dock folds by width, nothing by count (HISTORY, "Moved from the plans, 2026-11-01") |
| 3 | Alignment and rhythm | everything on the 4 px grid; one left edge per column | spacing literals off the scale: 7.2, 6.4, 4.5, 3.6 and 26.4 px (rem arithmetic leaking into px); the scale lint allows them because they are not in the spacing properties it reads | close the escape |
| 4 | Consistency (one recipe per need) | one value per role | 46 distinct font sizes (`0.8rem` 48 uses, `0.85rem` 34, `0.75rem` 27, `0.92rem` 24, all off the token ramp); 35 radius expressions; 59 `50%` circles (decision 3 allows avatars and the companion only); 75 distinct shadows against 3 elevation tokens; 96 distinct transitions; two z-index systems (1 to 60, and 1010 to 1040) | the ramp exists and is bypassed; each bypass is one decision below |
| 5 | Feedback and state | every control declares rest, hover, focus-visible, active and disabled together | 418 selectors with a hover rule, 282 of them with no focus rule (`.icon-btn`, `.graph-zoom-btn`, `.doc-dock-menu-btn`, `.wb-library-item` among them). Observed: a 40-press Tab walk over 14 surfaces, the chrome, the status bar and 7 Settings sections found 312 stops whose look did not change, 110 distinct controls (every status bar item, `.ghost.small` buttons, select openers among them) | a keyboard user sees two thirds of the app without its hover feedback; 110 controls give no sign of focus |
| 6 | Signifiers | an icon-only button has a label; one tooltip shape; a tool names its cursor | The 13 markup buttons with no text, `aria-label` or `title` are the status bar's 12 and the Logs copy row; JS paints each before it can be seen. Observed: 0 visible controls without a name across 20 surfaces, 6 menus each and 19 dialogs, at both widths; the 7 empty ones in the DOM are hidden until used and named when shown (chat model badge, map task, note and link markers). 93 icon-only buttons in the Notes list (59 at 390) are named by `title` alone. Real gaps: 20 task checkboxes in note cards with no label (axe critical `label`), the Dashboard heatmap scroller not keyboard-focusable, one 23.6 px tag span at 390. Tooltip shapes mixed (the owner) | the 13 are retracted as a defect and pinned by a test; the gap is the task checkboxes; the shape is decision 3 |
| 7 | Recognition over recall (learnability) | every action is in its surface's dock or menu, in the command palette with its shortcut, and in the Guide; no gesture without a visible alternative | 36 rebindable shortcuts in the table; 549 key checks outside it; the palette lists what the table knows | the shortcuts a person can learn are the table's; the rest are undiscoverable |
| 8 | Error prevention and recovery | undo over confirm (WORLD_CLASS 1.8); confirm only the irreversible; validation inline, at the field | six undo implementations; 98 confirm call sites (95 `confirmDialog`, 1 `window.confirm`, 1 unsaved-work prompt, 1 tool-call confirm) against 46 undo call sites; 18 markup overlays plus the built confirm, all centred cards at both widths | one undo contract (rule 1.8); the confirms are twice the undos |
| 9 | Progressive disclosure | the first view shows what most people need; the rest behind details, Customise or a menu | 278 inputs and 110 selects in the markup. At rest at 1440: Notes 1 text field and 1 select (and 20 task checkboxes), capture 3 and 1, writing room 4 and 4, Reminders 4 and 2; a Settings section 1 to 6 inputs and 0 to 3 selects, but 28 to 167 buttons and 9 of 20 sections with no filled button | the fields are few; the buttons are the load; Settings is the test case (decision 52) |
| 10 | Fitts and Hick | targets at least `--target-min`; the primary action at the pointer's resting place; menus under nine items or grouped | `--target-min` 86 uses, `44px` 5 literals; `test_a_long_kebab_menu_is_grouped` holds | the literals fold into the token |
| 11 | Colour as meaning | accent for the primary action and state; semantic colours for semantics only; chrome has no decorative colour | 265 hex and 323 rgb literals: 190 and 198 in the themes file (its job), 74 and 110 in tokens (its job), 52 and 26 in `08-consistency.css`, 28 and 65 in `02-chat-graph.css`, 26 and 7 in `06-timeline-dialogs.css` (not their job) | colour that is not a token cannot follow a theme or a palette; 200 literals outside the two files that own colour |
| 12 | Type | one ramp of seven tokens; body at 14 to 15 px; line height 1.45 to 1.5; nothing under `--text-xs` | the ramp is used 681 times; the four off-ramp rems 133 times | map the four to tokens and close the rem escape in `test_style_scale` |
| 13 | Motion | three tokens; motion explains a change of place or state and nothing else; reduced motion answered | `--motion-slow` 65, `--motion-base` 41, `--motion-fast` 28; literals `0s` 11, `80ms`, `250ms`; 35 reduced-motion blocks (linted) | slow is the commonest duration, which is backwards for an app that should feel fast |
| 14 | Specificity and the stylesheet's own structure | a rule lives with its component; no `!important` | 171 `!important` (45 in `02-chat-graph.css`, 40 in `08-consistency.css`, 40 in `07-whiteboard-misc.css`); `08-consistency.css` is 11,631 lines of corrections appended after the component files; `10-responsive.css` is 3,002 lines with 109 phone blocks away from their components; 236 selectors matched by no markup (census 24) | the consistency layer is where inconsistency is patched, not where it is prevented |
| 15 | Density | Phase 12 | Phase 12 | Brief 41 |
| 16 | Accessibility | WCAG 2.2 AA | Phase 12 decision 4. Observed: contrast 0 below 4.5 on 46 surfaces at 1440 and 390 in both themes; axe (wcag2a to wcag22aa) 2 rules at 1440 and 3 at 390 in both themes (task checkboxes without a label, 20 nodes; the heatmap scroller; at 390 one 23.6 px target) | Brief 41; principle 5 is the largest a11y gap this review found (110 controls) |

### 13.2 Surface by surface

| Surface | Hierarchy | Grouping and arrangement | Consistency | Learnability | The gap in one line | Reference |
| --- | --- | --- | --- | --- | --- | --- |
| Shell: topbar, tabs, status | the brand, seven tabs, search, the model pill and the status compete at one weight; the header holds 13 buttons at 1440 (6 at 390) | the status bar carries 12 items in 37 px at 1440 and none at 390 (the phone shell takes them) | the header is 64 px at 1440 and 58 at 390, measured against a 28 to 32 px grammar | tabs are learnable; the status pill's meanings are not | one weight for everything; the status bar needs three states, not nine items | a browser |
| Sidebar (categories, spaces) | categories, spaces, tags and the rail at equal weight | the rail duplicates the sidebar's job on the phone | the floating sidebar's gutter is 8 px by decision 1 | drag targets with no visible alternative on desktop | a hierarchy of two (spaces over categories) and one rail recipe | a notes app |
| Notes list and note card | title, facts line, body, chips at one weight; the facts line is a lint now | `entryItem` 915 lines builds a card with up to nine affordances: 316 buttons for 38 cards (about 8 each), 93 icon-only ones named by `title` alone | metadata rule (Phase 12 decision 7) | the inline query grammar is invisible | one muted metadata line; the query help in the box | a notes app |
| Note editor and capture | the editor's bar, the selection bar, the inline AI and the slash menu are four surfaces for one task | the capture form's adders (documents, tags, templates) sit above the text | selection bar linted (`one sticky recipe`) | slash is discoverable (the hint), the selection bar is not | fold the four into two (bar and slash); the capture box shows the text first | a notes app |
| Ask answer | the answer, its citations, sources, evidence, figures and the trail are six blocks | `renderAnswerSupport`, `renderEvidenceView`, `renderAskAnswerFoot`: three feet | citations `[**Title**]` since triage | a reader cannot tell which block to read first | answer first, sources as one foot, the rest behind one toggle | a browser (reader view) |
| Chat | bubbles, meta lines, tool chips, the rail, attachments, the mode segment | `sendChatMessage` 1,079 lines renders and sends | metadata rule | the modes (Ask, Chat, Agent) are a segment with no explanation at rest | one bubble recipe with the meta line, one explanation line per mode | HIG and Material 3 (messages) |
| Documents and code | DOCUMENTS 17 and 21 | the live view bar and the block bar | `docCmTheme` 871 lines of theme | the slash menus are one system (DOCUMENTS 18) | Brief 42 | a code editor |
| Whiteboard and mind map | the radial, the tool palette, the format panel, the properties sheet, the dock: five | `initWhiteboard` 3,730 lines | draw.io programme | the radial is a toolbar not a menu (linted) | the format panel as draw.io's one panel (programme phase 2) | a whiteboard |
| Graph | the options folds (three) | GRAPH decisions | `gcDraw` 729 lines | folds are learnable | Brief 38 | a whiteboard |
| Timeline | feed, table, scrubber | one row model | row tokens | keys documented in the plan, not the UI | Phase 5 adds the calendar; the keys go in the help popover | a task app |
| Library | gallery, activity, filters | `filterLibraryImagesGallery` 1,546 lines | chips as `.library-chip` | the filter well recipe | split along the seams (Brief 45) | a notes app |
| Dashboard | greeting, clock, art, timer, streak, digest, widgets, quick links, features | nine blocks, 24 buttons, two filled (Save, Generate this week's dig) and a 4-item dock | widgets sized by `sizeDashWidgets` | the catalogue is a second navigation | "continue and today" (WORLD_CLASS decision 51) | a task app |
| Settings | 179 keys over panes; 20 sections, first view (models) 32 buttons | 28 to 167 buttons a section at 1440, one filled button on 11 of 20 | help on 105 rows | no search | WORLD_CLASS decision 52 | a code editor (settings search) |
| Dialogs and sheets | 18 markup overlays plus the built confirm, the sheet recipe linted | the 18 that render open as centred cards at 1440 and at 390 (337 px wide, 27 px gutters); none is pinned to an edge. By size at 390: 8 should be bottom sheets (extract 218 px, history 97, connections 126, binned 196, run a skill 155, board keys 168, meeting 294, features 157), 2 stay dialogs (confirm, welcome), 4 are page-sized (OCR 765, Settings 798, Shortcuts 798, Sketch 712), 4 are palettes (command, agent, finder, improve); one (document AI) did not render closed | one recipe (the lint) | consistent dismissal | 8 become sheets at 390 (13c) | HIG and Material 3 (sheets) |
| Menus | kebab menus linted and grouped | hand-built menus ratcheted | one recipe | consistent | hold | HIG and Material 3 |
| Toasts and notifications | toast, undo bar, server-down banner, AI-offline notice, notifications panel: five channels | `status.js` 81 functions | one toast host | a person cannot predict which channel speaks | three channels: toast (transient), the undo bar (actionable), the panel (history) | a task app (undo bar) |
| Phone | the bottom tab bar, the FAB, the more sheet, folded docks | `phone-shell.js` 46 functions; `10-responsive.css` 109 blocks | the shell bands | the folded docks hide actions behind a kebab | phone rules live with their component (decision 19) | HIG and Material 3 |

### 13.3 Decisions, 2026-10-10 (do not re-decide; numbered after Phase 12's 8)

9. **A token budget.** 412 custom properties to under 200 by 0.8; a new
   token needs a recipe that uses it twice; `test_style_scale` ratchets the
   count downwards.
10. **Colour literals live in two files** (`00-tokens-shell.css` and
    `05-sidebars-themes.css`); every other hex or rgb is a token
    reference. The 200 outside them move to tokens; the lint fails on a new
    one.
11. **The four off-ramp sizes map to the ramp** (`0.75rem` to `--text-xs`,
    `0.8rem` and `0.85rem` to `--text-sm`, `0.92rem` to `--text-md`); the
    lint closes the rem escape.
12. **One layer scale as tokens:** `--layer-raised` 2, `--layer-sticky` 10,
    `--layer-dock` 20, `--layer-popover` 40, `--layer-sheet` 50,
    `--layer-modal` 60, `--layer-toast` 70, `--layer-lock` 80. The 1010 to
    1040 set folds in; a literal z-index above 2 fails the lint.
13. **Shadows are the three elevation tokens plus the focus ring;** 75 to 4.
14. **Motion is the tokens;** `--motion-base` is the default, `--motion-slow`
    only for a surface entering or leaving; a literal duration fails the
    lint.
15. **Hover and focus-visible are declared together.** A `:hover` rule on an
    interactive selector has a `:focus-visible` twin with the same visible
    change; `tests/test_hover_focus_pairs.py` ratchets the 282 down.
16. **`!important` budget 171 to 0 by 0.8,** by specificity, with a ratchet.
17. **Circles are avatars, the companion and the colour swatches;** 59 to
    that count, the rest `--radius-pill` or the button radius.
**Measured, 2026-11-22 (13.0 gate, L533):** the counts in decisions 9 to 17
are the plan's stylesheet counts of 2026-10-10; this is the recount from the
running app (`scratchpad/ui-sweeps/gate13.js`, run at 1440 and 390 over a
38-note notebook: the browser parses all 80 served `/css` files, and computed
styles are read over every visible element of seven tabs and Settings).
Plan count, then measured: 9 tokens 412, 417 (ratchet 417; the decision's
under 200 stays open); 10 colour literals outside the two colour files 200,
153 declaration values (the test's text count is 189); 11 the four off-ramp
rem sizes 133 uses, 0 (live sizes 12, 12.8, 13.6, 14.72, 16 and 24 px, each a
token's value); 12 literal z-index above 2 115 ratcheted, 115 (live values 1,
2, 3, 5, 6, 19, 20, 40, 100 and 1010 at 1440, 35, 44 and 45 more at 390: the
1010 set is not folded in); 13 shadows 75 distinct, 89 declared values, 6
hand-written outer drops, 10 distinct computed (9 at 390); 14 literal
transition durations 0 (animation timings 184, of them 113 `0s` switches);
15 hover rules with no focus twin 282, 2 of 523 (both false reads: the twin
sits in the next `:is()` group, `08-consistency.css` 4939 and 8105); 16
`!important` 171, 86 (ratchet 87); 17 `50%` circles 59, 33 rules, 29 on the
allowed faces and drawn shapes and 4 (6 selectors) in `CIRCLES_LEFT`. No new
offence: every count is at or under its ratchet. What stays open is 13a's
list (tokens, z-index scale, colour literals, `!important`, shadows, circles).

18. **`08-consistency.css` dissolves into the component files** by 0.8: each
    rule moves beside the component it corrects, or becomes the recipe; a
    ratchet caps its line count downwards and no new rule may be added to it.
19. **Phone rules live with their component;** `10-responsive.css` keeps
    only the shell bands; the same ratchet.
20. **One primary action per surface, counted.** Brief 56 measures visible
    `.primary` buttons per page at rest; the number must be one.
21. **Three notification channels:** toast (transient, six seconds), the
    undo bar (actionable, rule 1.8), the panel (history); the server-down
    banner and the AI-offline notice are toasts with the keep action.
22. **The Ask answer is answer, then one foot** (sources), everything else
    behind one "Evidence" toggle.
23. **The bar is a professionally designed product, and the references are named** (the owner, 2026-10-10, INBOX 755: "make the design on par and better than a modern professionaly designed web and app interface. research for inspiration and guidance if needed"). 13.R, before 13c: a reference read of six products the owner's users already know (a notes app, a task app, a browser, a code editor, a whiteboard, and the platform guidelines, Apple HIG and Material 3), one paragraph each in the retired analysis doc naming the pattern taken and the measurement it sets (rest density, primary count, dialog shape, motion length, type ramp), never a screenshot copied. Every 13.2 row then cites the reference its target comes from. The vendored design skill is consulted and overruled where the references disagree (HANDOVER "Skills").
24. **The lockup is "Tessellate" alone, centred over its tagline (the owner, 2026-10-27).** Verbatim: "im wondering if we should remove the "notes" from Tessellate notes" on the splash as it makes it look not symmetrical and off, sme in the readme file." The word "notes" beside or after the name is gone from the Windows splash (`scripts/splash.ps1`), the README header, the About group, the page and window titles and the website title; the desktop loading window and the boot splash stack the mark over the name, so the name's centre sits on the mark's and the tagline's. Measured (a Playwright sweep of getBoundingClientRect centres, light and dark): boot splash mark 671.8, name 743.2 before, 720 and 720 after; loading window 600 and 600 with the tagline at 600; About 840.8 and 840.8, lock 720 and 720. A lockup that adds a word again is the owner's choice.
25. **Search by meaning downloads only after a yes (the owner, 2026-10-27).** Nothing is fetched, neither the package nor the model, until the one-time question is answered yes. The first save that needs it sets `awaiting_consent`, `/models/status` carries `semantic_offer`, and a notice in the toast recipe says "about 2 GB from huggingface.co and pypi.org" with Download and No thanks (closing is a no); the answer is `semantic_auto_install` (default off) with `semantic_choice_made`, both written by one PUT. Search runs on keywords meanwhile and shows no error. Settings, Search and index, Download search by meaning turns it on later and starts the download at once. `TESSELLATE_NO_AUTO_INSTALL` stays the hard off-switch; `tests/test_outbound_inventory.py` passes without it.

### 13.4 Phases with gates

| Phase | Builds | Gate | Brief |
| --- | --- | --- | --- |
| 13.0 Measure | visible controls and primaries per page at rest at 1440 and 390, the dialogs classified, the 13 unlabelled buttons plus the JS-built ones, `axe.js` and `contrast.js` per surface, the confirms counted, `hierarchy.js` written | 13.1 and 13.2 re-written with numbers; a list of every offence per decision | 56 (Sonnet, medium); measured 2026-10-10, numbers in 13.1 and 13.2, sweep `hierarchy.js` |
| 13a The stylesheet's grammar | open (stage A built, HISTORY.md "Moved from the plans, 2026-11-29 (UI_MODERNISATION 13a, stage A"): decision 12's layer scale (stage B1 built, HISTORY.md "Moved from the plans, 2026-11-30 (UI_MODERNISATION 13a, stage B1"; 53 literals ratcheted; stage B2 and the local families are LEDGER rows), 13's shadows (3 left: the lightbox and two drawn glows), 16's `!important` (87 ratcheted left of 128: the full-screen states are done; the rest are motion switches, print, the companion and overrides of script-set inline styles), the one `CIRCLES_LEFT` (board tool buttons, 13c) and 134 colour literals; 9, 10, 11, 14, 15 and 17 are built (HISTORY.md, "Moved from the plans, 2026-10-11 (UI_MODERNISATION 13a, Brief 57, the stylesheet's grammar)"; remaining list `grammar57-1011.md` (git history)) | every ratchet green; `contrast.js` and `errors.js` unchanged; no visual change except the hover and focus twins (measured by `getComputedStyle` on ten controls) | 57 (Opus, high) |
| 13b The stylesheet's structure | built 2026-11-12 (HISTORY.md, "Moved from the plans, 2026-11-12 (UI plan 13b, the stylesheet's structure)"); left: LEDGER L-ui-modernisation-51 (231 cascade-blocked Library-only rules); -30 and -31 are in HISTORY.md | the two ratchets; the sweeps unchanged; file count and line count recorded before and after | 58 (Opus, high) |
| 13.R The references | decision 23: six references read, the pattern and the number each sets, written into the retired analysis doc and cited from 13.2 | every 13.2 row names its reference; no target without a number | 57 (Opus, high), first step |
| 13c The surfaces | L-ui-modernisation-293: the 13.2 rows not owned elsewhere: the shell's weights and the status bar's three states, the sidebar's hierarchy and rail, the capture form's order, the Ask answer's foot (decision 22), the chat bubble recipe, the notification channels (decision 21), the dialogs that become sheets | each row's before and after numbers from Brief 56's sweep; `docks.js`, `contrast.js`, `touch.js`, `axe.js` green on every surface | 59 (Opus, high) |

Phase 12 (Brief 41) runs first; 13a and 13b are mechanical enough to run
beside it; 13c follows 13a.

### Vendored capabilities to use, 2026-10-10 (Brief 75)

The owner: "make sure all the vendored repositories are made full use of. I want maximum utility." Ranked by the utility to the surface; `scratchpad/vendor_use.py` prints the counts ("available N, called M") and `tests/test_vendor_utilisation.py` ratchets them, so a row that lands raises its floor in the same commit. Each is a lead from a lower-bound count: grep the call site before building (CLAUDE.md section 1).

- VC3 (chart axis numbers) built 2026-12-05: see HISTORY.md, "Moved from the plans, 2026-12-05 (wc-lane-d: UI_MODERNISATION)".
- VC9 (one icon picker) is built: HISTORY.md, "Moved from the plans, 2026-12-05 (wc-lane-d: UI_MODERNISATION)".
- VC14 (fill weight for the selected tab) built 2026-12-05: see HISTORY.md, "Moved from the plans, 2026-12-05 (wc-lane-d: UI_MODERNISATION)".

## Deepened 2026-10-10: statistics (Brief 72b, decision 71)

Measured with `scratchpad/ui-sweeps/deepen72b.js` (fresh data dir, no model,
96 notes, 12 reminders; 1440 and 390). The owner asked for "user and usage
and notebook statistics". Today there is no statistics surface; the numbers
are spread over four places. The dashboard: painted in 141 ms at 1440 and
573 ms at 390; ten sections (Reminders, Recently added, Favourites, Quick
capture, Recent documents, Boards and maps, Weekly digest, On this day,
Activity heatmap); 31 to 34 numbers on screen; `/insights/stats` answers in
13 to 79 ms with 5 keys (`total_entries`, `categories`, `per_day`, `days`,
`to_review`); 0 overlaps, 0 past the edge. Usage: Settings, General, "what
you use" (`#usage-box`, 3 clicks): "Most used: Dashboard tab 18, Chat tab 3,
..." and "Not used in 90 days (82)". The notebook in chat
(`notebook_stats.answer`, ten kinds): the count in 829 ms, the top tags in
1,416 ms. The graph's `#graph-stats` chip and the mind map's statistics item.
The palette's "statistics" finds nothing. All of it is deterministic. **The
bar:** Day One and Apple Journal (streaks, words, places), Screen Time's
weekly report (usage, against last week), GitHub's contribution graph,
Obsidian's vault statistics.

| # | Kind | Row | Measure | Rules |
| --- | --- | --- | --- | --- |
| 1 | expansion | Statistics page: built | Built by Brief 89; moved to HISTORY.md ("Moved from the plans, 2026-10-10 (UI_MODERNISATION statistics and utilities, Brief 89)") | |
| 2 | expansion | Weekly review card: built | Built by Brief 89; moved to HISTORY.md ("Moved from the plans, 2026-10-10 (UI_MODERNISATION statistics and utilities, Brief 89)") | |
| 3 | redesign | Its charts: built | Built or verified 2026-12-05 (wc-lane-d); moved to HISTORY.md ("Moved from the plans, 2026-12-05 (wc-lane-d: UI_MODERNISATION)") | |
| 4 | fix | The weekly offer of an unused feature: built | Built or verified 2026-12-05 (wc-lane-d); moved to HISTORY.md ("Moved from the plans, 2026-12-05 (wc-lane-d: UI_MODERNISATION)") | |
| 5 | optimisation | Chat's statistics answers: built | Built by Brief 89; moved to HISTORY.md ("Moved from the plans, 2026-10-10 (UI_MODERNISATION statistics and utilities, Brief 89)") | |
| 6 | expansion | Statistics inside a window or topic: built | Built or verified 2026-12-05 (wc-lane-d); moved to HISTORY.md ("Moved from the plans, 2026-12-05 (wc-lane-d: UI_MODERNISATION)") | |

**Briefs.** 37 (row 4), 65 (row 6), 75 (row 3), 89 (rows 1, 2, 5).

## Deepened 2026-10-10: utilities (Brief 72b, decision 71)

Same sweep. "More utilities": today the small tools are the dashboard's
focus session (a timer that notifies, `dashboard.js` near line 3906), the
reminders' parser, the documents editor's word goal, counts and reading
time, and the chat's statistics. `ai/arithmetic.py` exists, but chat
answered "what is 15% of 240" with a note and "convert 5 km to miles" with
"Nothing in the notes" (CHAT_PLAN foundation 7). The palette has 80
commands; "calculator", "timer", "convert", "word count", "stop the model",
"activity" and "health" each find 0 commands (only "Search everything for
..."). Settings' "Tools it can use" is the agent's tool switches, not a tools
pane for the person. No model needed for any of it. **The bar:** Raycast
(calculator, units, currency from a dated table, date maths, timers,
snippets and clipboard history, all in the bar), Alfred, Spotlight's inline
sums and conversions, PowerToys Run.

| # | Kind | Row | Measure | Rules |
| --- | --- | --- | --- | --- |
| 1 | expansion | Utilities inline in the palette and the chat: built | Built 2026-12-05 (wc-lane-d); moved to HISTORY.md ("Utilities row 1, the palette answers") | |
| 2 | expansion | Timer and stopwatch: built | Built by Brief 89; moved to HISTORY.md ("Moved from the plans, 2026-10-10 (UI_MODERNISATION statistics and utilities, Brief 89)") | |
| 3 | expansion | Selection counts: built | Built by Brief 89; moved to HISTORY.md ("Moved from the plans, 2026-10-10 (UI_MODERNISATION statistics and utilities, Brief 89)") | |
| 4 | expansion | Templates from the palette: built | Built by Brief 89; moved to HISTORY.md ("Moved from the plans, 2026-10-10 (UI_MODERNISATION statistics and utilities, Brief 89)") | |
| 5 | fix | A Guide topic per utility: built | Built by Brief 89; moved to HISTORY.md ("Moved from the plans, 2026-10-10 (UI_MODERNISATION statistics and utilities, Brief 89)") | |

**Briefs.** 65 and 66 (row 1), 89 (rows 2 to 5).

## Deepened 2026-10-10: the command palette and Find anything (Brief 72b, decision 71)

Same sweep. The palette: Ctrl+K opens it at both widths; open 42 to 506 ms
at 1440, 222 ms at 390; 80 commands and 89 rows at rest; 0 overlaps and 0
past the edge at both widths. Of 18 queries, commands are found for
reminder, timeline, undo, agent, backup (2 rows), guide (the tour, not the
Guide) and calendar ("Open today's note"); none for "ocr", "read text from
image", "stop the model", "statistics", "calculator", "timer", "convert",
"word count", "find anything", "activity" and "health". Find anything
(`openFinder`, `spaces-find.js`): open 44 to 151 ms; "harbor" 18 results (16
notes, 2 reminders) in 840 ms; "Sam" 30 in 819 ms ("showing results for
sam"); "last week" 30 in 544 ms (words or a window, not verified); "boiler
pressur" 18 in 851 ms; "settings backup" 2 in 777 ms; "ocr" 0, with no
suggestion; 9 kind filters; 2 targets under 24 px. **The bar:** Raycast and
Alfred (one bar for commands, objects and answers, learned ranking, aliases,
results within a frame of each keystroke), Spotlight's top hit, Linear's
context-aware actions, VS Code's prefixes.

| # | Kind | Row | Measure | Rules |
| --- | --- | --- | --- | --- |
| 1 | fix | **Built 2026-10-10 (Brief 90; HISTORY "UI_MODERNISATION the palette, Brief 90")**: typed text reaches every catalogue feature, act and setting (`paletteFeatureRows`, `paletteActRows`, `paletteSettingRows`) | 7 of 18 words empty to 0 at 1440 and 390 (the other 4 of the 11 were found by rows added since the sweep); 0 catalogue features missing (`tests/test_palette_coverage.py`) | 2, 6 |
| 2 | optimisation | **Built 2026-12-05 (wc-lane-d; HISTORY "Find anything rows 2, 4 and 6")**: Find anything under 150 ms from the last key | the sweep's per-query ms (`tests/test_finder_latency_row2.py`) | 25g budget |
| 3 | fix | **Built 2026-10-10 (Brief 90; HISTORY "UI_MODERNISATION the palette, Brief 90")**: the palette's Nearest row and the handoff's why; Find anything's empty state with one way on (kind, dictionary spelling, nearest feature) | "ocr" finds the OCR workspace in both; calculater, remidner, ocrr, statstics 0 to 1 nearest | 4, 6 |
| 4 | fix | **Built 2026-12-05 (wc-lane-d; HISTORY "Find anything rows 2, 4 and 6")**: date windows through the one reading | every result dated inside the window (`tests/test_find_windows_row4.py`) | 10, 12 |
| 5 | expansion | **Built 2026-10-10 (Brief 90; HISTORY "UI_MODERNISATION the palette, Brief 90")**: `palettePick` (prefs `palette-picks`), `PALETTE_ALIASES`, the reason in each row's title | the row run before is first for 0 of 10 repeated queries to 10 of 10 | 2 |
| 6 | expansion | **Built 2026-12-05 (wc-lane-d; HISTORY "Find anything rows 2, 4 and 6")**: the utility answer and the quick-add act lead the palette | Brief 66's gate | 12, 2 |
| 7 | fix | **Built 2026-10-10 (Brief 90; HISTORY "UI_MODERNISATION the palette, Brief 90")**: the field is the band's hit area | 2 to 0 under 24 px at 1440 and 390; touch.js Find anything 0 under 44 px at 390 | 9 |

**Briefs.** 47 (rows 2, 4), 66 (row 6), 90 (rows 1, 3, 5, 7).

INBOX 776 to 783 (the owner's morning UI reports) are built (uipolish): HISTORY.md, "Moved from the plans, 2026-10-11 (UI_MODERNISATION, the morning reports)".

## Placed from INBOX, 2026-10-10 (the owner's afternoon reports)

Built or met: moved to HISTORY.md ("788 to 795 closed, 2026-12-05").

## Placed from INBOX, 2026-10-11 (the owner's sweep request; buttons, OCR and the constellation)

Built or met: moved to HISTORY.md ("800 and 803 closed, 2026-12-05").

## Placed from INBOX, 2026-10-11 (bars, notifications and tours; grammar57)

All met, moved to HISTORY.md ("Bars, notifications, tours and voiceup closed, 2026-12-05").

## Placed from INBOX, 2026-10-11 (voice notes, live captions, the focus timer; voiceup)

Built (V1 to V8), moved to HISTORY.md ("Bars, notifications, tours and voiceup closed, 2026-12-05").

## Placed from INBOX, 2026-10-11 (Tidy, undoing a pattern, menu gaps)

Built: moved to HISTORY.md ("830 closed, 2026-12-05").

## Placed from INBOX, 2026-10-19 (mobile1314)

1314: built; the real-phone check is L-ui-modernisation-280; moved to HISTORY.md ("1314 and 1351 closed, 2026-12-05").

## Placed from INBOX, 2026-10-27 (speed and smoothness, 1415)

Built or already met: moved to HISTORY.md ("Lag 1415 closed, 2026-12-05"); the Windows-only lines are L-ui-modernisation-273.

## Placed from INBOX, 2026-10-29 (1435 Appearance panel, 1436 sketch and noise art)

**1435** (Appearance quick panel): built e22c9f8, moved to HISTORY.md ("Moved from the plans, 2026-10-29 (appearance 1435)"); leftovers in `appearance-1435.md` (git history).

**1436** (Wander and Drift, paused art as a picture, the cheaper-equivalent pass): built, moved to HISTORY.md ("Moved from the plans, 2026-10-29 (backgrounds 1436)"); left over in `bgart-1436.md` (git history).

## Placed from INBOX, 2026-10-31

1351: the standing bar, not an item; moved to HISTORY.md ("1314 and 1351 closed, 2026-12-05").

## Placed from INBOX, 2026-11-04 (1657, what the two lag rounds left)

- **1657:** closed 2026-12-05 (wc-lane-d); moved to HISTORY.md ("1657 closed, 2026-12-05").

## Placed from INBOX, 2026-11-09 (what 1698 left)

1643 and 1698-lag: not reproduced here; placed as L-ui-modernisation-32, text moved to HISTORY.md ("What 1698 left, placed as rows, 2026-12-05").

## Placed from INBOX, 2026-11-08

1695: all built, moved to HISTORY.md ("1695 closed, 2026-12-05").

## Placed from INBOX, 2026-11-09 (the tray at its cap)

1671: Windows only; placed as L-ui-modernisation-33, text moved to HISTORY.md ("What 1698 left, placed as rows, 2026-12-05"). 1645: Desk companion items: 67 sub-items built and the rest placed as L-ui-modernisation-279 (Windows check) and 276 (composer examples); text moved to HISTORY.md ("Desk companion items, placed as rows, 2026-12-05").

## Placed from W34, 2026-11-11 (gap5: open perf and tooling rows, sized)

- **Settings body as per-pane templates:** closed 2026-12-05 (wc-lane-d), the steps already built and the shell measured under budget; moved to HISTORY.md ("W34 gap5, Back off the manual or Statistics").
- **Style cost of the 3.5 MB sheet:** closed 2026-12-05 (wc-lane-d), its check already met; moved to HISTORY.md ("W34 gap5, Back off the manual or Statistics").
- **Backdrop click walks the router back and re-opens the Dashboard:** built 2026-12-05 (wc-lane-d); moved to HISTORY.md ("W34 gap5, Back off the manual or Statistics").
- **Meeting recorder wired at load:** closed 2026-12-05 (wc-lane-d), already met; moved to HISTORY.md ("W34 gap5, Back off the manual or Statistics").
- **Graph options panel read at boot:** closed 2026-12-05 (wc-lane-d), already met; moved to HISTORY.md ("W34 gap5, Back off the manual or Statistics").
- **Boot CSS cap room and p5:** built 2026-12-05 (wc-lane-d); moved to HISTORY.md ("W34 gap5, Back off the manual or Statistics").
- **Lazy-bundle call lint is blind to bare function names and destructured bindings:** closed 2026-12-05 (wc-lane-d), already built; moved to HISTORY.md ("W34 gap5, Back off the manual or Statistics").
- **The board step in the perf probe:** built 2026-12-05 (wc-lane-d); moved to HISTORY.md ("W34 gap5, Back off the manual or Statistics").

## Placed from INBOX, 2026-11-11 (the tray at its cap: companion motion items and the chat Sources rows)

1606 and 1712: not reproduced, owner calls L-ui-modernisation-274 and 275; text moved to HISTORY.md ("What 1698 left, placed as rows, 2026-12-05"). 1670, 1683, 1696, 1719 and 1721: Desk companion items: 67 sub-items built and the rest placed as L-ui-modernisation-279 (Windows check) and 276 (composer examples); text moved to HISTORY.md ("Desk companion items, placed as rows, 2026-12-05").

### Decisions made: Q34, the desktop pet outside the window (owner go, LEDGER.md:24, 2026-11-11)

- **The pet is the desktop companion already built** (BACKLOG 16, INBOX 1464 onwards; `core/desk_companion.py`, `core/overlay`, `frontend/desktop-companion.html`): a small frameless on-top window served by the app on 127.0.0.1 and drawn by the app's own avatar files, with the see-through native figure on Windows and X11. No second app and no `/pet` page: a second page would layer over this one. It already does what Q34 names: click for Quick note (new note), Quick search (quick open; Enter opens the first match in the app), New reminder, Open today and Open Tessellate; a due reminder arrives as a card to click; drag; Hide for 10 minutes (kept, decided in 1670) and Turn off. No act without the person: every note or reminder is one they write and save, and the companion never files, edits or deletes on its own (the consent order of 2026-11-10). Launch: Settings, Appearance, "Show the companion on the desktop" (off by default) or the tray menu; a browser tab says in one line that it needs the desktop app. Reach: Windows first (built, checked on the owner's machine); Linux X11 built and checked on FakeX11 only; Wayland stays in the app; macOS gets the card window, unverified (no Mac). Privacy: local only, the page calls only the app's own routes with the app's token, no outbound host. Measured 2026-11-11 (fake pywebview host, set_size resizes the page): the overlay panel fits at device scale 1 and 2 (menu 248x252, note 320x340, search 340x219, context 248x195, inner scroll 0); the card window's menu scrolled 95 px and its context 24 px in the fixed 248x312 and 248x268, now measured to fit (tests/test_desk_card_fit_q34.py). Only a real desktop can check on-top, transparency, taskbar and DPI placement.

### Decided, 2026-12-05: the About card is a lead and a facts grid (L-ui-modernisation-36, do not remake)

- One lead paragraph (what the app is, "Tessellate for short, formerly MemoryMap AI." folded in), then a `.about-facts` grid of tiles, one fact each: Version, Address, Build, Running since, Data folder (writable or read-only), Companion motion, Licence (with the GitHub link, full row). Two columns from 600px, one on a phone; measured 350px tiles at 1440 and 264px at 390.
- One action, "Copy details": the same facts, one per line, for a bug report, with a `voiceLine` toast. Values are read on every open by `refreshAboutPane`; `aboutFacts` feeds both the tiles and the copy.

### Decided, 2026-12-22: arranging the Dashboard is one mode (do not remake)

- Before: three modes for one job. Customise had up to seven rows in two groups (View, Widgets, Edit layout, Show first steps, and the three Quick access rows that Quick access's own ⋯ already had); Edit layout, the Widgets dialog and Edit quick access each had a Done. Edit layout also drew every hidden widget as a pale empty card (35 of 39), which is the Widgets dialog's list again. Taking one widget away was four presses.
- After: Customise is View, Widgets, Edit layout and, when hidden, Show first steps. Quick access's tiles are arranged from its own ⋯ only.
- Edit layout is the one mode: tiles and widgets together, one bar above both that stays in view, one Done, and Escape. Only what is on the page is drawn; the bar's Widgets adds the rest.
- A right-click or a hold on a widget has its moves, Wide, Remove (with Undo) and Edit layout, so taking one away is two presses. Moves are by column: up, down, left, right, each offered only where it goes somewhere.
- The Widgets dialog says its count once, puts every widget on a named shelf, and holds the one Reset layout.
- The dashboard's ⋯ is two groups: carry on (Continue, Drafts, recent skills) and look (All skills, Tools & features, Commands).

### Decided, 2026-12-22: Notes shows a table when closed and its offers when open (do not remake)

- Before: a closed row carried three to six marks (star, category, tags, suggested tags, "Linked by", dates it mentions, "+ Tag") in no fixed order, so at 1440 the category began anywhere from x 840 to 932. With Connections open, sort and the view switch (pressed often) were two presses away in the ⋯ while Select and Tidy stayed out. Capture opened with a 47px voice notice. On a phone the floating New note sat over dates while "Add a note" was in sight.
- After, the row: title and words, then the category at one x (717 at 1440, 6.5rem wide, in a facts column of 48%), its state, tags, and the date on the right edge; 45px, from 47.8. Suggestions, mentions, counts and "+ Tag" are the open row's and the card's.
- The category leads and states (draft, meeting, favourite, private) follow it, on cards too. "+ Tag" is last and shows on the card you point at. A link named by a pill is not counted again.
- The bar gives up Select and Tidy before sort and view (`data-fold-actions-first`) and is one row down to 600, where it was two.
- One way to add in sight: the floating New note waits until "Add a note" has scrolled away.
- Capture: Enter in the title goes on to the note; the voice package is offered when Dictate is pressed, there.
- The sidebar has one hairline, between the ways of looking (All to Groups) and the notebook's own categories.
- The note's ⋯ on a phone starts with Edit (three presses, now two); Properties is under Manage, beside History, since it is about the note and adds nothing to it.

### Decided, 2026-12-23: the Library's lists share one arrangement (do not remake)

- Before: each tab arranged itself. Files had 10 controls in its dock (Read or not, tag, rating, sort, two view buttons, Reload, Upload, search, help), Images 9 with "Kinds: all", All 9 with "Filter", Documents 10 with a property list. Reload stood in sight on four tabs. A filter with no match said "No images yet".
- After, on All, Documents, Images and Files alike: name and help; search, then one **Filter** button (its count when on, Clear inside); sort and rows or cards; ⋯ for what is set once (page size, preview or icon, Reload, import); one filled button. Six to nine in sight.
- Recordings is a list with the chosen recording beside it, as Files, Bookmarks and Contacts are: play, its words, marks and actions are the pane's; the row is a name and its facts.
- Selection's actions stay on the bar that a tick brings; a row's own on hover, focus and in its ⋯; the pane's are its first line.
- Activity is a log: one line each under a day's heading, repeats of one act in a row told once with a count.
- The bin says what it holds and for how long once, under its chip; empty, it says so once, in the bin's own glyph.
- The reader is called by the file it holds; "OCR workspace" stays the name Ctrl+K, its key and Atlas find it by.

### Decided, 2026-12-23: the phone on its side is a phone (do not remake)

- Before: 844x390 got the desktop's layout by its width. The bar held the logo and eight squares, so Timeline and Reminders were off its end; the page began at x 6, under the notch; the status bar was a 6px strip under the home indicator; a sheet had two thirds of 390px; a board had two rows of tools.
- After: one test, `PHONE_SIDE`, sets `data-phone-side` and loads `phone-side-lazy.css`. One 48px bar has all seven tabs, Back, Undo, the AI dot and ⋯ (the logo, theme, Settings, lock and the rest are in ⋯, as upright). The page stands 47px clear of the notch. The status bar shows only while it has something to say.
- Sheets and dialogs take the height between the insets and scroll as one. A board has the upright phone's one row of tools and More; its Library opens from the bar.
- The keyboard, both ways up: a dock is lifted only by the part of the keyboard that covers it; a dialog ends above the keys.
- A document with the keyboard up: before, the formatting strip over the text grew from 59 to 335px and pushed the text behind the keys. After, the page's foot gives way, not the strip; while you type on a phone the strip and the counts step aside for the bar on the keys (144px of text at 390x844). On its side the text has 137px, where it had 35, and 120 with the keyboard, where it had none.
- The emoji panel is a sheet at the foot on a phone, with 44px tiles and tones, and opens on the emoji, not in its search.
- A dashboard reminder is one 44px row, its tick beside its words, at every width.
- The sweep is `scratchpad/ui-sweeps/iphone1011.js` (four sizes, side insets, the keyboard).
