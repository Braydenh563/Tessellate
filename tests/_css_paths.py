"""Where the CSS lives, now that it isn't one file.

`frontend/style.css` was split into multiple linked files (ROADMAP.md
Priority 0 item 2: "CSS splitting into multiple linked `<link>` files is
mechanically low-risk"). Every test that used to hardcode
`frontend/style.css` needs the same list, in the same order index.html
loads them in: that order is load-bearing (the split was cut only at
section-comment boundaries, so concatenating these files in this order
reproduces the old single file byte-for-byte, which is what guarantees no
selector's cascade/specificity position moved). One shared list here means
a ninth file, or a reorder, is a one-line change instead of an N-line hunt
through every test that used to open `style.css` directly.

Not named `test_*.py` on purpose: pytest would otherwise try to collect it
and find no tests in it.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

FRONTEND_DIR = Path(__file__).resolve().parents[1] / "frontend"
CSS_DIR = FRONTEND_DIR / "css"

#: Matches index.html's <link rel="stylesheet"> order exactly.
CSS_FILES = [
    CSS_DIR / "00-tokens-shell.css",
    CSS_DIR / "01-forms-settings.css",
    CSS_DIR / "02-chat-graph.css",
    #: Linked right after 02 with media="not all"; on only while a motion switch is.
    CSS_DIR / "motion-still.css",
    CSS_DIR / "03-dashboard-widgets.css",
    CSS_DIR / "04-chat-dock-appearance.css",
    CSS_DIR / "05-sidebars-themes.css",
    CSS_DIR / "06-timeline-dialogs.css",
    CSS_DIR / "07-whiteboard-misc.css",
    #: The documents editor's own layout (DOCUMENTS_PLAN Phase 2). Appended
    #: rather than inserted: it is linked last in index.html, and this list is
    #: load order, which is what makes the concatenation above meaningful.
    CSS_DIR / "09-editor.css",
    CSS_DIR / "10-responsive.css",
    #: Not linked by index.html: loaded with the Library bundle (app.js
    #: `LAZY_MODULES.library`), and so after every file above.
    #: The task box, listed before it in the same bundle.
    CSS_DIR / "read-tasks-lazy.css",
    CSS_DIR / "library-lazy.css",
    #: A web link's card (`LAZY_MODULES.linkCards`).
    CSS_DIR / "link-cards-lazy.css",
    CSS_DIR / "bench-lazy.css",
    CSS_DIR / "beside-lazy.css",
    #: A note's picture and its controls, on a card before the Library is open (`LAZY_MODULES.notePicture`).
    CSS_DIR / "image-edit-lazy.css",
    #: The OCR workspace (`LAZY_MODULES.libraryOcr`), after the Library's.
    CSS_DIR / "ocr-lazy.css",
    #: The Activity panel's run list and the Connections sheet, moved out of 07 (L-world-class-350); each loads with its bundle.
    CSS_DIR / "agent-runs-lazy.css",
    CSS_DIR / "slash-args-lazy.css",
    CSS_DIR / "connections-lazy.css",
    #: Loaded with the boards bundle, after the Library's (`LAZY_MODULES.boards`).
    CSS_DIR / "board-lazy.css",
    CSS_DIR / "colour-picker-lazy.css",
    #: The six flat palettes, adopted when worn (`LAZY_MODULES.paletteSheet`), and so last in the cascade.
    CSS_DIR / "palettes-lazy.css",
    #: The phone on its side: loaded by status-bar.js the first time a window is one.
    CSS_DIR / "phone-side-lazy.css",
    #: Loaded with the back/forward list's rows (`LAZY_MODULES.navHistory`).
    CSS_DIR / "nav-history-lazy.css",
    #: Not linked by index.html either: loaded with the icon picker (app.js
    #: `LAZY_MODULES.iconPicker`, MINDMAP_PLAN decision 43), on first open.
    CSS_DIR / "icon-picker.css",
    #: The typeable number (value-field.js), loaded with the viewer, the diagram view and the Library bundle.
    CSS_DIR / "value-field.css",
    #: The hidden status bar (status-bar.js loads it the first time the bar hides).
    CSS_DIR / "status-hide.css",
    #: Loaded with "Forgot your password?" and the recovery key
    #: (`LAZY_MODULES.accountRecovery`, INBOX 663).
    CSS_DIR / "recovery-lazy.css",
    #: Tidy's sheet (`LAZY_MODULES.tidy`, INBOX 691).
    CSS_DIR / "tidy-lazy.css",
    #: Two notes side by side (`LAZY_MODULES.compareNotes`).
    CSS_DIR / "compare-lazy.css",
    #: The documents graph view (`LAZY_MODULES.docGraph`).
    CSS_DIR / "doc-graph-lazy.css",
    #: The Graph tab's late styles (`LAZY_MODULES.graph`, 2026-10-10).
    CSS_DIR / "graph-lazy.css",
    #: The web reader's typography (`LAZY_MODULES` web reader, composer-1025).
    CSS_DIR / "web-lazy.css",
    #: An answer composed from the notes (loaded by ask-compose.js, CHAT_PLAN
    #: decision 33): the quote style of a sentence said from a note.
    CSS_DIR / "ask-compose-lazy.css",
    #: An answer's foot row (answer-kit.js `answerFootGather`, CHAT_PLAN B2),
    #: loaded by answer-kit.js itself, after ask-compose-lazy.css's bundle.
    CSS_DIR / "answer-foot-lazy.css",
    #: An answer's sources beside it (answer-sources.js loads it).
    CSS_DIR / "answer-sources-lazy.css",
    #: The chat context pill's popover (usage-ledger.js loads it).
    CSS_DIR / "usage-lazy.css",
    #: The overdue triage sheet (reminder-triage.js loads it).
    CSS_DIR / "triage-lazy.css",
    #: The Guide's streamed bubble (help-chat.js loads it).
    CSS_DIR / "help-chat-lazy.css",
    #: The chips under a quick-add field (quickadd.js, CHAT_PLAN decision 50).
    CSS_DIR / "quickadd-lazy.css",
    CSS_DIR / "date-field-lazy.css",
    #: The search box's kind chip, Show more and saved-search rows (search.js).
    CSS_DIR / "search-lazy.css",
    #: The faces, the companion and Atlas (`LAZY_MODULES.characters`, UI plan
    #: 13b): linked before atlas-lazy.css, which atlas.js asks for once it runs.
    CSS_DIR / "characters-lazy.css",
    #: Atlas's faces at 28 and 20px (atlas.js `atlasSheet`, Brief 34 continues).
    CSS_DIR / "atlas-lazy.css",
    #: The Statistics page and This week (statistics.js, Brief 89).
    CSS_DIR / "utilities-lazy.css",
    #: What the app draws into a reply beside its words (reply-kit.js, INBOX 1300 C06).
    CSS_DIR / "reply-kit-lazy.css",
    #: The Reminders tab: its add form, rows and edit form (LAZY_MODULES.reminders).
    CSS_DIR / "reminders-lazy.css",
    CSS_DIR / "file-preview-lazy.css",
    #: A note's steps, one at a time (follow-along.js).
    CSS_DIR / "follow-lazy.css",
    CSS_DIR / "note-again-lazy.css",
    CSS_DIR / "moved-lines-lazy.css",
    CSS_DIR / "doc-written-lazy.css",
    #: The faces that are only fetched when chosen (L-general-4817).
    CSS_DIR / "fonts-lazy.css",
    #: The cited items' cards under an answer (reply-items.js, the replyKit bundle).
    CSS_DIR / "reply-items-lazy.css",
    #: The keypad recipe (`.key-grid`): the equation editor and the calculator.
    CSS_DIR / "key-grid-lazy.css",
    #: The staged chip's upload bar (chat-attach.js `attachmentChip` loads it).
    CSS_DIR / "chip-bar-lazy.css",
    #: The "Locked picture" tile for a sealed picture on a readable note (locked-picture.js, L-general-790).
    CSS_DIR / "locked-picture-lazy.css",
    #: The sidebar's group headings (chat-order.js, L-world-class-180).
    CSS_DIR / "chat-order-lazy.css",
    #: The sidebar's folders (chat-folders.js, L-chat-300).
    CSS_DIR / "chat-folders-lazy.css",
    #: An agent edit marked in the open document (doc-agent-review.js, L-documents-41).
    CSS_DIR / "doc-agent-review-lazy.css",
    #: The document AI panel's Ask mode (documents-ai-edit.js `docAiLazy`, L-documents-300).
    CSS_DIR / "doc-ai-lazy.css",
    #: The composer's model picker (`LAZY_MODULES.modelMenu`, INBOX 1477).
    CSS_DIR / "model-menu-lazy.css",
    #: The live captions dock (captions.js, Brief 82).
    CSS_DIR / "captions-lazy.css",
    #: The Notes tab's Questions view (questions-view.js loads it).
    CSS_DIR / "questions-lazy.css",
    #: The Notes tab's Goals view (goals-view.js loads it, Brief 98).
    CSS_DIR / "goals-lazy.css",
    #: The Notes tab's Promises view (promises-view.js loads it).
    CSS_DIR / "promises-lazy.css",
    CSS_DIR / "screen-driver-lazy.css",
    #: The Notes tab's Tasks view (tasks-view.js loads it, L-general-992).
    #: The voice-note recorder and Library, Recordings (meetings.js, Brief 80).
    CSS_DIR / "meetings-lazy.css",
    #: What a click shows fades in and out (`LAZY_MODULES.uiReveal`, INBOX 1565).
    CSS_DIR / "ui-reveal-lazy.css",
    #: The ```graph and ```base blocks of a document (`LAZY_MODULES.docGraph`, `LAZY_MODULES.docBase`).
    CSS_DIR / "doc-graph-lazy.css",
    CSS_DIR / "doc-base-lazy.css",
    #: A document's styles and their gallery (documents-styles.js, the library bundle).
    CSS_DIR / "doc-styles-lazy.css",
    #: Editing one item in its own row (row-edit.js, the settingsControls bundle).
    CSS_DIR / "row-edit.css",
    #: The paper every print and its preview wear, and the print dialog (print-pages.js, print-dialog.js).
    CSS_DIR / "print-lazy.css",
    CSS_DIR / "print-dialog-lazy.css",
    #: The csv and tsv grid (`LAZY_MODULES.docCsvGrid`, L328).
    CSS_DIR / "doc-csv-grid-lazy.css",
    #: The highlight tints: a source's quoted span and the Library reader's find (`LAZY_MODULES.highlightTints`, Brief 88).
    CSS_DIR / "reveal-lazy.css",
    CSS_DIR / "features-lazy.css",
    #: The manual (manual.js loads it, WORLD_CLASS_PLAN 25c).
    CSS_DIR / "manual-lazy.css",
    #: The dashboard's first steps (first-run.js loads it, WORLD_CLASS_PLAN 25c).
    CSS_DIR / "first-run-lazy.css",
    #: The Timeline's calendar (timeline-calendar.js loads it, TIMELINE_PLAN 9).
    CSS_DIR / "timeline-calendar-lazy.css",
    #: Where another device opens the notebook (settings-controls.js, INBOX 867).
    CSS_DIR / "lan-lazy.css",
    CSS_DIR / "objmove-lazy.css",
    #: The storage bar in Settings, About (settings-data.js, data-1011).
    CSS_DIR / "settings-data-lazy.css",
    #: Moved out of the boot sheets for the gzip budget (2026-10-12), each
    #: loaded with its bundle in lazy-entries.js or app.js's LAZY_MODULES.
    CSS_DIR / "improve-lazy.css",
    #: The side panel beside a page on a wide window (page-aside.js loads it, L-general-5701).
    CSS_DIR / "page-aside-lazy.css",
    CSS_DIR / "dash-orphans-lazy.css",
    #: The dashboard's constellation and its hero's menu and look (`LAZY_MODULES.dashArt`, `LAZY_MODULES.dashHero`).
    CSS_DIR / "dash-art-lazy.css",
    CSS_DIR / "dash-hero-lazy.css",
    CSS_DIR / "dash-night-lazy.css",
    CSS_DIR / "inbox-lazy.css",
    CSS_DIR / "lightbox-lazy.css",
    #: The `m` guide's panel (chord-guide.js, `LAZY_MODULES.chordGuide`).
    CSS_DIR / "chord-guide-lazy.css",
    CSS_DIR / "quick-access-lazy.css",
    #: Files dragged in from outside the window (settings-wiring.js's dragenter stub).
    CSS_DIR / "file-drop-lazy.css",
    #: The no-model notice's split button (offline-split.js loads it, INBOX 904 B05).
    CSS_DIR / "offline-split-lazy.css",
    #: The Settings listeners' additions: the theme cards' eye (settings-controls.js).
    CSS_DIR / "settings-controls-lazy.css",
    #: The density strip's year and month labels (timeline-ticks.js loads it).
    CSS_DIR / "timeline-ticks-lazy.css",
    #: Quick sketch, the self-contained pad (media.js `openSketch` loads it).
    CSS_DIR / "sketch-pad.css",
    #: A private chat's empty pane (chat-private.js, `LAZY_MODULES.chatPrivate`, INBOX 1481).
    CSS_DIR / "chat-private-lazy.css",
    #: A locked private space's own page (private-spaces.js, `LAZY_MODULES.privateSpaces`, L-general-8440).
    CSS_DIR / "private-spaces-lazy.css",
    #: The Notes sidebar's folds (C43).
    CSS_DIR / "sidebar-folds-lazy.css",
    #: The thrown companion's fates (companion-throw.js loads it, D6).
    CSS_DIR / "companion-throw-lazy.css",
    #: The look studio in Settings (`LAZY_MODULES.companionSettings`).
    CSS_DIR / "companion-studio-lazy.css",
    #: The tree of a chat's forks (chat-forks.js, `LAZY_MODULES.chatForks`, L-chat-1654).
    CSS_DIR / "chat-forks-lazy.css",
    #: The lock screen's screensaver scene (screensaver.js; L-documents-264).
    CSS_DIR / "screensaver-lazy.css",
    #: The companion's far moves and small acts (companion-travel.js loads it, INBOX 1429).
    CSS_DIR / "companion-travel-lazy.css",
    #: The generated companions' doings (companion-menu.js loads it with avatars-doings.js, L-general-8500).
    CSS_DIR / "companion-doings-lazy.css",
    #: Movable and resizable panels (panel-movable.js loads it, INBOX 1427).
    CSS_DIR / "panel-movable-lazy.css",
    #: The guided equation editor (lazy-entries.js `mathEditor`, DOCUMENTS_PLAN 16).
    CSS_DIR / "math-editor-lazy.css",
    #: Mermaid diagrams: the figure, its placeholder and the hidden frame (mermaid-draw.js).
    CSS_DIR / "mermaid-lazy.css",
    #: Colour for a fenced code block (code-colour.js, lazy `codeColour`).
    CSS_DIR / "code-colour-lazy.css",
    #: The block pane of a diagram (diagram-builder.js, `LAZY_MODULES.diagramBuilder`, 1546 P2).
    CSS_DIR / "diagram-lazy.css",
    #: The Writing room: the kind select's room and the diagram preview (lazy `writingDesk`, UX review 1031).
    CSS_DIR / "writing-desk-lazy.css",
    #: Settings, Appearance, Glass controls: icon buttons in glass (lazy-entries.js `glassControls`, INBOX 1409).
    CSS_DIR / "glass-controls-lazy.css",
    #: The selection, caret, scrollbar and code colour in a look's own accent (lazy-entries.js `lookReach`).
    CSS_DIR / "look-reach-lazy.css",
    #: The Appearance quick panel (lazy-entries.js `appearancePanel`, INBOX 1435): the Settings
    #: rules copied under #appearance-panel (scripts/appearance_panel_css.py), then its own.
    CSS_DIR / "appearance-panel-lazy.css",
    CSS_DIR / "appearance-panel-own-lazy.css",
    #: The update bar (INBOX 1440), loaded by update-dialogs.js when a version is found.
    CSS_DIR / "update-bar-lazy.css",
    #: Windows high contrast only (status.js loads it under forced-colors, audit 1028 S38).
    CSS_DIR / "forced-colors-lazy.css",
    #: The dialog every reset asks through (lazy-entries.js `resetAsk`, reset-ask.js).
    CSS_DIR / "reset-ask.css",
    #: The meaning-search notice (lazy-entries.js `LAZY_MODULES.semanticNotice`).
    CSS_DIR / "semantic-notice-lazy.css",
    CSS_DIR / "plain-head-lazy.css",
    #: One anatomy for every popup: glyph head, glyph tabs, bordered cards (INBOX 1478).
    CSS_DIR / "popup-anatomy-lazy.css",
    CSS_DIR / "glass-bars-lazy.css",
    #: The four kinds of glass, in the same bundle.
    CSS_DIR / "glass-material-lazy.css",
    #: Chat's "Still open" and the board's floating pieces, each with its own bundle.
    CSS_DIR / "still-open-lazy.css",
    CSS_DIR / "board-floats-lazy.css",
    #: The Notes capture bar's card (notes-list.js loads it with capture-card.js, INBOX 1479).
    CSS_DIR / "capture-card-lazy.css",
    #: The in-place equation field (lazy-entries.js `mathField` and `mathEditor`, a9a01e5).
    CSS_DIR / "math-field-lazy.css",
    CSS_DIR / "still-open-lazy.css",
    CSS_DIR / "board-floats-lazy.css",
    CSS_DIR / "wheel-shield-lazy.css",
]


@lru_cache(maxsize=1)
def css_text() -> str:
    """All of CSS_FILES, concatenated in load order (one shared copy: a str per caller was 7 MB a worker each).

    Byte-for-byte what `frontend/style.css` used to return from
    `.read_text()`, see the split's own diff, or diff this against a
    `cat`'d concatenation of CSS_FILES, to confirm.
    """
    return "".join(p.read_text(encoding="utf-8") for p in CSS_FILES)


#: Where 08-consistency.css's rules went when UI plan 13b dissolved it: each
#: beside its component's rules, the faces and Atlas to the lazy characters
#: bundle. A test that read 08 for more than one component reads these.
FORMER_08 = (
    "00-tokens-shell.css", "01-forms-settings.css", "02-chat-graph.css", "03-dashboard-widgets.css",
    "04-chat-dock-appearance.css", "05-sidebars-themes.css", "06-timeline-dialogs.css",
    "07-whiteboard-misc.css", "characters-lazy.css",
)
#: Where 10-responsive.css's component rules went (UI plan 13b, decision 19):
#: the boot component files; 10 keeps the shell bands.
FORMER_10 = (
    "00-tokens-shell.css", "01-forms-settings.css", "02-chat-graph.css", "03-dashboard-widgets.css",
    "04-chat-dock-appearance.css", "05-sidebars-themes.css", "06-timeline-dialogs.css",
    "07-whiteboard-misc.css", "09-editor.css", "10-responsive.css",
)


def sheets(*names: str) -> str:
    """The named files of CSS_FILES, joined in load order.

    UI plan 13b dissolved 08-consistency.css into the component files and
    characters-lazy.css, so a test that read 08 now reads the files its
    rules went to.
    """
    order = [p.name for p in CSS_FILES]
    return "\n".join((CSS_DIR / n).read_text(encoding="utf-8") for n in sorted(names, key=order.index))


def css08_text() -> str:
    """Every sheet 08-consistency.css's rules went to (UI plan 13b), the Atlas and companion ones included (L-world-class-364)."""
    return sheets(*FORMER_08)


@lru_cache(maxsize=1)
def css_glob_text() -> str:
    """Every CSS file joined by newlines in name order (not load order), as the modules that scan
    all of it read it: one shared copy."""
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(CSS_DIR.glob("*.css")))
