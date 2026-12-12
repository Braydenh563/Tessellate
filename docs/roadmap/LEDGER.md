# LEDGER: every open item outside the plans and BACKLOG

The one place for open work (INBOX 1784). Plans hold their own open phases and design; BACKLOG holds the not-now list; everything else open is a row here. An agent or session that finds new open work appends a row to its plan's section (next free L number, plan tag, status, size, source, evidence); a row built is ticked and moved to HISTORY at that step boundary (`tests/test_ledger.py`).

Statuses: open, partly (some of it is built: verify in code first), owner-call (the owner decides), blocked-hardware (needs a real model, GPU, Windows desktop, screen reader or device). Sizes S, M, L.

## Counts

| Plan | Plan file open | LEDGER open | LEDGER partly | Owner calls | Needs hardware | Total for the session |
| --- | --- | --- | --- | --- | --- | --- |
| graph | 0 | 0 | 0 | 0 | 0 | 0 |
| chat | 0 | 4 | 0 | 0 | 0 | 4 |
| whiteboard | 0 | 0 | 0 | 0 | 0 | 0 |
| documents | 0 | 1 | 0 | 0 | 0 | 1 |
| mindmap | 0 | 0 | 0 | 0 | 0 | 0 |
| ui-modernisation | 0 | 3 | 0 | 0 | 0 | 3 |
| timeline | 0 | 1 | 0 | 0 | 0 | 1 |
| world-class | 0 | 0 | 0 | 0 | 0 | 0 |
| general | 0 | 11 | 0 | 0 | 0 | 11 |
| all | 0 | 20 | 0 | 0 | 0 | 20 |

## graph

## chat
- [ ] **L-chat-465** `chat` open, M: Ask composer answer for 'social skill notes' needs cleaning and grammar: 'four notes about social skill' (asked social skills), fragment 'More loosely related to social skill.', an unattributed note sentence ('This guide covers...'), 'You wrote "These help ease tension..."' out of context; Ask next chips use reversed quotes (Open ”The Complete Social Skills Guide“, What does “Ice Breakers:“ say?) and keep a trailing colon. From owner 2026-12-12 ~14:40Z (chat, screenshots).
- [ ] **L-chat-466** `chat` open, S: Ask tab Matching records: preview is one line and too few characters ('connections....' with a doubled stop); show more lines and characters before Show more. From owner 2026-12-12 ~14:40Z (chat, screenshots).
- [ ] **L-chat-467** `chat` open, M: Chat: "What's on today?" (a follow-up of a "whatsupp" greeting) answers what was written today ("Today, you wrote nothing down. The last thing you wrote was 11 November.") with a Notes per week chart, where it asks for today's agenda: reminders due, meetings, timeline events and dated notes for today, or a plain none; the follow-up chip reads "Follow-up of whatsupp#" with a stray #; "The numbers" fold is a heavy filled bar (owner screenshot). From owner 2026-12-12.
- [ ] **L-chat-468** `chat` open, S: Chat, composer: the capability answer ("Atlas here. Without a model I can still answer...") ends Try "what did I do last week?" but shows no follow-up chips, so the suggested question cannot be clicked to send (owner screenshot). From owner 2026-12-12.

## whiteboard

## documents
- [ ] **L-documents-184** `documents` open, S: Leaving the Library tab closes an open document back to the Documents subtab; boards and maps stay open. Keep the document open on return like boards and maps; a double click on the Library tab still goes back to the list. From owner 2026-12-12.

## mindmap

## ui-modernisation
- [ ] **L-ui-modernisation-411** `ui-modernisation` open, M: Settings, Models extras cards (owner: 'some areas of poor ui'): the warning line runs off the card on one line with its icon drawn as a broken bold A over the text; the llama-cpp-python card's note is developer prose (wheels, CUDA/ROCm, owning load/unload) over three lines; Install shows on a card marked Not ready yet; '2 of 3 installed ... Not installable in one click yet. The package below says what is left.' Then a ux-auditor pass over Settings. From owner 2026-12-12 ~14:40Z (chat, screenshots).
- [ ] **L-ui-modernisation-412** `ui-modernisation` open, S: Collapsed notes sidebar: the flyout's pin button takes no hover or click, so the sidebar cannot be pinned open again; the flyout is also see-through over the Ask page behind it (owner screenshot). From owner 2026-12-12.
- [ ] **L-ui-modernisation-413** `ui-modernisation` open, S: New meeting's When field opens the native Windows date-time picker, not the app's own (owner: not custom one): enhanceDateField in sheets-selects.js takes date and time inputs but not datetime-local, used by meetings.js:156, entry-card.js:142 and reminder-edit.js:31. From owner 2026-12-12.

