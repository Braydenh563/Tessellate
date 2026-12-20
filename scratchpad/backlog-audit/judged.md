# BACKLOG audit 2026-12-19: the judges' verdicts on all 778 entries (open and owner or device rows are LEDGER rows; src names the id)

## Chunk 1

| id | verdict | area | plan | impact | effort | title | evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BL-1-1 | built | - | - | - | - | - | frontend/js/chat.js:104-117 (copy helper: clipboard API, execCommand, dialog fallback) |
| BL-1-2 | built | - | - | - | - | - | HISTORY.md "Moved from the plans, 2026-11-22 (BACKLOG size cap)"; ids logs-bundle and logs-dropped in Settings, Logs |
| BL-3-1 | built | - | - | - | - | - | frontend/index.html:3469 (#chat-mode-seg, Ask mode is the plain grounded chat) |
| BL-3-2 | built | - | - | - | - | - | #chat-plan and #chat-stop (index.html:3426); Settings, Tools allowed list (tools-allowed-group) and run budget (run-budget-tokens, run-budget-seconds) |
| BL-3-3 | built | - | - | - | - | - | #web-panel (index.html:3598), openWebReader frontend/js/web-panel.js:341, webResultMark frontend/js/web-results.js:22 |
| BL-4-1 | built | - | - | - | - | - | frontend/js/attachment-actions.js; routes_files.py:108 ATTACHMENT_SUFFIXES |
| BL-4-2 | built | - | - | - | - | - | frontend/js/whiteboard.js, routes_whiteboard.py exist; rest tracked in WHITEBOARD_PLAN |
| BL-4-3 | built | - | - | - | - | - | src/tessellate/core/database.py:689 (archived_at) |
| BL-4-4 | built | - | - | - | - | - | frontend/js/library.js; renderLibraryDocuments frontend/js/library-docs-images.js:188 |
| BL-5-1 | built | - | - | - | - | - | renderDocOutline documents-commands.js:482; renderDocStats documents-instruments.js:492 |
| BL-5-2 | built | - | - | - | - | - | expandNoteIntoDocument frontend/js/documents.js:81 |
| BL-5-3 | built | - | - | - | - | - | promptDocWordGoal documents-instruments.js:525 |
| BL-5-4 | open | documents | documents | 3 | M | Document AI bar that answers questions about the document without proposing an edit, with its own thread | Edit half built (doc-ai-panel index.html:5983, #doc-ai-instruction); the conversational ask exists only for code documents (#doc-assist-question index.html:5853); DOCUMENTS_PLAN INBOX 409 row is closed (design kept) |
| BL-5-5 | open | chat-ai | chat | 2 | L | Blind A and B model comparison with votes, reveal, per-column settings and grouped sample prompts | Bench exists (ai/bench.py, frontend/js/model-bench.js:140) but no side by side vote UI (grep Vote A in frontend/js empty) |
| BL-5-6 | not-work | - | - | - | - | - | Standing owner instruction (2026-10-19); the specific composer gaps it lists sit in the chat plan rows, no concrete item left here |
| BL-5-7 | not-work | - | - | - | - | - | Standing owner instruction (composer, companions, Atlas); its tail fragment is the doc chat bar in BL-5-4 |
| BL-5-8 | built | - | - | - | - | - | library-docs-images.js:188 renderLibraryDocuments |
| BL-5-9 | built | - | - | - | - | - | DocumentLink core/database_models_more.py:71; document_links routes |
| BL-5-10 | built | - | - | - | - | - | DocumentRevision core/database_models_more.py:320; #doc-history-dialog |
| BL-5-11 | open | documents | documents | 1 | L | Per-language autocorrect lists and non-English grammar rules for documents | French, German, Spanish spelling packs built (tests/test_spell_packs_1111.py); grammar stays English and autocorrect lists per language are not built (own text) |
| BL-5-12 | needs-owner-or-device | shell-settings | ui-modernisation | 2 | M | Laptop chrome at 1093x614: fit the sub-tabs and status bar so four whole note cards show | Owner call on what the bar may lose; L-world-class-95 is not an open LEDGER row; two measured attempts in the entry |
| BL-5-13 | open | performance | documents | 2 | M | Cold first document open under 200 ms by laying out the Documents surface while idle | Measured 240 ms median; L-world-class-40 is not an open LEDGER row (grep LEDGER.md empty) |
| BL-5-14 | duplicate | - | - | - | - | - | Same work as BL-5-4 (the conversational document chat bar) |
| BL-5-15 | open | documents | documents | 3 | S | Note editor attach path that imports a file as a document and links it to the note in one click | POST /documents/import exists (routes_documents.py:489); grep documents/import in attachment-actions.js and note-edit-panels.js is empty |
| BL-5-16 | built | - | - | - | - | - | Sub-pages: documents.parent_id (routes_documents.py:81, :254) and frontend/js/documents-subpages.js; wiki links, slash menu, backlinks, transclusion per entry text |
| BL-5-17 | built | - | - | - | - | - | routes_graph.py:537 _add_document_nodes; routes_timeline.py KINDS includes document |
| BL-5-18 | needs-owner-or-device | documents | documents | 2 | S | Check writing desk Stop against a real model (server log shows cancel) | Needs scratchpad/llama-dev.sh serve; L-documents-94 not an open LEDGER row |
| BL-5-19 | needs-owner-or-device | documents | documents | 1 | M | Add a block to a 40-block flowchart in one task under 50 ms | Blocked on Mermaid incremental layout (upstream), owner parked 2026-11-21; L-documents-112 not open |
| BL-5-20 | needs-owner-or-device | documents | documents | 1 | M | Diagram pan p95 under 16 ms on a quiet machine | Owner parked 2026-11-21; needs a quiet box at 1440 and 4x CPU; L-documents-102 not open |
| BL-8-1 | built | - | - | - | - | - | ai/janitor.py:89 SHORT_NOTE_MIN_NEIGHBOUR = 0.72 |
| BL-8b-1 | open | tests-ci | general | 2 | S | Offline test of vendored JS version stamps against a pinned advisory list, with a VERSION.txt for mammoth | Python half built: .github/workflows/dependency-audit.yml, tests/test_dependency_audit.py; vendored half stated open in the workflow header |
| BL-8b-2 | not-work | - | - | - | - | - | Pointer line to section 13 |
| BL-9-1 | built | - | - | - | - | - | #graph-layout options Tree and Radial (index.html:4271-4272) |
| BL-9-2 | built | - | - | - | - | - | routes_graph.py:1360 graph_local |
| BL-9-3 | built | - | - | - | - | - | layoutTreemap frontend/js/graph-layout.js:278 and Treemap option (index.html:4275); sunburst not drawn, area-as-weight met |
| BL-9-4 | built | - | - | - | - | - | Arc option index.html:4273 |
| BL-9-5 | open | graph | graph | 2 | M | Adjacency matrix layout in the graph layout picker | Layout list has no matrix (index.html:4270-4276) |
| BL-9-6 | open | graph | graph | 2 | M | Timeline graph layout: left to right by date with links as arcs | Not in layout list (index.html:4270-4276) |
| BL-9-7 | open | graph | graph | 1 | L | Subway map layout with orthogonal edge routing | Not in layout list |
| BL-9-8 | open | graph | graph | 1 | M | Galaxy skin: notes as stars sized by access count over the existing layout | Only the force shape named galaxy exists (graph-forces-worker.js:293), not an access-count skin |
| BL-9-9 | open | graph | graph | 1 | M | Sea chart skin with a parchment palette token pair | No such skin in frontend/js/graph*.js |
| BL-9-10 | not-work | - | - | - | - | - | Rationale line: force stays the default |
| BL-9-11 | needs-owner-or-device | chat-ai | general | 2 | S | Time 8 utility calls with thinking on and off on Ollama with a Qwen3 model | Needs a machine with Ollama; L-general-16 not an open LEDGER row |
| BL-9-12 | needs-owner-or-device | chat-ai | general | 2 | S | Run Test my models on an Ollama 3B twice and record the tools task score | Needs real Ollama; ai/bench.py exists |
| BL-9-13 | needs-owner-or-device | chat-ai | graph | 2 | S | Run entity extraction evals on a real 3B model and record recall and junk names | Needs pytest -m evals with scratchpad/llama-dev.sh serve |
| BL-9-14 | needs-owner-or-device | performance | graph | 1 | S | Count the board compositor layers at rest on a real GPU | GPU only; L-graph-6 not open in LEDGER |
| BL-9-15 | needs-owner-or-device | graph | graph | 1 | S | Owner looks at shots/tess-pair.png for tessellation side by side | Owner's eyes; L-graph-12 not open in LEDGER |
| BL-9-16 | needs-owner-or-device | performance | general | 2 | M | Measure notes scroll paint on a real GPU before changing it | Hardware row; software raster results in entry |
| BL-9-17 | needs-owner-or-device | performance | graph | 2 | M | Measure graph first draw and wheel-zoom layer flush on a real GPU | Hardware row; gcTickSnaps graph-canvas-motion.js:536 built |
| BL-9-18 | needs-owner-or-device | graph | graph | 2 | S | Owner hand checks: drag feel, Close in meaning with a real embedding model, hover frame at 2,000 notes on a GPU | Owner's device; automated part in graph-handchecks.js |
| BL-9-19 | needs-owner-or-device | documents | graph | 2 | S | Check a model polish for Compose into a draft cites every source note | Needs a real model |
| BL-9-20 | needs-owner-or-device | documents | documents | 2 | S | Judge the writing desk drafts of the five kinds with a real model | Needs scratchpad/llama-dev.sh serve and reading drafts |
| BL-9-21 | needs-owner-or-device | graph | graph | 2 | S | Check map of meaning clusters on real embeddings | Needs a notebook embedded by the real model |
| BL-10-1 | open | timeline | timeline | 3 | L | Calendar events: a Reminder kind, event tools, a form control and timeline bands | No events table or add_event tool (grep src empty); routes_timeline.py:18 says so |
| BL-10-2 | built | - | - | - | - | - | timelineScaleChoice frontend/js/timeline.js:439 |
| BL-11-1 | not-work | - | - | - | - | - | Measured finding, owner text says not worth its cost yet (at most 8 percent of selector time); no build |
| BL-11-2 | open | search | general | 2 | M | Offline general thesaurus for find by meaning | ai/related_terms.py:28 says a general thesaurus is BACKLOG; L-general-180 not open |
| BL-11-3 | not-work | - | - | - | - | - | Finding: cost sits in CodeMirror's own span path; upstream, nothing to build |
| BL-11-4 | open | performance | ui-modernisation | 2 | M | Settings pane switches under 50 ms via one checkVisibility helper replacing offsetParent checks | Two failed attempts and the blocker named in entry (settings-wiring.js:579, settings-find.js:297); L-world-class-622 not open |
| BL-11-5 | not-work | - | - | - | - | - | Rationale (why Headroom is not adopted) |
| BL-11-6 | not-work | - | - | - | - | - | Rationale (why Headroom is not adopted) |
| BL-11-7 | not-work | - | - | - | - | - | Rationale heading, measurement text is cut |
| BL-11-8 | built | - | - | - | - | - | ai/agent_turn.py:99 (clock rounded to the minute) |
| BL-11-9 | built | - | - | - | - | - | ai/librarian.py:372 MAX_NOTE_CHARS = 900 |
| BL-11-10 | built | - | - | - | - | - | ai/presets.py |
| BL-11-11 | built | - | - | - | - | - | ai/sampling.py, ai/model_cards.py |
| BL-11-12 | needs-owner-or-device | companions | ui-modernisation | 1 | S | Cut the companion's pointer-pass restyle further, which changes what the owner sees | Owner call (slower gaze or held morph); L-ui-modernisation-367 closed |
| BL-11-13 | open | performance | mindmap | 2 | M | Trace the map's first pan step with the companion on and cut the spike | Measured 52 to 77 ms vs 32 to 36 ms off; L-mindmap-24 not open |
| BL-11-14 | open | performance | mindmap | 2 | M | Map pick-up at 500 topics under 50 ms: trace recalc and hit tests on the first move | Measured 72 to 92 ms after two attempts; L-mindmap-26 not open |
| BL-11-15 | open | performance | mindmap | 2 | M | Linked branch drop at 500 topics under 75 ms: trace native restyle and paint | Measured 72 to 103 ms; L-mindmap-25 not open |
| BL-11-16 | built | - | - | - | - | - | ai/task_routing.py:3 (opt-in pick_model_by_task) and Settings pref-pick-model-by-task; manual half openFeatureModelSheet feature-model-sheet.js:10 |
| BL-11-17 | built | - | - | - | - | - | ai/bench.py; runModelBench frontend/js/model-bench.js:140; Settings, Models bench-box |
| BL-11-18 | needs-owner-or-device | chat-ai | chat | 2 | S | Verify prompt prefix reuse: compare prompt_eval_count round 2 against round 1 on a real model | Needs a real model; keep_alive 30m set (ollama_client.py:307) |
| BL-11-19 | built | - | - | - | - | - | ai/agent_policy.py:343 TOOL_RESULT_BUDGET_CHARS; agent.py:375 |
| BL-11-20 | built | - | - | - | - | - | search/engine.py:1040 (RRF fusion comment), hybrid retrieval in search/engine.py |
| BL-11-21 | open | search | chat | 2 | M | Re-rank the fused top 20 with a utility-model scoring call behind a Settings switch | Only re-rank comments in search/engine.py:1556; no re-ranker found |
| BL-11-22 | built | - | - | - | - | - | ai/embeddings.py:288 EMBED_BATCH = 16 |
| BL-11-23 | built | - | - | - | - | - | frontend/js/chat.js context meter; #chat-context-pop-why index.html:3053 |
| BL-11-24 | built | - | - | - | - | - | tests/eval/golden.py (thirty asks scoring tool choice and cited notes), tests/eval/scoring.py, pytest -m evals |
| BL-11-25 | open | chat-ai | chat | 2 | M | Do not re-send retrieved notes and whole prior answers on follow-up turns that need no new retrieval | No evidence of follow-up skipping in ai/librarian.py or ai/agent_turn.py |
| BL-11-26 | duplicate | - | - | - | - | - | Same work as BL-11-25 (trim per-turn prompt resends) |
| BL-11-27 | duplicate | - | - | - | - | - | Same work as BL-11-25 (TOOL_RESULT_BUDGET_CHARS is 24,000, agent_policy.py:343; lower it with the other trims) |
| BL-11-28 | duplicate | - | - | - | - | - | Same check as BL-11-18 (prefix reuse); prompt size already cut by COMPACT_TOOLS_GUIDE agent_policy.py:467 |
| BL-11-29 | built | - | - | - | - | - | api/app.py:1138 _LazyRouters |
| BL-11-30 | duplicate | - | - | - | - | - | Same work as BL-5-12 (laptop fold, owner call) |
| BL-11-31 | needs-owner-or-device | security-privacy | general | 2 | L | Pip extras with --require-hashes: owner decides if per-platform lock files are worth it | Parked as cost over benefit; EXTRA_BOUNDS and pinned model hashes built (core/extras.py); L-world-class-691 not open |
| BL-12-1 | built | - | - | - | - | - | ai/agent_policy.py:360 TOOLS_GUIDE ("Taking several turns is normal and expected") |
| BL-12-2 | built | - | - | - | - | - | TOOLS_GUIDE names list_skills, save_skill, run_skill (agent_policy.py:360) |
| BL-12-3 | built | - | - | - | - | - | agent.py:227 what_to_do field; TOOLS_GUIDE tells the model to follow it |
| BL-12-4 | built | - | - | - | - | - | TOOLS_GUIDE web search sentence agent_policy.py:419-423 (read_url); same as BL-13-2 |
| BL-12-5 | built | - | - | - | - | - | TOOLS_GUIDE "The user can already see which tools you ran" agent_policy.py:425 |
| BL-13-1 | open | search | general | 2 | M | Web search query expansion: rule-based variants fused by URL | search/websearch.py:364 search_web takes one query; no variant code |
| BL-13-2 | built | - | - | - | - | - | agent_policy.py:419 |
| BL-13-3 | built | - | - | - | - | - | agent_policy.py:990 _tool_sources |
| BL-13-4 | built | - | - | - | - | - | search/websearch.py:96 _CACHE, :121 _cache_get |
| BL-13-5 | built | - | - | - | - | - | websearch.py:303-312 (default auto prefers SearXNG when running) |
| BL-13-6 | built | - | - | - | - | - | websearch.py:331 answered_by |
| BL-13-7 | built | - | - | - | - | - | frontend/js/web-results.js:22 webResultMark |
| BL-13-8 | built | - | - | - | - | - | frontend/js/web-panel.js:341 openWebReader |
| BL-13-9 | built | - | - | - | - | - | search/websearch.py:69-101 (reasons for rate-limit and engine-down) |
| BL-13-10 | needs-owner-or-device | chat-ai | chat | 2 | M | Eval cases for when the agent should call web_search, scored on a real model | Needs pytest -m evals with a served model; tests/eval has no such cases |
| BL-13-11 | built | - | - | - | - | - | search/searxng_settings.py; tests/test_searxng_install.py |
| BL-13-12 | built | - | - | - | - | - | HISTORY.md (docker bind fix) per entry; core/netbind.py |
| BL-13-13 | built | - | - | - | - | - | #websearch-help in Settings, Web search; tests/test_websearch_privacy_copy.py |
| BL-14-1 | open | chat-ai | chat | 2 | M | Add the missing agent tools: delete_reminder, export_notes and the event tools | grep src/tessellate/ai/tools finds no delete_reminder, export_notes, add_event or list_events tool (delete_reminder exists only as an act in ai/commands.py:1357) |
| BL-14-2 | not-work | - | - | - | - | - | Implementation note (execute_tool files writes as ai:tool) |
| BL-14-3 | not-work | - | - | - | - | - | Implementation note on undo through /chat/tools/execute |
| BL-14-4 | not-work | - | - | - | - | - | Implementation note for the move_notes space reuse |
| BL-14-5 | duplicate | - | - | - | - | - | Same work as BL-10-1 (events as a Reminder kind plus tools) |
| BL-14-6 | duplicate | - | - | - | - | - | Same work as BL-10-1 (deferred build; UI first, then tools) |
| BL-15-1 | open | shell-settings | ui-modernisation | 2 | M | Per-surface font choice (UI, note body, code) | Atkinson Hyperlegible built (settings.html:2025 value readable); per-surface pair not in 00-tokens-shell.css |
| BL-15-2 | built | - | - | - | - | - | #zoom-slider, #fontsize-seg, #read-leading, #read-measure in Settings, Appearance |
| BL-15-3 | open | shell-settings | ui-modernisation | 1 | M | Per-surface accent colours | Palette builder built (#harmony-base settings.html:1978), look import and export built; per-surface accents not found |
| BL-15-4 | built | - | - | - | - | - | #theme-surprise and #look-surprise ids; seeded mix per entry |
| BL-15-5 | built | - | - | - | - | - | frontend/js/settings-looks.js:312 applySavedTheme |
| BL-15-6 | built | - | - | - | - | - | previewTheme frontend/js/settings-controls-maintenance.js:207 |
| BL-15-7 | built | - | - | - | - | - | Struck as done (section 8, HISTORY.md); no open work in the entry |
| BL-15-8 | built | - | - | - | - | - | tests/test_companion_acts_l178.py:54-56 (IN_THE_HANG is empty, desk frames arrived) |
| BL-15-9 | open | companions | general | 1 | S | Hold the desk Mind's rare acts to within 4 hours of the table in the seeded twelve hours | tests/test_companion_weights_1108.py has no per-act count check (grep facepalm empty) |
| BL-16-1 | built | - | - | - | - | - | chat-order.js:45 sortConversations; CHAT_GROUPS (folder, day, week) chat-order.js:18 |
| BL-16-2 | open | dashboard | general | 1 | S | Add the missing dashboard quick-access buttons | Audit done per entry; no list of which are missing found, check against the dashboard |
| BL-16-3 | needs-owner-or-device | desktop-packaging | general | 2 | M | Windows check of the desktop companion overlay (click-through, DPI, no focus steal) and decide a global capture hotkey | Companion and overlay O1 to O4 built (HISTORY 2026-10-31, 2026-11-04); O5 is an owner check and a hotkey needs a new dependency (owner call) |
| BL-17-1 | built | - | - | - | - | - | frontend/js/meetings.js:12 (action items each a reminder on demand, summarise, record); entry/meetings.py |
| BL-17-2 | built | - | - | - | - | - | frontend/js/note-cards.js (from the web badge); selection.js Save with its source |
| BL-17-3 | needs-owner-or-device | notes | general | 2 | L | Owner decides whether tasks (sub-tasks, projects, someday) become a feature | Entry says a decision for the owner, not a build |
| BL-17-4 | open | notes | chat | 2 | L | Spaced-repetition review queue over notes | Quiz and flashcards in chat exist (README, ai/composer_study.py) but no due-date review queue; entry says nothing found |
| BL-17-5 | built | - | - | - | - | - | routes_entries.py:673 GET /entries/{id}/export.md |
| BL-17-6 | built | - | - | - | - | - | api/routes_auth_lan.py (lan-access), core/netbind.py; sync itself is design only in WORLD_CLASS_PLAN |
| BL-18-1 | built | - | - | - | - | - | make_plan tool (ai/agent_turn.py:412) |
| BL-18-2 | built | - | - | - | - | - | #chat-stop |
| BL-18-3 | built | - | - | - | - | - | agent.py:227 what_to_do; _RECOVERY_HINTS imported agent_guards.py:24 |
| BL-18-4 | built | - | - | - | - | - | agent_policy.py:1273 unsupported_claims; :262 CLAIM_RETRY_NUDGE |
| BL-18-5 | open | harness | chat | 2 | M | Opt-in fallback endpoints for chat and agent turns on listed retryable statuses | grep fallback_endpoints in src is empty |
| BL-18-6 | needs-owner-or-device | harness | chat | 2 | L | Owner decides whether the agent may drive the screen, with its own cancel and audit story | Entry says a decision for the owner; tool registry route built |
| BL-19-1 | built | - | - | - | - | - | frontend/js/settings-wiring.js:924 activeOverlay |
| BL-19-2 | built | - | - | - | - | - | Struck as done; touch sweep scratchpad/ui-sweeps/touch.js named in WORLD_CLASS_PLAN gate |
| BL-19-3 | built | - | - | - | - | - | scratchpad/ui-sweeps/contrast.js, contrastui.js; scripts/gate.sh --sweeps |
| BL-19-4 | open | accessibility | general | 3 | M | Announce dynamic regions to screen readers through the live region beyond the graph | announce and #live-region exist; entry says most of the app announces nothing; a real screen reader check is still owner-side |
| BL-19-5 | built | - | - | - | - | - | frontend/css/02-chat-graph.css reduced-motion blanket; tests/test_motion_recipes.py |
| BL-19-6 | built | - | - | - | - | - | HISTORY.md "The Settings modal at phone width"; UI_MODERNISATION_PLAN Phase 11 |
| BL-20-1 | not-work | - | - | - | - | - | Decided 2026-10-11 (data-1011): not built |
| BL-20-2 | built | - | - | - | - | - | core/database_manager.py:146 _ensure_alembic_baseline; migrations/ |
| BL-20-3 | built | - | - | - | - | - | core/config.py:224 session_idle_ttl_minutes = 720 |
| BL-20-4 | built | - | - | - | - | - | core/security.py:350 OriginCheckMiddleware |
| BL-20-5 | built | - | - | - | - | - | core/database_manager.py:283 PRAGMA journal_mode=WAL |
| BL-20-6 | not-work | - | - | - | - | - | Checked finding: nothing blocks the request thread, nothing to build |
| BL-20-7 | built | - | - | - | - | - | core/deps.py:105 refuse_multiple_workers |
| BL-20-8 | built | - | - | - | - | - | routes_entries.py:385-476 (ENTRIES_PAGE_SIZE, X-Total-Count) |
| BL-20-9 | built | - | - | - | - | - | ai/ollama_client.py request timeout and routes_chat.py outer except, per entry; keep_alive at ollama_client.py:307 |
| BL-20-10 | needs-owner-or-device | harness | general | 2 | S | Check that an interrupted Ollama model pull resumes on the next pull | Needs a real Ollama; re-index half safe by design per entry |
| BL-21-1 | built | - | - | - | - | - | Settings, Skills #skill-prompt; ai/skills.py |
| BL-21-2 | built | - | - | - | - | - | #skill-steps; ai/skill_runner.py; ai/skill_scan.py |
| BL-21-3 | built | - | - | - | - | - | #skill-tool-list, skill allowlist in ai/skills.py |
| BL-21-4 | built | - | - | - | - | - | #skill-inputs; ai/skills.py |
| BL-21-5 | built | - | - | - | - | - | ai/skill_runner.py:19 ("One turn per step") |
| BL-21-6 | built | - | - | - | - | - | ai/skill_runner.py:185 (ok is False for a run that stopped early), :283 stopped_reason |
| BL-21-7 | built | - | - | - | - | - | undoSkillRun frontend/js/note-history.js:349; changeRow What changed list |
| BL-21-8 | built | - | - | - | - | - | ai/skills.py:938 BUILTIN_SKILLS with steps, tools and inputs |
| BL-21-9 | open | chat-ai | chat | 2 | M | Run again on a finished skill run over a different note scope | Only step re-run in answer-kit.js:313; no Run again on a skill run header (grep skills.js empty) |
| BL-21-10 | open | import-export-backup | chat | 2 | M | Silent event-triggered snapshot before a bulk skill run, kept for a short window | Whole-run Undo built (undoSkillRun note-history.js:349); the snapshot half is not found |
| BL-21-11 | duplicate | - | - | - | - | - | Same work as BL-14-1 (delete_reminder tool) |
| BL-22-1 | built | - | - | - | - | - | agent_policy.py:1065 _change_note_id and siblings |
| BL-22-2 | built | - | - | - | - | - | HISTORY.md (Magic Add timezone fix, ai/when.py) |
| BL-22-3 | built | - | - | - | - | - | chat-tasks.js:170 renderTaskHistory |
| BL-22-4 | needs-owner-or-device | chat-ai | chat | 2 | S | Read prompt composition logs from a real three-turn agent chat before trimming | Needs a real model (scratchpad/llama-dev.sh serve) |
| BL-22-5 | built | - | - | - | - | - | HISTORY.md "Moved from the plans, 2026-11-22 (BACKLOG built bullets)"; save_skill tool named in TOOLS_GUIDE |
| BL-22-6 | built | - | - | - | - | - | The gaps it named are now built: #font-seg readable, #read-leading, look-export and look-import, previewTheme |
| BL-22-7 | needs-owner-or-device | chat-ai | general | 2 | S | Owner decides whether an optional browser-impersonating extra may read bot-walled sites | New dependency is an owner call; named wall already built |
| BL-22-8 | built | - | - | - | - | - | openConversation rebuilds stats line per entry text; chat meta persisted |
| BL-22-9 | built | - | - | - | - | - | renderInlineMarkdown frontend/js/notes-list.js:956 |
| BL-22-10 | built | - | - | - | - | - | #dash-hero frontend/index.html:1465 |
| BL-22-11 | built | - | - | - | - | - | Chat box is a growing textarea (index.html chat input) per entry; struck |
| BL-22-12 | built | - | - | - | - | - | frontend/js/note-cards.js:283 LONG_NOTE_CHARS |
| BL-22-13 | built | - | - | - | - | - | Struck done; cause fixed per section 8b, searxng_manager install output (#searxng-output) |
| BL-22-14 | needs-owner-or-device | shell-settings | general | 2 | M | Owner input list of 19 items (stutter report, examples, calls, Windows checks) | Every item names owner input or a Windows check; none is an LEDGER row (grep sample empty) |
| BL-22-15 | needs-owner-or-device | tests-ci | general | 2 | M | Device or real model checks list of 12 items | Every item names a real model, Windows or touch device |
| BL-22-16 | open | tests-ci | general | 2 | L | Sixty-four named tests and sweeps to confirm still open, each its own small check | Sampled twelve against LEDGER.md and INBOX.md, none present; entry says confirm which are still open first (split when triaged) |
| BL-23-1 | open | filing | general | 3 | L | Multi-category notes: entry_categories join table and janitor rule for two matching centroids | grep core/database for entry_categories empty |
| BL-23-2 | open | notes | general | 2 | M | Collections: hand-made groups with a join table and no AI | No collections table in core/database.py |
| BL-24-1 | built | - | - | - | - | - | dashboard-cards.js:674 renderCategoriesWidget |
| BL-24-2 | built | - | - | - | - | - | dashboard-activity.js:601 renderPaceWidget |
| BL-24-3 | built | - | - | - | - | - | dashboard-focus.js:29 renderRandomNoteWidget; dash-orphans.js:4 |
| BL-24-4 | open | dashboard | general | 2 | M | Forgotten connections widget: one background suggestion of two distant related notes | ai/facts.py:112 JUDGED_KINDS has no connection kind; renderNightWidget dash-night.js:197 shows other findings |
| BL-24-5 | open | dashboard | general | 1 | S | Audit which dashboard widgets render markdown before adding more | No audit found; dash widgets strip markers per BL-22-9 |
| BL-25-1 | open | shell-settings | general | 2 | S | Add SearXNG verdict to the doctor and health rows | core/doctor.py rows cover python, disk, notes, port, model, search model, other devices; renderHealthBlock settings-health.js:79; no SearXNG row |
| BL-25-2 | open | shell-settings | general | 2 | S | Repair buttons beside doctor verdicts: Start SearXNG, pull the model again, re-index | Doctor rows carry fix text only (settings-controls-maintenance.js:17-21) |
| BL-25-3 | built | - | - | - | - | - | routes_tasks.py:889 POST /shutdown |
| BL-25-4 | built | - | - | - | - | - | Settings #pref-update-channel-main, #pref-update-beta, #update-channel-help |
| BL-25-5 | built | - | - | - | - | - | #pref-show-console, #desktop-console-row in Settings, About; HISTORY "Dev view / User view console mode" |
| BL-26-1 | built | - | - | - | - | - | database.py:689 archived_at |
| BL-26-2 | needs-owner-or-device | import-export-backup | general | 3 | M | Delete everything control with password and typed word, if the owner wants it | Entry says owner decides; no DELETE /notebook found in routes_backups.py |
| BL-26-3 | built | - | - | - | - | - | Settings, About, Health storage-bar and storage-legend ids; GET /storage extras_bytes (data-1011) |
| BL-26-4 | open | security-privacy | general | 2 | S | One your-data head line in Settings, Privacy linking Export and the wipe | Where your data went built (egress); no assembled page found |
| BL-26-5 | needs-owner-or-device | security-privacy | general | 2 | M | Opt-in auto-archive rule for notes untouched for a year, if the owner wants it | Entry says owner decides; grep auto_archive_days empty |
| BL-26-6 | not-work | - | - | - | - | - | Measured and decided 2026-10-11 (data-1011): not built |

Counts per verdict (195 rows, no splits): built 105, open 38, needs-owner-or-device 29, duplicate 8, not-work 15.

Could not decide with certainty (best verdict is in the table):
- BL-22-16: a bundle of 64 sub-checks; I sampled 12 against LEDGER and INBOX (none present) and marked it open as one row. It should be split when someone triages the 64.
- BL-16-2: dashboard quick-links "that are missing" names none; marked open, impact 1.
- BL-5-6 and BL-5-7: standing owner instructions; marked not-work, the concrete composer gaps live in chat plan rows I did not map one by one.
- BL-22-10, BL-22-11, BL-19-2, BL-20-9: struck and plausible; one anchor each found, not every sub-claim checked.
- Every L- pointer in this chunk (L-world-class-95, -40, -622, -320, -691, -844, L-documents-94, -102, -112, L-general-16, -34, -180, L-graph-1, -2, -6, -12, L-mindmap-24 to -26, L-timeline-21, L-ui-modernisation-367, -467) is absent from LEDGER.md, so I treated these entries as not owned: open, or needs-owner-or-device where they need a GPU, a real model or the owner.
- BL-5-12 and BL-11-30 (laptop fold): owner call; BL-11-30 kept as a duplicate of BL-5-12.
- BL-14-1: the "six named tools" are not named in the entry; I took them to be delete_reminder, export_notes and the event tools.

## Chunk 2

| id | verdict | area | plan | impact | effort | title | evidence |
|---|---|---|---|---|---|---|---|
| BL-26-7 | open | graph | graph | 3 | S | Add a write-a-document button to graph and list selection bars | Skill built HISTORY.md:6840; no button in frontend/js |
| BL-27-1 | built | - | - | - | - | - | onboarding.js slides and first-run.js:300; HISTORY onboarding blocks |
| BL-27-2 | built | - | - | - | - | - | onboarding.js slides and first-run.js:300; HISTORY onboarding blocks |
| BL-27-3 | built | - | - | - | - | - | onboarding.js slides and first-run.js:300; HISTORY onboarding blocks |
| BL-27-4 | built | - | - | - | - | - | onboarding.js graph slide; exact slide string not found by grep |
| BL-27-5 | built | - | - | - | - | - | onboarding.js slides and first-run.js:300; HISTORY onboarding blocks |
| BL-27-6 | open | chat-ai | chat | 2 | M | Suggest a default model from the model bench on first run | model-bench.js and ai/bench.py built; onboarding.js has no suggestion |
| BL-29-1 | needs-owner-or-device | harness | chat | 3 | L | Decide the trust model for consuming external MCP servers | routes_mcp.py and mcp_server.py expose only |
| BL-29-2 | built | - | - | - | - | - | ai/tools/chats.py:132 _search_chat_history; search/index.py:758 chat source |
| BL-29-3 | built | - | - | - | - | - | ai/tools/chats.py:132 _search_chat_history; search/index.py:758 chat source |
| BL-29c-1 | built | - | - | - | - | - | HISTORY.md Moved from the plans 2026-10-27 (mermaid) line 3641; frontend/js/documents-mermaid.js; mermaid-frame.js |
| BL-29c-2 | built | - | - | - | - | - | HISTORY.md Moved from the plans 2026-10-27 (mermaid) line 3641; frontend/js/documents-mermaid.js; mermaid-frame.js |
| BL-29c-3 | built | - | - | - | - | - | HISTORY.md Moved from the plans 2026-10-27 (mermaid) line 3641; frontend/js/documents-mermaid.js; mermaid-frame.js |
| BL-29c-4 | built | - | - | - | - | - | HISTORY.md Moved from the plans 2026-10-27 (mermaid) line 3641; frontend/js/documents-mermaid.js; mermaid-frame.js |
| BL-29c-5 | built | - | - | - | - | - | HISTORY.md Moved from the plans 2026-10-27 (mermaid) line 3641; frontend/js/documents-mermaid.js; mermaid-frame.js |
| BL-29c-6 | not-work | - | - | - | - | - | decided out in the plan |
| BL-29c-7 | built | - | - | - | - | - | HISTORY.md Moved from the plans 2026-10-27 (mermaid) line 3641; frontend/js/documents-mermaid.js; mermaid-frame.js |
| BL-29c-8 | built | - | - | - | - | - | HISTORY.md Moved from the plans 2026-10-27 (mermaid) line 3641; frontend/js/documents-mermaid.js; mermaid-frame.js |
| BL-29d-1 | built | - | - | - | - | - | frontend/js/diagram-embed.js:685 headExport; diagram-builder.js; HISTORY.md:2112 dgai-1110 |
| BL-29d-2 | built | - | - | - | - | - | frontend/js/diagram-embed.js:685 headExport; diagram-builder.js; HISTORY.md:2112 dgai-1110 |
| BL-29d-3 | built | - | - | - | - | - | frontend/js/diagram-embed.js:685 headExport; diagram-builder.js; HISTORY.md:2112 dgai-1110 |
| BL-29d-4 | built | - | - | - | - | - | frontend/js/diagram-embed.js:685 headExport; diagram-builder.js; HISTORY.md:2112 dgai-1110 |
| BL-29e-1 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-29e-2 | built | - | - | - | - | - | whiteboard-interchange.js:595 wbImportMermaid; whiteboard-convert.js:107; whiteboard-library-layers.js; WHITEBOARD_PLAN.md:1244-1245 |
| BL-29e-3 | built | - | - | - | - | - | whiteboard card text rendering; no renderMarkdown hit in whiteboard-render.js so weakly verified |
| BL-29e-4 | built | - | - | - | - | - | whiteboard-interchange.js:595 wbImportMermaid; whiteboard-convert.js:107; whiteboard-library-layers.js; WHITEBOARD_PLAN.md:1244-1245 |
| BL-29e-5 | built | - | - | - | - | - | whiteboard-interchange.js:595 wbImportMermaid; whiteboard-convert.js:107; whiteboard-library-layers.js; WHITEBOARD_PLAN.md:1244-1245 |
| BL-29e-6 | built | - | - | - | - | - | whiteboard-interchange.js:595 wbImportMermaid; whiteboard-convert.js:107; whiteboard-library-layers.js; WHITEBOARD_PLAN.md:1244-1245 |
| BL-29e-7 | built | - | - | - | - | - | whiteboard-interchange.js:595 wbImportMermaid; whiteboard-convert.js:107; whiteboard-library-layers.js; WHITEBOARD_PLAN.md:1244-1245 |
| BL-29e-8 | built | - | - | - | - | - | whiteboard-interchange.js:595 wbImportMermaid; whiteboard-convert.js:107; whiteboard-library-layers.js; WHITEBOARD_PLAN.md:1244-1245 |
| BL-29e-9 | open | whiteboard | whiteboard | 2 | M | Index board text semantically and let generate_diagram extend a board | ai/tools/whiteboard.py:331 no embedding index over text boxes |
| BL-29e-10 | built | - | - | - | - | - | whiteboard-interchange.js:595 wbImportMermaid; whiteboard-convert.js:107; whiteboard-library-layers.js; WHITEBOARD_PLAN.md:1244-1245 |
| BL-29e-11 | built | - | - | - | - | - | whiteboard-interchange.js:595 wbImportMermaid; whiteboard-convert.js:107; whiteboard-library-layers.js; WHITEBOARD_PLAN.md:1244-1245 |
| BL-29b-1 | built | - | - | - | - | - | HISTORY.md:55469 a30a-1102 diagram model; ai/diagram_ask.py |
| BL-29b-2 | built | - | - | - | - | - | HISTORY.md:55469 a30a-1102 diagram model; ai/diagram_ask.py |
| BL-29b-3 | built | - | - | - | - | - | HISTORY.md:55469 a30a-1102 diagram model; ai/diagram_ask.py |
| BL-29b-4 | built | - | - | - | - | - | HISTORY.md:55469 a30a-1102 diagram model; ai/diagram_ask.py |
| BL-29b-5 | built | - | - | - | - | - | HISTORY.md:55469 a30a-1102 diagram model; ai/diagram_ask.py |
| BL-29b-6 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-65-1 | open | notes | general | 2 | S | Add a paste-a-highlight box with source URL and title | source_url only in clip.js selection.js entry-card.js |
| BL-65-2 | needs-owner-or-device | import-export-backup | general | 2 | M | Decide the re-import rule for Readwise and Kindle highlights | owner call |
| BL-77-1 | built | - | - | - | - | - | ai/notebook_stats.py; ai/grounding.py |
| BL-79b-1 | needs-owner-or-device | chat-ai | chat | 1 | M | Decide the memory policy once a year of real data exists | needs real data |
| BL-79b-2 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-79b-3 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-79b-4 | needs-owner-or-device | search | chat | 2 | M | Decide whether documents get embedded for search | owner decision |
| BL-79b-5 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-79b-6 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-79b-7 | needs-owner-or-device | performance | general | 1 | M | Decide compression and archival of old items | owner decision |
| BL-79b-8 | open | chat-ai | chat | 2 | M | Recall past chats by meaning, also outside agent mode | chats.py:132 is keyword search in agent mode only |
| BL-95-1 | built | - | - | - | - | - | ai/openai_client.py /props n_ctx |
| BL-95-2 | open | harness | chat | 3 | M | Offer tool-free mode after two tool-path failures | ollama_client.py:827 _tools_path_is_broken; no offer event |
| BL-95-3 | built | - | - | - | - | - | chat context meter; tooltip strings not found by grep, weakly verified |
| BL-95-4 | open | search | chat | 3 | M | Rerank the top results with the utility model | search/engine.py only comments |
| BL-95-5 | built | - | - | - | - | - | search/index.py:758 conversations registered as chat source |
| BL-95-6 | built | - | - | - | - | - | ai/tools/chats.py:132 _search_chat_history; search/index.py:758 chat source |
| BL-95-7 | needs-owner-or-device | import-export-backup | general | 2 | L | Decide whether email-in fits the offline-first rule | owner decision |
| BL-95-8 | open | notes | general | 3 | M | Add a one-tap record-a-thought tile that transcribes and files | no tile found |
| BL-95-9 | open | harness | chat | 3 | M | Add an agent dry-run mode | no dry-run code found |
| BL-95-10 | built | - | - | - | - | - | undoSkillRun only an app.js:1742 lazy-module mention, weakly verified |
| BL-95-11 | built | - | - | - | - | - | core/media_gc.py:94 and :174 find_orphaned_media; ai/autonomous.py clean_orphaned_board_cards |
| BL-95-12 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-95-13 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-96-1 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-96-2 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-96-3 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-96-4 | open | chat-ai | chat | 3 | L | Add a Guides feature for long-lived guided material | no Guide class in core/database.py |
| BL-96-5 | duplicate | - | - | - | - | - | duplicate of BL-96-4 |
| BL-96-6 | duplicate | - | - | - | - | - | duplicate of BL-96-4 |
| BL-96-7 | duplicate | - | - | - | - | - | duplicate of BL-96-4 |
| BL-96-8 | built | - | - | - | - | - | whiteboard-interchange.js:595,:697; ai/tools/whiteboard.py:161 board_outline; ai/diagram_ask.py |
| BL-96-9 | built | - | - | - | - | - | whiteboard-interchange.js:595,:697; ai/tools/whiteboard.py:161 board_outline; ai/diagram_ask.py |
| BL-96-10 | built | - | - | - | - | - | whiteboard-interchange.js:595,:697; ai/tools/whiteboard.py:161 board_outline; ai/diagram_ask.py |
| BL-96-11 | built | - | - | - | - | - | whiteboard-interchange.js:595,:697; ai/tools/whiteboard.py:161 board_outline; ai/diagram_ask.py |
| BL-96-12 | open | chat-ai | chat | 2 | M | Route agent diagrams through a Mermaid verifier before the board | ai/diagram_ask.py checked is the composer path only |
| BL-96-13 | open | documents | documents | 2 | M | Add figure menu actions to chat and document diagrams | no chat figure menu found; diagram-embed.js:685 has export only |
| BL-96-14 | open | whiteboard | whiteboard | 1 | S | Import Mermaid timelines onto boards as frames | sequence import built at whiteboard-interchange.js:697; no timeline |
| BL-96-15 | duplicate | - | - | - | - | - | duplicate of BL-96-8 |
| BL-96-16 | built | - | - | - | - | - | whiteboard-interchange.js:595,:697; ai/tools/whiteboard.py:161 board_outline; ai/diagram_ask.py |
| BL-96-17 | open | whiteboard | whiteboard | 2 | M | Exchange mind maps with Mermaid mindmap and copy a frame as Mermaid | whiteboard-export.js:1293 whole board only |
| BL-96-18 | built | - | - | - | - | - | whiteboard-interchange.js:595,:697; ai/tools/whiteboard.py:161 board_outline; ai/diagram_ask.py |
| BL-96-19 | open | chat-ai | chat | 2 | M | Add a render_mermaid check tool for the agent | no such tool in ai/tools |
| BL-96-20 | built | - | - | - | - | - | whiteboard-interchange.js:595,:697; ai/tools/whiteboard.py:161 board_outline; ai/diagram_ask.py |
| BL-98-1 | built | - | - | - | - | - | routes_library.py:661 _highlights; tests/test_highlights_collection.py |
| BL-98-2 | built | - | - | - | - | - | markdown.js:885 linkCard |
| BL-98-3 | built | - | - | - | - | - | lightbox-read.js:299,:385,:404 |
| BL-98-4 | needs-owner-or-device | notes | general | 2 | M | Decide whether a meeting becomes a first-class item kind | owner decision |
| BL-99-1 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-99-2 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-99-3 | built | - | - | - | - | - | ai/diarize.py; tests/test_diarize_1111.py |
| BL-99-4 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-101-1 | built | - | - | - | - | - | ai/grounding.py; ai/notebook_stats.py |
| BL-101-2 | open | chat-ai | chat | 2 | L | Add tiered notebook-level AI memory | no tiered memory code |
| BL-102-1 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-102-2 | built | - | - | - | - | - | routes_meetings.py:234 summarise_meeting; ai/meeting_summary.py |
| BL-102-3 | open | notes | general | 3 | M | Merge bullets typed during a recording with the transcript | entry/meetings.py has no merge |
| BL-102-4 | built | - | - | - | - | - | routes_meetings.py:234 summarise_meeting; ai/meeting_summary.py |
| BL-102-5 | built | - | - | - | - | - | routes_meetings.py; entry/meetings.py; routes_properties.py:134 /note-types |
| BL-102-6 | built | - | - | - | - | - | routes_meetings.py; entry/meetings.py; routes_properties.py:134 /note-types |
| BL-102-7 | needs-owner-or-device | desktop-packaging | general | 2 | M | Add an always-on-top quick capture window from the tray | __main__.py:1532 _tray_new_note; needs Windows |
| BL-102-8 | built | - | - | - | - | - | routes_meetings.py; entry/meetings.py; routes_properties.py:134 /note-types |
| BL-102-9 | built | - | - | - | - | - | routes_meetings.py; entry/meetings.py; routes_properties.py:134 /note-types |
| BL-102-10 | built | - | - | - | - | - | routes_properties.py:134; tag-manager.js |
| BL-102-11 | built | - | - | - | - | - | capture-ask-more.js scheduleCaptureTagSuggestions; POST /entries/suggest-tags |
| BL-102-12 | duplicate | - | - | - | - | - | duplicate of BL-26-7 |
| BL--103-reported-li-1 | not-work | - | - | - | - | - | reported observation, no build item |
| BL--103-reported-li-2 | not-work | - | - | - | - | - | reported observation, no build item |
| BL--103-reported-li-3 | needs-owner-or-device | notes | general | 2 | S | Define what edit meeting means and build it | owner clarification |
| BL--103-reported-li-4 | open | whiteboard | whiteboard | 1 | M | Let a connector end sit at any point along an edge | whiteboard-connectors.js:236 wbNearestAnchor snaps to 8 anchors |
| BL-105-1 | built | - | - | - | - | - | onboarding.js:270; routes_files.py:108 ATTACHMENT_SUFFIXES; /files/gallery :344 |
| BL-105-2 | built | - | - | - | - | - | onboarding.js:270; routes_files.py:108 ATTACHMENT_SUFFIXES; /files/gallery :344 |
| BL-105-3 | open | notes | general | 2 | S | Type a note straight into the Library create picker | no text field in the picker |
| BL-106-1 | duplicate | - | - | - | - | - | duplicate of BL-102-7 |
| BL-106-2 | open | graph | graph | 1 | S | Mark graph nodes that have references | no mark found |
| BL-107-1 | built | - | - | - | - | - | routes_webclip.py:170; edit-conflict.js; tag-manager.js; categories-panel.js; routes_tags.py:76 |
| BL-107-2 | built | - | - | - | - | - | routes_webclip.py:170; edit-conflict.js; tag-manager.js; categories-panel.js; routes_tags.py:76 |
| BL-107-3 | built | - | - | - | - | - | bookmark form; weakly verified |
| BL-107-4 | built | - | - | - | - | - | routes_webclip.py:170; edit-conflict.js; tag-manager.js; categories-panel.js; routes_tags.py:76 |
| BL-107-5 | built | - | - | - | - | - | routes_webclip.py:170; edit-conflict.js; tag-manager.js; categories-panel.js; routes_tags.py:76 |
| BL-107-6 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-107-7 | built | - | - | - | - | - | routes_webclip.py:170; edit-conflict.js; tag-manager.js; categories-panel.js; routes_tags.py:76 |
| BL-107-8 | built | - | - | - | - | - | routes_webclip.py:170; edit-conflict.js; tag-manager.js; categories-panel.js; routes_tags.py:76 |
| BL-107-9 | built | - | - | - | - | - | routes_webclip.py:170; edit-conflict.js; tag-manager.js; categories-panel.js; routes_tags.py:76 |
| BL-107-10 | needs-owner-or-device | shell-settings | general | 2 | S | Reproduce and fix the reported layout fault | needs repro and screenshot |
| BL-107-11 | needs-owner-or-device | shell-settings | general | 2 | S | Reproduce and fix the second reported layout fault | needs repro and screenshot |
| BL-107-12 | built | - | - | - | - | - | routes_webclip.py:170; edit-conflict.js; tag-manager.js; categories-panel.js; routes_tags.py:76 |
| BL-108-1 | built | - | - | - | - | - | 02-chat-graph.css:2484-2521 nav-history-menu; 01-forms-settings.css:2540; library-lazy.css:6139 |
| BL-108-2 | built | - | - | - | - | - | help toggles reveal-targets.js; weakly verified |
| BL-108-3 | built | - | - | - | - | - | 02-chat-graph.css:2484-2521 nav-history-menu; 01-forms-settings.css:2540; library-lazy.css:6139 |
| BL-108-4 | built | - | - | - | - | - | 02-chat-graph.css:2484-2521 nav-history-menu; 01-forms-settings.css:2540; library-lazy.css:6139 |
| BL-108-5 | built | - | - | - | - | - | 02-chat-graph.css:2484-2521 nav-history-menu; 01-forms-settings.css:2540; library-lazy.css:6139 |
| BL-108-6 | built | - | - | - | - | - | 02-chat-graph.css:2484-2521 nav-history-menu; 01-forms-settings.css:2540; library-lazy.css:6139 |
| BL-109-1 | open | import-export-backup | general | 2 | M | Copy attachments on Notion, Evernote and Obsidian import | app_import.py:534 preview built; :320 en-media becomes [attachment] |
| BL-109-2 | duplicate | - | - | - | - | - | duplicate of BL-102-6 |
| BL-109-3 | duplicate | - | - | - | - | - | duplicate of BL-102-10 |
| BL-109-4 | duplicate | - | - | - | - | - | duplicate of BL-102-3 |
| BL-109-5 | duplicate | - | - | - | - | - | duplicate of BL-26-7 |
| BL-109-6 | duplicate | - | - | - | - | - | duplicate of BL-102-11 |
| BL-109-7 | built | - | - | - | - | - | dashboard-activity.js:90; routes_night.py renderNightWidget |
| BL-109-8 | built | - | - | - | - | - | dashboard-activity.js:90; routes_night.py renderNightWidget |
| BL-109-9 | built | - | - | - | - | - | search.js:482-529 results grouped by kind or category |
| BL-109-10 | open | chat-ai | chat | 3 | M | Add per-note pinned AI context | no pinned_context code; BACKLOG built claim not in HISTORY |
| BL-110-1 | built | - | - | - | - | - | CSS fixes in frontend/css; fix reports |
| BL-110-2 | built | - | - | - | - | - | CSS fixes in frontend/css; fix reports |
| BL-110-3 | built | - | - | - | - | - | CSS fixes in frontend/css; fix reports |
| BL-110-4 | built | - | - | - | - | - | CSS fixes in frontend/css; fix reports |
| BL-110-5 | built | - | - | - | - | - | tests/test_asset_cache_busting.py |
| BL-110-6 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-110-7 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-110-8 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-111-1 | open | performance | general | 3 | M | Window the notes list for 5000 or more notes | notes-list.js:1937 paginate; renderIncrementally chunks only |
| BL-111-2 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-111-3 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-111-4 | built | - | - | - | - | - | dashboard.js:799 dash-name-nudge; routes_backups.py:85,:155; capture-ask.js:174 |
| BL-111-5 | duplicate | - | - | - | - | - | duplicate of BL-109-1 |
| BL-111-6 | built | - | - | - | - | - | dashboard.js:799 dash-name-nudge; routes_backups.py:85,:155; capture-ask.js:174 |
| BL-111-7 | duplicate | - | - | - | - | - | duplicate of BL-109-8 |
| BL-111-8 | built | - | - | - | - | - | dashboard.js:799 dash-name-nudge; routes_backups.py:85,:155; capture-ask.js:174 |
| BL-111-9 | duplicate | - | - | - | - | - | duplicate of BL-102-6 |
| BL-111-10 | built | - | - | - | - | - | dashboard.js:799 dash-name-nudge; routes_backups.py:85,:155; capture-ask.js:174 |
| BL-111-11 | built | - | - | - | - | - | shortcut-sheet.js:77 openShortcuts |
| BL-111-12 | duplicate | - | - | - | - | - | duplicate of BL-109-10 |
| BL-111-13 | duplicate | - | - | - | - | - | duplicate of BL-102-10 |
| BL-111-14 | built | - | - | - | - | - | dashboard.js:799 dash-name-nudge; routes_backups.py:85,:155; capture-ask.js:174 |
| BL-111-15 | needs-owner-or-device | shell-settings | general | 2 | S | Settle the open owner decision on this item | owner decision |
| BL-111-16 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-111-17 | needs-owner-or-device | shell-settings | general | 2 | S | Settle the second open owner decision on this item | owner decision |
| BL-112-1 | built | - | - | - | - | - | onboarding.js:167; routes_backups.py:85; dashboard.js:799; HISTORY blocks |
| BL-112-2 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-112-3 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-112-4 | duplicate | - | - | - | - | - | duplicate of BL-109-1 |
| BL-112-5 | built | - | - | - | - | - | onboarding.js:167; routes_backups.py:85; dashboard.js:799; HISTORY blocks |
| BL-112-6 | duplicate | - | - | - | - | - | duplicate of BL-111-6 |
| BL-112-7 | built | - | - | - | - | - | onboarding.js:167; routes_backups.py:85; dashboard.js:799; HISTORY blocks |
| BL-112-8 | duplicate | - | - | - | - | - | duplicate of BL-111-8 |
| BL-112-9 | duplicate | - | - | - | - | - | duplicate of BL-102-6 |
| BL-112-10 | duplicate | - | - | - | - | - | duplicate of BL-111-11 |
| BL-112-11 | duplicate | - | - | - | - | - | duplicate of BL-109-10 |
| BL-112-12 | duplicate | - | - | - | - | - | duplicate of BL-109-8 |
| BL-112-13 | duplicate | - | - | - | - | - | duplicate of BL-111-14 |
| BL-112-14 | duplicate | - | - | - | - | - | duplicate of BL-111-1 |
| BL-112-15 | duplicate | - | - | - | - | - | duplicate of BL-95-11 |
| BL-112-16 | duplicate | - | - | - | - | - | duplicate of BL-111-4 |
| BL-112-17 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-112-18 | built | - | - | - | - | - | onboarding.js:167; routes_backups.py:85; dashboard.js:799; HISTORY blocks |
| BL-112-19 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-112-20 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-112-21 | built | - | - | - | - | - | onboarding.js:167; routes_backups.py:85; dashboard.js:799; HISTORY blocks |
| BL-112-22 | built | - | - | - | - | - | onboarding.js:167; routes_backups.py:85; dashboard.js:799; HISTORY blocks |
| BL-112-23 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-112-24 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-112-25 | not-work | - | - | - | - | - | rationale, decision record or observation, no build item |
| BL-112-26 | duplicate | - | - | - | - | - | duplicate of BL-111-17 |
| BL-116-1 | needs-owner-or-device | tests-ci | general | 3 | M | Run the real-model evals and record the results | needs a machine with a model: pytest -m evals |
| BL-116-2.a | open | whiteboard | whiteboard | 2 | M | Reject palm touches on the board by pointerType | no pointerType palm check in whiteboard JS |
| BL-116-2.b | open | whiteboard | whiteboard | 2 | M | Add AI board actions: summarise a frame, stickies to mind map, explain a link | not found in whiteboard-commands.js |

Counts: built 96, duplicate 28, needs-owner-or-device 14, not-work 33, open 25

Could not decide (best verdict given in the table):
- BL-27-4, BL-29e-3, BL-95-3, BL-95-10, BL-108-2, BL-107-3: marked built by claim, strings not found by grep.
- BL-109-10: BACKLOG says built 2026-10-05, no code or HISTORY entry found, judged open.
- BL-107-10, BL-107-11, BL-111-15, BL-111-17: titles are generic because the entry needs a repro or an owner call.

## Chunk 3

# Judged chunk 3

| id | verdict | area | plan | impact | effort | title | evidence |
|---|---|---|---|---|---|---|---|
| BL-116-3 | built | - | - | - | - | - | HISTORY Moved from the plans 2026-10-05; tests/test_doc_tables.py; tests/test_doc_math.py |
| BL-116-4 | open | performance | general | 3 | M | Move the 13 remaining thread modules onto core/jobs.py; add schema-version refusal and workspace scoping | B1 B3 B8 built (core/events.py, core/backup_bundle.py); B2 B6 B7 not found built |
| BL-116-5 | open | harness | chat | 3 | M | Harness: per-line provenance, per-turn budget with rollback, consume half of MCP expose | A4 ai/skill_folder.py and A7 expose (mcp_server.py) built; A3 A5 A7-consume not verified |
| BL-placed-from-inbo-1 | needs-owner-or-device | chat-ai | general | 2 | M | Music player: streaming half needs the owner to choose a service | owner decision on streaming |
| BL-placed-from-inbo-2 | not-work | - | - | - | - | - | record of a last scan |
| BL-placed-from-inbo-3 | open | docs-process | general | 2 | M | Usability and IA gap list, lightweight pass and architecture review | naming .tar.gz .msi built (WORLD_CLASS_PLAN.md:1579, installer.wxs); these three asks not found |
| BL-placed-from-inbo-4 | needs-owner-or-device | shell-settings | general | 2 | S | Tour bug: guarded, confirm on the owner next run | guarded; waits for owner run |
| BL-placed-from-the--1 | not-work | - | - | - | - | - | heading or note |
| BL-placed-from-the--2 | not-work | - | - | - | - | - | heading or note |
| BL-placed-from-the--3 | needs-owner-or-device | docs-process | general | 1 | S | Separately licensed library idea, not scheduled | owner decision, unscheduled |
| BL-placed-from-brie-1 | built | - | - | - | - | - | docs/DOCKER.md; HISTORY Moved from the plans 2026-11-21 (Docker image, VS Code extension) |
| BL-placed-from-brie-2 | not-work | - | - | - | - | - | decision recorded by tests/test_no_system_torch_launcher.py:26 |
| BL-placed-from-brie-3 | built | - | - | - | - | - | frontend/js/onboarding.js:133 first install needs the internet once |
| BL-placed-from-brie-4 | open | documents | general | 3 | L | Parity programme leftovers: presenter view and speaker notes, EXIF date and GPS, rating and flag, chart this table | built: OPML FreeMind draw.io export, SRT VTT routes_recordings.py:721, wbPasteTableItem, wb_boards.py:417 layers, routes_files.py:867 PDF password, table SUM; the four named not found |
| BL-placed-from-brie-5 | open | docs-process | general | 2 | M | Apply library verdicts: drop rapidfuzz and review the rest of the list | rapidfuzz still in requirements.txt:69; rest not verified |
| BL-expert-audit-202-1 | open | sync-lan | general | 3 | M | Live refresh of another device open list or note on save (entries event on the job stream) | INBOX 881; no entries event found |
| BL-placed-from-inbo-5 | built | - | - | - | - | - | CHANGELOG composer_digest.polish; tests/test_composer_grammar.py |
| BL-start-of-the-nex-1 | built | - | - | - | - | - | tests/complexity_seed.json empty; CHANGELOG 5642 |
| BL-start-of-the-nex-2 | built | - | - | - | - | - | tests/test_settings_reset_gaps.py |
| BL-start-of-the-nex-3 | built | - | - | - | - | - | tests/test_ui_1017b.py:67 |
| BL-start-of-the-nex-4 | built | - | - | - | - | - | frontend/js/library-ocr-pages.js:468 |
| BL-start-of-the-nex-5 | built | - | - | - | - | - | CHANGELOG 3271; tests/test_captions_oneclick.py |
| BL-start-of-the-nex-6 | built | - | - | - | - | - | frontend/js/extra-notice.js:35 |
| BL-start-of-the-nex-7 | open | composer | chat | 2 | S | Harper suggestion UI in plain text boxes | past tense and polish built; plain-box suggestions not found; L-documents-268 is a different panel |
| BL-start-of-the-nex-8 | not-work | - | - | - | - | - | agent cap note |
| BL-start-of-the-nex-9 | built | - | - | - | - | - | tests/test_companion_physics_cost.py |
| BL-start-of-the-nex-10 | open | shell-settings | ui-modernisation | 1 | S | Pick a free chord letter for View the Stack (s is Settings) | CHORD_ACTIONS.s collision, no fix found |
| BL-start-of-the-nex-11 | not-work | - | - | - | - | - | rename leftovers only on owner request; ASSET_PREFIX done routes_update.py:58 |
| BL-start-of-the-nex-12 | needs-owner-or-device | desktop-packaging | general | 2 | M | Windows launcher splash needs a Windows machine | L-general-587 and 627 cover a different page |
| BL-start-of-the-nex-13 | built | - | - | - | - | - | tests/test_graph_first_frame.py:94 |
| BL-start-of-the-nex-14 | built | - | - | - | - | - | tests/test_wb_pan_blur.py |
| BL-start-of-the-nex-15 | open | companions | general | 1 | S | Atlas head tilts to the mouse; check persona head and chat avatar look-at path | not verified built |
| BL-start-of-the-nex-16 | built | - | - | - | - | - | tests/test_utilities_zones.py:46; ai/clock_words.py; conversions act not separately checked |
| BL-start-of-the-nex-17 | built | - | - | - | - | - | tests/test_web_tool_kept_on_small_windows.py; CHANGELOG 10971 |
| BL-start-of-the-nex-18 | owned | - | - | - | - | - | L-general-594 (stand and arm) |
| BL-start-of-the-nex-19 | needs-owner-or-device | design-system | general | 1 | S | Timer Breaks alignment: measured within 0.2 px, not reproduced; ask the owner | entry says measured 2026-10-17 |
| BL-start-of-the-nex-20 | open | design-system | ui-modernisation | 3 | M | One loading screen with skeleton and sheen for every main page | TAB_SKELETONS frontend/js/navigation-tabs.js:200 covers graph library documents only |
| BL-start-of-the-nex-21 | needs-owner-or-device | chat-ai | chat | 2 | M | Check the needle3 label with a real model | ai/toolrank.py exists; label needs a real model |
| BL-start-of-the-nex-22 | built | - | - | - | - | - | frontend/js/extra-notice.js; tests/test_extra_notice_mounts_1111.py |
| BL-start-of-the-nex-23 | built | - | - | - | - | - | tests/fixtures/owner_typos.json; tests/test_owner_typos.py |
| BL-start-of-the-nex-24 | built | - | - | - | - | - | tests/test_note_surface_mirror_lazy.py |
| BL-start-of-the-nex-25 | open | search | general | 2 | M | Search history panel with re-run and clear, local only | only WEB_SEARCH_HISTORY_MAX in web-results.js; no panel |
| BL-start-of-the-nex-26 | built | - | - | - | - | - | ai/guide_intent.py; tests/test_guide_intent.py |
| BL-start-of-the-nex-27 | open | dashboard | ui-modernisation | 2 | S | Dashboard default layout beyond the art tile | DASH_DEFAULT_WIDE is only art; taste call, best guess |
| BL-start-of-the-nex-28 | built | - | - | - | - | - | HISTORY Moved from the plans 2026-11-12 (12 or 24 hour setting); ai/clock_words.py |
| BL-start-of-the-nex-29 | needs-owner-or-device | desktop-packaging | general | 2 | M | Windows splash, duplicate of start-of-the-nex-12 | same blocker as 12 |
| BL-start-of-the-nex-30 | open | security-privacy | general | 3 | M | Hugging Face token fields in Settings Models and Search and index, stored in keychain or encrypted | no token field found |
| BL-start-of-the-nex-31 | built | - | - | - | - | - | many tests/test_lag_*.py files |
| BL-start-of-the-nex-32 | open | whiteboard | whiteboard | 3 | M | Template zone sub-writing edit keeps its text and undoes correctly | no fix found |
| BL-start-of-the-nex-33 | built | - | - | - | - | - | tests/test_wb_pan_bar_hold.py |
| BL-start-of-the-nex-34 | open | performance | general | 2 | S | Reading and Captioning chip with ring on Library tiles and lightbox | no chip found |
| BL-start-of-the-nex-35 | built | - | - | - | - | - | CHANGELOG 5665 and 8190 lightbox top bar and info card |
| BL-start-of-the-nex-36 | open | performance | general | 2 | M | UI stalls while OCR and captioning start | uploads parsed in child process (CHANGELOG 1846); startup stall not verified |
| BL-start-of-the-nex-37 | open | chat-ai | chat | 2 | S | Bell and notice wording when the model server is down | one-line log done; captioning.server_unreachable bell text not found |
| BL-the-2026-10-12-s-1 | built | - | - | - | - | - | rename finished (routes_update.py:58) |
| BL-the-2026-10-12-s-2 | needs-owner-or-device | docs-process | general | 1 | S | README tagline variants: owner picks | owner taste |
| BL-the-2026-10-12-s-3 | built | - | - | - | - | - | ai/tool_say.py:20; tests/test_tool_say.py |
| BL-the-2026-10-12-s-4 | not-work | - | - | - | - | - | pointer list |
| BL-the-2026-10-12-s-5 | not-work | - | - | - | - | - | note |
| BL-the-2026-10-12-s-6 | built | - | - | - | - | - | composer-1017 O1, chat on Ask engine |
| BL-the-2026-10-12-s-7 | open | composer | chat | 3 | M | Missing slash commands: edited, list, with, time, open, starred, thisweek, onthisday, questions, new | 19 commands in ai/slash.py slash_more.py slash_table.py; these not found |
| BL-the-2026-10-12-s-8 | built | - | - | - | - | - | ai/tool_say.py; tests/test_tool_say_realistic.py |
| BL-the-2026-10-12-s-9 | needs-owner-or-device | chat-ai | chat | 1 | L | Natural Language Tools research needs a real model to measure | no code; needs real model |
| BL-the-2026-10-12-s-10 | open | composer | chat | 2 | S | Typo repair chips for unknown slash commands | only slash.py:140 Try suggestions text |
| BL-the-2026-10-12-s-11 | open | composer | chat | 2 | M | Slash argument helper chips and live preview | chatSlashRows frontend/js/editor.js:274 popup built; chips not found |
| BL-the-2026-10-12-s-12 | open | composer | chat | 2 | S | Natural language to command parity gaps | slash.infer exists; remainder not verified |
| BL-the-2026-10-12-s-13 | open | composer | chat | 2 | M | Creation slash commands | not found |
| BL-the-2026-10-12-s-14 | duplicate | - | - | - | - | - | duplicate of the-2026-10-12-s-7 (slash commands list) |
| BL-the-2026-10-12-s-15 | open | composer | chat | 2 | S | Bare-command guides | not found |
| BL-the-2026-10-12-s-16 | open | shell-settings | chat | 2 | S | Palette command mode: Ctrl+slash and Open in chat | cmdPaletteAsk frontend/js/palette.js:910 exists; rest not verified |
| BL-the-2026-10-12-s-17 | built | - | - | - | - | - | tests/test_wb_pan_bar_hold.py |
| BL-the-2026-10-12-s-18 | built | - | - | - | - | - | tests/test_companion_throw_smooth.py; tests/test_throw_surfaces_1667.py |
| BL-the-2026-10-12-s-19 | built | - | - | - | - | - | ai/question_noise.py:911; tests/test_typo_routing.py |
| BL-the-2026-10-12-s-20 | open | chat-ai | chat | 2 | S | Chat bottom edge cut off | not verified fixed |
| BL-the-2026-10-12-s-21 | built | - | - | - | - | - | ai/toolrank.py; tests/test_toolrank.py |
| BL-the-2026-10-12-s-22 | built | - | - | - | - | - | tool_table.py:54; tool_say.py:443 |
| BL-the-2026-10-12-s-23 | open | harness | chat | 3 | M | Activity panel per-run actions and kebab | no activity_runs table or per-run menu |
| BL-the-2026-10-12-s-24 | open | composer | chat | 2 | S | Composer probe fixes: didn not write any notes yesterday, appointment synonyms | /oldest exists; the other two not found |
| BL-the-2026-10-12-s-25 | built | - | - | - | - | - | ai/supersede.py; tests/test_facts_over_time.py |
| BL-the-2026-10-12-s-26 | open | companions | general | 2 | S | Companion double-click leaves it floating | not verified fixed |
| BL-the-2026-10-12-s-27 | built | - | - | - | - | - | tests/test_wb_pan_bar_hold.py |
| BL-owner-s-list-202-1 | not-work | - | - | - | - | - | heading |
| BL-owner-s-list-202-2 | built | - | - | - | - | - | reminder_parser.py:176 cites O8 |
| BL-owner-s-list-202-3 | built | - | - | - | - | - | frontend/js/autocorrect.js:202 |
| BL-owner-s-list-202-4 | built | - | - | - | - | - | ai/composer_parts.py; tests/test_composer_parts.py |
| BL-owner-s-list-202-5 | built | - | - | - | - | - | tests/fixtures/owner_typos.json:527 |
| BL-owner-s-list-202-6 | open | composer | chat | 1 | S | Atlas voice: speaks as Atlas versus as assistant, confirm intent | tests/test_composer_social.py:116 suggests partly reversed |
| BL-owner-s-list-202-7 | built | - | - | - | - | - | HISTORY INBOX 904 B21 fixed 9b9580c |
| BL-owner-s-list-202-8 | built | - | - | - | - | - | core/extras.py:1118 removal_locked |
| BL-owner-s-list-202-9 | built | - | - | - | - | - | composer-1017 O1 |
| BL-owner-s-list-202-10 | built | - | - | - | - | - | HISTORY INBOX 904 B31 taxonomy json:1087 |
| BL-owner-s-list-202-11 | needs-owner-or-device | chat-ai | chat | 2 | M | B32 not reproducible from code; needs a real model | HISTORY INBOX 904 B32 |
| BL-owner-s-list-202-12 | built | - | - | - | - | - | tests/test_composer_ai_actions.py; frontend/js/entry-menu.js:126 |
| BL-placed-from-inbo-6 | built | - | - | - | - | - | api/routes_mcp.py; core/mcp_scope.py; CHANGELOG 1878 |
| BL-placed-from-inbo-7 | needs-owner-or-device | chat-ai | chat | 2 | L | Managed local model server: research only until the owner picks | owner pick pending |
| BL-placed-from-inbo-8 | not-work | - | - | - | - | - | pointer |
| BL-placed-from-inbo-9 | not-work | - | - | - | - | - | pointer |
| BL-placed-from-inbo-10 | needs-owner-or-device | desktop-packaging | general | 2 | M | Optional offline Needle bundle in the Windows installer; owner names system-one and CDMS | no offline bundle found; owner naming needed |
| BL-placed-from-revi-1 | open | chat-ai | chat | 3 | S | fact_check.keeps: tie a span to the row it names, not any date gap | ai/fact_check.py; not verified fixed |
| BL-placed-from-revi-2 | open | chat-ai | chat | 3 | S | fact_check.keeps: tie a count to its label, not pooled per noun | not verified fixed |
| BL-placed-from-revi-3 | open | chat-ai | chat | 2 | S | fact_check.keeps: widen the noun look-ahead to the clause | not verified fixed |
| BL-placed-from-the--4 | not-work | - | - | - | - | - | done e95b59f 0f57c47 |
| BL-placed-from-the--5 | open | security-privacy | general | 1 | S | Mermaid frame sandbox as defence in depth | not found |
| BL-placed-from-the--6 | needs-owner-or-device | security-privacy | general | 2 | S | Calendar links carry note text: owner decides | owner call |
| BL-placed-from-the--7 | built | - | - | - | - | - | pdfpages cache cleared on lock, registered with singleton reset 2026-10-27 |
| BL-placed-from-inbo-11 | open | companions | general | 1 | M | More companion biological actions | poses done (CHANGELOG 4192); open-ended |
| BL-placed-from-inbo-12 | open | chat-ai | chat | 2 | S | Space name in AI and composer context | not found |
| BL-placed-from-inbo-13 | open | notes | general | 1 | S | Theme paragraph relative time | not verified |
| BL-placed-from-inbo-14 | built | - | - | - | - | - | tests/test_ask_ai_switch_1601.py |
| BL-placed-from-inbo-15 | built | - | - | - | - | - | tests/test_slot_reference_1570.py |
| BL-placed-from-inbo-16 | built | - | - | - | - | - | tests/test_changed_today_1569.py |
| BL-placed-from-inbo-17 | built | - | - | - | - | - | tests/test_composer_interesting_1561.py |
| BL-placed-from-inbo-18 | owned | - | - | - | - | - | L-chat-669 composer upgrade, open |
| BL-placed-from-inbo-19 | built | - | - | - | - | - | tests/test_settings_lag_1696.py |
| BL-placed-from-inbo-20 | built | - | - | - | - | - | tests/test_error_log_1549.py |
| BL-placed-from-inbo-21 | owned | - | - | - | - | - | DOCUMENTS_PLAN and LEDGER documents rows |
| BL-placed-from-inbo-22 | owned | - | - | - | - | - | DOCUMENTS_PLAN.md section 23 (INBOX 748) |
| BL-placed-from-inbo-23 | built | - | - | - | - | - | tests/test_lag_owner_log_1122.py; tests/test_lag_companion_1778.py |
| BL-placed-from-inbo-24 | not-work | - | - | - | - | - | decision |
| BL-placed-from-inbo-25 | built | - | - | - | - | - | tests/test_repo_boundaries.py:66 ORM_CALLS_CAP = 0; src/tessellate/repo/ |
| BL-placed-from-inbo-26 | needs-owner-or-device | shell-settings | general | 1 | S | Make tessellate.localhost the default name: owner call | TESSELLATE_LOCAL_NAME opt-in (CHANGELOG 5531) |
| BL-placed-from-inbo-27 | built | - | - | - | - | - | graph motion eased b42f2a9 |
| BL-placed-from-inbo-28 | built | - | - | - | - | - | tests/complexity_seed.json empty |
| BL-placed-from-inbo-29 | built | - | - | - | - | - | tests/test_desk_own_companion_1684.py |
| BL-placed-from-inbo-30 | open | tests-ci | general | 2 | S | E2E flake on held answers | not verified fixed |
| BL-placed-from-inbo-31 | built | - | - | - | - | - | CHANGELOG 4192 INBOX 1681 poses |
| BL-placed-from-inbo-32 | built | - | - | - | - | - | tests/test_companion_mind_1107.py; tests/test_companion_npc_1581.py |
| BL-contact-book-own-1 | open | notes | general | 3 | L | Contact record: details, free fields and interaction log, private-notes rules | no contacts feature or LEDGER row |
| BL-contact-book-own-2 | open | timeline | timeline | 3 | M | Log contact interactions as calendar events with start, end, place and people | no contacts feature |
| BL-contact-book-own-3 | open | notes | general | 3 | M | At-mention menu for contacts in notes, documents and chat | no contacts feature |
| BL-contact-book-own-4 | not-work | - | - | - | - | - | design-time decision on where it lives |
| BL-contact-book-own-5 | not-work | - | - | - | - | - | build-on-existing rationale |
| BL-contact-book-own-6 | open | chat-ai | chat | 2 | M | Composer and AI read, add and log contacts with consent (decision 75) | no contacts feature |
| BL-morning-briefing-1 | open | chat-ai | chat | 3 | M | Brief me on request: reminders, changed notes, open questions in Chat | only act_synonyms.py brief me on |
| BL-morning-briefing-2 | open | shell-settings | general | 2 | M | Scheduled briefing setting: time and frequency, written once when due | not found |
| BL-morning-briefing-3 | open | chat-ai | chat | 2 | S | Store each briefing as a chat or note | not found |
| BL-morning-briefing-4 | not-work | - | - | - | - | - | build-on-existing rationale |
| BL-reminders-detail-1 | open | notes | general | 3 | M | Reminder fields: description, location, people | Reminder model database.py:1477 lacks them |
| BL-reminders-detail-2 | open | composer | chat | 3 | M | Extract times, people, location and description from free text | not found |
| BL-reminders-detail-3 | open | notes | general | 3 | M | Reminder importance level, set by hand, AI and composer | only priority low normal high exists |
| BL-llama-cpp-one-cl-1 | open | chat-ai | chat | 3 | L | One-click llama-server download and managed lifecycle like the captions helper | not built; HISTORY mention only |
| BL-llama-cpp-one-cl-2 | not-work | - | - | - | - | - | design constraint: share the captions helper path |
| BL-llama-cpp-one-cl-3 | not-work | - | - | - | - | - | design-time decision on llama-cpp-python |
| BL-world-class-plan-1 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 1: needs a Windows desktop | row text names a Windows desktop; L-id not in LEDGER |
| BL-world-class-plan-2 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 2: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-3 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 3: needs a Windows desktop | row text names a Windows desktop; L-id not in LEDGER |
| BL-world-class-plan-4 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 4: needs a Windows desktop | row text names a Windows desktop; L-id not in LEDGER |
| BL-world-class-plan-5 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 5: needs a screen reader | row text names a screen reader; L-id not in LEDGER |
| BL-world-class-plan-6 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 6: needs real captions hardware | row text names real captions hardware; L-id not in LEDGER |
| BL-world-class-plan-7 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 7: needs real captions hardware | row text names real captions hardware; L-id not in LEDGER |
| BL-world-class-plan-8 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 8: needs an owner trace | row text names an owner trace; L-id not in LEDGER |
| BL-world-class-plan-9 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 9: needs an owner trace | row text names an owner trace; L-id not in LEDGER |
| BL-world-class-plan-10 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 10: needs Firefox and WebKit | row text names Firefox and WebKit; L-id not in LEDGER |
| BL-world-class-plan-11 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 11: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-12 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 12: needs owner taste | row text names owner taste; L-id not in LEDGER |
| BL-world-class-plan-13 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 13: needs real phones | row text names real phones; L-id not in LEDGER |
| BL-world-class-plan-14 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 14: needs a real model | row text names a real model; L-id not in LEDGER |
| BL-world-class-plan-15 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 15: needs a real model | row text names a real model; L-id not in LEDGER |
| BL-world-class-plan-16 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 16: needs a real model | row text names a real model; L-id not in LEDGER |
| BL-world-class-plan-17 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 17: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-18 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 18: needs a real model | row text names a real model; L-id not in LEDGER |
| BL-world-class-plan-19 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 19: needs a real model | row text names a real model; L-id not in LEDGER |
| BL-world-class-plan-20 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 20: needs Ollama | row text names Ollama; L-id not in LEDGER |
| BL-world-class-plan-21 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 21: needs the owner Windows machine | row text names the owner Windows machine; L-id not in LEDGER |
| BL-world-class-plan-22 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 22: needs a real database | row text names a real database; L-id not in LEDGER |
| BL-world-class-plan-23 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 23: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-24 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 24: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-25 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 25: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-26 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 26: needs real phones | row text names real phones; L-id not in LEDGER |
| BL-world-class-plan-27 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 27: needs real phones | row text names real phones; L-id not in LEDGER |
| BL-world-class-plan-28 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 28: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-29 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 29: needs a real model | row text names a real model; L-id not in LEDGER |
| BL-world-class-plan-30 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 30: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-31 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 31: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-32 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 32: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-33 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 33: needs real captions hardware | row text names real captions hardware; L-id not in LEDGER |
| BL-world-class-plan-34 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 34: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-35 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 35: needs a real model | row text names a real model; L-id not in LEDGER |
| BL-world-class-plan-36 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 36: needs real captions hardware | row text names real captions hardware; L-id not in LEDGER |
| BL-world-class-plan-37 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 37: needs the owner Windows machine | row text names the owner Windows machine; L-id not in LEDGER |
| BL-world-class-plan-38 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 38: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-39 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 39: needs real captions hardware | row text names real captions hardware; L-id not in LEDGER |
| BL-world-class-plan-40 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 40: needs real captions hardware | row text names real captions hardware; L-id not in LEDGER |
| BL-world-class-plan-41 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 41: needs real captions hardware | row text names real captions hardware; L-id not in LEDGER |
| BL-world-class-plan-42 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 42: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-43 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 43: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-44 | owned | - | - | - | - | - | L-general-62 open |
| BL-world-class-plan-45 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 45: needs real captions hardware | row text names real captions hardware; L-id not in LEDGER |
| BL-world-class-plan-46 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 46: needs upstream model quality | row text names upstream model quality; L-id not in LEDGER |
| BL-world-class-plan-47 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 47: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-48 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 48: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-49 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 49: needs a Windows desktop | row text names a Windows desktop; L-id not in LEDGER |
| BL-world-class-plan-50 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 50: needs a Windows desktop | row text names a Windows desktop; L-id not in LEDGER |
| BL-world-class-plan-51 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 51: needs a real device or model | row text names a real device or model; L-id not in LEDGER |
| BL-world-class-plan-52 | needs-owner-or-device | tests-ci | world-class | 2 | M | World-class row 52: needs a real device or model | row text names a real device or model; L-id not in LEDGER |

Rows: 195

Counts: built 58, duplicate 1, needs-owner-or-device 65, not-work 18, open 48, owned 5

Undecided (best verdict in the table): 116-4, 116-5, start-of-the-nex-15, 16, 21, 27, 36, 37, the-2026-10-12-s-9, 12, 16, 20, 24, owner-s-list-202-6, placed-from-revi-1 to 3, placed-from-inbo-10, 13, 30, expert-audit-202-1, placed-from-brie-5. World-class rows beyond those with a named blocker are guessed as device or model.

## Chunk 4

# Judged chunk 4 (BACKLOG audit 2026-12-19)

| id | verdict | area | plan | impact | effort | title | evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BL-world-class-plan-53 | needs-owner-or-device | desktop-packaging | world-class | 3 | M | Run the launchers (start.bat, doctor, shortcut, uninstall dry run) on real Windows and macOS | Needs a Windows and a macOS machine; start.bat, doctor.bat, uninstall.bat exist at repo root; L957 not in LEDGER |
| BL-world-class-plan-54 | needs-owner-or-device | desktop-packaging | world-class | 2 | M | Check the 600 s Action Center toast on real Windows and macOS | Needs Windows and macOS machines (COM toast); L959 |
| BL-world-class-plan-55 | needs-owner-or-device | desktop-packaging | world-class | 2 | M | Draw splash.ps1 on Windows (look, minimise, taskbar id) and check macOS right-drag | scripts/splash.ps1 exists; needs a Windows run; L960 |
| BL-world-class-plan-56 | needs-owner-or-device | desktop-packaging | world-class | 2 | S | Compile the installer.iss ISPP version reader on Windows CI | packaging/windows/installer.iss; needs a Windows CI run; L961 |
| BL-world-class-plan-57 | needs-owner-or-device | security-privacy | world-class | 3 | S | Drive sign-in off in the desktop window, on a second LAN device and the dark prompt card | Needs the desktop window and a real second device; L962 |
| BL-world-class-plan-58 | needs-owner-or-device | desktop-packaging | world-class | 3 | S | Run the desktop window (start-desktop.sh) on the owner's Windows desktop | start-desktop.sh and start-desktop.bat exist; needs the owner's desktop; L963 |
| BL-world-class-plan-59 | needs-owner-or-device | desktop-packaging | world-class | 2 | S | Check the desktop webview profile and a second machine | Needs the owner's Windows desktop and a second machine; L964 |
| BL-world-class-plan-60 | needs-owner-or-device | design-system | world-class | 1 | S | Verify Quit contrast, line-number baseline, Windows rasteriser and tablets on real displays | Needs a Windows display and real devices; L966 |
| BL-world-class-plan-61 | needs-owner-or-device | mobile | world-class | 2 | S | Verify touch behaviour on a real touch device and in the Windows webview | Needs real touch hardware and the owner's Windows desktop; L969 |
| BL-world-class-plan-62 | needs-owner-or-device | performance | world-class | 2 | S | Measure frame times, cache, @starting-style and :has in the owner's desktop webview | Needs the owner's Windows webview; L970 |
| BL-world-class-plan-63 | needs-owner-or-device | tests-ci | world-class | 1 | S | Run the Windows CI smoke step to see whether a benign traceback fails its whole-output check | Needs a Windows CI run; L973 |
| BL-world-class-plan-64 | needs-owner-or-device | tests-ci | world-class | 2 | L | Run the UI checks in a second browser and on real touch hardware (Chromium only so far) | Needs real touch hardware and Firefox or WebKit; L977 |
| BL-world-class-plan-65 | needs-owner-or-device | chat-ai | world-class | 3 | L | Run provider checks against a real model and the Windows build instead of fake transports | CLAUDE.md section 4; needs a real model (pytest -m evals); L980 |
| BL-world-class-plan-66 | duplicate | - | - | - | - | - | Same work as BL-world-class-plan-56 (installer.iss ISPP reader, L961 and L981); survivor BL-world-class-plan-56 |
| BL-world-class-plan-67 | needs-owner-or-device | security-privacy | world-class | 2 | S | Verify the Linux Secret Service PIN store against a real keyring | core/pinstore.py Linux path never run on a real keyring; tests/test_pin_unlock.py skip; needs a Linux desktop keyring |
| BL-world-class-plan-68 | open | chat-ai | world-class | 2 | M | Evaluate Kokoro-82M via kokoro-onnx as a second natural read-aloud voice | docs/ARCHITECTURE.md:1842 says no code yet; grep of src for kokoro finds nothing; not in LEDGER |
| BL-world-class-plan-69 | needs-owner-or-device | desktop-packaging | world-class | 2 | S | Verify Tessellate --mcp from the packaged Windows exe with a real MCP client | docs/INSTALL.md:297; needs a packaged Windows build and a real MCP client |
| BL-world-class-plan-70 | needs-owner-or-device | filing | world-class | 3 | M | Run the I7 gate on a real model: 20 corrections must lift filing accuracy by 10 points | tests/test_corrections_wrong_card_i7.py runs on a fake transport; needs a real model (pytest -m evals) |
| BL-world-class-plan-71 | needs-owner-or-device | sync-lan | world-class | 2 | S | Subscribe a real calendar app on a second LAN device to the reminders feed and check updates | Needs a second device and a calendar app; L567 |
| BL-world-class-plan-72 | needs-owner-or-device | filing | world-class | 2 | M | Run the filing paths with a real chat model and add a verb-sense guard that needs a tagger | Needs a real model (llama-dev.sh serve, pytest -m evals) and a part-of-speech tagger; L-world-class-23 |
| BL-world-class-plan-73 | open | tests-ci | world-class | 1 | L | Split source files over 800 lines as each is next worked on, avatars.js first | tests/file_size_caps.json holds 187 caps (the 2026-11-12 count was 167); no LEDGER row; L624 |
| BL-world-class-plan-74 | needs-owner-or-device | chat-ai | chat | 2 | S | Re-capture the composer showcase_725 retrieval with a real embedder and read the 25 answers | Needs a real embedding model; keyword capture already passes (CHAT_PLAN Phase 5 e) |
| BL-world-class-plan-75 | needs-owner-or-device | chat-ai | chat | 3 | S | Judge Improve writing and Generate title against a real model's output | tests/test_composer_ai_actions.py covers the no-model path only; needs a real model; O7, L220 |
| BL-world-class-plan-76 | needs-owner-or-device | chat-ai | chat | 3 | M | Check the chat plan card, edit diff, next-question chips and touch menus with a real model and a tablet | Needs a model that writes tool calls and the owner's phone or tablet; L224, L76 |
| BL-world-class-plan-77 | needs-owner-or-device | chat-ai | chat | 2 | M | Have a fluent reader write the professional chip and citation variants in other languages | tests/test_voice_variants_l97.py covers English only; L97 wording must not be guessed |
| BL-device-and-model-1 | needs-owner-or-device | filing | general | 2 | S | Check that 'ai is cool' is not filed under Sketches with a real model | tests/test_short_note_filing_l_general_43.py pins the no-model path; needs llama-dev.sh serve; L-ui-modernisation-71 |
| BL-device-and-model-2 | needs-owner-or-device | search | general | 2 | M | Measure model2vec potion against bge-small for search by meaning with a real embedder | docs/ARCHITECTURE.md vendor shortlist; no code or measurement exists; needs a real embedding backend; L-general-19 |
| BL-device-and-model-3 | needs-owner-or-device | docs-process | general | 4 | L | Pass the 0.9 public beta gates: clean installs, phone HTTPS, update path, crash bundle, ten testers | docs/ROADMAP.md milestone table; each gate is a person or device; L-general-23, L-general-29 |
| BL-device-and-model-4 | needs-owner-or-device | docs-process | general | 4 | L | Pass the 1.0 gates: a month without data loss, green tag, THIRD_PARTY.md, notices, release notes | docs/ROADMAP.md milestone table; needs the 0.9 testers and the owner; L-general-23, L-general-29 |
| BL-device-and-model-5 | needs-owner-or-device | performance | ui-modernisation | 2 | M | Re-measure the owner's Windows lag lines (desk overlay flips, 1295 ms timer, 285 ms keydown) | Not reproduced on Linux at 4x; needs the owner's Windows lag log; L983, INBOX 1716 |
| BL-in-app-browser-w-1 | needs-owner-or-device | harness | chat | 1 | L | Owner decides whether to build an in-app browser pane that MCP clients can read and act on | Parked IDEA, large security surface; revisit only on owner request; L-ui-modernisation-69 |
| BL-device-and-owner-1 | needs-owner-or-device | mindmap | mindmap | 2 | S | Check middle-button pan on the owner's mouse to every screen edge and note the cursor | Headless and Xvfb runs already pass (mapmidpan.js, mapmidedge.js); needs the owner's mouse; L759 13g |
| BL-device-and-owner-2 | needs-owner-or-device | mindmap | mindmap | 2 | S | Check double-tap on a map topic and on empty canvas on a real phone or tablet | Needs touch hardware; the rest of L377 was driven in Playwright |
| BL-device-and-owner-3 | needs-owner-or-device | mindmap | mindmap | 3 | M | Run the map's AI actions with a real model and note which answers fall back to the words rule | Needs llama-dev.sh serve; fake transport only so far; L895 |
| BL-device-and-owner-4 | needs-owner-or-device | mindmap | mindmap | 2 | S | Check that a real 4B model answers a question about an open map from read_mindmap output | Needs a real 4B model (pytest -m evals); L-mindmap-3 |
| BL-device-and-owner-5 | needs-owner-or-device | mindmap | mindmap | 2 | S | Time map Tab-to-caret on the owner's idle desktop against the 100 ms gate | Needs the owner's idle machine and DevTools; L-mindmap-4 |
| BL-device-and-owner-6 | needs-owner-or-device | mindmap | mindmap | 1 | S | Check companion perches on a phone map and a document diagram block | Needs a real phone; L-mindmap-10 |
| BL-device-and-owner-7 | needs-owner-or-device | mindmap | mindmap | 2 | S | Check ghost topics (Branches from my notes) on a real touch screen | Emulated touch at 390 measured clean; needs a phone; L896 |
| BL-timeline-parked--1 | needs-owner-or-device | timeline | timeline | 2 | S | Owner opens the timeline and says whether the day strip and calendar view read right | Built per HISTORY.md:4605 (TIMELINE B72); only the owner's look is left; INBOX 561 |
| BL-timeline-parked--2 | needs-owner-or-device | timeline | timeline | 2 | S | Drag a day page to another day with the OS long-press on a real tablet | Emulated touch drag passes; needs a real tablet; L910 |
| BL-timeline-parked--3 | needs-owner-or-device | timeline | timeline | 2 | S | Check calendar double-tap on a touch device and the real model's reading of add-sheet words | Needs a phone or tablet and llama-dev.sh serve; L911 |
| BL-timeline-parked--4 | needs-owner-or-device | timeline | timeline | 2 | S | Time the Timeline tab to first rows under 300 ms on the owner's idle hardware | Sandbox timing is not the owner's machine; L912 |
| BL-timeline-parked--5 | needs-owner-or-device | timeline | timeline | 2 | S | Check how Windows and macOS draw the reminder notification and its Done and Snooze buttons | Stubbed Notification only; needs both OSes; L913 |
| BL-timeline-parked--6 | needs-owner-or-device | timeline | timeline | 1 | S | Check Firefox and Safari notification permission help and the desktop webview denied state | Chromium measured; needs those browsers and the webview; L914 |
| BL-timeline-parked--7 | needs-owner-or-device | search | general | 2 | S | Press Install on the web search notice on a machine with github.com access and ask a web question | Needs github.com archive host (403 in sandbox) and a fresh data folder; L667 |
| BL-timeline-parked--8 | needs-owner-or-device | desktop-packaging | general | 3 | M | Run Windows Setup with two packages ticked and watch the bell task and the filing model warm-up | installer.iss:391 and api/app.py:680 exist; fake transports only; needs real Windows and Ollama; L660 |
| BL-placed-from-idea-1 | built | - | - | - | - | - | Agent edits show a diff: ai/agent.py:200 change_diff, ai/plan_writes.py:79 edit_diff, frontend/js/chat-agent.js:412 changeDiff, chat-agent-late.js:91 |
| BL-placed-from-idea-2 | built | - | - | - | - | - | ai/task_routing.py:26 task_complexity; api/chat_turn.py:196 pick_model_by_task switch; HISTORY L-chat-280 |
| BL-placed-from-idea-3 | built | - | - | - | - | - | ai/skills.py:995 built-in skill 'Research a question' (3 searches, 5 pages, RESEARCH_SEARCHES); HISTORY.md:59062 L-chat-278 |
| BL-placed-from-idea-4 | built | - | - | - | - | - | Manual groups and a note in several categories: api/routes_groups.py:88 set_also_in, repo/memberships.py:131, tests/test_note_memberships.py (HISTORY L-world-class-172, 173); compress tracked by BL-placed-from-idea-16 |
| BL-placed-from-idea-5 | built | - | - | - | - | - | frontend/js/graph-layout.js:121-160 setGraphPhysicsEnabled: Gravity and Spread live for tree, radial, arc, dimmed with a reason elsewhere (L-world-class-175) |
| BL-placed-from-idea-6 | built | - | - | - | - | - | Pie: frontend/js/dashboard.js:63 Category mix widget drawn by ask-chart pie; Markdown: renderInlineMarkdown in dashboard-cards.js:35-43 and dashboard-activity.js:578 |
| BL-placed-from-idea-7 | built | - | - | - | - | - | Chat folders and grouping: frontend/js/chat-order.js:75 chatGroupOf, chat-folders.js, api/routes_conversations.py:622, ai/act_registry.py:236,242 chat_group and chat_folder, skills.py:1013 'Tidy my chat list' |
| BL-placed-from-idea-8 | built | - | - | - | - | - | Phone Settings jump list frontend/js/phone-settings-jump.js:40; tests/test_settings_phone_reach_ui26.py; HISTORY.md:58630 L-world-class-177 |
| BL-placed-from-idea-9 | duplicate | - | - | - | - | - | Browser half is BL-in-app-browser-w-1; the VS Code extension exists (editors/vscode, docs/MCP.md:157, tests/test_vscode_extension.py) |
| BL-placed-from-idea-10 | built | - | - | - | - | - | frontend/js/status-ai-pill.js:19-40,124 has an error level ('Can't reach Tessellate', embedding error) drawn on #ai-status (index.html:9401) |
| BL-placed-from-idea-11 | built | - | - | - | - | - | tests/test_docs_site_matches_readme.py (HISTORY L-world-class-187) checks docs/index.html against the README |
| BL-placed-from-idea-12 | open | filing | general | 2 | M | Show a before and after diff for each undoable change in the background librarian's last pass | ai/autonomous.py:135-151 chose review-after with per-item Undo over a dry run; last_pass() holds changes; no diff in frontend/js/chat-tasks.js; not in LEDGER |
| BL-placed-from-idea-13 | open | performance | general | 2 | S | Sweep orphaned attachments on the background pass as vectors and board cards are | ai/autonomous.py:760-761 sweeps vectors and board cards only; clean_orphaned_media is a route (api/routes_files.py:1500); not in LEDGER |
| BL-placed-from-idea-14 | needs-owner-or-device | whiteboard | whiteboard | 1 | S | Owner picks the sketch highlighter opacity (WB_HIGHLIGHTER_ALPHA) | frontend/js/whiteboard-shapes.js:216; a taste call left alone in the audit |
| BL-placed-from-idea-15 | not-work | - | - | - | - | - | Ongoing intent ('streamline and optimise'), no deliverable |
| BL-owner-input-from-1 | needs-owner-or-device | docs-process | general | 2 | S | Owner names Fable for the whole-app review in a session | Standing order 4 lets Fable start only when the owner names it; L-general-31; deep-audit skill covers the surfaces meanwhile |
| BL-owner-input-from-2 | needs-owner-or-device | docs-process | general | 2 | S | Owner rules whether to keep the CC BY-SA misspelling pairs or delete the file | ai/data/common_misspellings.json exists; docs/THIRD_PARTY.md:117; CLAUDE.md section 3 licence rule; L-general-25 |
| BL-device-and-owner-8 | needs-owner-or-device | companions | chat | 1 | S | Send a recording of the Atlas head pat lifting the figure 30 px, or close it | Not reproduced at 1280, 1920, 2560 and 390; waits on the owner's recording; L745 |
| BL-device-and-owner-9 | needs-owner-or-device | chat-ai | chat | 2 | M | Rate the blind panel of answers from a 1 to 3B model by hand (decision 40) | A rating is a human judgement; L823 |
| BL-device-and-owner-10 | needs-owner-or-device | accessibility | chat | 3 | S | Screen reader pass on the icon-only chat dock toggles and the phone sheet | Needs NVDA or VoiceOver and a person; L833 |
| BL-device-and-owner-11 | needs-owner-or-device | chat-ai | chat | 2 | S | Paste the owner's own 15 s /chat/followups log from a real model run | Needs the owner's log from their machine and model; L834 |
| BL-device-and-owner-12 | needs-owner-or-device | accessibility | chat | 2 | S | Check the chip with a screen reader, a real model and a non-en-US locale | Needs NVDA or VoiceOver and a real model; L835 |
| BL-device-and-owner-13 | duplicate | - | - | - | - | - | Same check as BL-device-and-owner-9 (blind panel rating, L843 and L823); survivor BL-device-and-owner-9 |
| BL-device-and-owner-14 | needs-owner-or-device | filing | chat | 2 | S | Reproduce why a uni note was filed under About Tessellate with the owner's model and history | Not reproducible from code; L845, INBOX 904 B32 |
| BL-device-and-owner-15 | needs-owner-or-device | accessibility | chat | 2 | S | Check the settled status with a real screen reader and the 320 px calculator title | Needs NVDA or VoiceOver; L846 |
| BL-device-and-owner-16 | needs-owner-or-device | companions | chat | 2 | M | Check Windows Hello at localhost, companion lag on a real desktop and real-model model-facts rows | Needs Windows and a real model; L847 |
| BL-device-and-owner-17 | needs-owner-or-device | chat-ai | chat | 2 | S | Check a real model's greeting in the new hero layout, the desktop window and RTL | Needs a real model, the Windows desktop window and an RTL reader; L848 |
| BL-device-and-owner-18 | needs-owner-or-device | tests-ci | chat | 2 | M | Run the eval breadth on real 3B and 4B models: ten cases, first call over 30 prompts, the CHAT gate | Needs real 3B and 4B models; only a 1.5B was served; L850 |
| BL-device-and-owner-19 | needs-owner-or-device | performance | chat | 2 | S | Trace the atlas-motion.js 582 ms frame and atlasRigFrame 21 calls a second on the owner's Windows desktop | Not reproduced on Linux (2.4 to 2.8 ms per call); L851 |
| BL-device-and-owner-20 | needs-owner-or-device | performance | chat | 2 | S | Trace the 456 ms #chat-input keydown and nameMarkBuddyTempo flush on the owner's Windows desktop | Not reproduced under 4x CPU throttle; L852 |
| BL-device-and-owner-21 | needs-owner-or-device | companions | chat | 1 | S | Verify Brief 34 arm angle and 104 px faces on real WebView2 and WebKitGTK | core/overlay/faces.py exists; needs real webviews and a human eye; L853 |
| BL-device-and-owner-22 | needs-owner-or-device | companions | chat | 2 | M | Make the desk companion sit on windows: the desk window scan lists 0 standable windows on Windows | Needs a real Windows window list; w34-gap4-1111.md:17; L854, INBOX 1716 |
| BL-device-and-owner-23 | needs-owner-or-device | mobile | chat | 3 | M | Verify phone fixes on a real iPhone over LAN: keyboard, pinch, picker, flick, compact graph | Needs touch hardware; the sweep cannot reproduce; L855 |
| BL-device-and-owner-24 | needs-owner-or-device | mobile | chat | 1 | S | Try the companion toss by swipe on a real phone | Needs a real touch device; L856 |
| BL-device-and-owner-25 | needs-owner-or-device | companions | chat | 1 | S | Drive the companion ScrollTimeline WebKitGTK fallback in the desktop window | Needs Windows WebView2 and a GTK window; L858 |
| BL-device-and-owner-26 | needs-owner-or-device | companions | chat | 3 | S | Owner check of the Windows desk overlay: polish, transparency, no focus stolen, CPU under 2% | Built (CHANGELOG.md:1100, HISTORY.md:53914 overlay-1104); needs the owner's desk; L859 |
| BL-device-and-owner-27 | needs-owner-or-device | companions | chat | 2 | S | Check the desk companion for flicker, jolts and a clean sit on the owner's desktop | Hardware only (w34-unv2-1111.md); L860 |
| BL-device-and-owner-28 | needs-owner-or-device | desktop-packaging | general | 3 | S | Confirm on real Windows that Win+arrow snap keeps the snapped window | Fix built: core/window_fit.py, tests/test_window_fit.py (24 tests), HISTORY.md:57302 L-general-534 closed, unverified on Windows; L861 |
| BL-device-and-owner-29 | needs-owner-or-device | desktop-packaging | chat | 2 | S | Check that closing with X leaves a tray icon and the companion over Wallpaper Engine | Windows tray only; L862 |
| BL-device-and-owner-30 | needs-owner-or-device | companions | chat | 1 | S | Check the desk look repaints at once on a Windows layered window (N20) | Windows only; L863 |
| BL-device-and-owner-31 | needs-owner-or-device | companions | chat | 1 | S | Check the overlay wins over the card and survives twenty toggles on Windows (N22) | Windows overlay behaviour; L864 |
| BL-device-and-owner-32 | needs-owner-or-device | performance | chat | 2 | S | Measure in-app p95 under 8 ms per frame at 4x CPU with every motion drawn | Per-frame hardware measurement; L865 |
| BL-device-and-owner-33 | needs-owner-or-device | companions | chat | 1 | S | Check the nebula stops flickering on the Windows desk | Windows desk render; L866 |
| BL-device-and-owner-34 | needs-owner-or-device | companions | chat | 1 | S | Owner looks at the 0.3 to 0.9 unit companion sliver at large view | Needs the owner's eyes; L867 |
| BL-device-and-owner-35 | needs-owner-or-device | companions | chat | 2 | S | Check the desk overlay stops hiding and showing four times in three seconds on Windows | Needs a Windows window list; L868, INBOX 1726 |
| BL-device-and-owner-36 | needs-owner-or-device | companions | chat | 1 | S | Sweep the desk bust at 20 and 28 px and the light-theme p10 contrast of 2.6 | Needs a real desk or Windows render; atlasf1696-1108c.md; L869 |
| BL-device-and-owner-37 | needs-owner-or-device | companions | chat | 2 | M | Verify desk foot offsets, hang on a real title bar, z-order and UpdateLayeredWindow on Windows | Fakes only so far; desk-1670.md; L870 |
| BL-device-and-owner-38 | needs-owner-or-device | companions | chat | 1 | M | Verify the Linux desk with a real window manager: z-order, _NET_WORKAREA, suspend and per-monitor scale | Xvfb has no WM; needs a real Linux desktop; L871 |
| BL-device-and-owner-39 | needs-owner-or-device | companions | chat | 1 | M | Build a desk companion reaction to media playing via the Windows audio session | Needs the Windows audio session; the catalogue refuses an in-app-only entry; L-chat-4 |
| BL-device-and-owner-40 | needs-owner-or-device | companions | chat | 1 | S | Check the wider desk frame canvas, crop and window size on a real Windows desktop | Masculine 289x304 and feminine 275x298 frames unchecked; L-chat-12 |
| BL-device-and-owner-41 | needs-owner-or-device | search | chat | 2 | S | Run five web searches from the owner's own network and check each source row | DuckDuckGo gave a bot challenge to 9 of 10 sandbox queries; websearch._search_duckduckgo; L164b |
| BL-device-and-owner-42 | needs-owner-or-device | performance | chat | 2 | S | Owner decides decision 55 (pausing ring and orbit animations on mains power), then trace on Windows | Re-measured 2026-11-14: 1,395 to 1,461 layouts a minute headless; L138, L231 |
| BL-device-and-owner-43 | needs-owner-or-device | performance | chat | 1 | S | Measure the mood blend read (75 to 280 ms) and the 400 ms first graph draw on Windows | tests/test_atlas_cost_live_1114.py measures 65 to 149 ms on Linux; L232 |
| BL-device-and-owner-44 | needs-owner-or-device | performance | chat | 1 | M | Bring graph and companion long tasks to the zero target on the real 112x152 desk window | Desk window idles at 1.7% of a core headless; graph REST_BUDGET in frames.js waits on it; L172 |
| BL-device-and-owner-45 | needs-owner-or-device | companions | chat | 1 | L | Draw desk frames for hold still, carry over, tail pull, toss up, pointer chase and drag skid | Needs new frames drawn and a human rater; the catalogue refuses one-sided acts; L255 |
| BL-device-and-owner-46 | open | companions | chat | 1 | M | Give non-Atlas in-app companions the presence spells (tea, stars, knit) with their own props | frontend/js/avatars-acts.js:279 NMB_SPELLS weights decide for Atlas acts only; props are .nmp-* on the Atlas figure; not in LEDGER; L152b |
| BL-device-and-owner-47 | open | companions | chat | 1 | M | Add dangle, kick, hang with one hand and meditate perch frames for companions made from the person's figure | src/tessellate/core/overlay engine_deskacts.py and sprites.EXTRA_FRAMES fall back to sit and hang; capture.CAPTURED omits them; L185b |
| BL-device-and-owner-48 | open | companions | chat | 1 | S | Fix the first tea throw on a cold page showing no tipped cup (suspected lazy CSS race) | Rule .nmb-tip-tea sits in frontend/css/atlas-lazy.css:1430,1445; unproven race; not in LEDGER; L145b |
| BL-device-and-owner-49 | open | companions | chat | 1 | S | Give the in-app companion a ledge weight for peekdown so it peeks from window corners | frontend/js/avatars-acts.js:135 peekdown has no ledge weight; no clock or corner look in the app; L177b |
| BL-whiteboard-parke-1 | needs-owner-or-device | whiteboard | whiteboard | 2 | S | Check pen pressure on a real Apple Pencil or Wacom, plus finger and mouse speed width | Built with synthetic PointerEvents (wbink3.js, tests/test_wb_ink_more.py); L-whiteboard-5 |
| BL-whiteboard-parke-2 | needs-owner-or-device | whiteboard | whiteboard | 2 | M | Owner names what whiteboard items U19, U20, U23, U30, U31, U36, U37, U39, U41, U45 and U49 asked for | Source bs-1111.md never committed (git log --all empty); L279 |
| BL-whiteboard-parke-3 | needs-owner-or-device | whiteboard | whiteboard | 2 | L | Run the whiteboard device checks: zoom blur, pinch, touch drag, clipboard, rail flyout, model wording | Each needs a GPU webview, touch, trackpad or a real model; L872 to L878, L282, L-whiteboard-11, L-whiteboard-14 |
| BL-whiteboard-parke-4 | needs-owner-or-device | tests-ci | whiteboard | 1 | S | Run the pywarm.js sweep with the Pyodide extra and personamarks.js with a model server | Needs the Pyodide extra and llama-dev.sh serve; L-world-class-414 |
| BL-whiteboard-parke-5 | open | accessibility | ui-modernisation | 2 | L | Run the Escape and conventions pass on documents, notes, chat and the Library, one measured checklist each | Board and map half built (canvasconventions.js, wbmarqueeescape.js); other four surfaces not; not in LEDGER; WHITEBOARD_PLAN Placed from INBOX 2026-09-23 |
| BL-whiteboard-parke-6 | needs-owner-or-device | whiteboard | whiteboard | 1 | S | Owner sends the window size and a recording of the Arrange menu and the popup tool menu dots button | Not reproduced in 87/87 and 48/48 headless samples; INBOX 419 |
| BL-whiteboard-parke-7 | not-work | - | - | - | - | - | Pointer line: the documents device checks moved to HISTORY.md 'Moved from the plans, 2026-11-22 (BACKLOG size cap)' |
| BL-placed-from-idea-16 | open | performance | general | 1 | S | Measure the notebook folder's size split and compress it only if text is a large share | Packed vectors built (HISTORY L-world-class-174, tests/test_packed_vectors.py); whole-notebook compression undecided; not in LEDGER (L-general-706 is from the 2026-12-19 audit) |
| BL-placed-from-idea-17 | duplicate | - | - | - | - | - | Same as BL-placed-from-idea-7 (chat grouping with agent tool and skill), which is built |
| BL-lag-rows-measure-1 | open | performance | ui-modernisation | 1 | M | Stop the companion's Tempo look flushing style on tab flips by batching the timeline rows' class writes | Measured 3 to 11 forced flushes per tab flip (median 17 ms at 4x); three variants changed nothing; related L-ui-modernisation-469; L704 |
| BL-lag-rows-measure-2 | open | performance | ui-modernisation | 2 | L | Cut the companion's extra layouts on tab switch: step layers on the compositor, remove forced readers | Chat tab: 102 Layout events with Atlas against 25 off; forced readers atlasRigRead, check, autoGrow; L707 |
| BL-lag-rows-measure-3 | open | performance | documents | 2 | S | Memoise fitDocToolbarRow on strip width and item signature, as ocrFitDock does | frontend/js/documents-toolbar.js:437 has no memo; openDocument first call 185 ms forced; L708 |
| BL-lag-rows-measure-4 | open | performance | world-class | 2 | M | Cut the remaining 4x boot long tasks: phone-shell timer 130 ms, app.js fetch.then 93 ms, atlasWarmLook 66 ms | Median per-run longest 179 ms at 4x; three attempts done; owner-browser trace also left; L-world-class-354 |
| BL-lag-rows-measure-5 | needs-owner-or-device | performance | world-class | 1 | L | Owner decides on a bundling step or merged boot files so status.js, notes-list.js, phone-shell.js can split | tests/test_boot_diet3 BOOT_ELEMENTS 749 cap refuses new boot scripts and is not raised; L-world-class-810 |
| BL-lag-rows-measure-6 | open | graph | graph | 2 | M | Cut the Graph tab return at 2,000 notes: first-fit zoom events, minimap frame and old-picture redraw | Two attempts: tasks 1,270 to 1,104 ms; six to eight tasks of 112 to 312 ms at 4x remain; L-graph-20 G29 |
| BL-lag-rows-measure-7 | not-work | - | - | - | - | - | Measured note: second greeting pass 17 to 38 ms unloaded; 'next step if it recurs' is a CI stack dump; L-graph-21 |
| BL-lag-rows-measure-8 | needs-owner-or-device | security-privacy | general | 2 | S | Run a crafted huge document through the parse child on real Windows to check the job object memory cap | parse_guard._limit_memory_windows tested against a fake ctypes only; L690 |
| BL-lag-rows-measure-9 | needs-owner-or-device | performance | general | 3 | M | Owner decides: lift the splash after the first page at 5,000 notes, or keep the one-lift curtain | Measured 4,081 ms first interaction; lever is about 1 s sooner but page fills in view; INBOX 577; L603 |
| BL-lag-rows-measure-10 | needs-owner-or-device | performance | general | 2 | M | Measure first paint and first interaction with a real model loaded and on a phone cold boot over LAN | Sandbox half measured (first interaction 2,368 ms against a 6,960 cap); needs a real model and a phone; L619 |
| BL-lag-rows-measure-11 | needs-owner-or-device | companions | world-class | 1 | M | Owner picks a cheaper background art look for 4x-class devices or accepts about 2 ms a frame | Constellation 1.58 to 1.91 ms, microbes 2.0 to 2.2 ms at 4x; GPU canvas and light theme unmeasured; L-world-class-391 |
| BL-lag-rows-measure-12 | open | companions | ui-modernisation | 2 | M | Bring Atlas scroll cost within +1 ms a step by moving mood-flip transitions off scroll frames | Four attempts: +3.19, +4.05, +2.59, +3.43 and +0.67 ms; row 201 transitions are the cause; L-ui-modernisation-202 |
| BL-device-and-owner-50 | needs-owner-or-device | performance | ui-modernisation | 1 | S | Measure phone toggle first-frame times (50 to 80 ms) on a real phone | Hardware audit 2026-11-14: needs phone CPU and GPU; L897 |
| BL-device-and-owner-51 | needs-owner-or-device | accessibility | ui-modernisation | 2 | S | Verify the light theme, 390 sidebar sheet and screen reader on a real device | Hardware audit 2026-11-14: genuine, needs a device or a person; L898 |
| BL-device-and-owner-52 | needs-owner-or-device | mobile | ui-modernisation | 2 | S | Verify the phone foot bar touch and scroll-driven animation in the desktop webview | Needs a touch device and pywebview; L899 |
| BL-device-and-owner-53 | needs-owner-or-device | accessibility | ui-modernisation | 2 | S | Verify the phone action sheet below 600 with touch and a screen reader, plus the Settings jump list | Hardware audit 2026-11-14: genuine, needs a device or a person; L901 |
| BL-device-and-owner-54 | needs-owner-or-device | mobile | ui-modernisation | 1 | S | Judge the phone first toggle frame timing and animation jump on a real touch device | Hardware audit 2026-11-14: genuine, needs a device or a person; L902 |
| BL-device-and-owner-55 | needs-owner-or-device | design-system | ui-modernisation | 1 | S | Check the dark palette on an OLED panel and other gamma and re-run glassdepth.js | Hardware audit 2026-11-14: genuine, needs a device or a person; L903 |
| BL-device-and-owner-56 | needs-owner-or-device | mobile | ui-modernisation | 1 | S | Reproduce the two-finger scroll jump (460) with a real touchpad trace | Hardware audit 2026-11-14: genuine, needs a device or a person; L904 |
| BL-device-and-owner-57 | needs-owner-or-device | desktop-packaging | ui-modernisation | 1 | M | Check the logo with real OS install icons, Android maskable and the busy lift | Hardware audit 2026-11-14: genuine, needs a device or a person; L905 |
| BL-device-and-owner-58 | needs-owner-or-device | mobile | ui-modernisation | 2 | S | Check real phone safe-area insets and the owner's read on Graph behind More | Headless insets are 0; nothing to code; L906 |
| BL-device-and-owner-59 | needs-owner-or-device | accessibility | ui-modernisation | 2 | M | Screen reader pass on the UI modernisation surfaces (needs a person with one) | Hardware audit 2026-11-14: genuine, needs a device or a person; L907 |
| BL-device-and-owner-60 | needs-owner-or-device | performance | ui-modernisation | 1 | S | Reproduce the dashboard scroll jump (426 u) with the owner's own preferences | Hardware audit 2026-11-14: genuine, needs a device or a person; L908 |
| BL-device-and-owner-61 | needs-owner-or-device | performance | ui-modernisation | 1 | M | Measure absolute frame costs on a real GPU and the background slider effect | Hardware audit 2026-11-14: genuine, needs a device or a person; L909 |
| BL-device-and-owner-62 | needs-owner-or-device | mobile | ui-modernisation | 3 | S | Check the composer above a soft keyboard and iPad landscape on real devices | A phone gate left unmeasured; needs a soft keyboard and an iPad; L-ui-modernisation-8 |
| BL-device-and-owner-63 | needs-owner-or-device | performance | ui-modernisation | 1 | S | Verify paused background art and freed GPU memory on a minimised Windows window | Hardware audit 2026-11-14: genuine, needs a device or a person; L-ui-modernisation-21 |
| BL-device-and-owner-64 | needs-owner-or-device | companions | ui-modernisation | 2 | S | Verify the desktop pet on-top, transparency and DPI on Windows and macOS | Hardware audit 2026-11-14: genuine, needs a device or a person; L-ui-modernisation-23 |
| BL-device-and-owner-65 | needs-owner-or-device | filing | ui-modernisation | 2 | S | Check Tidy's 'Tags Atlas added' review against tags a real model wrote | Hardware audit 2026-11-14: genuine, needs a device or a person; L-ui-modernisation-32 |
| BL-device-and-owner-66 | needs-owner-or-device | mobile | ui-modernisation | 1 | S | Check the unslop findings 5 to 12 on a real phone in dark | Hardware audit 2026-11-14: genuine, needs a device or a person; L-ui-modernisation-34 |
| BL-device-and-owner-67 | needs-owner-or-device | companions | ui-modernisation | 1 | S | Set a diagonal resize cursor over the desk companion size handle on X11 and check it on an X11 desktop | Windows has it (runner.py _hit_cursor, host.py _cursor); x11.py sets no cursor; needs an X11 session; L-ui-modernisation-45 |
| BL-device-and-owner-68 | duplicate | - | - | - | - | - | Same issue as BL-device-and-owner-8 (Atlas head pat lifts the figure 30 px, L745 and L-ui-modernisation-55); survivor BL-device-and-owner-8 |
| BL-device-and-owner-69 | needs-owner-or-device | companions | ui-modernisation | 3 | M | Run the desk companion fixes (1670, 1683, 1696, 1719, 1721) on real Windows | Built and measured on FakeWin32 and Xvfb only; W15; L-ui-modernisation-56 |
| BL-device-and-owner-70 | needs-owner-or-device | chat-ai | chat | 3 | M | Serve a 7B instruct model and re-run the plan, calculate and ask_user evals (bar 2 of 2 each) | 1.5B scored 0 of 2 on plan, calculate and ask_user; needs hardware for a 7B model; L827b, L828b, L829b |
| BL-device-and-owner-71 | needs-owner-or-device | chat-ai | chat | 2 | S | Have a person type twenty phone-style questions into the noisy-question fixture | tests/fixtures/composer/noise_741.json (119 questions) was written by the model that built the reader; L160b |
| BL-device-and-owner-72 | needs-owner-or-device | chat-ai | chat | 3 | S | Compare a reopened Ask answer's stored grounding with a fresh stream to find the dropped citation markers | Fake-model repro tests/test_citation_after_heading.py keeps the markers; needs the owner's notebook; L-chat-11b |
| BL-device-and-owner-73 | needs-owner-or-device | chat-ai | chat | 2 | M | Run the composer with a real embedder, a screen reader and a de-DE locale | Real 1.5B driven at seven widths; needs an embedding GGUF, NVDA or VoiceOver; L821b, L842b |
| BL-device-and-owner-74 | needs-owner-or-device | mobile | chat | 2 | S | Open the app on an iPad and an Android tablet and check the chat input and Send with the keyboard up | Headless touch at four tablet sizes showed no overflow; L841b |
| BL-device-and-owner-75 | open | chat-ai | chat | 3 | M | Keep an act sentence on the engine path on tiny and small model tiers so its card shows in under 1 s | api/chat_service.py:310 _plan_turn hands every act to the agent when a model is up; 'Remind me on Friday' took 110 s on the 1.5B; no tier check; not in LEDGER; L826b |
| BL-device-and-owner-76 | needs-owner-or-device | chat-ai | chat | 2 | L | Run the 26 built-in skills and 78 fixture cases on a real model, quiet machine, and write skill_rates.json | Needs hours of a quiet machine; L830b, L849b, L250b |
| BL-device-and-owner-77 | needs-owner-or-device | desktop-packaging | general | 3 | M | Watch package-download progress and the splash Minimise and Close on a real Windows 11 install | installer.iss writes pending-extras.txt; tests/test_installer_progress_l587.py is fake only; L587b |
| BL-device-and-owner-78 | needs-owner-or-device | shell-settings | general | 1 | S | Print the manual on paper, check iOS zoom on the name field and record real-model eval rates | tests/test_manual_print_output.py covers a Chromium PDF; needs a printer, an iPhone and a model; L915b, L974b, L975b |
| BL-device-and-owner-79 | needs-owner-or-device | chat-ai | general | 2 | M | Run Silero VAD on three real recordings, compare WER with and without it, and rate clipped word edges | ai/vad.py and the vad bundle built; tests/test_vad_87.py needs the model file; needs a human ear; L691b |
| BL-device-and-owner-80 | needs-owner-or-device | performance | ui-modernisation | 2 | M | Re-measure the Settings nav keys at 4x CPU on the owner's Windows desktop | Three attempts done, 20 of 22 items under 100 ms; Windows re-measure stays; L-world-class-355 |
| BL-sweeps-triaged-a-1 | open | companions | world-class | 1 | M | Fix the large view's arms starting 130 degrees from rest at 300 ms (viewerpose sweep) | Measured 3 of 3 runs, arms 159 and -158 against rest 28 and -50; cause not found; not in LEDGER; L-world-class-413 |
| BL-sweeps-triaged-a-2 | open | companions | world-class | 2 | M | Cut Atlas mood effects to under 1.5 paints and 2 layouts a second (atlasmoodfx sweep) | Measured 81 paints a second and 23 layouts a second; relates to L-world-class-390 |
| BL-sweeps-triaged-a-3 | open | companions | world-class | 1 | S | Fix the lie walk out-step measuring 12.3 against the limit of 12 (companionacts sweep) | Measured on the real walk; limit not loosened; not in LEDGER |
| BL-sweeps-triaged-a-4 | open | tests-ci | world-class | 1 | S | Seed the gaze target so the companiongaze left-side case stops flaking under load | Passes some runs, fails others; not in LEDGER |
| BL-sweeps-triaged-a-5 | open | tests-ci | world-class | 1 | M | Triage the 11 companion sweeps and five throwfates cases not examined in the 2026-11-21 pass | Names: viewerclash, companionsleeptab, locomotion, perchwords, perchall and others; BACKLOG-only |
| BL-sweeps-still-fai-1.a | open | whiteboard | world-class | 1 | M | Fix the board sweeps still failing: mapmorezoom (42 px off), toolgrid (448.72 px), connlabel (no button) | Failed both runs 2026-11-22; BACKLOG-only; L-world-class-413 |
| BL-sweeps-still-fai-1.b | needs-owner-or-device | design-system | whiteboard | 1 | S | Owner decides which shape the board's history and present bars take (card radius or pill) for wbrail | wbrail: bars draw card radius and 8 px padding while the tool row and zoom are pills; a design call |
| BL-sweeps-still-fai-2 | open | tests-ci | ui-modernisation | 1 | M | Fix the shell and notes sweeps still failing: verify1011, laptopfold, iphone1011, anchorsmotion and more | Failed two measured runs 2026-11-22; BACKLOG-only |
| BL-sweeps-still-fai-3 | duplicate | - | - | - | - | - | viewerpose, atlasmoodfx, companionacts and the not-triaged list are BL-sweeps-triaged-a-1, a-2, a-3 and a-5; the rest is row 3.a |
| BL-sweeps-still-fai-3.a | open | companions | world-class | 1 | S | Fix the companion sweeps atlasaura, companioneyes (pupil edge, 2 of 16 samples) and the peekdown exit | Failed two measured runs 2026-11-22; companioneyes worst 0.13; BACKLOG-only |
| BL-parked-from-ledg-1 | duplicate | - | - | - | - | - | Same as BL-owner-input-from-1 (Fable whole-app review, L-general-31) |
| BL-placed-from-idea-18 | duplicate | - | - | - | - | - | Same as BL-placed-from-idea-1, which is built (agent.py:200, plan_writes.py:79, chat-agent-late.js:91) |
| BL-placed-from-idea-19 | needs-owner-or-device | harness | chat | 2 | L | Owner decides whether the agent may drive the screen with a visible border and a cancel | Agent does not drive the UI; popup agent and activity monitor exist; an owner decision (LEDGER L-chat-830 is from the 2026-12-19 audit) |
| BL-placed-from-idea-20 | duplicate | - | - | - | - | - | Same as BL-placed-from-idea-3, which is built (skills.py:995) |
| BL-placed-from-idea-21 | duplicate | - | - | - | - | - | Same as BL-placed-from-idea-12 (diff before an unattended librarian edit) |
| BL-placed-from-idea-22 | duplicate | - | - | - | - | - | Same as BL-placed-from-idea-13 (scheduled sweep of unused uploads) |
| BL-placed-from-idea-23 | owned | - | - | - | - | - | L-ui-modernisation-469 (open): companion act restyle forced by nameMarkBuddyBlend, 450 to 928 elements; the cheer 386-element restyle is the same cost |
| BL-blocked-hardware-1 | duplicate | - | - | - | - | - | Same as BL-device-and-owner-50 (L897 phone toggle first frames) |
| BL-blocked-hardware-2 | duplicate | - | - | - | - | - | Aggregate list; L897 to L909 and L-ui-modernisation-8, -21, -23 are BL-device-and-owner-50 to 64; the rest is 2.a and 2.b |
| BL-blocked-hardware-2.a | needs-owner-or-device | docs-process | general | 1 | S | Retake the README OCR screenshot with Tesseract in the current dark theme | Needs a Tesseract binary (seed-ocr.js removed); L900, L917 |
| BL-blocked-hardware-2.b | needs-owner-or-device | mobile | ui-modernisation | 1 | S | Verify phone tab scroll-to-top under reduced motion on a device | L906 covers safe-area insets only; L-ui-modernisation-18 |
| BL-blocked-hardware-3 | duplicate | - | - | - | - | - | Aggregate of 69 world-class rows; L957 to L981 overlap BL-world-class-plan-53 to 70 and BL-device-and-model; the unlisted ones are 3.a |
| BL-blocked-hardware-3.a | needs-owner-or-device | tests-ci | world-class | 2 | L | Run the remaining world-class device and real-model checks (L916 to L982) one by one | Each needs a real model, Windows or macOS machine, touch device or a person; the rows are only in BACKLOG (LEDGER has none) |
| BL-blocked-hardware-4 | duplicate | - | - | - | - | - | L983, L-general-19, L-general-23 and L-general-29 are BL-device-and-model-5, -2, -3 and -4; L-general-38 is 4.a |
| BL-blocked-hardware-4.a | needs-owner-or-device | performance | general | 1 | S | Measure ocrScheduleFitDock's forced layout with the real Tesseract engine on a scan at 390 px | library.js:7682 memoised fit already built; needs the engine and a scanned page; L-general-38 |
| BL-blocked-hardware-5 | open | tests-ci | general | 1 | M | Run reach.js depth 3 and 4 in SHARD2 passes of 600 s each on a quiet machine | scratchpad/ui-sweeps/reach.js takes SHARD2=i/n; about 40 runs needed; no LEDGER row; L-general-77 |
| BL-blocked-hardware-6 | needs-owner-or-device | security-privacy | general | 2 | S | Sign in from a real remote client such as claude.ai through a tunnel and approve in Settings | Needs the owner's machine and a real remote client; steps in docs/MCP.md; L-general-77 (was L-general-64) |
| BL-blocked-hardware-7 | needs-owner-or-device | companions | general | 2 | S | Confirm on Windows that the corner loop is gone and the hang to a new title bar does not loop | core/overlay/engine.py _step_aside; L-general-104 |
| BL-blocked-hardware-8 | needs-owner-or-device | performance | ui-modernisation | 2 | M | Re-measure the owner's 2026-10-27 Windows lag lines: Timeline first load, tab onclick, status.js boot | Not reproduced at 4x CPU (lagbudget.js); needs the owner's Windows lag log; L-ui-modernisation-273 |
| BL-blocked-hardware-9 | needs-owner-or-device | companions | ui-modernisation | 3 | M | Owner checks the desk companion items 1645, 1670, 1683, 1696(j) and 1721(c) on real Windows | 67 sub-items classified built 2026-12-05; L-ui-modernisation-279 |
| BL-blocked-hardware-10 | needs-owner-or-device | companions | general | 2 | S | Time a real desk frame draw on Windows (48 frames took 70.2 s before batching) | frontend/js/desk-frames.js deskFramesNext; Chromium 250 ms round trip 35.3 s to 5.5 s; L-general-101 |
| BL-blocked-hardware-11 | duplicate | - | - | - | - | - | Safe-area insets are BL-device-and-owner-58; the reduced-motion scroll-to-top is BL-blocked-hardware-2.b (L-ui-modernisation-280) |
| BL-blocked-hardware-12 | needs-owner-or-device | desktop-packaging | general | 2 | S | Build the Docker image and run compose on a machine with a daemon, then check /mcp over loopback | docker/Dockerfile and compose.yaml exist; no daemon here; steps in docs/DOCKER.md; L-general-108 |
| BL-blocked-hardware-13 | needs-owner-or-device | import-export-backup | general | 1 | S | Re-measure RapidOCR box positions on a real scan after the merged input preparation | src/tessellate/core/ocr.py _rapidocr_prepared; needs a real scan and RapidOCR; L-general-107 |
| BL-blocked-hardware-14 | needs-owner-or-device | performance | ui-modernisation | 1 | S | Re-measure the 12-05 lag-log handlers on the owner's Windows window with Event Timing and LoAF | None reproduced on Linux at 1x; L-ui-modernisation-313 |
| BL-blocked-hardware-15 | needs-owner-or-device | companions | general | 1 | S | Check on Windows that a cold start over 10 s closes the late window and keeps the custom companion look | tests/test_overlay_late_start_114.py and test_desk_look_fallback_114.py are fakes; L-general-116 |
| BL-parked-from-ledg-2 | open | security-privacy | general | 3 | L | Seal a private note's tags in the tag list, audit log, revisions, search index and backups | Guide's encryption topic only says tags are plain text; no vault read of tags; not in LEDGER; L-general-121 |
| BL-parked-from-ledg-3 | open | design-system | ui-modernisation | 1 | M | Fold the nine shell width breakpoints between 1100 and 1500 onto the 600, 820 and 1100 scale | A resize crossing one restyles about 2,900 elements; needs a design pass; not in LEDGER; L-ui-modernisation-406 |
| BL-parked-from-ledg-4 | open | performance | general | 2 | L | Cut the first style and layout of a just-shown pane by building fewer elements per pane | Notes 1,107 elements 77 ms, Library 32 to 69 ms at 4x; :has() removal and content-visibility did not help; L-general-549 |
| BL-parked-from-ledg-5 | open | documents | documents | 1 | M | Cut the 14 to 37 ms page reflow when focus mode toggles | contain and content-visibility tried without effect; not in LEDGER; L-documents-238 |
| BL-asked-for-by-the-1 | owned | - | - | - | - | - | L-documents-264 (open: screensaver after the idle lock, joined with this entry) and L-documents-265 (the companion's home scene) |
| BL-asked-for-by-the-2 | open | design-system | ui-modernisation | 2 | S | Make the Library All dock and its items share one panel look like the other sub-tabs | Measure then use DESIGN.md's dock recipe; no HISTORY or LEDGER entry; not in LEDGER |

## Counts per verdict (rows, including splits)

- built: 10
- duplicate: 16
- needs-owner-or-device: 137
- not-work: 3
- open: 31
- owned: 2

Total rows: 199 for 193 entries.

## Could not decide

- BL-placed-from-idea-12 and 21: autonomous.py chose review-after with Undo over a dry run; unsure whether the last-pass list already shows a diff, judged open.
- BL-placed-from-idea-10: status error level exists in status-ai-pill.js; whether a person can reach it in the UI was not driven, judged built.
- BL-placed-from-idea-1 and 18: chat shows an edit diff on the change row; documents suggestion flow not checked, judged built.
- BL-blocked-hardware-3 and BL-world-class-plan rows: L916 to L982 not matched one by one; unlisted rows grouped in 3.a.
- BL-lag-rows-measure-5 and BL-device-and-owner-67: judged needs-owner (decision or X11 desktop) though a code change is possible.
- BL-device-and-owner-46 to 49: judged open code work; art or a human eye may be needed.
