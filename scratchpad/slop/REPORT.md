# What reads as machine-written junk, and how much should go (L-general-6364, audit half)

2026-12-26, on `claude/w-slop-1226`. Nothing was deleted or changed: this list is for the owner to decide from.

**In short**

- The app itself holds very little dead code: about 210 lines that nothing uses and about 480 that are copies or needless
  steps, out of 880,000 lines of Python, page scripts and styles.
- The bulk is around the app: old one-off measuring scripts (about 17,000 lines), tests that only check that some
  words stand in a file (about 3,800 lines, strict count), and notes in the code about how it used to be (about 900 lines
  that are safe to drop, 3,700 more that need reading one by one).
- Popular "looks made by AI" signs (gradients, glass, glow, endless motion, filler words) were searched for. Nearly every
  one here has a job. None is proposed for removal; five are listed as questions of taste.

"True rate" is how often a hit was really the thing named, from hits picked at random and read by hand (at least 20, or
all of them when fewer exist). "Should go" is an estimate from that rate, not a count. Counts come from the two scripts.

## 1. Safe: nobody could notice

| # | Pattern | Where | Count | Lines | True rate (read) | Should go | Risk | How a removal is checked |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Measuring script that nothing runs, for a finished report | scratchpad | 149 | 22,282 | 80% (20) | about 17,000 | low | its finding is in CHANGELOG; no plan or brief names it |
| 2 | Test that only looks for words in the source | tests | 789 | 4,988 | 77% (22) | about 3,800 | medium | break the feature by hand: does another test fail? |
| 3 | Same helper pasted into many test files | tests | 229 | 1,909 | 90% (20) | about 1,500 | low | the same tests pass, same number collected |
| 4 | Sentence of 20+ words said twice in the docs | history files | 758 | 1,142 | 95% (22) | about 1,000 | none | doc lints; the first copy stays |
| 5 | Comment that only says "moved out of X" | everywhere | 654 | 914 | 85% (part of 6) | about 800 | none | code without comments is the same before and after |
| 6 | Other comment telling the past ("used to", "reported as") | everywhere | 1,624 | 3,744 | 86% (22) | about 1,000 | low | read each: many hold the reason a trap is avoided |
| 7 | Same function written twice | page scripts | 33 | 230 | 85% (20) | about 150 | low | page tests, live drive of each panel |
| 8 | Same function written twice | src | 15 | 119 | 93% (all) | about 90 | low | tests of both callers |
| 9 | Function that only calls another with the same values | src, scripts | 72 | 218 | 80% (34) | about 140 | low | search by name in html, routes, plugins, tests |
| 10 | Function only the tests call | src | 22 | 157 | 77% (all) | about 110 | low | search by name; its test goes with it |
| 11 | Same test twice | tests | 15 | 126 | 73% (all) | 109 | none | the first copy still runs |
| 12 | Same exact source words checked by 2+ tests | tests | 199 | 199 | 90% (20) | about 170 | low | one test keeps the check |
| 13 | Style block pasted (7+ settings the same) | styles | 13 | 168 | 100% (all) | about 100 | medium | computed styles equal before and after, both themes |
| 14 | Style for a name nothing uses, unused animation, doubled or empty rule | styles | 41 | 104 | 90% (all) | about 90 | low | live crawl plus search for names built from parts |
| 15 | Value worked out and never read | page scripts | 14 | 31 | 79% (all) | about 12 | none | `node --check`, that panel's tests |

Row 2 is the strict count (every check in the test is "these words are in this file"). The repo's own wider count
(`scripts/source_text_tests.py`) is 8,292 of 37,546 test functions, 76,503 of 317,768 test lines, 976 files of nothing
else. That is the largest pile, and each needs a test of what the app does before it goes, so it is work, not a sweep.
Row 1: `scratchpad/cleanup_inventory.py` marks every file KEEP because some plan or brief names it. The names go first.

## 2. A person would see this change (taste, no removal proposed)

