// lazy-entries.js: the lazy loader's table, every bundle and the files it is,
// and the rows and stand-ins that came out of app.js for its gzip cap. Loads
// straight after app.js: later scripts name these functions at load (a widget
// table's `render`, a listener), so the stand-ins must exist.
//: **A tab's code arrives when the tab does** (WORLD_CLASS_PLAN A1): most sessions never open the boards, the documents or the graph.  Two bundles, not five: library.js draws the boards from whiteboard.js and the documents from documents.js, and both call back into it, so splitting that cycle would only load two thirds of it and wait for the rest. The graph pair has no edge into it.  `async = false` on an inserted script keeps them in document order.
const LAZY_MODULES = {
  //: The image viewer (2026-09-27, the boot-script gzip budget): see lightbox-view.js's header.
  lightbox: ["/js/status-late.js", "/css/lightbox-lazy.css", "/css/value-field.css", "/js/picture-name.js", "/js/value-field.js", "/js/media-busy.js", "/js/lightbox-view.js", "/js/lightbox-film.js", "/js/lightbox-zoom.js", "/js/lightbox-pages.js", "/js/lightbox-read.js", "/js/lightbox-info.js", "/js/lightbox-doc.js", "/js/lightbox-keys.js"],
  //: Run, preview and test for a code document (DOCUMENTS_PLAN 23, D1): the protocol and its languages, loaded on the first Run.
  run: ["/js/run-core.js", "/js/run-tests.js", "/js/run-debug.js"],
  editConflict: ["/js/edit-conflict.js"],
  //: Fetched on the first turn of a wheel, below.
  wheelShield: ["/css/wheel-shield-lazy.css", "/js/wheel-shield.js"],
  categories: ["/js/phone-shell-late.js", "/js/notes-list-late.js", "/js/notes-list-view-late.js", "/js/sidebar-more.js", "/js/categories-panel.js", "/js/category-look.js"],
  //: The tag manager and the bulk tag dialog (INBOX 447): see tag-manager.js.
  tagManager: ["/js/phone-shell-late.js", "/js/tag-manager.js"],
  //: The menus a note card's category and tag chips open: see chip-menus.js.
  chipMenus: ["/js/item-words.js", "/js/note-cards-late.js", "/js/chip-menus.js"],
  noteHistory: ["/js/note-history.js"],
  //: The chart maker (ask-chart.js).
  chartMaker: ["/css/utilities-lazy.css", "/js/sheets-selects-late.js", "/js/ask-chart.js"],
  askHistory: ["/js/capture-ask-late.js", "/js/chat-agent-late.js", "/js/status-late.js", "/js/notes-list-late.js", "/js/timeline-late.js", "/js/notes-list-view-late.js", "/js/chat-attach-late.js", "/js/item-words.js", "/js/note-cards-late.js", "/js/citation-peek.js", "/js/shell-reminders-late.js", "/css/moved-lines-lazy.css", "/js/moved-lines.js", "/js/entry-card.js", "/js/answer-kit.js", "/js/answer-cite.js", "/js/answer-sources.js", "/js/answer-ground.js", "/js/answer-tools.js", "/js/ask-history.js", "/js/sheets-selects-late.js", "/js/ask-chart.js"],
  //: The Ask box's Use AI switch (ask-compose.js), preloaded below.
  wikiPeek: ["/js/capture-ask-late.js", "/js/citation-peek.js", "/js/wiki-peek.js"],
  askCompose: ["/css/ask-compose-lazy.css", "/js/capture-ask-late.js", "/js/status-late.js", "/js/chat-late.js", "/js/notes-list-late.js", "/js/timeline-late.js", "/js/notes-list-view-late.js", "/js/chat-attach-late.js", "/js/item-words.js", "/js/note-cards-late.js", "/js/chat-agent-late.js", "/js/citation-peek.js", "/js/shell-reminders-late.js", "/css/moved-lines-lazy.css", "/js/moved-lines.js", "/js/entry-card.js", "/js/answer-kit.js", "/js/answer-cite.js", "/js/answer-sources.js", "/js/answer-ground.js", "/js/answer-tools.js", "/js/ask-compose.js", "/js/ask-digest.js", "/js/ask-browser.js"],
  //: Notes, Questions (questions-view.js), behind two stand-ins.
  questionsView: ["/css/questions-lazy.css", "/js/capture-ask-late.js", "/js/questions-view.js"],
  //: Notes, Goals (goals-view.js).
  goalsView: ["/css/goals-lazy.css", "/js/capture-ask-late.js", "/js/pick-row.js", "/js/tasks-acts.js", "/js/row-select.js", "/js/list-kit.js", "/js/goals-view.js"],
  settingsData: ["/js/status-late.js", "/js/settings-backups.js", "/js/settings-data.js", "/js/settings-exports.js"],
  //: Also in settingsControls: settings-find.js reads `settingsSectionText` without the Settings window.
  settingsUi: ["/js/settings-pane-tools.js", "/js/help-page.js", "/js/meaning.js", "/js/settings-find.js", "/js/settings-models.js"],
  tagSuggest: ["/js/tag-suggest.js"],
  //: The NDJSON stream reader (L170), for streamed answers only.
  ndjson: ["/js/ndjson-read.js"],
  //: meaning.js first: suggestions use its words (L199).
  searchSuggest: ["/js/picture-name.js", "/js/meaning.js", "/js/search-suggest.js"],
  //: The writing desk's model passes (compose, title, save as note); see writing-desk.js.
  writingDesk: ["/css/writing-desk-lazy.css", "/js/chat-agent-late.js", "/js/writing-desk.js"],
  //: An attachment card's click (INBOX 440 (2)): attachment-actions.js.
  attachments: ["/js/status-late.js", "/js/item-words.js", "/js/attachment-actions.js"],
  //: Tesseract's status line (INBOX 443 (3)): see ocr-engine.js.
  ocrEngine: ["/js/ocr-engine.js"],
  //: The "needs an optional package" notice (INBOX 1748): extra-notice.js.
  extraNotice: ["/js/extra-notice.js"],
  fieldClear: ["/js/field-clear.js", "/js/typing-boxes.js"],
  //: A date or time field's panel (Phase 12): see date-field.js.
  dateField: ["/css/date-field-lazy.css", "/js/date-field.js"],
  //: The app emblem as an assistant head (INBOX 463 (2)): assistant-avatar.js.
  assistantAvatar: ["/js/assistant-avatar.js"],
  //: Arranging the dashboard's Quick access row (INBOX 461): quick-access.js.
  quickAccess: ["/css/quick-access-lazy.css", "/js/screensaver-list.js", "/js/app-features.js", "/js/quick-access.js"],
  notesRail: ["/js/notes-list-late.js", "/css/page-aside-lazy.css", "/js/page-aside.js", "/js/notes-rail-spy.js"],
  //: The suggestions inbox (GRAPH_PLAN KG9): see suggestions-inbox.js.
  inbox: ["/css/goals-lazy.css", "/css/inbox-lazy.css", "/js/list-kit.js", "/js/phone-shell-late.js", "/js/suggestions-inbox.js", "/js/mention.js", "/js/other-names.js", "/js/entity-page.js", "/js/kept-numbers.js", "/js/link-types.js", "/js/pick-row.js", "/js/note-properties.js"],
  //: 2026-10-05 (gzip budget), the next seven: each file's header says why.
  reveal: ["/js/timeline-late.js", "/js/reveal-targets.js", "/js/shortcut-sheet.js", "/js/shortcut-fixed.js"],
  onboarding: ["/js/onboarding.js"],
  tour: ["/js/tour-sections.js", "/js/tour.js"],
  updates: ["/js/update-dialogs.js"],
  //: With the feature rows it lists (app-features.js).
  appPalette: ["/js/navigation-late.js", "/js/meaning.js", "/js/screensaver-list.js", "/js/app-features.js", "/js/palette-notes.js", "/js/palette-utility.js", "/js/app-palette.js"],
  notePanels: ["/js/notes-list-late.js", "/js/item-words.js", "/js/note-cards-late.js", "/js/note-panels.js", "/js/note-edit-kept.js", "/js/note-edit-panels.js", "/js/note-pick-preview.js"],
  attachTo: ["/js/picture-name.js", "/js/pick-row.js", "/js/chat-picker.js", "/js/attach-to.js"],
  vault: ["/js/vault-unlock.js"],
  //: The one icon and emoji picker, on first use (MINDMAP_PLAN decision 43): see icon-picker.js.
  iconPicker: ["/css/icon-picker.css", "/js/icon-picker.js", "/js/icon-picker-icons.js"],
  vf: ["/css/value-field.css", "/js/value-field.js"],
  //: The print dialog and the pages it shows (print-dialog.js's header).
  printer: ["/css/print-lazy.css", "/css/value-field.css", "/css/print-dialog-lazy.css", "/js/value-field.js", "/js/print-pages.js", "/js/print-dialog.js"],
  //: Settings groups, each file's header says which (WORLD_CLASS_PLAN rows 21 to 27).
  modelBench: ["/js/model-bench.js"],
  //: The web panel: web-clip.js, and its search, result rows and recents (web-results.js).
  webClip: ["/js/chat-late.js", "/js/web-panel.js", "/js/web-clip.js", "/js/web-results.js"],
  appImport: ["/js/status-late.js", "/js/app-import.js"],
  usageLedger: ["/css/usage-lazy.css", "/js/navigation-late.js", "/js/usage-ledger.js"],
  //: The Library list without the editors (audit FE-03(c)): they were about 900 KB gzipped. A document or a board brings the whole `library` surface.
  libraryList: ["/css/library-lazy.css", "/js/item-words.js", "/js/undo-store.js", "/js/picture-name.js", "/js/media-busy.js", "/js/notes-list-view-late.js", "/js/things-in-find.js", "/js/library-doc-types.js", "/js/library-log.js", "/js/library-render.js", "/js/library-cards.js", "/js/library-create-skills.js", "/js/library-skills-docs.js", "/js/filed.js", "/js/documents-actions.js", "/js/library-docs-images.js", "/js/library-ocr-reads.js", "/js/library-readings.js", "/js/library.js", "/js/library-link-groups.js", "/js/library-contents.js", "/js/library-contents-more.js", "/js/library-links.js", "/js/library-selectbars.js"],
  //: Capture's template picker (note-templates.js's header).
  noteTemplates: ["/js/picture-name.js", "/js/editor.js", "/js/note-templates.js"],
  quickAdd: ["/css/quickadd-lazy.css", "/js/shell-reminders-late.js", "/js/quickadd-lines.js", "/js/quickadd.js", "/js/quickadd-edit.js"],
  //: The Statistics page and This week (statistics.js's header).
  statistics: ["/css/utilities-lazy.css", "/js/navigation-late.js", "/js/sheets-selects-late.js", "/js/ask-chart.js", "/js/statistics.js"],
  utilities: ["/css/utilities-lazy.css", "/js/srs.js", "/js/shell-reminders-late.js", "/js/utility-tools.js", "/js/clock-panel.js"],
  //: Live captions (captions.js's header; Brief 82).
  captions: ["/css/captions-lazy.css", "/js/media-late.js", "/js/captions.js"],
  //: Translate this, the offline translator's sheet (translate.js's header).
  translate: ["/css/utilities-lazy.css", "/js/translate.js"],
  //: The search box, Find anything, and its saved searches (search.js's header).
  search: ["/css/search-lazy.css", "/js/chat-attach-late.js", "/js/notes-list-view-late.js", "/js/find-order.js", "/js/search.js", "/js/find-box.js", "/js/sheets-selects-late.js", "/js/search-kinds.js"],
  //: Atlas the Guide as a chat (help-chat.js's header), on first ask.
  helpChat: ["/css/help-chat-lazy.css", "/js/capture-ask-late.js", "/js/status-late.js", "/js/notes-list-late.js", "/js/timeline-late.js", "/js/notes-list-view-late.js", "/js/chat-attach-late.js", "/js/chat-agent-late.js", "/js/item-words.js", "/js/note-cards-late.js", "/js/citation-peek.js", "/js/shell-reminders-late.js", "/css/moved-lines-lazy.css", "/js/moved-lines.js", "/js/entry-card.js", "/js/answer-kit.js", "/js/answer-cite.js", "/js/answer-sources.js", "/js/answer-ground.js", "/js/answer-tools.js", "/js/help-chat.js", "/js/help-chat-stream.js"],
  //: Atlas's mood cues and bold small-size brows (atlas.js `atlasSheet`).
  atlasFaces: ["/css/atlas-lazy.css"],
  undoKit: ["/js/undo-kit.js"],
  //: Settings, Tasks (chat-tasks.js's header).
  sharedIntake: ["/js/shared-intake.js"],
  //: Settings, Search and index's embedding models (INBOX 700, embed-choices.js).
  embedChoices: ["/js/ai-tools-late.js", "/js/task-steps.js", "/js/embed-choices.js"],
  //: The panel the "m" chord opens: chord-guide.js says why it is preloaded.
  chordGuide: ["/js/chord-guide.js"],
  clockDetail: ["/js/clock-detail.js"],
  //: The companion's menu and a face's enlarged view (companion-menu.js's header).
  companionMenu: ["/js/companion-menu.js"],
  //: A throw and what can happen on the way (companion-throw.js's header).
  companionThrow: ["/css/companion-throw-lazy.css", "/js/companion-throw.js"],
  //: A held drag-selection scrolling a list at its edge (drag-edge.js), preloaded below.
  dragEdge: ["/js/drag-edge.js"],
  //: The back/forward list's rows (INBOX 654): see nav-history.js.
  navHistory: ["/css/nav-history-lazy.css", "/js/nav-history.js"],
  //: "Forgot your password?" and the recovery key (INBOX 663): account-recovery.js.
  accountRecovery: ["/css/recovery-lazy.css", "/js/account-recovery.js"],
  //: The bell's panel and what a row's action does (notifications.js's header).
  notifications: ["/js/status-late.js", "/js/notifications.js"],
  //: Tidy, the reviews with no AI (INBOX 691): tidy.js's header.
  tidy: ["/css/tidy-lazy.css", "/js/status-late.js", "/js/notes-list-late.js", "/js/tidy.js", "/js/tidy-shelves.js"],
  selectionPopup: ["/js/status-late.js", "/js/selection-popup.js"],
  //: The order the `<script>` tags had, kept: every cross-file call between these three is inside a function rather than at parse time, so it is not load-bearing, but it is the order the three files' own headers describe. documents-code.js and documents-prose.js were split out of documents.js (2026-09-24) and go *before* it, and that position is load-bearing: their own top level reads nothing from documents.js, while documents.js's top-level wiring names their functions, and each file here is followed by a microtask checkpoint before the next one runs. See their headers. The other documents-*.js files (DC13) go before it likewise. The whiteboard files and d3 are the `boards` bundle (lazy-entries.js), which lists these files first.
  library: [
    "/js/documents-warm.js", //: First: the Documents open starts its list, file types, first document and engine fetches while the rest of the bundle is still arriving.
    "/css/library-lazy.css", //: The styles only this bundle's surfaces draw, out of the boot budget.
    "/js/undo-store.js", "/js/status-late.js", "/js/item-words.js", "/js/picture-name.js", "/js/pick-row.js", //: First: both editors and the list read it.
    "/css/read-tasks-lazy.css", "/js/read-tasks.js",
    "/js/editor.js", //: Before the documents files, which call its "/" menu code (editorHandleInput, editorSplice); editor-boot.js (boot) keeps what runs before (L-general-153).
    "/js/chat-picker.js", //: The Attach picker's table, read synchronously by the board pickers.
    "/css/value-field.css",
    "/js/value-field.js", "/js/media-busy.js",
    "/css/image-edit-lazy.css",
    "/js/image-layout.js",
    //: Before the editors: it holds the file-type table they read.
    "/js/notes-list-late.js", "/js/things-in-find.js", "/js/library-doc-types.js", "/js/library-log.js", "/js/library-render.js", "/js/library-cards.js", "/js/library-create-skills.js", "/js/library-skills-docs.js", "/js/filed.js", "/js/documents-actions.js", "/js/library-docs-images.js", "/js/library-ocr-reads.js", "/js/library-readings.js", "/js/library.js", "/js/library-link-groups.js", "/js/library-contents.js", "/js/library-contents-more.js", "/js/library-selectbars.js",
    "/js/documents-code.js",
    "/js/documents-code-check.js",
    "/js/documents-code-css.js",
    "/js/documents-code-emmet.js",
    "/js/documents-code-tools.js",
    "/js/documents-code-debug.js",
    "/js/documents-code-run.js",
    "/js/documents-prose.js",
    "/js/documents-prose-grammar.js",
    "/js/documents-prose-suggest.js",
    "/js/documents-prose-fill.js",
    "/js/cite-engine.js", "/js/documents-cite.js", "/js/documents-refs.js", "/js/documents-refs-view.js", "/js/documents-refs-menu.js",
    "/css/doc-styles-lazy.css", "/js/documents-styles.js",
    "/js/documents-spell.js",
    "/js/documents-languagetool.js",
    "/css/print-lazy.css", "/js/print-pages.js", "/js/documents-print.js",
    "/js/documents-outline.js",
    "/js/documents-cm.js",
    "/js/documents-cm-widgets.js",
    "/js/documents-cm-theme-rules.js", "/js/documents-cm-theme.js",
    "/js/documents-props.js",
    "/js/documents-mermaid.js",
    "/js/documents-math.js",
    "/js/documents-comments.js",
    "/js/documents-threads.js",
    "/js/documents-embeds.js",
    "/js/documents-tables.js",
    "/js/documents-columns.js",
    "/js/documents-notes.js",
    "/js/autocorrect.js",
    "/js/documents-view.js", //: Before documents.js, which calls into it at load.
    //: Wrapped pieces of documents.js (L335), before it: each only declares, and documents.js calls them (at load too).
    "/js/documents-complete.js",
    "/js/documents-prose-check.js",
    "/js/documents-suggest-panel.js",
    "/js/documents-commands.js",
    "/js/documents-templates.js",
    "/js/documents-cm-load.js",
    "/js/documents-find-panel.js",
    "/js/documents-tablemenu.js",
    "/js/documents-preview.js",
    "/js/documents-edit-keys.js",
    "/js/documents-richpaste.js",
    "/js/documents-block-ids.js",
    "/js/documents-links-panels.js",
    "/js/documents-save.js",
    "/js/documents-scroll-status.js",
    "/js/documents-check-ai.js",
    "/js/documents-live-table.js",
    "/js/documents-undo.js",
    "/js/documents-surface.js",
    "/js/documents-kept.js",
    "/js/documents-file-kind.js",
    "/js/documents-export-ops.js",
    "/js/documents-md-actions.js",
    "/js/documents-toolbar.js",
    "/js/documents-ai-edit.js",
    "/js/documents-findings.js",
    "/js/documents-focus.js",
    "/js/doc-view.js",
    "/js/documents-instruments.js",
    "/js/documents-wiring.js",
    "/js/documents.js",
    "/js/documents-callouts.js", //: After documents.js: its top level binds through `docListen`.
    "/js/documents-tabs.js", //: After documents.js; called only once a document opens.
    "/js/margin-reader.js",
  ],
};
Object.assign(LAZY_MODULES, {
  //: The one way to choose a colour (colour-picker.js); the listener at the foot of this file opens it.
  colourPicker: ["/css/colour-picker-lazy.css", "/js/colour-picker.js"],
  //: Groups of notes gathered by hand, and a note's further categories: see note-groups.js.
  noteGroups: ["/js/phone-shell-late.js", "/js/note-groups.js"],
  //: Quick note and the note outbox (INBOX 434): see quick-note.js. router-overlays.js rides with the quick note: Back closes an open overlay first, and Settings' close settles the address. Both preloaded by app.js.
  quickNote: ["/js/status-late.js", "/js/notes-list-late.js", "/js/quick-note-files.js", "/js/quick-note.js", "/js/chat-keep.js", "/js/router-overlays.js", "/js/chat-ghost.js", "/js/composer-lint.js", "/js/toast-place.js"],
  //: The one way a file goes into the Library: its Upload, Create, the palette, a drop and a paste (library-add-files.js).
  libraryAdd: ["/js/library-add-files.js"],
  resetAsk: ["/css/reset-ask.css", "/js/reset-ask.js"],
  //: Every listener inside the Settings window, awaited on first open: settings-controls.js and its siblings (L-world-class-914), listed here because app.js is at its gzip cap.
  //: The tab rows' sheet and arrows too: the sheet came 70ms after the page, so the first one opened on a phone was judged before its tabs had
  //: their room, and its row was cut with no fade and no arrow.
  settingsControls: ["/css/settings-controls-lazy.css", "/css/popup-anatomy-lazy.css", "/css/row-edit.css", "/js/scroll-row.js", "/js/row-edit.js", "/js/status-late.js", "/js/settings-panes-late.js", "/js/ai-tools-late.js", "/js/settings-late.js", "/js/chat-agent-late.js", "/js/settings-prefs.js", "/js/settings-controls.js", "/js/settings-controls-data.js", "/js/settings-templates.js", "/js/settings-drafts.js", "/js/settings-controls-lan.js", "/js/settings-looks.js", "/js/look-reach.js", "/js/glass-material.js", "/js/settings-appearance.js", "/js/settings-controls-maintenance.js", "/js/settings-controls-panes.js", "/js/settings-log.js", "/js/settings-pane-tools.js", "/js/settings-sections.js", "/js/settings-controls-appearance.js", "/js/settings-controls-learned.js", "/js/settings-controls-adapt.js", "/js/settings-controls-about.js"],
  //: The six flat palettes' rules, fetched as text and adopted (ai-tools.js `fetchLookCss`), and your own palette's maker.
  paletteSheet: ["/css/palettes-lazy.css"],
  //: The page material, when one is chosen.
  lookReach: ["/js/look-reach.js"],
  ownPalette: ["/js/own-palette.js"],
  //: d3 (90 KB gzipped) comes with the two surfaces that use it, not at boot (audit FE-07); `ensureModule` fetches a file once whichever bundle names it first. Listed here, not in app.js (its gzip cap), with graph.js's split-out pieces (L-world-class-914).
  //: graph-tessellate.js before graph.js: it only defines `gcTess` at load, and the bundle's files run one by one with
  //: frames between them, so a draw graph-canvas.js scheduled could run first (undo.js: "gcTess is not defined" in gcDraw, 30 times).
  graph: ["/vendor/d3.v7.min.js", "/css/graph-lazy.css", "/js/notes-list-view-late.js", "/js/item-words.js", "/js/note-cards-late.js", "/js/graph-tessellate.js", "/js/graph-matrix.js", "/js/graph-timeline.js", "/js/graph-subway.js", "/js/graph-tree-wrap.js", "/js/graph.js", "/js/graph-layout.js", "/js/graph-trace.js", "/js/graph-render.js", "/js/graph-contacts.js", "/js/graph-search.js", "/js/graph-popup.js", "/js/shell-reminders-late.js", "/js/graph-popup-more.js", "/js/graph-popup-mentions.js", "/js/graph-minimap.js", "/js/graph-canvas.js",
    "/js/graph-canvas-lines.js", "/js/graph-canvas-regions.js", "/js/graph-canvas-legend.js", "/js/graph-canvas-key.js", "/js/graph-canvas-motion.js", "/js/graph-canvas-scene.js", "/js/graph-canvas-frame.js", "/js/graph-canvas-frame-more.js", "/js/graph-canvas-overlays.js", "/js/graph-row-names.js", "/js/graph-canvas-pointer.js", "/js/graph-canvas-select.js", "/js/graph-canvas-card.js", "/js/graph-canvas-worker.js", "/js/graph-canvas-render.js", "/js/graph-canvas-pane.js", "/js/graph-canvas-bubbles.js", "/js/graph-canvas-groups.js", "/js/graph-scene-menu.js"],
  //: The 3D scenes (L-graph-2803), fetched when one is the layout chosen (`renderGraph`) or the picker draws their pictures.
  graph3d: ["/js/graph-3d-shape.js", "/js/graph-3d-places.js", "/js/graph-3d-paint.js", "/js/graph-3d.js", "/js/graph-3d-key.js", "/js/graph-3d-tour.js"],
  //: The OCR workspace's own files and its sheet, out of the Library list and the documents bundle (L-ui-modernisation-2053): fetched on the first read or reader open through the `libraryOcr` stand-ins below, after the Library list's own files (they call into library.js and library-docs-images.js; a file loads once). `library-ocr-reads.js` and the tile steps stay in `libraryList` and `library`. The order is the order they had.
  libraryOcr: [...LAZY_MODULES.libraryList, "/js/value-field.js", "/js/library-ocr-live.js", "/js/library-ocr-regions.js", "/js/library-ocr-text.js", "/js/library-ocr-link.js", "/js/library-ocr-correct.js", "/js/library-ocr-actions.js", "/js/library-ocr-pages.js", "/js/library-ocr-workspace.js", "/js/library-ocr-readers.js", "/js/library-ocr-tools.js", "/js/library-ocr-edit.js", "/js/library-ocr-wire.js", "/css/ocr-lazy.css"],
  //: The contact book (contacts.js's header, L-general-747): its sheet wears the entity page's rows, "Also called" (other-names.js) among them.
  contacts: ["/css/inbox-lazy.css", "/css/file-preview-lazy.css", "/js/mention.js", "/js/other-names.js", "/js/side-pane.js", "/js/library-offers.js", "/js/contact-lines.js", "/js/contact-brief.js", "/js/contact-page.js", "/js/pick-row.js", "/js/contact-join.js", "/js/person-menu.js", "/js/edit-merge.js", "/js/contacts.js"],
  //: The .vcf preview (contacts-vcf.js), fetched when a file is chosen.
  contactsVcf: ["/css/inbox-lazy.css", "/js/contacts-vcf.js"],
  //: Typing on Chat or Ask goes to the message box (type-focus.js), fetched when either page is first built.
  typeFocus: ["/js/type-focus.js"],
  //: A background job starting and finishing, said out loud (status-tasks.js, out of status.js; L698). Nobody reads a return value.
  statusTasks: ["/js/status-late.js", "/js/status-tasks.js"],
  //: The Settings pane's model-status draw (status-settings.js, out of status.js; L-world-class-631). Nobody reads a return value.
  statusSettings: ["/js/status-bar-late.js", "/js/ai-tools-late.js", "/js/status-settings.js"],
  //: The Notes view's most-used list (status-quick.js, out of status.js; L698), and what the Ask page offers before an answer.
  statusQuick: ["/js/status-quick.js"],
  askStarters: ["/css/ask-starters-lazy.css", "/js/ask-starters.js"],
  //: The AI status dot's reading and paint (status-ai-pill.js, out of status.js; L-world-class-810).
  statusAiPill: ["/js/status-ai-pill.js"],
  //: The once-per-problem notice for a broken search engine (status-embedding.js, out of status.js; L698).
  statusEmbedding: ["/js/status-bar-late.js", "/js/status-embedding.js"],
  //: The one-time question before search by meaning is downloaded (semantic-notice.js).
  semanticNotice: ["/css/semantic-notice-lazy.css", "/js/semantic-notice.js"],
  //: What a list showed, for its next placeholders (skeleton-memory.js): measured idle, a second after a draw. Nobody reads a return value.
  skeletonMemory: ["/js/skeleton-memory.js"],
  //: The web panel (web-panel.js): toggling, Stop, the engine menu, Ask about and Cite. The `webClip` bundle lists it too (a file loads once).
  webPanel: ["/js/chat-late.js", "/js/web-panel.js"],
  //: Tags, category and a property for the documents and files a Library selection holds (library-bulk.js).
  libraryBulk: ["/js/phone-shell-late.js", "/js/library-bulk.js"],
  filed: ["/js/filed.js"],
  followAlong: ["/css/follow-lazy.css", "/js/follow-along.js"],
  //: A selection's Move to space (batch-space.js's header).
  batchSpace: ["/js/pick-row.js", "/js/batch-space.js"],
  //: Boards and maps (audit D22): the `library` files, then d3 and the nine whiteboard files (820 KB gzipped) a first
  //: document open no longer pays for. A copy by spread so the lists cannot drift; tests/test_lazy_boards_split.py reads every name.
  boards: [
    ...LAZY_MODULES.library,
    "/css/board-lazy.css", //: The board dialogs' rules (export, shape libraries), out of the boot CSS.
    "/js/boards-gallery.js", //: The Boards & maps gallery, also its own module (`boardsGallery`) and the board code calls it. Not in `library`: a file another module loads alone changes that bundle's url, so the Library's warm fetch and the board's script were two urls and 308 KB came down twice (L-whiteboard-145).
    "/vendor/d3.v7.min.js", //: Before whiteboard.js, whose top level calls `d3.zoom()`.
    "/js/whiteboard-undo.js", //: Before whiteboard-map.js: the undo stacks (`wbStacks`) and the gesture recorder.
    "/js/whiteboard-map.js",
    "/js/whiteboard-map-theme.js", //: After whiteboard-map.js: the recorded-command registry, topic kinds and icons, spacing, themes, the render cache, levels, focus, stats and the th
    "/js/whiteboard-map-dialogs.js", //: After whiteboard-map-theme.js: the theme dialog rows, the stats list, map views, templates and first hint, the topic index, order keys, colours, fills 
    "/js/whiteboard-map-node.js", //: After whiteboard-map-dialogs.js: a topic's inline text, its node build and paint, task tallies, numbers and branch drop targets.
    "/js/whiteboard-map-drag.js", //: After whiteboard-map-node.js: a topic's branch drag, its drop targets and sibling slots.
    "/js/whiteboard-map-link.js", //: After whiteboard-map-node.js: topic transplant and link joins, node sizes, edge plus buttons, new topics and typeahead.
    "/js/board-embed.js", //: `boardEmbedMarkdown`, for "Add to a note".
    "/js/whiteboard-map-edit.js", //: After whiteboard-map-link.js: map paste, outline export, palette commands, and adding, moving, revealing, editing and deleting topics.
    "/js/whiteboard-map-tidy.js", //: After whiteboard-map-edit.js: restoring deleted rows, the tidy tree walk, column layouts and the layout positions.
    "/js/whiteboard-map-radial.js", //: After whiteboard-map-tidy.js: the tidy scope, cross-link looks, the radial ring, stamps, topic styles, line style, branch structures and boundaries.
    "/js/whiteboard-map-strip.js", //: After whiteboard-map.js: the topic strip and radial ring; wrapped, names the other board files at run time only.
    "/js/whiteboard-map-waypoints.js", //: After whiteboard-map.js: map line waypoints and link handles; wrapped, names the other board files at run time only.
    "/js/whiteboard-map-marks.js", //: After whiteboard-map.js: markers, dim and filter views, summaries; wrapped, names the other board files at run time only.
    "/js/whiteboard-map-edges.js", //: After whiteboard-map.js: line geometry, ribbons and edge paint; wrapped, names the other board files at run time only.
    "/js/whiteboard-map-notes.js", //: After whiteboard-map.js: map note topics and folding; wrapped, names the other board files at run time only.
    "/js/whiteboard-map-look.js", //: After whiteboard-map.js: topic fill, focus and look helpers; wrapped, names the other board files at run time only.
    "/js/whiteboard-map-record.js", //: After whiteboard-map.js: the Undo-recorded map commands, bound through `wbRecorded` (defined there); wrapped, names the other board files at run time only.
    "/js/whiteboard-map-more.js", //: After whiteboard-map.js: the Gantt view and the audio note, calling its date words and style writer at run time only.
    "/js/whiteboard-map-stamps.js", //: After whiteboard-map-more.js: joins its `wbMapLazy` table (stamps, stickers, affinity, boundary).
    "/js/whiteboard.js",
    "/js/whiteboard-view.js", //: After whiteboard.js: board state, selection overlays, card clamps and coordinate helpers.
    "/js/whiteboard-shapes.js", //: After whiteboard-view.js: guides, shape paths, brush tools, groups and item element caches.
    "/js/whiteboard-render.js", //: After whiteboard-shapes.js: board init and the render passes.
    "/js/whiteboard-render-more.js", //: After whiteboard.js: card node enter and update passes, plain functions called by renderWhiteboard at run time.
    "/js/whiteboard-boards.js", //: After whiteboard.js: the board list, loading, renaming and new boards; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-handles.js", //: After whiteboard.js: path transforms, end caps and the selection grips; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-items.js", //: After whiteboard.js: painting, fitting, saving and deleting items; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-items-drag.js", //: After whiteboard-items.js: item drag, resize and rotate handlers; wrapped, called through renderWbObjects.
    "/js/whiteboard-drag.js", //: After whiteboard.js: the link index and dragging; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-guides.js", //: After whiteboard.js: alignment guides, spacing and grid; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-paint.js", //: After whiteboard.js: background, cursors, highlighter, votes and timer; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-caps.js", //: After whiteboard.js: shape paths and arrow heads; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-groups.js", //: After whiteboard.js: groups, item boxes and zoom to fit; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-style.js", //: After whiteboard.js: tool settings, copied styles and context menu rows; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-tree.js", //: After whiteboard.js: the mind-map tree on a board; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-gesture.js", //: After whiteboard.js: gestures, the bin target and drag finishing; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-clipboard.js", //: After whiteboard.js: copy, paste and the item grips; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-pointer.js", //: After whiteboard.js: drawing, erasing, marquee and lasso select; wrapped, initWhiteboard calls it once.
    "/js/whiteboard-pointer-more.js", //: After whiteboard-pointer.js: lasso select and picture paste, two sections of its init; wrapped, initWhiteboard calls them through wbInitPointer.
    "/js/whiteboard-pan.js", //: After whiteboard.js: pan, zoom and the board settings controls; wrapped, initWhiteboard calls it once.
    "/js/whiteboard-pan-more.js", //: After whiteboard-pan.js: the map radial ring and node controls, two sections of its init; wrapped, called through wbInitPan.
    "/js/whiteboard-menus.js", //: After whiteboard.js: the board menus and keyboard shortcuts; wrapped, initWhiteboard calls it once.
    "/js/whiteboard-menus-keys.js", //: After whiteboard-menus.js: the second half of the keydown handler; wrapped, called through wbInitMenus.
    "/js/whiteboard-toolsheet.js", //: After whiteboard.js: the phone tools sheet and docked tool menus; wrapped, initWhiteboard calls it once.
    "/js/whiteboard-strokes.js", //: After whiteboard.js: the pen stroke handlers; wrapped, initWhiteboard calls it once.
    "/js/whiteboard-instances.js", //: After whiteboard.js: board state per instance (an embed's own state, selection, undo and zoom); wrapped, reads whiteboard.js's `wbZoom` at load.
    "/js/whiteboard-export.js", //: After whiteboard.js: the export dialog, SVG/PNG/PDF writers and the outline import; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-present.js", //: After whiteboard.js: presenting frames in order; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-present-notes.js", //: After whiteboard-present.js: a frame's speaker notes and the presenter panel; wrapped, run time only.
    "/js/whiteboard-frames.js", //: After whiteboard.js: frame creation, painting and turning; wrapped, names whiteboard.js at run time only.
    "/js/notes-list-late.js", //: `renderNoteInline`, which draws a comment's note links.
    "/js/whiteboard-comments.js", //: After whiteboard.js: item comments and links; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-marks.js", //: After whiteboard-comments.js: where each mark sits on its item; wrapped, hangs `shape` and `pass` on wbPaintCommentMarks at load.
    "/js/whiteboard-locks.js", //: After whiteboard.js: locks, hidden items and keep-ratio; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-search.js", //: After whiteboard.js: the find-a-card bar; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-connectors.js", //: After whiteboard.js: anchors, link routing and the connector panel; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-arrange.js", //: After whiteboard.js: align, distribute, nudge and size commands; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-navigator.js", //: After whiteboard.js: the live minimap; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-sketch-text.js", //: After whiteboard.js: text in shapes and connector labels; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-textedit.js", //: After whiteboard.js: the text box and sticky editor; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-ctxmenu.js", //: After whiteboard.js: the right-click menu for a selection; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-place.js", //: After whiteboard.js: paste, placement and clone-and-connect; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-stacking.js", //: After whiteboard.js: stacking order, layer order and bulk move; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-bar.js", //: After whiteboard.js: the selection bar and context strip; wrapped, names whiteboard.js at run time only.
    "/js/whiteboard-commands.js",
    "/js/whiteboard-library-state.js", //: What the board reads of the sidebar before the `boardSide` bundle is in (L-whiteboard-2500).
    //: The New board dialog and every template's picture (INBOX 715).
    "/js/whiteboard-templates.js",
    "/js/whiteboard-format.js",
    "/js/whiteboard-format-table.js", //: The table item (cells, rules, SVG, menu rows), out of whiteboard-format.js; wrapped, shares `WbFormatKit`.
    "/js/whiteboard-format-colour.js", //: The colour state, swatches and the colour well, out of whiteboard-format.js.
    "/js/whiteboard-format-colour-menu.js", //: The colour and paper menus, the eyedropper and the colour wiring.
    "/js/whiteboard-format-panels.js", //: The board colour presets and the raw data panel.
    "/js/whiteboard-label.js", //: After whiteboard-format.js: it joins that file's field lists and `wbFmtState`.
    "/js/whiteboard-label-rich.js", //: After whiteboard-label.js: rich (markdown) words in a shape label; joins `wbFmtState` and the look key lists.
    "/js/whiteboard-link-edge.js", //: A connector end that sits on another connector (`sourceEdge`/`targetEdge`); joins `wbFmtState`, names whiteboard.js at run time only.
    "/js/whiteboard-hints.js", //: The View switches for the arrow grips and the connection dots; needs the page, `prefs`, `toast` and `wbFmtState`.
    "/js/whiteboard-options.js", //: The Format panel's Board section; reads `wbSetBackground` and `onSurface` at run time only.
    "/js/whiteboard-export-more.js", //: PNG resolution and embedded board, the HTML page; pure, joins `wbFmtState` (whiteboard-format.js).
    "/js/whiteboard-keys.js", //: The board's keys, its help sheet, and one tab stop per section of the tool rail.
    "/js/whiteboard-workspace.js", //: Edit inside a group and saved panel layouts; names whiteboard.js, whiteboard-library.js and whiteboard-format.js at run time only.
    "/js/whiteboard-draw-more.js",
    "/js/whiteboard-arrange-more.js", //: After whiteboard-draw-more.js: it reads that file's loop sides at run time.
    "/js/whiteboard-layouts-more.js", //: After whiteboard-arrange-more.js: the board Layout menu and the lane stack; names whiteboard.js at run time only.
    "/js/whiteboard-structure-more.js", //: Tags, folded frames, the frame drop highlight and the find bar's frame scope; joins `wbFmtState` and the field lists (whiteboard-format.js).
    "/js/whiteboard-shape-more.js", //: A table's row ports and the shape's points, then Insert, Polygon and the JS-drawn shape classes (folded in from whiteboard-shapes-js.js); names whiteboard.js and whiteboard-format.js at run time only.
    "/js/whiteboard-text-more.js", //: Subscript, superscript and `$...$` maths in board words; joins `wbFmtState` (whiteboard-format.js), names whiteboard.js at run time only.
    "/js/whiteboard-effects.js", //: Text shadow, glass, a picture fill, mirroring and the status bar; joins `wbFmtState` (whiteboard-format.js), names whiteboard.js at run time only.
    "/js/whiteboard-pdf.js", //: A PDF dropped on a board, placed as pages or kept as one object; joins `wbFmtState`, names whiteboard.js at run time only.
    "/js/whiteboard-shape-table.js", //: The table of JS-drawn shapes (cylinder, cube, step...): the picker rows, resize and draw.io words; joins `wbFmtState`.
    "/js/whiteboard-interchange.js",
    "/js/whiteboard-thumbs.js",
    "/js/whiteboard-interchange-drawio.js", //: The draw.io reader and writer, out of whiteboard-interchange.js (L-world-class-914 size cap), sharing `WbInterchangeKit`.
    "/js/whiteboard-convert.js", //: GraphML, Miro, PlantUML and EMF in, through the server, and the board as PlantUML text out; joins `wbFmtState`, names whiteboard-interchange.js at run time only.
    "/js/whiteboard-history.js",
  ],
  //: A non-image file chosen in the chat: imported as a document, or kept in the Library (chat-docs.js).
  chatDocs: ["/js/status-late.js", "/js/item-words.js", "/js/chat-docs.js"],
  //: What a keyboard shortcut does, and the shortcuts list's Reset and status line (shortcut-run.js, out of settings-wiring.js; L-world-class-914). Warmed after boot.
  shortcutRun: ["/js/status-late.js", "/js/timeline-late.js", "/js/settings-wiring-late.js", "/js/selection-popup.js", "/js/shortcut-run.js"],
  //: Dropping, pasting and picking files into a note box, and uploading what the composer staged (capture-upload.js, out of settings-wiring.js; L-world-class-914).
  captureUpload: ["/js/attach-accept.js", "/js/capture-upload.js"],
  //: Files put into something not saved yet, kept through a reload (held-files.js's header; L-general-3340).
  heldFiles: ["/js/held-files.js", "/js/kept-words.js"],
  //: The offline studio's sheet and the natural voice's reading (studio.js's header; WORLD_CLASS_PLAN rows 35 and 37).
  studio: ["/js/studio.js"],
  //: Sync between computers through a folder, no server (sync-folder.js's header; WORLD_CLASS_PLAN row 36).
  syncFolder: ["/js/sync-folder.js"],
  //: The start-up model choice, said once (model-chosen.js; L671).
  modelChosen: ["/js/model-chosen.js"],
  //: A space switch, in place (space-swap.js).
  spaceSwap: ["/js/space-swap.js"],
  //: Unlocking, editing and leaving a private space (private-spaces.js's header; INBOX 1727).
  //: hello-unlock.js: Windows Hello on the lock card and in Settings (its header).
  privateSpaces: ["/css/private-spaces-lazy.css", "/js/private-spaces.js", "/js/hello-unlock.js"],
  //: What the companion says about the notebook now and then (companion-remark.js's header).
  companionRemark: ["/js/companion-remark.js"],
  remindersLate: ["/js/shell-reminders-late.js"],
  //: The capture bar's card (capture-card.js; notes-list.js opens it on the first focus).
  captureCard: ["/css/capture-card-lazy.css", "/js/capture-card.js"],
  chatPrivate: ["/css/chat-private-lazy.css", "/js/chat-private.js"],
  //: The plain head's disc, fetched only when the faces failed (`plainHead`).
  plainHead: ["/css/plain-head-lazy.css"],
  //: The stuck bars, toolbars and hovered sidebars as glass, while glass is on (settings.js).
  glassBars: ["/css/glass-bars-lazy.css", "/css/glass-material-lazy.css", "/js/glass-material.js"],
  //: One anatomy for every popup: the head's glyph, the glyph tab row, the bordered card (INBOX 1478).
  popupAnatomy: ["/css/popup-anatomy-lazy.css", "/js/popup-glyph.js"],
  //: Every popup panel draggable by its head and resizable from its corner (INBOX 1427): see panel-movable.js.
  panelMovable: ["/css/panel-movable-lazy.css", "/js/panel-movable.js", "/js/panel-stacking.js", "/js/panel-edges.js"],
  //: The activity panel and the run folds it shares with Settings, Tasks (task-steps.js).
  activity: ["/css/agent-runs-lazy.css", "/js/task-steps.js", "/js/library-log.js", "/js/activity-rows.js", "/js/activity-runs.js", "/js/activity-panel.js"],
  //: The "/" popup's argument helper: chips and one live line once a command is chosen (L-chat-854).
  slashArgs: ["/css/slash-args-lazy.css", "/js/slash-args.js"],
  //: Dragging the Activity panel by its header (L-chat-13).
  activityDrag: ["/js/activity-drag.js"],
  //: The Connections sheet (connections.js) and the rows the Notes column shares; its own stylesheet rides with it.
  connections: ["/css/connections-lazy.css", "/js/picture-name.js", "/js/connections.js"],
  //: Settings, Tasks (chat-tasks.js), About's health block (settings-health.js), Personas (personas-pane.js).
  settingsPanes: ["/js/task-steps.js", "/js/chat-tasks.js", "/js/settings-health.js", "/js/personas-pane.js"],
  //: Improve (improve-panel.js) and a note's re-check and attach actions (lightbox-actions.js).
  noteActions: ["/css/improve-lazy.css", "/js/picture-name.js", "/js/improve-panel.js", "/js/lightbox-actions.js"],
  //: The Library item picker (library-pick.js).
  libraryPick: ["/js/picture-name.js", "/js/pick-row.js", "/js/library-pick.js", "/js/board-embed.js", "/js/pick-things.js"],
  statusPanels: ["/js/settings-late.js", "/js/status-panels.js"],
  featureModelSheet: ["/js/phone-shell-late.js", "/js/ai-tools-late.js", "/js/feature-model-sheet.js"],
  //: The composer's model picker: search, Recent, a row per source, pins (model-menu.js's header; INBOX 1477).
  modelMenu: ["/css/model-menu-lazy.css", "/js/model-menu.js"],
  //: Back to top rests beside a small control (navigation-scroll.js calls it as the page scrolls).
  navLate: ["/js/navigation-late.js"],
  //: The dashboard's Loose ends, While you were away and day digest widgets.
  dashLazy: ["/css/dash-orphans-lazy.css", "/css/dash-night-lazy.css", "/js/status-late.js", "/js/navigation-late.js", "/js/dash-orphans.js", "/js/dash-night.js", "/js/dash-day.js"],
  //: What the app draws into a reply beside its words (reply-kit.js's header).
  replyKit: ["/css/key-grid-lazy.css", "/css/reply-kit-lazy.css", "/js/status-bar-late.js", "/js/capture-ask-late.js", "/js/chat-attach-late.js", "/js/citation-peek.js", "/js/documents-math.js", "/js/reply-kit.js", "/css/reply-items-lazy.css", "/js/reply-items.js", "/js/reply-ranking.js", "/js/reply-calc-tex.js", "/js/reply-calc-panes.js", "/js/reply-layout.js"],
  //: The Settings section jump list, shown below 820 px only (phone-settings-jump.js; L-general-516: loaded at every boot before).
  phoneSettingsJump: ["/js/phone-settings-jump.js"],
  //: The phone bar's More sheet (phone-more.js's header; INBOX 1314).
  phoneMore: ["/js/phone-shell-late.js", "/js/phone-more.js"],
  //: The generative background's styles and runtime (bg-art.js, 20 KB gzipped):
  //: only a notebook with the art on, or an open Appearance grid, needs them.
  bgArt: ["/js/bg-art.js", "/js/bg-art-microbes.js", "/js/bg-art-webs.js", "/js/bg-art-nature.js", "/js/bg-art-ground.js", "/js/screensaver-list.js", "/js/bg-art-quiet.js", "/js/bg-art-scenes.js"],
  //: The hero's menu and its clock's look (dash-hero.js), after the dashboard's first draw.
  dashHero: ["/css/dash-hero-lazy.css", "/js/dash-hero.js"],
  //: Its Boards & maps widget (INBOX 553(d)): see dash-boards.js.
  meetings: ["/css/meetings-lazy.css", "/css/goals-lazy.css", "/js/list-kit.js", "/js/media-late.js", "/js/picture-name.js", "/js/pick-row.js", "/js/filed.js", "/js/meetings.js", "/js/meetings-wrap.js", "/js/meetings-before.js", "/js/meetings-page-model.js", "/js/meetings-page.js", "/js/meetings-recordings.js", "/js/meetings-recordings-more.js", "/css/file-preview-lazy.css", "/js/side-pane.js", "/js/meetings-recordings-page.js"],
  dashBoards: ["/js/notes-list-late.js", "/js/picture-name.js", "/js/pick-row.js", "/js/chat-picker.js", "/js/dash-boards.js"],
  dashArt: ["/css/dash-art-lazy.css", "/js/dash-art-still.js", "/js/dash-art-sky.js", "/js/dash-art-touch.js", "/js/dash-art.js"],
  //: The Appearance quick panel (appearance-panel.js, INBOX 1435).
  appearancePanel: ["/css/appearance-panel-lazy.css", "/css/appearance-panel-own-lazy.css", "/js/appearance-panel.js"],
  //: Settings, Appearance, Glass controls: the glass of buttons, switches and tabs, and the light on it, fetched only while the switch is on.
  glassControls: ["/css/glass-controls-lazy.css", "/js/glass-controls.js"],
  //: The controls another device, or Docker, cannot use (held-back.js's header).
  heldBack: ["/js/held-back.js"],
  //: Ask, Chat and the Guide's screen context (screen-context.js's header).
  screenContext: ["/js/screen-context.js"],
  //: Word-style equation fields, MathLive and its glue (math-field.js's header; INBOX 1473 a):
  //: the first edit of a rendered `$...$` and the guided equation editor both fetch it.
  mathField: ["/css/math-field-lazy.css", "/vendor/mathlive/mathlive.min.js", "/js/math-field.js"],
  //: The guided equation editor (math-editor.js's header; DOCUMENTS_PLAN 16), on the same field.
  mathEditor: ["/js/picture-name.js", "/js/editor.js", "/css/key-grid-lazy.css", "/css/math-field-lazy.css", "/vendor/mathlive/mathlive.min.js", "/js/math-field.js", "/css/math-editor-lazy.css", "/js/math-editor.js"],
  //: The model badge's spec panel, editing an answer, a note's Explain row, the extract preview's Save, dictation, the phone ⋯ sheet, Clear all (gesture-kit.js's header).
  gestureKit: ["/js/media-late.js", "/js/sheets-selects-late.js", "/js/gesture-kit.js"],
  //: One chat turn (chat-turn.js): `sendChatMessage` awaits it; the chat box's focus warms it.
  chatTurn: ["/js/capture-ask-late.js", "/js/notes-list-late.js", "/js/status-late.js", "/js/timeline-late.js", "/js/notes-list-view-late.js", "/js/chat-attach-late.js", "/js/item-words.js", "/js/note-cards-late.js", "/js/chat-agent-late.js", "/js/citation-peek.js", "/js/shell-reminders-late.js", "/css/moved-lines-lazy.css", "/js/moved-lines.js", "/js/entry-card.js", "/js/answer-kit.js", "/js/answer-cite.js", "/js/answer-sources.js", "/js/answer-ground.js", "/js/answer-tools.js", "/js/chat-turn.js", "/js/chat-turn-stream.js", "/js/chat-turn-after.js", "/js/chat-turn-agent.js", "/css/page-aside-lazy.css", "/js/page-aside.js", "/js/chat-aside.js"],
  //: A note card's ... menu rows (entry-menu.js): the first press awaits it, a pointer over a card warms it.
  entryMenu: ["/js/notes-list-late.js", "/js/item-words.js", "/js/note-cards-late.js", "/js/chat-agent-late.js", "/js/entry-menu.js"],
  //: The Boards & maps gallery on its own (boards-gallery.js; INBOX 1772): it paints before the board code has run.
  boardsGallery: [...LAZY_MODULES.libraryList, "/js/boards-gallery.js"],
  //: A board's miniature (map-preview.js): `mapPreview` returns the empty svg and draws into it once this is in.
  mapPreview: ["/js/map-preview.js", "/js/board-picture.js"],
  //: The palette's rows (`paletteCommands`) and the dashboard's Quick access draw (app-features.js): `renderQuickLinks` is its stand-in.
  featureRows: ["/js/screensaver-list.js", "/js/app-features.js"],
  //: A note's card (entry-card.js, `entryItem`): `renderEntries` draws once it is in; fetched when the app goes idle.
  entryCard: ["/js/notes-list-late.js", "/js/timeline-late.js", "/js/notes-list-view-late.js", "/js/item-words.js", "/js/note-cards-late.js", "/js/shell-reminders-late.js", "/css/moved-lines-lazy.css", "/js/moved-lines.js", "/js/entry-card.js"],
  //: What a later note changed, off the card: a reminder's row, the graph's note card, an open Timeline row.
  movedLines: ["/css/moved-lines-lazy.css", "/js/moved-lines.js"],
  //: The bar a table in a reply or a note wears (table-block.js): the table render (navigation.js) swaps it in when it arrives.
  tableBlock: ["/js/status-late.js", "/js/selection-popup.js", "/js/table-block.js"],
  //: A web link's card, dressed from its bookmark (link-cards.js): `linkCard` (markdown.js) waits for it.
  linkCards: ["/css/link-cards-lazy.css", "/js/link-cards.js"],
  //: Ticking a checkbox where a text is read (read-tasks.js): the document's Read has it in its bundle, a note's reading view asks for it.
  readTasks: ["/css/read-tasks-lazy.css", "/js/read-tasks.js"],
  //: A `![[board]]` card's fill (board-embed.js): `boardEmbedElement` (notes-list-late.js) waits for it.
  boardEmbed: ["/js/board-embed.js"],
  //: A row's expand chevron and the bell's untagged and review nudges (notes-lazy.js).
  notesLazy: ["/js/notes-list-late.js", "/js/chat-agent-late.js", "/js/notes-lazy.js"],
  //: The list's keyboard walk, a shift-click range, the connections rail's listeners and the wiki-rename offer (notes-wire.js; L-world-class-631).
  notesWire: ["/js/status-late.js", "/js/item-words.js", "/js/note-cards-late.js", "/js/notes-wire.js"],
  //: The category list's draw (notes-sidebar.js, out of notes-list.js; L-world-class-810). `renderSidebar` calls it once the tab is shown.
  notesSidebar: ["/js/phone-shell-late.js", "/js/notes-list-view-late.js", "/js/notes-sidebar.js"],
  //: The poll for a change made on another device (notes-sync.js, out of notes-list.js; L698). Started where notes-list.js loads.
  notesSync: ["/js/phone-shell-late.js", "/js/notes-sync.js"],
  //: Swipe a row and the note as a page, phone band only (phone-gestures.js, out of phone-shell.js; L-world-class-810).
  phoneGestures: ["/js/item-words.js", "/js/note-cards-late.js", "/js/phone-gestures.js"],
  //: Quit, clear the caches, Reload the app (app-reset.js, out of phone-shell.js; L698).
  appReset: ["/js/app-reset.js"],
  //: Every ```mermaid fence, in documents, chat and Ask (mermaid-draw.js). The 5 MB
  //: library is not here: it loads inside the hidden frame mermaid-draw.js creates.
  mermaid: ["/css/mermaid-lazy.css", "/js/mermaid-said.js", "/js/mermaid-draw.js", "/js/mermaid-lazy-draw.js", "/js/mermaid-figure-menu.js"],
  //: Colour for a fenced code block that names a language (code-colour.js; the vendored CodeMirror parsers).
  codeColour: ["/css/code-colour-lazy.css", "/js/code-colour.js"],
  //: Settings, Packages, with the package steps it shares with Settings, Tasks
  //: (task-steps.js); named here, not in app.js, whose gzip cap is tight.
  packages: ["/js/task-steps.js", "/js/settings-packages.js"],
  //: Settings, Data, "What this browser keeps" (browser-kept.js), and Settings, Privacy, "Check my private notes".
  browserKept: ["/js/undo-store.js", "/js/browser-kept.js"],
  privateCheck: ["/js/private-check.js"],
  //: The failed-load state (load-failed.js's header).
  loadFailed: ["/js/load-failed.js"],
  //: Atlas's blink and arm rig (atlas-motion.js's header): the drawing is boot's, the motion arrives with the first figure that mounts.
  //: Its throwing stars are carved out of it (atlas-toss.js, L624); named here, not in app.js, whose gzip cap is tight.
  atlasMotion: ["/js/atlas-motion.js", "/js/atlas-toss.js"],
  //: Atlas's living tail and its rings' loops (the gzip budget): see atlas-life.js; its flat figure and the lower body's morph are carved out of it (L624).
  atlasLife: ["/js/atlas-motion.js", "/js/atlas-toss.js", "/js/atlas-life.js", "/js/atlas-flat.js", "/js/atlas-morph.js", "/js/atlas-props.js"],
  //: The generated faces, the companion and Atlas (see "The characters" below).
  characters: ["/css/characters-lazy.css", "/js/avatars.js", "/js/avatars-mood.js", "/js/avatars-mark.js", "/js/avatars-parts.js", "/js/avatars-costumes.js", "/js/avatars-wear.js", "/js/avatars-kinds.js",
    "/js/avatars-draw.js", "/js/avatars-draw-body.js", "/js/avatars-draw-face.js", "/js/avatars-draw-held.js", "/js/avatars-lines.js", "/js/avatars-acts.js", "/js/avatars-state.js", "/js/avatars-world.js", "/js/avatars-shape.js", "/js/avatars-spots.js", "/js/avatars-ride.js", "/js/avatars-follow.js", "/js/avatars-travel.js", "/js/avatars-go.js", "/js/avatars-place.js", "/js/avatars-views.js", "/js/avatars-act.js", "/js/avatars-mind.js", "/js/avatars-work.js", "/js/avatars-notice.js", "/js/avatars-build.js", "/js/avatars-sync.js", "/js/avatars-pace.js", "/js/atlas.js", "/js/atlas-classic.js", "/js/atlas-geo.js", "/js/atlas-looks.js", "/js/atlas-parts.js", "/js/atlas-body.js", "/js/characters-ready.js"],
  //: What a person does to the companion on purpose: the Settings controls, Show or
  //: hide, Call back, the Look repaint (companion-settings.js's header; audit AI23).
  //: The random name button beside a name field, at its first press (name-maker.js).
  nameMaker: ["/js/name-maker.js"],
  companionSettings: ["/css/companion-studio-lazy.css", "/js/settings-panes-late.js", "/js/companion-words.js", "/js/companion-studio.js", "/js/companion-settings.js"],
  //: A generated companion's small moves and the trick each figure has (avatars-micro.js's header): asked for at its first tick.
  companionMicro: ["/js/avatars-micro.js"],
  //: What a click, a hover or a focus brings onto the screen fades in, and out where it floats (INBOX 1565): ui-reveal-lazy.css.
  uiReveal: ["/css/ui-reveal-lazy.css"],
  //: The highlight tints, a quoted passage's mark (reveal-targets.js `markNotePassage`) and the Library reader's find
  //: (library-links.js), each loaded by the first range it paints, not with a bundle: a universal `::highlight`
  //: rule restyled every element on the page as it landed, 1,030 of them on Find anything's first open (68 ms at 4x CPU).
  highlightTints: ["/css/reveal-lazy.css"],
  //: The ```graph and ```base blocks in a document (documents-graph.js, documents-base.js; documents-math.js asks by name),
  //: and a synced block's edit box (documents-synced.js; documents-embeds.js asks on the pencil).
  docGraph: ["/css/doc-graph-lazy.css", "/js/documents-graph.js"],
  docBase: ["/css/doc-base-lazy.css", "/js/documents-base.js"],
  docSynced: ["/js/documents-synced.js"],
  docBoard: ["/js/documents-board.js"],
  //: The csv and tsv grid, fetched on the first press of Grid (documents-csvgrid.js).
  docCsvGrid: ["/css/doc-csv-grid-lazy.css", "/js/documents-csvgrid.js"],
  //: Skills, the composer's nudges, saving a file and the selection bar's actions (skills.js; L-general-153): no
  //: boot path runs them, so they come with the first gesture; what boot reads synchronously is skills-boot.js.
  skills: ["/js/sheets-selects-late.js", "/js/item-words.js", "/js/skills.js"],
  //: The title, key, ground and margins round every picture that is saved (picture-frame.js; L-general-5521), on `saveFile`.
  pictureFrame: ["/js/sheets-selects-late.js", "/js/item-words.js", "/js/skills.js", "/js/picture-frame.js"],
  //: The Timeline (timeline.js, timeline-scrubber.js; L-general-153): its tab's first press brings it.
  timeline: ["/js/things-in-find.js", "/js/timeline.js", "/js/timeline-rows.js", "/js/timeline-scrubber.js", "/css/page-aside-lazy.css", "/js/page-aside.js", "/js/timeline-aside.js"],
  //: The popup agent (palette.js; L-general-153): Ctrl+K, the status bar's agent button and the drop of files come with the first gesture; what boot reads synchronously is palette-boot.js.
  palette: ["/js/status-late.js", "/js/item-words.js", "/js/chat-agent-late.js", "/js/palette.js"],
  chatNaming: ["/js/chat-attach-late.js"],
  //: The "/" and "[[" menu (editor.js; L-general-153): the first selection bar, inline AI or note box brings it, as does the library bundle; editor-boot.js is what boot reads.
  editor: ["/js/picture-name.js", "/js/editor.js"],
  //: Saving a note and watching it get filed (capture-save.js; L-general-153): the first Save, Ctrl+Enter or filing watch brings it.
  captureSave: ["/js/notes-list-late.js", "/js/capture-save.js"],
  things: ["/css/inbox-lazy.css", "/js/things-open.js"],
  //: The capture box's document chips and tag suggestions, the Ask box's stop, retry and copy, a note's highlight and the Ask history badge (capture-ask-more.js; L-general-153): the first gesture brings it.
  captureAskMore: ["/js/picture-name.js", "/js/sheets-selects-late.js", "/js/editor.js", "/js/capture-ask-more.js"],
  //: The picture controls of a note (image-layout.js), without the Library: a card or the Timeline wants them first.
  notePicture: ["/css/image-edit-lazy.css", "/js/image-layout.js"],
  //: The quick sketch (media.js `openSketch`), in load order: each file adds to `window.SketchParts` before the pad reads it.
  sketchPad: [
    "/css/sketch-pad.css",
    "/vendor/perfect-freehand/perfect-freehand.min.js",
    "/js/ink-shapes.js",
    "/js/sketch-ink.js",
    "/js/sketch-file.js",
    "/js/sketch-colour.js",
    "/js/sketch-page.js",
    "/js/sketch-select.js",
    "/js/sketch-host.js",
    "/css/value-field.css",
    "/js/value-field.js",
    "/js/sketch-pad.js",
  ],
});
//: Copy chat and Save chat (chat-copy.js), with the Sources list and the file name it reuses.
LAZY_MODULES.chatCopy = [...LAZY_MODULES.chatTurn, ...LAZY_MODULES.pictureFrame, "/js/chat-copy.js"];
Object.assign(LAZY_MODULES, {
  //: Who an "@" means: the menu's rows, the chips in drawn text, the peek (mention.js's header).
  mention: ["/js/mention.js"],
  //: "Link Ada Lovelace?" under a name typed without "@" (name-offer.js).
  nameOffer: ["/css/library-lazy.css", "/js/picture-name.js", "/js/editor.js", "/js/mention.js", "/js/name-offer.js"],
  //: The board's sidebar, layers and shape picker (L-whiteboard-2500), fetched by the first use of any of them.
  boardSide: [
    ...LAZY_MODULES.boards,
    "/js/whiteboard-library.js",
    "/js/whiteboard-library-layers.js", //: The layers panel, out of whiteboard-library.js (L-world-class-914 size cap), sharing `WbLibraryKit`.
    "/js/whiteboard-library-more.js", //: The shape picker and Replace with a library shape.
  ],
  boardFloats: [...LAZY_MODULES.boards, "/css/board-floats-lazy.css", "/js/board-floats.js"],
  //: The board's ink (L-whiteboard-145, owner 2026-12-21): the smoothed pen, shape clean-up and replay, out of the first board open.
  //: `wbInkWarm` (whiteboard-caps.js) fetches it on a drawing tool, the first ink or hollow-ended line a render meets, and a stroke's end.
  boardInk: [
    ...LAZY_MODULES.boards, //: Its own files call the board's: loaded already (the door is in the board code), this is nothing to fetch.
    "/vendor/perfect-freehand/perfect-freehand.min.js", //: Before whiteboard-ink-more.js: it sets `window.perfectFreehand` (MIT, 5 KB).
    "/js/ink-shapes.js", //: Before whiteboard-ink-recognise.js: the shape reader it shares with the quick sketch.
    "/js/whiteboard-ink-more.js", //: Free-line hollow ends, smoothed pen strokes, shape clean-up, replay and the GIF; joins `wbFmtState` (whiteboard-format.js), names whiteboard.js at run time only.
    "/js/whiteboard-ink-recognise.js", //: Turns a rough stroke into a clean shape; pure, joins `wbFmtState` and runs after whiteboard-ink-more.js.
    "/js/whiteboard-ink-replay.js", //: Replay ink and its GIF; joins `wbFmtState`, names whiteboard.js at run time only.
  ],
});
//: The web panel's own door (web-panel.js, out of chat.js; L-world-class-571). Closing a panel that was never
//: opened has nothing to do, so that call does not fetch the file; every other call to it does (the stand-in).
window.toggleWebPanel = function toggleWebPanelStandIn(show, ...rest) {
  if (show === false && !lazyFileLoads.has("/js/web-panel.js")) return undefined;
  return ensureModule("webPanel").then(() => {
    const real = window.toggleWebPanel;
    if (typeof real !== "function" || real === toggleWebPanelStandIn) return lazyLoadFailed();
    return real(show, ...rest);
  });
};
setTimeout(() => ["loadFailed", "modelMenu", "entryCard", "uiReveal"].forEach(ensureModule), 3000);
//: The OCR reader's entry points called from files that stay in the Library list (L-ui-modernisation-2053): a tile or the lightbox opens the reader, the reading badge's bin and clean rows run, the caption edit asks the model. Each is a gesture or awaited, and nobody reads a value other than the promise.
installStandIns({
  libraryOcr: ["openOcrWorkspace", "openPageReader", "ocrLoadPage", "ocrOfferBinUndo", "ocrBinField", "ocrCleanLoops", "analyseMediaRow"],
});
//: Follow along's door (follow-along.js): a property, so the shared scope gains no name.
ensureModule.follow = (kind, id) => ensureModule("followAlong").then(() => ensureModule.follow.open?.(kind, id));
//: Saving or appending a selection (selection-popup.js): async, nobody reads the result.
installStandIns({
  selectionPopup: ["saveSelectionAsNote", "appendSelectionToNote", "mayAskAbout", "askAtlasAboutThing"],
});
installStandIns({
  //: Every caller ignores the value or awaits it; the synchronous readers are in palette-boot.js.
  //: Nobody reads its return value.
  editor: ["editorPickGlyph"],
  things: ["openThing", "referencedBy"],
  noteHistory: ["undoActorFrom"],
  mention: ["openMention", "mentionLayer", "mentionSays"],
  //: Opened or drawn for their effect (the Library tab, the entity page, the palette).
  contacts: ["openContact", "openContactEditor", "renderContacts", "personMenu"],
  contactsVcf: ["importContactsFile"],
  //: saveEntry and saveEntryAsDraft are bound as click handlers, watchFiling is fire and forget: nobody reads a return value.
  captureSave: ["saveEntry", "saveEntryAsDraft", "watchFiling"],
  //: Callers ignore the value or await it; the ones read at once (`withTitle`, `announce`, `liveMarkdownRenderer`) stay in capture-ask.js.
  captureAskMore: ["loadCaptureDocuments", "createDocumentNamed", "renderCaptureDocuments", "renderCaptureDocumentAdder", "noteTemplateForUse", "openDocumentFromNote", "focusCaptureBox", "resetCaptureForm", "clearCaptureTagSuggestions", "renderCaptureTagSuggestions", "scheduleCaptureTagSuggestions", "scrollEditingEntryIntoView", "flashEntry", "openNoteAtPassage", "flashReminder", "flashCategory", "evidenceSwitchReset", "clearAskAnswerFoot", "stopAnswer", "newChat", "retryAnswer", "copyAnswer", "loadAskHistoryBadge"],
  palette: ["toggleAgentPalette", "openCommandBar", "agentStageFiles", "cmdPaletteAsk"],
  timeline: ["openTimelineTab", "renderTimeline", "paintTimeline", "syncTimelineViewSeg", "syncTimelineSelectUi", "timelineCalendarCall", "timelineJumpToDay", "openDayPage", "startTodaysNote", "startDayNote"],
  //: Every caller ignores the value or awaits it; the synchronous readers are in skills-boot.js.
  skills: ["saveFromApi", "loadSkills", "skillEditor", "runSkill", "startSkill", "loadChatSkills", "renderChatNudge", "resetChatNudge", "saveSkillList", "downloadJson", "blobToBase64", "downloadFromApi", "downloadBlob", "saveFile", "downloadExport", "askPrivateExport", "offerFreshBackup", "updateBatchCount", "enterSelectMode", "exitSelectMode", "batchMove", "batchTag", "batchEach", "batchDelete"],
  chatNaming: ["promptTitle"],
  libraryBulk: ["libraryMeta", "restoreBin"],
  filed: ["filedLine"],
  batchSpace: ["batchMoveToSpace", "rmSpace", "moveNotesToSpace", "moveThingsToSpace", "toggleSpaceHidden"],
  //: The web panel's doors: nobody reads a return value (the two synchronous readers stay in chat.js).
  statusTasks: ["noticeTaskTransitions"],
  statusSettings: ["renderSettings"],
  statusQuick: ["loadMostUsed"],
  askStarters: ["loadRecentQuestions", "loadSuggestions"],
  skeletonMemory: ["skeletonRemember"],
  statusEmbedding: ["nudgeEmbeddingProblem"],
  statusAiPill: ["renderAiPill"],
  phoneGestures: ["refreshNotePageNow"],
  appReset: ["quitApp", "clearAppCache", "forceReloadApp", "toggleAutonomousPanel"],
  notesSidebar: ["drawSidebar"],
  notesWire: ["wireNotesRail", "initEntryListKeyboardNav", "selectNoteRange", "offerWikiRename"],
  webPanel: ["toggleWebPanel", "closeWebReader", "stopWebRequest", "askAboutPage", "citeWebPage", "openWebReader", "renderWebPanelMenu", "renderWebPageAttachment", "refreshWebSearxngStrip", "clearWebSearchHistory"],
  //: What the Library list, the documents and every surface that names a board call into the board code (D22).
  //: Nobody reads a return value: a function whose answer is read (`wbCommandsLive`, `wbEditorSurfaceById`)
  //: cannot be one, and its caller tests `typeof` instead, meaning "no board is open".
  boards: ["createNewBoard", "openWhiteboardBoard", "wbMapFromDocument", "wbShowBoardsLanding", "wbBinBoard", "wbDeleteBoard", "addBoardToNote"],
  //: The gallery's redraw, asked for by the Library list and the boards' own Reload (boards-gallery.js).
  boardsGallery: ["renderLibraryBoardsGallery"],
  //: The lock card's offer of a backup when the notebook file is gone (INBOX 1573).
  accountRecovery: ["showRestoreOffer"],
  companionSettings: ["mountBuddyCustom", "mountBuddyActivities", "mountProfileLook", "nameMarkBuddyMakeIt", "nameMarkBuddyHide", "nameMarkBuddyToggle", "nameMarkBuddyCallBack", "nameMarkRepaintAll"],
  spaceSwap: ["swapSpace", "spaceEnterFor"],
  studio: ["openStudio", "speakNatural"],
  syncFolder: ["openFolderSync"],
  privateSpaces: ["privateSpaces"],
  companionRemark: ["nameMarkBuddyRemark", "nameMarkBuddyFiled"],
  remindersLate: ["reminderMadeUndo", "updateDueReadout"],
  chatPrivate: ["chatPrivateStart", "chatPrivateToggle", "chatPrivateLeave"],
  settingsPanes: ["renderTasks", "renderTaskHistory", "renderHealthBlock", "renderSamplingRows", "renderPersonas", "savePersonaList"],
  noteActions: ["openImprove", "closeImprove", "runImprove", "applyImprove", "reevaluateEntry", "attachFileTo", "attachFromLibrary"],
  libraryPick: ["pickEntryDialog", "pickLibraryItemDialog", "pickMediaDialog"],
  statusPanels: ["renderSearchEngineHealth", "emailSupportReport", "renderBackendPicker", "openUndoHistoryMenu", "openModelOffer"],
  featureModelSheet: ["openFeatureModelSheet"],
  dashLazy: ["renderOrphanNotesWidget", "renderBookmarksWidget", "renderNightWidget", "renderDigestWidget", "dashPatternBit", "dashSortBit", "dashTodayLine", "renderBackupsWidget"],
  dashArt: ["renderArtWidget"],
  phoneMore: ["openPhoneMoreSheet"],
  screenContext: ["screenContext"],
  mathEditor: ["openMathEditor"],
  mathField: ["openMathInPlace"],
  gestureKit: ["openChatModelPanel", "editChatAnswer", "explainNote", "commitExtractPreview", "toggleDictation", "recordThought", "pasteHighlight", "showAskAsOf", "openKebabSheet", "clearNotifications"],
  notesLazy: ["openNoteEditor", "toggleRowExpanded", "fullEntry", "nudgeUntaggedNotes", "nudgeReviewQueue", "refreshNoteSearchWhy", "loadSemanticEntries", "noMatchHint", "liveQueryBar", "saveCurrentSearch", "renderSavedSearches", "persistSavedSearches"],
  quickAdd: ["reminderComposeAdd"],
  featureRows: ["renderQuickLinks"],
  loadFailed: ["surfaceFailed"],
  appearancePanel: ["openAppearancePanel"],
  shortcutRun: ["runShortcut", "resetShortcuts", "setShortcutStatus", "setShortcutStatusError"],
  captureUpload: ["handleFileUpload", "commitCaptureImages", "uploadStagedFiles"],
  heldFiles: ["heldFilesKeep", "keepWords"],
  libraryAdd: ["addLibraryFiles"],
  //: The one question every reset asks (reset-ask.js).
  resetAsk: ["askReset"],
});
//: On their way before the first picture is pasted, as app.js's own list of these is.
whenScriptsLoaded().then(() => setTimeout(() => ["captureUpload", "heldFiles", "vault"].forEach(ensureModule), 3000));
//: A lone Alt is nobody's (INBOX 1422): its release hands focus to the window's
//: own menu, which stays until blur. Cancelled; Alt+key is untouched.
document.addEventListener("keydown", (e) => { document.altAlone = e.key === "Alt"; }, true);
document.addEventListener("keyup", (e) => { if (e.key === "Alt" && document.altAlone) e.preventDefault(); document.altAlone = false; }, true);
window.addEventListener("blur", () => { document.altAlone = false; });
//: Alt+= opens the equation editor, as in Word, in the boxes that write
//: markdown and in the Ask box (math-editor.js).
document.addEventListener("keydown", (event) => {
  if (!event.altKey || event.ctrlKey || event.metaKey || event.code !== "Equal") return;
  const box = event.target;
  //: By the box's id while the adapters are still on their way (maths1527: about 1 s after a fresh note box's first focus, Alt+= did nothing).
  //: editor.js is a boot script, so by the first key press `editorSurfaceKind` is defined.
  const kind = editorSurfaceKind(box) ?? (typeof EDITOR_SURFACES === "object" ? EDITOR_SURFACES[box?.id] ?? null : null);
  if (box?.id !== "question" && !["note", "document", "chat", "board"].includes(kind)) return;
  event.preventDefault();
  openMathEditor({ target: box });
});

