"""The Guide's reference, part one, second half: the controls references, the
engine-probe gaps and the rest of `HELP_TOPICS` after the first group.

Moved out of `help_topics_core.py` whole (audit 1028 K24, 3,735 lines there; a
pure move, text and order unchanged). `help_topics_core.HELP_TOPICS` extends
itself with `TAIL_TOPICS` at the point this block used to sit, so the Guide's
order is the one it always had. Data only: no imports, no behaviour.
"""

from __future__ import annotations

from tessellate.ai.help_topics_core_tail_late import TAIL_LATE_TOPICS

#: **A controls reference per surface** (INBOX 410, the owner: "what if the
#: user asks the guide for all the hidden features, keybinds, controls,
#: utility and more for features like the whiteboard, mindmap and documents
#: editor etc. can it answer those??"). It could not: the entries above say
#: what each surface is, in a paragraph, and a question about its keys found
#: that paragraph or the generic shortcuts entry. Each entry below is written
#: from the surface's own code, not from memory of it: its keydown handlers
#: and shortcut tables (`WB_TOOL_KEYS` and the board's keydown handler in
#: whiteboard.js, `DOC_COMMANDS` in documents.js, the graph box's keydown in
#: graph.js), the menus' own labels in index.html, and the help panels the
#: surfaces already show. Dense on purpose: offline, the entry *is* the
#: answer, and a list of keys cut short is a list that is wrong.
#:
#: Their keywords are the words only a controls question uses ("lasso",
#: "emmet", "cross-link", the chords themselves). The surface's own name is
#: deliberately not among them, so "what is the whiteboard" still reaches the
#: one-paragraph entry; `_CONTROLS_FOR` and `_CONTROL_INTENT` below are what
#: send "what are the whiteboard shortcuts" here instead.
TAIL_TOPICS: list[dict] = []
TAIL_TOPICS.extend(
    [
        {
            "id": "whiteboard-controls",
            "keywords": (
                "lasso",
                "highlighter",
                "eraser",
                "connector",
                "snap to grid",
                "snap",
                "grid",
                "pan",
                "zoom",
                "zoom to fit",
                "ctrl plus",
                "ctrl minus",
                "zoom keys",
                "zoom on the selection",
                "board overview",
                "find a card",
                "find and replace",
                "replace all",
                "whole word",
                "regular expression",
                "pattern",
                "tool",
                "select all shapes",
                "select all connectors",
                "select similar",
                "turn 90 degrees",
                "remove from group",
                "copy size",
                "paste size",
                "swap sizes",
                "reverse a connector",
                "auto size",
            ),
            "body": (
                "A key picks each tool. {keys:whiteboard} opens Boards & maps.\n"
                "## Tools\n- V or S select, H hand, K lasso, P pen, M highlighter, E eraser, B fill, L line, A arrow.\n"
                "- R rectangle, O circle, G triangle, D diamond, T text, F frame, I image, X delete.\n"
                "- N is a sticky note (Ctrl+Enter in one starts the next beside it). C is connector, Shift+C curved.\n"
                "- An arrow (A) or a line (L) that starts or ends on a shape, card or topic is a connector bound to it and follows it when it moves.\n"
                "- A drawn shape is selected and Select returns (not the pen).\n"
                "- Shapes draw corner to corner (Shift: square, circle, 45 degree line, straight pen; Alt: centred).\n"
                "- The Shapes flyout has more (star, cloud, cylinder and others).\n"
                "## Moving around\n- Moving around: the wheel zooms about the pointer, two trackpad fingers pan, Shift+wheel pans sideways and a pinch zooms.\n"
                "- A drag on empty canvas boxes (Shift adds; touch: hold, drag). Right or middle drag or Space and drag pans.\n"
                "- A plain right-click opens the menu, and a drag to an edge pans.\n"
                "- Ctrl+= and Ctrl+- zoom the board about the selection's centre, else the view's.\n"
                "- Ctrl+0 fits all (or Shift+1), Ctrl+1 is 100%, Shift+2 zooms to the selection.\n"
                "- Shift+N shows the overview, / or Ctrl+F finds, Ctrl+H replaces, and Tab walks the items.\n"
                "## More from Ctrl+K\n- {keys:palette} finds select all shapes or connectors, select similar, turn 90 degrees and remove from the group.\n"
                "- It also finds copy, paste and swap the size, grow to fit the words, and reverse a connector or clear its bends.\n"
                "- Groups nest. Ungroup takes off one level, and a double-click goes in.\n"
                "- Selecting, menus, presenting: Whiteboard selection and menus."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "whiteboard-selection",
            "keywords": (
                "nudge",
                "align",
                "align shapes",
                "align on the whiteboard",
                "distribute",
                "bring forward",
                "send backward",
                "group",
                "group things on a board",
                "ungroup",
                "copy style",
                "paste style",
                "text in a shape",
                "label a shape",
                "flip a shape",
                "resize with the keys",
                "frame",
                "frames",
                "section",
                "region",
                "lock a shape",
                "lock an item",
                "unlock all",
                "locked item",
                "comment on a card",
                "comment on an item",
                "comments on the board",
                "comment thread",
                "present",
                "presentation",
                "slides",
                "slideshow",
                "drag to delete",
                "drop to delete",
                "drag onto delete",
                "trash an item",
                "alignment guides",
                "smart guides",
                "size while drawing",
                "board on a phone",
                "more board commands",
                "whiteboard keys",
                "whiteboard shortcuts",
            ),
            "body": (
                "Keys and clicks for selections, menus and presenting on a board.\n"
                "## Select and move\n- Drag inside a selection's box to move it all. Shift+click adds (on a phone: hold, Select more), Ctrl+A selects all, Ctrl+D duplicates, Alt-drag copies.\n"
                "- Ctrl+V pastes a step along (Ctrl+Shift+V in place). Arrows nudge (Shift further, Ctrl+Shift resizes).\n"
                "- Shift+H and Shift+V flip. Shift and drag keeps to one axis, Shift and a corner keeps proportions, Alt resizes from centre.\n"
                "- [ and ] step back or forward, Ctrl+[ and Ctrl+] send to back or front. Alt turns off guides.\n"
                "- Ctrl+G groups, Ctrl+Shift+G ungroups, Ctrl+Alt+C and V copy and paste a style, Delete removes, Esc cancels a drag.\n"
                "- Ctrl+Shift+L locks the selection; on a whiteboard it does not switch light and dark.\n"
                "- A sticky's menu has Remind me and Make a note, for one or several.\n"
                "## Write and frames\n- Double-click empty board for a text box, or a closed shape (or Enter) to write in it.\n"
                "- Right-click or hold for the menu, double-click a line to bend it, select a connector and press Label or Enter to label it.\n"
                "- Drag a frame's title drags it and what is inside it; its top handle turns both.\n"
                "- Click a panel's body or a frame's edge to select it. Its menu exports or fits it; double-click a resize handle to fit that edge.\n"
                "- Right-click an item, Comment…, starts a thread.\n"
                "## Present and menus\n- Present, in the top bar: one frame at a time from the selected one, and the bar lists pages. ? shows every key.\n"
                "- The menus are Insert, Edit, Arrange, View and Board; Arrange opens as submenus. Present's arrow has other ways to start. {keys:palette} finds a board action.\n"
                "- Rename a board: Board, Rename; or Board, Suggest a name."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-laser",
            "keywords": (
                "laser",
                "laser pointer",
                "laser trail",
                "laser colour",
                "pointer while presenting",
                "present with a pointer",
                "presenting keys",
                "hide the presentation bar",
                "present outline",
                "highlight while presenting", "speaker notes", "presenter view", "presentation timer",
            ),
            "body": (
                "The laser pointer turns your cursor into a dot while you present a board or a map.\n"
                "## Point\n- Press L, or the pointer button in the presentation bar, and the cursor becomes a dot that follows your mouse; nothing is drawn on the board.\n"
                "- The small menu beside the button sets the trail (on or off) and the look: dot, trail, ring or spotlight.\n"
                "- It also sets the ring's pulse (shown while the look is Ring) and the colour, from the board's colours or any other (More colours).\n"
                "- Your choice is kept in this browser.\n"
                "- With Reduce motion on, the trail is off and the look holds still.\n"
                "## While presenting\n- While presenting, the arrows, Space and Page Up or Down step, and Home and End jump.\n"
                "- H folds the bar to a small handle (kept in this browser). The cursor hides over the slide until you move it.\n"
                "- The slide is a view: nothing on the slide can be moved, picked or edited, and no handles or connection dots show.\n"
                "- A soft outline marks what the pointer or Tab is on. O turns the outline off or on, as does the bar's menu.\n"
                "## Speaker notes\n- N or the note button in the bar opens the presenter view: notes for this page, the next page's title and a timer.\n"
                "- Notes are kept on the frame and saved when you click away. Press the timer to restart it.\n"
                "- A page's menu, Speaker notes, starts presenting there with the box open.\n"
                "- Maps have no pages, so no notes."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-history",
            "keywords": (
                "board history",
                "history of the board",
                "time machine",
                "earlier version of the board",
                "go back in time",
                "put the board back",
                "restore the board",
                "what did the board look like",
                "snapshot",
                "snapshots",
                "named version",
                "save a version of the board",
            ),
            "body": (
                "Board, History… (or {keys:palette}, History) puts a slider at the foot of the board.\n"
                "## Look back\n- Drag it back, or press Left, Home and End, to see the board as it was.\n"
                "- Each moment is a run of changes up to two minutes long, and the bar says when and what changed.\n"
                "- Nothing can be changed while the past is shown.\n"
                "- Put back restores the whole board as it was then. The second button restores only what was selected when History opened.\n"
                "- Either is one Undo step and is in the history too.\n"
                "- The text button says in a sentence what changed between that version and now (your local model words it when one runs; private notes are never named).\n"
                "- Esc, or the slider's right end, comes back to now; you can type in the number beside it (3 of 12) to jump.\n"
                "- Changes older than ninety days may be kept only in summary, and such a moment cannot be shown.\n"
                "## Snapshots and undo\n- Board, Snapshots… names the board as it is now (Snapshot and the time unless you type a name).\n"
                "- Each shows its picture, and Restore puts the board back as one Undo step.\n"
                "- When Atlas or another tab changes an item, earlier Undo steps on that item leave the list so {keys:undo} never undoes their work."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-templates",
            "keywords": (
                "new board",
                "board templates",
                "map templates",
                "start from a template",
                "template picker",
                "kanban",
                "weekly planner",
                "roadmap",
                "project brief",
                "okr",
                "okrs",
                "swot",
                "eisenhower",
                "pros and cons",
                "lean canvas",
                "five whys",
                "5 whys",
                "fishbone",
                "meeting notes",
                "retrospective",
                "cornell",
                "study notes",
                "mood board",
                "journey map",
                "brainstorm",
                "project plan",
                "goal breakdown",
                "weekly review",
                "essay outline",
            ),
            "body": (
                "New (the Boards and maps dock) opens Untitled board N, its name ready to type over in the top bar (Enter keeps it, Escape the old one).\n"
                "## Start from one\n- New's arrow, then From a template (or Board, New board) opens one dialog: Board or Mind map, the name, then templates. From a file there brings in an outline.\n"
                "- Templates are grouped by purpose, then your own, each with its picture and a larger one beside the list.\n"
                "- A click chooses; Create, Enter or a double click makes it; the search box narrows the list by name or tag.\n"
                "## A board's thirty-eight\n- Kanban, Weekly planner, Roadmap, Project brief, OKRs, SWOT analysis, Eisenhower matrix, Pros and cons, Lean canvas and 5 whys.\n"
                "- Fishbone, Flowchart, Class diagram, Entity relationship diagram, Wireframe page, Meeting notes, Retrospective and Study notes (Cornell).\n"
                "- Mood board, User journey map, Lecture notes, Revision plan, Essay outline, Timeline, Venn diagram, Brainstorm and Mind map.\n"
                "- Study timetable, Habit tracker, Goal setting, Project plan, Reading list, Exam readiness and Daily plan.\n"
                "- Each frame is a tinted panel with its title and a hint inside its top.\n"
                "- Drag the title to move the frame and what is in it, and double-click it to rename.\n"
                "## A map's twenty-seven\n- They include Lecture notes, Revision plan, Exam preparation, Research project, Brainstorm, Decision and Weekly review.\n"
                "- Also Project plan, SWOT map, Study topic, Book notes and Meeting, each drawn in its own shape.\n"
                "- A new map that is still just its root offers the same templates as pictures, Start from a template; the X hides it for that map."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-library",
            "keywords": (
                "object library",
                "shape library",
                "shapes",
                "flowchart",
                "flow chart",
                "icons",
                "stencil",
                "draw.io shapes",
                "bpmn",
                "network shapes",
                "cloud shapes",
                "connection points",
                "preset",
                "template",
                "favourite shapes",
                "recent shapes",
                "sidebar",
                "layers",
                "pages",
                "named layer",
                "hide a layer",
                "lock a layer",
                "page order",
                "presentation order",
                "reorder frames",
                "order of frames",
                "frame order",
                "frames in the presentation",
                "paper size",
                "a4 page",
                "letter page",
                "locked item",
                "unlock",
                "drag a template",
                "map templates",
                "this map tab",
                "map stats",
                "shape libraries",
                "more shapes",
                "update from the library",
                "linked copy",
                "unlink from the library",
                "drop on a line",
            ),
            "body": (
                "A board's sidebar (the Sidebar button in its top bar, or the rail on its left edge) has four tabs.\n"
                "## Tabs\n- They are Library, Notes, Layers and Pages.\n"
                "- A mind map's sidebar has Library, This map (facts, look, open every fold, lay out again) and Outline.\n"
                "- The Library starts with Templates for boards and for maps (see Board and map templates).\n"
                "- Pages lists frames in presentation order. Drag a row or press Alt+Up and Alt+Down to reorder.\n"
                "- Enter goes to the frame, P presents from it, double-click or F2 renames it, and ⋯ has more.\n"
                "- Layers starts with named layers. + adds one holding the selection, and its eye and lock act on all of it.\n"
                "- Tinted rows are selected on the board (the head counts them; Clear drops them), and a frame lists what it holds under its row.\n"
                "- A locked item wears a lock; right-click it to unlock it.\n"
                "## The Library\n- Built-in sets cover General shapes, Callouts, Flowchart, UML, Entity relationship, Wireframe, BPMN, C4, Arrows, Frames and icons.\n"
                "- The draw.io sets add shapes with their own connection points.\n"
                "- Then come Favourites, Recent and your own libraries. Search finds any by name or tag.\n"
                "- Press a tile or Enter to place it, drag it where you like, or Shift+Enter to join it to the selection.\n"
                "- F stars it, and Shift+F10 or right-click opens its menu (rename, tags, duplicate, move, delete).\n"
                "- Saving your own is in Saving to the library."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-library-saving",
            "keywords": (
                "save to library",
                "save to the library",
                "my shapes",
                "custom shape",
                "saved style",
                "palette",
                "saved branch",
                "import library",
                "export library",
                "save as template",
                "board template",
                "templates in the library",
                "save my own shape",
                "save a shape to the library",
                "save a board as a template",
                "board as a template",
                "uml",
                "class diagram",
                "erd",
                "entity relationship",
                "crow's foot",
                "wireframe",
                "c4",
                "architecture diagram",
            ),
            "body": (
                "Save your own to the board's library.\n"
                "## Save\n- Select things and press Ctrl+Shift+S, or right-click, Save to the library.\n"
                "- Save a selection, a shape, a style, a sticky or text preset, a palette of its colours, or on a mind map a branch.\n"
                "- Board, Save this board as a template keeps the whole board.\n"
                "- New board then offers your templates beside the built-in ones.\n"
                "- The library's ⋯ makes a new library, imports a library file and exports one.\n"
                "- A placed item is a copy until you choose Update from the library or Place linked.\n"
                "- Drag a tile you made, or a Layers row, onto the bin that shows to delete it (Undo brings it back).\n"
                "## Agent and export\n- In Agent mode the assistant can search the library and place from it, draw shapes and frames, and move, edit or delete what is on a board, asking first.\n"
                "- A PNG export joins the image library only when the export dialog's Save to says Image library or Both.\n"
                "- The export dialog opens on Whole board when nothing is selected. Board, Show hints brings the first-steps card back.\n"
                "## Shape sets\n- For diagrams, UML has class, interface, enumeration and package boxes with the six relations.\n"
                "- Entity relationship has entities, attributes and crow's foot lines.\n"
                "- Wireframe has window, button, input, checkbox, dropdown, image, navigation bar and card.\n"
                "- Insert, Shape picker searches the library at the pointer, and Enter places the match there.\n"
                "- More, Replace with a library shape swaps a shape's outline, keeping words and connectors.\n"
                "- Drag a copy arrow to empty space to open the picker there."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-format",
            "keywords": (
                "format panel",
                "format",
                "exact position",
                "position",
                "x and y",
                "width and height",
                "aspect ratio",
                "size preset",
                "16:9",
                "square",
                "angle",
                "rotate by",
                "flip",
                "mirror",
                "opacity",
                "transparency",
                "see through",
                "shadow",
                "shadow offset",
                "shadow blur",
                "corner radius",
                "padding",
                "text size in a shape",
                "align text",
                "text direction",
                "right to left",
                "vertical text",
                "text opacity",
                "line shape",
                "line end",
                "line ends",
                "arrowhead",
                "arrow end",
                "diamond end",
                "label position",
                "arrow size",
                "end size",
                "bigger arrowhead",
                "stealth arrow",
                "memorymap arrow",
                "signature arrow",
                "reset style",
                "default style",
                "reset an object",
                "back to default",
                "underline",
                "strikethrough",
                "font family",
                "clear formatting",
                "rounded corners",
                "round corners",
                "curved line",
                "line style",
                "dash pattern",
                "custom dashes",
                "flow animation",
                "marching ants",
                "jump size",
                "connector gap",
                "clear waypoints",
                "clear bends",
                "gradient",
                "hatch",
                "fill style",
                "pattern fill",
                "crop a picture",
                "crop to a circle",
                "trim a picture",
                "rectangle crop",
                "replace a picture",
                "swap an image",
                "picture shape",
                "line jumps",
                "line jump",
                "crossing lines",
                "lines cross",
                "hop over",
            ),
            "body": (
                "The top bar's Format button or Ctrl+Shift+P opens the Format panel on the right.\n"
                "## Panel basics\n- It has the tabs and rows the selection needs, and More at a group's foot holds the rest.\n"
                "- The ? says what each control on show does.\n"
                "- With several items selected, a value they differ on reads Mixed.\n"
                "- Every change is one undo step.\n"
                "- Drag its head to move or dock it, an edge to resize.\n"
                "- Reset style (right-click menu or {keys:palette}) restores the defaults.\n"
                "- Colours are in Fill, border and recent colours. Bends and imports are in Connector bends and importing.\n"
                "## Style tab\n- Style sets line colour, width, pattern and your own dashes, and line style (sharp, rounded or curved).\n"
                "- It has flow, fill (gradient, hatch, dots or zigzag), opacity, shadow, corner radii, padding, crop and trim.\n"
                "- A connector also gets line shape (curved, straight or elbow), line jumps, end gaps and two ends.\n"
                "- Jumps are an arc, a gap or a peak; ends come in twenty-one marks and three sizes.\n"
                "## Text and Arrange\n- Text sets font, size, colour, bold, italic, underline, strikethrough, spacing, direction, opacity and alignment.\n"
                "- A shape's words add background, outline, outside place, own width, wrap and per-side spacing.\n"
                "- A connector sets where its label sits. Clear text formatting and larger or smaller text are in the command palette.\n"
                "- Arrange has Position (X, Y), Size (W, H, with ratio lock), Aspect, angle, flip, order, align, spacing, Group and lock.\n"
                "- X and Y are the top left corner; angle is degrees about the centre; Aspect sets height from width.\n"
                "- Flip mirrors a picture's pixels, turns a sticky's folded corner, or mirrors a frame's contents."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-connectors",
            "keywords": ("draw a link between cards on a board",
                "elbow",
                "entity relation line",
                "isometric line",
                "right angle",
                "orthogonal",
                "connector shape",
                "arrow width",
                "bend points",
                "waypoint list",
                "arrow head size",
                "bend",
                "waypoint",
                "crow's foot",
                "crows foot",
                "er diagram",
                "connection point",
                "connection points",
                "edit connection points",
                "add a connection point",
                "reset connection points",
                "port",
                "ports",
                "anchor point",
                "entity relationship",
                "mermaid",
                "subgraph",
                "sequence diagram",
                "class diagram",
                "state diagram",
                "drawio",
                "draw.io file",
                "open a drawio file",
                "import a flowchart",
                "clone and connect",
                "copy and connect",
                "next shape",
                "copy a shape",
                "connect it to the copy",
                "connect the copy",
                "new note next to",
                "arrows round a card",
                "dimension line",
                "second label",
                "two labels on a connector",
                "measure",
                "measure between",
                "length of a line",
                "show the length",
            ),
            "body": (
                "Connectors bend, join at chosen points, and come in from diagram files.\n"
                "## Bend a line\n- Every connector takes bends: drag the small ring mid-run, or double-click the line, to add one.\n"
                "- Drag a bend to move it, double-click to take it out.\n"
                "- A straight line runs through its bends, a curved one curves through them, and an elbow turns at right angles.\n"
                "- Entity relation and Isometric take no bends. Changing the line shape keeps a line's bends.\n"
                "- Drag a connector's label by its words to slide it along the line; Format sets its size, colour, bold, a chip and a second label.\n"
                "- Drag a connector's end square onto a shape to re-point it, or onto another connector's line to hang on it.\n"
                "## Connect\n- With Select, pointing at a shape, card or text box shows its connection points.\n"
                "- Drag from one to draw an elbow connector to what you let go on, or to a free end.\n"
                "- A selection's More, Edit connection points, gives a shape its own (press the outline to add, a point to remove); Reset connection points undoes it.\n"
                "- With one shape or text box selected, its four arrows (or Alt+Shift and an arrow key) copy it that way, joined.\n"
                "- View, Copy arrows and View, Joining dots hide them. A note card's arrows make a new note there instead.\n"
                "- With two or more selected, Arrange, Connect and measure joins them in a line or to the first picked.\n"
                "- Measure with a dimension line gives its length.\n"
                "## Import\n- Insert, Diagram, Mermaid, draw.io or board SVG brings in Mermaid flowchart, state, class or sequence diagrams.\n"
                "- It also takes .drawio files (pages and swimlanes as frames) and SVG a board here exported.\n"
                "- Export writes an Outline, a Mermaid flowchart or a .drawio file."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-drawio",
            "keywords": (
                "draw.io",
                "drawio",
                "draw.io csv",
                "csv import",
                "draw.io library",
                "mxlibrary",
                "import a draw.io library",
                "export for draw.io",
                "place on this board",
                "insert a template",
                "templates from draw.io",
            ),
            "body": (
                "Insert, Diagram, Mermaid, draw.io or board SVG also takes a draw.io CSV.\n"
                "## CSV and files\n- Its label, style and connect lines make shapes and connectors, laid out as its layout line says.\n"
                "- That is a vertical or horizontal tree or flow, else a grid.\n"
                "- A .drawio file keeps turns, gradients, shadows and pictures inside the file.\n"
                "## Libraries and templates\n- In the Library, the panel menu imports a draw.io library (.xml) and exports a library as one.\n"
                "- A template's menu has Place on this board, which puts its shapes in the middle of the view.\n"
                "- The set Templates from draw.io holds forty, each credited: Template by JGraph, CC BY 4.0."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-diagram-tools",
            "keywords": (
                "tidy a diagram",
                "tree layout",
                "lay out as a tree",
                "auto layout",
                "layout a flowchart",
                "zoom to selection",
                "zoom to the selection",
                "zoom to fit the selection",
                "shift+2",
                "change shape",
                "change the shape",
                "swap a shape",
                "turn a rectangle into",
                "replace shape",
                "shrink to fit",
                "text too big for the shape",
                "fit the text",
                "text overflows the shape",
                "link a shape",
                "link to a web page",
                "link a shape to a note",
                "hyperlink on a board",
                "open a shape's link",
                "home key",
                "back to the top left",
                "reset the view",
                "clear labels",
                "shift+delete",
                "delete the labels",
                "replace one match",
                "link to a page",
                "link to a frame",
                "self loop",
                "loop on a shape",
                "connector to itself",
                "parallel connectors",
                "space the connectors",
                "two lines between the same shapes",
                "flip the layout",
                "org chart layout",
                "radial layout",
                "circle layout",
                "mirror a diagram",
            ),
            "body": (
                "Tools for zooming, tidying, reshaping and linking shapes on a board.\n"
                "## Zoom and tidy\n- Shift+2 (or the zoom strip's percentage, Zoom to the selection) frames what is selected, up to twice its size.\n"
                "- Home goes back to the top left of what is drawn at the zoom you have, and Shift+Home resets the view to 100% there.\n"
                "- Tidy as a tree (Arrange, Lay out, or a selection's More) follows the selected connectors.\n"
                "- A shape with no connector into it is a root, and siblings keep their order. One Undo takes it back.\n"
                "- It is offered once the selection holds a connector.\n"
                "- Layout also lays them out as a flow, a radial tree, an org chart, an organic network or a circle, one Undo step.\n"
                "- Arrange, Space parallel connectors fans those joining the same two shapes (not ones with their own bends).\n"
                "- Arrange, Turn and flip, Flip the layout, swaps the shapes' places, bends and all, turning none.\n"
                "## Change and link\n- Change the shape… (More, right-click Arrange, {keys:palette}) turns a closed shape into another kind.\n"
                "- It keeps the text, colours, line and connectors.\n"
                "- Link… (More or right-click) links a shape, text box or picture to one of your notes, a page or a web page.\n"
                "- An app link from Copy app link works too. A mark at its bottom left opens it, unless the item is small; Link… changes or removes it.\n- Copy link to this item, in an item's own menu: paste it in a note or on another board. It opens this board at the item.\n"
                "- Fit, in the Format panel's Text tab (or {keys:palette}, Shrink the text to fit), shrinks long words into a shape.\n"
                "- It never goes past the size you gave them.\n"
                "## Labels and loops\n- Shift+Delete clears the labels of the selected shapes and connectors; one Undo puts them back.\n"
                "- In the find bar (Ctrl+H), Replace changes the current match and moves on; Replace all changes every one.\n"
                "- Arrange, Loop on the shape draws a connector from a shape back to itself; Format, Loop side moves it."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-interchange",
            "keywords": (
                "rack layout",
                "server rack",
                "stack as a rack",
                "import graphml",
                "graphml",
                "import miro",
                "miro board",
                "import emf",
                "emf file",
                "plantuml",
                "import plantuml",
                "export plantuml",
                "board configuration",
                "board config json",
                "default styles json",
            ),
            "body": (
                "Rack layout, extra import formats and the {name:boardSettings|low}.\n"
                "## Rack and import\n- Layout, Rack stacks two or more selected things in one column, each in a slot of whole 24-unit steps.\n"
                "- It leaves a gap between, like a server rack, needs no connectors, and one Undo takes it back.\n"
                "- Import reads GraphML (yEd too), Miro API items JSON and PlantUML into shapes and connectors.\n"
                "- The Mermaid export has a PlantUML twin in Board, Share and save.\n"
                "- A Mermaid mindmap comes in as a tree of boxes (a map imports it whole), and a frame's right-click, Copy as Mermaid, copies the connectors inside it.\n"
                "- An EMF cannot be drawn here, so it lands as a note with its size and a link to the original.\n"
                "- Open it in Inkscape or LibreOffice and save a PNG or SVG.\n"
                "- Files that are too big, or that define XML entities, are refused.\n"
                "## {name:boardSettings}\n- In the same place, Export {name:boardSettings|low} saves default styles, grid, paper, palettes and hidden libraries as JSON.\n"
                "- Import {name:boardSettings|low} applies one after a check.\n"
                "- It is data only; no plugin code runs.\n"
                "- A connector hung on another connector travels with it in a board export and comes back joined; a .drawio file gets its end as a free point."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-draw-io-keys",
            "keywords": (
                "draw.io keys",
                "board keyboard shortcuts",
                "select none",
                "select all shapes",
                "copy as image",
                "copy as svg",
                "copy size",
                "paste size",
                "swap sizes",
                "copy data",
                "paste data",
                "turn 90",
                "resize with the keyboard",
                "ctrl+m",
                "f2",
                "arrange on a phone",
            ),
            "body": (
                "Keys on a board that draw.io also has.\n"
                "## Edit and select\n- Ctrl+M edits the data, F2 writes in the shape like Enter, Ctrl+Shift+I selects all shapes, Ctrl+R turns 90 degrees.\n"
                "- Ctrl+Shift+U ungroups, Ctrl+Shift+End opens a group and Ctrl+Shift+Home leaves it.\n"
                "- Ctrl+Shift+Plus and Minus change the text size.\n"
                "## Copy and link\n- Ctrl+Alt+X and Ctrl+Alt+Shift+X copy as image or SVG. Alt+Shift+F and V copy and paste a size.\n"
                "- Alt+Shift+B and E copy and paste data (properties, tooltip and link), and Alt+Shift+R clears bends.\n"
                "- Alt+Shift+L, T, N and K edit the link, tooltip, comment and tags.\n"
                "- Ctrl+arrows resize by 1 px (Ctrl+Shift further), / goes to the Library search and Ctrl+F finds.\n"
                "## Keys kept by the app\n- {keys:askAgent}, E, R and Y stay the app's, so select none and select all connectors are in the command palette.\n"
                "- So are grow to fit and clear the default style. Ctrl+R still reloads when nothing is selected.\n"
                "- {keys:palette} stays the command palette.\n"
                "- On a phone, More in the top bar has every command in groups, each its own level with a back row; type to find one."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-workshop",
            "keywords": (
                "vote",
                "voting",
                "voting dots",
                "dot voting",
                "vote dot",
                "dots on a note",
                "workshop",
                "workshop timer",
                "countdown",
                "time box",
                "timebox",
                "retro",
                "brainstorm",
                "reaction stamps on a note",
                "react with a stamp",
                "affinity sort",
                "group stickies by theme",
                "group by theme",
            ),
            "body": (
                "Voting dots and a timer for a workshop.\n"
                "## Vote and react\n- Select notes, text boxes, pictures or frames and choose Board, Workshop, Add a vote dot.\n"
                "- Each press adds one dot (up to 99), counted on the top-right corner.\n"
                "- {keys:palette}, Take a vote dot off, removes one; Clear all vote dots empties the board; one Undo takes back a press.\n"
                "- React with a stamp adds a thumb, heart, star, tick, question or flame chip under the item.\n"
                "- A press on it takes yours back, as on a mind map topic; right-click or hold it to remove counts.\n"
                "## Group and ask\n- Group by theme… sorts selected stickies into named themes, showing the notes that back each.\n"
                "- Tick themes to keep and rename them; each becomes a frame holding its stickies, in one Undo step.\n"
                "- With no model running the stickies are grouped by the words they share.\n"
                "- Summarise this frame and Explain this link draft a chat question for you to send.\n"
                "- Stickies to a mind map opens the themes as a new map.\n"
                "## Timer\n- Workshop timer… opens 1, 3, 5, 10, 15 or 30 minutes.\n"
                "- A clock under the top bar counts down and says when time is up; its X stops it.\n"
                "- The timer is for this window only and is not saved."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-paste",
            "keywords": (
                "paste on a board",
                "paste options on a board",
                "board paste special",
                "paste text on the board",
                "paste a spreadsheet",
                "paste as a table on a board",
                "paste as stickies",
                "paste as a mind map branch",
                "paste into a shape",
                "paste without comments",
                "pasted picture size",
                "paste a list onto a map",
            ),
            "body": (
                "Text from another app goes in at once: an address as a link box, one line as a text box. A few lines become a sticky each, and spreadsheet rows become a table.\n"
                "## The chip\n- A Paste options chip appears under what was made. Press Ctrl, then a letter, or open it.\n"
                "- Stickies (S), One text box (T), Bullet list in a shape (B), Table (A, from tabs or CSV) or Plain text (P).\n"
                "- Mind map branch (M) reads indentation as depth, joined by connectors.\n"
                "- A choice replaces the paste and is one Undo step; Esc, typing or a click closes the chip.\n"
                "## Paste special and limits\n- Paste special, in the Edit menu and {keys:palette}, pastes on purpose in one of those forms.\n"
                "- Paste into the selected shape's text writes the clipboard into the shape or connector.\n"
                "- Paste without comments (Ctrl+Alt+Shift+V, or right-click the canvas) drops copied comment threads; Paste keeps them.\n"
                "- A pasted picture keeps its size, shrunk only to fit the view. Markup and inline images paste too.\n"
                "- Over {limit:upload_mb} MB is refused. A web address alone is not fetched, as the notebook works offline; save and paste the file.\n"
                "- On a mind map, lines pasted with a topic selected become its child branches, indentation as depth, and the chip offers the lines as one topic instead.\n"
                "- If the browser will not let the app read the clipboard, Paste special applies to your next Ctrl+V."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-pdf",
            "keywords": (
                "pdf on a board",
                "put a pdf on a whiteboard",
                "place pdf pages",
                "attach a pdf to a board",
                "document on a board",
                "print out a pdf",
            ),
            "body": (
                "Drop a PDF on a board, paste it, or choose it with the Image button on the tool rail, and the board asks once.\n"
                "## Choose how\n- Place as pages puts each page on the board as its own picture, side by side (the first 20 pages of a longer file), as one Undo step.\n"
                "- Attach as one object puts the first page on the board as one picture; double-click it to open the whole file.\n"
                "- Either way the pictures resize and move like any other.\n"
                "## If it cannot\n- Escape places nothing.\n"
                "- Without the Read scanned PDFs package (Settings, Packages) the file becomes a card with its name that still opens."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-frame-binds",
            "keywords": (
                "kanban",
                "bind a frame",
                "frame property",
                "status column",
                "move a card to done",
                "board edits my notes",
            ),
            "body": (
                "Right-click a frame and choose Bind to a property, then name the property (status, owner, phase).\n"
                "- A note card dropped in that frame gets the frame's title as that property's value on its note.\n"
                "- When a note's value changes elsewhere, its card moves to the matching frame the next time the board opens.\n"
                "- Right-click again to unbind.\n"
                "- One property per frame; loose cards are never moved."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-suggest-name",
            "keywords": (
                "name a board",
                "suggest a board name",
                "rename a map automatically",
                "ai name for a board",
                "untitled board",
            ),
            "body": (
                "In the Library, a board or map card's ... menu has Suggest a name.\n"
                "- With a model running, it writes one from what is on the board. Without one, the name comes from the board's own words, a map's centre topic first.\n"
                "- It renames at once, and Undo puts the old name back."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "mind-map-controls",
            "keywords": ("draw a cross-link on a mind map",
                "cross-link",
                "cross link",
                "outdent",
                "fold",
                "unfold",
                "radial",
                "ring",
                "opml",
                "freemind",
                "colour by",
                "color by",
                "focus on a branch",
                "tidy",
                "layout of the map",
                "duplicate a topic",
                "copy a topic",
                "undo steps",
                "how many undo",
                "topic before",
                "topic after",
                "move a topic",
                "reorder topics",
                "parent topic",
                "insert a parent",
                "checkbox on a topic",
                "topic a task",
                "tick a topic",
                "number the branches",
                "numbered topics",
                "outline numbers",
                "note on a topic",
                "note behind a topic",
                "comment on a topic",
                "boundary",
                "summary topic",
                "summarise topics",
                "resize a topic",
                "topic size",
                "bigger topic",
                "text size on a topic",
                "topic bar",
                "topic toolbar",
                "several topics",
                "select several topics",
                "many topics at once",
                "bold several topics",
                "fold several branches",
                "show levels",
                "fold to a level",
                "only the first levels",
                "collapse to level",
                "summarise this branch",
                "summarize this branch",
                "summary of a branch",
                "sort branches",
                "sort a topic's branches",
                "alphabetical branches",
            ),
            "body": (
                "With a topic selected, build by keyboard.\n"
                "## Add and move\n- Tab adds a child, Enter adds a topic right after it and Shift+Enter right before it. Typing names it.\n"
                "- Ctrl+D copies it as the next sibling. Ctrl+Shift and arrows move it among siblings; Shift+Tab outdents.\n"
                "- Ctrl+Enter gives it a new parent, M (Move under…) moves it under another topic, and an arrow goes to the topic drawn that way.\n"
                "- Delete removes the topic and everything under it.\n"
                "## Rename and view\n- F2 or double-click renames; while typing, Enter or Esc keeps the name, Shift+Enter breaks the line.\n"
                "- While typing, Tab adds a child, Alt+Enter the next, and / and [[ add links.\n"
                "- A phone's map settles back once its keyboard closes.\n"
                "- C folds or unfolds a branch. Alt+1 to Alt+9 show that many levels, and Alt+= and Alt+- show one more or one less level.\n"
                "- F shows only this branch and its neighbours (again: all), and Shift+F10 opens every action.\n"
                "- A cross-link comes from the topic's menu, and a letter names it.\n"
                "- {keys:undo} undoes (100 steps, kept across a reload), {keys:redo} redoes.\n"
                "## Menu, ring, bar and size\n- Right-click a topic for its menu, opened beside it; cut, copy and link head it.\n"
                "- On touch, hold it for the ring: Add child, Add beside, Fold, Delete, Move under, Cross-link and More.\n"
                "- Hold Alt on the ring to remove instead of add. Double-click a line to label it.\n"
                "## A topic's bar and its lines\n- A selected topic's bar (by it, or along the foot on a phone) has colour, size, Text, Shape and Branch line, with resets.\n"
                "- Branch line (Alt+Shift+L) sets how this line, its branch or the whole map is drawn: tapered, dotted, double, hand-drawn. Point at one or press arrows to try it.\n"
                "- Drag its bottom right square to resize it; hold Shift to scale the text too.\n"
                "- Pick several topics (drag round them, or Shift-click) to change colour, bold, tasks, fold or add a shared summary.\n"
                "- A topic's menu has Summarise this branch: a few sentences about everything under it go into the topic's note, yours to change or keep.\n"
                "- {keys:palette} finds Sort branches."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "mind-map-features",
            "keywords": (
                "radial",
                "logic chart",
                "timeline layout",
                "fishbone",
                "tree table",
                "colour by",
                "color by",
                "tidy the map",
                "tidy my map",
                "tidy the layout",
                "layout of the map",
                "checkbox on a topic",
                "topic a task",
                "tick a topic",
                "number the branches",
                "numbered topics",
                "outline numbers",
                "note on a topic",
                "note behind a topic",
                "comment on a topic",
                "boundary",
                "summary topic",
                "summarise topics",
                "mind map features",
                "layout picker",
                "present branches",
                "show one more level",
                "marker",
                "markers",
                "priority on a topic",
                "flag a topic",
                "filter by marker",
                "map outline",
                "outline of the map",
                "dim the rest",
                "dim all but",
                "highlight a branch",
                "gantt",
                "gantt chart",
                "start day on a topic",
                "audio note",
                "audio on a topic",
                "recording on a topic",
                "brainstorm timer",
                "copy the shape of a branch",
                "topic template",
                "picture from a link",
                "second central topic",
                "save a branch as markdown",
                "proposed map",
            ),
            "body": (
                "Layouts, markers, tasks and notes on a mind map.\n"
                "## Layout and views\n- The layout picker: tree, radial, logic chart, timeline, fishbone, tree table or free; Tidy lays unpinned topics out again.\n"
                "- View sets Colour by (branch, category, age, note). Present goes branch by branch; its arrow builds up or studies.\n"
                "- View, Branches and reports opens every folded branch (Alt+1: fold every branch).\n"
                "- The sidebar's Outline tab (the list at the board's left) lists the map with each topic's markers.\n"
                "- F2 renames, Shift+Enter adds a topic, and Tab and Shift+Tab move it in and out a level.\n"
                "## Markers and tasks\n- A topic's menu, On this topic, Markers sets priority (1 to 5), progress, a flag, two days and up to six icons.\n"
                "- The map's Gantt chart draws a bar for each topic with both days. Audio note attaches a recording; its mic mark plays it.\n"
                "- Filter by marker dims topics without the chosen markers, and Dim all but the selected branch keeps its path.\n"
                "- A topic's menu makes it a task. Tick its box, and topics above count those done (1/2).\n"
                "- Markdown exports write tasks as checkboxes: [ ] and [x].\n"
                "- Its Number the branches numbers every topic by its place (1, 1.1, 1.2), and the Markdown and OPML exports keep the numbers.\n"
                "## Notes and comments\n- A topic's menu adds a note behind it: its mark opens it; on a topic that is one of your notes, Edit the note's text… changes the note itself.\n"
                "- Comment… starts a thread, counted on its corner. The Branch group draws a boundary or summarises topics.\n"
                "- Templates, import and export: see Mind map import and export.\n"
                "- A selected topic shows + (add a child), a bookmark (add a child pointing at a note, document, file or link) and a chevron."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "mind-map-import-export",
            "keywords": (
                "opml",
                "an opml outline",
                "import an opml",
                "freemind",
                "xmind",
                "import a map",
                "export a map",
                "map template",
                "map as a document",
                "map the headings",
                "suggest branches",
                "branches from my notes",
                "grow the map",
                "expand from my notes",
                "children from notes",
                "write a map as a document",
                "import a mind map",
                "export a mind map",
                "copy a branch as an outline",
                "export one branch",
                "export a branch",
            ),
            "body": (
                "Bring a map in from a file or your notes, and take it out again.\n"
                "## Topic menu extras\n- A topic's menu has Put a picture from a link, Copy this topic's shape with Paste the copied shape here.\n"
                "- Its Add menu has a template branch and a second central topic; its Export menu saves a branch as Markdown.\n"
                "- The palette starts a five minute brainstorm timer.\n"
                "## Import\n- Start from a template, or import OPML, FreeMind, XMind, Markdown, Mermaid or a text outline (it opens as a tree).\n"
                "- Paste an indented list onto a topic to add it as that topic's branch.\n"
                "- Topics from a recording for one topic per transcript line, or let the local AI propose a map from notes you pick.\n"
                "- Add, Branches from my notes… finds up to five children, each saying which note it came from.\n"
                "- On a topic that is one of your notes, Add, Expand from my notes… offers its headings and linked notes (no model needed).\n"
                "- Suggestions appear faded: tap or Tab takes one, Add or Enter adds them, Drop or Escape drops them.\n"
                "## Export\n- Export as OPML, FreeMind, XMind, Markdown, Mermaid, text or a picture.\n"
                "- Or write it as a document with the Board menu's Write map as a document: branches become headings.\n"
                "- One branch alone: a topic's Export menu, Copy this branch as an outline (Markdown, ready to paste) or Export this branch… (a picture or PDF of it).\n"
                "- With a map open, the command palette ({keys:palette}) lists the map's commands: add, rename, fold, focus, tidy, layout, look, numbering, present and export."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "documents-controls",
            "keywords": (
                "outline",
                "split view",
                "live view",
                "source view",
                "read view",
                "suggest changes",
                "suggestion mode",
                "track changes",
                "tracked changes",
                "read aloud",
                "accessibility check",
                "grammar",
                "word goal",
                "typewriter",
                "focus mode",
                "find and replace",
                "replace all",
                "docx",
                "word document",
                "microsoft word",
                "find in every document",
            ),
            "body": (
                "Keys for writing in a document.\n"
                "## Start and find commands\n- {keys:newDocument} starts a document. In one, ? shows the commands that have keys.\n"
                "- {keys:palette} lists every command. On selected text it links to anything you keep, or an address.\n"
                "## Format and structure\n- {keys:save} saves. Ctrl+B is bold, Ctrl+I italic, Ctrl+U underline, Ctrl+E inline code, Ctrl+Shift+S strike through.\n"
                "- Ctrl+1, Ctrl+2, Ctrl+3 or Ctrl+Alt+1 to 6 make headings. Ctrl+Shift+8, Ctrl+Shift+7 and Ctrl+Shift+9 make bulleted, numbered and task lists.\n"
                "- Ctrl+; , Ctrl+Shift+; , Ctrl+' , Alt+= and Ctrl+Shift+' open emoji, icon, symbol, equation and calculator.\n"
                "- Tab and Shift+Tab indent and outdent, and Esc then Tab leaves the editor. Alt+Up and Alt+Down move the block.\n"
                "- Ctrl+/ comments the selection (Enter ends the remark). Ctrl+Alt+E adds a footnote.\n"
                "- Typing / opens the blocks menu. Cite: see Citing sources.\n"
                "## Find and move around\n- Ctrl+F finds and Ctrl+H (Mac: Cmd+Option+F) replaces. F3 or Ctrl+G next, Shift+Enter previous.\n"
                "- Ctrl+Alt+G goes to a line, and Ctrl+Shift+F finds in every document.\n"
                "- The sidebar's Outline lists the headings, and they fold.\n"
                "## Views and focus\n- In Edit, Live shows formatting as you type, Source shows Markdown, Split adds a preview and Plain is text only. Read is the other view.\n"
                "- Focus mode (F11, the corners button, or the ⋯ menu on a phone) hides all but the page.\n"
                "- Its bar has the title, save state, Sidebar and Exit.\n"
                "- The Formatting button, Ctrl+Shift+X or More menu, Show formatting toolbar, shows or hides the toolbar.\n"
                "## Tables, copy and paste\n- In a Live table the arrows keep the column, Enter goes down, Ctrl+Enter leaves the table, and pasted sheet rows fill cells.\n"
                "- Right-click a cell for the table's menu (move, sort, filter, sum, select); the grips on its edges select, drag and add rows and columns.\n"
                "- Pasting from the web or Word keeps headings, bold, italics, lists and links; Ctrl+Shift+V pastes plain text.\n"
                "- With nothing selected, Ctrl+C and Ctrl+X copy and cut the whole line, and pasting it puts it above your line."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "documents-list-styles",
            "keywords": (
                "list style",
                "list styles",
                "bullet style",
                "dot points",
                "numbered list style",
                "roman numerals",
                "lettered list",
                "hash tag",
                "tag completion",
            ),
            "body": (
                "The arrow beside the List and Numbered buttons picks the style: dots, circles, squares or dashes, and 1., 1), a. or i.\n"
                "## Lists\n- The marker is kept in the text, so every view, every export and a Word file, out and back, keeps it.\n"
                "- Enter at the end of an a., i. or dash item starts the next one.\n"
                "- Tab on a numbered item nests it (1., a., i.).\n"
                "- A bullet pasted from elsewhere becomes a list item.\n"
                "## Tags\n- In a markdown document, typing # and a letter offers the tags you have used.\n"
                "- In Read a #tag is a chip: press it to find the documents that have it."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "documents-replace",
            "keywords": (
                "replace in every document",
                "replace across documents",
                "replace all documents",
                "replace in all documents",
                "find and replace everywhere",
                "bulk replace", "go to heading",
            ),
            "body": (
                "Replace in every document (the document's ⋯ menu or {keys:palette}) changes a word across all your documents.\n"
                "## Across documents\n- Type what to find, and the list shows every document that has it, with the first match in its line.\n"
                "- Untick a document to leave it out.\n"
                "- When more than one document would change, the first press of Replace all asks and the second does it.\n"
                "- The toast's Undo takes every document back at once.\n"
                "- A regular expression with a mistake says so before anything runs.\n"
                "## Find in one document\n- The find panel (Ctrl+F) floats at the editor's top right and moves no text. The arrow opens Replace.\n"
                "- The magnifier opens it too, as does Find and replace in the ⋯ menu on a phone.\n"
                "- Every match is marked. Enter, F3 or Ctrl+G goes to the next, and Shift+Enter or Ctrl+Shift+G to the previous.\n"
                "- Paste several lines to find them together. In either box Ctrl+Enter starts a new line.\n"
                "- Replace all is one undo step, and Esc closes the panel.\n"
                "- In a note's edit box Ctrl+F finds in that note, even from a writing check's menu.\n"
                "## Find options\n- The panel's ... menu turns Match case, Whole word and Regular expression on and off.\n"
                "- While Replace is open, the same menu has Keep case (found Cat or CAT is written as Dog or DOG).\n"
                "- In selection, in that menu, makes Replace and Replace all touch only the text selected when you pressed it.\n"
                "- Find in all documents and Replace in all documents are there too, and open these with your words and options.\n"
                "## Headings\n- Go to a heading ({keys:palette}) lists the headings: type a few letters, press Enter."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "spelling-check",
            "keywords": (
                "why is uni flagged",
                "wrong spelling suggestion",
                "bad spelling suggestions",
                "word keeps getting underlined",
                "add to dictionary",
                "my own words",
                "slang flagged",
                "spelling dialect",
                "australian spelling",
            ),
            "body": (
                "Spelling gets a second opinion on this computer.\n"
                "## What gets flagged\n- A word is not flagged when an Australian or British dictionary knows it.\n"
                "- Nor is a word your own notes use twice or more. A private note never counts.\n"
                "- A suggestion that would change more than a third of a short word is not offered. The rest come commonest word first.\n"
                "- Settings, General, Writing and the dictionary dialog can turn off whole groups of grammar suggestions, under Kinds of suggestion.\n"
                "- Those groups are style and readability, punctuation, capital letters and word choice. Spelling and repeated words stay on.\n"
                "## Your dictionary\n- \"Add to dictionary\" sits beside \"Ignore this one\" in a note box and in a document, and keeps the word in your notebook.\n"
                "- Added words are stored with your notebook, so they survive {name:refreshFiles} and match in every window and tab.\n"
                "- Import takes a .txt file with one word per line and adds to the list. It never removes a word.\n"
                "- The spelling preference (Settings, General, Writing; or the document dictionary dialog) starts as this computer's language.\n"
                "- Autocorrect in a document is set per document, in the editor's ⋯ menu.\n"
                "- In notes, chat and titles, autocorrect is one switch in Settings, General, Writing."
            ),
            "badge": {"label": "Documents", "tab": "documents"},
        },
        {
            "id": "live-view-marks",
            "keywords": (
                "markdown marks",
                "formatting marks",
                "asterisks showing",
                "markdown shows when i click",
                "live preview",
                "show the markdown",
                "hide the markdown",
                "like obsidian",
            ),
            "body": (
                "In a document's Live view (and a note's edit box), markdown shows only where you are working.\n"
                "## When marks show\n- A formatted phrase shows its markdown only while the cursor is in it or next to it. The rest of the line stays rendered.\n"
                "- That covers bold, italic, code, strike through, highlight, colour, superscript, subscript, underline, links, wiki links and equations.\n"
                "- With several cursors or selections, each one counts.\n"
                "- A heading, list or quote shows its mark while the cursor is on its line, and a code block while the cursor is in it.\n"
                "- Source view shows all of it, properties too: in Live, the caret stops at the words.\n"
                "- A line written right to left (Arabic, Hebrew) reads from the right.\n"
                "## Code and links\n- A code block that names a language (python, js, html, css, sql and more) is coloured as that language.\n"
                "- It indents, closes brackets and suggests words as that language does. Typing a name after the opening fence lists the languages.\n"
                "- The block's corner shows its title (title=\"fit.py\" on the fence) or language; press it to pick another language.\n"
                "- Ctrl+click (Command on a Mac) opens a link, and holding the key thickens its underline.\n"
                "- Hover or tap a code block for Copy, which copies the code without the fences."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "documents-paste",
            "keywords": (
                "paste special",
                "paste options",
                "paste as",
                "paste as plain text",
                "paste as table",
                "paste as code",
                "paste as quote",
                "paste link",
                "paste checklist",
                "match surrounding",
                "keep formatting",
                "text only",
            ),
            "body": (
                "A Paste options chip appears at the cursor after a paste that was converted.\n"
                "## The chip\n- That means a web page or Word copy turned to Markdown, several lines, a spreadsheet's rows or a web address.\n"
                "- Press Ctrl, then a letter or the arrows and Enter: Keep formatting, Text only, Match surrounding, or read the same text as a table, checklist, quote or code block.\n"
                "- One Ctrl+Z undoes the choice; Esc or typing closes the chip.\n"
                "## Paste special\n- Paste special, in the document menu and the palette (F1), pastes on purpose as plain text or Markdown source.\n"
                "- It can also match the surrounding text, or make a code block (language guessed), quote, table, link or checklist.\n"
                "- A web address pasted over selected words makes a link.\n"
                "- If the browser will not let the app read the clipboard, Paste special applies to your next Ctrl+V.\n"
                "- Right-click in the text for the same choices under Paste as, beside Cut, Copy, Paste, Turn into and Select all (hold on a phone).\n"
                "- Shift+right-click opens the browser's own menu, with its spelling suggestions."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "documents-comments",
            "keywords": (
                "document comments",
                "remark",
                "remarks",
                "reply to a remark",
                "edit a reply",
                "delete a reply",
                "resolve a remark",
                "resolved remarks",
                "reopen a remark",
                "comment thread in a document",
                "who wrote a comment",
            ),
            "body": (
                "Select words and choose Style, Comment, and type the remark: the words are highlighted and it follows them.\n"
                "## Comment and reply\n- The remark is kept in the text as ==words== %%the remark%%, so it opens anywhere else the same.\n"
                "- The sidebar's Outline lists every remark with its words, who wrote it (your name from Settings, Profile) and when.\n"
                "- Reply on a row adds a line under it; Enter posts, Esc cancels.\n"
                "- A reply has a pencil to reword it and a bin to delete it (Undo brings it back).\n"
                "- The paperclip in a reply attaches a bookmark, note, document or board.\n"
                "## Resolve\n- A resolved remark can still be replied to.\n"
                "- Resolve takes the remark out of the text and keeps the thread. Show resolved lists it.\n"
                "- Reopen puts the remark back on its words, and so does Ctrl+Z right after a resolve.\n"
                "- Replies and bylines are saved with the document but not in the text, so a download shows each remark as a footnote only."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "documents-turn-into",
            "keywords": (
                "turn into",
                "turn a block into",
                "change a paragraph to a heading",
                "convert block",
                "paragraph to heading",
                "paragraph to list",
                "make this a quote",
                "make this a callout",
                "make this a to-do",
            ),
            "body": (
                "Turn into changes the block at the cursor, or every line you have selected.\n"
                "## Change a block\n- It makes a paragraph, heading 1 to 3, bulleted, numbered or to-do list, quote, callout or code block.\n"
                "- The old marker comes off first.\n"
                "- Select text and press Turn into. It comes first on a document's selection bar and is a button on a note's formatting bar.\n"
                "- Or press Turn into on a phone's formatting bar, or choose it in the palette ({keys:palette}).\n"
                "## Undo and limits\n- One Ctrl+Z puts the block back.\n"
                "- With the cursor inside a code block, nothing changes.\n"
                "- The / menu's Edit group tightens or summarises the selected words and continues a list, with no model; Ctrl+Z puts the original back."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "documents-to-note",
            "keywords": (
                "selection to a note",
                "new note from selection",
                "add to note",
                "append to a note",
                "turn a selection into a note",
                "highlight text and make a note",
                "send text to a note",
            ),
            "body": (
                "Select text in a document or a code file and choose New note from selection, or Add to note to append it to an existing note.\n"
                "- Both are on the selection bar (the note button, beside Comment) and in the right-click menu.\n"
                "- The text lands as a quote, or as a code block in a code file, with a From [[Title]] line under it that links back to the document.\n"
                "- Undo on the notice, or {keys:undo}, takes it back."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "documents-agent-edit",
            "keywords": (
                "atlas edits my document",
                "agent changed my document",
                "accept atlas's change",
                "reject atlas's change",
                "suggested edit in the document",
                "review atlas's edit",
                "add text to a document from chat",
                "replace words in a document from chat",
            ),
            "body": (
                "When Atlas wants to change the document you have open, the change is marked in the editor and on its card in the chat.\n"
                "## Decide\n- Lines it would remove are struck through, and lines it would add are underlined under them.\n"
                "- Each change has Accept and Reject, and the bar over the page has Accept all and Reject all.\n"
                "- The editor waits while you decide.\n"
                "- The last decision saves the changes you accepted, as Allow on the card does. Rejecting all saves nothing.\n"
                "- Undo puts the text back.\n"
                "## Without a model\n- Chat edits a document too: say \"add Check the tide tables to the Harbor report document\".\n"
                "- It makes one from notes: say \"make a document from my notes about Porto\". Each note becomes a section with a link back, and the notes stay as they are.\n"
                "- Or \"replace 400 euros with 450 euros in the Harbor report document\".\n"
                "- Or \"rename the document Trip plan to Rome trip\". A card then waits for Confirm."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "documents-features",
            "keywords": (
                "history of a document",
                "word goal",
                "typewriter",
                "footnote",
                "footnotes",
                "page break",
                "newpage",
                "docx",
                "word document",
                "microsoft word",
                "extract notes",
                "ai edit",
                "serif",
                "full width",
                "document statistics",
                "reading ease",
                "change case",
                "sort lines",
                "number headings",
                "insert date",
                "copy as formatted text",
                "text size",
                "line spacing",
            ),
            "body": (
                "A document has statistics, commands, checks and exports.\n"
                "## Page and commands\n- Press the counts in the status bar for Document statistics (words, sentences, reading and speaking time, reading ease, the words you lean on).\n"
                "- The command palette (F1) changes the selection's case, sorts its lines, drops duplicates, or numbers headings (1, 1.1).\n"
                "- It also inserts the date or time, and copies the page or selection as formatted text for Word or email.\n"
                "- Text size (Ctrl+wheel or +/-/0) and spacing: document menu; drag the page edge for width.\n"
                "## The document menus\n- The menus hold History, Connections, Extract notes, AI edit, a word goal (While you write) and typewriter scrolling.\n"
                "- They also hold dim all but this paragraph, serif for reading and full width.\n"
                "- With no model connected, AI edit says why when pressed and offers Connect a model.\n"
                "- Footnotes show as numbered notes at the foot in Read view, print and the HTML download.\n"
                "- A page break starts a new printed or PDF page. Use the / menu's Page break, or \\newpage on its own line.\n"
                "## Writing checks\n- Spelling uses your own dictionary, and grammar is checked on this computer.\n"
                "- An accessibility check flags a skipped heading level, an image with no description, or link text like \"click here\".\n"
                "- Suggest changes makes tracked changes, accepted or rejected one at a time or all at once.\n"
                "- There is also Read aloud (Esc stops), autocorrect and word suggestions (Tab accepts).\n"
                "## Word and other files\n- Download as Word, in the ⋯ menu, saves a .docx in one press. It keeps headings, emphasis, links, lists, tables, code, pictures, task boxes and [TOC].\n"
                "- Footnotes, formulas, diagrams, callouts, columns and suggested changes export as Word's own or as pictures.\n"
                "- A .docx added in the Library is read with headings, lists, tables, code, pictures and tracked changes as suggestions.\n"
                "- Other downloads are .md, .html, a .zip with images, and print or save as PDF."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        #: L-documents-2: its own entry, the documents entry is at the reply cap.
        {
            "id": "writing-streak",
            "keywords": ("daily goal", "daily word goal", "writing streak", "streak", "words today"),
            "body": (
                "Right-click the counts in a document's status bar (or press the menu key on them) for the daily word goal.\n"
                "## Set a goal\n- Choose 250, 500, 1,000 or 2,000 words, or none.\n"
                "- The bar then adds how far today is, such as 120 of 500 today.\n"
                "- Only words you add to a text document count, a paste does not, and the tally starts again each day.\n"
                "- A day that reaches the goal adds to your streak; a missed day starts it again from one.\n"
                "## Streak\n- The menu's first row says today's words and the streak.\n"
                "- It is counted on this device only.\n"
                "- One document's own word goal is separate: its ⋯ menu, While you write, Word goal. Once set, it shows beside the counts."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        #: INBOX 486, the owner on a callout: "I have no clue how to use these
        #: things". Its own entry: the documents entry is at the reply cap.
        {
            "id": "callouts",
            "keywords": (
                "callout",
                "callouts",
                "change the kind",
                "note box",
                "warning box",
                "tip box",
                "admonition",
                "collapsible callout",
            ),
            "body": (
                "Callouts: type / in a document or a note and pick Note, Tip, Warning or another kind.\n"
                "## Edit a callout\n- The box is tinted by its kind and its icon names it; press the icon to change the kind or to make the box fold.\n"
                "- A box or toggle that folds has an arrow by its title: press it to fold what is inside and to open it again.\n"
                "- The first line, after the icon, is the title. The lines under it are the body, and an empty body says what goes there.\n"
                "- Source view shows the markdown: > [!tip] Title.\n"
                "## Folds written as HTML\n- A fold pasted as HTML, <details> with a <summary>, opens and closes as a toggle in Read, notes and Chat."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "graph-controls",
            "keywords": (
                "similarity",
                "strength slider",
                "gravity",
                "spread",
                "saved view",
                "save a view",
                "graph view",
                "graph options",
                "display options",
                "trace",
                "unpin a node",
                "pin a node",
                "pin on the graph",
                "pin a note on the graph",
                "cluster glow",
                "label background",
                "entities",
                "hide unlinked",
                "minimap",
                "export as png",
                "lasso",
                "zoom",
                "pan",
                "link reason",
                "why linked",
                "connection",
            ),
            "body": (
                "Keys, dragging, selecting and Options on the graph.\n"
                "## Keys\n- Press the map. Arrow keys move between notes, N steps to the next connected note, Enter opens one, Shift+F10 its menu.\n"
                "- Plus and minus zoom, 0 fits the whole map (Ctrl too), Shift and the arrows pan, and Esc leaves.\n"
                "## Mouse\n- Drag a note to move it; double-click pins it, again frees.\n"
                "- Hold Alt and drop one note onto another to link them. Double-click empty space to add a note.\n"
                "- Private on that form seals the note, and ? says more.\n"
                "- Hover a note for its dates, links and properties. Move onto the card to use it; Esc hides it.\n"
                "## Lines and legend\n- Press a line for what it is, its reason, how sure and its two notes.\n"
                "- Point at a note: a dot marks its links that have a reason. A link also has Edit reason, Two-way and Remove.\n"
                "- Press a legend colour to hide that category.\n"
                "- Shift and drag on empty map boxes notes. The selection bar can Pin, Unpin, Tag or Link together.\n"
                "- It also does Link to one, Unlink (all undoable) and Mind map, built from their links.\n"
                "## Layout and Options\n- Layout, in the bar: Web, Tree, Radial, Arc, Map of meaning, Treemap, Tessellation (Cells or Hexes), Matrix, Timeline, Subway, or a 3D scene.\n"
                "- View, in Options, has Lines (Main lines or All lines), Shape (Organic, Clusters or Galaxy; Web only, dimmed elsewhere), Skin, Colour, Size and Match strength.\n"
                "- Legend hides the key.\n"
                "## The other sections\n- Show has Similar notes, People and places, Documents, Boards, Tags, Attachments, Goals, Reminders, Bookmarks, Recordings, Unwritten links and Hide unlinked.\n"
                "- Filter has a time slider you can play, and Groups paint notes matching some words one colour.\n"
                "- Display has Labels, Label backgrounds, Curved links, Cluster glow, Arrows, Fit on view change and the minimap.\n"
                "- Physics has Reshuffle layout, Gravity, Spread, Tidy spacing, Link force, Length by similarity and Group by category.\n"
                "- Reset restores all of these, keeping groups and saved views.\n"
                "- Saved views keep the layout, filters and position under a name."
            ),
            "badge": {"label": "Graph", "tab": "graph"},
        },
        #: GRAPH_PLAN 514, Obsidian's graph parity: its own entry, since
        #: graph-controls is near the reply cap.
        {
            "id": "graph-display",
            "keywords": (
                "local graph",
                "focus depth",
                "depth",
                "incoming",
                "outgoing",
                "neighbour links",
                "tags as nodes",
                "unwritten link",
                "unresolved link",
                "ghost node",
                "attachments on the graph",
                "arrows",
                "text fade",
                "link thickness",
                "link force",
                "label background",
                "topic",
                "topics",
                "subjects",
                "outline",
                "colour by topic",
                "rename a topic",
                "merge topics",
                "list my topics",
                "drag a topic",
                "move a topic",
                "topic chip",
                "filter links",
                "kind of link",
                "hide links",
                "property chips",
                "note type",
                "colour by type",
            ),
            "body": (
                "The finer switches in the graph's Options.\n"
                "## Show and Display\n- Show adds Tags (a dot per tag), Attachments (a dot per file or picture) and Unwritten links.\n"
                "- Goals, Reminders, Bookmarks and Recordings add those joined to the map. Press one to open it.\n"
                "- An unwritten link is a faint dot for a [[name]] that no note is called. Pressing it writes that note, linked.\n"
                "- Display holds Labels, Show details on hover (Esc hides it), Label backgrounds (off at first) and Curved links.\n"
                "- It also has Cluster glow, Arrows (off at first), Fit on view change, Text fade and Link thickness.\n"
                "- Arrows put a spark on each link. Pointing at a note sends one, unless motion is reduced.\n"
                "- Physics adds Link force, Length by similarity and Group by category.\n"
                "## Focus mode\n- In focus mode a Focus section sets Depth (1 to 5 links) and Incoming, Outgoing and Neighbour links.\n"
                "- The Local map beside a note has the same four under Options.\n"
                "## Topics\n- Colour: Topic outlines each subject inside a cluster, named by the tag, person or word its notes share most.\n"
                "- A topic's legend entry finds its notes and opens its card. Summarise asks your local model for one sentence.\n"
                "- With no model it is Summary (no AI).\n"
                "- File as a category files its notes under one category. The pencil renames it, and the arrow restores it.\n"
                "- The card's dots hold Merge with and Remove topic, and the legend's Reset topic edits undoes both.\n"
                "- Drag a topic's name to move all its notes together. They stay put until Unpin all.\n"
                "- Double-click the name to rename, or press it for its card.\n"
                "- A note's card and its panel show its topic; pressing it opens the graph on that topic.\n"
                "## Filter and colour\n- Filter has a chip per kind of link (press to take those off) and per property value (press to light them).\n"
                "- Colour: Note type paints each note its type's colour. Person, Project, Meeting, Book and Place are built in.\n"
                "- On a traced path arrows show the way, pressing a dashed route reads it, and +2 on a step means two more reasons."
            ),
            "badge": {"label": "Graph", "tab": "graph"},
        },
        #: INBOX 1400 (the controls "aren't really easy to understand"): its own entry, for the reply budget.
        {
            "id": "graph-options-help",
            "keywords": (
                "what does gravity do",
                "what does spread do",
                "what do the options do",
                "options panel",
                "question mark",
                "what is physics",
                "what is minimap",
                "what does filter do",
                "what is groups",
                "time slider",
                "play through time",
                "tidy spacing",
                "dots on lines",
                "dots overlap lines",
            ),
            "body": (
                "Every section of the graph's Options has a ? beside its name, saying what each control does.\n"
                "- The sections are View, Show, Filter, Groups, Display and Physics.\n"
                "## Physics\n- Physics shapes the Web layout; Gravity and Spread shape Tree and Radial, and Spread the Arc.\n"
                "- Its Tidy spacing (off by default) keeps dots off the lines but a large notebook settles more slowly.\n"
                "- In Tree a solid line files a note and a dashed one runs to a reply.\n"
                "## The panel\n- All but View fold away. Time is under Filter, the Minimap under Display and Unpin all in the ⋯ menu.\n"
                "- Reset to defaults puts them all back.\n"
                "- The panel floats: opening or closing it never moves the map."
            ),
            "badge": {"label": "Graph", "tab": "graph"},
        },
        #: L-graph-56, 57, 59, 62: its own entry, since graph-controls sits at the reply cap.
        {
            "id": "graph-map-keys",
            "keywords": (
                "save a note on the map",
                "ctrl+s on the map",
                "ctrl+enter on the map",
                "new note form lost my text",
                "reset graph shape",
                "what a saved view keeps",
                "right-click the map",
                "select all notes on the map",
            ),
            "body": (
                "On the map, Ctrl+S or Ctrl+Enter saves the New note form and an open note.\n"
                "- Atlas files a new note in the background, and a #tag in its text is kept. Private seals that one note, and ? says more.\n"
                "- Esc or a click outside asks before typed text is thrown away.\n"
                "## Views and Reset\n- Reset to defaults puts the Shape back too.\n"
                "- A saved view keeps every option in the panel, the groups, the pan and zoom and where each note sits.\n"
                "- That includes layout, Shape, colour, size, physics, the switches, the time filter and the minimap.\n"
                "## Menu and search\n- Right-click empty map for New note here, Fit to screen, Select all and Paste as a note.\n"
                "- Search beside the map shows which match Enter is on (2 of 4) and says when the legend, a group or the time slider hid some."
            ),
            "badge": {"label": "Graph", "tab": "graph"},
        },
        #: L-graph-1 and L-graph-2: its own entry, since graph-controls and
        #: graph-display both sit at the reply budget.
        {
            "id": "graph-draft-map",
            "keywords": (
                "compose into a draft",
                "draft from notes",
                "notes into a document",
                "cluster to document",
                "map of meaning",
                "map of my notes",
                "notes by meaning",
                "projection",
                "similar notes reason",
            ),
            "body": (
                "Draft a document from notes, or lay them out by meaning.\n"
                "## Draft from notes\n- Select notes, open the selection bar's ⋯ menu on the Graph and choose Compose into a draft.\n"
                "- One document opens with a section per note, oldest first, and a line naming the notes it came from.\n"
                "- The notes stay as they are, private notes are left out, and no AI is needed.\n"
                "## Map of meaning\n- Layout, Map of meaning places notes by meaning: closer is more alike.\n"
                "- Groups are named, and faint lines join near notes.\n"
                "- With no search model it uses shared words.\n"
                "- In Similar notes, hover a note to see why it is offered: a shared tag, name or week, else similar in meaning."
            ),
            "badge": {"label": "Graph", "tab": "graph"},
        },
        #: GRAPH_PLAN KG4: note properties and note types.
        {
            "id": "properties",
            "keywords": (
                "property",
                "properties",
                "frontmatter",
                "yaml",
                "note type",
                "note types",
                "fields",
                "field",
                "status",
                "metadata",
                "query",
                "live query",
                "type:",
                "prop:",
                "table view",
                "rollup",
                "rollups",
                "roll up",
                "custom metadata",
                "find by property",
                "document cover",
                "document icon",
                "page cover",
            ),
            "body": (
                "A note can carry properties (status: open, owner: Priya) at the top of its text. They sit between two --- lines as Obsidian writes them, so imports and exports keep them.\n"
                "## See and edit\n- They show as a small table under the title, where pressing a value finds every note with it.\n"
                "- A note's panel on the graph shows them too, with Add property under them. Pressing a value there lights those notes on the map.\n"
                "- A note's ⋯, Manage has Properties: add, change or remove one, or pick a Type. Save rewrites only those lines.\n"
                "## Note types\n- Note types in the command palette makes a kind of note, such as Meeting with attendees and date.\n"
                "- Fields are text, a number, a date, a list, yes/no or Another note (the magnifier searches for it).\n"
                "- A type's New note starts with its fields.\n"
                "- A document with type: Meeting shows the type's unwritten fields as empty rows.\n"
                "- Its Add icon and Add cover set an emoji or icon and a colour band, kept as icon: and cover: lines.\n"
                "- A lang property such as fr turns the spelling check off for a document, because only the English list is installed.\n"
                "## Filter and table\n- The notes filter reads status:open, type:meeting, prop:status=open, prop:effort>2, links:[[Kiln plan]] and rel:supports.\n"
                "- It also reads entity:\"Sam Lee\". Put a minus before any to leave those out.\n"
                "- Quote a value with a space, as in prop:status=\"in progress\".\n"
                "- A bar over the list shows the same notes as a Table with their properties, or lit on the graph. Sort lists each property too.\n"
                "- The table's last row rolls up each column: Count, Sum, Min and Max, or Earliest and Latest for dates.\n"
                "- On the graph, View, Colour, Note type paints each note by its type.\n"
                "- A type's ⋯ in Note types has Colour, and Icon puts an emoji or icon beside its name."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        #: GRAPH_PLAN KG5: the entity layer, its page and its list.
        {
            "id": "entities",
            "keywords": (
                "entity",
                "entities",
                "people",
                "person",
                "people and things",
                "place",
                "places",
                "organisation",
                "who is",
                "other names",
                "also called",
                "nickname",
                "alias",
                "aliases",
                "merge names",
                "named together",
                "person page",
                "project page",
                "everything about",
                "room",
                "gather everything",
                "open items",
                "claims",
                "what changed about",
                "found by",
            ),
            "body": (
                "One page gathers everything about a person, project, place or thing. It needs no model.\n"
                "## Open a page\n- Open Find and type any name your notes use: Everything about it opens its page. People and things lists them all.\n"
                "- Or select a name in a note, then its ⋯, Everything about this.\n"
                "- Show, People and places on the Graph draws them: press one. A name under a note's Connections opens its page too.\n"
                "## On the page\n- New since lists what was added or changed since you last opened it.\n"
                "- Open items holds unticked tasks and reminders, soonest first; a person's page keeps those naming them. Tick one; Done lately unticks it.\n"
                "- Promises and Questions are the open ones that say it. Mentioned in is every note that does.\n"
                "- A person's one-word name counts written with its capital. When somebody else kept here has that word too, only @ mentions and full names count.\n"
                "- Beside them: its people, documents, boards, recordings, goals, bookmarks, what it is named with, linked notes and dates.\n"
                "- Claims, What changed and Timeline are folded: press Show.\n"
                "- When a model found the name, the line under it says which, and when.\n"
                "- Private notes are never on it. A part with nothing in it is left out.\n"
                "## Work on it\n- Add a note about it in the line at the top, or press Ask about this.\n"
                "- In Ask, \"What do I still need for\" and its name lists its open items.\n"
                "- Also called lists its other names: Add a name, or its × to remove one.\n"
                "## Rename, merge, mention\n- The ⋯ sets the Kind, Renames it or Merges it into another, moving every mention.\n"
                "- Undo in the toast, or {keys:undo}, splits the two back as they were.\n"
                "- Suggestions, Names offers the merges that look right (\"Sam\" and \"Sam Lee\").\n"
                "- Type @ before a name anywhere you write to pick a contact, or a person your notes name; the last row makes them a contact."
            ),
            "badge": {"label": "Graph", "tab": "graph"},
        },
        {
            "id": "chat-controls",
            "keywords": (
                "fork",
                "compress",
                "regenerate",
                "plan first",
                "attach a note",
                "checklist",
                "heads up",
                "attach panel",
                "attach a picture",
                "export the chat",
                "stop the answer",
                "stop an answer",
                "source mark",
                "numbers in an answer",
                "numbered",
                "citation number",
                "footnote",
                "evidence",
                "show the evidence",
                "square brackets",
                "note name in an answer",
                "supported",
                "unsupported",
                "from your notes",
                "why this source",
                "queue",
                "queued message",
            ),
            "body": (
                "Enter sends your message, and Shift+Enter starts a new line.\n"
                "## Keys\n- Escape or {keys:stopAI} stops the answer. What was written stays, with a Continue button.\n"
                "- If you stop it before a word, Try again shows.\n"
                "- {keys:newChat} starts a new chat; a message sent mid-answer queues above the box (Edit, Remove).\n"
                "- {keys:agentMode} turns agent mode on or off; {keys:attachNote} clips a note to your next question.\n"
                "- {keys:askAgent} opens the same agent over any tab; its menu's Open in chat brings it here.\n"
                "- {keys:editorMenu} away from any writing opens it with the command list.\n"
                "## Attach and commands\n- Type / for the chat menu: attach or upload, Web search, Plan first, Skills, Commands, Agent or Ask mode.\n"
                "- Attach under the box opens Upload a file and a searchable tab per kind. More holds goals, reminders, contacts, recordings, bookmarks.\n"
                "- Arrows move, Space or Enter ticks; Enter in the search box is Done.\n"
                "- Text over {limit:question_max_words} characters stays in the box.\n"
                "## Messages and header\n- Each message's menu can copy it, edit your question, regenerate from here, save as note or read aloud.\n"
                "- The header names the model (press to switch) and shows how much of its reading room is used.\n"
                "- Sources beside the chat (more menu) shows what else was read.\n"
                "- Its ⋯ menu forks the chat, compresses earlier messages or exports Markdown.\n"
                "## Check an answer\n- The numbered marks in an answer are its sources. Hover or focus one to preview its note.\n"
                "- A press keeps the preview open. Open note reads it beside the answer, at the words it used; Back closes it.\n"
                "- The preview shows the passage, full or partial support, and bars: Words it shares, Meaning, Links.\n"
                "- The notes used stand beside or under it, each with its quoted line.\n"
                "- Press a sentence (or arrows, Enter) to light its line; Escape lets go.\n"
                "- The foot line counts sentences with no source.\n"
                "- When an agent answer takes more than one step, a line above counts them; press it for details.\n"
                "- A number or name found in nothing it read gets a heads-up, so check it; one made up about you is taken out."
            ),
            "badge": {"label": "Chat", "tab": "chat"},
        },
        {
            "id": "chat-context",
            "keywords": (
                "context window", "context pill", "oldest messages", "oldest exchanges", "long chat",
                "model forgot", "documents about", "boards from", "files named", "forget the start", "forgets earlier", "forgot earlier", "did not see", "no longer fit", "too long to fit",
            ),
            "body": (
                "The context pill in the chat header shows how full the model's window is; press it for what fills it.\n"
                "## When it fills\n- In a long chat the oldest exchanges are left out of what the model reads.\n"
                "- A line under the reply says how many.\n"
                "- A message too long for the window loses its middle, and the line says so.\n"
                "- Compress in the header's ⋯ menu summarises earlier messages, so the gist stays in view.\n"
                "- A new chat ({keys:newChat}) starts empty.\n"
                "## Ask about other things\n- Ask about your other things the same way as notes: documents about the harbor, boards from June, files named invoice, which documents mention the quay."
            ),
            "badge": {"label": "Chat", "tab": "chat"},
        },
        {
            "id": "notes-controls",
            "keywords": (
                "search syntax",
                "search operator",
                "filter syntax",
                "is:favourite",
                "tag:",
                "cat:",
                "exact phrase",
                "select several",
                "batch",
                "move several",
                "several notes",
                "multiple notes",
                "bulk",
                "notes filter",
                "filter notes",
                "blocks menu",
                "slash menu",
                "several notes at once",
                "filter by date",
                "is:draft",
                "title:",
                "before:",
            ),
            "body": (
                "Keys, filters and picking several notes on the Notes tab.\n"
                "## Writing in Capture\n- In Capture a thought, Ctrl+Enter saves.\n"
                "- Live, Source and Read change how the box shows. Live is by default.\n"
                "- / or {keys:editorMenu} opens the blocks menu, with your goals, meetings and files.\n"
                "- {keys:inlineAi} asks Atlas to write at the cursor, and selected text shows an actions menu ({keys:selectionActions}).\n"
                "## Keys in the list\n- Anywhere: {keys:newNote} new note, {keys:todaysNote} today's note, {keys:recordMeeting} record a meeting.\n"
                "- In the list, Up and Down move note to note and Tab walks that note's buttons.\n"
                "## Filter the list\n- The filter box takes an exact \"quoted phrase\" and typed filters such as tag:work, with no AI.\n"
                "- is:review lists filings to check: those marked Check this, and notes left in Uncategorised.\n"
                "- Each has Accept, Refile and Split, and the dashboard's Categories widget counts them.\n"
                "- before: leaves its own day out unless Settings, Search and index, Search boxes counts it.\n"
                "## Select several\n- Select ticks notes to move, tag or delete together, and Select all ticks the whole page.\n"
                "- The selection bar's Tags adds or removes tags on all of them: press Tags and type them.\n"
                "- Its ... menu adds to Favourites, archives, publishes drafts, sets properties, moves space or exports Markdown, undoably.\n"
                "- In Agent mode, Atlas moves chosen notes to a category or space once you confirm. Undo puts them back.\n"
                "- Editing a note shows its words and reading time beside Save."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "library-controls",
            "keywords": ("sub-tab", "subtab", "sort the library", "select all", "boards and maps", "rate a picture", "flag a picture", "date taken"),
            "body": (
                "Sorting, ticking and adding in the Library.\n"
                "## Sub-tabs and sorting\n- The sub-tabs are plain words with a line under the current one. All holds everything you have made.\n"
                "- The others are Documents, Boards & maps, Images, Files, Skills, Bookmarks and Contents.\n"
                "- Search, sort newest, oldest, A to Z or biggest first, and set how many show per page.\n"
                "- In Documents, a row shows the title, opening words, length and when it changed. A card shows the first page or picture.\n"
                "- The property menu narrows Documents by a front matter value.\n"
                "## Tick several\n- Tick a card's box for a bar with Select all, Open, Restore (binned), Delete and Done.\n"
                "- More (tags, category or a property for the notes ticked) is there, with one Undo.\n"
                "- Documents and the gallery have bars of their own with the same More menu.\n"
                "## Add things\n- New and Create use the words in the search box as the name.\n- Boards & maps has New (a whiteboard, a mind map, a template or a file), Map from notes and Import outline. Images takes uploads.\n"
                "- Documents' more menu has Import a file and New diagram.\n"
                "- Create's picker saves a note typed in its top field on Enter, and Undo takes it back.\n"
                "- A picture's date taken and place show under it in the viewer, from the details saved in the file.\n"
                "- A card's menu rates it 0 to 5 stars or flags it. A filter shows only those, and sort can use it."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "timeline-controls",
            "keywords": (
                "time bucket",
                "feed view",
                "table view",
                "calendar view",
                "year view",
                "month view",
                "week view",
                "reschedule",
                "jump to today",
                "density strip",
                "group by", "same name", "written again", "next one", "earlier ones", "how often do i write",
            ),
            "body": (
                "The calendar, the filters and the keys on the Timeline.\n"
                "## Views\n- Feed shows newest first, the date before each title. Table shows every column, sortable.\n"
                "- Calendar shows a year, a month, a week or a day, with reminders and meetings at their time.\n- Add, in any view, sets a reminder or an event.\n"
                "- A day's page is at the top of its day, and each note is a chip with its title.\n"
                "## Open a day\n- Press a day, or its +n more, to open it.\n"
                "- There, +n more unfolds the rest and Show in feed leaves for the feed.\n"
                "- On a phone the month has a dot under each day that holds something. Press one to see it.\n- Contacts' birthdays show each year; press one for the person.\n"
                "- Public holidays for your browser's region are named in each day.\n"
                "## A year in colour\n- Year colours each day by its main category, deeper the more it holds.\n- Press a category for only its days, a month or a day to open it.\n- On a phone the button beside the month shows the year.\n"
                "## Filter and group\n- Pick the grouping: Auto, Day, Week, Month or Year. Auto keeps the headers few and filled.\n"
                "- Group rows by Category, Tag, Thread, None or Everything, and show only one group.\n"
                "- Choose how far back (3 months, a year, everything or a range) and which kinds show. Jump to today returns.\n"
                "- A note naming a date (\"2026-10-25\") sits on that day, marked with a clock. A second date has an arrow chip.\n"
                "## Rows and strips\n- Arrow keys, Home and End walk the rows, Enter opens a row and Esc closes it.\n"
                "- Notes of one name (Kiln log 3) get a strip between them that says what changed.\n"
                "- In Select mode Space ticks a row, and the bar moves, tags or deletes them.\n"
                "- The density strip beside the feed shows how much you wrote: press or drag.\n"
                "- On a wide window The day beside the feed, in Options, shows or hides it.\n"
                "- Above the feed, the calendar strip shows the last seven days and any ahead, with a dot under each day that has a page.\n"
                "- Press a day to open or start its page, or a day ahead to see what is on it. Arrows move a week, and the month opens a calendar."
            ),
            "badge": {"label": "Timeline", "tab": "timeline"},
        },
        {
            "id": "reminders-controls",
            "keywords": (
                "magic add",
                "quick set",
                "priority",
                "tonight",
                "this weekend",
                "every",
                "calendar",
                "ics",
                "outlook",
                "google calendar", "search reminders",
            ),
            "body": (
                "The box on Reminders takes a sentence, such as \"Call mum tomorrow evening, high priority\". Enter or Add works out the time and the priority.\n"
                "## Times and repeats\n- \"tomorrow at 5pm\", \"on Halloween\", \"tonight\", \"in 20 minutes\" or \"every Tuesday\" are read with no AI.\n"
                "- They show as chips before Enter: press one to leave it as words. A party at 7 is the evening; Make it 7 am swaps it.\n"
                "- More options has a priority, a repeat (once, daily, weekly or monthly) and Quick set.\n"
                "- Quick set: in 30 min, 1 or 3 hours, tonight 7pm, tomorrow at your usual time or 2pm, this weekend, next week.\n"
                "- It also adds details, place, people and importance. Make it an event adds an end, and may be past. Moving its start keeps its length.\n"
                "- Events show as a span on the Timeline, and the people link to their pages. Chat adds one too.\n"
                "- In a wide window, the month under the form marks days with a reminder. Press a day to add, or Plan the day to fit tasks in.\n"
                "- With five or fewer open, the last five done show below.\n"
                "## Work the list\n- Search narrows the list by words, details, place or people.\n"
                "- A due reminder snoozes one hour or to tomorrow. Its menu adds your snooze length and Duplicate.\n"
                "- Edit it in place, early alert too, or tick it done. One linked to a note asks for a one-line outcome.\n"
                "- Sort out, on Overdue, sorts the late ones: Still matters, {name:toBin} or Reschedule.\n"
                "- The Overdue heading's menu also moves them all to tomorrow or next Monday, marks them done or deletes them.\n"
                "- Completed ones page at the foot.\n"
                "- One that names a person or topic shows its last notes when it fires.\n"
                "## Calendars\n- A reminder's menu has Add to calendar (.ics).\n"
                "- Calendar app: Settings, Account & security, Other devices, Calendar link. Its device must trust the app's certificate. Private notes' reminders are left out.\n"
                "- New link, Turn off, a new password or Lock everywhere ends the old address.\n"
                "- Calendar shows reminders; drag one to another day.\n"
                "- Press t then r to jump here from anywhere."
            ),
            "badge": {"label": "Reminders", "tab": "reminders"},
        },
    ]
)
#: L-chat-629: runs asked about like a database (its title is in help_topics_more.TOPIC_META).
TAIL_TOPICS.append({
    "id": "ask-runs",
    "keywords": ("my runs", "list my runs", "runs as a table", "fastest run", "fastest 5k", "number of runs", "runs by month", "where did i run", "longest run"),
    "body": (
        "Ask Chat about your runs in any wording; it answers from your notes, with or without a model.\n"
        "## What you can ask\n- A list or table with the columns you name (date, distance, time, pace, place).\n"
        "- Oldest or newest first, in a period, number of runs, runs by month or where you ran.\n"
        "- The first, last, longest, fastest or slowest, sorted, filtered or added up.\n"
        "- Fastest compares pace, or time at one distance (fastest 5k).\n"
        "## What counts\n- A run is a line with a distance that you ran, jogged or raced; drives, walks and plans are not runs."
    ),
    "badge": {"label": "Chat", "tab": "chat"},
})
TAIL_TOPICS.extend(TAIL_LATE_TOPICS)
