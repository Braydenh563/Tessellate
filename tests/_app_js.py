"""Where the app's own code lives, now that app.js is being split.

`frontend/js/app.js` was one file of 50,000 lines. The split (INBOX 426 cc,
`docs/roadmap/archive/agent-remaining/appjs-split.md`) cuts it into classic scripts
loaded in its own order, each a contiguous range of the old file, so
concatenating them in index.html's order reproduces the old app.js (less
the two blocks the plan moves on purpose). A test that read app.js to find a
function or a table means "the app's code", and reads `app_js_text()` now;
a test that means the file app.js itself (the lazy loader's tables, which
stay there) keeps reading `APP_JS`.

The list is read from index.html, not written here: every local script from
`/js/app.js` through `/js/agent-activity.js` (the first piece split out, in
5b1f809) in the order the page loads them. A new file added to the page in
that stretch is in the list without an edit here, which is the point.

Not named `test_*.py` on purpose, as `_css_paths.py`.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from tests._js_scope import FOLDED, GRAPH_CANVAS_FILES, js_text, unwrapped

FRONTEND_DIR = Path(__file__).resolve().parents[1] / "frontend"
#: The scripts live in `frontend/js/` (2026-10-03); `sw.js` alone stays at the
#: frontend root, because a service worker only controls pages under its own path.
JS_DIR = FRONTEND_DIR / "js"
APP_JS = JS_DIR / "app.js"
INDEX_HTML = FRONTEND_DIR / "index.html"

FIRST = "app.js"
LAST = "agent-activity.js"


def app_js_files() -> list[Path]:
    """The app's scripts in load order, from app.js to agent-activity.js."""
    html = INDEX_HTML.read_text(encoding="utf-8")
    names = re.findall(r'<script src="/js/([A-Za-z0-9_.-]+\.js)', html)
    start = names.index(FIRST)
    end = names.index(LAST)
    return [JS_DIR / name for name in names[start : end + 1]]