//: **The characters** (audit 1028 S3). avatars.js and atlas.js, the faces, the
//: companion and Atlas, were 248 KB of the 574 KB gzipped the lock screen waited
//: for; they are the `characters` bundle now and arrive once the app is open and
//: idle (page-ahead.js `loadCharactersIdle`, called when the opening curtain lifts). Until then
//: a call into them goes one of three ways, and each is chosen by what the caller
//: does with the answer:
//:
//: 1. **A stand-in** (below) when nobody reads the return value. It never fetches
//:    anything: the bundle is on its way. A cue (Atlas proud of a saved note, the
//:    companion hearing a bell) is stale a second later and is dropped; a sync
//:    (apply this setting, redraw that mark) is idempotent and is replayed once,
//:    with its last arguments, when the bundle arrives.
//: 2. **`afterCharacters(fn)`** when the caller draws a face: runs now once they are
//:    in, else when they arrive, in call order and once per function.
//: 3. **`charactersLoaded`** where the answer is "is there a companion to ask", which
//:    is no before they arrive (whiteboard.js).
//:
//: A bundle that reaches into them at once, not from a call of theirs, lists
//: the files first (`CHARACTER_DEPENDENTS`: the welcome card's Atlas, and the
//: companion's own menu, throws, remarks and Atlas's motion and tail, which call
//: avatars.js and atlas.js by name: tests/test_lazy_bundle_calls.py reads the list);
//: `characters-ready.js`, last in the list, reports the arrival whichever
//: bundle asked for the files.
let charactersLoaded = false;
const characterWaiters = new Set();
const characterBacklog = new Map();
const CHARACTER_DEPENDENTS = ["onboarding", "companionSettings", "companionMenu", "companionMicro", "companionThrow", "companionRemark", "atlasLife", "atlasMotion"];
for (const name of CHARACTER_DEPENDENTS) LAZY_MODULES[name] = [...LAZY_MODULES.characters, ...LAZY_MODULES[name]];

