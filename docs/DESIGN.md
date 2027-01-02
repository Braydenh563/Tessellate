# The design system

How Tessellate looks and behaves, as it stands. Read this before building or changing a screen (five minutes); then
find the part you need in [DESIGN_RECIPES.md](DESIGN_RECIPES.md) and use that.

- **Calm and utilitarian.** Flat grounds, small corners, one accent used for one thing. The person's words are the
  loudest thing on the page.
- **One way to build each thing.** If a recipe exists, use it. If two exist, that is a bug: keep one, move the other.
- **A rule has a number and a lint.** What cannot be measured is an opinion.
- Why a rule is what it is: `git log -S'<the rule>' -- docs/DESIGN.md`, or the long form at
  `git show aa33d0ed:docs/DESIGN.md`. This file holds no history, no dates and no quotes.

## Start here

| You are building | Use |
| --- | --- |
| A page | `.tab-page` holding one `.card`; its first child is a `.dock` |
| A bar of controls | `.dock`: identity, find, arrange, actions (in that order) |
| A list | `.entry-list` rows, `--row-h` tall, parted by `--divider` or `--row-gap` |
| A group inside a card | `--surface-2`, no border |
| A main action | `button`, filled, one per view, last in the dock |
| Any other action | `button.ghost`; an icon alone takes `icon-only`, a `title` and an `aria-label` |
| Row actions | on hover and focus, the rest behind the row's `⋯` (never `⋮`); see "At rest" |
| Two or three exclusive choices | `.seg`; four or more, a `<select>` |
| A second level of tabs | `.tabs-line` |
| A menu | `kebabMenu` and `makeMenuItem` |
| A dialog, a sheet | `.modal-overlay` with `.modal-card`; `openSheet()` |
| A question before something that cannot be undone | `confirmDialog(...)`; if it can be undone, do it and offer Undo |
| Something said about what is on screen | `.notice` |
| Something that happened | `toast(...)` |
| Nothing here yet | `.empty-state` |
| Waiting | `showSkeletons`, `loadingLine`, or `setBusy` on the button |

## Page anatomy

1. **The window** draws the gutter (`--page-gutter`, 8px on every side). A page never adds its own.
2. **The tabs of a page**, when it has them, are one `.tabs-line` strip above the card.
3. **One card** holds the page. No card inside a card: a group inside is a tone (`--surface-2`). Its four edges are the
   same on every page and sub-tab, whatever is in it: a short or empty page still reaches the foot of the window. What
   scrolls (the page, or its part under the tabs) keeps its bar's room always, and the bar stands in the right gutter:
   one rule, "One frame" in `00-tokens-shell.css`.
4. **The dock is the card's head**: the full width of the card, one hairline under it, no box of its own
   (`.card > .dock:first-child`). Every page has one, a form (Capture, Ask) too. Its title sits on the same left edge as
   the content below, and the `?` follows the title at `--space-3`, never at the far end. A card changes its padding
   through `--card-pad-y` and `--card-pad-x`, never `padding`, or the head misses the card's edge.
5. **The title names the page** in ink, `h2` at `--text-h3` and 600, a count quiet beside it. Where the tab above
   already names it, the title is how much is there ("145 items"), in the same type; never a third way. With nothing
   there it is the plain name ("Bookmarks"): the empty state says the rest.
6. **The dock sticks and floats**. Stuck, it stands clear of what is above it, opaque, its whole border showing and
   `--shadow-sm` under it. The rows fade out below over `--space-6`; nothing shows above or beside it. Never blur.
7. **The body** starts `--space-4` under the head. Side panels are the same card, their title level with the page's
   (`--sidebar-toggle-top`) and a step under it: `--text-lg`, 600.
8. **The frame is quieter than the page.** The bars, tabs, side panels and status bar are `--muted` at 400 or 500; the
   chosen one takes the soft ground and no edge. Nothing in the frame is larger or bolder than the page's title.