## timeline
- [ ] **L-timeline-20** `timeline` open, M: A State or region setting in Settings (beside language): the calendar's public holidays (GET /timeline/holidays), the agenda and holiday phrases in chat and search (recognise_windows holiday_day) use that subdivision's dates from the holidays library; unset keeps the most-states day (L-timeline-19). Help, Guide topic and manual parity move with it. From owner 2026-12-12 (chat): yes add the state setting to 222.

## world-class

## general
- [ ] **L-general-433** `general` open, M: Windows: 'I cant windows arrow key split screen with tessellate and another application' (Win+Left/Right snap does nothing on the app window). From owner 2026-12-12 ~14:40Z (chat, screenshots).
- [ ] **L-general-434** `general` open, M: Web clipper: 'i cant figure out how to use the web clipper'. Make it learnable in place (what it is, the steps, a working try), and the Try button's click took 387ms (web-clip.js BUTTON#web-clip-try.onclick) with a 310ms dragstart on #web-clip-bookmarklet. From owner 2026-12-12 ~14:40Z (chat, screenshots).
- [ ] **L-general-435** `general` open, M: Owner's Windows log lag: input 1800ms pointerout on div.calc-head in #calc-panel-2-work and 504ms on button.calc-key; startup requests 3.3 to 4.1s (/conversations?q, /whiteboard/boards, /utilities/work); prefs.js ResizeObserverCallback 110ms forced layout on reminders; dashboard frame 754ms at start; tab switch input 320 to 384ms. From owner 2026-12-12 ~14:40Z (chat, screenshots).
- [ ] **L-general-436** `general` open, M: Calculator widget: no backspace key; the = key does nothing; the widget is too short, so with the pad open the entry at the top scrolls out of sight; its Units tab duplicates the separate Convert widget (drop it there); a negative length (-15 km reads -9.32 miles) is accepted without comment. From owner 2026-12-12 ~14:45Z (chat, screenshot).
- [ ] **L-general-437** `general` open, S: Capture tab: read mode shows raw markup (<u>underlined</u> stays as text, markdown not rendered), and the read-mode box's focus border runs past the card's left and right edges (owner screenshot). From owner 2026-12-12.
- [ ] **L-general-438** `general` open, M: Dashboard main thread pegged at 1000 ms/s for minutes with no input while the companion plays its stars act (nmb-act-stars.nmb-arms): atlasTailFrame 50 to 90 ms x25 to 45 per 10 s, atlasRigFrame 30 to 155 ms, a bundle.js frame loop 80 to 230 ms, #nm-buddy 105 running animations; frames 200 to 512 ms throughout. From owner lag log 2026-12-12b.
- [ ] **L-general-439** `general` open, M: Forced layouts in companion timers and observers: bundle.js ResizeObserverCallback 236 ms (forced layout 213) on dashboard, bundle.js setTimeout 234 ms (forced layout 218) on notes during nmb-act-wavepointer, frames of 562 and 710 ms on notes before rendering with no script (style and layout) while the companion is away. From owner lag log 2026-12-12b.
- [ ] **L-general-440** `general` open, M: Slow inputs: pointerup on the hidden #settings-modal overlay 456 ms (after the handlers 452), keydown on the active #notes-subtabs button 360 ms (after 352), pointerout on #whiteboard-container 352 ms (after 343). From owner lag log 2026-12-12b.
- [ ] **L-general-441** `general` open, S: Dashboard Tag cloud widget draws its whole tag list twice in one card (owner screenshot: university to late-night, then again). From owner 2026-12-12.
- [ ] **L-general-442** `general` open, S: Quick sketch: the brush cursor is a hollow ring (dark rim, blue band, empty centre) where it should show the brush as it will paint (filled in the brush colour, at the brush size) like the whiteboard's pen cursor. From owner 2026-12-12.
- [ ] **L-general-443** `general` open, S: Library OCR region bar ("15% x 17% of page 1", library-ocr-regions.js:535): the Read text and Describe buttons differ in width and height, Read text wraps to two lines (owner: buttons not same size or height). From owner 2026-12-12.

## Owner calls

Rows only the owner can decide. A recommendation is taken per standing order 3 unless the row says it remakes a decision.

## Needs hardware

Rows that cannot close on this machine's fake transport or headless Chromium.


## Plan session briefs

Paste one block into a fresh session, one session per plan, each on its own branch from `main`. `general` rows go to the ui-modernisation session. New rows a session finds get ids `L-<plan>-1`, `L-<plan>-2` and so on in its own section, so parallel sessions never pick the same number.

### graph