//: `fallback` is a face that needs no bundle (`plainHead`, or the app's emblem): it
//: runs instead of `fn` when the bundle could not be fetched (offline, a 500), so
//: a head is never left empty for good.
const characterFallbacks = new Map();

function afterCharacters(fn, fallback) {
  if (charactersLoaded) fn();
  else if (characterWaiters.failed) fallback?.();
  else {
    characterWaiters.add(fn);
    if (fallback) characterFallbacks.set(fn, fallback);
  }
}

function charactersLost() {
  characterWaiters.failed = true;
  characterWaiters.clear();
  for (const fallback of characterFallbacks.values()) runCharacterJob(fallback);
  characterFallbacks.clear();
}

//: The app's own mark, already in the page (phone-shell.js), as the app's head.
function emblemHead(holder, size) {
  holder.replaceChildren();
  renderEmblem(holder, size, { animate: true });
}

//: The name's initial in a quiet disc, for a head whose face did not arrive.
function plainHead(holder, name) {
  const initial = document.createElement("span");
  initial.className = "plain-head";
  initial.textContent = String(name || "?").trim().charAt(0).toUpperCase() || "?";
  holder.replaceChildren(initial);
  ensureModule("plainHead");
}

function runCharacterJob(fn, args = []) {
  try {
    fn(...args);
  } catch (error) {
    console.error(error);
  }
}

