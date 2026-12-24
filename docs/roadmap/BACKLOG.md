# Backlog: the numbered sections

> **The other three:** [ROADMAP.md](../ROADMAP.md) (live work) · [BACKLOG.md](BACKLOG.md) (§1–§29) · [LEDGER.md](LEDGER.md) (every open item outside the plans; licence: AGPL-3.0) · [HISTORY.md](HISTORY.md) (already built).

Split out of `ROADMAP.md`, which had reached 4,500 lines and 47 sections. This file is the **standing backlog**: everything that is still work, numbered as it always was, so every §-reference elsewhere still resolves.

The live list: what to do next, and the two sections of freshly reported work (§35, §36): stays in [ROADMAP.md](../ROADMAP.md). Open items outside the plans are in [LEDGER.md](LEDGER.md); finished work is in [HISTORY.md](HISTORY.md).

> **Audited 2026-12-19 (L-general-560).** All 778 entries were judged against the code and HISTORY: built, duplicate and not-work ones moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with their evidence; every open and owner-or-device entry is a LEDGER row (src "BACKLOG audit 2026-12-19, <id>"), ordered by impact there. The headings stay so every section reference resolves; new work goes to LEDGER, not here.

> **Status, 2026-09-07.** Every UI/UX item in this file (§2 quick wins, §15 Appearance, §16 Sweeping UI quality-of-life, §19 Accessibility, §24 Dashboard, §29b's visual rows, §64's editor chrome) is now governed by [UI_MODERNISATION_PLAN.md](UI_MODERNISATION_PLAN.md), the top priority in ROADMAP.md: do them through its phases, not one by one from here. §6 and §63 are done (kept for their numbers). Everything else stands.

> **Swept against the code, 2026-10-05.** Every open item was checked: built ones are struck with the file and line that proves it, whiteboard, document, graph and harness items point at the plan row that owns them (WHITEBOARD_PLAN, DOCUMENTS_PLAN, GRAPH_PLAN, WORLD_CLASS_PLAN, `scratchpad/audit1005/features.md`), and each item still open carries a one-line **Next:** naming the files, or says it is the owner's call. Line numbers drift; the names beside them do not.

> The rule that governs all of it, unchanged: **check the running app before building anything here.** Three sessions independently rebuilt something that already existed, and an audit of §2 found four of its six "quick wins" done.

## 1. Live log console (started, not finished)