```text
YOUR SOLE PURPOSE IS TO FINISH THE ENTIRE GRAPH PLAN: every open item in docs/roadmap/GRAPH_PLAN.md (about 15, counted 2026-11-12 including prose and catalogue rows; the file itself is the list) and every docs/roadmap/LEDGER.md row tagged `graph` (29 open, 4 partly).
Start with the orient skill and CLAUDE.md. Branch claude/graph-plan from main; a PR every 3 to 5 finished items, CI green before the next; the owner merges.
Partly rows: verify in code first; a row already built is ticked and moved to HISTORY with its evidence. Owner-call rows (0) tagged `graph` wait on something only the owner can send: leave them. Needs hardware rows (4): build and test every part that runs here (fake transport, scripted input, fixed clock); only the check on the real device or model stays, as one row naming that exact check.
Suggested order: Hub crossings: angle-sort hub neighbours before ring placement, pytest on the worker function; Incremental crossing count: trace on a 2,000-note seed first, then count only moved-node pairs; Hover: refill the card only on pointer rest, highlight instant, re-measure p50 at 4x CPU; Worker settle at 2,000 notes (11-14 s) and at-rest wheel/hover repaint cost; Label density gate in graph-canvas.js at 40 notes; Balance pass on the layer paint, only after the owner says yes; 3B model entity extraction measurement (real model, last).
Watch: Placed from INBOX count is 0: the plan has several 'Placed from INBOX' headings but all entries are struck or built, only the one 1306 leftover is open; the 'Placed from W34' section holds 3 of the items. Balance pass is a risk call needing an owner yes (reverted once, graph-1111.md:24); do not build unasked. Do not build the '?since=' cursor on /graph: deliberately deferred (no caller, CLAUDE.md section 6); no 'since' found in src, so it is unbuilt by design. Hover-refill-on-rest and UNTANGLE_HUB_RINGS angle sort also not yet in code (spot-checked frontend/js/graph-worker.js:2379, :3382; crossingsOn at :2476): all three still open, none already built.
The owner, 2026-11-12: finish this whole plan and everything open tagged to it, so that after the eight sessions only BACKLOG is left. Anything below marked as waiting for an owner yes: ask the owner once at the start (AskUserQuestion, recommendation first) and build the answer.
Each step: tests first, scripts/gate.sh --changed, one commit, tick the LEDGER row (or plan item) and move it to HISTORY in the same commit. Done when the plan has 0 open items, LEDGER has no `graph` row of any status, `python scripts/open_scan.py --plan graph` shows nothing that is open work, and every INBOX item carrying one of this plan's LEDGER ids is resolved. A row whose last step needs the owner's own device, a real model or the owner's input moves, once everything that runs here is built and tested, to docs/roadmap/BACKLOG.md as one row naming that exact step. Nothing open is left anywhere else.
```

### chat

```text
YOUR SOLE PURPOSE IS TO FINISH THE ENTIRE CHAT PLAN: every open item in docs/roadmap/CHAT_PLAN.md (about 176, counted 2026-11-12 including prose and catalogue rows; the file itself is the list) and every docs/roadmap/LEDGER.md row tagged `chat` (194 open, 60 partly).
Start with the orient skill and CLAUDE.md. Branch claude/chat-plan from main; a PR every 3 to 5 finished items, CI green before the next; the owner merges.
Partly rows: verify in code first; a row already built is ticked and moved to HISTORY with its evidence. Owner-call rows (2) tagged `chat` wait on something only the owner can send: leave them. Needs hardware rows (59): build and test every part that runs here (fake transport, scripted input, fixed clock); only the check on the real device or model stays, as one row naming that exact check.
Suggested order: Phase 5 (a),(c),(d),(f),(g) composer steps, then (e) re-capture; Phase 6 leftovers: currency preference plus editor, readings picker, P15; INBOX 1730 conversational variety plus voice eval (with textstat), then the 4 library adds; INBOX 1743 slices 1, 2 (measure related cost on 2,000 notes), 3; INBOX 731 and 744 b/c, VC1 Harper on composer, VC15 Guide did-you-mean; F5 leftovers and 2026-10-30 quantity opens (compare asks, goal with no doing); W34 gap5 negative-claim reader and find-rows facts; Hardware items last: Phase 4 3B gate, Phase 5 (b) real embedder thresholds, W34 date wording.
Watch: The assistant catalogue (sections 2 and 5, about 100 U/A/X/C/T/P rows, the Build first table, Atlas A1-A10 and B1-B41 tables) is NOT counted: its Has-it columns are stale. Spot-checks found built what rows list as gaps: ai/acts.py and commands.py exist (X1 remind), composer_voice due/remarks wired through api/routes_insights.py (P1/P2), BACKGROUND_MODE exists in presets.py and is used in 9 files (INBOX 1691 mostly built, only some sites may remain). Verify each row in code before building; a full recount would add up to about 80 candidate rows. Confirmed still open by grep: rapidfuzz, holidays, inflect, textstat and wordfreq are absent from pyproject.toml; utilities.RATES is a constant with no preference; no 'Around this note' or support.threads chips exist in the frontend (1743). Standing rules: no Fable, no new plan documents, built blocks move to HISTORY, new deps need a licence line in docs/THIRD_PARTY.md and must pass the licence rule in docs/ARCHITECTURE.md (AGPL-compatible only).
The owner, 2026-11-12: finish this whole plan and everything open tagged to it, so that after the eight sessions only BACKLOG is left. Anything below marked as waiting for an owner yes: ask the owner once at the start (AskUserQuestion, recommendation first) and build the answer.
Each step: tests first, scripts/gate.sh --changed, one commit, tick the LEDGER row (or plan item) and move it to HISTORY in the same commit. Done when the plan has 0 open items, LEDGER has no `chat` row of any status, `python scripts/open_scan.py --plan chat` shows nothing that is open work, and every INBOX item carrying one of this plan's LEDGER ids is resolved. A row whose last step needs the owner's own device, a real model or the owner's input moves, once everything that runs here is built and tested, to docs/roadmap/BACKLOG.md as one row naming that exact step. Nothing open is left anywhere else.
```