function installCharacterStandIns(names, replay) {
  for (const name of names) {
    window[name] = (...args) => {
      if (replay) characterBacklog.set(name, args);
    };
  }
}
//: Cues: the moment has passed by the time the bundle is in (a bell, a toast, a
//: saved note, the read-aloud's start and end, the perch check's nudge).
installCharacterStandIns(["nameMarkBuddyNoteOpened", "atlasOn", "nameMarkBuddyCue", "nameMarkBuddySound", "nmbTickArm"], false);
//: Syncs and one-offs: the companion's settings, Atlas's look, a streak, the
//: Show or Hide row.
installCharacterStandIns([
  "syncNameMarkBuddy", "nameMarkBuddyMotionApply", "nameMarkBuddySizeSelect",
  "nameMarkBuddySetSize", "nameMarkBuddyHint",
  "atlasRepaint", "atlasStreak", "nameMarkBuddyStreak",
], true);

//: Whether a companion is on or about to be (the palette's Show or Hide row,
//: and its toggle). Reads a setting and the page, so it lives here, not in the
//: bundle the row has to be built before.
function nameMarkBuddyShowing() {
  return (prefs.get("avatar-buddy") || "off") !== "off" || !!document.getElementById("nm-buddy");
}

//: What a person reads when a lazy file could not be fetched; said once a few
//: seconds, not per keystroke. Callers that need the file check the boolean
//: `lazyScript` / `ensureModule` resolve with and call this when it is false.
function lazyLoadFailed(what = "That part of Tessellate") {
  if (!navigator.onLine || Date.now() - lazyLoadFailed.at < 4000) return;
  lazyLoadFailed.at = Date.now();
  //: Offline, the Offline pill already says so: stay quiet (L-ui-modernisation-344).
  toast(`${what} needs a connection. Try again once online.`);
}