#: Pieces of the app's code moved out of the boot scripts to load on first use
#: (lazy-entries.js, `LAZY_MODULES`). Still the app's code for every test that reads
#: it, so `app_js_text` includes them; not in `app_js_files`, which is what
#: loads at boot and what the gzip budget counts.
LAZY_PIECES = ("ask-starters.js", "tab-order.js", "chat-picker.js", "chat-stage.js", "library-add-files.js", "quick-note-files.js", "held-files.js", "lock-prompt.js", "features-sheet.js", "screensaver.js", "ink-shapes.js", "sketch-ink.js", "sketch-file.js", "sketch-colour.js", "sketch-page.js", "sketch-select.js", "sketch-host.js", "screensaver-control.js", "screensaver-settings.js", "panel-movable.js", "panel-stacking.js", "panel-edges.js", "clock-panel.js", "kept-numbers.js", "reminder-triage.js", "reminder-follow.js", "notes-lazy.js", "lightbox-view.js", "lightbox-film.js", "lightbox-zoom.js", "lightbox-pages.js", "lightbox-read.js", "lightbox-info.js", "lightbox-doc.js", "lightbox-keys.js", "edit-conflict.js", "categories-panel.js", "tag-manager.js", "chip-menus.js", "note-history.js", "ask-history.js", "settings-data.js", "meaning.js", "settings-find.js", "settings-models.js", "tag-suggest.js", "search-suggest.js", "sketch-pad.js", "writing-desk.js", "attachment-actions.js", "ocr-engine.js", "quick-note.js", "quick-access.js", "field-clear.js", "date-field.js", "assistant-avatar.js", "suggestions-inbox.js", "entity-page.js", "link-types.js", "note-properties.js", "reveal-targets.js", "shortcut-sheet.js", "shortcut-fixed.js", "onboarding.js", "update-dialogs.js", "app-palette.js", "palette-utility.js", "note-panels.js", "settings-controls.js", "settings-prefs.js", "note-edit-panels.js", "attach-to.js", "notes-rail-spy.js", "dash-boards.js", "model-bench.js", "web-clip.js", "app-import.js", "usage-ledger.js", "chord-guide.js", "note-templates.js", "atlas-motion.js", "atlas-micro.js", "help-chat.js", "help-chat-stream.js", "mermaid-draw.js", "code-colour.js", "settings-packages.js", "batch-space.js", "atlas-life.js", "atlas-props.js", "atlas-toss.js", "atlas-flat.js", "atlas-morph.js", "companion-menu.js", "companion-settings.js", "drag-edge.js", "pick-row.js", "vault-unlock.js", "nav-history.js", "icon-picker.js", "icon-picker-icons.js", "note-pick-preview.js", "tour.js", "questions-view.js", "ask-compose.js", "ask-digest.js", "meetings.js", "chat-edit.js", "screen-driver.js", "quickadd-lines.js", "quickadd.js", "search-kinds.js", "search.js", "statistics.js", "utility-tools.js", "captions.js", "translate.js", "srs.js", "app-features.js", "chat-undo.js", "web-results.js", "chat-private.js", "chat-time.js", "notifications.js", "shared-intake.js", "undo-kit.js", "connections.js", "timeline-calendar.js", "timeline-cal-add.js", "timeline-cal-holidays.js", "timeline-detail.js", "task-steps.js", "chat-tasks.js", "improve-panel.js", "lightbox-actions.js", "settings-health.js", "dash-orphans.js", "dash-night.js", "personas-pane.js", "dash-day.js", "library-pick.js", "feature-model-sheet.js", "status-panels.js", "phone-more.js", "phone-settings-jump.js", "gesture-kit.js", "load-failed.js", "reminder-edit.js", "reminder-month.js", "other-names.js", "file-preview.js", "image-layout.js", "obj-ref.js", "obj-order.js", "obj-drag.js", "obj-reorder.js", "obj-clip.js", "obj-carry.js", "obj-tray.js", "popup-glyph.js", "capture-card.js", "capture-card-more.js", "capture-stage.js", "attach-accept.js", "chat-docs.js", "chat-turn.js", "chat-turn-stream.js", "chat-turn-after.js", "chat-turn-agent.js", "entry-menu.js", "answer-kit.js", "answer-cite.js", "answer-ground.js", "answer-tools.js", "map-preview.js", "citation-peek.js", "space-swap.js", "table-block.js", "entry-card.js", "dash-art.js", "scroll-row.js", "confirmed-patterns.js", "value-field.js", "studio.js", "sync-folder.js", "board-embed.js", "web-panel.js", "status-tasks.js", "status-settings.js", "status-quick.js", "ask-starters.js", "status-embedding.js", "status-ai-pill.js", "notes-wire.js", "notes-sync.js", "notes-sidebar.js", "phone-gestures.js", "app-reset.js", "library-bulk.js", "note-groups.js", "chat-ghost.js", "composer-lint.js", "chat-steps.js", "goals-view.js", "tasks-acts.js", "tasks-view.js", "promises-view.js", "ndjson-read.js", "tool-consent.js", "chat-order.js", "chat-folders.js", "doc-agent-review.js", "model-spec.js", "settings-controls-data.js", "settings-controls-lan.js", "settings-controls-maintenance.js", "settings-controls-panes.js", "settings-controls-appearance.js", "settings-controls-learned.js", "settings-controls-adapt.js", "settings-controls-about.js", "tour-sections.js", "meetings-recordings.js", "meetings-recordings-more.js", "settings-log.js", "settings-pane-tools.js", "settings-sections.js", "settings-looks.js", "settings-appearance.js", "shortcut-run.js", "capture-upload.js", "chat-list.js", "chat-forks.js", "palette-notes.js", "batch-more.js", "skill-editor.js", "chat-nudge.js", "ai-tools-late.js", "capture-ask-late.js", "chat-agent-late.js", "chat-attach-late.js", "chat-late.js", "media-late.js", "sheets-selects-late.js", "selection-popup.js", "shell-reminders-late.js", "navigation-late.js", "note-cards-late.js", "notes-list-late.js", "notes-list-view-late.js", "phone-shell-late.js", "settings-late.js", "settings-panes-late.js", "settings-wiring-late.js", "status-bar-late.js", "status-late.js", "timeline-late.js", "skills.js", "palette.js", "editor.js", "capture-save.js", "capture-ask-more.js", "type-focus.js", "row-edit.js", "settings-templates.js", "settings-drafts.js", "diff-words.js", "sidebar-more.js", "side-pane.js", "library-offers.js", "library-bookmark-page.js", "birthdays.js", "contacts-vcf.js", "screensaver-art.js", "screensaver-companion.js", "screensaver-deep.js", "screensaver-home.js", "screensaver-lake.js", "screensaver-life.js", "screensaver-list.js", "screensaver-nature.js", "screensaver-night.js", "screensaver-paint.js", "screensaver-paper.js", "screensaver-pond.js", "screensaver-relief.js", "screensaver-savers.js", "screensaver-sky.js", "screensaver-stage-2d.js", "screensaver-stage.js", "screensaver-tiles.js", "screensaver-tilings.js", "screensaver-wash.js", "screensaver-world.js", "bg-art-scenes.js", "page-outline.js", "page-ahead.js", "timeline-cal-blocks.js", "kept-words.js", "chat-keep.js", "screensaver-travel.js", "screensaver-rooms.js", "screensaver-land.js", "screensaver-forest.js", "screensaver-hills.js", "screensaver-quiet.js", "picture-frame.js", "chart-picture.js", "page-aside.js", "chat-aside.js", "timeline-aside.js", "answer-sources.js")
LAZY_PIECES += ("find-order.js", "find-box.js")
LAZY_PIECES += ("colour-picker.js", "avatars-doings.js")
LAZY_PIECES += ("timeline-cal-year.js", "timeline-cal-fit.js", "lazy-back.js")
LAZY_PIECES += ("chat-copy.js", "mac-chords.js", "note-again.js", "moved-lines.js", "documents-written.js", "help-tab.js")
LAZY_PIECES += ("reset-ask.js", "item-words.js")