9. **The status bar speaks when something changed.** At rest it is one ink, one height, one icon size, no grounds, in
   three groups `--space-6` apart: state, find, history. What only opens something is a row of its one `⋯` and comes
   out beside it while it has news (the agent working or asking, cards held, a device connected, an error).

A phone keeps this order in two rows at most: the title with its `?` and `⋯`, then the search. All else in the dock goes
behind the `⋯` (a worded action through `data-fold-narrow`, a filter or sort by standing in `.dock-arrange`), the filled
action becomes the floating button (the card ends clear of it, inside its own edge), and the content starts in the top
third of the screen.

A phone on its side is a phone (`PHONE_SIDE`: 600px and wider, 520px and shorter, a finger). Its rules go in
`phone-side-lazy.css`, each under `:root[data-phone-side]`: one 48px bar, no status bar at rest, `--page-gutter` clear
of the notch, and sheets that take the whole height. A dock at the foot clears the keyboard with `--dock-bottom-inset` (never a strip that stands over the text);
a dialog does it by itself. A popover becomes a sheet when `PHONE_STATUS` matches (`tests/test_phone_side_1222.py`).

## At rest

A page nobody is touching shows its content and little else.

- **A row or a card is a name and one line of facts.** Its tick and its `⋯` are all there is to press; the rest comes
  on hover and focus, over the row's end, and moves nothing. Under a finger it is in the `⋯`.
- **A fact that is the same on every row is not drawn** (a "Built-in" on each of 28 skills). Say it once above the list,
  or draw only the rows that differ.
- **A thing is said once on a screen.** A fold never repeats the tab or page it opens on, a heading the navigation item
  beside it, an empty state's button the dock's. That no model is connected is one `.notice` on a page, and only where
  something on it needs one.

## One main action per view

- One filled button per view, per dialog. It is what the view is for: New note, Save, Send.
- Moving around is never filled (Today, Back, Next). A repeated row action is never filled and never in the accent.
- A view with nothing to do has no filled button.
- An empty state's button is ghost when the dock already holds the filled one.
- An empty page keeps its bar: the filled button stays in it, search, sort and filter are dimmed (`nounCount.dock`), and the
  empty state starts at the top of the panel, never centred in it.
- Destructive actions are ghost until the confirm, where the button that destroys is `.danger`.

| Tier | Recipe | For |
| --- | --- | --- |
| Filled | `button` | the one main action |
| Ghost, on its own | `button.ghost`: `--btn-quiet-bg`, a `--ghost-btn-border` edge | an action standing alone on a page or in a dialog |
| Ghost, framed | the same class inside a card or a dock, no edge: ink words, a `--muted` icon, on `--btn-fill` in the body and on nothing in a dock | everything else |
| Plain | `.linklike`, tabs, `.status-item` | an action inside a line of text |

No shadow on a ghost button. Hover and keyboard focus take the same fill (`--ghost-btn-bg`). Pressed is `scale: 0.97`.

## Colour

| Token | Is | Not |
| --- | --- | --- |
| `--ink` | words and titles | |
| `--muted` | facts, hints, icons at rest | `opacity` on ink |
| `--accent` | the filled action, a focus ring, a drawn selection | words |
| `--accent-text` | a word or an icon in the accent | `--accent` |
| `--accent-soft` | the ground of a chosen thing | decoration |
| `--ok`, `--warn`, `--error` (each with `-soft`) | the state's icon, or one word | a filled band |
| `--card`, `--surface-2`, `--surface-3` | the pane, a group in it, a row or field in that | a fourth step |
| `--divider`, `--border` | the line between rows, the edge of a pane | a line where a gap will do |
| `--control-edge` | the edge of something you aim at (3:1) | panes |
| `--row-hover-bg`, `--edge-hover` | the ground, and a card's edge, under the pointer | what is chosen |
| `--btn-fill` | a worded button in a card or a page's body, at rest; 1.15 to 1.24:1 on its ground in every look | a card, a chip |
| `--field-inset`, `--chip-bg` | the ground of a field, of a `.seg` track | |
| `--modal-bg` | anything floating over content | `--card` |