//: **A lazy bundle's "when the page is ready" is now.** A file loaded on first
//: use missed its `DOMContentLoaded` listener (the Library sub-tabs had no
//: handler), so wiring runs at once when the document is parsed. A microtask,
//: not a direct call: the wiring reads `let` bindings declared further down
//: its file, which a direct call reached before they existed.
function onDomReady(fn) {
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", fn);
  else queueMicrotask(fn);
}

//: **Once `name` has run, without fetching it** (L-general-109): a warmed file's own follow-up waits for a visit; its
//: `ensureModule` pulled the bundle and `library-lazy.css` (`@property`: 2,447 elements restyled, 373ms at 4x, idle).
//: Here, not in app.js, whose gzipped size is ratcheted; `ensureModule` resolves the waits once a bundle has run.
ensureModule.waits = {};
ensureModule.when = (name) => new Promise((done) => (ensureModule.ready.has(name) ? done(true) : (ensureModule.waits[name] ||= []).push(done)));
//: After the Library's page, not with it: it holds the page's paste and drop.
["library", "libraryList"].forEach((page) => ensureModule.when(page).then(() => ensureModule("libraryAdd")));


//: One helper for the three "fetch it before it is wanted" doors: `bundle` is
//: fetched the first time `type` reaches a target matching `selector`.
//: `bundle` may be a function, run in place of `ensureModule`.
function warmOnFirst(type, selector, bundle) {
  document.addEventListener(type, function warm(event) {
    if (!event.target?.closest?.(selector)) return;
    document.removeEventListener(type, warm);
    typeof bundle === "function" ? bundle() : ensureModule(bundle);
  });
}
//: **Graph and Library code on intent, never in idle** (L-general-154, hub decision 2026-12-06): an idle warm after the first
//: touch pulled the graph bundle, d3 and the library bundle into a session that only wrote notes (25 requests, 220 KB after one
//: focus of the note box). The pointer or focus reaching a tab's button or page starts its bundle, so the press finds it in flight.
for (const type of ["pointerover", "focusin"]) {
  warmOnFirst(type, "#tab-btn-graph, #tab-graph", "graph");
  warmOnFirst(type, "#tab-btn-library, #tab-library", "libraryList");
  //: The Timeline and the selection bar's actions (L-general-153), on the same terms.
  warmOnFirst(type, "#tab-btn-timeline", "timeline");
  //: The popup agent's status-bar button.
  warmOnFirst(type, "#status-agent, #status-more", "palette");
  warmOnFirst(type, "#select-btn, #timeline-select-btn, #chat-input", "skills");
  //: Chat's first press runs these three bundles and their sheets inside the click (L-ui-modernisation-391): the pointer's way there starts them.
  warmOnFirst(type, "#tab-btn-chat", () => (["chatList", "skills", "chatTurn"].forEach(ensureModule), ["/js/chat-order.js", "/js/chat-folders.js"].forEach((file) => lazyScript(file))));
  warmOnFirst(type, "li[data-id], [data-image-edit]", "notePicture");
  //: A note's Edit button: the edit form mounts the rendering editor, so its bundle and engine load while the pointer is on the way
  //: (L-ui-modernisation-335: the first open waited on them, 839 ms of long tasks at 4x CPU), then its first mount, which waits for an idle slot (L-general-465).
  warmOnFirst(type, 'li[data-id] button[title="Edit this note"]', () => ensureModule("library").then((ok) => ok && window.loadCodeMirror?.()).then((CM) => CM && window.mountNoteSurface?.warm()));
}
//: **The Diagram builder's doors warm Mermaid** (L-ui-modernisation-345, hub decision 2026-12-06): the dialog paints in about 30 ms,
//: then Mermaid's first compile in the drawing frame was one 105 to 181 ms task. Its doors (Ctrl+K, the "/" menus, Quick access, the
//: Library's New diagram, a board's Insert) are rows named for it, so the pointer or focus reaching one compiles it while it travels.
function warmOnLabel(pattern, run) {
  const types = ["pointerover", "focusin"];
  const warm = (event) => {
    const row = event.target?.closest?.('button, a, [role="option"], [role="menuitem"]');
    if (!row || !pattern.test(row.textContent)) return;
    types.forEach((type) => document.removeEventListener(type, warm, true));
    run();
  };
  types.forEach((type) => document.addEventListener(type, warm, true));
}
warmOnLabel(/Diagram builder|New diagram/, () => ensureModule("mermaid").then((ok) => ok && window.mermaidRequest?.("flowchart TD\n  A")));
//: The chat turn's code is fetched while the person types, so Send finds it in.
warmOnFirst("focusin", "#chat-input", "chatTurn");
//: The popup agent's box takes typing for commands too, so its turn is fetched at the first key, not the first focus.
warmOnFirst("input", "#command-palette-input", "chatTurn");