| Pattern | Count | Has a job (read) | Question for the owner |
| --- | --- | --- | --- |
| Endless motion | 37 | nearly all: loading, recording, typing (20) | Should the emblem's breathing stop? `frontend/css/03-dashboard-widgets.css:3014` |
| Floating emblem | same rule set | off under reduced motion | Should it lift? `frontend/css/03-dashboard-widgets.css:3030` |
| Coloured side stripe | 8 | all 8 | Keep? `frontend/css/05-sidebars-themes.css:1279`, `frontend/css/06-timeline-dialogs.css:998` |
| Card that rises under the pointer | 1 | a choice card | Keep? `frontend/css/06-timeline-dialogs.css:3290` |
| Glass (blur) | 79 | menus, bars, overlays; many are the off switch (20) | None: the owner asked for glass |
| Gradients | 138 | palettes, fades, veils (20) | None |
| Glow | 19 | focus and chosen rings (all 19) | None |

## 3. Looked for and left alone

- **Marks such as "INBOX 402" in comments:** about 23,500 comments. The mark is real, the sentence round it is useful, so
  no whole line goes. Stripping them all touches almost every file for no gain.
- **One long function cut into Part1, Part2** to pass the size lint: 27 functions, 3,203 lines, all true. It is a rewrite,
  not a removal (0 lines go), in the board's pointer code, where a slip is felt. Best done when that code is next open.
- **`typeof x === "function"` for things always loaded:** 74 lines, true in the app. Every one of those files is also named
  in a test that runs scripts alone in Node, where the guard may be needed. Leave.
- **"Is this element there?" checks for fixed elements:** 221, no line saved. Leave.
- **Copies in database migrations:** 10. They must stay as they were run.
- **Dropped, under 70% true:** comments that restate the line (5 of 22 true), comments longer than their code (nearly all give
  a real reason), tests that assert nothing (1 of 8), near-same tests that could be one table, filler words (0 on screen,
  2 in docs), all decoration checks.
- **Found none:** code after a return, checks that cannot fail, style variables nobody reads.

## 4. Five real examples each

1. `scratchpad/ui-sweeps/graphfirst10.js:1`, `scratchpad/ui-sweeps/pills.js:1`, `scratchpad/ui-sweeps/spellwide.js:1`,
   `scratchpad/ui-sweeps/wbstickylook.js:1`, `scratchpad/ui-sweeps/quickmanage.js:1`. False: `scratchpad/ui-sweeps/smoke.js:1`
   says to run it at every merge.
2. `tests/test_library_board_card.py:20`, `tests/test_server_down_banner.py:67`, `tests/test_companion_rest_w14.py:202`,
   `tests/test_graph_audit_1222.py:96`, `tests/test_toast_lift_no_layout_421.py:21`. False: `tests/test_workflow_pins.py:37`.
3. `tests/test_reevaluate_private.py:15` (one of 39), `tests/test_wb_zoom_frame_reads_144.py:15` (of 13),
   `tests/test_composer_audit1221_rank.py:18` (of 7), `tests/test_note_properties_kg4.py:160` (of 5),
   `tests/test_private_spaces.py:27` (of 4).
4. `docs/roadmap/HISTORY.md:9119` repeats 217, `docs/roadmap/history/2026-11.md:7508` repeats 4468, the same file 7732
   repeats 4474, `docs/roadmap/history/2026-09.md:32194` repeats 32051, `docs/roadmap/UI_MODERNISATION_PLAN.md:1093` repeats
   `docs/roadmap/CHAT_PLAN.md:1691`.
5. `src/tessellate/ai/help_topics_more_gaps.py:1`, `src/tessellate/core/overlay/engine_spells.py:1`,
   `frontend/js/documents-check-ai.js:1`, `frontend/js/settings-data.js:688`, `frontend/js/shortcut-run.js:1`.
6. `tests/test_doc_dock.py:147`, `frontend/js/sketch-colour.js:1`, `frontend/js/documents-instruments.js:482`,
   `frontend/css/07-whiteboard-misc.css:15941`, `frontend/js/spaces-find.js:467`. Worth keeping, it explains a trap:
   `src/tessellate/core/privacy_http.py:17`.
7. `frontend/js/print-lists.js:12`, `frontend/js/statistics.js:28`, `frontend/js/promises-view.js:31` (all copies of
   `frontend/js/clock-panel.js:48`), `frontend/js/diagram-builder.js:22`, `frontend/js/sync-folder.js:10`.
8. `src/tessellate/ai/janitor.py:1044` and `extractor.py:128`, `websearch.py:77` and `webclip.py:71`, `entry/capture.py:60` and
   `routes_documents.py:371`, `core/paths.py:19` and `database_manager.py:30`, `usage.py:44` and `sync_state.py:48`.