@lru_cache(maxsize=1)
def _joined() -> str:
    paths = [*app_js_files(), *(JS_DIR / name for name in LAZY_PIECES)]
    return "\n".join(_flat(unwrapped(path.read_text(encoding="utf-8"))) for path in paths)


def app_js_text() -> str:
    """The app's code: every file in `app_js_files()`, joined in load order."""
    return _joined()


def day_words_js() -> str:
    """`clockOptions.day` and `.days` as prefs.js has them, for a node harness that stubs `clockOptions`."""
    source = (JS_DIR / "prefs.js").read_text(encoding="utf-8")
    start = source.index("clockOptions.day = ")
    return source[start:source.index("clockOptions.formatter = ", start)]


@lru_cache(maxsize=1)
def index_html_text() -> str:
    """index.html as written, one shared copy: 180 modules each held their own (2 MB a copy, a worker)."""
    return INDEX_HTML.read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def all_js_text() -> str:
    """Every script in `frontend/js`, as written, joined in name order (one shared copy for the
    modules that scan all of it)."""
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(JS_DIR.glob("*.js")))


#: Pieces moved out of a boot script into lazy files (2026-10-12, the gzip
#: budget): a test that reads the boot file by name also means these.
MOVED_OUT = {
    "note-edit-panels.js": ("note-edit-kept.js",),
    "media.js": ("media-late.js", "sketch-host.js"),
    "panel-movable.js": ("panel-stacking.js", "panel-edges.js"),
    "whiteboard-export.js": ("whiteboard-map-propose.js",),
    "whiteboard-commands.js": ("whiteboard-help-sheet.js",),
    "help-chat.js": ("help-chat-stream.js",),
    "reveal-targets.js": ("shortcut-sheet.js", "shortcut-fixed.js"),
    "documents-wiring.js": ("documents-format-bar.js",),
    "documents-commands.js": ("documents-block-move.js",),
    "whiteboard-ctxmenu.js": ("whiteboard-ctxmenu-wire.js",),
    "whiteboard-map-record.js": ("whiteboard-map-crosslink.js",),
    "whiteboard-map-strip.js": ("whiteboard-map-multi.js",),
    "whiteboard-handles.js": ("whiteboard-path-move.js",),
    "whiteboard-map-edges.js": ("whiteboard-map-ribbons.js",),
    "whiteboard-map-radial.js": ("whiteboard-map-chrome.js",),
    "whiteboard-map-more.js": ("whiteboard-map-grammar.js",),
    "whiteboard-view.js": ("whiteboard-cull.js",),
    "app-palette.js": ("palette-notes.js", "palette-utility.js",),
    #: The Find box (L-general-8506): the order of its rows and the rows themselves.
    "search.js": ("find-order.js", "find-box.js",),
    "lightbox-view.js": ("lightbox-film.js", "lightbox-zoom.js", "lightbox-pages.js", "lightbox-read.js", "lightbox-info.js", "lightbox-doc.js", "lightbox-keys.js",),
    "documents-cm.js": ("documents-cm-widgets.js",),
    "reply-kit.js": ("reply-calc-tex.js", "reply-calc-panes.js", "reply-layout.js",),
    "chat-turn.js": ("chat-turn-stream.js", "chat-turn-after.js", "chat-turn-agent.js",),
    "answer-kit.js": ("answer-cite.js", "answer-sources.js", "answer-ground.js", "answer-tools.js", "answer-foot.js",),
    "ai-tools.js": ("task-steps.js", "chat-tasks.js", "improve-panel.js", "diff-words.js", "feature-model-sheet.js", "gesture-kit.js", "answer-kit.js", "ai-tools-late.js",),
    "menus.js": ("gesture-kit.js", "entry-menu.js", "menus-help.js",),
    "notes-list.js": ("skeleton-memory.js", "notes-lazy.js", "notes-wire.js", "notes-sync.js", "notes-sidebar.js", "row-window.js", "notes-list-load.js", "notes-list-view.js", "notes-list-late.js", "notes-list-view-late.js",),
    "note-cards.js": ("map-preview.js", "entry-card.js", "note-cards-late.js",),
    "markdown.js": ("table-block.js", "board-embed.js"),
    "sheets-selects.js": ("sheets-selects-late.js", "personas-pane.js", "gesture-kit.js", "sidebar-resize.js", "chat-list.js"),
    "lightbox.js": ("lightbox-actions.js",),
    "settings.js": ("settings-health.js", "settings-controls.js", "settings-controls-data.js", "settings-controls-lan.js", "settings-controls-maintenance.js", "settings-controls-panes.js", "settings-log.js", "settings-pane-tools.js", "settings-sections.js", "settings-looks.js", "settings-appearance.js", "settings-controls-appearance.js", "settings-controls-learned.js", "settings-controls-adapt.js", "settings-controls-about.js", "settings-late.js",),
    "library.js": ("library-contents-more.js", "library-contents.js", "library-link-groups.js", "library-selectbars.js", "library-doc-types.js", "library-log.js", "library-render.js", "library-cards.js", "library-create-skills.js", "library-skills-docs.js", "filed.js", "media-acts.js", "library-docs-images.js", "library-ocr-reads.js", "library-ocr-live.js", "library-ocr-regions.js", "library-ocr-text.js", "library-ocr-link.js", "library-ocr-correct.js", "library-ocr-actions.js", "library-ocr-pages.js", "library-ocr-workspace.js", "library-ocr-readers.js", "library-ocr-tools.js", "library-ocr-edit.js", "library-ocr-wire.js", "library-readings.js", "library-media-select.js", "documents-actions.js",),
    "editor.js": ("editor-inline-ai.js", "editor-selection-bar.js", "editor-boot.js", "pick-things.js"),
    "timeline.js": ("timeline-boot.js", "timeline-rows.js", "timeline-scrubber.js", "timeline-late.js",),
    "selection.js": ("pick-row.js", "library-pick.js", "selection-popup.js"),
    "dashboard.js": ("dash-day.js", "dash-night.js", "dash-orphans.js", "app-features.js", "features-sheet.js", "dash-art.js", "dashboard-activity.js", "dashboard-focus.js", "dashboard-cards.js", "dashboard-widgets.js"),
    "navigation.js": ("load-failed.js", "navigation-scroll.js", "navigation-tabs.js", "page-outline.js", "page-ahead.js", "page-park.js", "navigation-late.js",),
    "settings-panes.js": ("app-features.js", "settings-panes-late.js",),
    "chat-attach.js": ("chat-picker.js", "chat-stage.js", "chat-turn.js", "answer-kit.js", "chat-docs.js", "chat-attach-late.js",),
    "chat-agent.js": ("chat-turn.js", "answer-kit.js", "chat-agent-late.js",),
    "chat.js": ("chat-model-panel.js", "chat-progress.js", "model-spec.js", "chat-turn.js", "answer-kit.js", "web-panel.js", "chat-late.js",),
    "capture-ask.js": ("ask-compose.js", "answer-kit.js", "citation-peek.js", "capture-ask-late.js", "capture-save.js", "capture-ask-more.js",),
    "agent-activity.js": ("answer-kit.js",),
    "status.js": ("status-panels.js", "answer-kit.js", "status-tasks.js", "status-settings.js", "status-quick.js", "ask-starters.js", "status-embedding.js", "status-ai-pill.js", "status-banners.js", "status-bar.js", "status-bar-late.js", "status-late.js",),
    "wiring.js": ("answer-kit.js",),
    "palette.js": ("palette-boot.js",),
    "skills.js": ("skills-boot.js", "batch-more.js", "skill-editor.js", "row-edit.js", "settings-templates.js", "settings-drafts.js", "chat-nudge.js", "answer-kit.js", "settings-controls.js", "settings-controls-data.js", "settings-controls-lan.js", "settings-controls-maintenance.js", "settings-controls-panes.js", "settings-pane-tools.js", "settings-sections.js", "settings-looks.js", "settings-appearance.js", "settings-controls-appearance.js", "settings-controls-learned.js", "settings-controls-adapt.js", "settings-controls-about.js"),
    #: settings-controls.js hands its sections to wrapped `settings-controls-<topic>.js` pieces sharing `SettingsControlsKit` (L-world-class-914).
    "settings-controls.js": ("settings-controls-data.js", "settings-controls-lan.js", "settings-controls-maintenance.js", "settings-controls-panes.js", "settings-pane-tools.js", "settings-sections.js", "settings-looks.js", "settings-appearance.js", "settings-controls-appearance.js", "settings-controls-learned.js", "settings-controls-adapt.js", "settings-controls-about.js",),
    #: settings-wiring.js hands the shortcut actions and the composer's file upload to two lazy pieces (L-world-class-914).
    "settings-wiring.js": ("shortcut-run.js", "capture-upload.js", "settings-wiring-late.js",),
    "shell-reminders.js": ("scroll-row.js", "shell-reminders-late.js"),
    "phone-shell.js": ("app-reset.js", "phone-gestures.js", "phone-settings-jump.js", "phone-dock-folding.js", "phone-shell-late.js",),
    #: The board's two big files hand sections to `whiteboard-<topic>.js` pieces (L286); a test that means "the board's
    #: code" reads these names through `frontend_text`, so a section can move without an edit in 240 tests.
    "whiteboard.js": ("whiteboard-render-more.js", "whiteboard-boards.js", "whiteboard-handles.js", "whiteboard-items.js", "whiteboard-items-drag.js", "whiteboard-drag.js", "whiteboard-guides.js", "whiteboard-paint.js", "whiteboard-caps.js", "whiteboard-groups.js", "whiteboard-style.js", "whiteboard-tree.js", "whiteboard-gesture.js", "whiteboard-clipboard.js", "whiteboard-pointer.js", "whiteboard-pointer-more.js", "whiteboard-pan.js", "whiteboard-pan-more.js", "whiteboard-menus.js", "whiteboard-menus-keys.js", "whiteboard-toolsheet.js", "whiteboard-strokes.js", "whiteboard-instances.js", "whiteboard-export.js", "whiteboard-present.js", "whiteboard-present-notes.js", "whiteboard-frames.js", "whiteboard-comments.js", "whiteboard-marks.js", "whiteboard-locks.js", "whiteboard-search.js", "whiteboard-connectors.js", "whiteboard-arrange.js", "whiteboard-navigator.js", "whiteboard-sketch-text.js", "whiteboard-textedit.js", "whiteboard-ctxmenu.js", "whiteboard-place.js", "whiteboard-stacking.js", "whiteboard-bar.js", "whiteboard-undo.js", "whiteboard-view.js", "whiteboard-shapes.js", "whiteboard-render.js"),
    #: documents.js hands sections to wrapped `documents-<topic>.js` pieces loaded before it (L335).
    "documents.js": ("documents-prose-check.js", "documents-complete.js", "documents-suggest-panel.js", "documents-commands.js", "documents-templates.js", "documents-cm-load.js", "documents-find-panel.js", "documents-tablemenu.js", "documents-preview.js", "documents-edit-keys.js", "documents-richpaste.js", "documents-block-ids.js", "documents-links-panels.js", "documents-save.js", "documents-scroll-status.js", "documents-toolbar.js", "documents-live-table.js", "documents-ai-edit.js", "documents-check-ai.js", "documents-file-kind.js", "documents-undo.js", "documents-surface.js", "documents-kept.js", "documents-md-actions.js", "documents-export-ops.js", "documents-wiring.js", "documents-focus.js", "documents-instruments.js", "documents-findings.js",),
    "documents-code.js": ("documents-code-check.js", "documents-code-css.js", "documents-code-emmet.js", "documents-code-tools.js", "documents-code-debug.js", "documents-code-run.js"),
    "documents-prose.js": ("documents-prose-grammar.js", "documents-prose-suggest.js", "documents-prose-fill.js"),
    "graph.js": ("graph-layout.js", "graph-trace.js", "graph-render.js", "graph-search.js", "graph-popup.js", "graph-popup-more.js", "graph-popup-mentions.js", "graph-minimap.js", "graph-matrix.js", "graph-timeline.js", "graph-subway.js", "graph-tree-wrap.js", "graph-3d-shape.js", "graph-3d-paint.js", "graph-3d.js", "graph-3d-tour.js", "graph-scene-menu.js"),
    "graph-canvas.js": GRAPH_CANVAS_FILES[1:],
    "avatars.js": ("avatars-mood.js", "avatars-mark.js", "avatars-parts.js", "avatars-costumes.js", "avatars-wear.js", "avatars-kinds.js", "avatars-draw.js", "avatars-draw-body.js", "avatars-draw-face.js", "avatars-draw-held.js", "avatars-lines.js", "avatars-acts.js", "avatars-state.js", "avatars-world.js", "avatars-shape.js", "avatars-spots.js", "avatars-ride.js", "avatars-follow.js", "avatars-travel.js", "avatars-go.js", "avatars-place.js", "avatars-views.js", "avatars-act.js", "avatars-mind.js", "avatars-work.js", "avatars-notice.js", "avatars-build.js", "avatars-sync.js"),
    "atlas.js": ("atlas-geo.js", "atlas-looks.js", "atlas-parts.js", "atlas-body.js", "atlas-classic.js",),
    "tour.js": ("tour-sections.js",),
    "contacts.js": ("contact-lines.js", "contact-brief.js", "contact-page.js"),
    "whiteboard-library.js": ("whiteboard-library-layers.js",),
    "whiteboard-interchange.js": ("whiteboard-interchange-drawio.js",),
    "bg-art.js": ("bg-art-microbes.js", "bg-art-webs.js", "bg-art-nature.js", "bg-art-ground.js"),
    "dash-art.js": ("dash-art-still.js", "dash-art-sky.js", "dash-art-touch.js", "dash-art-move.js", "dash-art-read.js", "dash-art-view.js"),
    "meetings.js": ("meetings-wrap.js", "meetings-page-model.js", "meetings-page.js", "meetings-recordings.js", "meetings-recordings-more.js", "meetings-recordings-page.js"),
    "whiteboard-format.js": ("whiteboard-format-table.js", "whiteboard-format-colour.js", "whiteboard-format-colour-menu.js", "whiteboard-format-panels.js"),
    "whiteboard-pan.js": ("whiteboard-pan-more.js",),
    "whiteboard-pointer.js": ("whiteboard-pointer-more.js",),
    "whiteboard-items.js": ("whiteboard-items-drag.js",),
    "whiteboard-menus.js": ("whiteboard-menus-keys.js",),
    "whiteboard-map.js": ("whiteboard-map-theme.js", "whiteboard-map-dialogs.js", "whiteboard-map-node.js", "whiteboard-map-drag.js", "whiteboard-map-link.js", "whiteboard-map-edit.js", "whiteboard-map-tidy.js", "whiteboard-map-radial.js", "whiteboard-map-strip.js", "whiteboard-map-waypoints.js", "whiteboard-map-marks.js", "whiteboard-map-edges.js", "whiteboard-map-notes.js", "whiteboard-map-look.js", "whiteboard-map-record.js"),
}

