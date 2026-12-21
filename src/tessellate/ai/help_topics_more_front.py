"""The Guide's reference, part two, front: the first entries of `MORE_TOPICS`.

Moved out of `help_topics_more.py` whole (L-world-class-914, a pure move: text
and order unchanged); `help_topics_more.MORE_TOPICS` starts with `FRONT_TOPICS`,
so the Guide's order is the one it always had. Data only: no imports.
"""

from __future__ import annotations

FRONT_TOPICS: list[dict] = [
    {
        "id": "graph-categories",
        "keywords": (
            "graph category", "category on the graph", "select a category", "select a whole category",
            "category header", "category name on the graph", "treemap category", "tessellation category",
            "frame a category", "category menu graph", "select all notes in a category",
        ),
        "body": (
            "On the Graph, in the Treemap and Tessellation layouts, each category's name bar is a "
            "control. Point at it and it lights with a rim and a pointing hand. Click it to select "
            "every note in that category (Shift adds to what is selected), and the selection bar acts "
            "on them all, as it does after a lasso. Double-click it to zoom to that category. "
            "Right-click it, or hold it on a phone, for its menu: Select its notes, Frame it, "
            "Rename, Colour, Merge into, Split, Delete and Manage categories, the same as the Notes "
            "sidebar. From the keyboard, click the map, press C to step through the categories "
            "(Shift and C goes back), Enter to select the one lit, Esc to let it go. In Tree and "
            "Radial, the category's own dot does the same."
        ),
        "badge": {"label": "Graph", "tab": "graph"},
    },
    {
        "id": "companion",
        "keywords": (
            "companion", "corner companion", "buddy", "mascot", "sidekick",
            "little character", "character in the corner", "call back",
            "call it back", "hide the companion", "show the companion",
            "companion size", "the little guy", "rub the companion", "flip the companion",
        ),
        "body": (
            "The corner companion is a small character with a place of its own, "
            "like a house cat: it perches on a panel or a toolbar and rides with it "
            "as the page scrolls. Switching pages does not move it; it stays with "
            "its page, out of sight while you are elsewhere. After a few "
            "minutes apart it may walk over to you, and now and then it "
            "goes out for a while and comes back (Reduce actions on Normal). Stay "
            "here on every page in its menu keeps it in view on all of them. It keeps "
            "quiet company while you type, plays when you idle, naps when you are away. Choose who it is in "
            "Settings, Appearance, Atlas and faces, Corner companion: Off, "
            "You, The chat's persona, Atlas, or Your own character (a name and "
            "parts of its own). Companion size is Small, Medium or Large, or "
            "drag the handle at its corner (double-click it "
            "for Medium again); the size is marked On this device, so a phone "
            "keeps its own. Drag it onto a panel and that page "
            "keeps it there on this device; Tab to it and an arrow key "
            "moves it 16 pixels (Shift 64); throw it and it flies and stays put. "
            "Rub it and it leans in; tickle its belly, click its nose or shake it "
            "while carried and it giggles, sneezes or turns over dizzy "
            "(switches under What it does on its own). Hover anything it wears for what and why. "
            "Its large view (double-click it) has a row of things to ask of it: wave, cheer, hop, stretch, shrug or "
            "wiggle, and Atlas also juggles stars, reads its map and "
            "meditates. Right-click it, or press Shift+F10 on it, for its "
            "menu: Say hello, Enlarge, Stay here on every page, Let it choose "
            "its spot here, a size, Quieter (only blinks and looks; Livelier undoes it), "
            "Call back and reset its place, and Hide. Ctrl+Shift+Y, the command palette and Find anything show or hide "
            "it from anywhere, and the palette's Focus companion puts the keyboard on it. If it "
            "is ever out of reach, Call back (in the setting, its menu or the palette) brings it back."
        ),
        "badge": {"label": "Corner companion", "section": "appearance", "target": "avatar-buddy-row"},
    },
    {
        "id": "companion-activities",
        "keywords": (
            "what the companion does", "companion push-ups", "companion lifts weights",
            "companion drinks tea", "companion snack", "companion fishing",
            "companion activities", "companion hobbies", "companion journal", "companion stargazing",
            "companion blanket nap", "companion waters a plant", "companion puzzle",
            "companion nods", "companion little dance", "companion poses proud", "companion tiptoes",
            "companion sneezes", "companion hiccups", "companion hugs itself", "companion taps a foot",
            "companion chases a firefly", "companion counts stars", "companion naps on a card", "companion waves at the pointer",
            "companion looks down", "companion daydreams", "companion tinkers", "companion miffed face",
            "companion smirk", "pat the companion", "pet the companion", "companion bonk", "swipe the companion", "companion twirl", "companion cloud", "companion grabs an edge",
            "companion eats dinner", "companion blows bubbles", "companion knits", "companion rides the wind",
            "companion paper plane", "companion conducts", "companion sketches", "companion chases its tail", "companion leans on the edge",
        ),
        "body": (
            "On its own, Atlas does the same small things as the desktop companion: "
            "push-ups, dumbbells, tea, a biscuit, fishing, a journal, the stars, a blanket nap, watering a plant and a puzzle, "
            "a bowl of dinner, bubbles from a wand and knitting a strand of starlight, each with its eyes on the prop, and short "
            "gestures: a nod, a little dance, posing proud, a look down and tiptoeing, then a daydream, "
            "pacing, a made-up game, tinkering with a gear and dusting off, and a sneeze, a hiccup, a hug "
            "round itself and a foot tap, then a firefly chase, a little pile of stars counted, a nap on a note card and a wave at the pointer, "
            "a cloud pillow, a paper plane, conducting, sketching, kneeling to a sprout, leaning on the edge, a tail chase and "
            "stretch, a balance and a back float. A shake or a pout leaves it "
            "miffed for a moment, and a shrug a smirk. "
            "The loud ones (push-ups, dumbbells) wait for a lull. They are one group, \"Atlas does the "
            "desk companion's routines\", under Settings, Appearance, Corner companion, "
            "What it does on its own; Quieter keeps "
            "it to blinks and looks. Pat its head with slow dabs and it enjoys it (Lean into a rub or a pat), "
            "a fast swipe across it makes it twirl once (Turn upside down when shaken, twirl at a fast swipe), "
            "a hard throw into the top bar bonks it before it falls, throw it while it holds something (a cup, a rod, a journal) and the thing lies tipped over beside it for a moment, and a long way across the page is sometimes a ride on a "
            "cloud, in a bubble or on a gust of motes, as on the desktop. The hour counts: tea and stretches lean to the morning, bubbles, dancing and a snack to the afternoon, "
            "dinner and knitting to the evening, and the loud ones hold off at night. The long quiet ones keep to their hours, last a few minutes and come likelier in a mood that suits them. None of it with Motion off. To take hold of a panel's edge it leaps up from its feet and grabs."
        ),
        "badge": {"label": "Corner companion", "section": "appearance", "target": "avatar-buddy-row"},
    },
    {
        "id": "companion-remarks",
        "keywords": (
            "companion says something", "companion speech bubble", "companion talks",
            "what the companion says", "companion remarks", "companion messages",
            "companion popup messages", "companion mentions my notes",
            "companion reminder", "stop the companion talking",
        ),
        "body": (
            "Now and then, at most three times a day, the corner companion says "
            "something from your notes in its speech bubble: a reminder due within "
            "the hour or overdue, a note you may want back, a note from this day in "
            "an earlier year, a checklist item left unticked for over a month, two "
            "notes that disagree, a dated plan in the next week with no reminder "
            "(the bubble then offers Set a reminder), or a note that answers a "
            "question you asked. It is written from your notes with no model, never "
            "from a private note, and never about the same thing twice in a week "
            "(a disagreement only once). It stays quiet for 20 seconds after you "
            "type, with Motion off, while you carry it, or while it sleeps. To stop "
            "it, turn off Say something from your notes in Settings, Appearance, "
            "Atlas and faces, Corner companion, What it does on its own. Poking it asks it: each press says the next thing due, with its button, and a mood line only when nothing is. After you save a note, once it is filed the companion says Filed under and the category, with a Move button that opens the category list (the same switch silences it). After the app has been locked a few minutes the companion is at home on the lock screen; Settings, Account & security, Screensaver after the lock screen: companion home, companion at rest or off."
        ),
        "badge": {"label": "Corner companion", "section": "appearance", "target": "avatar-buddy-row"},
    },
    {
        "id": "companion-habits",
        "keywords": (
            "companion habits", "companion reactions", "companion reacts to search",
            "companion tilts its head", "companion double take", "companion shakes itself",
            "companion winces", "atlas looks around", "atlas hums", "companion mood time of day",
            "companion stretch at dusk", "companion morning wave", "atlas breathing",
            "stop the companion reacting",
        ),
        "body": (
            "Now and then the corner companion reacts to what you do: a puzzled tilt "
            "when a search finds nothing and a nod when the next one does, a double "
            "take when the pointer rushes past it, a shake once you put it down after "
            "carrying it a while, a nod on the hour and a stretch at dusk, a sleepy wave "
            "at your first key of the morning, a wave when you come back after ten "
            "minutes away, a shiver when the battery is low, a glance when the window is "
            "resized or goes fullscreen and a look back when it leaves, a nod when a long "
            "run of typing stops, a small nod when you send a chat message, and a small wince when a note goes to the bin. The desktop "
            "companion does the same on your desk. Atlas breathes quicker after a walk or a "
            "carry and blinks slower when sleepy, lets out a breath a moment after a start, "
            "its eyes take tiny steps while it looks at something, and its tail and trailing wisps "
            "swing down and back up after a landing. Any companion looks at a popup that "
            "lands on it before it steps out of the way, and cheers once for each round "
            "number your note count passes, such as 100, on the desk too. Catch it "
            "in the air with a click while it falls and it clutches, then relaxes once it lands. Atlas "
            "also has rare habits of its own: a look around, a hum, a settling breath "
            "and a second look at the pointer, each at most once in three minutes. Its "
            "moods follow the part of the day, brighter in the morning and quieter in "
            "the evening. None of it happens while you type, while Motion is reduced, "
            "or over something else it is doing. To stop it, turn off Little habits and "
            "reactions in Settings, Appearance, Atlas and faces, Corner companion, What it does on its own."
        ),
        "badge": {"label": "Corner companion", "section": "appearance", "target": "avatar-buddy-row"},
    },
    {
        "id": "companion-travel",
        "keywords": (
            "companion portal", "companion puff of smoke", "companion vanishes",
            "companion walks off the screen", "companion ducks under the bar",
            "companion moves too much", "companion distracting", "companion travels",
            "companion sneezes", "companion grooms", "companion sighs",
            "companion tumbles across the screen", "companion falls from the top",
            "showy entrances", "companion entrance", "companion settles",
            "companion in the way", "companion covers my text", "companion covers the button",
        ),
        "body": (
            "The corner companion travels rarely and never while you type or "
            "carry it. It never sits on a menu, a popup, the field you are "
            "typing in or the line your caret is on, and when the pointer rests "
            "on a control beside it, it steps aside. Drop it on a board shape or a mind map topic and it sits on its top edge, moving with the pan and zoom. Atlas and the animals "
            "decide the same way: Atlas keeps more room and plays less, a cat "
            "or an owl keeps its distance, a dog or a fox wanders more. When it has somewhere far to go it takes a calm way: it "
            "opens a portal and walks through (its pick for a long way, and its way out of a hard throw), vanishes in a puff of smoke or a "
            "burst of sparkles, rides a small cloud, floats over in a bubble, walks "
            "off one side of the window and comes in at the other. Never the "
            "same way twice in a row. On a new page it fades in where it rests "
            "or takes a few steps in its corner, and a new view in the same tab "
            "crossfades it to its new spot, and it glances at the new page rather "
            "than crossing it. Arriving it gives a little at the knees, waking it "
            "rises, and after a reaction it breathes out, never the same way twice "
            "running. To have it glide, walk on, tumble or drop in instead, turn on Showy entrances in Settings, "
            "Appearance, Atlas and faces. The rest of the time it sits, looks around, "
            "stretches, yawns, grooms, sniffs, sighs or shakes itself off. With "
            "Motion off, or Interface animations off, it only fades or "
            "stays put. Two seconds after your last move it can go still to save "
            "power: Motion at rest, in the same place, is still when idle (the "
            "default), alive on mains power only (still the moment you unplug), "
            "or always alive (which still goes quiet on a computer too slow for it). "
            "To keep it still, set Corner companion to Off in Settings, Appearance, Atlas and faces."
        ),
        "badge": {"label": "Corner companion", "section": "appearance", "target": "avatar-buddy-row"},
    },
    {
        "id": "companion-throw",
        "keywords": (
            "throw the companion", "flick the companion", "throwing the companion",
            "companion splat", "companion climbs", "companion hangs from the top bar",
            "companion went off the screen", "companion lies down", "companion slips off",
            "companion went off the top", "companion tumbles",
        ),
        "body": (
            "Throw the corner companion by letting go of it while it is still "
            "moving fast. It flies, bounces off the window's edges and stays "
            "where it lands, and now and then something else happens: it "
            "catches the top bar and hangs from it, grabs a panel's top edge "
            "and climbs on, catches the end of a panel as it falls past or "
            "slides off one and pulls itself up, splats against a side of the "
            "window and slides down to the panel below, or goes off one side and comes back on "
            "the other. How you throw it chooses: a soft toss lands near, a hard "
            "one sideways can go far or into a corner, and a hard one upwards "
            "can leave the top of the window and fall back in. A panel only "
            "catches it when it comes down slowly, and it may land, slide off "
            "or tumble and get up. It lands by how it was turned: on its feet, or flat on its back or belly, "
            "skidding a little, lying a moment and getting up to shake it off. On its feet it comes down soft after a short fall, in a stumble after a longer one and in a forward roll after a fast one. A side of the window squashes it flat for a moment as it bounces off, and holds it flat while it slides. A long drop makes it flail. Carry the panel it stands on, or scroll a list under it, fast and it is shaken off with a flail, then looks worried or miffed for a few seconds (not with Motion off). Once down it settles in its own way: sitting with its "
            "legs dangling or kicking, lying down, stretching, or swinging "
            "from the bar. Wherever it ends, it never covers a button: come "
            "down on one and it moves only to the nearest clear place. With "
            "Motion off, it simply appears where it lands."
        ),
        "badge": {"label": "Corner companion", "section": "appearance", "target": "avatar-buddy-row"},
    },
    {
        "id": "what-is-atlas",
        "keywords": (
            "what is atlas", "who is atlas", "what does atlas do", "what can atlas do", "about atlas",
            "meet atlas", "atlas assistant",
        ),
        "body": (
            "Atlas is the assistant inside Tessellate. It answers questions from your notes and cites them, "
            "files new notes, sets reminders, finds, tags, moves and links notes (a change that cannot be "
            "taken back waits for your Confirm), and opens the part of the app you name. Ask lives in Notes, "
            "Chat has its own tab, and Ctrl+Shift+A opens it over any tab, where its paperclip, a drop or a paste adds files as chips, saved only when you send. With no model connected it "
            "answers from your notes by itself. An empty Chat greets you with what is due today or your newest note, and its starters, some from your tags, ask in Chat."
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    },
    {
        "id": "atlas-look",
        "keywords": (
            "atlas look", "atlas style", "classic globe", "globe", "atlas character",
            "atlas's face", "atlas mood", "atlas moods", "masculine", "feminine",
            "what does atlas look like", "change atlas", "atlas avatar",
            "assistant avatar", "app emblem", "reply avatar", "chat avatar", "app logo",
        ),
        "body": (
            "Atlas is drawn as a small character of starlight with rings "
            "round its head, or, if you prefer, as the classic glowing globe: "
            "Settings, Appearance, Atlas and faces, Atlas style. Atlas look "
            "picks Masculine or Feminine, or Auto, which follows Face looks "
            "when that is set to one look and your own face's look otherwise; "
            "it is used everywhere Atlas appears, the dashboard mark and the "
            "chat's replies included. Assistant avatar, in the same place, swaps "
            "the face on the assistant's chat replies, the popup agent and the "
            "guide between Atlas and the app's animated emblem (it holds still "
            "under Motion off or with Interface animations off); other "
            "personas keep their own faces. Atlas's face follows the app's mood: "
            "thinking while an answer runs, happy when it lands, worried at an "
            "error, sleepy late at night. Enlarge, in the companion's menu or "
            "on any face, shows the full drawing; right-click the companion "
            "there to change who it is, its look or its size."
        ),
        "badge": {"label": "Atlas look", "section": "appearance", "target": "atlas-look-row"},
    },
    {
        "id": "faces",
        "keywords": (
            "avatar", "avatars", "generated face", "profile picture", "face looks",
            "avatar animation", "faces follow", "follow the pointer", "persona face",
            "dashboard mark", "faces", "blinking", "my face",
        ),
        "body": (
            "Every person, persona and chat gets a generated face, drawn from "
            "its name: a name that says a mood (\"sleepy wizard\") or an animal "
            "gets that face, and any other name still gets a character of its "
            "own, the same one every time, and each character wears a mood in "
            "its own way. Settings, Appearance, Atlas and faces: Avatar "
            "animation (Always, On hover, Off) lets faces blink and act out "
            "their mood, Faces follow the pointer turns eyes and heads toward "
            "your mouse, Face looks sets hair, brows and jaw (Neutral, "
            "Masculine, Feminine; never read from a name), and Dashboard mark "
            "swaps the dashboard's logo for a face. Your own face is in "
            "Settings, Profile, Your look: Shuffle redraws it, and Choose parts "
            "yourself sets any part by hand. Motion off stops the animation."
        ),
        "badge": {"label": "Atlas and faces", "section": "appearance", "target": "avatar-motion-row"},
    },
    {
        "id": "profile",
        "keywords": (
            "profile", "my profile", "my name", "display name", "your look",
            "shuffle", "change my name", "what to call me", "greeting name",
            "call me", "what you call me", "call me by", "make atlas call me",
        ),
        "body": (
            "Settings, Profile is you, kept on this computer: Your name (shown "
            "in the greeting and on your mark), Your look (your face, drawn "
            "from your name; Shuffle redraws it and Back to my name's own "
            "undoes that, Choose parts yourself sets each part), and About me, "
            "which Atlas reads for more personal answers only while \"Let Atlas "
            "read your name and About me\" is on. Delete my profile data clears "
            "it; answers just get less personal. Telling Atlas \"call me Sam\" "
            "sets Your name for you."
        ),
        "badge": {"label": "Profile", "section": "preferences"},
    },
    {
        "id": "tools-setting",
        "keywords": (
            "tools it can use", "which tools", "turn off a tool", "disable a tool",
            "small model mode", "run budget", "tool list", "tokens per step",
            "tools offered", "using a tool", "use a tool", "stop atlas using",
            "cut that reply short", "model size", "does atlas do sums",
            "skill.md", "tool command", "agent that runs commands",
        ),
        "body": (
            "Use these tools from another app, at the end of this section, is its own topic. "
            "A number Atlas would work out (a sum, a percentage, a conversion, a "
            "count of days) comes from the app's own calculator, Calculate, and a "
            "date in your words from Read text, so a small model computes "
            "nothing itself; Check answer finds any number its answer "
            "says that the notes do not, and Propose act shows a change as a card you confirm. "
            "Settings, Tools it can use (a row of buttons at the top jumps to Offered, Budget, Allowed or Other apps) lists the actions Atlas may take in "
            "Agent mode, grouped as Reads your notebook, Asks you first "
            "and Reaches the web; turn one off and it is never "
            "offered, or a whole group with its Turn all off. Every change "
            "asks in the chat: what and why, with Allow, Allow always for this chat "
            "(never for a removal, a web request, or after Atlas has read outside text) and Decline, which asks what instead. An edit "
            "marks each change to keep or skip. Once Atlas has read a web page, "
            "a file, or a note clipped or imported from outside, every web request asks too. How many are offered at once: Only "
            "what the message needs or Always send all of them, "
            "if Atlas misses a tool. Small model mode offers "
            "a small model one tool at a time (Auto decides from the model's "
            "name, On, Off). Run budget caps what one skill run may spend, in "
            "tokens per step and in seconds; 0 means no limit. A skill may also "
            "cap its own tool calls and steps; a run that passes a cap stops, "
            "says which, and keeps its changes for Undo. With small model mode "
            "on, a skill measured below 80% on small models shows Needs a "
            "larger model. In Agent mode a model below 8B (by its name) "
            "gets a short toolbox and a shorter step; 8B and up get everything."
        ),
        "badge": {"label": "Tools it can use", "section": "tools"},
    },
    {
        "id": "context-window",
        "keywords": (
            "context window", "context size", "context length", "num ctx",
            "window too small", "bigger window", "tokens window", "n ctx",
        ),
        "body": (
            "Settings, Models, Context window is how much the model can hold at "
            "once. Empty means auto: the model's own window, held back only by "
            "how much free memory the cache for that window would need, and the "
            "line under the box says the number in use and why. A number you "
            "type for a model always wins. With llama.cpp the server sets the "
            "window when it loads the model, so Tessellate follows the number "
            "the server reports; start it with a larger -c for more."
        ),
        "badge": {"label": "Models", "section": "models"},
    },
    {
        "id": "learned",
        "keywords": (
            "what it learned", "learned", "worked out", "derived", "forget everything learned",
            "learned from you", "filing accuracy",
            "read my notes now", "export what it learned", "check what it learned", "retired", "flagged",
            "while you were away", "disagree", "contradict", "answered later",
        ),
        "body": (
            "Settings, What it learned is what Atlas worked out by itself while "
            "reading your notes (a claim a note makes, a question it leaves "
            "open, two claims in different notes that disagree, a question a "
            "later note answers), where What it remembers is what you told it. "
            "The Dashboard's While you were away card counts each kind from the "
            "last read; a pair shows the other sentence and a button to open "
            "its note; other buttons link a disagreement, remind you on a date, or merge a repeated note. Every row "
            "says which note it came from, which model decided it and how sure "
            "it was. Edit a row and no later run overwrites it; delete one and "
            "it is never worked out again. What may run switches each kind off and says if it needs a model; "
            "Read my notes now runs it. Learned: manage, on Atlas's own cards, opens "
            "this pane. Check what it learned, on the bar, re-reads "
            "every claim and question against its note as the note says it now: it "
            "retires what no longer holds, each with its reason and an Undo (a note "
            "edited or deleted; a note tagged joke, quote, fiction, test or draft, "
            "or a sentence inside a quote or a list of questions and answers; a "
            "sentence you marked wrong; a repeat), and flags what needs your eye "
            "(two notes that disagree, a date that has passed), marked on the row "
            "with Check this line and Keep it. It also runs after each background pass unless its own schedule, at the top of the pane, is off, as a "
            "job in Settings, Background tasks with its lines, and as the skill "
            "Check what it learned. Export what it learned and Forget "
            "everything learned act on all of it and never touch your notes. "
            "The Learned from you line under the title counts your corrections "
            "and gives filing accuracy, the share of the notes Atlas filed that "
            "you left where it put them, older half of the last 200 against newer. "
            "Under it, Clear answers marked not right forgets those marks "
            "from Chat; they are kept only on this device."
        ),
        "badge": {"label": "What it learned", "section": "learned"},
    },
    {
        "id": "adapt",
        "keywords": (
            "adapt to me", "adapting to me", "adapts to you", "learned about me", "what it learned about me",
            "stop learning", "ignore what it learned", "forget what it learned", "reset what it learned",
        ),
        "body": (
            "Settings, Adapt to me lists everything the notebook learned from you, one group each: Filing corrections "
            "(notes you moved), Dismissed suggestions, Search lessons (notes you opened after a question), What it "
            "remembers and Answer style (how you asked it to answer). Every row says why it is there. The menu on a row "
            "edits it (where the group allows) or removes it; Reset on a group forgets the lot, and each change has an "
            "Undo. The Adapt to me switch at the top stops all learning and makes the app ignore what it learned; it "
            "keeps it, so switching on again brings it back. Private notes never feed any of it."
        ),
        "badge": {"label": "Adapt to me", "section": "adapt"},
    },
    {
        "id": "make-a-diagram",
        "keywords": (
            "make a diagram", "draw a diagram", "diagram of", "a diagram", "create a diagram",
            "diagram without a model", "flowchart", "draw a flowchart", "chart of my plan",
            "plan as a diagram", "map out", "visualise my notes", "visualize my notes", "kanban in chat", "quadrant chart in chat", "chart by week in chat", "sequence diagram in chat",
        ),
        "body": (
            "With no model, two places make a diagram. Library tab, Create, New mind map "
            "opens a map you type into (Tab adds a child, Enter a sibling), and its "
            "templates, Trip plan among them, start you with branches in place. "
            "Insert, Diagram, Mermaid diagram on a board takes a few lines of text and draws a "
            "flowchart, sequence, state, Gantt or pie chart live. A note's menu, under Atlas, "
            "Make a mind map, builds a map from that note's headings and lists. "
            "The Writing room's diagram needs a model for anything beyond a rule-made flowchart, timeline or mind map. "
            "Chat and Ask draw from your notes with no model too: a kanban of your checklist tasks, a chart of your runs by week, a quadrant of your projects by effort and value, or a sequence diagram of a note's steps. "
            "A diagram on a board can follow a Library diagram: it redraws from it, and if that "
            "diagram is deleted the board keeps its last picture and says so."
        ),
        "badge": {"label": "Mind maps", "tab": "library"},
    },
    {
        "id": "open-questions",
        "keywords": (
            "open questions", "questions view", "unanswered", "undecided", "still undecided",
            "answered by", "mark answered", "drop a question", "ask about these",
            "find questions", "generate questions", "read notes now",
            "questions without a model", "i wonder", "need to find out",
            "questions my notes leave open", "leave open", "left open", "unanswered questions",
            "questions in my notes", "questions i have not answered", "questions i haven't answered",
            "still unanswered", "left unanswered", "unanswered in my notes",
        ),
        "body": (
            "Notes, Questions lists the questions your notes ask in passing, "
            "your own ones only (not a quote, a prompt list, a script's line or a joke answered on the next line), "
            "found when Atlas reads your notes (Read notes now, which says how many it read and found, or on its own "
            "with background tasks on), grouped by note, newest note first: "
            "Open, Answered or Dropped, picked in the bar with a count on each. A "
            "note that asks any says so on its card (2 open questions); pressing "
            "that shows only its questions. A row says when it was asked; when a later note answers it, the row "
            "says so with the sentence, and pressing that line opens the note. "
            "Mark answered asks which note answers it and links the two notes; "
            "Drop puts a question aside; Reopen brings either back. With no "
            "model the reading is by rule: a sentence ending in a question mark, "
            "or one that says I wonder, not sure if, need to find out, should I "
            "or how do I; a later note on the same thing that states it marks it answered. Ask about "
            "these opens Ask answering from the notes with open questions only "
            "(Ask all notes under the box goes back). The Dashboard's While you "
            "were away card counts the open ones and names the oldest."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "goals-lists",
        "keywords": (
            "goals", "my goals", "lists", "my lists", "goals and lists", "checklist", "shopping list",
            "packing list", "to do list", "progress bar", "target day", "make a goal", "new goal",
            "new list", "tick off", "cross off", "how far am i", "finish a goal",
        ),
        "body": (
            "Notes, Goals holds your goals and lists. A goal has steps you tick "
            "off, a progress bar and an optional target day; a list is for anything "
            "you cross off. New goal takes a name, term, target day and steps; New list a name. The add "
            "line on a card adds a step, the box ticks it and the cross removes "
            "it. A card's menu renames, dates, finishes or deletes it. The bar filters them. "
            "Chat does these in words, no model needed, with "
            "Confirm and Undo: make a goal called Learn Spanish with steps vocab and "
            "verbs, add grammar to the Learn Spanish goal, tick vocab on the Learn Spanish "
            "goal, finish the Learn Spanish goal, delete the Learn Spanish goal, delete the list \"Groceries\", rename the goal Learn Spanish to Learn Italian; add milk to the shopping list, how far "
            "am I on my goals. With no model, "
            "what goals do I have lists each with X of Y done, and what's left on a goal "
            "names its open steps; with no goals here, notes tagged or titled goal answer. "
            "The Dashboard's Goals widget shows each open goal's progress; its target day is on the agenda and in the due count. "
            "Say a step with a day, like remind me about Fix the graph friday, and it becomes a reminder; ticking the reminder ticks the step. Link a note with link the Harbor report note to the Learn Spanish goal (or to a step: to vocab on the goal; unlink takes it off); a card lists its notes, and what notes are on the Learn Spanish goal answers. A list can repeat daily, weekly or monthly from Repeat in its menu: each period it rolls over: ticks clear, lines stay, past periods go under History; chat says make the Chores list repeat weekly, stop the Chores list repeating, what are my repeating lists. A goal has a term (short, medium, long or someday): set it from Term in the card's menu (No term clears it); the Term bar above the cards filters by it; chat says make the Learn Spanish goal long term, what are my long term goals."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "general-settings",
        "keywords": (
            "smart quotes", "link offers", "offer links", "auto clear",
            "empty the bin", "delete old chats", "chat history", "mute notifications",
            "general settings", "seasons", "hemisphere", "southern hemisphere", "summer", "winter", "state or region",
            "my birthday", "on my birthday", "date order", "day first", "month first", "12 hour", "24 hour", "clock", "before:", "first run preferences",
        ),
        "body": (
            "Settings, General sets how the calendar and dates read: First day of the week, Seasons, which half of the year "
            "summer, winter, spring and autumn mean (northern or southern hemisphere; automatic follows your language and region, "
            "so en-AU, en-NZ and en-ZA read summer as December to February), State or region (when your country has states: whose "
            "public holidays the Timeline calendar and dates like Labour Day use; Most states, the default, uses the day most states keep), "
            "Dates like 3/4 mean (day first or month first; automatic follows your region; answers say a day the same way round), "
            "Clock (a 12 or 24 hour clock everywhere), and My birthday, which \"on my birthday\" in a reminder uses. "
            "Search: Count the day itself in before: searches (off, before:2026-03-10 stops at the 9th). "
            "The welcome's preferences card offers the same choices once, and Skip passes them by. "
            "Bin: auto-clear binned notes, documents, reminders and OCR readings after a "
            "number of days. Chat history: delete saved chats after a number "
            "of days (0 keeps every chat; pinned chats are never deleted). "
            "Notifications: mute everything except reminders. Writing: New starts with (short notes, the default, or long "
            "documents: New then opens a blank document, which reads in a serif until you choose otherwise; the Notes "
            "tab's own New note button still makes a note; the welcome asks it too), smart "
            "quotes and dashes in documents, Check link text (spelling and grammar skip the words "
            "of a link unless it is on), Kinds of suggestion in a document's writing sheet (switch off style, "
            "punctuation, capital letters or word choice), and offers to turn a named note or document into a link "
            "(switch them off there, or press Never offer a link to this name on one offer; Offer them "
            "again brings every kept name back). Answer style moved to Settings, "
            "Personas, and Search relevance to Settings, Search and index."
        ),
        "badge": {"label": "General", "section": "general"},
    },
    {
        "id": "search-index",
        "keywords": (
            "search relevance", "search sensitivity", "tune search sensitivity", "minimum similarity", "above-average margin",
            "search engine", "semantic search", "embedding model", "re-index",
            "embedding models", "multilingual search", "change embedding model",
            "pull a model", "pull a model by name", "found on this computer",
            "uninstall embedding model", "reinstall embedding model", "cached models",
            "files missing", "model files incomplete",
            "rebuild search index", "search index", "search is wrong",
            "too many results", "too few results", "search feels too strict",
            "download search by meaning", "no thanks", "refuse download", "turn on search by meaning",
            "cancel install", "fastembed", "130 mb download", "search model download",
        ),
        "body": (
            (
                "Settings, Search and index. Search engine: the built-in one (recommended, about 300 MB "
                "of memory while open) or an Ollama model such as nomic-embed-text. "
                "The built-in one needs the fastembed package (ONNX Runtime, no PyTorch) and a small model "
                "from huggingface.co, about 130 MB in all. Nothing is downloaded without a yes: the first time a "
                "save needs it Tessellate asks once, with Download and No thanks, and search uses "
                "keywords until you say yes. The switch Download search by meaning turns it on later, "
                "or off (downloaded, it reads Repair search by meaning by itself); Settings, Packages keeps a manual Install. Changing the engine re-reads every note in the background "
                "(Background tasks shows it, with Stop); search uses the current model until "
                "the new one has read every note. Embedding models lists the choices, from MiniLM "
                "(smallest, fastest) and BGE Small (the default) to multilingual ones (Multilingual E5, "
                "BGE M3, Qwen3), with each one's size, languages, context and licence, and its state "
                "(Downloaded with its size on disk, Not downloaded, or Files missing, with Reinstall; "
                "Settings, Packages points here): Use switches in one press, and a model under other "
                "terms (EmbeddingGemma) links to them instead; each row's ⋮ has Use, Install or "
                "Reinstall, and Uninstall (refused on the model in use). Found on this computer lists "
                "embedding models already here (the Hugging Face cache, Ollama, LM Studio), with Use "
                "where Tessellate can load them and why not where it cannot. Pull a model by name takes a"
                " Hugging Face repo (owner/name) or an Ollama name and checks it online only when you "
                "press Pull. Search index: Rebuild search index after an update or a restore, or if "
                "search stops finding notes you know are there. Search relevance: Minimum similarity and "
                "Above-average margin; raise them for fewer, surer results, lower them if search feels "
                "too strict, and Reset to default undoes both."
            )
        ),
        "badge": {"label": "Search and index", "section": "searchindex"},
    },
    {
        "id": "search-engine-moved",
        "keywords": (
            "search engine moved", "engine moved", "upgraded from pytorch", "old search engine",
            "pytorch", "torch", "sentence-transformers", "old search files", "old model files",
            "remove old models", "free disk space", "why download again", "download again",
        ),
        "body": (
            (
                "After an upgrade from a version that ran search by meaning on PyTorch, the question about "
                "downloading it says the engine moved. The old model files do not work with the new engine, "
                "so it is one download (about 130 MB for BGE Small) that replaces them, asked first, with "
                "keyword search working meanwhile. Notes made with BGE Small or Multilingual E5 Small keep "
                "their search data; notes made with any other model are read again in the background. Once "
                "the new model is ready, Settings, Search and index, Old search files lists the old model "
                "folders with their sizes and Remove deletes one; in the packaged app it also removes PyTorch "
                "and sentence-transformers. Nothing else changes."
            )
        ),
        "badge": {"label": "Search and index", "section": "searchindex"},
    },
    {
        "id": "answer-style",
        "keywords": (
            "answer style", "concise", "detailed", "shorter answers",
            "longer answers", "answer length", "how long answers are", "personas off", "short answers", "friendly", "professional wording", "formal wording",
            "natural wording", "wording when no model", "composer voice",
            "voice", "playful", "plain answers", "neutral", "how atlas sounds",
            "insight", "patterns in answers", "what atlas adds",
            "long text in an answer", "wall of text", "folded text",
            "lines written from your notes", "personal wording", "plain greeting",
        ),
        "body": (
            "Settings, Personas, Answer style: how Atlas words its answers, "
            "Friendly (the default), Concise or Detailed, whichever persona is "
            "active; with no model, Concise answers with the first note alone "
            "and Detailed names more of your notes. Below it, How Atlas sounds with no model picks the voice "
            "it answers from your notes in without a model: Warm and concise "
            "(the default), Neutral, Playful or Plain, with a sample under it. "
            "The facts and the sources are the same in every voice: Playful "
            "words the lines that join them lightly, Plain uses the shortest "
            "ones, and your notes' own sentences are never changed. How long "
            "answers are is Short (one or two sentences), Normal (the default) "
            "or Detailed (a supporting sentence for each source), the same "
            "choice as the persona and length pill in the chat's composer bar; Personas off makes every "
            "answer drop persona voice, and keeps your personas for later. What "
            "Atlas adds of its own sets whether an answer about a topic ends "
            "with a pattern from your notes: Nothing, One line (the default) "
            "or Everything it finds; each Not right raises the bar. A long "
            "block in an answer from no model (the text read from a picture, "
            "say) is folded to one line, its first sentence and its length; "
            "press it to read the whole. A model's own answer is never folded; "
            "only its thinking is, under Thinking. Lines written from your "
            "notes (on by default) lets the dashboard greeting, the line under "
            "it and the companion speak about your notes; off, the greeting is "
            "a plain hello, the line shows your counts and the companion says "
            "nothing about your notes. Answers are not changed."
        ),
        "badge": {"label": "Answer style", "section": "personas", "target": "pref-style"},
    },
    {
        "id": "wrap-lines",
        "keywords": (
            "wrap lines", "wrap text", "wrap a table", "wrap code", "wrap a code block",
            "table scrolls sideways", "code scrolls sideways", "long lines in code",
            "wide table", "horizontal scroll", "don't wrap",
        ),
        "body": (
            "A wide table or a code block in an answer (and in a note's Read view) "
            "scrolls sideways. The Wrap lines button in the card's top bar, beside "
            "Copy, breaks the long lines instead, so nothing scrolls; Don't wrap "
            "(the same button, pressed) puts the scrolling back, which is what you "
            "want for code you mean to paste. Tables and code remember their own choice for the next one."
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    },
    {
        "id": "background-tasks",
        "keywords": (
            "background tasks", "running now", "what is it doing", "job", "jobs",
            "battery", "battery-efficient", "low power", "on battery", "plugged in", "save power", "quit the app",
            "quit tessellate", "quit memorymap", "stop the server", "close the app properly",
            "last run", "last ran", "background jobs", "job history", "did it run",
            "run now", "night shift", "stop a job", "cancel a job", "scheduled pass",
            "process log", "what did it do", "who started it",
            "what ran overnight", "when did i last back up",
        ),
        "body": (
            "Settings, Background tasks shows what the app is doing right now "
            "(re-indexing, downloading a model, installing packages, setting up "
            "search), each running job with a progress bar (a moving one when "
            "it cannot count its steps), how long it has run and who started it, "
            "with Stop on the jobs that can stop safely, and what has finished "
            "since it started, with how long it took. Every run, a chat answer "
            "or an Agent turn too, has its lines in a fold: what it searched, "
            "each tool it called, done; live while it runs. Background jobs lists every kind of job, the never-run "
            "ones too, with when it last ran and how it went; each scheduled "
            "pass (autonomous background AI, the night shift, the daily backup, "
            "resurfacing, the embeddings backfill, housekeeping) also says when "
            "it runs by itself and has Run now. Beside each "
            "control (Back up now, Rebuild search index, Find duplicates, the "
            "importers) a line reads, for example, \"Last run 2h ago, "
            "succeeded, 412 notes indexed\", with the exact time on hover; a "
            "failure says why in a few words. Ask \"what ran overnight\" or "
            "\"when did I last back up\" and the answer comes from these "
            "records, with times. Autonomous background AI is here too. Battery-efficient "
            "mode pauses background AI, heavy graph work and the moving "
            "artwork, and chat answers from your notes with no model, "
            "saying so in one line. Low power, in the same place, lets you choose "
            "what may run on battery and what may run when plugged in: animations, "
            "the moving background, background jobs and model warm-up. Quit Tessellate stops the app and its server properly, so "
            "the next start finds its port free."
        ),
        "badge": {"label": "Background tasks", "section": "tasks"},
    },
    {
        "id": "health",
        "keywords": (
            "health", "is my notebook ok", "integrity", "integrity check", "corrupt",
            "corruption", "last backup", "last error", "data folder size", "how big",
            "is it healthy", "check the database", "speed", "slow", "how fast", "speed budget",
        ),
        "body": (
            "Settings, About, Health says how the notebook is, each line dated: "
            "the last backup and when it was taken, the data folder's size, Files on disk (a bar of the notebook, attached files, pictures, backups and optional features), Files nothing uses (uploads no note, document, board or chat points at, counting the bin and older versions; Delete them asks first), what "
            "is running now, the last error in the log, and Integrity, whose "
            "Check now has the database check itself and counts the search index "
            "beside your notes. Speed's Check now times this notebook's searches, "
            "lists, boards and documents against the limits the app is held to, "
            "with this page's first paint. The palette's Health goes straight there. The "
            "app also gives the notebook file a quick check each time it starts, "
            "and if that fails it says so and points to the newest backup in Settings, Import & export."
        ),
        "badge": {"label": "About", "section": "about"},
    },
    {
        "id": "data-folder-check",
        "keywords": (
            "deleted files", "deleted a folder", "deleted my data folder", "missing file", "file missing",
            "data folder check", "check and repair", "repair", "deleted the database", "notebook file missing",
            "restore after deleting", "preferences.json", "robust",
        ),
        "body": (
            "Each start checks the data folder, and Settings, About, Health, Data "
            "folder check, Check and repair runs it again. A missing uploads, media "
            "or backups folder is made again, empty, and a missing backups folder "
            "gets a fresh backup. A settings file the app cannot read is kept beside "
            "itself and the defaults are used. A deleted or damaged notebook file is "
            "never replaced on its own: the lock screen offers the newest backup "
            "that holds notes, Restore backup or Start a new notebook, and a damaged "
            "file is kept aside. Attached files that are gone are listed with their "
            "notes; a full backup holds them. Only recording audio no recording names is deleted, by Check and repair."
        ),
        "badge": {"label": "About", "section": "about"},
    },
    {
        "id": "maintenance",
        "keywords": (
            "maintenance", "check this computer", "doctor", "doctor.sh", "doctor.bat", "start --doctor",
            "reinstall", "reinstall on next start", "rebuild", "venv", "reinstall.sh", "tools.sh",
            "launcher logs", "open the launcher logs", "desktop shortcut", "make a desktop shortcut",
            "uninstall", "uninstall steps", "remove the app", "how do i uninstall",
        ),
        "body": (
            "Settings, About, Maintenance runs the launcher's own actions from "
            "the app. Check this computer runs the checks doctor.sh and "
            "doctor.bat print (Python, free disk, the port, the model server, "
            "the notes folder, the last launch) plus the search model, web search (whether SearXNG answers) and other "
            "devices, each row with a tick, a warning or a cross and what to do, with a button for the repair where there is one (Start SearXNG, Open Models, Re-index). "
            "Reinstall on next start rebuilds the app's Python environment the "
            "next time start.sh or start.bat opens the app, the same as "
            "reinstall.sh; your notes, settings and models are not touched, and "
            "Cancel takes it back. A copy from the installer has no environment "
            "to rebuild: its Repair shortcut is the way. Open the launcher logs "
            "opens the folder the launcher writes to, and Make a desktop "
            "shortcut makes the one start --shortcut makes. Uninstall… never "
            "removes anything itself: it shows the steps and the command for "
            "this computer with Copy, and Export my notes first. These work "
            "only on the computer the app runs on; on a phone they are off."
        ),
        "badge": {"label": "About", "section": "about", "target": "maintenance-group"},
    },
    {
        "id": "activity",
        "keywords": (
            "activity", "activity panel", "what is running", "stop a job", "stop it",
            "stop the model", "unload the model", "free memory", "model in memory",
            "stop generating", "stop the answer", "agent runs", "running jobs",
        ),
        "body": (
            "Activity lists every job running now: indexing, a model loading or "
            "answering, imports, reading text, transcribing, backups and the "
            "agent's passes, each with a bar, its lines and Stop where it can stop "
            "part way; every model call is listed, on its own or inside the job "
            "that made it. Under it, what finished in the last half hour says how "
            "it ended, how long it took and when, with its lines. While anything runs, the status bar's job slot says how "
            "many and names the newest. Open Activity from it, its agent runs count, the chat's ⋯ menu (Activity and past runs), or the "
            "palette (Activity). Its three tabs carry a glyph and a count, and each part is a card "
            "headed by a glyph and a title. Drag its head to move the panel; it stays on screen, remembers where you left it, "
            "and a double-click on the head puts it back. Each run in its Agent runs tab opens to its facts; its own menu "
            "stops, copies, opens the log or removes it; a filter and Clear failed (beside Clear finished) trim the list, and the runs that ended stay listed after a reload. Its History tab lists every run "
            "since the app started, with what started it (you, a schedule, start-up or an event), "
            "when, how long it took, how it ended and why. Stop the model, in the "
            "menu and in Settings, Models, stops any answer "
            "and unloads the model from memory (Ollama drops it at once; the chat's Stop reaches the model too); a server "
            "this app did not start keeps its own model, and the message says so."
        ),
        "badge": {"label": "Models", "section": "models"},
    },
    {
        "id": "packages",
        "keywords": (
            "packages", "package", "pip", "install a feature", "optional feature",
            "extra", "extras", "dictation model", "embedding model", "markitdown",
            "bundle", "bundles", "reinstall", "uninstall", "install several",
        ),
        "body": (
            "Settings, Packages lists what Tessellate can do with one more "
            "package installed: nothing there is needed to write, search, tag "
            "or organise notes, each one switches on a feature that is "
            "otherwise off, downloaded from PyPI to this machine. Bundles "
            "group the packages one kind of work needs (Documents, Vision, AI, "
            "Voice, Desktop, Code, Languages): a bundle's Install fetches what is "
            "missing, and its ⋮ reinstalls or removes them all. Tick packages "
            "to install, reinstall or remove several at once from the bar "
            "above the list; they run one after another and one that fails "
            "does not stop the rest; a bundle's row shows each of its packages "
            "as it goes, waiting, installing or done. A download of a known size shows a bar with a percentage; "
            "pip installs show a moving bar, as pip does not say how far it is. Closing the notice does "
            "not stop the install: Activity keeps showing it. A feature that needs a missing "
            "package shows a notice with Install; once pressed the button turns to Undo, which stops the download or removes the package again; its x hides it until that package changes. A notice that names Settings, Packages "
            "(a feature that is not installed) has an Open packages button that scrolls to "
            "that package's row. An installed package's ⋮ has Reinstall "
            "(for a feature that is on but not working) and Remove (the "
            "packaged app keeps its Desktop window, so that row has Reinstall "
            "only), and its row shows its version and size on disk. How an install went "
            "(and pip's log) is shown under the package it was about. A package with "
            "no build for your computer says Not for this computer and has no tick. The built-in model runner is not built yet: llama-server already works, added in Settings, Models. Dictation and embedding models, and LanguageTool, have their own topic (Models in Packages)."
        ),
        "badge": {"label": "Packages", "section": "extras"},
    },
]