//: A note card's ... menu rows are fetched when the pointer first reaches a card, so the first press finds them in.
warmOnFirst("pointerover", "li[data-id] .menu-wrap", "entryMenu");
//: A slider fetches the value field on its first hover or focus (a keyboard-only reach too), so its readout becomes typeable (INBOX 1694 c, value-field.js). Range inputs only: a plain number box has no readout to upgrade.
warmOnFirst("pointerover", "[type=range]", "vf");
warmOnFirst("focusin", "[type=range]", "vf");
//: A picture in a note, a card's thumb or a file opens the viewer, ten files fetched on the first press: on the owner's
//: desktop that press took long enough that repeat presses each opened one (2026-12-13), so the pointer's way there starts them.
warmOnFirst("pointerover", ".attachment-thumb, .entry-inline-image, .dash-list-thumb, .thumb-wrap", "lightbox");
//: The gallery and the miniature drawer are fetched when the pointer or focus first reaches the Boards & maps sub-tab, so the press finds them in (INBOX 1772). Not the board code: running 2.3 MB just before the press would delay the first card.
for (const type of ["pointerover", "focusin"]) for (const bundle of ["boardsGallery", "mapPreview"]) warmOnFirst(type, '#library-subtabs [data-target="library-view-whiteboard"]', bundle);
//: Fetched when it is likely wanted, so the first chord, drop, paste or Save finds it in.
//: The phone's ⋯ sheet too, before the server can go away (L-ui-modernisation-2931).
setTimeout(() => ensureModule("shortcutRun"), 3000);
setTimeout(() => innerWidth < 600 && ensureModule("gestureKit"), 3000);
warmOnFirst("focusin", "#entry-content, .note-surface, #doc-editor", "captureUpload");
installStandIns({ chatDocs: ["importChatDocuments", "keepUnreadableChatFile", "commitStagedDocuments"] });
//: The chat list and opening a chat (chat-list.js, 2026-11-21, the gzip budget).
//: chat-forks-lazy.css rides along: the rows draw the fork mark it styles (L-chat-1654).
LAZY_MODULES.chatList = ["/css/chat-forks-lazy.css", "/js/sheets-selects-late.js", "/js/chat-list.js"];
installStandIns({ chatList: ["loadConversationList", "openConversation"] });
//: Forking a chat and the tree of its forks (chat-forks.js, L-chat-1654): fetched on the first press.
LAZY_MODULES.chatForks = ["/css/chat-forks-lazy.css", "/js/chat-forks.js"];
installStandIns({ chatForks: ["chatForks"] });
//: Asking about a passage, from the selection bar and the OCR workspace: a press, so not boot bytes.
installStandIns({
  askHistory: ["attachSelectionContext"],
});
//: The calendar, the tasks and the reminders on paper (print-lists.js, L-general-4749): a press, and nobody reads a value.
LAZY_MODULES.printLists = ["/js/print-lists.js"];
installStandIns({ printLists: ["printList"] });
//: Two notes side by side, what differs marked (compare-notes.js).
LAZY_MODULES.compareNotes = ["/css/compare-lazy.css", "/js/compare-notes.js"];
installStandIns({ compareNotes: ["compareNotes"] });
//: Notes as one web page anybody can open (web-copy.js).
LAZY_MODULES.webCopy = ["/js/web-copy.js"];
installStandIns({ webCopy: ["saveWebCopy"] });
//: Notes, Tasks (tasks-view.js), the card and the nesting in the Goals view's sheet.
LAZY_MODULES.tasksView = ["/css/goals-lazy.css", "/js/capture-ask-late.js", "/js/pick-row.js", "/js/tasks-acts.js", "/js/row-select.js", "/js/list-kit.js", "/js/tasks-view.js"];
//: Notes, Promises (promises-view.js): the drawn check and the chips are the Tasks view's.
//: The file pointed at, beside the Files list in a wide window: once the list is up (library-docs-images.js).
LAZY_MODULES.filePreview = ["/css/file-preview-lazy.css", "/js/picture-name.js", "/js/side-pane.js", "/js/file-preview.js"];
//: The chosen bookmark's page, beside its list or as a sheet: once the list is up (library-selectbars.js).
LAZY_MODULES.bookmarkPage = ["/css/file-preview-lazy.css", "/js/side-pane.js", "/js/library-offers.js", "/js/picture-name.js", "/js/pick-row.js", "/js/edit-merge.js", "/js/library-bookmark-page.js"];
//: A note or a document read beside the page (beside.js).
LAZY_MODULES.beside = ["/css/beside-lazy.css", "/js/beside.js"];
installStandIns({ beside: ["openBeside"] });
LAZY_MODULES.fullscreenSoft = ["/js/fullscreen-soft.js"];
LAZY_MODULES.reminders = ["/css/reminders-lazy.css", "/js/reminder-edit.js"];
//: The month under the add form: after the page is up (reminder-edit.js asks for it), so the tab press never waits for it.
LAZY_MODULES.reminderMonth = ["/js/date-field.js", "/js/reminder-month.js"];
//: The earlier notes under the New note form, with the row they are drawn as and the preview a press opens.
LAZY_MODULES.captureClose = [...LAZY_MODULES.connections, ...LAZY_MODULES.wikiPeek, "/js/capture-close.js"];
LAZY_MODULES.stillOpen = ["/css/goals-lazy.css", "/css/still-open-lazy.css", "/js/list-kit.js", "/js/capture-ask-late.js", "/js/still-open.js", "/js/dash-still-open.js"];
LAZY_MODULES.promisesView = ["/css/goals-lazy.css", "/css/promises-lazy.css", "/js/status-late.js", "/js/list-kit.js", "/js/promises-view.js"];
//: The lock screen's prompt mode (lock-prompt.js): every caller asks after a press, so it is fetched then, not at boot (BOOT_ELEMENTS_CAP).
LAZY_MODULES.lockPrompt = ["/js/lock-prompt.js"];
installStandIns({ lockPrompt: ["askPasswordPrompt"] });
//: **The screensaver** (screensaver-control.js; L-documents-264, L-general-3386): fetched once the lock screen has stood a
//: while, or at once when a start locked the app first (`screensaver-now`). The wait and every setting are that file's.
LAZY_MODULES.screensaver = ["/js/status-late.js", "/css/screensaver-lazy.css", "/js/screensaver-list.js", "/js/screensaver-control.js"];
//: What draws a scene, and each scene's own file, fetched for the one that is to be seen (`screensaverFetch`, screensaver-control.js).
LAZY_MODULES.screensaverDraw = ["paint", "stage-2d", "stage", "world", "life", "travel", "land", "companion"].map((name) => `/js/screensaver-${name}.js`).concat("/js/screensaver.js");
LAZY_MODULES.screensaverSettings = ["/js/status-late.js", "/js/screensaver-settings.js"];
installStandIns({ screensaver: ["screensaverDo"] });
//: The one shortcut a locked notebook answers (settings-wiring.js drops the rest): the scene shows nothing of it.
document.addEventListener("keydown", (e) => {
  if (!(e.ctrlKey || e.metaKey || e.altKey) || !notebookLocked() || !matchesShortcut(e, shortcuts.screensaver.keys)) return;
  e.preventDefault();
  screensaverDo("start");
});
const screensaverArm = () => {
  const wait = sessionStorage.getItem("screensaver-now") ? 0 : 20000;
  setTimeout(() => $("lock-overlay").classList.contains("hidden") || screensaverDo("arm", wait), wait);
};

