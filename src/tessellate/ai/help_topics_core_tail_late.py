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
                "Resize, place or remove a picture in a document or a note.\n"
                "## Resize and place\n- In Live, in a note's edit box and the graph popup, drag a picture's corner to resize it.\n"
                "- Or Tab to the corner and use the arrow keys.\n"
                "- Dragging snaps to a quarter, half, three quarters or the whole column (hold Alt for any size).\n"
                "- Its Size and alignment button makes it small, medium, full width or its original size, and puts it left, centre or right.\n"
                "- In a document that button also removes it (Undo brings it back).\n"
                "- A note card and the timeline's note view have the same button and corner. Draw on this picture opens it in Quick sketch.\n- The size is kept in the Markdown, so it looks the same everywhere.\n"
                "- Wrap, picture left or right lets the text flow beside it.\n"
                "## Keys and copy format\n- Click a picture to select it: Enter or Down opens a line below it, Up a line above, Delete removes it.\n"
                "- The command palette has Format painter. Copy format reads the bold, italic, strike, highlight, code and heading level of the selection.\n"
                "- Paste format gives them to the text you select next."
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
                "Align, in a document's formatting bar, sets the paragraphs your selection touches.\n"
                "## Align text\n- The palette ({keys:palette}) has Align left, Align centre, Align right and Justify.\n"
                "- Each is saved as <p align=\"center\">text</p>, a wrapper other Markdown readers honour.\n"
                "- Align left takes the wrapper off, and choosing another side changes it.\n"
                "- Headings, lists, tables, quotes and code are left alone, with a note saying so.\n"
                "- Read and Live draw the alignment, and print and export keep it.\n"
                "## Video\n- Insert, Video picks an mp4 or webm file and puts a plain link to it on its own line.\n"
                "- The video plays in Read view with the browser's own controls. Print and export show its name instead."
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
                "The greeting's menu, the page layout and Quick access.\n"
                "## The menus\n- Under the greeting is the search box ({keys:findAnything}), then Customise and a ... menu.\n"
                "- The ... beside the greeting has Write it again, Voice (Settings' own dashboard persona) and Clock and text look.\n"
                "- Clock and text look sets digits, tiles or a dial, typeface, size, weight, colour and position.\n"
                "- It also sets date, seconds, 12 or 24 hour, What is next today, and Reset.\n"
                "- In Full, what is next today is beside the clock: a reminder, a meeting or a goal's day. Press it to open it.\n"
                "- The ... menu by the search box has Continue (your last note), Drafts and your two most recent skills.\n"
                "- It also has All skills, Tools & features (everything the app can do) and Commands (the command palette).\n"
                "## Arrange the page\n- Customise arranges the page: View (Full, Compact or Focused), Widgets (every widget, to add or remove) and Edit layout.\n"
        "- In Edit layout, drag the tiles and widgets, or use their own menus, until Done or Escape.\n"
        "- Right-click one widget, or hold it on a touch screen, to move or remove just that one. Undo puts it back.\n"
                "- Focused folds Quick access away. Its greeting card holds New note and four tiles for today.\n"
                "- The tiles are what is due today, today's meetings, notes to file and the note you were last in.\n"
                "## Quick access\n- The ... beside Quick access arranges its tiles.\n"
                "- A tile's menu has Move left, Move right, Highlight and Remove.\n"
                "- The first tile is highlighted. Highlight gives any tile the accent, one of twelve colours or No highlight.\n"
                "- Reset highlights clears the colours, and Reset quick access goes back to the defaults.\n"
                "- Quick access starts as New note, Ask your notes, Sketch, Remind me and New meeting.\n"
                "- All of it is remembered per user.\n"
                "- Press t then d to come back here from anywhere."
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
                "Quick access is the row of tiles on the Dashboard, up to eight, remembered per user.\n"
                "## Choose and arrange\n- The ... at the right of its title has Edit quick access, which opens Edit layout on the first tile.\n"
                "- Drag a tile, or use its menu's Move left, Move right, Highlight and Remove.\n"
                "- Add or arrange lists every command, with the ones on your dashboard checked and first.\n"
                "- Check as many as you like, drag a row or press Alt with Up or Down to reorder, or search to narrow it. Done saves them all at once.\n"
                "## Colours\n- The first tile is highlighted in the accent.\n"
                "- Highlight gives any tile the accent, one of twelve colours or No highlight.\n"
                "## Start again\n- Reset highlights clears the colours, and the first tile is highlighted again.\n"
                "- Reset quick access goes back to New note, Ask your notes, Sketch, Remind me and New meeting."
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
                "Keys and shortcuts that are easy to miss.\n"
                "## Open things\n- {keys:palette} is the command palette (jump anywhere, run an action). {keys:findAnything} is Find anything (notes, files and actions).\n"
                "- Press ? to list every shortcut. Settings, Keyboard shortcuts rebinds them.\n"
                "- {keys:askAgent} opens the agent over any tab, {keys:askAtlas} asks Atlas about the app, and {keys:inlineAi} writes at the cursor.\n"
                "- {keys:selectionActions} acts on selected text, as does a right-click on the selection. {keys:quickSketch} opens the quick sketch pad.\n"
                "- {keys:forceReload} reloads the app and clears cached files.\n"
                "## Press t, then a letter\n- Press t (or m) then a letter to jump: d (Dashboard), n (Notes), c (Chat), g (Graph), l (Library).\n"
                "- Also i (Timeline), r (Reminders) and o (OCR workspace).\n"
                "- To act: q (Quick sketch), v (Record a meeting), a (Guide), p (Popup agent), y (Tray), s (Settings).\n"
                "- Also w (New note), f (Find anything) and k (Calculator).\n"
                "- A second t, m or Esc closes the panel.\n"
                "- On Chat, any typed key starts a message, t and m too (use {keys:palette}).\n"
                "## Menus and lists\n- Down on a menu button opens it, the arrows move, Home and End jump, Enter picks, and Esc or Tab closes.\n"
                "- Every menu works from the keyboard, and typing a few letters jumps to the row that starts with them.\n"
                "- Select in Notes, the Timeline and the Library acts on many items at once. The notes filter takes tag:, cat: and is:.\n"
                "- The dashboard's ... menu has Tools & features, which lists everything the app can do. Each section's ? explains itself."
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
                "Numbers you keep are ones you write down again and again, such as a blood pressure or a 5k time. A weight, hours slept or the pressure on a boiler work too.\n"
                "## Write them\n- Write a number the same way in three notes (Dad BP 131/80) and the app reads one number over time.\n"
                "- It needs no AI and nothing to set up.\n"
                "- A name alone on a line (Weight) also names lines under it that are only a day and a figure (Mon 82.4).\n"
                "- Private notes, drafts and binned notes are never read for it.\n"
                "## Look at them\n- Open Numbers you keep from the command palette or a number under a note's Connections.\n"
                "- The dashboard's Digest also names one when it reaches a new lowest or highest.\n"
                "- Its page has a line of it and every reading with its day. Click one to open its note at that sentence.\n"
                "- A box for today's number saves an ordinary note in the words you use.\n"
                "- Its ⋯ has Copy as a list, to paste or print, and Put away for a number you do not follow.\n"
                "- The list keeps those under Put away, each with Bring back.\n"
                "## Ask about them\n- Chat and Ask answer from the readings: how has dad's blood pressure been, what was my fastest 5k.\n"
                "- It says what you wrote and never whether it is good or bad.\n"
                "- Money you spend has its own totals: ask what you spent."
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
                "Files on boards and maps: open them, and link things to them.\n"
                "## Open\n- A note card on a board shows its note's files; press one to open it in the viewer over the board.\n"
                "- Double-click a picture to see it whole, or right-click anything that stands for a note, picture, file or link and choose Open.\n"
                "## Add and link\n- To place something already in your library, use Insert, A document or file: a PDF arrives as its first page, anything else as a card with its name.\n"
                "- Link in an item's menu ties a shape or map topic to a note, document, file, picture, web page or app link.\n"
                "- Its mark opens it, and Remove the link takes it off."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
    ]
)
