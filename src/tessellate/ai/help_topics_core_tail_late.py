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
                "resize a picture",
                "picture size",
                "wrap text around a picture",
                "select a picture",
                "delete a picture",
            ),
            "body": (
                "Align, in a document's formatting bar, and Align left, Align centre, Align right and Justify in the palette "
                "(Ctrl+K), set the paragraphs your selection touches. Each is saved as a wrapper other Markdown readers honour, "
                "<p align=\"center\">text</p>; Align left takes the wrapper off, and choosing another side changes it rather "
                "than adding a second. Headings, lists, tables, quotes and code are left alone, with a note saying so. Read and Live "
                "draw the alignment, and print and export keep it. Insert, Video picks an mp4 or webm file and puts a plain "
                "link to it on a line of its own; the video plays in Read view with the browser's own controls, and print and "
                "export show its name instead. A picture in Live: click it to select it (outlined), then drag a corner to resize it "
                "with its ratio kept, or press its size and alignment button or right-click it for Small, Medium, Full width, "
                "Left, Centre, Right and Wrap text (the text runs beside it). With it selected, Up, Down or Enter put the caret on "
                "a line above or below it, making an empty line if there is none, and Delete or Backspace removes it as one "
                "Undo step. The size is kept in the Markdown, as ![name|300|right|wrap](picture)."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "documents-painter",
            "keywords": (
                "format painter",
                "copy formatting",
                "copy format",
                "paste formatting",
                "paint formatting",
                "same formatting",
                "clone formatting",
                "match formatting",
                "paintbrush",
            ),
            "body": (
                "Format painter, the brush in a document's formatting bar and in the palette (Ctrl+K), copies the formatting at the "
                "caret onto other text. Put the caret in formatted text and press it: bold, italic, strikethrough, highlight, text "
                "colour, underline, superscript, subscript and inline code are picked up, and so are the heading level, list kind, "
                "quote and alignment of the line. The button stays pressed; select words or click one, and they take that formatting "
                "in place of what they had. It switches itself off after one use, and Esc or pressing the brush again cancels it. "
                "One Undo puts the words back. Plain text is picked up too, so it clears the formatting. There is no key: Ctrl+Shift+C "
                "and Ctrl+Shift+V are Paste special's."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "dashboard-controls",
            "keywords": (
                "quick access",
                "customise quick access",
                "highlight a tile",
                "tile colour",
                "quick start",
                "focused view",
                "full view",
                "due today",
                "today at a glance",
                "tools & features",
                "tools and features",
                "dashboard menu",
                "continue where i left off",
            ),
            "body": (
                "Under the greeting is the search box (Ctrl+P), then Customise and a ... menu. The ... menu is for doing: "
                "Continue (the note you opened or edited last), Drafts (when notes are saved as drafts, one press opens them), your two most "
                "recent skills and All skills, Tools & features (a searchable "
                "list of everything the app can do) and Commands (the command "
                "palette). Customise arranges the page: View (Full, Compact or Focused), Widgets and Edit layout, which show, hide and "
                "rearrange widgets (drag a card into any column, or its menu's Move left and Move right). The Focused view folds Quick access away and "
                "its greeting card holds New note and four tiles for today: what "
                "is due today, today's meetings, the notes to file and the note "
                "you were last in; press one to go there. Customise, and the "
                "... at the right of the Quick access title, have Edit quick access: Add or arrange opens "
                "a list of every command with the ones on your dashboard "
                "checked and first. Check or uncheck as many as you like (up to "
                "eight), drag a row or press Alt with Up or Down to reorder, "
                "search to narrow it, then Done saves them all at once; a tile's "
                "menu still has Move left, Move right, Highlight and Remove. "
                "The first tile is highlighted in the accent; Highlight gives "
                "any tile the accent, one of twelve colours or No highlight. Reset highlights clears the colours (the first tile is "
                "highlighted again); Reset quick access goes back to the defaults. Quick access "
                "starts as New note, Ask your notes, Sketch, Remind me and New "
                "meeting. All of it is "
                "remembered per user. Press t then d to come back here from anywhere."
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
                "Ctrl+K is the command palette (jump anywhere, run an action), Ctrl+P is Find anything (notes, "
                "files and actions), and ? lists every shortcut, which Settings, "
                "Keyboard shortcuts rebinds. Press t (or m) then a letter to jump: d (Dashboard), n "
                "(Notes), c (Chat), g (Graph), l (Library), i (Timeline), r "
                "(Reminders), o (OCR workspace); or to act: s (Settings), q (Quick sketch), v (Record "
                "a meeting), a (Guide), p (Popup agent), y (Tray), w (New note), f (Find anything), k (Calculator). A second t, m or Esc closes the panel. On Chat, any typed key starts a message, t and m too (use Ctrl+K). "
                "Ctrl+Shift+A opens the agent over any tab, Ctrl+Shift+H asks Atlas "
                "about the app, Ctrl+J writes at the cursor, Ctrl+Shift+E acts on "
                "selected text (so does a right-click on the selection), Ctrl+Shift+K opens the quick sketch pad, and "
                "Ctrl+Alt+R reloads the app clearing cached files. Every menu works "
                "from the keyboard: Down on a menu button opens it, the arrows move, "
                "Home and End jump, typing a few letters jumps to the row that starts "
                "with them, Enter picks, and Esc or Tab closes. Select in Notes, the Timeline and the Library acts "
                "on many items at once, the notes filter takes tag:, cat: and is: "
                "operators, the dashboard's ... menu has Tools & features, which lists everything the "
                "app can do, and each section's ? explains itself."
            ),
            "badge": {"label": "Keyboard shortcuts", "section": "shortcuts"},
        },
    ]
)