//: What fetches a lost file again, in before any bundle is.
lazyScript("/js/lazy-back.js");

//: **A door stays a stand-in until its whole bundle is in.** The files run one by one, so a press in the gap reached the
//: real function before its neighbours: an Ask in the app's first second stopped at `digestMore is not defined`, its Stop
//: button up for good (CI, 2026-12-25). Called as each script lands and once the bundle is whole; a call made by a file
//: as it loads (`currentScript`) goes straight through. An entry may bring a `front` (settings-wiring.js, `openFinder`):
//: it answers at once and does its own waiting, so it is the door the whole time (CI, 2027-01-02: Ctrl+K pressed while
//: the last file came opened nothing, and "Open the bin" searched for "n the bin").
ensureModule.hold = (() => {
  const doors = new Map(); // name: { door, real }
  const enter = (module, real) => (_, self, args) => (document.currentScript || ensureModule.ready.has(module) ? real.apply(self, args) : ensureModule(module).then(() => real.apply(self, args)));
  return () => {
    for (const [name, [module, standIn, front]] of installStandIns.doors) {
      if (!lazyModuleLoads.has(module)) continue;
      const real = window[name];
      const held = doors.get(name);
      if (ensureModule.ready.has(module)) {
        if (held?.door === real) window[name] = held.real;
        installStandIns.doors.delete(name);
      } else if (real !== standIn && real !== front && held?.door !== real) {
        const door = front || new Proxy(real, { apply: enter(module, real) });
        doors.set(name, { door, real });
        window[name] = door;
      }
    }
  };
})();