### whiteboard

```text
YOUR SOLE PURPOSE IS TO FINISH THE ENTIRE WHITEBOARD PLAN: every open item in docs/roadmap/WHITEBOARD_PLAN.md (about 30, counted 2026-11-12 including prose and catalogue rows; the file itself is the list) and every docs/roadmap/LEDGER.md row tagged `whiteboard` (39 open, 4 partly).
Start with the orient skill and CLAUDE.md. Branch claude/whiteboard-plan from main; a PR every 3 to 5 finished items, CI green before the next; the owner merges.
Partly rows: verify in code first; a row already built is ticked and moved to HISTORY with its evidence. Owner-call rows (0) tagged `whiteboard` wait on something only the owner can send: leave them. Needs hardware rows (11): build and test every part that runs here (fake transport, scripted input, fixed clock); only the check on the real device or model stays, as one row naming that exact check.
Suggested order: Cheap drawing/format gaps: per-corner radius, shadow offset/blur, crop shape, sub/superscript; Table column width and merged cells; layer order; .drawio export rotation and images; Board resilience: failed-save retry, help popovers on every control; Previews P1-P3 plus the 500-object first-paint budget; Connector shapes, snap to connection, JS shape classes, layouts, text along a path; One export panel (INBOX 815) and board AI chat tool; Feature audit C5 and the conventions pass on documents/notes/chat/Library; Split whiteboard.js / whiteboard-map.js last (L, several sessions, behaviour-neutral).
Watch: The plan is mostly a catalogue: the draw.io tables' 'Has it' column is stale (e.g. label_bg, regex find, .drawio import in whiteboard-interchange.js, dimension lines/measure, WB_COMMANDS 'measure' are built in the code though rows say no), so counts need re-grounding before anything is built. 'Drawings interleaved with cards' (Placed from W34, gap5) is already built per decision 43 (wbStackOrder/wbStackNewZ in frontend/js); it is not an item. The 'Build first' ten phases are largely built too and were not counted. Not found in frontend/js on spot-check, so genuinely open: per-corner radius, text along a path (textPath), crop-to-circle, flex/tapered arrow connector shapes, snap-to-connection, p5 generative element, tag filter, superscript in shapes. Shadow offset/blur may already exist (shadow_x in whiteboard-format.js) - verify before building.
The owner, 2026-11-12: finish this whole plan and everything open tagged to it, so that after the eight sessions only BACKLOG is left. Anything below marked as waiting for an owner yes: ask the owner once at the start (AskUserQuestion, recommendation first) and build the answer.
Each step: tests first, scripts/gate.sh --changed, one commit, tick the LEDGER row (or plan item) and move it to HISTORY in the same commit. Done when the plan has 0 open items, LEDGER has no `whiteboard` row of any status, `python scripts/open_scan.py --plan whiteboard` shows nothing that is open work, and every INBOX item carrying one of this plan's LEDGER ids is resolved. A row whose last step needs the owner's own device, a real model or the owner's input moves, once everything that runs here is built and tested, to docs/roadmap/BACKLOG.md as one row naming that exact step. Nothing open is left anywhere else.
```

### documents

