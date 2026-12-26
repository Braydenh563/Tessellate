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
            "Timeline, Arc and Subway stand your notes in rows, under Layout, in the bar.\n"
            "## Timeline\n- It runs left to right by when each note was made. A busy week is drawn wider and a quiet month narrower.\n"
            "- A break in the date line marks where time is cut short.\n"
            "- Zoom in for weeks and days. The dates stay at the foot of the map.\n"
            "## Arc\n- One line of notes, category by category. Each name slants under the line, with categories in bold.\n"
            "## Subway\n- Each category is a coloured line, and its notes are the stations.\n"
            "## Names\n- Every note is named while there is room. When dots are closer than a line of text, categories and the best-connected notes keep theirs.\n"
            "- Point at a dot, or reach it with the arrow keys, to see its name."
        ),
        "badge": {"label": "Graph", "tab": "graph"},
    },
    {
        #: L-graph-2803: the graph's two 3D views, the Galaxy and the Brain.
        "id": "graph-3d-views",
        "keywords": (
            "3d graph", "3d view of my notes", "3d map", "galaxy layout", "brain layout", "notes as a galaxy", "notes on a brain", "brain view",
            "turn the graph round", "orbits on the graph", "tour of the graph", "take a tour of my notes", "galaxy view",
            "scenes", "islands view", "city view", "spiral view", "ocean view", "notes as a city", "forgotten notes", "which notes have i left alone",
        ),
        "body": (
            "The scenes show your notes in 3D: Galaxy and Brain, under Scenes in Layout on the Graph tab, each a small picture of your own notes. Islands, City, Spiral and Ocean join them once Show new looks is on in Settings, Appearance.\n"
            "## Galaxy\n- The best-connected notes are near the centre and the rest go round them on orbits.\n"
            "- Orbits, in Options, puts the newest notes in the middle instead.\n"
            "## Brain\n- Each category has its own part of the brain, as big as its share of your notes.\n"
            "## Islands\n- Each category is an island. The better linked a note, the higher it stands on its island. One with no links is adrift.\n"
            "## City\n- Each category is a district and each note a building, as tall as the note is long. More lit windows, more lately changed.\n"
            "## Spiral\n- Time as a stair, oldest at the foot. One turn is an hour, a day, a week, a month or a year, by how long you have kept notes.\n"
            "- When most notes share one date, each has a step of its own.\n"
            "- Notes from the same time of the month or year stand in line, and a busy stretch bulges.\n"
            "## Ocean\n- Notes you changed lately float, and those left alone sink.\n"
            "## The card in the corner\n- It says what you are looking at and finds one thing for you, such as the tallest building.\n"
            "- Tour visits note after note. Back to takes you to the layout you came from. The arrow folds the card. Lost? Fit to screen brings the scene back.\n"
            "## Move about\n- Drag to turn it, and use the wheel or two fingers to zoom. The arrow keys go from note to note.\n"
            "- Point at a note to light its links and see its card. Press it to read it.\n"
            "- A wider glow is a note changed in the last week. In the City its windows are lit instead.\n"
            "- Search, the legend, filters and colours work as on the other layouts.\n"
            "## Tour\n- Take a tour, in the graph's ⋯ menu, visits the best-linked notes one by one.\n"
            "## Good to know\n- With reduced motion or Performance mode nothing glides or turns by itself.\n"
            "- A screen reader gets the map as a list. The Galaxy and brain screensaver shows the same shapes without a word."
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
            "Select several notes on the graph, then act on them all.\n"
            "## Three ways\n- Shift-click each one (again lets it go), or Shift-drag on empty map to draw a box.\n"
            "- Or on touch hold empty map, then drag a box, or add notes with a tap once one is selected; or on the keys, Shift+Space on each note.\n"
            "- In Treemap and Tessellation a category's name bar selects all its notes.\n"
            "## The bar\n- A bar at the map's foot offers Pin, Unpin, Tag, Link together, Link to one, Unlink and Mind map; on a phone some are in its menu.\n"
            "- Each of those can be undone.\n"
            "- Esc on the map, or the bar's X, clears the selection."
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
            "join loose cards", "cards not joined", "make cards branches", "not joined yet",
        ),
        "body": (
            "A branch can have its own structure, as in XMind.\n"
            "## Structure a branch\n- A topic's menu, Structure, lays out the branch as a logic chart, org chart, tree table, timeline or fishbone.\n"
            "- It also offers both sides, a tree to the right or left, or radial. The rest keeps its layout.\n"
            "- The branch is laid out as one block, so nothing else overlaps it; Follow the map's layout takes it back.\n"
            "- {keys:undo} undoes it in one step.\n"
            "## Boundaries and notes\n- To box topics that are not one branch, select them (Ctrl-click or a box) and choose Draw a boundary round the selected topics in the topic's menu or {keys:palette}.\n"
            "- Box this branch has a Fill the boundary row that cycles seven colours.\n"
            "- Add a sticky note… pins a short note beside a topic. Both export with the map.\n"
            "## Cards that are not joined\n- A bar in free space offers to make loose cards and topics branches of the centre topic, in one press; {keys:undo} puts them back.\n"
            "- Its X leaves them as they are. It comes back for a new one, or when you choose Make loose cards branches in the More sheet.\n"
            "## Find a command\n- To find any command of a board or map by name, type in the filter field at the top of the More sheet."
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
            "Choose how a map's lines and topic shapes are drawn.\n"
            "## Line style\n- Format, in a map's top bar: under Lines, Shape draws every line Curved, Straight or Elbow.\n"
            "- Elbow is right angles with rounded corners. A topic's own line Shape still wins.\n"
            "## Line ends and shapes\n- Point at a line or select a topic, and each end shows a hollow dot.\n"
            "- Drag it round the topic to choose the side the line leaves or enters; it stays there when topics move.\n"
            "- Double-click the dot, or the topic's menu, Lines, Line ends: back to Auto, to let the layout choose again.\n"
            "- A topic's Box picker offers Rounded, Pill, Box, Ellipse, Circle, Hexagon, Diamond, Cloud, Chevron, Underline and Plain, the words kept inside the shape.\n"
            "- {keys:undo} undoes each change."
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
            "A callout is a few words in a bubble over a topic, as in XMind.\n"
            "## Callouts and labels\n- A topic's menu, Topic, Add a callout… writes it. Double-click the bubble to change it.\n"
            "- Remove the callout is in the same menu.\n"
            "- Add labels… in the same group writes up to eight short tags, separated by commas, as a row under the words.\n"
            "- Double-click the row to change them.\n"
            "- A label whose verb does not agree (He have a plan) gets a double line.\n"
            "- The topic's menu offers the fix as one Undo step. It is checked on this computer.\n"
            "- The map makes room for all three when it is laid out, and the exports keep them.\n"
            "## Stamps\n- A stamp…, under Add in the topic's menu, adds a vote, heart, star, agree, question or hot, with a count after the labels.\n"
            "- Press a stamp on the topic to add yours, or again to take it back.\n"
            "- Right-click a stamp (or hold it, or press Shift+F10 on it) for Remove one and Clear all; Undo brings either back.\n"
            "- Clear the stamps, in the topic's menu, takes them all off."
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
            "The current layer works as in draw.io.\n"
            "## Draw on a layer\n- In a board's sidebar, Layers (also {keys:palette}, Board layers), press a named layer's name.\n"
            "- Everything new then goes on it, drawn, typed, pasted, imported or placed. Its row is tinted.\n"
            "- Press the name again, or its ⋯ menu's Stop drawing on it, for no layer.\n"
            "- A hidden or locked layer takes nothing new.\n"
            "- Undo brings a deleted item back on the layer it was on.\n"
            "## Order layers\n- Top is in front. Drag a layer row, or press Alt+Up and Alt+Down, to restack it.\n"
            "- The same menu has Bring the layer to the front and Send the layer to the back (items keep order).\n"
            "- Duplicate the layer copies it to a new layer, in one Undo."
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
            "Double-click a grouped item (or {keys:palette}, Edit inside the group) to edit inside it.\n"
            "## Inside a group\n- The rest of the board dims and cannot be clicked, swept or reached with Select all or Tab.\n"
            "- The group's own items select one at a time.\n"
            "- Escape leaves it.\n"
            "## Panel layouts\n- Panel layouts, in the View menu, save which panels are open under a name, and switch between up to eight.\n"
            "- That covers the context bar, overview, search, Format and the sidebar with its tab. They are kept on this device."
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
            "Tag items, collapse or stack frames, and find within one.\n"
            "## Tags\n- Select a shape, drawing, connector or object and type words in the Format panel's Data tab.\n"
            "- Enter adds, a comma adds several, press a tag to remove it. {keys:palette}, Edit tags does too.\n"
            "- In the find bar (Ctrl+F) the tag list shows only one tag and dims everything without it; closing the bar clears it.\n"
            "## Frames\n- A frame's Collapsed switch in the Format panel, or {keys:palette}, Collapse this frame, folds it to its title bar.\n"
            "- It hides what it holds and shows a count. Expand puts it back, and export and presenting skip hidden items.\n"
            "- A frame is outlined while you carry an item over it.\n"
            "- Padding is the space between a box's edge and its words, or a frame's edge and its contents, in pixels.\n"
            "- Stack makes a frame a lane: its contents stay in one column, 16 pixels apart (or its Padding).\n"
            "- Add, move or resize something inside and the column closes up and the frame grows, as one Undo step.\n"
            "## Find\n- The find bar's frame button limits matches and Replace all to the frame holding the selection or the middle of the view."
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
            "Subscript and superscript on a board work in a text box showing markdown and in a shape's text.\n"
            "## Raised and lowered text\n- Write H~2~O for a lowered 2 and x^2^ for a raised one, with no spaces. A doubled ~~ is still strikethrough.\n"
            "- To add them without typing the marks, select the words and choose Text style, then Subscript or Superscript.\n"
            "- While you type you see the marks; when you finish they turn into small raised or lowered characters, and an SVG or PNG export keeps them.\n"
            "## Maths\n- Put a formula between dollar signs, like $x^2 + \\frac{a}{b}$, and it is typeset on the board.\n"
            "- No space just inside the dollars, so \"$5 or $10\" stays plain. An export carries the source words.\n"
            "## Rich text\n- Rich text in a shape: select a drawn shape, open Format, Text, Label, More, and switch on Rich text.\n"
            "- Its words are then read as markdown: a dash starts a list and a deeper indent nests it.\n"
            "- Two stars each side make bold, one star italic, a backtick code, and [words](address) a link.\n"
            "- Links open in a new tab, and only web, mail and phone addresses work.\n"
            "- Labels you have not ticked stay plain.\n"
            "- An SVG, PNG or PDF export draws rich words as they look: rows, bullets, bold and italic."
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
            "Drawn shapes are a set of 40 outlines in the shape picker and in the Library tab under Drawn shapes.\n"
            "## Find them\n- Use Insert, Shape picker, or {keys:palette} and type the name.\n"
            "- They include cylinder, tube, cube, callout, step, UML actor and lifeline, folder, note, tape and document.\n"
            "- Also process, the flowchart and UML sets, arrows, brackets and isometric tiles.\n"
            "## Resize and import\n- Unlike a stretched picture, one is drawn again when you resize it, so a step keeps the size of its notch and a folder its tab.\n"
            "- Edit a point or turn it and it is stretched like any other shape from then on.\n"
            "- A draw.io file with shape=cylinder3, cube, step, umlActor and the rest brings them in as these shapes, and Export, draw.io writes them back."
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
            "Make and write things on a board without a pointer.\n"
            "## Make\n- Press N, T or F to hold the Sticky note, Text or Frame tool, then Enter to drop one in the middle.\n"
            "- Insert, Sticky note does too.\n"
            "- Ctrl+Alt+Y (or {keys:palette}, Repeat last move, turn or resize) does the last move, turn or resize again to what is selected now.\n"
            "- The first time you hold each tool on this device, a one-line hint says what it does.\n"
            "## Write\n- Tab walks the items. Enter on a selected text box or sticky puts the cursor at the end of its words.\n"
            "- Enter or typing a letter or digit writes in a selected shape. Press Escape first to use a tool key.\n"
            "- Escape leaves the words."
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
            "The pen and the marker draw smoothed ink.\n"
            "## Smoothing\n- The line is evened out, and with a pen or stylus it is thicker where you press harder.\n"
            "- With a mouse or a finger the width follows how fast you draw.\n"
            "- A dashed pen keeps the plain stroke.\n"
            "- A free line or arrow with a hollow end (diamond, circle, square) stops at the end's edge instead of running through it.\n"
            "## Clean up\n- Select a pen stroke and choose Clean up the drawn shape in {keys:palette}.\n"
            "- A line, arrow, rectangle, ellipse, triangle or diamond stroke becomes that shape, as one Undo step.\n"
            "- A scribble that is none of them stays as it is.\n"
            "## Replay\n- Replay the pen drawing, in {keys:palette}, brings the strokes back one by one in the order you drew them.\n"
            "- With reduced motion on, it skips to the finished board.\n"
            "- Export, GIF saves the same thing as an animated picture.\n"
            "- The Format panel's width control and turning a pen stroke work on smoothed ink too, each as one Undo step."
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
            "The hand-drawn look, as in Excalidraw: in the board's settings (View, Background, grid and page), Drawn as by hand draws every shape and connector with rough strokes, the same each time it is drawn.\n"
            "## One shape\n- One shape can differ: its Format panel's Style tab has Hand-drawn.\n"
            "- The pen and the highlighter are drawn as you drew them, and a mind map keeps its own lines.\n"
            "- Exports keep the look."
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
            "Finishing touches on a board are in the Format panel.\n"
            "## Effects\n- Text shadow (Text, Paragraph, More) puts a soft shadow behind the words of a shape or a text box.\n"
            "- Glass adds a glossy sheen to a drawn shape, next to Shadow.\n"
            "- Glass covers the top half over fill and line, and never takes a click.\n"
            "- Picture, under Fill's More, pours an image you choose into a drawn shape, cut to its outline; the x beside it takes it out.\n"
            "- Flip mirrors a sticky, a picture or a frame left to right or top to bottom, and a sticky's words stay readable.\n"
            "- A frame has an Opacity slider.\n"
            "- Opacity under Effects sets how see-through any whole item is.\n"
            "- Shadow has Offset X and Y and a blur, in pixels, for how far the soft shadow sits.\n"
            "## Status line\n- The View menu's Status line shows the zoom, the tool and how many items are selected; it is off until you switch it on."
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
            "A table on a board, as in draw.io: Insert, Table places three rows of three cells, the first a header.\n"
            "## Type in cells\n- Double-click a cell to type in it; Tab and Shift+Tab go to the next and previous cell, Enter keeps the words, Escape drops them.\n"
            "- Resize it by its handles; columns and rows share the size equally until you drag a line.\n"
            "## Rows, columns and merging\n- Right-click a table to add a row or column, widen or narrow, make widths or heights equal, or delete.\n"
            "- The menu acts at the cell pressed last. It also has First row as a header and Striped rows.\n"
            "- Drag a line between two columns or two rows to size them, one Undo step per drag; the menu rows do the same from the keyboard.\n"
            "- Shift-click a second cell to pick a block, then Merge cells joins them into one cell with their words.\n"
            "- Split cell on a merged cell undoes it.\n"
            "- In the Format panel, Header row sets the first row in bold on a tint, and Striped rows tints every other body row.\n"
            "- Exports keep both.\n"
            "## Paste and connect\n- Paste a Markdown table (pipes and a dashed rule) or cells copied from a sheet onto the board and it becomes a table.\n"
            "- Dragging a connector's end over a table shows a connection point at each side of every row.\n"
            "- Add or delete a row and connectors on the rows below stay on the same row."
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
            "Edit a shape's corners and its connection points.\n"
            "## Draw a polygon\n- Insert, Polygon draws a new one: click each corner, double-click or press Enter to close it (Backspace takes the last corner back, Escape cancels).\n"
            "- It is one Undo step and its corners are connection points.\n"
            "## Edit corners\n- Edit shape points, in a straight-sided shape's More, the right-click Arrange and {keys:palette}, shows a square handle on each corner.\n"
            "- Drag a handle to move that corner (it snaps to a grid that is on), or press the outline to add one and drag it.\n"
            "- Press a corner without moving to take it out; three stay.\n"
            "- The connectors on the shape follow.\n"
            "- Each change is one Undo, Escape during a drag puts the corner back, and Escape otherwise finishes.\n"
            "- A shape with curves, an open line or two outlines has no corners to edit.\n"
            "## Connection points\n- Connection points are separate: Format, Arrange, Connection points lists them.\n"
            "- Pick one to hold it On outline, so it stays on the edge when resized, or nudge it by pixels.\n"
            "- You can add one or remove the chosen one (Enter on Add puts one after the chosen point).\n"
            "- Each change is one Undo step, and a draw.io file's points, with pixel offsets, come in and go back out."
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
            "A live Mermaid diagram on a board: Insert, Diagram, Diagram builder... opens the block editor on a sample; Done places it, shaped to its drawing.\n"
            "## Make and edit\n- It is any Mermaid diagram (flowchart, sequence, class, state, Gantt, pie and the rest), drawn as a note draws it and redrawn with the theme.\n"
            "- Select it, and the Format panel's Style tab sets Fill colour, Fill opacity and Line opacity.\n"
            "- Both opacities run 0 to 100, where 100 is solid, and the boxes redraw.\n"
            "- Double-click it to change it in the block editor (Source is one button away); a mistake shows the reason in the box instead of a picture.\n"
            "## Turn into shapes\n- Turn into shapes, in the editor's ... menu, replaces a flowchart, state, class or sequence diagram.\n"
            "- Its shapes and connectors move one by one, and {keys:undo} puts the diagram back.\n"
            "- Insert, Diagram, Mermaid, draw.io or board SVG brings a diagram in as shapes straight away.\n"
            "- A Mermaid style line's fill and stroke colour the shape, and a linkStyle stroke its connector."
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
            "The Diagram builder makes a flowchart, mind map, timeline, sequence, Gantt, pie, state, class or ER diagram from blocks. Mermaid is only its file format.\n"
            "## Open the builder\n- Every door is the same Diagram builder row and icon. In Documents and the Library's document list, it is the flow arrow beside New.\n"
            "- {keys:palette}, Diagram builder, and Find anything, Tools and features and Quick access list it too.\n"
            "- Over a note, document or Chat box, use Insert, or / then diagram. Done saves a diagram file and draws it through a link to it.\n"
            "- Over a board or a mind map, Insert, Diagram, Diagram builder adds a diagram object to double-click later.\n"
            "- In the Library's Create, New, Diagram, and elsewhere, the builder opens empty, and Done saves a new diagram file.\n"
            "- Open an existing diagram there lists yours.\n"
            "- Cancel changes nothing.\n"
            "## Move and connect blocks\n- On a flowchart, the picture outlines the block you point at and the ones picked.\n"
            "- Drag a shape from the Add strip onto the picture. Onto a block, it adds after that block and connects them.\n"
            "- Drag a block on the picture to move it. Drag on empty space to pick the blocks you touch.\n"
            "- Shift adds, Shift+click toggles, and Space and drag, or right-drag, pans.\n"
            "- Drop onto a group's box to add or move into it.\n"
            "- Point at or pick a block for four round handles. Drag the round handle to another block or group to connect them.\n"
            "- Drag it to empty space for a new connected block. A click on one adds a joined block (Enter, then click, connects).\n"
            "## Rename and menus\n- Double-click a block, an arrow or a group's border or title to rename it in place; click a group's border or title to pick it.\n"
            "- Right-click a block, arrow or group (long press on a phone) for a menu.\n"
            "- A picked arrow takes Enter to change its words and Delete, and a dot at either end drags to another block.\n"
            "- A connector row's words (or Enter) go to its block; its ... opens the menu."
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
            "Edit a diagram as blocks.\n"
            "## Choose the view\n- Picture opens first, blocks at its left.\n"
            "- List gives the blocks list the room instead. Source and Split show text. Ctrl+Z undoes either.\n"
            "- A divider sizes the blocks and the picture (drag or arrows; Shift for more).\n"
            "- Direction (a menu) turns the flow (... on a phone).\n"
            "- The corner bar zooms (Zoom in, Zoom out, Fit), as do Ctrl+wheel and pinch. Shift+arrow keys pan.\n"
            "- Its percentage is typeable; 100% is the drawing's own size.\n"
            "## Add and connect blocks\n- Add a block: N, a shelf tile or Add.\n"
            "- /diagram opens the builder in a document.\n"
            "- Add shows the last shape you used: press it to add one, or press its arrow for every shape and its key.\n"
            "- Connect to... on a block draws an arrow: pick a block, or type a new name to make it.\n"
            "- Press or drag a block from the shelf onto the picture to join the nearest box (touch: hold).\n"
            "- Drag a block: another's top or bottom puts it before or after, its middle joins them, a group's body takes it inside.\n"
            "## Change blocks\n- A block's connector reads Start to Next and its label.\n"
            "- The shape swatch picks it.\n"
            "- An empty one lists three steps: Add a shape, Name it, Connect it.\n"
            "- Shift+click picks a range, Ctrl+click adds one; Escape lets go of the pick.\n"
            "- The bar has Delete, Duplicate, Box them, Select all, Clear. Any picked grip moves all.\n"
            "- Long press for a block's menu.\n"
            "- Kind asks before it clears blocks.\n"
            "## Keys on a block\n- Arrows walk, Enter renames, N adds a Box, 1 to 9 the other shapes, Shift+N the last one.\n"
            "- G adds a group, C or J joins, K colours, ? lists keys, Delete removes.\n"
            "- Alt+Up and Alt+Down reorder, Alt+Right nests, Alt+Left lifts.\n"
            "## Suggestions\n- Suggest (... on a phone) starts one: Templates (then Use this template), From my notes, Describe it.\n"
            "- Describe it is dimmed with no model.\n"
            "- A blank diagram takes it whole. Others get ghosts: Tab takes one, Shift+Tab lets it go.\n"
            "- Enter adds those taken, Escape drops them, Ctrl+Z undoes the whole addition.\n"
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
            "The list, Your blocks, in the order the chart flows, sits beside the picture.\n"
            "## The blocks list\n- Its foot has Add block and Connect.\n"
            "- A block sits under the one that points at it, indented where it branches.\n"
            "- A block made by Connect to... lands under its siblings, as in an org chart.\n"
            "- Add block joins the new box to the picked (or last) one.\n"
            "- Alt+Up and Alt+Down swap a block with its neighbour in the chain (a branch says to drag its grip).\n"
            "## Arrows and selection\n- A block's arrows share one line under it. Press one for its menu: the line, Colour… and Reverse direction.\n"
            "- The line can be arrow, line, dotted, thick or Both ways.\n"
            "- With two or more blocks picked, the bar also has Colour (K) and Connect, which draws an arrow from the first picked to the second.\n"
            "- On a phone, once there is an arrow (another kind: a block), Blocks list opens the list as a sheet.\n"
            "## The picture\n- Fit stops at readable text and the picture scrolls past it.\n"
            "- In the picture an arrow key picks the box that way, reading aloud its name and arrows, and Shift with an arrow moves the picture.\n"
            "- A tall chart in a wide pane offers Turn it sideways once. Direction is a menu of Down, Right, Up and Left.\n"
            "- Shift+press turns back. [ and ] fold the list and the picture to a rail.\n"
            "- On the picture, Enter names the picked box, Shift+Enter adds a joined box and Alt+Enter a sister.\n"
            "- Ctrl+D copies, Ctrl+A picks all, Delete removes and Ctrl+F or / finds by name.\n"
            "- Double press empty space: a new box.\n"
            "## Source and the bar\n- In Source, Tab indents and Shift+Tab takes it back, Escape leaves the text, and Ctrl+Z steps the blocks' history.\n"
            "- A red line number is the line an error names, and its note has Undo the last edit.\n"
            "- Ctrl+Space lists words; Enter takes one.\n"
            "- In the bar Left and Right walk the buttons; the ... menu has Look, Save as and Copy as.\n"
            "- New diagram's Title names the document Done makes.\n"
            "- Left blank, it is the kind and first label, such as Flowchart: Start, with (2) after a taken name."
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
            "The \"/\" menu's Chart takes pasted values (a label and a number a line, or CSV).\n"
            "## Make one\n- It draws a bar, line, area, pie, scatter, histogram or table chart.\n"
            "- It is drawn in the note as you write. Its pencil opens the chart maker on it, its bin takes it out.\n"
            "- Save as, over the chart, keeps a PNG picture, an SVG drawing or the numbers as CSV.\n"
            "## Ask Chat or Ask\n- Chat and Ask draw one too: \"chart this:\" with the values after it, or after an answer that lists them.\n"
            "- \"chart my notes on running\" charts the measure those notes share, one point a note.\n"
            "- The answer's Save as a note keeps it as a chart block."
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
            "Blocks draw flowcharts, mind maps, timelines and sequence diagrams.\n"
            "## Choose the kind\n- Kind, in the Title row (first in the toolbar elsewhere), is a menu of Flowchart, Sequence, Mind map and Timeline, each with a small picture.\n"
            "- One starts an empty diagram of that kind.\n"
            "- The source's first word says the kind, and the bar offers its blocks.\n"
            "- Box this block (its ... menu) or Box them (picked blocks) groups them.\n"
            "## Blocks by kind\n- A mind map has a branch and a leaf (B and N) under its centre. A second Branch in a row sits beside it.\n"
            "- A timeline has a section, a period and an event (S, P and E), events inside their period.\n"
            "- Sequence: actor, participant, message, reply, async, lost, note, loop, alt, opt, parallel, critical and break (A, P, M, R, Y, X, T, L, G, O, U, C and B).\n"
            "- A first message adds its two participants, an alt its “else”, a parallel its “and”.\n"
            "## Edit parts\n- The pane works as a flowchart's: drag a block to move or nest it, double-click a name, the ... menu, arrows, Enter, Delete, Alt+arrows, Ctrl+Z.\n"
            "- On a sequence, mind map or timeline picture a press picks a part, a double press, Enter or F2 renames it.\n"
            "- Delete removes it and Alt+Up or Down moves it. A mind map or timeline part dragged onto another lands before, after or in it.\n"
            "- On a sequence a head dragged sideways reorders, and a drag from one lifeline to another adds a message.\n"
            "- The + at a gap opens the Add menu.\n"
            "- From the keyboard, Insert in the blocks list adds a step under the selected one, + on the picture.\n"
            "## What it cannot show\n- A line the blocks do not show stays put.\n"
            "- A diagram the blocks cannot read opens in Source with its picture.\n"
            "- That means a second mind map centre, a sequence box, or over 120 blocks.\n"
            "- A suggestion of its own kind arrives as ghosts to take.\n"
            "- One of another kind says so and is left out when the diagram has blocks, and replaces a blank one.\n"
            "- Hand-drawn look, under Look in the ... menu, sketches any; press it again to take it back."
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
            "A Gantt chart, pie chart, state, class or ER diagram is blocks too, and the bar offers that kind's own.\n"
            "## Edit the blocks\n- On a Gantt and a pie chart, Title is a block of its own, and a Gantt chart's Date format is another.\n"
            "- Press Title or Date format in the bar, then rename it like any block.\n"
            "- The source keeps what you wrote until you change that block.\n"
            "## Ask and suggestions\n- The Ask box works on all five: add task Test under Build, add slice Cats 30, set Review to 5d.\n"
            "- Or add transition from Idle to Done, or add relation from Order to Customer.\n"
            "- Suggestions list a slice named twice, an empty section, a second title, or a state, class or entity with nothing joined.\n"
            "- Each has a button that removes it.\n"
            "- Suggest, Templates has one starter per kind: Launch plan, Where the time goes, Order states, Shop classes and Shop data."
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
            "The block editor opens wherever a Mermaid diagram is drawn.\n"
            "## Open the editor\n- In a document's Live view, a diagram has an Edit as blocks button on its corner (always shown on touch).\n"
            "- The editor opens in a window you can move and size, and Done changes that diagram's fence alone.\n"
            "- Cancel, Escape and the X ask before dropping changes.\n"
            "- On a board, double-click a diagram object.\n"
            "- In Chat or Ask, a reply's diagram has Open as a diagram and a ... menu under it.\n"
            "- Type ![[name]] in a note or a document to draw that diagram there, with a line that opens it.\n"
            "- A note that holds only an embed is listed by the name of what it embeds.\n"
            "- /diagram and a board's Insert list your diagrams, then New diagram: an empty builder whose Done embeds that file.\n"
            "## Save and copy\n- That menu, a Live diagram's corner menu and the editor's ... menu have Save as (SVG, PNG) and Copy as (Picture, Mermaid, SVG).\n"
            "- A diagram's Library card menu has the same pictures.\n"
            "- Its page has Export in its head, and Download .mmd, in the ... menu, saves the text.\n"
            "- Save to Library, under Save as and beside Edit as blocks, keeps a copy as a diagram in the Library.\n"
            "- A notice offers to replace the fence with a link, or to link a board's diagram. Nothing changes until you press it.\n"
            "- Attach a Library diagram to Chat and the model reads its source; its card opens it.\n"
            "## Inside the editor\n- Source, beside Cancel, shows the text with the picture. A diagram blocks cannot draw, or over 120 blocks, opens there.\n"
            "- The palette's New diagram window opens on a three-box starter; Clear, in the ... menu, empties it.\n"
            "- Tab adds a joined box on the last box; on any other, Tab moves on.\n"
            "- Shift+Tab selects its source, F6 leaves the blocks and Ctrl+Enter keeps the diagram.\n"
            "- The Keys button in its foot, or ? outside a text field, lists every key.\n"
            "- On a phone, and in Sequence, Mind map and Timeline, the shapes are one Add button that opens a sheet.\n"
            "- There, pinch to zoom, drag to move, double tap to fit."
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
            "Ask, at the top of a flowchart's blocks list, changes it from a sentence.\n"
            "## Ask for a change\n- Try add Refund after In stock? No, or rename Warehouse to Fulfilment.\n"
            "- You can also connect one block to another, move a block into a group, or remove one.\n"
            "- With no model a rule reads it; with a model on, the model writes the same kind of change.\n"
            "- It shows what it does first, with added in green, removed in red and dotted, and changed in amber.\n"
            "- Apply makes it (Ctrl+Z undoes it in one step); Discard leaves the diagram as it was.\n"
            "- A mind map, timeline or sequence has Ask too: add Rent under Budget, add event Launch under 2024, add message Pay from Shop to Bank.\n"
            "- Rename, move and remove work there too.\n"
            "## Suggestions\n- Suggestions, under Ask, opens like a fold (its arrow turns) and lists what looks wrong.\n"
            "- It finds a decision arrow with no words, a decision with one way out, and a block with no way out or joined to nothing.\n"
            "- It finds blocks with the same words (one row numbers them) and a group holding one block.\n"
            "- Each row's button shows its fix the same way.\n"
            "- For a mind map, timeline or sequence it finds a topic repeated, a period with no events, a participant that never sends.\n"
            "- Suggest, Templates lists the ones you use most first.\n"
            "- On a diagram with blocks it offers Add its blocks (as ghosts) or Replace the diagram, which Ctrl+Z undoes.\n"
            "## Versions\n- On a diagram document every Apply is a named version (AI: added Refund).\n"
            "- Versions..., in the ... menu, lists them. Tick two to Compare, or one to compare it with now.\n"
            "- Restore puts one back, and Named only hides the plain saves."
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
            "Edit data, as in draw.io, keeps named values on an item.\n"
            "## Add values\n- Select one shape, line, connector, text box, picture, frame or table and open the Data tab.\n"
            "- Edit data in the command palette does too.\n"
            "- Add a property gives a name and a value; a name starts with a letter.\n"
            "- Changes save as you leave a field, each one Undo step, and the values stay with the item.\n"
            "## Use them\n- Type %name% in a shape's or connector's words to show that value. A name it lacks stays as typed.\n"
            "- %date% shows today's date and %page% the frame's title, unless the item has its own value.\n"
            "- A shape or connector can take a Tooltip, shown when the pointer rests on it.\n"
            "- Find on the board reads the values too.\n"
            "- Style as text (Ctrl+E) shows the item's look as JSON; Apply style checks it and saves it as one Undo step.\n"
            "- Properties are kept in exports too.\n"
            "- Style as text leaves out the path, ends, words and properties."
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
            "Every colour button on a board opens one menu.\n"
            "## Fill and border\n- For a shape it names both, Fill and Border, with a dot of each: press the other to set it instead.\n"
            "- Same as fill (or Same as border) makes them one colour and Swap trades them, each one Undo step.\n"
            "- Filled off keeps the fill's colour and Filled on brings it back; From screen (where the browser has it) takes any colour on the screen.\n"
            "- A fill that is off shows dimmed; picking a colour turns it on.\n"
            "## Pick a colour\n- Recent holds your last eight picks on this device, above the board's colours.\n"
            "- Palettes you saved from the Library show below the board's colours, one row each, then 24 preset and 40 more colours.\n"
            "- Custom takes a colour typed or pasted: a hex box (#rgb, #rrggbb, #rrggbbaa, rgb() or hsl()) and Red, Green and Blue boxes.\n"
            "## Opacity and defaults\n- Opacity, a slider and a number, sets how solid the colour is, for a fill, border, line or text.\n"
            "- Pick from the board is the eyedropper: the next click takes a colour, and Escape stops it.\n"
            "- From a shape it takes the fill, or the border with Alt or Take a shape's border. Lines, text and buttons work too.\n"
            "- Ctrl+Alt+D (Set as default style) keeps this look as the board's default for new items.\n"
            "- It applies to shapes, connectors, text boxes and pen strokes. Clear the default style undoes it.\n"
            "- Highlighter strokes take the default style too."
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
    "board-effects": {"title": "Text shadow, glass, picture fill, flip, frame opacity and the status bar", "path": "A board's Format panel, Style tab; the View menu, Status line"},
    "board-hand-drawn": {"title": "The hand-drawn look", "path": "A board's View menu, Background, grid and page"},
    "board-current-layer": {"title": "The current layer", "path": "A board's sidebar, Layers"},
    "board-group-edit": {"title": "Edit inside a group, and panel layouts", "path": "A board's View menu, Panel layouts"},
    "board-drawn-shapes": {"title": "Drawn shapes: cylinder, cube, step, actor", "path": "A board's Insert menu, Shape picker, or the Library tab, Drawn shapes"},
    "board-text-more": {"title": "Subscript, superscript and maths on a board", "path": "A text box or a shape's text, type H~2~O or x^2^"},
    "board-structure": {"title": "Tags, collapsing a frame and finding in one frame", "path": "A board's Format panel, Data tab"},
    "board-ink": {"title": "Smoothed pen, Clean up, replay and GIF", "path": "A board's pen or marker; Ctrl+K, Clean up the drawn shape or Replay the pen drawing"},
    "board-keyboard-create": {"title": "Making and writing without a mouse", "path": "A board, Keys and controls"},
    "mind-map-structure": {"title": "A structure per branch", "path": "A map topic's menu, Structure"},
    "mind-map-lines": {"title": "Map line style, line ends and topic shapes", "path": "A map, Format, Lines, Shape"},
    "mind-map-callouts": {"title": "Callouts, labels and stamps on a topic", "path": "A map topic's menu, Topic"},
}
