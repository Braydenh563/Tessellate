# Audit 1222, share 2 (a2, a3, b2, b3, c2, c3): every finding

Id is the file and the finding's order in it. "fixed" means already fixed on this branch before this pass.

| id | verdict | evidence |
|---|---|---|
| a2-1 | fixed | database_manager.py secure_delete on every connection; private_files.py scrub and clear_copies |
| a2-2 | fixed | skills.js offers "Replace older backups?" |
| a2-3 | fixed | nearest_title.py narrows; search_manager.py _word_for_stem skips deleted and private |
| a2-4 | fixed | routes_auth.py _client_key |
| a2-5 | fixed | idea built: entry/private_check.py |
| a2-6 | fixed | settings-pane-tools.js exports paneTabsStrip |
| a2-7 | fixed | note-edit-kept.js; test_private_drafts_sealed |
| a2-8 | fixed | skills.js askPrivateExport, leave_private |
| a2-9 | fixed | routes_backups.py mark_interrupted(restored=True); settings.js running flag |
| a2-10 | fixed | app-import.js says "is not Markdown" / "is not a text file" |
| a2-11 | fixed | recognise_days.py |
| a2-12 | fixed | composer_happened.py |
| a2-13 | fixed | library-selectbars.js dispatches with bubbles |
| a2-14 | fixed | idea built: "What this browser keeps" (settings.html) |
| a2-15 | fixed | repo/documents.py record_revision keeps cuts |
| a2-16 | fixed | documents-templates.js recordTabVisit on first save |
| a2-17 | fixed | templates use list items for label lines |
| a2-18 | larger | idea, not built: no three-way merge in documents-save.js |
| a2-19 | fixed | test_board_history |
| a2-20 | fixed | lockNow reloads the page (app.js) |
| a2-21 | fixed | test_shell_audit_1222 |
| a2-22 | fixed | whiteboard-render-more.js links use wbDefaultInk |
| a2-23 | fixed | test_shell_audit_1222 |
| a2-24 | fixed | test_shell_audit_1222 |
| a2-25 | fixed | group by theme zooms to its frames; stickies to mind map opens the map (whiteboard-map-stamps.js) |
| a3-1 | fixed | test_slash_search_a3 |
| a3-2 | fixed | graph-canvas-regions.js |
| a3-3 | fixed | CHANGELOG: first map at 500 notes 0.6 s |
| a3-4 | fixed | graph.js Enter on tags |
| a3-5 | fixed | link card wraps (CHANGELOG) |
| a3-6 | fixed | graph-render.js zoom floor |
| a3-7 | fixed | prefs.js toLocaleString; test_plural_helper |
| a3-8 | fixed | idea built: graph-canvas-bubbles.js |
| a3-9 | fixed | documents-code-run.js capture-phase panel chords |
| a3-10 | fixed | documents-code-run.js preview starts no job |
| a3-11 | fixed | phone gutter (CHANGELOG) |
| a3-12 | fixed | library-lazy.css phone run panel head |
| a3-13 | fixed | documents-code-run.js capture-phase panel chords |
| a3-14 | fixed | sandbox_page.html confirm shim |
| a3-15 | fixed | documents-code-check.js JS globals; test_code_panel_a3_1222 |
| a3-16 | fixed | test_code_panel_a3_1222 |
| a3-17 | fixed | test_code_panel_a3_1222 |
| a3-18 | fixed | test_code_panel_a3_1222 |
| a3-19 | fixed | line number contrast (CHANGELOG) |
| a3-20 | larger | idea, not built: the Console tab loads no definitions before a run (documents-code-run.js) |
| a3-21 | fixed | recognise_days.py |
| a3-22 | fixed | manager_text.display_title, task_lines; test_task_lines |
| a3-23 | fixed | toast-place.js; test_toast_keeps_clear |
| a3-24 | fixed | test_meeting_card_glance, test_blank_meeting_preview |
| a3-25 | fixed | test_statistics_ask_1319 |
| a3-26 | fixed | statistics keys |
| a3-27 | fixed | test_sketch_pad |
| a3-28 | fixed | test_translate_sheet_once_1222 |
| a3-29 | fixed | upload picture (CHANGELOG) |
| a3-30 | larger | idea, part built: meetings-wrap.js wrap-up carries tasks to the next meeting; no empty-agenda or no-owner flags |
| a3-31 | fixed | lockNow reloads the page (app.js) |
| a3-32 | fixed | 07-whiteboard-misc.css; test_fab_keeps_off |
| a3-33 | fixed | test_ux_1031_targets |
| a3-34 | fixed | test_missing_document |
| a3-35 | fixed | 07-whiteboard-misc.css: New note button hidden outside the list |
| a3-36 | fixed | 07-whiteboard-misc.css: hidden in an empty notebook |
| a3-37 | fixed | test_long_note_save_linear |
| a3-38 | fixed | entry-card.js favourite refreshes one card |
| a3-39 | larger | notes-list-load.js pages every preview on each start; needs a kept list or /entries/changes |
| a3-40 | fixed | idea built: test_long_note_save_linear |
| a3-41 | fixed | test_slash_search_a3 |
| a3-42 | fixed | palette: settings-pane-tools.js exports paneTabsStrip |
| a3-43 | fixed | prefs.js toLocaleString |
| b2-1 | fixed | search/date_words.py with_the_words |
| b2-2 | fixed | repo/references.py |
| b2-3 | fixed | test_reminder_phrases_1222 |
| b2-4 | fixed | test_search_finds_1222 |
| b2-5 | fixed | test_search_finds_1222 |
| b2-6 | fixed | shelves.py cache |
| b2-7 | fixed | test_export_folder_chats |
| b2-8 | fixed | repo/contacts.py: a private contact's name is never written to entities |
| b2-9 | fixed | entry/private_tags.py forget_unshared, run at start and on lock changes |
| b2-10 | fixed | skills.js askPrivateExport unlocks first or leaves private notes out |
| b2-11 | fixed | test_export_front_matter |
| b2-12 | fixed | long backup name handled (ENAMETOOLONG) |
| b2-13 | larger | idea, not built: recognise_reminders.py readings show no day toggles for doubtful words |
| b2-14 | fixed | settings-pane-tools.js exports paneTabsStrip |
| b2-15 | fixed | same, with the Ctrl+P search fix |
| b2-16 | fixed | recognise_reminders asks; test_quickadd_edit_642 |
| b2-17 | fixed | test_quickadd_edit_642 |
| b2-18 | fixed | linked notes left out of "Forgotten, and close to this" (CHANGELOG) |
| b2-19 | fixed | test_unlock_keeps_the_page |
| b2-20 | fixed | settings-models.js "In use" |
| b2-21 | fixed | routes_auth.py set-up race; test_setup_race |
| b2-22 | larger | idea, not built: panel still in note-panels.js; its repeats (b2-18) are gone |
| b2-23 | fixed | documents-save.js offers the link rename |
| b2-24 | fixed | documents-live-table.js docTableTypedPipe |
| b2-25 | fixed | documents-word.js |
| b2-26 | fixed | test_grammar_slips_1222 |
| b2-27 | fixed | test_grammar_slips_1222 |
| b2-28 | fixed | test_shortcode_times_1222 |
| b2-29 | fixed | wrapped cell text lines up (CHANGELOG) |
| b2-30 | fixed | editor.js menu order |
| b2-31 | fixed | icon-picker.js |
| b2-32 | fixed | print-dialog.js: HTML carries only the style row |
| b2-33 | larger | idea, not built: same as a2-18 (three-way merge) |
| b2-34 | fixed | test_board_hands |
| b2-35 | fixed | test_board_hands; whiteboard-gesture.js |
| b2-36 | fixed | whiteboard.js type to label |
| b2-37 | fixed | words typed while the item saves are kept (CHANGELOG; wbHoldTyping) |
| b2-38 | fixed | no outline when presenting or exporting (CHANGELOG) |
| b2-39 | fixed | whiteboard-export.js wbSvgFace |
| b2-40 | fixed | large phone map opens at 55% with first branches (CHANGELOG) |
| b2-41 | fixed | whiteboard-hints.js wording and placeToolHint |
| b2-42 | fixed | phone tool sheet grid; tips drop when it opens (CHANGELOG) |
| b2-43 | fixed | whiteboard-undo.js; empty text boxes are removed |
| b2-44 | fixed | whiteboard-boards.js fetchWhiteboardState.opening names the coming board |
| b2-45 | fixed | export dialog no longer promises a library copy |
| b2-46 | larger | idea, part built: formats grouped in whiteboard-export.js; no fold or last-used choice |
| b2-47 | fixed | composer_how_often.py |
| b2-48 | larger | "how often" half fixed; "who is on the hiring panel" with no panel note still adds "hire a car" (composer) |
| b2-49 | fixed | probed 2026-12-26: both questions answer in full sentences |
| b3-1 | fixed | test_graph_force_return_b3 |
| b3-2 | fixed | test_graph_export_png_b3 |
| b3-3 | fixed | graph-canvas-motion.js redraws the minimap |
| b3-4 | not a fault | owner asked for fewer names (0.3.31); graph-canvas.js GC_LABEL_ALL_SMALL |
| b3-5 | fixed | leader lines removed (CHANGELOG) |
| b3-6 | fixed | graph_topics.tags_of returns none for a private note |
| b3-7 | fixed | positions held on return; test_graph_focus_exit |
| b3-8 | fixed | topic outlined only where its notes sit together; test_graph_colour_words_b3 |
| b3-9 | fixed | Cluster legend says tags join too (CHANGELOG) |
| b3-10 | fixed | graph-search.js matches tags |
| b3-11 | fixed | test_link_all_sure (its stale Guide assertion corrected in this pass) |
| b3-12 | fixed | graph-canvas-select.js passes the selection as excluded |
| b3-13 | fixed | gcFitInsets keeps arcs and the hint clear of toolbar and legend |
| b3-14 | fixed | legend is a watched overlay; gcRefitForPanels |
| b3-15 | fixed | graph-canvas-legend.js names |
| b3-16 | fixed | graph-canvas-scene.js writes "Dec 22, 2026" |
| b3-17 | fixed | idea built: fewer than two categories colours by first tag |
| b3-18 | fixed | library-lazy.css isolation |
| b3-19 | fixed | run-tests.js, run-core.js |
| b3-20 | fixed | own code run is a watched "user" job (jobruns.py USER_KINDS), so Activity stays shut |
| b3-21 | fixed | library-lazy.css pinned lines |
| b3-22 | fixed | documents-view.js |
| b3-23 | fixed | run-core.js keeps first and last lines |
| b3-24 | fixed | documents-templates.js blank file |
| b3-25 | fixed | documents-code-format.js formats Python with Ruff |
| b3-26 | fixed | sandbox_page.html alert shim |
| b3-27 | fixed | documents-code-tools.js: Run stays live and offers the runner |
| b3-28 | fixed | settings-packages.js "Install" confirm; extras.py queues the second |
| b3-29 | fixed | test_code_lows_2129 |
| b3-30 | fixed | Input box shows on Output only (CHANGELOG) |
| b3-31 | fixed | documents-code-check.js JS globals |
| b3-32 | larger | idea, not built: no notebook object for js/py runs (run_sandbox.py, run-core.js) |
| b3-33 | fixed | test_meeting_start_focus_1222 |
| b3-34 | fixed | test_statistics_ask_1319 |
| b3-35 | fixed | composer_write.py |
| b3-36 | fixed | test_private_words_in_lists |
| b3-37 | fixed | finder and Notes filter say private notes are not searched (search.js, notes-lazy.js) |
| b3-38 | fixed | composer_write.py |
| b3-39 | fixed | measured: writing box top 381 of 844, 433 of 740 |
| b3-40 | fixed | test_statistics_ask_1319 |
| b3-41 | fixed | test_composer_lint_lchat227 |
| b3-42 | fixed | test_files_upload_copy_1222 |
| b3-43 | fixed | test_task_lines |
| b3-44 | fixed | test_lock_setup_note_short_ui4 |
| b3-45 | larger | idea, not built: New meeting lists nothing still open with those people (meetings.js) |
| b3-46 | fixed | status-hide.css gives the hidden bar its own height |
| b3-47 | fixed | test_timeline_table_today |
| b3-48 | fixed | forced-colors-lazy.css; test_forced_colors_s15 |
| b3-49 | fixed | test_toast_keeps_clear |
| b3-50 | fixed | test_note_editor_shows_whole |
| b3-51 | fixed | test_move_to_bin_wording |
| b3-52 | fixed | test_blank_meeting_preview |
| b3-53 | fixed | test_note_editor_shows_whole |
| b3-54 | fixed | 00-tokens-shell.css: Timeline keeps the page width |
| b3-55 | fixed | measured at 720x450: no label cut; sidebar grows with text (test_sidebar_text_size_l3132) |
| b3-56 | fixed | test_chatview_reading_1222 |
| b3-57 | fixed | dashboard-activity.js renderDashboard.grown redraws whole-notebook widgets only |
| b3-58 | fixed | notes-list-load.js light pages |
| b3-59 | fixed | one box pass per selection change (CHANGELOG, L-general-493, 3290) |
| b3-60 | fixed | Ctrl+K: settings-pane-tools.js exports paneTabsStrip |
| c2-1 | fixed | entry/private_tags.py |
| c2-2 | fixed | test_backup_two_at_once |
| c2-3 | fixed | shelves.py cache |
| c2-4 | fixed | routes_settings.py: mcp_writes_enabled is this-computer only |
| c2-5 | fixed | idea built: test_private_words_everywhere |
| c2-6 | fixed | settings-pane-tools.js exports paneTabsStrip |
| c2-7 | fixed | test_reminder_phrases_1222 |
| c2-8 | fixed | test_phone_note_chips_keep_words |
| c2-9 | larger | idea, not built: app.js lazyScript resolves false with no message |
| c2-10 | fixed | repo/documents.py keeps the version |
| c2-11 | fixed | docexport.to_plain_text; probed the audit's six lines, unchanged |
| c2-12 | fixed | docview.py reads through textdecode |
| c2-13 | fixed | test_double_underscore_1222 |
| c2-14 | fixed | test_doc_export_dialog_l316 |
| c2-15 | fixed | whiteboard-render-more.js wbDefaultInk |
| c2-16 | fixed | phone map opens fitted or on its first branches (CHANGELOG) |
| c2-17 | fixed | whiteboard-pan.js says no better name was found |
| c2-18 | fixed | export dialog no longer promises a library copy |
| c3-1 | fixed | graph-canvas-frame-more.js names on-screen dots only |
| c3-2 | fixed | graph-canvas-regions.js; hint stands above the legend |
| c3-3 | fixed | ai/meaning_map.py |
| c3-4 | fixed | graph-canvas-motion.js |
| c3-5 | fixed | graph-render.js hues far apart |
| c3-6 | fixed | test_graph_suggest_and_menu_b3 |
| c3-7 | fixed | test_graph_suggest_and_menu_b3 |
| c3-8 | larger | idea, not built: toolbar count shows no "N unlinked" (graph.js) |
| c3-9 | fixed | documents-complete.js docCompleteRowsAt is prose only |
| c3-10 | fixed | test_private_words_in_lists |
| c3-11 | fixed | code-run is a "user" job (jobruns.py) |
| c3-12 | fixed | library-lazy.css isolation |
| c3-13 | fixed | run_sandbox.py end_run_job; "Stopped" (CHANGELOG) |
| c3-14 | fixed | library-lazy.css: counts step aside for the runner notice |
| c3-15 | larger | idea, not built: no "Save output as note" on the run panel |
| c3-16 | fixed | status-hide.css |
| c3-17 | fixed | settings-pane-tools.js exports paneTabsStrip |
| c3-18 | fixed | measured at 720x450: no Quick access label cut |
| c3-19 | fixed | measured at 360x740: writing box top 433 |
| c3-20 | larger | idea, not built: no sweep pressing each global shortcut on a fresh load |
| c3-21 | fixed | test_sync_carries_1222 |
| c3-22 | fixed | test_sync_carries_1222 |
| c3-23 | fixed | test_sync_links_1222 |
| c3-24 | fixed | test_sync_carries_1222 |
| c3-25 | fixed | test_sync_carries_1222 |
| c3-26 | fixed | test_library_activity_scope_items |
| c3-27 | fixed | test_library_activity_scope_items |
| c3-28 | fixed | test_statistics_ask_1319 |
| c3-29 | fixed | test_statistics_ask_1319 ("last December", missed reminders) |
| c3-30 | fixed | test_private_words_in_lists |
| c3-31 | fixed | onboarding.js recovery button is ghost; one filled button |
| c3-32 | fixed | test_offline_promise |
| c3-33 | fixed | idea built: sync_left.py; test_sync_left_1222 |
| c3-34 | fixed | test_filter_draws_once_1222 |
| c3-35 | fixed | bundles warmed on intent (lazy-entries.js warmOnFirst); test_notes_first_show_1222 |
| c3-36 | fixed | library.html copy states no order |