```text
YOUR SOLE PURPOSE IS TO FINISH THE ENTIRE DOCUMENTS PLAN: every open item in docs/roadmap/DOCUMENTS_PLAN.md (about 70, counted 2026-11-12 including prose and catalogue rows; the file itself is the list) and every docs/roadmap/LEDGER.md row tagged `documents` (60 open, 17 partly).
Start with the orient skill and CLAUDE.md. Branch claude/documents-plan from main; a PR every 3 to 5 finished items, CI green before the next; the owner merges.
Partly rows: verify in code first; a row already built is ticked and moved to HISTORY with its evidence. Owner-call rows (0) tagged `documents` wait on something only the owner can send: leave them. Needs hardware rows (2): build and test every part that runs here (fake transport, scripted input, fixed clock); only the check on the real device or model stays, as one row naming that exact check.
Suggested order: Stale-item pass: drop VC7, minimap and VB rows already built, move to HISTORY; Owner bugs and small fixes: 1728 note from selection, pinch zoom, capture toolbar, bookmark icon, spellchecker.py test, section 10 view-menu and suggestion-icon faults; Documents rows: section 24 rows 5, 6, 8, 10; 1308 board/calendar views and note capture view switch; thumbnail card; Diagram builder: W34 listener delegation, R11 and R12 leftovers, then 1679 gap audit in order of use; Code editor: section 21 completions and p5, VC4 merge view, VC6 Harper dictionary, VC13 lint panel and fold-all, linters, INBOX 788; Links tab: INBOX 827 R1 to R6 (reader, empty state, details, folders, icons and colours, sort and read-later); Last: audit 160 D23 docLivePlugin split, UI sweep remainder.
Watch: Already built, found by grep: VC7 (core/filetypes.py has diff, dockerfile and the .patch alias), section 25 row 8 minimap (doc-minimap pref in documents-view.js), and section 21's Visual Basic (vb and vbs modes in documents.js ~16182). These rows are stale and should move to HISTORY; p5.js was not found. Only 'New note from selection' / 'Add to note...' (INBOX 1728) was confirmed absent by grep (no matches in frontend/js or src); VC13 openLintPanel/foldAll also absent. Others (pinch zoom, folders L4, thumbnail card) were not checked. Counts are approximate: the plan mixes rows with 'Found, not fixed' notes, lists in agent-remaining/*.md and umbrella owner asks (Brief 42 long-form, 'many design issues') that I did not count; 'owner_calls' is 0 because nothing is waiting on a decision, though R12 asks to decide empty builder vs pick-existing-diagram.
The owner, 2026-11-12: finish this whole plan and everything open tagged to it, so that after the eight sessions only BACKLOG is left. Anything below marked as waiting for an owner yes: ask the owner once at the start (AskUserQuestion, recommendation first) and build the answer.
Each step: tests first, scripts/gate.sh --changed, one commit, tick the LEDGER row (or plan item) and move it to HISTORY in the same commit. Done when the plan has 0 open items, LEDGER has no `documents` row of any status, `python scripts/open_scan.py --plan documents` shows nothing that is open work, and every INBOX item carrying one of this plan's LEDGER ids is resolved. A row whose last step needs the owner's own device, a real model or the owner's input moves, once everything that runs here is built and tested, to docs/roadmap/BACKLOG.md as one row naming that exact step. Nothing open is left anywhere else.
```

### mindmap

```text
YOUR SOLE PURPOSE IS TO FINISH THE ENTIRE MINDMAP PLAN: every open item in docs/roadmap/MINDMAP_PLAN.md (about 33, counted 2026-11-12 including prose and catalogue rows; the file itself is the list) and every docs/roadmap/LEDGER.md row tagged `mindmap` (29 open, 5 partly).
Start with the orient skill and CLAUDE.md. Branch claude/mindmap-plan from main; a PR every 3 to 5 finished items, CI green before the next; the owner merges.
Partly rows: verify in code first; a row already built is ticked and moved to HISTORY with its evidence. Owner-call rows (1) tagged `mindmap` wait on something only the owner can send: leave them. Needs hardware rows (5): build and test every part that runs here (fake transport, scripted input, fixed clock); only the check on the real device or model stays, as one row naming that exact check.
Suggested order: Quick checks first: reproduce 1342 edge sides, then read 816 to 818 and 819 part 1 against code; Topic content: tags, outline marker columns, multi-filter, boundary on a lasso set; Gap audit smalls (S): timer, copy branch shape, topic templates, notes in find bar; Gap audit M and L: image from link, second root, presenter pointer; 14.4 stickers and 641 whiteboard research, then fold the emoji table; AI items with a fake transport: Harper on labels, chat floating proposal, affinity sort, claim check; Driven or real-model passes: minimap-fit lag, popup agent prompts, 13g with the owner.
Watch: Stale row: 14.4 says topic effect and Phosphor icon do not reach PNG or SVG, but section 15 row 8 and frontend/js/whiteboard.js (wbExportTopicEffect, wbExportTopicGlyph) show it built. I left it out of the count. Not found in frontend/js, so still open: brainstorm timer, Harper on map labels (no harper reference in whiteboard-map.js), tags on a topic, presenter pointer. DOC_EMOJI_SOURCE still sits in documents-prose.js beside icon-picker.js, so that fold is also open. INBOX 816, 817 and 818 (action button size, format bar anchoring, link labels following links) are placed to the mapfix agent but carry no Built note. I did not count them. Check them in the running app before adding them.
The owner, 2026-11-12: finish this whole plan and everything open tagged to it, so that after the eight sessions only BACKLOG is left. Anything below marked as waiting for an owner yes: ask the owner once at the start (AskUserQuestion, recommendation first) and build the answer.
Each step: tests first, scripts/gate.sh --changed, one commit, tick the LEDGER row (or plan item) and move it to HISTORY in the same commit. Done when the plan has 0 open items, LEDGER has no `mindmap` row of any status, `python scripts/open_scan.py --plan mindmap` shows nothing that is open work, and every INBOX item carrying one of this plan's LEDGER ids is resolved. A row whose last step needs the owner's own device, a real model or the owner's input moves, once everything that runs here is built and tested, to docs/roadmap/BACKLOG.md as one row naming that exact step. Nothing open is left anywhere else.
```