- **The accent means "this one"**: the main action, the chosen item, a link to another place, focus. Nothing else. A
  button that does something is ink, however small, and so is its icon (`--muted`).
- **Chosen looks one way**: `--accent-soft` ground and `--accent-text` words; a control adds `--pick-ring`. Never a
  stripe down one side, never a glow, never bold alone. A second row of tabs is the one exception: a 2px line under.
- **Under the pointer is grey**: a tone, and on a card its own edge one step darker. Never the accent, so nothing that
  is only pointed at looks chosen.
- **A line on the outside only.** A pane has an edge; inside it, tone and space do the grouping.
- **No side stripes, gradients, glows or tinted boxes** to say that something matters. A notice is a quiet grey line
  whose icon carries the tone. A quotation is the one thing with a bar, and it is grey: `--quote-bar`.
- Never `var(--token, #fallback)` for a colour: a missing token then hides, in both modes.
- Hex and `rgb()` live in `00-tokens-shell.css`, `05-sidebars-themes.css` and `palettes-lazy.css` only.
- **A new palette** is a light and a dark block of tokens in `palettes-lazy.css` (not boot CSS), a `PALETTES` card and a
  theme; flat ones wear `[data-flat]` and never add themselves to a `data-palette` list.
- A light grey is a share of the look's own ink, `color-mix(in srgb, var(--ink) 7%, transparent)`: a look that sets
  its ink gets its greys.
- Contrast: words 4.5:1; edges, glyphs and focus rings 3:1.

**Light and dark are one design.** Every colour token has a value in both, and a rule never names a mode. Check each
change in both, and with high contrast on, which gives tone-only groups their edge back.

## Type

One family (`--ui-font`), three weights: **400** words, **500** controls, **600** titles. 700 is for bold inside a
person's own text.

| Token | Size | For |
| --- | --- | --- |
| `--text-sm` | 12px | facts, counts, badges, group labels, hints under a control |
| `--text-base` | 12.8px | secondary words in dense rows |
| `--text-md` | 13.6px | controls, chips, menu items |
| `--text-lg` | 14.7px | the interface's own size: rows, settings, previews, form labels; at 600 a card's or side panel's title |
| `--text-body` | 16px | documents and answers, the main tabs, a dialog's title |
| `--text-h3`, `--text-h2`, `--text-h1` | 18, 21, 24px | a page's title (`--text-h3`); headings inside a document |
| `--text-display` | 35px | one number or word that is the page |

- **The name of a thing is one size in every list**: `--text-lg` at 500, a note, a reminder, a file or a chat alike.
- Neighbours differ by at least two steps, or by weight or colour instead. 13.6 beside 14.7 reads as a mistake.
- Line height: 1 for one line in a control, 1.3 for titles, 1.4 for rows, 1.5 for reading. Reading is 45 to 75
  characters wide.
- **Labels are sentence case.** A group label is `--text-sm`, 600, `--muted`. The Classic look alone draws them in
  capitals, through `--label-case`; no rule writes `text-transform: uppercase` itself.
- Write the token, never the size it equals.

## Spacing and density

`--space-1` to `--space-9`: 4, 6.4, 8, 9.6, 12.8, 16, 20, 24, 32px. Each is multiplied by `--density`, so compact and
spacious reach everything. **Every margin, padding and gap is one of these.**

| Between | Token |
| --- | --- |
| An icon and its word | `--space-2` |
| Controls in one group | `--space-3` |
| Groups in one row; lines of one block | `--space-4` |
| Fields, or a title and its body | `--space-5` |
| Sections of a page; zones of a dock | `--space-6` |
| Whole blocks of a long page | `--space-8` |
| A card's edge and its content | `--card-pad-y`, `--card-pad-x` (`--panel-pad`, 12px) |