Audited 2026-12-19 (2 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 2. Quick wins

Small, self-contained, each removing a visible annoyance.

Moved to HISTORY.md ("Moved from the plans, 2026-11-11 (backlog-2: BACKLOG §2, Quick wins)"): all six quick wins are done; the section stays so a `§2` in a code comment lands.

---

## 3. Chat page: Chat / Agent / Browse sub-tabs

Audited 2026-12-19 (3 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 4. Library tab: chats, documents, images, archive

Audited 2026-12-19 (4 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 4a. A real whiteboard, not just a bigger sketch

Audited 2026-12-19 (0 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 4b. Templates and base layouts (boards, maps, documents)

~~Asked for 2026-09-13, deferred out of the 0.3.0 PR.~~ **Built** (WHITEBOARD_PLAN decision 25): a board or map template is a board library item of kind `template` (`routes_board_library.py`, `library_ref {id, version}`, `POST` new board from a template), shown in the object library's "Yours"; documents keep their own gallery (`DOC_TEMPLATES`, editable). The record is HISTORY.md, "Moved from the plans, 2026-10-05 (docs hygiene before 0.4.0: BACKLOG)".

## 5. Documents

Audited 2026-12-19 (20 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-822, L-documents-300, L-documents-301, L-documents-302, L-documents-303, L-documents-304, L-documents-305, L-documents-306, L-ui-modernisation-504).

---

## 6. OpenAI-compatible backends: **done**; built: the detail moved to [HISTORY.md](HISTORY.md) ("Retired from the live files, 2026-09-07"), kept for its number

## 7. Desktop packaging

Audited 2026-12-19 (0 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 8. Open bug list

Audited 2026-12-19 (1 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 8b. Web search: two Windows bugs found, and what is left

Audited 2026-12-19 (2 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-678).

---

## 9. The graph: make it a tool, and give it a look

Audited 2026-12-19 (21 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-documents-307, L-general-679, L-general-680, L-general-681, L-graph-114, L-graph-115, L-graph-116, L-graph-117, L-graph-118, L-graph-119, L-graph-120, L-graph-121, L-graph-122, L-graph-123, L-graph-124, L-graph-125).

---

## 10. Timeline tab, and time-aware notes

Audited 2026-12-19 (2 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-timeline-22).

---

## 11. Performance, accuracy and AI efficiency

Audited 2026-12-19 (31 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-823, L-chat-824, L-chat-825, L-general-682, L-general-683, L-mindmap-35, L-mindmap-36, L-mindmap-37, L-ui-modernisation-505, L-ui-modernisation-506).

---

## 12. Does the AI know it is an agent?

Audited 2026-12-19 (5 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 13. Web search effectiveness

Audited 2026-12-19 (13 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-826, L-general-684).

---

## 14. More tools worth adding

Audited 2026-12-19 (6 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-827).

---

## 15. Appearance: more of everything

Audited 2026-12-19 (9 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-685, L-ui-modernisation-507, L-ui-modernisation-508).

---

## 16. Sweeping UI quality-of-life

Audited 2026-12-19 (3 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-686, L-general-687).

---

## 17. Use cases the app can't serve yet

Audited 2026-12-19 (6 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-828, L-general-688).

---

## 18. Agent quality

Audited 2026-12-19 (6 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-829, L-chat-830).

---

## 19. Accessibility audit

Audited 2026-12-19 (6 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-689).

---

## 20. Backend

Audited 2026-12-19 (10 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-690).

---

## 21. Skills: rebuilt; what is left

Audited 2026-12-19 (11 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-831, L-chat-832).

---

## 22. Reported in use, not yet done

Audited 2026-12-19 (16 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-833, L-general-691, L-general-692, L-general-693, L-general-694, L-general-698).

---

## 23. Organisation: manual grouping and multi-category notes

Audited 2026-12-19 (2 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-695, L-general-696).

---

## 24. Dashboard: more widgets, and layout depth

Audited 2026-12-19 (5 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-697, L-general-698).

---

## 25. App control: tray, health checks, and dependency repair

Audited 2026-12-19 (5 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-699, L-general-700).

---

## 26. Data lifecycle: archive, a full wipe, and a real trust page

Audited 2026-12-19 (7 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-701, L-general-702, L-general-703, L-graph-126).

---

## 27. Onboarding and first-run experience

Audited 2026-12-19 (6 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-834, L-general-721).

---

## 28. In-app help: an AI that knows the docs, built as `ai/help_chat.py` and the Guide; the detail is in HISTORY.md, kept for its number

---

## 29. Extensibility ideas, not yet scoped

Audited 2026-12-19 (3 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-835).

---

## 29c. Whiteboard, brainstormed: not yet triaged

Audited 2026-12-19 (8 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 29d. Whiteboard: scoped and next, not brainstormed

Audited 2026-12-19 (4 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 29e. Whiteboard master spec (uploaded, MS Whiteboard/OneNote/draw.io/

Audited 2026-12-19 (11 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-721, L-whiteboard-149).

---

## 29b. Carried out of the §40 audit

Audited 2026-12-19 (6 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 62. Extract notes: from the Writing Room, Documents, and Graph selections

Audited 2026-12-19 (0 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 63. Ship a starter skills library, DONE, this claim was stale; built: the detail moved to [HISTORY.md](HISTORY.md) ("Retired from the live files, 2026-09-07"), kept for its number

## 64. Documents editor: built, moved to HISTORY.md; the slash menu (`editor.js`) and focus mode (`toggleDocFocus`, `#doc-focus-bar`) exist, the rest lives in DOCUMENTS_PLAN.md

## 65. Highlight/web-clip capture

Audited 2026-12-19 (2 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-704, L-general-705).

---

## 75. Voice memos: capture, storage, playback, and a dedicated library page

Audited 2026-12-19 (0 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 76. Keyword-only note filing while the AI is unavailable, flagged for later AI review

Audited 2026-12-19 (0 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 77. Notes-tab pagination and page-aware note links

Audited 2026-12-19 (1 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 78. Whether the backend needs more concurrency than it already has

Audited 2026-12-19 (0 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 79. Linux release packaging: done; macOS still open

Audited 2026-12-19 (0 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## 79b. New items, raised by the §85/§86 audit, not yet triaged

Audited 2026-12-19 (8 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-836, L-chat-837, L-chat-838, L-general-706).

---

## §95: the forward list

Audited 2026-12-19 (13 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-839, L-chat-840, L-chat-841, L-general-707, L-general-708, L-general-721).

---

## §96: Guides, and diagrams the whiteboard can take

Audited 2026-12-19 (20 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-842, L-chat-843, L-chat-844, L-documents-308, L-whiteboard-150, L-whiteboard-151).

---

## §98: reported live during the §90.2 small-screen pass, logged not built

Audited 2026-12-19 (4 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-709).

---

## §99: the lightbox as a showcase, and uploads split by file type

Audited 2026-12-19 (4 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## §101: the knowledge graph should be second nature to the AI, everywhere

Audited 2026-12-19 (2 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-845).

---

## §102: a live competitor read (Kortex, Granola, Mem.ai), audited before logging

Audited 2026-12-19 (12 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-710, L-general-711).

---

## §103, reported live this session, and a batch of feature asks, logged, none built yet

Audited 2026-12-19 (4 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-712, L-whiteboard-152).

---

## §105: Library "All" tab: the create button now follows the filter chip, the rest is scoped not built

Audited 2026-12-19 (3 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-713).

---

## §106: Links, Contents and note References built; §102 items 5 and 6 checked, not built as originally scoped

Audited 2026-12-19 (2 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-graph-127).

---

## §107: a fast live-report round: nav-history contrast, Contents redesign, a bookmark-edit gap, and three items logged not built

Audited 2026-12-19 (12 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-714, L-general-715, L-general-721).

---

## §108: a fast bug-fix round: three real front-end bugs and a batch of small polish

Audited 2026-12-19 (6 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-721).

---

## §109: the measured bug round, the competitor gap list triaged, and what is genuinely still open

Audited 2026-12-19 (10 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-846, L-general-716).

---

## §110: the toolbar round: formatting in Notes, and five more measured bugs

Audited 2026-12-19 (8 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## §111: where this app should go next, grounded in what the code actually does

Audited 2026-12-19 (17 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-717, L-general-718, L-general-719).

---

## §112: the strategic pass: what would make this app hard to compete with

Audited 2026-12-19 (26 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## §116: capability gaps identified in the Fable session

Audited 2026-12-19 (5 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-847, L-general-720, L-general-722, L-whiteboard-153, L-whiteboard-154).

---

## 115. After PR 144: professional use (the owner's stated next block, 2026-09-14)

Audited 2026-12-19: the prose and list entries moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)"); open ones are LEDGER rows. The refinement table stays (tests/test_backlog_status_rows.py pins its rows).

| # | Refinement | Gate |
| --- | --- | --- |
| 1 | ~~Import from Obsidian (a vault folder), a Notion export and Apple Notes (HTML), with links and attachments kept~~ **Built 2026-10-05** (`POST /import/app`, `tests/test_app_import.py`; HISTORY.md, "Moved from the plans, 2026-10-05 (docs hygiene before 0.4.0: BACKLOG)"); open, small: attachments are not copied in and there is no dry-run preview | a round-trip test per format under `tests/` |
| 2 | **Pointer:** `scratchpad/audit1005/features.md` section 7 (footnotes in print FEAT-03, page setup D4). Print and PDF export of a document with its citations as footnotes | `core/docexport.py` test per format; a printed page has no clipped table |
| 3 | ~~Keyboard-complete: every dock action reachable without a mouse, on every tab~~ **Measured 2026-10-05, nothing to fix:** `scratchpad/ui-sweeps/inv1005-keyreach.js` (140 presses, zero unreachable controls); HISTORY.md, "Moved from the plans, 2026-10-05 (docs hygiene before 0.4.0: BACKLOG)" | `scratchpad/ui-sweeps/keys.js` extended to every tab, zero unreachable |
| 4 | ~~WCAG AA: contrast, focus order, names on every control, the phone floor~~ **Built 2026-10-05:** the axe sweep (`axe.js`, run by `all.sh` when axe-core is at `AXE_JS`), 0 findings at 1440 light and dark, one rule at 390; HISTORY.md, "Moved from the plans, 2026-10-05 (docs hygiene before 0.4.0: BACKLOG)" | `contrast.js`, `touch.js` and an axe pass clean in both themes |
| 5 | **Next:** `__main__.py` opens one `webview.create_window` per launch; a second needs a route per document or board and the lock state shared, Windows to verify, so the owner's machine. Multi-window on the desktop: a document or a board in its own window | `__main__.py` opens a second webview on a route; state survives a reload |
| 6 | ~~First-run tour that ends in a first note and a first question~~ **Built 2026-10-05:** `scratchpad/ui-sweeps/inv1005-firstrun.js` times it from an empty data folder (the first question no longer pays the embedding model's cold load); HISTORY.md, "Moved from the plans, 2026-10-05 (docs hygiene before 0.4.0: BACKLOG)" | time to first answer measured in the tour's own test, under two minutes |
| 7 | **Built apart from the timing gate:** `frontend/js/skills.js:1241-1377` and `tag-manager.js:674` (the Notes selection bar), `library.js` `bulkDelete*`/`bulkMove*` (the Library's own). Bulk operations in the Library: select many, tag, move, export, delete, with undo | a 500-row selection completes in under a second, measured |
| 8 | **Built, see `frontend/js/settings-wiring.js` (`renderSavedSearches`, `persistSavedSearches`) and `frontend/js/notes-lazy.js` (`saveCurrentSearch`: the `saved_searches` preference as chips under the Notes filter, `#saved-searches`) and `tests/test_keyword_search.py` (`test_saved_searches_round_trip`).** Saved searches and smart folders (a query as a sidebar entry) | `search/query.py` round-trips every saved query |
| 9 | **Built, see `frontend/index.html:798` (`#note-template-dialog`, DOCUMENTS_PLAN and CHANGELOG 2026-09-24: built-ins editable) and `BUILTIN_TEMPLATES`.** Templates for notes, not only documents and boards | one recipe shared with the document template chooser |
| 10 | **Built 2026-10-05** (HISTORY.md, "backlog-1005"): `POST /backups/bundle` (zip, or a `.mmenc` sealed with a password) and `POST /backups/bundle/restore`, `core/backup_bundle.py`, Settings, Import & export. Encrypted export and import of the whole notebook (one file, one password) | export, wipe, import, diff equals zero in a test |
| 11 | **Built 2026-10-05**, HISTORY.md ("backlog-1005"): `GET /audit/export.csv` and the Activity chip's Export activity. The activity log as an audit trail a professional can hand over (who, what, when, export CSV) | every event kind exported with its fields |
| 12 | Startup and boot under the speed budget on a five-year-old laptop | `boottime.js` numbers in the CHANGELOG per step |
| 13 | The aurora background's residue (INBOX 210): trails on their own layer redrawn from a short position history, then a pass over the bubbles and mesh styles | `pngpixel.py` reads the ground colour where a ribbon passed two seconds earlier |

---

## Placed from INBOX, 2026-10-03 (INBOX 303, music)

Audited 2026-12-19 (1 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-723).

---

## Placed from INBOX, 2026-10-03 (INBOX 213)

Audited 2026-12-19 (1 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## Placed from INBOX, 2026-10-03 (INBOX 266)

Audited 2026-12-19 (1 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-724).

---

## Placed from INBOX, 2026-10-03 (INBOX 397)

Audited 2026-12-19 (1 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-725).

---

## Placed from the owner's list, 2026-10-10

Audited 2026-12-19 (3 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-726).

---

## Placed from Brief 40, 2026-10-10 (research and placement)

Audited 2026-12-19 (5 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-727, L-general-728).

---

## Expert audit, 2026-10-10

Audited 2026-12-19 (1 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-729).

---

## Placed from INBOX, 2026-10-12 (grammar in digest answers)

Audited 2026-12-19 (1 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## Start of the next PR (the owner, 2026-10-12, "log everything I've mentioned")

Audited 2026-12-19 (37 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-848, L-chat-849, L-chat-850, L-general-730, L-general-731, L-general-732, L-general-733, L-general-734, L-general-735, L-general-736, L-general-737, L-ui-modernisation-509, L-ui-modernisation-510, L-ui-modernisation-511, L-whiteboard-155).

---

## The 2026-10-12 sweep: everything said and not done, so nothing is missed

Audited 2026-12-19 (27 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-851, L-chat-852, L-chat-853, L-chat-854, L-chat-855, L-chat-856, L-chat-857, L-chat-858, L-chat-859, L-chat-860, L-chat-861, L-general-738, L-general-739).

---

## Owner's list, 2026-10-13 (one batch, in one place)

Audited 2026-12-19 (12 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-862, L-chat-863).

---

## Placed from INBOX 904 (the owner, 2026-10-17)

Audited 2026-12-19 (5 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-864, L-general-740).

---

## Placed from review, 2026-10-27 (counted answers, `fact_check.keeps`)

Audited 2026-12-19 (3 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-865, L-chat-866, L-chat-867).

---

## Placed from the guide round, 2026-10-27 (INBOX 1414 follow-ups)

Audited 2026-12-19 (4 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-741, L-general-742).

---

## Placed from INBOX, 2026-10-27 (next PR)

Audited 2026-12-19 (4 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-868, L-general-743, L-general-744).

---

## Placed from INBOX, 2026-11-03 (chat; CHAT_PLAN is at its cap)

Audited 2026-12-19 (3 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## Placed from INBOX, 2026-11-03b

Audited 2026-12-19 (11 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-745).

---

## Placed from INBOX, 2026-11-04

Audited 2026-12-19 (4 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-746).

---

## Vector index: sqlite-vec when the notebook outgrows brute force (owner question, 2026-11-11, INBOX 1733)

Audited 2026-12-21: open, owner-call; LEDGER L-general-2034.

Vectors are float32 blobs in the notebook's SQLite file (`EmbeddingRecord`, `search/chunks.py`), compared by numpy on every search. That is fast at today's sizes. When a notebook reaches the hundreds of thousands of notes or chunks (measure search p95 first), add sqlite-vec (MIT or Apache-2.0, a SQLite extension): the index lives in the same file, so backup, restore, the private vault and one lock stay as they are. A separate vector database (Chroma, Qdrant, LanceDB) is not taken: a second store to back up, encrypt and keep in step.

## Contact book (owner idea, 2026-11-11; backlog, "not a necessary feature right now or any time soon")

Audited 2026-12-19 (6 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-869, L-general-747, L-general-748, L-timeline-23).

---

## Morning briefings, scheduled and stored (owner idea, 2026-11-11; backlog, "dont do that in this pr, add it to the backlog")

Audited 2026-12-19 (4 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-870, L-chat-871, L-general-749).

---

## Reminders: details, extraction and importance (owner idea, 2026-11-22; backlog, "add this to the backlog")

Audited 2026-12-19 (3 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-872, L-general-750, L-general-751).

---

## llama.cpp, one click (owner, 2026-11-11; "maybe for later pr at end of backlog")

Audited 2026-12-19 (3 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-873).

---

## World-class plan: the checks that need a real device or a real model (2026-11-12)

Audited 2026-12-19 (77 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-874, L-chat-875, L-chat-876, L-chat-877, L-world-class-1000, L-world-class-1001, L-world-class-1002, L-world-class-1003, L-world-class-1004, L-world-class-1005, L-world-class-1006, L-world-class-1007, L-world-class-1008, L-world-class-1009, L-world-class-1010, L-world-class-1011, L-world-class-1012, L-world-class-1013, L-world-class-1014, L-world-class-1015, L-world-class-1016, L-world-class-1017, L-world-class-1018, L-world-class-1019, L-world-class-1020, L-world-class-1021, L-world-class-1022, L-world-class-1023, L-world-class-1024, L-world-class-1025, L-world-class-1026, L-world-class-1027, L-world-class-1028, L-world-class-1029, L-world-class-959, L-world-class-960, L-world-class-961, L-world-class-962, L-world-class-963, L-world-class-964, L-world-class-965, L-world-class-966, L-world-class-967, L-world-class-968, L-world-class-969, L-world-class-970, L-world-class-971, L-world-class-972, L-world-class-973, L-world-class-974, L-world-class-975, L-world-class-976, L-world-class-977, L-world-class-978, L-world-class-979, L-world-class-980, L-world-class-981, L-world-class-982, L-world-class-983, L-world-class-984, L-world-class-985, L-world-class-986, L-world-class-987, L-world-class-988, L-world-class-989, L-world-class-990, L-world-class-991, L-world-class-992, L-world-class-993, L-world-class-994, L-world-class-995, L-world-class-996, L-world-class-997, L-world-class-998, L-world-class-999).

---

## Device and model checks left from the UI modernisation session (2026-11-12)

Audited 2026-12-19 (5 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-752, L-general-753, L-general-754, L-general-755, L-ui-modernisation-512).

---

## Fable whole-app review (owner-named, 2026-11-10; parked 2026-11-12, L-general-31)

Audited 2026-12-21: done; the owner named Fable 2026-12-20 and the audits are LEDGER rows (HISTORY, L-general-760).

The owner named Fable 5.2 for one task: a read-only review and deep dive of the whole app, in a session of its own. It is parked here, not run, because the UI modernisation session runs at tier `pro` (no Opus or Fable agents; CLAUDE.md standing order 4 and section 8). **Run:** in a fresh `max`-tier session the owner opens for it; the `deep-audit` skill's per-surface agents are the shape, findings to one file under `docs/roadmap/agent-remaining/`, each finding then a LEDGER row.

## In-app browser with MCP tools (IDEAS, parked 2026-11-12, L-ui-modernisation-69)

Audited 2026-12-19 (1 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-878).

---

## Device and owner checks from the mindmap plan (2026-11-12)

Audited 2026-12-19 (7 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-mindmap-38, L-mindmap-39, L-mindmap-40, L-mindmap-41, L-mindmap-42, L-mindmap-43, L-mindmap-44).

---

## Timeline, parked 2026-11-12

Audited 2026-12-19 (8 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-756, L-general-757, L-timeline-24, L-timeline-25, L-timeline-26, L-timeline-27, L-timeline-28, L-timeline-29).

---

## Placed from IDEAS.md, 2026-11-21

Audited 2026-12-19 (15 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-758, L-general-759, L-whiteboard-156).

---

## Owner input from the general rows (2026-11-21)

Audited 2026-12-19 (2 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-760, L-general-761).

---

## Device and owner checks from the chat plan (2026-11-14)

Audited 2026-12-19 (42 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-879, L-chat-880, L-chat-881, L-chat-882, L-chat-883, L-chat-884, L-chat-885, L-chat-886, L-chat-887, L-chat-888, L-chat-889, L-chat-890, L-chat-891, L-chat-892, L-chat-893, L-chat-894, L-chat-895, L-chat-896, L-chat-897, L-chat-898, L-chat-899, L-chat-900, L-chat-901, L-chat-902, L-chat-903, L-chat-904, L-chat-905, L-chat-906, L-chat-907, L-chat-908, L-chat-909, L-chat-910, L-chat-911, L-chat-912, L-chat-913, L-chat-914, L-chat-915, L-chat-916, L-chat-917, L-chat-918, L-general-762).

---

## Whiteboard, parked 2026-11-13

Audited 2026-12-19 (4 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-whiteboard-157, L-whiteboard-158, L-whiteboard-159, L-whiteboard-160).

---

## Whiteboard, parked 2026-11-14

Audited 2026-12-19 (3 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-ui-modernisation-513, L-whiteboard-161).

---

## Placed from IDEAS.md, 2026-11-14

Audited 2026-12-19 (2 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-763).

---

## Lag rows measured and not removable, 2026-11-21

Audited 2026-12-19 (12 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-documents-309, L-general-764, L-general-765, L-general-766, L-graph-128, L-ui-modernisation-514, L-ui-modernisation-515, L-ui-modernisation-516, L-world-class-1030, L-world-class-1031, L-world-class-1032).

---

## Device and owner checks from the UI modernisation plan (2026-11-14)

Audited 2026-12-19 (31 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-919, L-chat-920, L-chat-921, L-chat-922, L-chat-923, L-chat-924, L-chat-925, L-general-767, L-general-768, L-general-769, L-ui-modernisation-517, L-ui-modernisation-518, L-ui-modernisation-519, L-ui-modernisation-520, L-ui-modernisation-521, L-ui-modernisation-522, L-ui-modernisation-523, L-ui-modernisation-524, L-ui-modernisation-525, L-ui-modernisation-526, L-ui-modernisation-527, L-ui-modernisation-528, L-ui-modernisation-529, L-ui-modernisation-530, L-ui-modernisation-531, L-ui-modernisation-532, L-ui-modernisation-533, L-ui-modernisation-534, L-ui-modernisation-535, L-ui-modernisation-536).

---

## Sweeps triaged as real but not fixed, L-world-class-413, 2026-11-21

Audited 2026-12-19 (5 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-world-class-1033, L-world-class-1034, L-world-class-1035, L-world-class-1036, L-world-class-1037).

---

## Sweeps still failing after two measured runs, L-world-class-413, 2026-11-22

Audited 2026-12-19 (3 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-ui-modernisation-537, L-whiteboard-162, L-world-class-1038, L-world-class-1039).

---

## Parked from LEDGER, 2026-11-30

Audited 2026-12-19 (1 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; nothing in it is open.

---

## Placed from IDEAS.md, 2026-11-30

Audited 2026-12-19 (6 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-chat-926).

---

## Blocked hardware, parked 2026-11-30

Audited 2026-12-19 (5 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-770, L-general-771, L-general-772, L-ui-modernisation-538, L-world-class-1040).

---

## Blocked hardware, parked 2026-12-06

Audited 2026-12-19 (10 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-773, L-general-774, L-general-775, L-general-776, L-general-777, L-general-778, L-ui-modernisation-539, L-ui-modernisation-540, L-ui-modernisation-541).

---

## Parked from LEDGER, 2026-12-06

Audited 2026-12-19 (1 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-general-779).

---

## Parked from LEDGER, 2026-12-12

Audited 2026-12-19 (1 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-ui-modernisation-542).

---

## Parked from LEDGER, 2026-12-13

Audited 2026-12-19 (2 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-documents-310, L-general-780).

---

## Asked for by the owner, 2026-12-13

Audited 2026-12-19 (2 entries): the body moved to HISTORY.md ("Moved from the plans, 2026-12-19 (BACKLOG audit)") with each entry's verdict; open ones are LEDGER rows (L-ui-modernisation-543).

---