### ui-modernisation

```text
YOUR SOLE PURPOSE IS TO FINISH THE ENTIRE UI MODERNISATION PLAN: every open item in docs/roadmap/UI_MODERNISATION_PLAN.md (about 96, counted 2026-11-12 including prose and catalogue rows; the file itself is the list) and every docs/roadmap/LEDGER.md row tagged `ui-modernisation` and every `general` row (146 open, 6 partly).
Start with the orient skill and CLAUDE.md. Branch claude/ui-modernisation-plan from main; a PR every 3 to 5 finished items, CI green before the next; the owner merges.
Partly rows: verify in code first; a row already built is ticked and moved to HISTORY with its evidence. Owner-call rows (0) tagged `ui-modernisation` wait on something only the owner can send: leave them. Needs hardware rows (21): build and test every part that runs here (fake transport, scripted input, fixed clock); only the check on the real device or model stays, as one row naming that exact check.
Suggested order: Measure-first and mechanical ratchets: 13a stylesheet grammar, 13b dissolve 08-consistency.css (11,081 lines), 12z learnability numbers; 13.R references, then 13c surfaces (shell, status bar, capture order, Ask foot, chat bubble, notification channels, dialogs to sheets); Phase 12 leftovers: 5b calendar mode, metadata on chat/library, panel padding and gutter measurement; Owner-list bugs and INBOX 788 to 830: first-run queue/tour, package progress and PDF install button, settings tab overlap, T3 pattern undo; Phone leftovers (selection ticks, Settings sideways at 768, sheet-head squash) and vendored VC3/VC9/VC14; Palette/statistics/utilities rows (Find anything speed, windows, inline utilities, weekly offer); Perf and lag rows plus W34 sized rows (delegate settings clicks, backdrop-click render, lazy meeting and graph-options wiring); Companion motion and hardware-bound items last (need real Windows or an owner call on boot CSS cap room).
Watch: Spot-checked 7 items against code and all are still open, none already built: spaceIconPicker still in spaces-find.js (VC9), 08-consistency.css still 11,081 lines (13b), askChartTicks hand-rolled with no scaleLinear (VC3), no graphOptionsReady, no onSurface("meeting") in meetings.js, no pattern-undo route (T3). Plan is 1,324 lines and mixes decisions (do not re-decide: Phase 12 decisions 1-8, 13.3 decisions 9-25, Settings IA 1-10, Q34, page-reader and Files-row decisions) with items; the count of 69 is a judgement, items in 'Placed from' sections run into one another and many are partly built per inline notes. Ratchets must move in the same commit: test_style_scale, test_vendor_utilisation, test_ui_recipes, test_breakpoints, test_hover_focus_pairs, test_dock_grammar; do not widen a lint, and the boot gzip budget sits 842 bytes under its cap (lazy files only).
The owner, 2026-11-12: finish this whole plan and everything open tagged to it, so that after the eight sessions only BACKLOG is left. Anything below marked as waiting for an owner yes: ask the owner once at the start (AskUserQuestion, recommendation first) and build the answer.
Each step: tests first, scripts/gate.sh --changed, one commit, tick the LEDGER row (or plan item) and move it to HISTORY in the same commit. Done when the plan has 0 open items, LEDGER has no `ui-modernisation` row of any status, `python scripts/open_scan.py --plan ui-modernisation` shows nothing that is open work, and every INBOX item carrying one of this plan's LEDGER ids is resolved. A row whose last step needs the owner's own device, a real model or the owner's input moves, once everything that runs here is built and tested, to docs/roadmap/BACKLOG.md as one row naming that exact step. Nothing open is left anywhere else.
```