#: Pieces a big file's text ran before its own (library.js: the part above its largest function), so text order is load order.
#: whiteboard-interchange-drawio.js is the one exception: it loads after its file but sat in the middle of it, ahead of the
#: marker its tests slice at, so its text is read first.
LOADS_BEFORE = {"whiteboard-interchange.js": ("whiteboard-interchange-drawio.js",), "tour.js": ("tour-sections.js",), "library.js": ("library-doc-types.js", "library-log.js", "library-render.js", "library-cards.js", "library-create-skills.js", "library-skills-docs.js", "filed.js", "media-acts.js", "library-docs-images.js", "library-ocr-reads.js", "library-ocr-live.js", "library-ocr-regions.js", "library-ocr-text.js", "library-ocr-link.js", "library-ocr-correct.js", "library-ocr-actions.js", "library-ocr-pages.js", "library-ocr-workspace.js", "library-ocr-readers.js", "library-ocr-tools.js", "library-ocr-edit.js", "library-ocr-wire.js", "library-readings.js",), "phone-shell.js": ("phone-dock-folding.js",)}


_KIT_HEAD = re.compile(r"^ *window\.\w+Kit = window\.\w+Kit \|\| \{ state: \{\} \};\n| *const kit = window\.\w+Kit;\n| *const \{[^}\n]*\} = kit;\n| *Object\.assign\(kit, \{[^}\n]*\}\);\n", re.M)


