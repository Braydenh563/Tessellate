"""The Guide's reference, the controls block's final entries.

Moved out of `help_topics_core_tail.py` whole (a pure move, text and order
unchanged); `TAIL_TOPICS` extends itself with `TAIL_LATE_TOPICS` at the end, so the
Guide's order is the one it always had. Data only: no behaviour.
"""

from __future__ import annotations

TAIL_LATE_TOPICS: list[dict] = []
TAIL_LATE_TOPICS.extend(
    [
        {
            "id": "documents-pictures",
            "keywords": ("picture", "resize picture", "picture size", "image size", "remove picture", "align picture"),
            "body": (
                "Document pictures. In Live, in a note's edit box and in the graph popup, drag the corner of a picture "
                "to resize it (or Tab to the corner and use the arrow keys). Its Size and alignment button makes it "
                "small, medium, full width or its original size, puts it left, centre or right, or, in a document, "
                "removes it (Undo brings it back). A note card and the timeline's note view have the same button and "
                "corner, and Draw on this picture opens it in Quick sketch; a picture set in one place looks the same in all, and the size is kept in the Markdown. Dragging "
                "snaps to a quarter, half, three quarters or the whole column (hold Alt for any size). Click a picture to "
                "select it: Enter or Down opens a line below it, Up a line above, Delete removes it. Wrap, picture left "
                "or right lets the text flow beside it. The command palette has Format painter: Copy format reads the bold, "
                "italic, strike, highlight, code marks and heading level of the selected text or word, and Paste format "
                "gives them to the text you select next."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "documents-align",
            "keywords": (
                "align",
                "alignment",
                "align left",
                "align centre",
                "align center",
                "align right",
                "justify",
                "justified text",
                "centre text",
                "center text",
                "text alignment",
                "video",
                "insert a video",
                "video player",
            ),
            "body": (
                "Align, in a document's formatting bar, and Align left, Align centre, Align right and Justify in the palette "
                "({keys:palette}), set the paragraphs your selection touches. Each is saved as a wrapper other Markdown readers honour, "
                "<p align=\"center\">text</p>; Align left takes the wrapper off, and choosing another side changes it rather "
                "than adding a second. Headings, lists, tables, quotes and code are left alone, with a note saying so. Read and Live "
                "draw the alignment, and print and export keep it. Insert, Video picks an mp4 or webm file and puts a plain "
                "link to it on a line of its own; the video plays in Read view with the browser's own controls, and print and "
                "export show its name instead."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "dashboard-controls",
            "keywords": (
                "focused view",
                "full view",
                "due today",
                "today at a glance",
                "tools & features",
                "tools and features",
                "dashboard menu",
                "edit layout",
                "move a widget",
                "remove a widget",
                "clock look",
                "continue where i left off",
            ),
            "body": (
                "The ... beside the greeting has three rows: Write it again, Voice (Settings' own dashboard persona; the "
                "row names the one in use and opens the list) "
                "and Clock and text look: digits, tiles or a dial, typeface, size, weight, colour, position, date, seconds, "
                "12 or 24 hour, and Reset. "
                "Under the greeting is the search box ({keys:findAnything}), then Customise and a ... menu. The ... menu is for doing: "
                "Continue (the note you opened or edited last), Drafts (when notes are saved as drafts, one press opens them), your two most "
                "recent skills and All skills, Tools & features (a searchable "
                "list of everything the app can do) and Commands (the command "
                "palette). Customise arranges the page: View (Full, Compact or Focused), Widgets (a list of every widget to add or "
                "remove) and Edit layout, where the Quick access tiles and the widgets are dragged, or moved and removed from "
                "their own menus, until Done or Escape. Right-click a widget, or hold it on a touch screen, to move or remove "
                "only that one; Undo puts it back. The Focused view folds Quick access away and "
                "its greeting card holds New note and four tiles for today: what "
                "is due today, today's meetings, the notes to file and the note "
                "you were last in; press one to go there. The "
                "... at the right of the Quick access title arranges its tiles. All of it is "
                "remembered per user. Press t then d to come back here from anywhere."
            ),
            "badge": {"label": "Dashboard", "tab": "dashboard"},
        },
        {
            "id": "quick-access",
            "keywords": (
                "quick access",
                "customise quick access",
                "edit quick access",
                "highlight a tile",
                "tile colour",
                "quick start",
            ),
            "body": (
                "Quick access is the row of tiles on the Dashboard. The ... at the right of its title has Edit quick access, "
                "which opens Edit layout on the first tile; drag a tile, or use its menu's Move left, Move right, Highlight and "
                "Remove. Add or arrange opens a list of every command with the ones on your dashboard checked and first: "
                "check or uncheck as many as you like (up to eight), drag a row or press Alt with Up or Down to reorder, "
                "search to narrow it, then Done saves them all at once. "
                "The first tile is highlighted in the accent; Highlight gives any tile the accent, one of twelve colours or "
                "No highlight. Reset highlights clears the colours (the first tile is highlighted again); Reset quick access "
                "goes back to New note, Ask your notes, Sketch, Remind me and New meeting. The tiles are remembered per user."
            ),
            "badge": {"label": "Dashboard", "tab": "dashboard"},
        },
        {
            "id": "hidden-features",
            "keywords": (
                "hidden feature",
                "hidden",
                "secret",
                "tips",
                "tricks",
                "tips and tricks",
                "power user",
                "easter egg",
                "things i might not know",
                "didn't know",
                "chord",
                "t then",
                "m then",
                "t chord",
                "m chord",
                "every feature",
                "all the features",
            ),
            #: The "m" chord's two tables (`TAB_JUMP_KEYS` and `CHORD_ACTIONS`,
            #: app.js) are written out letter by label, and checked against the
            #: tables, so a letter added there has to be added here.
            "body": (
                "{keys:palette} is the command palette (jump anywhere, run an action), {keys:findAnything} is Find anything (notes, "
                "files and actions), and ? lists every shortcut, which Settings, "
                "Keyboard shortcuts rebinds. Press t (or m) then a letter to jump: d (Dashboard), n "
                "(Notes), c (Chat), g (Graph), l (Library), i (Timeline), r "
                "(Reminders), o (OCR workspace); or to act: s (Settings), q (Quick sketch), v (Record "
                "a meeting), a (Guide), p (Popup agent), y (Tray), w (New note), f (Find anything), k (Calculator). A second t, m or Esc closes the panel. On Chat, any typed key starts a message, t and m too (use {keys:palette}). "
                "{keys:askAgent} opens the agent over any tab, {keys:askAtlas} asks Atlas "
                "about the app, {keys:inlineAi} writes at the cursor, {keys:selectionActions} acts on "
                "selected text (so does a right-click on the selection), {keys:quickSketch} opens the quick sketch pad, and "
                "{keys:forceReload} reloads the app clearing cached files. Every menu works "
                "from the keyboard: Down on a menu button opens it, the arrows move, "
                "Home and End jump, typing a few letters jumps to the row that starts "
                "with them, Enter picks, and Esc or Tab closes. Select in Notes, the Timeline and the Library acts "
                "on many items at once, the notes filter takes tag:, cat: and is: "
                "operators, the dashboard's ... menu has Tools & features, which lists everything the "
                "app can do, and each section's ? explains itself."
            ),
            "badge": {"label": "Keyboard shortcuts", "section": "shortcuts"},
        },
        {
            "id": "kept-numbers",
            "keywords": (
                "numbers i keep",
                "numbers you keep",
                "blood pressure",
                "track a number",
                "weight",
                "readings",
                "5k time",
                "measurements",
                "over time",
                "hours slept",
                "meter reading",
            ),
            "body": (
                "Numbers you keep are the ones you write down again and again: a blood pressure, a 5k time, a weight, hours "
                "slept, the pressure on a boiler. Write a number the same way in three notes (Dad BP 131/80, Ran 5k 31:20) and "
                "the app reads them as one number over time, with no AI and nothing to set up. A name alone on a line (Weight) "
                "also names the lines under it that are only a day and a figure (Mon 82.4). Open Numbers you keep from the "
                "command palette, a number under a note's Connections, or one the dashboard's Digest names when it reaches a new "
                "lowest or highest. Its page has a line of it, every reading with its day (click one to open its note at that "
                "sentence), and a box for today's, which saves an ordinary note in the words you use. Its ⋯ has Copy as a list, "
                "to paste or print for someone, and Put away for a number you do not follow; the list keeps those under Put away, "
                "each with Bring back. Chat and Ask answer from the readings too: how has dad's blood pressure been, what was my "
                "fastest 5k, show my weight. It says what you wrote and never whether it is good or bad. Private notes, drafts and "
                "binned notes are never read for it. Money you spend has its own totals: ask what you spent."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "board-files",
            "keywords": (
                "open a file from a board",
                "open a picture on a board",
                "link a shape to a file",
                "link to a document from a map",
                "files on a note card",
                "put a library file on a board",
            ),
            "body": (
                "Files on boards and maps. A note card on a board shows its note's files; press one to open it in the "
                "viewer over the board. Double-click a picture to see it whole, or right-click anything that stands for "
                "a note, picture, file or link and choose Open. To place something already in your library, use Insert, "
                "A document or file: a PDF arrives as its first page, anything else as a card with its name. Link in an "
                "item's menu ties a shape, or a map topic, to a note, document, file, picture, web page or app link; "
                "its mark opens it, and Remove the link takes it off."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
    ]
)