### timeline

```text
YOUR SOLE PURPOSE IS TO FINISH THE ENTIRE TIMELINE PLAN: every open item in docs/roadmap/TIMELINE_PLAN.md (about 3, counted 2026-11-12 including prose and catalogue rows; the file itself is the list) and every docs/roadmap/LEDGER.md row tagged `timeline` (29 open, 3 partly).
Start with the orient skill and CLAUDE.md. Branch claude/timeline-plan from main; a PR every 3 to 5 finished items, CI green before the next; the owner merges.
Partly rows: verify in code first; a row already built is ticked and moved to HISTORY with its evidence. Owner-call rows (0) tagged `timeline` wait on something only the owner can send: leave them. Needs hardware rows (5): build and test every part that runs here (fake transport, scripted input, fixed clock); only the check on the real device or model stays, as one row naming that exact check.
Suggested order: Nothing left to build in this plan; Owner looks at the day strip / calendar view (INBOX 561, already merged), then closes it; Optional measurements: 5,000 notes in one calendar month; touch drag on a coarse pointer at 1024.
Watch: Every phase and every numbered row in sections 10-12 is marked built with a HISTORY pointer, so the plan has 0 buildable items. The only open lines are INBOX 561 (built, waiting on the owner's look) and two Not-verified measurements (dot density at 5,000 notes in a month; touch drag), which are checks, not builds. Spot-checks of items marked built all matched the code: timelineCalFit is in timeline-calendar.js, also_on is in routes_timeline.py (decision 23), entry/redate.py exists (decision 24). Nothing found that is already built but listed as open. schemeTableau10 is still in graph.js and whiteboard-map.js, but decision 10 only covers the timeline and timeline.js has none, so it is not a timeline gap.
The owner, 2026-11-12: finish this whole plan and everything open tagged to it, so that after the eight sessions only BACKLOG is left. Anything below marked as waiting for an owner yes: ask the owner once at the start (AskUserQuestion, recommendation first) and build the answer.
Each step: tests first, scripts/gate.sh --changed, one commit, tick the LEDGER row (or plan item) and move it to HISTORY in the same commit. Done when the plan has 0 open items, LEDGER has no `timeline` row of any status, `python scripts/open_scan.py --plan timeline` shows nothing that is open work, and every INBOX item carrying one of this plan's LEDGER ids is resolved. A row whose last step needs the owner's own device, a real model or the owner's input moves, once everything that runs here is built and tested, to docs/roadmap/BACKLOG.md as one row naming that exact step. Nothing open is left anywhere else.
```

### world-class

```text
YOUR SOLE PURPOSE IS TO FINISH THE ENTIRE WORLD CLASS PLAN: every open item in docs/roadmap/WORLD_CLASS_PLAN.md (about 130, counted 2026-11-12 including prose and catalogue rows; the file itself is the list) and every docs/roadmap/LEDGER.md row tagged `world-class` (175 open, 58 partly).
Start with the orient skill and CLAUDE.md. Branch claude/world-class-plan from main; a PR every 3 to 5 finished items, CI green before the next; the owner merges.
Partly rows: verify in code first; a row already built is ticked and moved to HISTORY with its evidence. Owner-call rows (0) tagged `world-class` wait on something only the owner can send: leave them. Needs hardware rows (19): build and test every part that runs here (fake transport, scripted input, fixed clock); only the check on the real device or model stays, as one row naming that exact check.
Suggested order: Stale first: strike built rows (Brief 40 local CA, credits, Copy diagnostics, 22.2 and 22.3 lists) and move them to HISTORY; Backend ratchets and structure: core/background.py, 26b/26c/26d services, data and runners, five unindexed FKs; Corrections loop and knowledge: I7 'wrong' on a card, B4 person and project pages, then I5 and I1 leftovers; Trust T2 (Brief 73): Activity panel with model stop, error contract, Health page, then rule 2 and 7 gaps; Frontend leftovers: prefs.set writes, store slices, cursor paging, dock audit 507, popups to sheets, bulk edit, exports; Product and packaging: Docker image, system site-packages choice, MCP verify, install-needs-internet notice, VC8 word list; Hardware and real-model runs last: B5 evals, Windows startup and restart, iPhone WebKit, captions laptop, 300 ms paint; Owner calls in parallel: Atlas anatomy taste, two section 20 questions.
Watch: The plan is not open-only: most sections are built-with-'Left' fragments and several 'State' lines are stale. Spot-check: Brief 40 local CA is built (lancert.py makes a CA and signs a leaf), the credits page is built (help_topics_more.py 'credits'), 'Copy diagnostics' exists (app-features.js), the Health block exists (index.html renderHealthBlock). Docker (no Dockerfile or compose) and core/background.py (file absent) are confirmed still open. So 22.2, 22.3 and the Brief 40 fix-shape steps were left out of the count; the count of 79 is an estimate, likely 5 to 10 high. Do not remake decisions marked 'do not re-decide' (25.3 decisions 46 to 54, 26.2 55 to 63, 27.3 63 to 66, 28.2 67 to 71, B1 decisions 1 to 8, 23's decisions); many 'items' in 25.2, 27.1 and 26.3 are owned by other plans (TIMELINE, DOCUMENTS, WHITEBOARD, MINDMAP, GRAPH, CHAT) and were not counted here to avoid double counting: leave them to the plan session that owns them.
The owner, 2026-11-12: finish this whole plan and everything open tagged to it, so that after the eight sessions only BACKLOG is left. Anything below marked as waiting for an owner yes: ask the owner once at the start (AskUserQuestion, recommendation first) and build the answer.
Each step: tests first, scripts/gate.sh --changed, one commit, tick the LEDGER row (or plan item) and move it to HISTORY in the same commit. Done when the plan has 0 open items, LEDGER has no `world-class` row of any status, `python scripts/open_scan.py --plan world-class` shows nothing that is open work, and every INBOX item carrying one of this plan's LEDGER ids is resolved. A row whose last step needs the owner's own device, a real model or the owner's input moves, once everything that runs here is built and tested, to docs/roadmap/BACKLOG.md as one row naming that exact step. Nothing open is left anywhere else.
```