@lru_cache(maxsize=None)  # the same hundred pieces, 14,000 times over at collection
def _flat(text: str) -> str:
    """One piece of a carved file read as part of one scope: a kit's header, its destructuring and its
    registration are how the pieces share names as separate scripts, so they go, and `kit.name` is `name`
    again (`kit.state` stays, one object); the pieces then read like the file before it was carved."""
    flat = _KIT_HEAD.sub("", text)
    if flat == text:
        return text
    return re.sub(r"\bkit\.(?!state\b)([A-Za-z_$][\w$]*)", r"\1", flat)


@lru_cache(maxsize=None)
def with_pieces(name: str) -> str:
    """A boot script's text plus the lazy files its code moved into (the kits that share names between
    them flattened back into one scope, see `_flat`)."""
    pieces = MOVED_OUT.get(name, ())
    before = [p for p in pieces if p in LOADS_BEFORE.get(name, ())]
    after = [p for p in pieces if p not in before]
    # A piece that was itself carved (answer-kit.js into its kit siblings) reads whole,
    # each file once even when the parent lists its siblings too.
    listed = set(pieces) | {name}

    def piece_text(piece: str) -> str:
        if piece not in MOVED_OUT:
            return _flat(unwrapped(js_text(JS_DIR / piece)))
        inner = [q for q in MOVED_OUT[piece] if q not in listed]
        return "\n".join([_flat(unwrapped(js_text(JS_DIR / piece)))] + [_flat(unwrapped(js_text(JS_DIR / q))) for q in inner])

    parts = [piece_text(piece) for piece in before]
    parts.append(_flat(unwrapped(js_text(JS_DIR / name))))
    parts += [piece_text(piece) for piece in after]
    text = "\n".join(parts)
    return "const kit = { state: {} };\n" + text if "kit.state" in text else text


