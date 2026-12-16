# Inbox: things the owner dropped in while work was in flight

**How this file is used (the interrupt rule).** Anything the owner sends
while a step is in progress (a bug, a screenshot, a request, an opinion,
a usage figure) is appended here verbatim with the time, and NOT acted on
until the step in hand has passed its gate and is committed. Then, at that
boundary only, the inbox is triaged in one pass:

1. A bug in something built this session goes next (it is cheaper now).
2. A bug elsewhere becomes a LEDGER row (`python scripts/ledger.py add`)
   with the owner's words, scheduled by impact.
3. A feature or design request becomes a LEDGER row, or a row in the plan it
   belongs to; it is never built ad hoc. INBOX is intake only: a triaged item
   becomes a LEDGER row or HISTORY.
4. An opinion or a decision is recorded in the plan it affects and
   followed from then on.
5. "X% usage" means commit and push now, then continue more tersely.

Each item is moved out of this file when it has a home, with one line in
the report saying where it went. The point: the owner's pile after a usage
reset is processed as a batch at a boundary, the step that was in flight is
finished to standard first, and the goals in HANDOVER's "Now" line are
never lost to the smaller stuff.

## What is actually open, 2026-09-14

The 2026-09-09 to 2026-09-13 batches (110, 111, 114, 174, 176, 177, 180)
are in HISTORY's "INBOX resolved" with every sub-report marked; the three
residues they left are owned elsewhere: the graph agent popup redesign
(GRAPH_PLAN Phase 6, built: its "Built, Phase 6" block), the mind map ring (MINDMAP_PLAN "Decisions made,
2026-09-13 night", the mapux agent), and the second batch's five
not-reproduced visuals (BACKLOG, "Reported, not reproduced"). Everything
below is open work from the night of 2026-09-13 and the morning after,
with its owner named in the entry.

## Open items

1920. **The owner, 2026-12-16 ~13:40Z, v0.8.0 on Windows, a Chat transcript pasted with no comment (composer, no model):** Recommendation (taken), one row each, tests with the composer and no model:
    - (a) "Summarise my newest notes": the third line ends "because of how busy with assignments you have been relaxing.", a word carried past the clause when the note was put into "you". Find the rewrite that appended it and test the sentence.
    - (b) "list all my documents" says test-checklist is 1816 words; the document card a turn later says 1707 words. One word count everywhere (the editor's dock count), tested across the list, the card and Statistics.
    - (c) "give me my top 3 most used documents" answers "I found one document: test-checklist". "Most used" ranks documents (and boards, "most used boards" answered by item count) by opens and edits, gives the three asked for, and says what it ranked by; with no usage record yet, it says so and ranks by last edited.
    - (d) "what was the last board I edited" answers a mind map; the owner: "that's a map tho". Answer the last whiteboard, naming a newer mind map beside it when there is one ("Your last whiteboard: ...; you edited the mind map test after it").
    - (e) "that's a map tho" was answered with two unrelated notes (an extension, a party). A short correction after a list or pick answer is a follow-on to it: redo the last answer with the kind the owner named, never a fresh search for the words.
    - (f) "do I need to follow up on anything?" quoted a note on conversation advice for its words "follow-up questions". It is the open-loops ask: due and overdue reminders, open tasks and checklist items, goals with steps left, notes marked to come back to; the word match only when none of those exist.
1919. **The hub, 2026-12-16 (CI, PR 382 shard 4, also red on main ce55bc33b):** the UI sweeps `companionmenu` flow: a right-click on the companion mid-poof (`nmb-poofing`, which sets `pointer-events: none`) opens no menu, 2 of 70 runs, at 800x600@1.5 and 1280x800@1.5. Recommendation (taken): keep the companion's hit area live while it poofs (the poof is drawn, not the target), or queue the context menu until the poof ends; reproduce serially in a loop first, never a longer wait in the sweep.
1918. **The owner, 2026-12-16 ~13:30Z, v0.8.0 on Windows, the app log 05:19 to 13:30Z pasted with no comment (46 notes, dpi 192):** lag on settings and on unlock. Recommendation (taken), one row each, fixed at the cause and measured against these numbers:
    - (a) Appearance, Reset: input 1,488 ms, `resetAppearance` 1,190 ms of which 1,162 ms forced layout (`frontend/js/settings-appearance.js:288`): write every pref, then read layout once.
    - (b) `space-swap.js` onload 483 ms, 450 ms forced layout (13:30:12Z, on documents).
    - (c) `/extras` 5,087 ms, 5,058 ms of it server time (05:19:27Z, the first open of Settings): cache it or take the slow probe off the request.
    - (d) After unlock: `#settings-btn` pointerdown 872 ms, `/auth/unlock` JSON 179 ms (90 ms forced layout); a 1,107 ms frame on Settings open with no script over 9 ms (style and layout: find which rule).
    - (e) Settings Appearance nav 113 ms (91 ms forced layout) plus `prefs.js` ResizeObserver 49 ms; the Appearance tabs 152 ms and 104 ms after the handlers.
1917. **The owner, 2026-12-16 ~05:21Z, v0.8.0 on Windows, Chat (the same log):** three asks answered from nothing. "list all my documents": semantic search found 5 notes, then "Found 0 notes (semantic)", 95 words. "can you order my documents in number of words from highest to lowest?": stats search, 0 notes, a 4-word answer. "surprise me": 0 notes via "none" search, 16 words. The transcript (the same session, pasted 13:40Z) shows the replies: "surprise me" got "Can you say a little more? In the meantime, here are some things I do well."; "order them by words" got "You have 10 documents." Recommendation (taken): documents are a listable kind in Chat like notes ("list all my documents" is the documents list, every one, with word counts); "order them by words" is a sort of that list, highest first, the follow-on keeping "them" as the documents; "surprise me" picks a note or document at random from the notebook (the resurface pick) and never answers from nothing when the notebook has items. Tests with the composer, no model.
1916. **The hub, 2026-12-14 ~15:00Z (PR 381 CI, Tests 3.11 leg 2):** a 450-note "how much did I spend on coffee" sends a 3.56 MB `grounding` event: 400 rows each carrying the whole 8.7 KB sum line as `sentence` (`composer_money.py:901`, `_cite_all(out, items, line)` through `composer_lists._cite`). It surfaced when CI drifted to fastembed 0.10 (huggingface-hub 2, httpx2, a 1 MB line limit in the TestClient); requirements.txt is now pinned below 0.10 like the release lock. Recommendation (taken): cut the line the rows ground (a sum line cites at most `SCAN_HITS` notes but need not repeat its text per row: one row per note on the note's own sentence, the line matched once), assert the grounding event's size in `tests/test_raw_results_bound_l248.py` beside the meta bound, then move the suite to httpx2 on purpose (fastembed 0.10) in its own PR.
1915. **The hub, 2026-12-14 ~08:50Z (main's CI on 1edc68af3, before PR 380 merged):** Tests (Python 3.13, leg 1) and (Python 3.12, leg 1) red on wall-clock budgets: `tests/test_budgets.py::test_each_server_share_stays_inside_its_cap[search]` took 40.0 and 45.1 ms against a 40 ms cap (measured 23 ms locally), and `tests/test_finder_latency_row2.py::test_the_route_answers_well_inside_the_budget_at_five_thousand` took 154 ms. Recommendation (taken): reproduce on main's head serially and under `-n 4`; find what the search route does on a cold or contended runner (first-call work, an index build, a lock) and take it out of the timed path; never raise the cap.
1914. **The owner, 2026-12-14 ~08:55Z, v0.8.0 on Windows, lock screen (screenshot: Unlock Tessellate):** "If I type anywhere on the lock screen, I want it to auto select the password/pin textbox and start typing" Recommendation (taken): while the lock screen shows, a printable keydown anywhere outside an input focuses `#lock-password` and the key lands in it (no character lost, Enter still submits, modifier chords and Tab left alone); also focus the field when the lock screen opens and when the window regains focus. Test with Playwright: lock, press keys on the body, read the field's value.
1913. **The owner, 2026-12-14 ~08:55Z, v0.8.0 on Windows, Documents editor after an idle lock (screenshot: windows-playtest, dock says 1,415 words and Saved, the editor shows only the "# Start writing" placeholder):** "if I was editing a document and then went afk and the app locked, it stays on a blank document, I think it should go back to the lock screen and then be on a screensaver liek that idea I had a bit ago" Recommendation (taken):
    - (a) After an idle lock and unlock, the open document comes back with its text (the editor read empty while the dock counted 1,415 words). Reproduce: open a document, lock by idle timeout, unlock; find whether the editor's content was cleared on lock and not reloaded on unlock, and reload it. Test that the text and caret position survive.
    - (b) The idle lock shows the lock screen over everything (no blank editor behind or instead of it).
    - (c) Join this with BACKLOG "Screensaver mode" (asked for 2026-12-13): after the idle lock, the lock screen gives way to the screensaver after a further wait; any input brings back the lock screen with the field focused (1914). Move the BACKLOG entry here when built.
    - (d) The owner, 2026-12-16: "ooh I just thought of another idea with the screensaver, it cna be like a home and environment for the companion to frolic in and do activities and move around etc haha" Recommendation (taken): the screensaver is the companion's home scene: it walks, sits, plays and does small activities across a scene drawn from the chosen background, reusing the companion's existing poses and walk (avatars.js), with the still kind showing it at rest. Same power rule as the still screensaver (no rAF loop when the still kind is chosen or the window is hidden); reduced motion shows it at rest. Design the scene and the activity set before building (judge rung).
    - (e) The owner's log, 2026-12-16 13:29:42Z, right after an unlock on a document: `CodeMirror plugin crashed: RangeError: Position 1432 is out of range for changeset of length 0` in the prose-check plugin's `remap` (`frontend/js/documents-prose-check.js:648`, called from `documents-view.js:662`). The editor's text was empty when the edit came while `docProseFound` still held offsets from the full document, so this is the trace of (a): the editor was emptied without its findings. Fix (a) at its cause, and make `remap` drop findings past `changes.length` and clear the list whenever the document is swapped; a test dispatches an edit on an emptied editor with stale findings and expects no throw.
1912. **The owner, 2026-12-14 ~07:20Z, v0.8.0 on Windows, Documents editor (screenshots: the Suggestions panel; the editor's ... menu under a dock bar):** "the suggestions in the documents are so cut off I can only see like one letter in half of them" and "this popup menu goes behind the top dock bar in the documents editor" Recommendation (taken), one row each, next session with 1905 to 1911:
    - (a) Suggestions panel rows: the flagged word shows as "c..." and "prog...", the message as "The canonical dictiona..." with Accept and Ignore taking the rest. Each row stacks: the flagged text in full on line one (wrapping), the message under it (up to two lines, the rest on hover and focus), Accept and Ignore top-aligned at the end. Measure in a sweep at the panel's narrowest width that no flagged text is clipped (scrollWidth equals clientWidth). The grammar message "The canonical dictionary ..." is internal wording: rewrite it in plain words (copy rules, standing order 6).
    - (b) The editor's ... menu (`kebabMenu`) opens under the second dock bar (the sections toolbar with reload, layout, numbering and collapse): its top items are hidden. The open menu stacks above every dock in its surface; take the z-index from the stacking tokens in `docs/DESIGN.md`, add the menu-above-dock rule to the kebabMenu recipe and its lint, and measure in a sweep that `elementFromPoint` at the menu's first item returns the menu.

1911. **The owner, 2026-12-14 ~06:55Z, v0.8.0 on Windows, the app log 06:19 to 06:29Z pasted with no comment (46 notes, dpi 192, 2560x1504):** the lag reporter fired on nearly every interaction. Recommendation (taken), one row each, next session with 1905 to 1910, each fixed at its cause and measured against these numbers:
    - (a) Typing in Chat: `settings-panes.js #document.onkeydown 191ms (forced layout 178ms)` on `textarea#chat-input` keydowns (input 104 to 288ms). A Settings keydown handler runs, and forces layout, while Settings is closed (likely the panes kept for five minutes, L-general-498). Scope it to an open Settings.
    - (b) Tab switches: input 104 to 248ms on almost every tab button, mostly "after the handlers"; `phone-shell.js BUTTON#tab-btn-*.onclick` 83 to 108ms with forced layout 75 to 97ms on a desktop window; `notes-sidebar.js LI.onclick 84ms (forced layout 70ms)`; `navigation.js revealTab`. Find the layout read after a write in the tab path and batch it.
    - (c) Notes view switch: `notes-list-view.js #notes-view-cards/gallery.onclick` 50 to 61ms, input 136 to 232ms.
    - (d) Dashboard boot: the answer-kit bundle `onload 126ms (forced layout 99ms)`; frames of 235 and 263ms; `prefs.js afterFrames 45 to 47ms (forced layout 45ms)`.
    - (e) Ask: `reply-kit.js open 150ms (forced layout 74ms)` opening a citation preview.
    - (f) Idle Dashboard: `bundle.js next` rAF at 41 calls a second, 3.4ms each (139ms of every second) with the companion in `nmb-act-look`. A look act stops its loop when nothing moves.
    - (g) Voice: `/voice/captions/start` 4,921ms and `/voice/captions/<id>/audio` 5,301ms on the server. Find what start waits for (model load) and answer at once with a progress state.
    - (h) Composer runs log "Found N notes" twice ("what upp": 5 then 0; "erm, recent notes ig": 1 then 0), so a second search replaces the first's records: the likely cause of 1906 (c), composer-only answers with no records. The first semantic search took 3.5s while the embedding model loaded; warm it with the other start-up warm-ups.
    - (i) The desk companion overlay ticks at 31 to 75ms, mostly `draw` 30 to 53ms; it needs a 16ms budget.

1910. **The owner, 2026-12-14 ~06:50Z, v0.8.0 on Windows (screenshot: the Voice note panel header, its reset-position button and ? help button sitting right after the title, the minimise and close buttons at the far right):** "the position of the reset positiona nd sixe and ? tooltip button in panels isnt always the same, likew here they should be aligned to the right next to the minimise and x close button" Recommendation (taken), next session with 1905 to 1909: every floating panel's header uses one recipe: title at the start, then reset position and size, help, minimise and close grouped at the end in that order. Grep every panel header that has a reset or help button, move them into the end group, add the recipe to `docs/DESIGN.md` and a lint in `tests/test_ui_recipes.py`, and measure in a sweep that each panel's reset button's right edge meets the help button's left edge with the token gap.

1909. **The owner, 2026-12-14 ~06:40Z, v0.8.0 on Windows, Dashboard (screenshot: hero "Hush, post-lunch, Brayden.", the Notebook constellation widget still a grey skeleton):** "taking a while to load the notebook constellation and there's two commas in the greeting" Recommendation (taken), one row each, next session with 1905 to 1908:
    - (a) The persona greeting joins interjection, time phrase and name with two commas ("Hush, post-lunch, Brayden."; parts from `ai/persona_roles.py` and `persona_roles_more.py`). Build it so a time phrase reads as part of a sentence ("Hush, Brayden, it is post-lunch." or "Post-lunch hush, Brayden."), at most one comma before the name, and pin every persona's interjection with every time phrase in a test that counts commas.
    - (b) The Notebook constellation widget sits as a skeleton for seconds on the owner's notebook. Measure first paint against notes count (40, 500, 2,000) on the Dashboard, find what it waits for (a fetch, the layout pass, or being built after other widgets), and draw it within the Dashboard's other widgets' budget; the measured numbers go on the row.

1908. **The owner, 2026-12-14 ~06:25Z, v0.8.0 on Windows (screenshots: a Library note card with a gist line, four body lines and Show more; Chat "what upp", "nvm", "erm, recent notes ig"):** "the show more/less shows omn this note card but nothing mroe or less shows." Recommendation (taken), one row each, next session with 1905 to 1907:
    - (a) Show more toggles nothing on a card whose whole text already shows. `entry-card.js` ~594 to 633: the `noteClampFit` measurement that removes the toggle is skipped when `entry.content_truncated` is set, so a server-trimmed preview keeps the guessed toggle even when the full text fits. Reproduce with this note's length, then measure after `fillWhole` and unclip when nothing is clipped. Pin it in a sweep with a number (clamped height equals scroll height means no toggle).
    - (b) The same card shows its gist line as a copy of the body's first sentence, cut with an ellipsis. Drop the gist when it is a prefix of the body.
    - (c) Chat: "what upp" got "Not sure what you mean" with notes or web offers. Greetings with repeated letters or slang ("what upp", "sup", "yo") take the greeting path.
    - (d) Chat: "erm, recent notes ig" got "No luck in your notes" and "Search the web for ig". Filler ("erm", "ig", "idk", "lol") is stripped before intent routing, so this lists recent notes; a filler word is never a follow-on subject.
    - (e) The owner, ~06:30Z, screenshots only (Ask "gym routine", Model off, answer plus four Matching records): the record card's "3 links" and "Around this note" rows sit indented past the card's text edge and read as plain text, not controls. Align them to the text edge with the card recipe's spacing tokens and give them the button recipe; measure the left edges equal.
    - (f) Same answer opens "Gym is a regular subject of yours, as you told me on 5 December." while the cited note is dated 27 July. Check where the date comes from (a learned fact, not the note); if it is the fact's date, say so or drop the clause when the cited note is older.
    - (g) The owner, ~07:00Z, screenshot only: Ask "most common topics" (Model off) got "I did not catch what "most common topics" was after. Your notes on it, or the web?" and No matching records. Notebook-shape questions ("most common topics", "what do I write about most", "top tags", "biggest categories") route to an overview act that lists categories and tags by note count with links, the same counts as the Dashboard's Top tags widget, and the records column shows the top notes of the top category. Pin the phrasings in a composer routing test.
    - (h) The owner, ~07:05Z (screenshot: Ask "most common categories" answered as one comma list, "Courses & Study (11), Hobbies (9), ..." with a "stats" pill and No matching records): "can this be shown better and more visually maybe with cards and statistics or smth?" Recommendation (taken): a stats answer renders as a visual block, not a sentence list: one lead sentence ("Courses & Study leads with 11 of 46 notes."), then a card per category (name, count, share bar, newest note date), each opening that category; the Matching records column shows the top category's notes instead of "No matching records" (a stats answer always has records to show). Built from existing recipes (`docs/DESIGN.md`: the chart and card recipes, tokens only), the same block for tags, notes per week and per tag (the Next chips), in both themes and at phone width; Help, the Guide and parity move with it. "most common topics" (g) lands on this same answer.
    - (i) The owner, ~07:10Z (screenshots: Ask "uni classes", Model off; the answer is built entirely from source 6, the "windows-playtest" document, quoting `reg query "HKCU\Software\Classes\*\shell\Snipdeck.SaveFile"`, the Snipdeck start steps and hotkeys, while sources 1 to 5 are real uni notes; source 7 is a Chat record holding a prompt): "my snipdeck test doc has nothing to do with uni" Recommendation (taken): (1) the keyword hit is "Classes" inside a registry path in inline code; keyword scoring skips code spans, paths and identifiers, and a document matched only by keyword with no meaning match does not enter the records. (2) The composer built its answer from the lowest-ranked source while five higher-ranked notes matched by meaning and word: the answer draws from the top-ranked sources first (CHAT_PLAN: the defining note leads), and never from a source matched only by a code token. (3) A Chat record matched only through its own quoted prompt text ranks below notes. Pin "uni classes" against a fixture with this document in a composer ranking test.
    - (j) The owner, ~07:15Z: "the composer and stuff doesnt take into account or correctly integrate match by meaning" Recommendation (taken), with (h) of 1911 and (i) above as evidence: trace one question end to end (retrieval, fusion, the second search that logs "Found 0 notes", record order, sentence picking) and make meaning a first-class input at each step: the composer's source order follows the fused meaning plus keyword score shown on the records; sentence picking inside a note scores by meaning against the question (paragraph vectors exist, "Checking long notes for paragraph vectors"), not only word overlap; a meaning-only match can lead the answer; the second pass never drops the first pass's meaning matches. Measure on the eval set (`pytest -m evals` with the model off) before and after: answers whose first cited source is the top meaning match, and answers with no records while meaning matches exist, both as numbers on the row.

1907. **The hub, 2026-12-14 (CI, PR 378 shard 1 on 3ec041ef5 and PR 379 shard 3 on e02985e78, both docs or unrelated diffs):** the UI sweeps settings deepflow fails at "put them back" with `page.click: Timeout 8000ms exceeded`, `#settings-modal intercepts pointer events` (@1440, light then dark); a rerun passed once. Recommendation (taken): next session, reproduce `deepflows-flows.js` flows.settings serially in a loop, log which click is blocked (the `#settings-btn` gear in `openSettingsByGear` after `reloadApp`, or a nav click in `putBack`), and fix the cause (Settings restored open after reload, or the kept-for-five-minutes panes, L-general-498), never a longer timeout.

1906. **The owner, 2026-12-14 ~05:20Z, v0.8.0 on Windows, empty notebook (screenshots: the Writing room, Ask and Chat "No model connected" banners with Connect a model in Settings and its chevron sitting mid-banner, not at its end; Ask "Summarise my notes." answered by the composer with tiles and no Matching records column; the empty Goals page):** "in the writing room, the connect a model button on the popup isnt aligned to the right and is instead wierdly in the middle but not quite. same with the one in the ask your notebook and propable elsewhere where it appears. although I want to make it clear to users that an ai model is not requried and that the composer exists and can be  used in place of the ai. I feel like even if there is no matching records, the column should still show with no matches. there keeps on being instances in the ask tab where only the composer responds with no accompanying matching records when there should be. No button to make a new goal on the empty page? if I have no notes no popup suggestions appear when I write [[ but I think it should at least show a message saying no notes found or smth." Recommendation (taken), one row each, next session with 1905:
    - (a) The no-model banner (Writing room, Ask, Chat and every other place it appears): the Connect split button sits wherever the message text ends. Push it to the banner's end, next to the close button, as one recipe with a lint.
    - (b) The banner copy says plainly that no model is needed: the composer answers from your notes, and a model is optional (for example, "No model needed: answers come from your notes. Connect one for Carry on and Translate."). Help, the Guide and parity move in the same commit.
    - (c) Ask: the Matching records column always shows. With nothing matched it says so ("No matching records") instead of hiding. Then find each Ask answer that comes back with the composer alone and no records when records exist, and pin each case in a test.
    - (d) Goals empty state: add a New goal button (and New list) in the empty state itself, using the `.empty-state` action recipe.
    - (e) Typing `[[` with no notes shows "No notes yet" in the suggestion popup instead of nothing; the same for no match.
1905. **The owner, 2026-12-14 ~04:30Z, after installing the v0.8.0 Windows .exe (screenshots: a white page with "Opening your notebook." in black serif type at the top left; the Dashboard's "Three steps to a working notebook" and Quick capture widgets, open and collapsed; the whole Dashboard at about 2000 wide):** "sometimes atlas companion (in-app)'s left eye or the one on the right doesnt move and stays still while the left one moves. on install of the windows exe app, before I reached the screen to set a passsword, it went to a white screen with plain black text in the top left corner saying "opening your notebook" or smth. also now the companions left eye (the one on the right) is following my mouse but the other one isnt. now they both are right wtf?? I was on the welcome popup panels and I double clicked the atlas at the top to view the enlarged popup and it was a little glitchy at first but it might have been because of caching and first install or open is slow etc. the quick capture widget starts out high and has quite a lot of blank space below when not active, and when the three steps starting widget is collapsed it goes to the centre and also the ghost text in the text box for the name gets cut off without an ellipse. also the quick capture shortens in height when the steps widget collapses. also why is it like that in the top left of the dashboard, shouldnt the search bar be the search bar and button in the top right be below the hero panel in the top left and both should stretch the full width? log all of these in the inbox to be fixed next session when my usage resets. Ill also want to begin working through the backlog next session probably as well." Recommendation (taken), one row each, next session before BACKLOG:
    - (a) Atlas eyes: one eye sometimes stops following the pointer while the other follows, then both follow again. Reproduce on a fresh data dir from the first open; suspect the per-eye tracking state or the face scan's eye positions on the first draw.
    - (b) First run on Windows: an unstyled white "Opening your notebook." page before the set-password screen. The loading page's styles did not land (sheet order or CSP on the first run); it should use the splash's own colours and type.
    - (c) Welcome panels: double-clicking Atlas to open the enlarged popup stutters on first open. Measure the first open at 4x CPU; warm the viewer or defer its art.
    - (d) Dashboard, Quick capture: too tall with blank space below while idle, and its height follows the steps widget's height. Size it to its own content.
    - (e) Dashboard, steps widget: collapsed, it drops to the middle of its row instead of staying at the top. Align it to the start.
    - (f) Steps widget: the name field's placeholder ("Your first name, then E...") is cut off with no ellipsis. Shorten the copy so it fits, or add an ellipsis.
    - (g) Dashboard layout: the search bar and the First steps and Customise buttons sit in their own card beside the hero. Move them to a full-width row under the hero, with the hero also full width. This is a design change: follow DESIGN.md's dock recipe.

## Placed (last 20, newest first)
- 2026-11-05: 1685 (the shape bar, Filled keeps its colour, the app's own colour popover with hex and opacity) to WHITEBOARD_PLAN "Placed from INBOX, 2026-11-04"; 1686 (Atlas perches on every mind map node) to MINDMAP_PLAN "Placed from INBOX, 2026-11-04".

- 2026-11-04: 1684 (every companion on the desk) to BACKLOG "Placed from INBOX, 2026-11-04", after 1683.
- 2026-11-04: 1682 (the held-answers tag specs flake under load) to BACKLOG "Placed from INBOX, 2026-11-04".
- 2026-11-04: 1681 (more poses and variants) to BACKLOG "Placed from INBOX, 2026-11-04", after 1680.
- 2026-11-04: 1678 (a deeper companion mind) to BACKLOG "Placed from INBOX, 2026-11-04"; 1679 (the Fable diagram deep dive) to DOCUMENTS_PLAN "Placed from INBOX, 2026-11-04".
- 2026-11-03: 730 (filing without a model) to WORLD_CLASS_PLAN 23 and Brief 39b; 810 (Atlas as the app's assistant) to CHAT_PLAN decisions 65 to 69; 1298 (complexity exceptions) to BACKLOG "Placed from INBOX, 2026-11-03b".
- 1571 (friendly local name) and 1513 (graph motion; left: the untangle freeze, GR1) to BACKLOG "Placed from INBOX, 2026-11-03b".
- 2026-11-03: 1561 (a question about Atlas read as a topic), 1569 (background jobs counted as edits), 1570 (an answer to a clarifying question not bound to its act): BACKLOG "Placed from INBOX, 2026-11-03 (chat; CHAT_PLAN is at its cap)".
- 2026-11-03: 1562 (code editor indent guides) DOCUMENTS_PLAN, 1563 (frame margins in the alignment guides) WHITEBOARD_PLAN, 1565 (app-wide quiet motion) UI_MODERNISATION_PLAN, each under "Placed from INBOX, 2026-11-03".
- 1430, 1431 (2026-10-28, deep audit agents and the diagnostics report): PLAN "Placed from INBOX, 2026-10-28".
- 1416 (companion biological motion), 1417 (spaces as AI context), 1338 (Use AI switch disabled without a model), 1339 (relative times in Ask theme summaries): BACKLOG "Placed from INBOX, 2026-10-27 (next PR)".
- 1415 (2026-10-27, speed and smoothness, with a lag log): closed 2026-12-05, HISTORY "Lag 1415 closed"; Windows-only lines L-ui-modernisation-273.
- 2026-10-27: 1411 (the Ask box's AI pill is tight) fixed in the sketch round, recorded in HISTORY. 1412 (a confirmed plan line that never closes), 1414 (the guide's answers) placed in BACKLOG's "Placed from INBOX, 2026-10-27" (CHAT_PLAN is at its cap); 1413 (drag a graph popup, or have it follow its node) in GRAPH_PLAN's.

- 2026-10-27: 1410 (the AI and composer make and edit Mermaid diagrams, in every main feature, easy to build) placed in BACKLOG's mermaid section as 12d; step 8 is with one agent now.
- 2026-10-27: 1409 (glass controls as an Appearance option; glass only when on) placed in UI_MODERNISATION_PLAN, half built.
- 2026-10-27: 1406 (the Guide dumps a whole help sentence) placed in CHAT_PLAN, half fixed; 1407 (Harper false positives, app-side filter) and 1408 (doc sidebars not resizable in full screen) placed in DOCUMENTS_PLAN.
- 2026-10-27: 1403 (rich text runs on the whiteboard: size, font, colour on selected text; the ⋯ menu top) and 1404 (drag a connector label by its words) placed in WHITEBOARD_PLAN; next free slot.
- 2026-10-27: 1402 (Atlas looks grumpy at rest; a thrown companion flies back across the screen) placed in UI_MODERNISATION_PLAN; one agent now.
- 2026-10-26: 1400 (force graph composition, node popups, controls; code editor and recordings; composer) placed in GRAPH_PLAN; graph redesign next free Opus slot.
- 2026-10-26: 1357 (world-class composer, fix the class, open inventory, grammar) placed in WORLD_CLASS_PLAN; 1358 (whiteboard, mind map, document editor dogfood passes) placed in WHITEBOARD_PLAN; both running now.
- 2026-10-19: 1344 (the Composer badge explains it is not an AI) placed in UI_MODERNISATION_PLAN, starting as soon as an agent slot frees.
- 2026-10-19: 1342 (map edges never use the sides) placed in MINDMAP_PLAN, next PR.
- 2026-10-19: 1340 (board and map views) and 1341 (Format on a map) placed in WHITEBOARD_PLAN; 1336 (peek sidebar header) and 1337 (split button halves) placed in UI_MODERNISATION_PLAN; all for the next PR.
- 2026-10-12: 1299 (Ask digest grammar; Harper over composer output) placed in BACKLOG "Placed from INBOX, 2026-10-12" (CHAT_PLAN is at its cap); "every a week" and "Your the ... note" fixed now.
- 2026-10-11: 899 ("dont notes also already work out timewords and time references?? can the composer and agents ... pull from those") sent to atlas; 900 ("click on the lan icon in the bototm bar and easily be able to toggle it on or off ... without having to restert") folded into 896; 901 (show more and less awkward on wide paragraphs, two screenshots) sent to tags89; 902 (companion physics, entries, organic movement, no jolts, Atlas behaviours, the expanded panel's hanging arms, the arm that rises on a click) sent to throw.
- 2026-10-11: 898 ("make sure that the undo and redo are properly and completely universal") sent to undoall: every mutating request offers undo and redo through `pushUndo`, or sits on a shrinking exempt list. **Fixed d68f621c6, 466d4721a, 353d975b5.** The exempt list has no GAP left (89 to 0, the rest classed with a reason); a ratchet fails any step without a Redo; 21 live acts in Chromium (`scratchpad/ui-sweeps/undoall.js`) each undo and redo twice, which found and fixed Ctrl+Z walking a covered board's history and a several-shape step undoing twice.
- 2026-10-11: 897 ("the size of things should be proportional and individual to the device") sent to devsize: zoom, font size, density and the companion's size and spots stay on the device.
- 2026-10-11: 895 ("The composer needs to be a legitimately smart chatbot ... do anything and everythinf and do it very accurately and well") placed with atlas (the owner's semester example as a gold answer: relative time resolved against the note's date, facts woven into prose) and the composer agent after it (Briefs 104 and 97).
- 2026-10-11: 892 ("Could we do connection to phone via Bluetooth and or hotspot??") and 894 ("make sure a phone connecting is logged as an outgoing connection") placed with 896 (the lanbar agent).
- 2026-10-11: 893 ("Shouldn’t the notice be "you can only download files on your computer" or "action denied on this device"??") fixed: the refusal reads "Not available on this device. Do it on the computer Tessellate runs on." (downloads are not refused; an export saves on the device that asked).
- 2026-10-11: 871 ("the help search bar should be below the welcome tour section at the top of the help dropdowns") sent to chattime; 872 ("I restarted the app with the button and it didnt restart??", "or it took like 3 minutes?") fixed by the orchestrator (wt-restart, `--restart-after`); 873 ("there is still no smooth transition loading up the app nd viewing the graph") sent to graph100; 874 ("should the x and tick buttons on notifications be at the bototom of the notification?? I thought they were in the middle or top right??") queued for the next Sonnet; 875 ("can this be better styled and easier to read??", the receipt's address list) sent to lansafe; 876 ("can you add more deterministic welcome messages?? mroe variety and ones for each time of the day?? maybe the composer can spin something up based on usage patterns, note content, and more??") fixed by the orchestrator (`ai/greeting_compose.py`: seven slots, weekday lines, notebook facts); 877 ("if I load it up on my phone, it doesnt install all the libraries again does it??") answered and written into the phone help; 878 ("it came up with a security not trusted screen on my phone using safari ... its taking a very long time", "it still hasnt loaded") fixed: silent preconnects held the eight peek threads; 879 ("the companion still covers some parts of the ui and doesnt move out of the way", over Notes' more menu) fixed: open `<details>` menus joined its popup list; 880 ("what if multiple people are running memory map and want to connect over the same lan connection??") answered, and a second notebook on one computer now takes the next LAN port; 881 ("what if I make a change on my phone?? does it live update?? what if there are update  clashes??") answered (clashes are refused with Keep mine or theirs), live refresh of an open screen placed in BACKLOG; 882 ("I try throwing the companion across the screen and it just goes back to the same side, the companion physics just isnt there and needs to be upgraded and fixed.") queued for the next Opus slot; 883 to 885 (graph node popup buttons wrap onto three rows on a phone; "i have no clue what the buttons do as I cant hover over them"; "clicking the graph settings button on my phone auto opens the graph layout dropdown menu") with 874 sent to the phonegraph agent (Sonnet); 886 ("the bottom of the settings page gets cut off??", "on my phone", "I cant scroll or close the settings page, I think the top is cut off as well") fixed by the orchestrator (dialogs capped by dvh, the overlay scrolls, safe centring; not seen on a real iPhone); 887 to 889 (the chat input under the keyboard and the no-model notice; a pinch on the whiteboard moved a note; the OCR workspace and the Files extracted text scrolling sideways) sent to the phone2 agent (Sonnet); 890 (the owner's support bundle: "[browser/csp] blocked style-src-elem: inline (user-script)", "[browser/error] Script error.") fixed: Safari's injected scripts and extensions are not logged as the app's; 891 ("I pressed open file location for the support bundle on my phone and it opened up file explorer on my computer ... I need maximum trust, proper safe connection, proper security for the lan and open connection") fixed: `api/this_computer.py` refuses 17 computer-acting routes to any other device; the phone UI hiding them and the full audit go to lansafe and the security scan.
- 2026-10-11: 867 (iPhone; LAN on a public network, automatic with overrides) placed as the retired session briefs Brief 102 (lansafe running); 868 (a time on every chat message and session) as Brief 103 (chattime running); 869 (typos read in context, not as slang) as Brief 104; 870 (composer answers with real openings, joining clauses and a close that adds something) into the atlas agent's running brief (CHAT_PLAN decision 70). Verbatims in the retired session briefs.
- 2026-10-11: the reqaudit pass (153 asks, 41 unplaced found-not-fixed rows) placed as the retired session briefs Brief 101; 845 ("can you redesign or change the design of this \"clear this list\" button??") and 846 ("there's an excessive gap on the right for the x close buttons on the nav history, can you integrate them together??") with ownerfix2; 848 ("on these screenshots from the search suggestions agent, these button text clashes") and 849 ("should search suggestion dropdown panels be the width of the search bar with the minimum being what the panel default is??", yes) with search86.

- 2026-10-11: 862 (a full functionality and experience scan) placed as the retired session briefs Brief 99; 864 and 865 (the graph appearing and updating smoothly, eased hover, a better node, the glow kept) with 802 as Brief 100; 863 (Peek slightly too see-through) fixed in the typos90 merge commit (the body 22% to 32%, the ground 8% to 14%).

- 2026-10-11: 847 (notification actions beside the X), 851 (Select checkboxes above the text), 852 (Library subtab flicker), 853 (OCR search highlight), 854 (Filing style head), 856 (hover ground radius) placed as the retired session briefs Brief 93; 850 and 857 (autocorrect everywhere, find by meaning) as Brief 94; 858 (themes) as Brief 95; 859 (the recording row) as Brief 96; 860 (the composer and the chart maker) as Brief 97; 848 and 849 (Recent changes buttons, suggestion width) sent to the search86 agent; 855 (Welcome and tours wall) was built by grammar57 (Help tour rows); 861 (goals and lists, recognised anywhere) as Brief 98.

- 2026-10-11: 838 to 842 (constellation on a theme change, the quick sketch panel and graph jitter, Agent with no model, the chat dock's round settings button, the timeline's year row) placed as the retired session briefs Brief 91; 843 (the whole-app pass, first run and the tour, element libraries, themes) as Brief 92.

- 2026-10-11: 836 (Add tags with suggestions on lightly tagged notes; Don't suggest tags) and 837 (the owner's typos as composer fixtures, standing) placed as the retired session briefs Briefs 89 and 90.

- 2026-10-11: 835 (props hard to see on Atlas, varied throws, natural motion, more variants) placed as the retired session briefs Brief 88.

- 2026-10-11: 832 (search suggestions, clearing history, undo in Settings), 833 (voice, dictation, vendoring, small features) and 834 (the splash) placed as the retired session briefs Briefs 86, 87 and 85.

- 2026-10-11: 830 (Tidy's layout, undoing a confirmed pattern, gaps at a menu's ends) placed in UI_MODERNISATION_PLAN "Placed from INBOX, 2026-10-11 (Tidy, undoing a pattern, menu gaps)". 831 (the image picker's check sat on the picture's corner) fixed 2026-10-11 in 04-chat-dock-appearance.css.

- 2026-10-11: 828 (voice notes in the background, input devices, noise, live transcription and captions) and 829's focus timer placed in UI_MODERNISATION_PLAN "Placed from INBOX, 2026-10-11 (voice notes, live captions, the focus timer; voiceup)"; 829's board and map previews in WHITEBOARD_PLAN "Placed from INBOX, 2026-10-11 (board and map previews)"; 829's toast buttons sent to grammar57 with 811.

- 2026-10-11: 827 (the extracted text on a file row, the Recordings empty state, a link's details, folders, icons and highlights for links) placed in DOCUMENTS_PLAN "Placed from INBOX, 2026-10-11 (Files, Recordings and Links; libraryup)", owner libraryup.

- 2026-10-11: 826 (the edge arrows missing on a note card, more ends and a Tessellate end, guides while drawing, the board, map and editor feature gap) placed in WHITEBOARD_PLAN "Placed from INBOX, 2026-10-11 (ends, edge arrows, guides while drawing; canvasdepth3)", owner canvasdepth3.

- 2026-10-11: 809, 811 and 813 (the tours wall, the notifications panel's buttons, one bar control grammar) placed in UI_MODERNISATION_PLAN "Placed from INBOX, 2026-10-11 (bars, notifications and tours; grammar57)", owner grammar57.

- 2026-10-11: 814 and 816 (a mind map topic's look shows only after deselecting; the topic's + and link buttons too big) placed in MINDMAP_PLAN "Placed from INBOX, 2026-10-11 (the topic's tools)", owner the mapfix agent; 815 (preview and adjust every export in a panel) placed in WHITEBOARD_PLAN "Placed from INBOX, 2026-10-11 (one export panel for the whole app)", owner the exports agent.

- 2026-10-11: 801 (Agent mode and the composer with no model) placed in CHAT_PLAN; 802 (drag the force graph like main) in GRAPH_PLAN; 803 (buttons, OCR, the constellation, the capture gutter) in UI_MODERNISATION_PLAN, each "Placed from INBOX, 2026-10-11".

- 2026-10-11: 800 (the owner: "another devibecoding, ui/ux modernisation and professionalisation sweep across all ui faces") placed in UI_MODERNISATION_PLAN "Placed from INBOX, 2026-10-11 (the owner's sweep request)": the uisweep agent, then Briefs 57 to 59.

- 2026-10-10: 798 and 799 placed in GRAPH_PLAN "Placed from INBOX, 2026-10-10 (the owner on the graph, again)".

- 2026-10-10: 797 (whiteboard and mind map feature depth) placed in WHITEBOARD_PLAN and MINDMAP_PLAN "Placed from INBOX, 2026-10-10 (the owner on feature depth)", the next Opus brief.

- 2026-10-10: 788 to 796 (the owner's afternoon reports) placed in UI_MODERNISATION_PLAN "Placed from INBOX, 2026-10-10 (the owner's afternoon reports)" and DOCUMENTS_PLAN "Placed from INBOX, 2026-10-10 (code as documents)".

- 2026-10-10: 776, 777, 779, 780, 782, 783 placed in UI_MODERNISATION_PLAN "Placed from INBOX, 2026-10-10 (the owner's morning UI reports)", owner the uipolish agent.

- 2026-10-10: 781 placed in WORLD_CLASS_PLAN "Placed from INBOX, 2026-10-10 (filing suggestions)", an Opus brief after the running ones.

- 2026-10-10: 767 placed in UI_MODERNISATION "Placed from the owner's list, 2026-10-10" and with the notice agent.

- 2026-10-10: 766 placed as CHAT_PLAN decision 62, amending 61.

- 2026-10-10: 729, 731, 734, 744 placed in CHAT_PLAN "Placed from INBOX, 2026-10-10 (the coverage pass over 729 to 744)" and Briefs 37, 39, 67, 84; 561, 725, 728, 730, 735 to 737, 741 to 743, 745 hold their Owner lines here; 694, 727, 739 fixed.

- 2026-10-10: 765 placed in HANDOVER, ROADMAP Direction, CHAT_PLAN decision 61 and DOCUMENTS_PLAN (docx).

- 2026-10-10: 764 placed as CHAT_PLAN decision 60 and the amendment to 32 and 58.

- 2026-10-10: 762 placed in UI_MODERNISATION "Placed from the owner's list, 2026-10-10" and with the mapnotes agent.

- 2026-10-10: 760 and 761 placed in UI_MODERNISATION "Placed from the owner's list, 2026-10-10" and with the carddate and mapnotes agents.

- 2026-10-10: 759 taken (the audio go) in WORLD_CLASS_PLAN "Audio in the notebook" and 28.5.

- 2026-10-10: 753 to 758 placed (HANDOVER Skills note; CHAT_PLAN decisions 58 and 59, F5, Brief 84; UI_MODERNISATION decision 23 and 13.R; WORLD_CLASS decision 63 and Brief 60).

- 2026-10-10: 752 placed in the retired session briefs Brief 34 (second part) and LEDGER.md Atlas rows.

- 2026-10-10: 751 placed as the retired session briefs Brief 75.

- 2026-10-10: 750 placed in WORLD_CLASS_PLAN 28 and the retired session briefs Briefs 72 to 74.

- 2026-10-10: 748 placed in DOCUMENTS_PLAN 23, the retired session briefs Briefs 69 to
  71 and CHAT_PLAN decision 57; 749 placed in UI_MODERNISATION_PLAN "12z
  Learnability" and the existing programme sections.

- 2026-10-07: 740, 746, 747 (connector arrows on rotated shapes, template
  connectors that do not follow, Reset style) placed in WHITEBOARD_PLAN.md,
  "Placed from INBOX, 2026-10-07".

- 2026-10-05: 596, 608 (board rail and dock, edge auto-pan) placed in
  WHITEBOARD_PLAN.md and 607, 609, 610 (map from the graph, smooth
  branches, node toolbar) in MINDMAP_PLAN.md, "Placed from INBOX,
  2026-10-05 (boardmap-1005)"; the boardmap-1005 agent holds them.
- 2026-10-05: 540, 554, 556, 564, 575 (Atlas motion and form) placed in
  LEDGER.md, "Atlas, placed from INBOX 2026-10-05"; the Atlas
  agent holds them.
- 2026-10-04: 528 (the knowledge graph, better than Obsidian and Notion)
  placed in GRAPH_PLAN.md, "The knowledge graph, 2026-10-04".
- 2026-09-13: 128 placed in DOCUMENTS_PLAN.md.
- 2026-09-13: 162, 159 placed in WORLD_CLASS_PLAN.md.
- 2026-09-13: 165, 164 placed in UI_MODERNISATION_PLAN.md.
- 2026-09-08: dashboard hero preference, New note tile colours, sub-tab
  arrow keys, Files reading, sidebar toggle, mindmap bugs, line numbers,
  docks as one bar, timeline redesign, responsive design, em-dashes,
  paragraphs to popovers, security review: all placed (HANDOVER "flagged
  list") and most built.
