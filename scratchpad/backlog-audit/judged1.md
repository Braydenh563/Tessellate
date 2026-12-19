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