9. `src/tessellate/ai/composer_quote.py:250`, `src/tessellate/core/ocr.py:484`, `src/tessellate/ai/taxonomy.py:105`,
   `src/tessellate/api/routes_entries_relations.py:515`, `frontend/js/whiteboard-pointer.js:172`. False, a named reader:
   `src/tessellate/core/actor.py:12`.
10. `src/tessellate/ai/taxonomy.py:317`, `src/tessellate/entry/manager.py:267`, `src/tessellate/search/engine.py:1722`,
    `src/tessellate/ai/openai_client.py:370`, `src/tessellate/core/events.py:621`.
11. `tests/test_vscode_extension_routes.py:33`, 48, 60 and 65 (all four stand in `test_vscode_extension_editors.py`),
    `tests/test_launcher_update_settings.py:242`, `tests/test_entry_indexes.py:101`, `tests/test_insights_api.py:236`,
    `tests/test_companion_state_1463.py:109`. False: `tests/test_draft_links.py:34` tests the other direction.
12. `tests/test_wb_route_more.py:101`, `tests/test_diagram_panel.py:67`, `tests/test_private_chat_ui.py:67`,
    `tests/test_note_surface.py:173`, `tests/test_density_height.py:68`.
13. `frontend/css/04-chat-dock-appearance.css:2312` and 2483, `frontend/css/05-sidebars-themes.css:2370`,
    `frontend/css/06-timeline-dialogs.css:1493`, `frontend/css/appearance-panel-lazy.css:168`.
14. `frontend/css/07-whiteboard-misc.css:1255`, 7244 and 7673, `frontend/css/characters-lazy.css:2616` (one of 23 animations),
    `frontend/css/03-dashboard-widgets.css:3247`. Ask first: `.pop-card`, `frontend/css/popup-anatomy-lazy.css:78`, is unused,
    but `docs/DESIGN.md` offers it as a recipe and a test asks for it.
15. `frontend/js/search.js:387`, `frontend/js/diagram-canvas.js:100`, `frontend/js/run-debug.js:701`,
    `frontend/js/settings-data.js:492`, `frontend/js/avatars-act.js:675`. The call on the right often has to stay.

One thing that may be a missing piece, not junk: `reassert`, which puts the desktop companion's window back on top
(`src/tessellate/core/overlay/host.py:225`, `x11.py:428`), has no caller. Decide whether it should be called first.

## 5. The order to remove them in

1. Rows 11, 4 and 5: exact repeats and "moved out of" notes. No behaviour is involved.
2. Rows 15, 14, 10: dead bits of the app, one commit per file family, `.pop-card` and `reassert` asked first.
3. Row 1: take the names out of plans and briefs, then delete in batches of about 40 with the inventory script.
4. Rows 3, 8, 7, 9: one shared copy each, tests of every caller run.
5. Rows 12 and 13, then row 6 by hand while a file is open for other work.
6. Row 2 last, feature by feature, each with a test of what the app does.

## 6. What this could not prove

- The live check walked seven tabs, settings and open menus. Boards, documents, picture reading and some late-loading parts were
  not opened, so "never seen" supports rows 13 and 14 and does not prove them.
- True rates come from about 20 hits each, so read them as "roughly", give or take 15 points.
- One route has a last word that no script, test or doc says: `GET /documents/{id}/export.txt`. Someone's own tool may call it.

## 7. Where the patterns came from, and how to run this again

Opened and read: anaconda.com/blog/deslopping-ai-code, builder.io/blog/de-slop-ai-generated-codebase, arxiv.org/abs/2603.27249,
en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing, dev.to/radpdx (14 patterns), the pixelslop 0.3.8 pattern list on
cdn.jsdelivr.net. From search results only: arxiv 2410.10628, 2305.00418 and 2506.14297 (test smells), devclass.com 2025-02-20 (a
vendor's count of copied code, disputed). Nothing about this project was sent to any of them.

    .venv/bin/python scratchpad/slop/audit.py py.jsonl
    node --expose-internals scratchpad/slop/audit.js js.jsonl
    python scratchpad/slop/sample.py py.jsonl js.jsonl [-p history-in-comment -n 20]