def joined_file(name: str) -> str:
    """A boot script and its lazy pieces as one temp file's path, for the node
    harnesses that read the source from a path."""
    import os
    import tempfile

    handle, path = tempfile.mkstemp(suffix=".js")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        out.write(with_pieces(name))
    return path


def frontend_text(name: str) -> str:
    """A frontend script's text by name, where "app.js" means the app's code
    (every piece of it), for the tests that read files by name in a loop."""
    if name == FIRST:
        return app_js_text()
    if name in MOVED_OUT:
        return with_pieces(name)
    path = JS_DIR / name
    if not path.exists() and name not in FOLDED:  # sw.js, the one script that stays at the root
        path = FRONTEND_DIR / name
    return unwrapped(js_text(path))


def md_lists_js() -> str:
    """`mdList`, for a script lifted on its own that reads a task line (L-general-3731)."""
    return js_text(JS_DIR / "markdown.js").split("// MD-LISTS-BEGIN")[1].split("// MD-LISTS-END")[0]


def script_file_text(name: str) -> str:
    """A script as written, wrapper and all: the scope tests ask whether the file is one closure,
    which `frontend_text` hides by unwrapping."""
    return js_text(JS_DIR / name)


def app_js_family(path: Path) -> bool:
    """Whether a frontend file is one of the pieces of the old app.js, for
    the lints that count or allow things per file."""
    pieces = [*app_js_files(), *(JS_DIR / name for name in LAZY_PIECES)]
    return path.resolve() in {p.resolve() for p in pieces}


