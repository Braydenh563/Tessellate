"""The Guide's reference, part two, canvas: the board's and the map's newer tools.

Moved out of `help_topics_more.py` whole (L-world-class-914, a pure move: text
and order unchanged). `help_topics_more` extends `MORE_TOPICS` and
`TOPIC_META` from here at the point this block used to sit. Data only.
"""

from __future__ import annotations

#: canvasdepth2 (INBOX 797, round 2): the map's and the board's newer tools,
#: in topics of their own because `mind-map-features` and the board's own
#: entries are at the reply budget.
CANVAS_TOPICS: list[dict] = [
    {
        #: Owner, 2026-12-22: the layouts whose dots stand in rows (here: the core tables are at their size caps).
        "id": "graph-row-layouts",
        "keywords": (
            "arc layout",
            "subway layout",
            "graph timeline layout",
            "names in the arc",
            "break in the date line",
            "dates are not evenly spaced",
            "why is a week wider",
        ),
        "body": (
            "Three graph layouts stand notes in rows, under Options, View, Layout. Timeline runs left to right by "
            "when each note was made: a busy week is drawn wider and a quiet month narrower, a break in the date line "
            "marks where time is cut short, and zooming in brings out weeks and days, the dates staying at the foot of the map. Arc is one line of notes, "
            "category by category, each name at a slant under it with categories in bold. Subway draws each category "
            "as a coloured line of stations. All three name every note while there is room; when dots are "
            "closer than a line of text, the categories and the best-connected notes keep their names, and pointing "
            "at a dot or reaching it with the arrow keys names it."
        ),
        "badge": {"label": "Graph", "tab": "graph"},
    },
    {
        #: L-graph-105: the three gestures were in no help; the controls topic had no room for them (here: the front file is at its cap).
        "id": "graph-select",
        "keywords": (
            "select several notes on the graph", "select multiple notes on the graph", "multi-select on the graph",
            "shift-click a note on the graph", "box notes on the graph", "selection bar on the graph", "select notes on the map",
        ),
        "body": (
            "On the Graph, select several notes three ways: Shift-click each one (again lets it go), "
            "Shift-drag on empty map to draw a box round them, or on touch hold empty map, then drag. "
            "In Treemap and Tessellation a category's name bar selects all its notes. A bar then "
            "appears over the map and acts on them all: Pin, Unpin, Tag, Link together, Link to one, "
            "Unlink (each can be undone) and Mind map. Esc on the map, or the bar's X, clears the selection."
        ),
        "badge": {"label": "Graph", "tab": "graph"},
    },
    {
        "id": "mind-map-structure",
        "keywords": (
            "structure of a branch", "branch structure", "branch layout", "org chart branch",
            "fishbone branch", "one branch as", "lay out one branch", "logic chart branch",
            "different layout for a branch", "xmind structure", "filter the more sheet",
            "find a command on a map", "boundary round selected topics", "boundary round several topics",
        ),
        "body": (
            "A branch can have its own structure, as in XMind: a topic's menu, "
            "Structure, lays the branch under it out as a logic chart, an org chart, "
            "a tree table, a timeline, a fishbone, both sides, a tree to the right "
            "or left, or radial, while the rest of the map keeps its layout. The "
            "branch is laid out as one block, so nothing else overlaps it; Follow "
            "the map's layout takes it back. {keys:undo} undoes it in one step. To find any command of a board or map by name, "
            "type in the filter field at the top of the More sheet. To box topics that are not one branch, select them (Ctrl-click or a box) and choose Draw a boundary round the selected topics in the topic's menu or {keys:palette}. Box this branch has a Fill the boundary row that cycles seven colours, and Add a sticky note… pins up to 200 characters beside a topic; both export with the map."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "mind-map-lines",
        "keywords": (
            "straight lines on a map", "map line style", "lines arent straight", "curved lines",
            "elbow lines", "which side a line leaves", "side of a topic", "line end side",
            "pin a line to a side", "topic shape", "hexagon topic", "diamond topic", "cloud topic",
            "circle topic", "chevron topic", "underline topic", "core idea shape",
        ),
        "body": (
            "Beside a map's Layout picker, the line style picker draws every line "
            "Curved, Straight or Elbow (right angles with rounded corners); a "
            "topic's own line Shape in its strip still wins. Point at a line, or "
            "select a topic, and each end of its line shows a hollow dot: drag it "
            "round the topic to choose the side the line leaves or enters, in any "
            "layout, and it stays on that side when either topic moves. "
            "Double-click the dot, or the topic's menu, Lines, Line ends: back to "
            "Auto, to let the layout choose again. A topic's Box picker offers "
            "Rounded, Pill, Box, Ellipse, Circle, Hexagon, Diamond, Cloud, Chevron, Underline and "
            "Plain, the words kept inside the shape. {keys:undo} undoes each change."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "mind-map-callouts",
        #: No "votes": one typo from "notes", so "unlink two notes" read as this topic; "vote" matches its plural.
        "keywords": (
            "callout", "callout on a topic", "bubble over a topic", "speech bubble on a map",
            "add a callout", "remove the callout", "labels on a topic", "label a topic",
            "tags on a topic", "labels under a topic", "vote", "voting", "stamp",
            "stamps", "reaction", "thumbs up a topic", "grammar on a topic",
            "agreement error in a label",
        ),
        "body": (
            "A callout is a few words in a bubble over a topic, as in XMind: a "
            "topic's menu, Topic, Add a callout… writes it; double-click the bubble "
            "to change it, or Remove the callout in the same menu. Add labels… in "
            "the same group writes up to eight short tags, separated by commas, "
            "drawn as a row under the topic's words; double-click the row to "
            "change them. Stamps, in the topic's menu, adds a vote, a heart, a "
            "star, an agree, a question or a hot, each with its count after the "
            "labels; press a stamp on the topic to add yours, and press it "
            "again takes yours back. Each stamp has a menu (the three dots "
            "beside it): Remove one takes one off the count, Clear all takes "
            "the stamp off, and Undo brings either back. Clear the stamps, in "
            "the topic's menu, takes them all off. The map makes room for all three when it is "
            "laid out, and the exports keep them. A label with a verb that does not "
            "agree (He have a plan) gets a double line, and the topic's menu offers "
            "the fix as one Undo step; it is checked on this computer."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "board-current-layer",
        "keywords": (
            "current layer", "draw on a layer", "draw on this layer", "new things on a layer",
            "active layer", "which layer", "layer new items go on", "layer to the front", "send layer to back", "duplicate a layer",
        ),
        "body": (
            "The current layer, as in draw.io: in a board's sidebar, Layers (also {keys:palette}, Board layers), press a "
            "named layer's name and everything new (drawn, typed, pasted, imported "
            "or placed from the library) goes on it; the row is tinted while it is "
            "current. Press the name again, or its ⋯ menu's Stop drawing on it, "
            "for no layer. A hidden or locked layer takes nothing new. Undo brings "
            "a deleted item back on the layer it was on. The same menu has Bring the "
            "layer to the front, Send the layer to the back (its items keep their "
            "order) and Duplicate the layer (a copy on a new layer, one Undo)."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "board-group-edit",
        "keywords": (
            "edit inside a group", "enter a group", "leave a group", "dim the rest of the board", "board workspace",
            "save panel layout", "workspaces", "which panels are open",
        ),
        "body": (
            "Double-click a grouped item (or {keys:palette}, Edit inside the group) to edit inside it: the rest "
            "of the board dims and cannot be clicked, swept or reached with Select all or Tab; the group's own "
            "items select one at a time. Escape leaves it. Workspaces, in the View menu's Panels, save which "
            "panels are open (the context bar, overview, search, Format and the sidebar with its tab) under a "
            "name, and switch between up to eight; they are kept on this device."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "board-structure",
        "keywords": (
            "tags on a shape", "tag a board item", "filter the board by tag", "show only one tag", "collapse a frame",
            "expand a frame", "fold a frame", "find in this frame", "drop highlight on a frame",
        ),
        "body": (
            "Tags: select a shape, drawing, connector or object and type words in the Format panel's Data tab "
            "(Enter adds, a comma adds several, press a tag to remove it), or use {keys:palette}, Edit tags. In the "
            "find bar (Ctrl+F) the tag list shows only one tag and dims everything without it; closing the bar "
            "clears it. Collapse a frame with its Collapsed switch in the Format panel or {keys:palette}, Collapse this "
            "frame: it folds to its title bar, hides what it holds and shows a count; Expand puts it back, each "
            "as one Undo step, and export and presenting skip what is hidden. A frame outlines while you carry "
            "an item over it. The find bar's frame button limits matches and Replace all to the frame holding "
            "the selection or the middle of the view."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "board-text-more",
        "keywords": (
            "subscript", "superscript", "h2o on a board", "x squared on a board", "small raised text",
            "maths on a board", "latex on a board", "equation in a shape", "dollar sign maths", "rich text in a shape", "list in a shape", "link in a shape", "bold in a shape label",
        ),
        "body": (
            "Subscript and superscript on a board, in a text box that shows its markdown and in a shape's text: "
            "write H~2~O for a lowered 2 and x^2^ for a raised one (no spaces between the marks; a doubled ~~ is still "
            "strikethrough). To add them without typing the marks, select the words and choose Text style, then Subscript or Superscript. While you type you see the marks; when you finish they turn into small raised or lowered "
            "characters, and an SVG or PNG export keeps them. Maths: put a formula between dollar signs, like $x^2 + \\frac{a}{b}$, in a "
            "text box or a shape's text and it is typeset on the board (no space just inside the dollars, so \"$5 or $10\" stays plain); "
            "an export carries the source words instead. Rich text in a shape: select a drawn shape, open Format, Text, Label, More, and switch on Rich text. "
            "Its words are then read as markdown, so a dash starts a list, a deeper indent nests it, two stars on each side make "
            "bold, one star makes italic, a backtick on each side makes code, and [words](address) makes a link; links open in a new tab and only web, mail and phone addresses work. Labels you "
            "have not ticked stay plain. An SVG, PNG or PDF export draws rich words as they look: rows, bullets, bold and italic."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "board-drawn-shapes",
        "keywords": (
            "cylinder", "cube", "database shape", "uml actor", "lifeline", "folder shape", "step shape", "chevron",
            "tape", "document shape", "process shape", "drawn shapes", "resize keeps corners", "shape picker",
            "isometric cube", "curly bracket", "uml component", "double arrow", "data storage",
        ),
        "body": (
            "Drawn shapes are a set of 40 outlines in the shape picker (Insert, Shape picker, or {keys:palette} and type the name) and in the "
            "Library tab under Drawn shapes: cylinder, tube, cube, callout, step, UML actor and lifeline, folder, note, tape, document, "
            "process, the flowchart and UML sets, arrows, brackets and isometric tiles. Unlike a stretched picture, one is drawn again when you resize it, so a step keeps the size "
            "of its notch and a folder its tab. Edit a point or turn it and it is stretched like any other shape from then on. A draw.io "
            "file with shape=cylinder3, cube, step, umlActor and the rest brings them in as these shapes, and Export, draw.io writes them back."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "board-keyboard-create",
        "keywords": (
            "keyboard only board", "make a sticky with the keyboard", "enter on a board",
            "place a text box without a mouse", "edit a sticky with enter", "board without a mouse",
        ),
        "body": (
            "Making and writing on a board without a pointer: press N, T or F to hold "
            "the Sticky note, Text or Frame tool, then Enter to drop one in the middle "
            "of the view (Insert, Sticky note does too). Tab walks the items; Enter on a selected "
            "text box or sticky puts the caret at the end of its words, and Enter on a "
            "selected shape writes in it, as does typing a letter or digit (press Escape first "
            "to use the letter as a tool key). Escape leaves the words. Ctrl+Alt+Y (Edit, Repeat last move, "
            "turn or resize) does the last move, turn or resize again to what is selected now. "
            "The first time you hold each tool a one-line hint says what it does; it shows once per tool on this device."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "board-ink",
        "keywords": (
            "pen", "marker", "smooth", "smoothed", "pressure", "stylus", "apple pencil", "freehand",
            "ink", "draw a line", "wobbly pen", "thick and thin", "clean up", "replay", "gif",
        ),
        "body": (
            "The pen and the marker draw smoothed ink: the line you make is evened out, "
            "and with a pen or stylus it is thicker where you press harder. With a mouse or "
            "a finger the width follows how fast you draw. A dashed pen keeps the plain "
            "stroke. A free line or arrow with a hollow end (diamond, circle, square) stops "
            "at the end's edge instead of running through it. To tidy a rough shape, select the "
            "pen stroke and choose Edit, Clean up the drawn shape (or find it in the command "
            "palette): a stroke drawn as a line, arrow, rectangle, ellipse, triangle or diamond "
            "becomes that shape in the same colour and width, as one Undo step. A scribble that "
            "is none of them stays as it is. To watch a board being drawn, choose Edit, Replay "
            "the pen drawing: the pen strokes disappear and come back one by one in the order "
            "you drew them (with reduced motion on, it skips to the finished board). Export, "
            "GIF saves the same thing as an animated picture. The Format panel's width control "
            "and turning a pen stroke work on smoothed ink too, each as one Undo step."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "board-hand-drawn",
        "keywords": (
            "hand-drawn", "hand drawn", "sketchy", "rough lines", "excalidraw look",
            "sketch style", "drawn by hand", "wobbly lines",
        ),
        "body": (
            "The hand-drawn look, as in Excalidraw: a board's View menu, Hand-drawn "
            "look, draws every shape and connector with rough strokes, the same "
            "each time it is drawn. One shape can differ: its Format panel's Style "
            "tab has Hand-drawn. The pen and the highlighter are drawn as you drew "
            "them, and a mind map keeps its own lines. Exports keep the look."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "board-effects",
        "keywords": (
            "text shadow", "glass", "gloss", "picture fill", "image fill", "flip", "mirror",
            "frame opacity", "status bar", "board zoom", "selection count",
        ),
        "body": (
            "Finishing touches on a board, in the Format panel. Text shadow (Text, Paragraph, More) puts a soft shadow "
            "behind the words of a shape or a text box. Glass adds a glossy sheen to a drawn "
            "shape, next to Shadow. Picture, under Fill's More, pours an image you choose into a drawn shape, "
            "cut to its outline; the x beside it takes it out. Flip mirrors a sticky, a picture or a "
            "frame left to right or top to bottom, and a sticky's words stay readable. A frame "
            "has an Opacity slider. The View menu's Status bar shows the zoom, the tool and "
            "how many items are selected; it is off until you switch it on."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "board-tables",
        "keywords": (
            "table", "tables", "add a table", "table on a board", "rows and columns",
            "add a row", "add a column", "delete a row", "delete a column", "grid of cells",
            "connect to a table row", "table row connection point",
            "merge cells", "split a cell", "striped rows", "resize a row", "paste a markdown table",
        ),
        "body": (
            "A table on a board, as in draw.io: Insert, Table places three rows of "
            "three cells, the first a header. Double-click a cell to type in it; "
            "Tab and Shift+Tab go to the next and previous cell, Enter keeps the "
            "words, Escape drops them. Right-click the table for Add a row below or "
            "above, Add a column to the right or left, Widen or Narrow this column, "
            "Equal column widths, Taller or Shorter row, Equal row heights, "
            "Delete this row or column (at the cell you pressed last), First row "
            "as a header and Striped rows. Drag a line between two columns or two "
            "rows to size them, one Undo step per drag; the menu rows do the same "
            "from the keyboard. Shift-click a second cell to pick a block, then "
            "Merge cells in the menu joins them into one cell with their words; "
            "Split cell on a merged cell undoes it. Striped rows (also in the Format "
            "panel) tints every other body row, on the board and in an export. "
            "Paste a Markdown table (pipes and a dashed rule) or cells copied from a "
            "sheet onto the board and it becomes a table. Resize it by its handles; "
            "columns and rows share the size equally until you drag a line. "
            "Pointing at a table while you drag a connector's end shows a connection point at each side of every row, so "
            "a connector can join one row; add or delete a row and the connectors on the rows below it stay on the same row."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "board-shape-points",
        "keywords": (
            "edit shape points", "edit polygon points", "move a corner of a shape", "add a corner to a shape",
            "take a corner out", "reshape a polygon", "change the corners of a shape", "edit points",
            "draw a polygon", "insert polygon", "polygon tool", "click the corners of a shape",
        ),
        "body": (
            "Insert, Polygon draws a new one: click each corner, double-click or press Enter to close it (Backspace takes the last corner back, Escape cancels). It is one Undo step and its corners are connection points. "
            "Edit shape points, in a straight-sided shape's More, the right-click Arrange and {keys:palette}, shows a square "
            "handle on each corner. Drag a handle to move that corner (it snaps to the grid when the grid is on), "
            "press the outline to add a corner there and drag it, press a corner without moving to take it out "
            "(three stay). The connectors on the shape follow. Each change is one Undo, Escape during a drag puts the corner "
            "back, and Escape otherwise finishes. A shape with curves, an open line or two outlines has no corners to edit. "
            "Connection points are separate: Format, Arrange, Connection points lists them. Pick one to hold it on the outline (On outline) "
            "so it stays on the edge when the shape is resized, nudge it by pixels, add one or remove the chosen one (Enter on Add puts one after the chosen point), each change one Undo step; "
            "a draw.io file's points, with their pixel offsets, come in and go back out."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "board-mermaid",
        "keywords": (
            "mermaid on a board", "live diagram", "mermaid diagram on the board", "edit a mermaid diagram",
            "flowchart on a board", "diagram object", "pie chart on a board", "gantt on a board",
            "diagram fill", "diagram opacity", "solid diagram boxes",
        ),
        "body": (
            "A live Mermaid diagram on a board: Insert, Diagram, Diagram builder... opens the "
            "block editor on a sample; Done places it at its drawing's shape. "
            "It is any Mermaid diagram (flowchart, sequence, class, state, Gantt, pie "
            "and the rest), drawn as a note draws it and redrawn with the theme. "
            "Select it and the Format panel's Style tab sets its Fill colour, Fill opacity "
            "and Line opacity (0 to 100; 100 is a fully solid fill), and the boxes redraw. "
            "Double-click it to change it in the block editor (Source is one button away); "
            "a mistake shows the reason in the "
            "box instead of a picture. Turn into shapes, in the editor's ... menu, replaces "
            "a flowchart, state, class or sequence diagram with shapes and connectors "
            "you can move one by one ({keys:undo} puts the diagram back). Insert, Diagram, Mermaid, "
            "draw.io or board SVG brings a diagram in as shapes straight away; a Mermaid style line's fill and stroke colour the shape, a linkStyle stroke its connector."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "diagram-builder",
        "keywords": (
            "diagram builder", "where is the diagram builder", "new diagram", "make a diagram", "mermaid",
            "mmd", "flowchart", "insert a diagram", "diagram in a note", "diagram on a board", "mind map diagram",
        ),
        "body": (
            "The Diagram builder makes a flowchart, mind map, timeline, sequence, Gantt, pie, state, class or ER diagram "
            "from blocks. Mermaid is only its file format. Every door is the same row, "
            "Diagram builder, with the same icon; in Documents and the Library's document list, the flow arrow button beside New. {keys:palette}, Diagram builder, and Find anything, Tools "
            "and features and Quick access list it too. Over a note, document or Chat box, "
            "Insert (or / then diagram) opens the builder and Done saves a diagram file and writes a link to it, "
            "[[Title]] after a !, which draws the diagram. Over a board or a mind map, Insert, Diagram, Diagram builder adds a diagram object "
            "to double-click later. Anywhere else, and in the Library's Create, New, Diagram, it "
            "opens the builder empty, and Done saves a new diagram file; Open an existing diagram there lists yours. Cancel changes nothing. "
            "On a flowchart, the picture outlines the block you point at and the ones picked. "
            "You can drag a shape from the Add strip onto the picture (onto a block to add it after that block and connect them), "
            "drag a block on the picture to move it, and drag on empty space to pick the blocks you touch (Shift adds, Shift+click toggles, Space and drag, or right-drag, pans). "
            "Drop onto a group's box to add or move into it. Pick or point at a block and its four round handles show: drag the round handle on any side to another block "
            "or a group to connect them, or to empty space for a new connected block; a click on one adds a joined block (Enter, then click, connects). "
            "Double-click a block, an arrow or a group's border or title to rename it in place; click a group's border or title to pick it. Right-click any of them (long press on a phone) for a menu; a picked arrow takes Enter to change its words and Delete, and a dot at either end drags to another block. A connector row's words (or Enter) go to its block; its ... opens the menu."
        ),
        "badge": {"label": "Documents", "tab": "documents"},
    },
    {
        "id": "diagram-blocks",
        "keywords": (
            "diagram blocks", "edit a diagram", "mermaid blocks", "blocks view", "drag a diagram",
            "join two blocks", "nest a block", "diagram without typing", "flowchart blocks",
            "diagram keyboard", "mmd", "diagram file", "add a block", "add a box", "add a shape to a diagram",
        ),
        "body": (
            "Add a block: N, a shelf tile or Add; /diagram opens the builder in a document. "
            "Picture opens first, blocks at its left. List gives the blocks list the room instead; "
            "Source and Split show text; Ctrl+Z undoes "
            "either. Add shows the last shape you used: press it to add one, or press its arrow "
            "for every shape and its key. Connect to... on a block draws an "
            "arrow: pick a block, or type a new name to make it. Drag a block: "
            "another's top or bottom puts it before or after, its middle joins "
            "them, a group's body takes it inside. A block's connector reads Start to Next and its label. "
            "The shape swatch picks it. A divider sizes the blocks and the picture (drag or "
            "arrows; Shift for more). Direction (a menu) turns the flow (... on a phone). An empty one lists "
            "three steps: Add a shape, Name it, Connect it. "
            "The corner bar zooms (Zoom in, Zoom out, Fit), as do Ctrl+wheel and a pinch; "
            "its percentage is typeable and 100% is the drawing's own size; Shift+arrow keys pan. "
            "Shift+click picks a range, Ctrl+click adds one; Escape lets go of the pick; a bar offers Delete, "
            "Duplicate, Box them, Select all, Clear; any picked grip moves all. "
            "Press or drag a block from the shelf onto the picture to join the nearest box (touch: hold); long press one for its menu. "
            "Keys "
            "on a block: arrows walk, Enter renames, N adds a Box, 1 to 9 the other shapes, Shift+N the last one, G adds a group, C or J joins, "
            "K colours, ? lists keys, Delete removes, Alt+Up and Alt+Down reorder, Alt+Right nests, Alt+Left lifts. "
            "Suggest (... on a phone) starts one: Templates (then Use this template), From my notes "
            "and Describe it (a model; dimmed with none). A blank diagram becomes "
            "the suggestion; else blocks arrive as ghosts: "
            "Tab takes one, Shift+Tab lets it go, Enter adds those taken and "
            "Escape drops them; Ctrl+Z undoes the whole addition. Kind asks before it clears blocks. More: next topic."
        ),
        "badge": {"label": "Documents", "tab": "documents"},
    },
    {
        "id": "diagram-reading",
        "keywords": (
            "diagram list order", "flow order", "diagram indent", "connector rows", "org chart blocks",
            "diagram too small", "turn it sideways", "diagram direction", "diagram fit", "blocks list phone",
        ),
        "body": (
            "The list says Your blocks, in the order the chart flows; its foot has Add block and Connect. A block sits under the one that points at it, "
            "indented where it branches, and a block made by Connect to... lands under its siblings, so an org chart reads like the chart. "
            "Add block joins the new box to the picked (or last) one. Alt+Up and Alt+Down swap a block with its neighbour in the chain (a branch says to drag its grip). "
            "A block's arrows share one line under it; press one for its menu: the line (arrow, line, dotted, thick, Both ways), Colour… and Reverse direction. "
            "With two or more blocks picked, the bar also has Colour (K) and Connect, which draws an arrow from the first picked to the second. "
            "Fit stops at readable text (11 px) and the picture scrolls past it. In the picture an arrow key picks the box that way, reading aloud its name and arrows, and Shift with an arrow moves the picture. A tall chart in a wide pane offers Turn it sideways once; Direction is a menu of Down, Right, Up and Left, and Shift turns it back one step. "
            "[ and ] fold the list and the picture to a rail. On a phone, once there is an arrow (another kind: a block), Blocks list opens the list as a sheet. "
            "In Source, Tab indents and Shift+Tab takes it back, Escape leaves the text, Ctrl+Z steps the blocks' history, and a red line number is the line an error names; its note has Undo the last edit. Ctrl+Space lists words; Enter takes one. "
            "In the bar Left and Right walk the buttons; the ... menu has Look, Save as and Copy as. On the picture Enter names the picked box, Shift+Enter adds a joined box and Alt+Enter a sister, Ctrl+D copies, Ctrl+A picks all, Delete removes, Ctrl+F or / finds by name, and a double press on empty space adds a box. "
            "New diagram's Title names the document Done makes; left blank, it is the kind and first label, such as Flowchart: Start, (2) after a taken name."
        ),
        "badge": {"label": "Documents", "tab": "documents"},
    },
    {
        "id": "chart-maker",
        "keywords": (
            "chart maker", "make a chart", "bar chart", "line chart", "chart block", "paste values chart",
            "chart from csv", "save chart as svg", "save chart as png", "slash chart", "chart this", "chart my notes", "graph my notes",
        ),
        "body": (
            "The \"/\" menu's Chart takes pasted values (a label and a number a line, or CSV), draws a bar, line, area, pie, scatter, histogram or table chart, "
            "and adds it to the note as a chart block that draws in the note view. Press a drawn chart to change its values or "
            "its kind. Save as SVG, PNG or CSV is under the chart. Chat and Ask draw one too: \"chart this:\" with the values after it "
            "(or after an answer that lists them), or \"chart my notes on running\" for the measure those notes share, one point a note; "
            "the answer's Save as a note keeps it as a chart block."
        ),
        "badge": {"label": "Documents", "tab": "documents"},
    },
    {
        "id": "diagram-kinds",
        "keywords": (
            "mind map blocks", "timeline blocks", "sequence diagram blocks", "mermaid mind map",
            "mermaid timeline", "mermaid sequence", "sequence diagram", "diagram kinds",
        ),
        "body": (
            "Kind, in the Title row (first in the toolbar elsewhere), is a menu of Flowchart, Sequence, Mind map and Timeline, "
            "each with a small picture; one starts an empty diagram of that kind. Box this block (its ... menu) or Box them (picked blocks) "
            "adds a group round. Blocks draw flowcharts, mind maps, timelines and sequence diagrams: the source's "
            "first word says which, and the bar offers that kind's blocks. A mind map has a branch "
            "and a leaf (B and N) under its centre; a second Branch in a row sits beside it. A timeline has a section, a period and an event "
            "(S, P and E), events inside their period. A sequence diagram has an actor, "
            "participant, message, reply, async, lost, note, loop, alt, opt, parallel, critical and break (A, P, M, R, Y, X, T, "
            "L, G, O, U, C and B); a first message adds the two participants it needs, an alt its else and a parallel box its and. The pane works as a flowchart's: "
            "drag a block to move or nest it, double-click a name, the ... menu, "
            "arrows, Enter, Delete, Alt+arrows, Ctrl+Z. A line the "
            "blocks do not show stays put, and a diagram they cannot read (a second mind "
            "map centre, a sequence box, more than 120 blocks) opens in Source with its picture. "
            "On a sequence, mind map or timeline picture a press picks a part, a double press, Enter or F2 renames it, Delete removes it, "
            "Alt+Up or Down moves it; a mind map or timeline part dragged onto another lands before, after or in it. On a sequence "
            "a head dragged sideways reorders, a drag from one lifeline to another adds a message, and the + at a gap opens the Add menu; "
            "from the keyboard, Insert in the blocks list adds a step under the selected one, + on the picture. "
            "A suggestion of its own kind arrives as ghosts to take; "
            "one of another kind says so and is left out when the diagram has blocks, and replaces a blank one. Hand-drawn look, under Look in the ... menu, sketches any; press it again to take it back."
        ),
        "badge": {"label": "Documents", "tab": "documents"},
    },
    {
        "id": "diagram-chart-kinds",
        "keywords": (
            "gantt blocks", "pie chart blocks", "state diagram blocks", "class diagram blocks", "er diagram blocks",
            "gantt title", "date format", "pie title", "chart title", "ask for a pie slice", "ask for a transition",
        ),
        "body": (
            "A Gantt chart, pie chart, state, class or ER diagram is blocks too, and the bar offers that kind's own. "
            "On a Gantt chart and a pie chart, Title is a block of its own, and a Gantt chart's Date format is another: "
            "press Title or Date format in the bar, then rename it like any block. The source keeps what you wrote until you change that block. "
            "The Ask box works on all five: add task Test under Build, add slice Cats 30, set Review to 5d, add transition from Idle to Done, "
            "add relation from Order to Customer. Suggestions list a slice named twice, an empty section, a second title, "
            "or a state, class or entity with nothing joined to it, each with a button that removes it. "
            "Suggest, Templates has one starter for each kind: Launch plan, Where the time goes, Order states, Shop classes and Shop data."
        ),
        "badge": {"label": "Documents", "tab": "documents"},
    },
    {
        "id": "diagram-elsewhere",
        "keywords": (
            "edit as blocks", "diagram in a document", "mermaid figure", "open as a diagram",
            "diagram in chat", "embed a diagram", "export a diagram", "diagram png", "diagram svg",
            "copy as mermaid", "diagram on a board", "zoom a diagram", "add a block on a phone",
        ),
        "body": (
            "The block editor opens wherever a Mermaid diagram is drawn. In a document's Live view, "
            "a diagram has an Edit as blocks button on its corner (always shown on touch): "
            "it opens the editor in a window you can move and size, and Done puts the changes back "
            "in that diagram's fence alone. Cancel, Escape and the X "
            "ask before dropping changes. On a board, double-click a diagram object. In Chat or Ask, "
            "a reply's diagram has Open as a diagram and a ... menu under it. "
            "Type ![[name]] in a note or a document to draw that diagram there, with a "
            "line that opens it. That menu, one on a Live diagram's corner and the editor's ... menu have Save as (SVG, PNG) "
            "and Copy as (Picture, Mermaid, SVG). A diagram's Library card "
            "has the same pictures in its menu; its page has Export in its head, and Download .mmd, in the ... menu, saves the text. Source, beside Cancel, shows "
            "the text with the picture; a diagram the blocks cannot draw, or one over 120 blocks, opens there. "
            "/diagram and a board's Insert list your diagrams, then New diagram: an empty builder whose Done embeds that file. "
            "The palette's New diagram window opens on a three-box starter; Clear, in the ... menu, empties it. "
            "On the last box, Tab adds a joined box; on any other, Tab moves on. Shift+Tab selects its source, F6 leaves the blocks and Ctrl+Enter keeps the diagram. "
            "The Keys button in its foot, or ? outside a text field, lists every key. "
            "On a phone, and in Sequence, Mind map and Timeline, the shapes are one Add button that opens a sheet of them; pinch to "
            "zoom, drag to move, double tap to fit. Save to Library, under Save as in the ... menu "
            "and on a diagram's corner beside Edit as blocks, keeps a copy as a diagram in the Library; "
            "a notice offers to replace the fence with a link, or to link a board's diagram to it; "
            "nothing changes until you press it. Attach a Library diagram to Chat and the model "
            "reads its source; its card opens it."
        ),
        "badge": {"label": "Documents", "tab": "documents"},
    },
    {
        "id": "diagram-ai",
        "keywords": (
            "ai in the diagram builder", "ask the diagram", "change a diagram with words", "diagram suggestions",
            "fix my diagram", "diagram versions", "compare diagram versions", "restore a diagram version",
            "diagram history", "ai diagram edit",
        ),
        "body": (
            "Ask, at the top of a flowchart's blocks list, changes it from a sentence: add Refund after In stock? No, "
            "rename Warehouse to Fulfilment, connect one block to another, move a block into a group, or remove one. "
            "With no model a rule reads it; with a model on, the model writes the same kind of change. "
            "It shows first: what it does, and a picture of both with added in green, removed in red and dotted, "
            "and changed in amber. Apply makes it (Ctrl+Z undoes it in one step); Discard leaves the diagram as it was. "
            "Suggestions, under Ask, opens like a fold (its arrow turns) and lists what looks wrong: an arrow out of a decision with no words, a decision with "
            "one way out, a block with no way out or joined to nothing, blocks with the same words (one row numbers them), a group "
            "holding one block. Each row's button shows its fix the same way. A mind map, timeline or sequence has Ask too (add Rent under Budget, add event Launch under 2024, add message Pay from Shop to Bank; rename, move and remove work too), and Suggestions: a topic repeated, a period with no events, a participant that never sends. On a diagram document every Apply is "
            "a named version (AI: added Refund). Versions..., in the ... menu, lists them: tick two to Compare, or "
            "one to compare it with now, and Restore puts one back; Named only hides the plain saves. "
            "Suggest, Templates lists the ones you use most first; on a diagram with blocks it offers Add its blocks (as ghosts) or Replace the diagram, which Ctrl+Z undoes."
        ),
        "badge": {"label": "Documents", "tab": "documents"},
    },
    {
        "id": "board-edit-data",
        "keywords": (
            "edit data", "custom properties", "properties on a shape", "data on a shape",
            "named values", "metadata on a shape", "shape data", "add a property",
            "placeholder", "placeholders", "%name%", "tooltip", "hover text", "show a value in a label",
        ),
        "body": (
            "Edit data, as in draw.io: select one shape, line, connector, text box, "
            "picture, frame or table and open the Format panel's Data tab (or Edit "
            "data in the command palette). Add a property gives a name and a "
            "value; a name starts with a letter. Changes save as you leave a field, "
            "each one Undo step, and the values stay with the item. Type %name% in a "
            "shape's or connector's words to show that value there (a name it does not "
            "have stays as typed). %date% shows today's date and %page% the title of the "
            "frame the item sits in, unless the item has a value of that name. A shape or connector can take a Tooltip, shown "
            "when the pointer rests on it. Find on the board reads the values too. "
            "Style as text (Ctrl+E) shows the item's look as JSON; Apply style checks it and saves it as one Undo step."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
    {
        "id": "board-colours",
        "keywords": (
            "opacity", "transparency", "hex", "rgb", "custom colour", "border colour", "border color", "fill colour", "fill color", "same colour",
            "same colour as the fill", "match the border", "swap colours", "recent colours",
            "eyedropper", "eye dropper", "pick a colour from the board", "colour picker",
            "change the colour of a shape", "outline colour",
        ),
        "body": (
            "Colours on a board: every colour button (a shape's Fill and Border on its "
            "bar and in the Format panel, text, and the draw colour) opens one menu. "
            "For a shape it names both, Fill and Border, with a dot of each: press "
            "the other to set it instead. Same as fill (or Same as border) makes "
            "them one colour and Swap trades them, each one Undo step. Recent "
            "holds your last eight picks on this device, above the board's colours. "
            "Palettes you saved from the Library show below the board's colours, one row each, then 24 preset and 40 more colours. "
            "Custom takes a colour typed or pasted: a hex box (#rgb, #rrggbb, "
            "#rrggbbaa, rgb() or hsl()) and Red, Green and Blue boxes. Opacity, "
            "a slider and a number, sets how solid that colour is: the fill's for "
            "a Fill, the line's for a Border or line, the text's for text. "
            "Filled off keeps the fill's colour and Filled on brings it back; "
            "From screen (where the browser has it) takes any colour on the screen. Pick from the board is the "
            "eyedropper: the next click takes a colour instead of doing what it "
            "would, from a shape (its fill, or its border with Alt or Take a shape's border), "
            "a line, a text box or any colour button, and Escape stops it. A fill "
            "that is off shows dimmed; picking a colour turns it on. Ctrl+Alt+D "
            "(Set as default style) keeps the selected shape's, connector's, text box's or pen stroke's look "
            "as the board's default for new ones; Clear the default style undoes it."
        ),
        "badge": {"label": "Library", "tab": "library"},
    },
]

CANVAS_META: dict[str, dict] = {
    "board-edit-data": {"title": "Edit data on a board item", "path": "A board's Format panel, Data"},
    "board-colours": {"title": "Fill, border and recent colours on a board", "path": "A shape's bar, Fill or Border"},
    "board-tables": {"title": "Tables on a board", "path": "A board's Insert menu, Table"},
    "board-shape-points": {"title": "Edit the corners of a shape", "path": "A board, a shape's More, Edit shape points"},
    "board-mermaid": {"title": "Live Mermaid diagrams on a board", "path": "A board's Insert menu, Diagram, Diagram builder..."},
    "diagram-builder": {"title": "The Diagram builder", "path": "{keys:palette}, Diagram builder; Insert in a note, a document or a board; Library, Create, New diagram"},
    "diagram-blocks": {"title": "Editing a diagram as blocks", "path": "A diagram document, Blocks"},
    "diagram-reading": {"title": "Reading a diagram: list order, fit and direction", "path": "A diagram document, Blocks"},
    "diagram-kinds": {"title": "Mind maps, timelines and sequence diagrams as blocks", "path": "A diagram document, Blocks"},
    "chart-maker": {"title": "Make a chart", "path": "A note, the / menu, Chart"},
    "diagram-elsewhere": {"title": "Editing a diagram in a document, on a board or from a reply, and saving its picture", "path": "A diagram in Live view, Edit as blocks"},
    "diagram-ai": {"title": "Asking the diagram builder for a change, its suggestions and versions", "path": "A diagram's blocks list, Ask; the ... menu, Versions..."},
    "board-effects": {"title": "Text shadow, glass, picture fill, flip, frame opacity and the status bar", "path": "A board's Format panel, Style tab; the View menu, Status bar"},
    "board-hand-drawn": {"title": "The hand-drawn look", "path": "A board's View menu, Hand-drawn look"},
    "board-current-layer": {"title": "The current layer", "path": "A board's sidebar, Layers"},
    "board-group-edit": {"title": "Edit inside a group, and workspaces", "path": "A board's View menu, Panels, Workspaces"},
    "board-drawn-shapes": {"title": "Drawn shapes: cylinder, cube, step, actor", "path": "A board's Insert menu, Shape picker, or the Library tab, Drawn shapes"},
    "board-text-more": {"title": "Subscript, superscript and maths on a board", "path": "A text box or a shape's text, type H~2~O or x^2^"},
    "board-structure": {"title": "Tags, collapsing a frame and finding in one frame", "path": "A board's Format panel, Data tab"},
    "board-ink": {"title": "Smoothed pen, Clean up, replay and GIF", "path": "A board's pen or marker; the Edit menu, Clean up the drawn shape or Replay the pen drawing"},
    "board-keyboard-create": {"title": "Making and writing without a mouse", "path": "A board, Keys and controls"},
    "mind-map-structure": {"title": "A structure per branch", "path": "A map topic's menu, Structure"},
    "mind-map-lines": {"title": "Map line style, line ends and topic shapes", "path": "A map, Layout, the line style picker"},
    "mind-map-callouts": {"title": "Callouts, labels and stamps on a topic", "path": "A map topic's menu, Topic"},
}