### closing (start only after the eight plan sessions are merged)

```text
YOUR SOLE PURPOSE IS TO LEAVE NOTHING OPEN ANYWHERE IN THE REPO EXCEPT docs/roadmap/BACKLOG.md (the owner, 2026-11-12: "I want absolutely and I mean ABSOLUTELY nothing left outside of the backlog file").
Start with the orient skill and CLAUDE.md. Branch claude/closing from main; a PR every 3 to 5 finished items, CI green before the next; the owner merges.
1. Run `python scripts/open_scan.py` with no filter and read every hit; also read every *_PLAN.md, HANDOVER, INBOX, docs/ROADMAP.md, IDEAS.md and the scratchpad audits in full, and list open GitHub issues and pull requests. Signal words miss things: read, do not only grep.
2. Every open item found is done here (tests first, scripts/gate.sh --changed, one commit), or, only if its last step needs the owner's own device, a real model or the owner's input, moved to BACKLOG as one row naming that exact step.
3. Lines that only read as open (history, feature names) are reworded so the scan is clean; never widen the scanner to hide a hit.
4. A plan file with nothing open is retired: its standing decisions move to docs/ARCHITECTURE.md or docs/DESIGN.md, its record to HISTORY, and every link to it is updated.
Done when LEDGER has no rows, INBOX has no open items, no plan file holds open work, HANDOVER's Now names no queue, `python scripts/open_scan.py` shows nothing that is open work, and the full suite and gate are green.
```

### hub (the orchestrator session that starts and runs the others)

```text
YOU ARE THE HUB: start and run the eight plan sessions until each has finished its whole plan, then the closing session, so that nothing open is left in the repo except docs/roadmap/BACKLOG.md. You do not build features yourself.
Start with the orient skill and CLAUDE.md. Read "## Plan session briefs" at the end of docs/roadmap/LEDGER.md on main.
1. Start all eight now with create_session: repo braydenh563/tessellate at main, model Opus at medium effort, title "<plan> plan", and as the prompt the plan's brief block copied verbatim (graph, chat, whiteboard, documents, mindmap, ui-modernisation, timeline, world-class). Never Fable. Tag them "tessellate-plans".
2. Each session keeps working on its own branch while its pull request waits for the owner: it never stops to wait for a merge. Only the owner merges; you never merge or approve.
3. Check every session with get_session and list_events about every 50 minutes (send_later; stop the check-ins only when every session is done). A session that is idle with work left, or failed, gets send_message "Continue your brief from the next open item"; one that asks a question gets the answer from a recorded decision (HANDOVER, ARCHITECTURE, DESIGN, the plans) or, if none exists, a batched question to the owner with a recommendation first, asked once.
4. Conflicts: each session edits only its own LEDGER section and plan file; when two pull requests touch the same file, tell the later one to merge main and regenerate docs/CODEMAP.md. A session that drifts outside its plan is stopped and redirected.
5. Usage: check the lean-workflow dash each check-in. At 85% weekly, tell every session to finish its step, push and stop, and tell the owner.
6. When all eight plans have 0 open items and their pull requests are merged, start the closing session with its brief, the same way, and run it to done.
7. To the owner: one short message only when something changed (a PR ready to merge, a question, a blocker, a session done), five lines at most.
```