**The floor between neighbours is `--space-1`**; only a joined group (a `.seg`, a split button) touches. The space
around a group is larger than the space inside it. `scratchpad/ui-sweeps/gaps.js` measures the first on every surface,
popover, dialog and disclosure (what touches, what hugs its box, whose focus ring a clip cuts); `spacing.js` the second.

**The stack.** The children of a panel stand `--space-4` apart with nothing to write: a Settings page, a card, a
dialog, a sheet, a help popover, an opened disclosure and any `.stack` get it from one rule (01-forms-settings.css). A
column that lays out with flex or grid gets the same step as its `gap`. A new panel joins the rule's list or wears
`.stack`; it does not give its children margins of their own. A group that needs more room sets its own margin; the two
collapse, so the larger wins and nothing doubles. What is joined on purpose is named once, with its reason, in the
sweep's `JOINED` and `ROWS`.

A density rule never names a component. A size (a control's height, a target) is not spacing and does not take density.

## Sizes

| Token | Height | For |
| --- | --- | --- |
| `--control-h-dense` | 28px | docks, toolbars, bars |
| `--control-h-lg` | 32px | forms, dialogs, menus |
| `--control-h-body` | 36px | a control on its own in a page's body |
| `--control-h-touch` | 40px | the drawn height under a finger |
| `--target-min` | 28px, 44px under a finger | the least any target may be |
| `--row-h`, `--row-h-2` | 42, 56px | a list row of one line, of two |

**A field and a select are one drawing, and the place decides which.** In a bar, a page's head or a side panel:
`--field-inset`, no edge, `--control-h-dense`. In a form or a Settings row: `--input-bg`, a `--control-edge`,
`--control-h-lg`. Never both in one row. In a form row that already has a height (Capture, a draft's row) a select
takes the row's.

A strip sets `--control-h` once and everything in it follows: one bar, one height. Words never decide a control's
height. A small drawing (a switch, a chip) reaches `--target-min` with a clear `::before` or `::after`, not by growing.
The floor for fingers is written `@media (max-width: 819.98px), (pointer: coarse)`.

## Corners

`--radius` is the person's setting (8px in the default look, 2 to 18 across the looks) and everything derives from it.
Never a pixel radius.

| Token | For |
| --- | --- |
| `--radius-sm` | chips, badges, checkboxes, thumbnails |
| `--radius-md` | buttons, fields, rows, menu items, filter chips |
| `--radius-lg` | cards, menus, dialogs |
| `--radius-choice`, `--radius-strip` | a `.seg` track, a boxed tab strip |
| `--radius-pill` | dots, switches, counts, round icon buttons; a capsule only if named in `PILL_CONTROLS` |

**A pill is rare.** Something you press is a button and has a button's corner. `border-radius: 50%` is for faces,
colours you pick and drawn shapes. A dashed edge means an empty slot you can fill.

### Controls inside a rounded container

A control in a padded, rounded container takes the container's corner less the padding, and its hover, press and focus
ring follow it: `--radius-in-pill`, `--radius-in-choice`, `--radius-in-md`. A container that clips cuts its controls'
focus rings, so pad it instead.

## Icons

Phosphor (`<i class="ph ph-*">`), one glyph per meaning. In script: `setLabel(el, "ph:name Words")`.

**Icon sizes are one scale**: 0.85em for a caret, `round(1.15em, 2px)` for an icon beside words (every `.ph`; whole
pixels, so it stays sharp), 1.25em for a larger one, 2.6rem for an empty state, or a type token. Lint:
`tests/test_icon_size_tokens.py`.

An icon alone needs a `title` and an `aria-label`. An icon beside a word is decoration and is hidden from readers. Do
not put an icon on every row: use one where it tells two kinds apart.

| Glyph | Means |
| --- | --- |
| `ph-sparkle` | the AI does something for you (slashed: the AI is off) |
| `ph-strategy` | the agent |
| `ph-lightning` | skills |
| `ph-magic-wand` | tidied by rule, no model |
| `ph-brain` | what it knows about you |
| `ph-asterisk` | a section break |
| `⬇`, `⭳` | download and export, the one plain arrow |

## Depth

Resting things are flat. `--shadow-sm` is for a thing under the pointer or held, `--shadow-md` for menus, popovers and
panels, `--shadow-lg` for dialogs and dragged cards. A shadow never changes in a transition.

| Layer | For |
| --- | --- |
| `--layer-raised`, `--layer-stuck` | inside a page: a raised part, a stuck bar |
| `--layer-dock`, `--layer-bar`, `--layer-panel` | page docks, the shell's bars, side panels |
| `--layer-sheet`, `--layer-over-modal` | dialogs and sheets, what opens over them |
| `--layer-menu`, `--layer-lock` | menus, tips and toasts, the lock |

An offset is `calc(var(--layer-*) + 1)` or `+ 2`, never a bare number above 2.

### Glass

Glass belongs to the Classic looks and is off by default. A surface reads the same with glass off.

- **Blur is spent once per place.** A surface blurs only if something moves behind it or it floats. At most six
  blurred layers on a screen, none inside another, never a control, never a dim. Under an open dialog the page
  stops blurring. Over still ground a card is tint and light alone.
- **Three tiers:** `--glass-filter` (panes), `--bar-blur` with `--bar-ground` (bars over a scroller, a floor under
  the dials, `glass-bars-lazy.css`), `--glass-filter-float` (the palette, windows, floating toolbars). No hand-written copy. A menu of rows is
  opaque (`07-whiteboard-misc.css`, the one popover shell) and takes only the kind's shadow.
- **Four kinds, one material** (`glass-material-lazy.css`, `--pane-fill`, `--glass-border`), told apart with the labels
  hidden: Thick (milky, tinted by the accent, light falling from the top), Frosted (widest blur, grain, the
  quietest line), Light (thin, saturated behind, the brightest line), Clear (no frost, words on a faint plate). The dials scale a kind; `data-glass-kind` is the nearest one to them (`glass-material.js`).
- **A pane's edge is one line, its border,** the same all the way round. A lit line and a shaded one drawn inside it read
  as a glow and a doubled border (the owner, 2026-12-27).
- **A pane's light is a gradient, `--glass-face`**, never a blurred inner shadow: that is painted again over the whole
  height of a tall pane on every scroll. A scene with no edge in it (`bgArtStyle.soft`) is not blurred at all.
- **Glass controls** (`glass-controls-lazy.css`): one material with no blur (fill from `--card`, top light,
  hairline, `--shadow-sm`). Rest, lit (pointer or focus, the light follows a mouse), pressed (sinks, light to the
  lower edge), chosen (accent through the glass), disabled and the ring are each told apart.
- A card that holds a sticky bar keeps its own glass on `::before`, since a blur inside a blurred box smears
  nothing. A dock at the top of a card is that card's head, never a box in it.
- **Over a background in the light theme glass is bright:** white with the picture's colour in it, a lit edge all round,
  fields and buttons (`--field-inset`, `--btn-fill`) lighter than the pane, never a grey patch, accent words a step deeper.

## Focus and hover

- Hover and focus are one state, written in one rule: `.row:hover, .row:is(:focus-visible, :has(:focus-visible))`.
- The ring is 2px of `--accent`, always visible, never cut off or behind a bar.
- Hover changes colour only, to a grey (the filled button alone darkens): never the accent, a `filter`, a lift or a
  size. Nothing exists on hover alone; focus and touch reach it.
- Tab follows reading order. Escape closes the top thing and focus goes back to what opened it. A dialog keeps focus.
- WCAG 2.2 AA is the floor: `axe.js`, `contrast.js`, `contrastui.js`, `zoom.js`, `touch.js` in `scratchpad/ui-sweeps/`.

## Motion

Motion says "this is the same thing, somewhere else now". Otherwise nothing moves.

| Token | For |
| --- | --- |
| `--ui-fast` 120ms | hover, press, anything leaving |
| `--ui-base` 180ms | a menu, a popover, a colour, a page arriving |
| `--ui-slow` 240ms | a dialog, a sheet, a side panel, a moving selection |

- `--ease-out` to arrive or change, `--ease-in` to leave. Script reads the same numbers through `uiTiming()`.
- Move only `opacity`, `translate`, `scale` and colour. A width or height moves only with its reason in a comment on
  the line above.
- `--motion-*`, `--ease-in-out` and `--ease-spring` are for the drawn things (Atlas, the graph, a board).
- Never: a loop for decoration, a bounce on a surface, anything on first paint, a content shift after it.
- Settings, Interface animations switches it off. A loop that says something is happening keeps saying it without
  moving (the spinner fades instead).
- **A page arrives as one piece**, whichever page it is and however it was opened (`pageArrives`, the recipe "A page
  arrives"): drawn within 300 ms it replaces the page before it whole; later than that its outline stands in and the
  page replaces that once; past 1.5 s only the late panel is still waiting, in its own place. Nothing comes in one panel
  at a time, and nothing that arrives moves anything else.
- **A toast** stacks (`toastMerge` counts repeats, "+N more" opens the bell), lives 6 seconds, an error 9, and never
  covers the field being typed in.

## States

Every list, panel and dialog has all six before it is finished.

| State | Looks like |
| --- | --- |
| Empty, first time | `.empty-state`: a glyph, a title saying what will be here, one sentence, one button |
| Empty after a filter | the same, naming the filter, and Clear |
| Loading, shape known | `showSkeletons(list, n, tag, work)`, shown after `--motion-slow` so a fast answer never flashes, as many and as tall as last time, none where the list was empty last time. `work`, the load, ends them on every path; without it, clear in a `finally` (`tests/test_skeletons_end_1222.py`) |
| Loading, shape unknown | `loadingLine(label)`; for a button, `setBusy(button, true, "Saving…")` |
| Failed | what happened and what to do, where it happened, with Try again; typed words are kept |
| Done | the result itself. A toast only if the result is out of sight; Undo wherever it can be undone |

## Numbers and dates

- A list says how long ago (`relativeTime`): just now, 5 min ago, 3h ago, yesterday, 4 days ago, 2 weeks ago, then
  12 Nov. The full date is in its `title`.
- A plan says the day: Today, Tomorrow, Fri 25 Dec, with the year only when it is another year. Time follows the
  person's 12 or 24 hour choice (`clockOptions`).
- Always `Intl` with the person's locale, never a date built by hand.
- Counts: `nounCount(1, "note")`, thousands separated, none shown for zero unless the zero is the news.
- Numbers in a column are right-aligned and `font-variant-numeric: tabular-nums`.

## Words

- Sentence case. No exclamation marks, no em-dashes, no "Oops", no "Please".
- A button is a verb and says what happens: "Move to bin", "Save look". Never "OK".
- Say the thing, not the mechanism. An error says what to do next.
- One line of help in place at most; the rest behind the `?` (`data-help-for`).
- **The help card** (what a `?` opens) is read in ten seconds: one plain sentence that says what this is for, then at
  most four rows, each a bold lead of two or three words and up to about twelve words, then "More in the manual", which
  opens the topic at the right heading. Sixty words at most, no scrollbar at 390px. Rows go in the order a new person
  needs them. Leave out what the screen already says. A semicolon or a bracket means it is two rows, or the guide's.
- A key in a card is `<kbd data-keys="action">`, filled from the shortcut registry, never typed.
- A `title` is one short phrase and its shortcut.
- **A Guide topic** is a page: a sentence or two, then short headings over lists, the common job first. Every feature
  is there; a card has only what a new person needs.
- The app narrates; the model is "the AI" or "the model" and says "I" only in its own replies.

### Glossary: one word per thing

| Thing | Say | Not |
| --- | --- | --- |
| Where deleted things wait | **the bin** ("Move to bin") | "recycle bin", "trash" (palette keywords only) |
| A tree of topics, each a note | **mind map** | "concept map" |
| An answer quoted from your notes | **Ask** | "Ask AI" for a surface with no model |
| The same, by its long name | **Ask your notes** | "Ask your notebook" |
| Chat's reading mode | **Ask the Librarian** | a bare Ask as its accessible name |
| Starting a note | **New note** | "Capture a note" (Capture is the place) |
| The assistant that acts, over any tab | **Agent** | "Ask" |
| The app's own help | **Atlas** or **the Guide** | "the agent" |

## Shape of the CSS

- `00-tokens-shell.css` holds every token; `05-sidebars-themes.css` holds the looks. A look sets tokens; it does not
  restyle a component. If a look has to undo a rule, that rule needs a token.
- A component's rules live in one file, phone rules beside them. A size is set in one place.
- Boot sheets are capped, so new work goes in a `*-lazy.css` sheet.
- A new override goes in the component's own rule, or in `:where()`, never in a longer selector. The
  Library's sheet has no `:where(:not(...))` list of other classes; what wins there wins by order.
- `!important` and hand-written shadows only fall. A new token needs two readers.
- A line the same selector sets again later is deleted, not kept (`tests/test_css_dead_declarations.py`).

**The way to one cascade, a step at a time**, each proven by comparing computed styles before and after:

1. Done: one dark palette, capitals through a token, no line that a later one always overrides.
2. Done: the Library's sheet has no `:where(:not(...))` chain (339 went); `scratchpad/ui-sweeps/samecss.js` is the check.
3. Begun: `.chip`, `.dock`, `.select-opener` and an icon button's centring are each one rule in `@layer components`;
   what a bare `button` or `summary` is sits in `@layer base`. A state (hover, focus, disabled) stays outside the layers.
   Left: an icon button's box and `button.small`, then a look moves to `@layer overrides`.

A kind of button says what it is in its own rule, under one class: the layer below gives way to it, so it is added to
no list. A layered rule loses to every plain one, so moving a rule in wakes the lines it used to beat: replay, then
delete each woken line.

## The references (decision 23)

What six kinds of product already taught the people who use this one, and the number each sets.

**A notes app.** The words are the page; actions wait in one menu. Sets: 1 line of facts on a card, 2 buttons at rest.

**A task app.** One main action, undo rather than confirm. Sets: 1 filled button per page, 6s of undo.

**A browser.** Thin bars, a status that speaks only when something is wrong. Sets: 1 header row of 32px controls.

**A code editor.** One palette reaches everything, panels fold. Sets: 1 palette, 100% of tab actions by keyboard.

**A whiteboard.** The canvas goes edge to edge. Sets: 1 tool palette, 1 format panel.

**HIG and Material 3.** Sheets rise from the bottom, dialogs are decisions. Sets: 44px targets under a finger, motion of
120, 180 and 240ms.

Every reset asks what to keep: it lists only what it would change, each to untick, and gives an Undo (`askReset`, reset-ask.js).

## Before you finish

1. Both modes, at 1440, 1024 and 390. Then high contrast, compact, large text and glass on.
2. Keyboard only, then a finger.
3. Empty, loading, failed, one item, a thousand items, a very long title.
4. Count the left edges of the page: two to four. Count the filled buttons: one. Count what is in the accent: that
   button, what is chosen, links. Read the page aloud: nothing is said twice.
5. `pytest tests/test_style_scale.py tests/test_ui_recipes.py tests/test_dock_grammar.py`, and the sweeps the recipe
   names.
6. A new recipe is one row in DESIGN_RECIPES.md and one test, in the same commit. A value off the scale goes in the
   lint's `ALLOWED` list with its reason, or it does not go in.