#: lazy-entries.js holds the bundle table (`const LAZY_MODULES`, out of app.js for
#: its cap, L-general-7881) and its own additions to it and to app.js's stand-ins:
#: `Object.assign(LAZY_MODULES, {...})` and `installStandIns({...})`. A test that
#: reads the stand-ins means both files.
LAZY_ENTRIES = JS_DIR / "lazy-entries.js"


def _block(text: str, opener: str, closer: str) -> str:
    start = text.index(opener)
    return text[start : text.index(closer, start)]


def lazy_modules_source() -> str:
    """Every `LAZY_MODULES` row: lazy-entries.js's table and additions, then the one documents-mermaid.js adds."""
    extra = LAZY_ENTRIES.read_text(encoding="utf-8")
    builder = (JS_DIR / "documents-mermaid.js").read_text(encoding="utf-8")
    return (
        _block(extra, "const LAZY_MODULES = {", "\n};\n")
        + "\n"
        #: Every added block, not the first alone: a sheet named in the second was "loaded by nothing".
        + "\n".join(re.findall(r"^Object\.assign\(LAZY_MODULES, \{.*?\n\}\);\n", extra, re.M | re.S))
        + "\n"
        + _block(builder, "Object.assign(LAZY_MODULES, {", "});\n")
        #: And lazy-entries.js's one-line rows (`LAZY_MODULES.name = [...];`) outside that block.
        + "\n"
        + "\n".join(re.findall(r"^LAZY_MODULES\.\w+ = \[.*\];$", extra, re.M))
    )


def stand_ins_source() -> str:
    """Every stand-in row: app.js's `LAZY_ENTRY_POINTS`, then lazy-entries.js's."""
    app = APP_JS.read_text(encoding="utf-8")
    extra = LAZY_ENTRIES.read_text(encoding="utf-8")
    #: The board sidebar's doors are installed by the board bundle, out of the boot scripts.
    side = (JS_DIR / "whiteboard-library-state.js").read_text(encoding="utf-8")
    #: lazy-entries.js calls `installStandIns` more than once (the selection popup's two, then the big table, then one-liners).
    return _block(app, "const LAZY_ENTRY_POINTS = {", "\n};\n") + "\n" + "\n".join(re.findall(r"^ *installStandIns\(\{.*?\}\);$", extra + side, re.M | re.S))