//: **A lazy file that is a real ES module** (L-general-3708; how to add one: docs/ARCHITECTURE.md). `import()` with the
//: file's own stamp, the URL a script tag would have had; its exports go on `window`, where the classic scripts and the
//: stand-ins look. Kept in `lazyFileLoads` like any file. A failed `import()` stays failed for its URL (the browser's
//: module map), so a retry asks for another. A module loads through its bundle (`lazyFiles`), never `lazyScript`.
lazyScript.modules = new Set(["/js/edit-conflict.js"]);
lazyBundleRuns.modules = lazyScript.modules; //: never joined into a run of classic scripts
lazyScript.failed = {};
lazyScript.module = (file) => {
  if (!lazyFileLoads.has(file)) {
    const again = lazyScript.failed[file] ? `&retry=${lazyScript.failed[file]}` : "";
    lazyFileLoads.set(
      file,
      import(file + lazyAssetStamp(file) + again).then(
        (exports) => (Object.assign(window, exports), ensureModule.hold?.(), true),
        (error) => {
          console.warn(`${file} did not load`, error);
          lazyScript.failed[file] = (lazyScript.failed[file] || 0) + 1;
          return !lazyFileLoads.delete(file);
        }
      )
    );
  }
  return lazyFileLoads.get(file);
};

//: **A bundle's scripts in one request** (here, not in app.js: its gzip cap) (L-general-143; routes_bundle.py): the Library's 88 files were 176 requests.
//: One url per unbroken run of `/js/` files (a vendor file between two runs must run between them, so it splits the
//: run) naming the files and a hash of their stamps (the cache key); one already loaded stays out of it.
//: **A run is at most `LAZY_RUN_MAX` files (in lazyBundleRuns)** (L-world-class-2073): the characters bundle's 26 files were one script that evaluated
//: in one long task (43 to 65 ms median at 4x CPU, over the 50 ms bar). Runs of eight evaluate as separate tasks, in order.
function lazyBundleRuns(files) {
  const runs = [];
  const LAZY_RUN_MAX = 8;
  let cur = [];
  for (const f of [...files, ""]) {
    const joins = f.startsWith("/js/") && !lazyFileLoads.has(f) && !lazyBundleRuns.modules?.has(f);
    if (joins) cur.push(f);
    if (cur.length && (!joins || cur.length === LAZY_RUN_MAX)) (runs.push(cur), (cur = []));
  }
  return runs.filter((js) => js.length >= 4).map((js) => {
    let h = 0;
    for (const c of js.map(lazyAssetStamp).join()) h = (Math.imul(h, 31) + c.charCodeAt(0)) | 0;
    return { js, url: `/bundle.js?f=${js.map((f) => f.slice(4))}&h=${(h >>> 0).toString(36)}` };
  });
}
//: **A bundle the Library's warm is still fetching is not asked for twice** (L-whiteboard-145): a board opened
//: while `libraryWarmDocEngine`'s `fetch` was in flight inserted the same url as a script, and the cache does not
//: join the two, so 300 KB came down twice. The insertion waits for that fetch, then reads the cache.
function lazyFiles(files) {
  const warm = lazyBundleRuns(files).map((run) => lazyFiles.warm.get(run.url)).filter(Boolean);
  if (warm.length) {
    const later = Promise.all(warm).then(() => lazyFiles(files));
    return files.map((f, i) => later.then((loads) => loads[i]));
  }
  const first = new Map(lazyBundleRuns(files).map((run) => [run.js[0], run]));
  return files.map((f) => {
    const run = first.get(f);
    if (run) {
      const one = lazyScript(run.url, 1);
      for (const g of run.js) lazyFileLoads.set(g, one);
      one.then((ok) => ok || run.js.forEach((g) => lazyFileLoads.get(g) == one && lazyFileLoads.delete(g)));
    }
    return lazyScript.modules?.has(f) ? lazyScript.module(f) : lazyScript(f);
  });
}
//: A low-priority warm fetch, kept on `lazyFiles.warm` while in flight so `lazyFiles` can wait for it.
lazyFiles.warm = new Map();
lazyFiles.fetchWarm = (file) => lazyFiles.warm.set(file, fetch(file, { priority: "low" }).catch(() => 0).finally(() => lazyFiles.warm.delete(file))).get(file);

//: **Every colour field opens the app's own picker** (L-ui-modernisation-8501): one listener, so a field added later has
//: it too. The browser's dialog is only for a bundle that will not load, and the next press tries it again.
document.addEventListener?.("click", (e) => {
  const field = e.target;
  if (!field.matches?.('input[type="color"]') || field.disabled) return;
  e.preventDefault();
  ensureModule("colourPicker").then((ok) => (ok ? ColourPicker.forField(field) : field.showPicker()));
}, true);
document.addEventListener?.("wheel", () => ensureModule("wheelShield"), { once: true, capture: true, passive: true });