#: documents.js and the pieces split out of it that hold part of the editor's
#: own text (`docLivePlugin`, `docCmTheme`; audit 1031 DC13): a test that means
#: "the documents editor's code" reads them joined, so a piece moving between
#: these files does not move its tests.
DOCUMENTS_PIECES = ("documents.js", "documents-threads.js", "documents-prose-check.js", "documents-complete.js", "documents-suggest-panel.js", "documents-commands.js", "documents-block-move.js", "documents-templates.js", "documents-cm-load.js", "documents-find-panel.js", "documents-tablemenu.js", "documents-preview.js", "documents-cite.js",
  "documents-refs.js", "documents-refs-view.js", "documents-refs-menu.js", "documents-sources.js", "documents-edit-keys.js", "documents-richpaste.js", "documents-block-ids.js", "documents-links-panels.js", "documents-save.js", "documents-scroll-status.js", "documents-toolbar.js", "documents-live-table.js", "documents-ai-edit.js", "documents-check-ai.js", "documents-file-kind.js", "documents-undo.js", "documents-surface.js", "documents-kept.js", "documents-md-actions.js", "documents-export-ops.js",
  "documents-wiring.js", "documents-format-bar.js", "documents-focus.js", "documents-instruments.js", "documents-findings.js", "documents-cm.js", "documents-cm-widgets.js", "documents-cm-theme.js", "documents-cm-theme-rules.js", "documents-replace.js", "documents-export.js", "documents-ai.js", "documents-history.js", "documents-props.js", "documents-mermaid.js", "documents-math.js", "documents-comments.js", "documents-embeds.js",
  "documents-tables.js", "documents-columns.js", "documents-notes.js", "documents-print.js", "documents-spell.js", "documents-languagetool.js", "documents-outline.js", "documents-callouts.js", "documents-view.js", "documents-dictionary.js", "documents-backlinks.js", "documents-suggest.js", "documents-blockref.js", "documents-code-format.js", "documents-json-schema.js", "documents-code-lint.js", "documents-code-data.js", "documents-code-names.js")


def filed_words_js() -> str:
    """filed.js's words for what a row is filed under, and its find by them: what the Library's lists call for each row."""
    text = (JS_DIR / "filed.js").read_text(encoding="utf-8")
    return text[text.index("  const tagWords = ") : text.index("  /** The menu rows of one thing")] + "  const filedLine = { words: filedWords, filter: { has: filedHas } };\n"


def documents_text() -> str:
    return "\n".join(unwrapped(js_text(JS_DIR / name)) for name in DOCUMENTS_PIECES)


def carved_body(source: str, *names: str) -> str:
    """The text of each named function (any indent) and its `<name>PartN` pieces, in file order.

    A closure the size ratchet split (L-whiteboard-78) keeps its statements in sibling PartN
    functions; a source-shape test that asked for the one body reads them all."""

    out = []
    for m in re.finditer(r"^[ \t]*function (?:%s)(?:Part\d+)?\(" % "|".join(map(re.escape, names)), source, re.MULTILINE):
        #: The closing brace is the first one at the function's own indent, not a count of braces: a
        #: brace inside a string, regex or comment (renderWhiteboardPart4) would run a count on.
        indent = re.compile(r"[ \t]*").match(source, m.start()).group(0)
        close = source.index("\n" + indent + "}", m.end())
        i = close + len(indent) + 1
        out.append(source[m.start() : i + 1])
    assert out, names
    return "\n".join(out)


def raw_with_pieces(name: str) -> str:
    """`with_pieces` without the unwrapping, for a test that reads indentation (a statement at the closure's top level)."""
    return "\n".join(js_text(JS_DIR / piece) for piece in (name, *MOVED_OUT.get(name, ())))


def picture_name_js() -> str:
    """The page's own `isPictureName` (att-chip.js), for a script run alone in node: the real rule, never a copy."""
    return re.search(r"^ *const isPictureName = .*\n", script_file_text("att-chip.js"), re.M)[0]


def shared_js() -> str:
    """`hexRgb` (prefs.js) and `escapeForFind` (wiring.js), which every page has: put first in a script a test runs in
    node, so another file's function finds them there too (L-general-3732)."""
    colour, find = (JS_DIR / "prefs.js").read_text(encoding="utf-8"), (JS_DIR / "wiring.js").read_text(encoding="utf-8")
    at = find.index("function escapeForFind(")
    return (
        colour[colour.index("function hexRgb(") : colour.index("//: key -> {")]
        + find[at : find.index("\n}\n", at) + 3]
        + "Object.assign(globalThis, { hexRgb, escapeForFind });\n"
    )
