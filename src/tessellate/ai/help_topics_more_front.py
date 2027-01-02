"""The Guide's reference, part two, front: the first entries of `MORE_TOPICS`.

Moved out of `help_topics_more.py` whole (L-world-class-914, a pure move: text
and order unchanged); `help_topics_more.MORE_TOPICS` starts with `FRONT_TOPICS`,
so the Guide's order is the one it always had. Data only: no imports.
"""

from __future__ import annotations

from tessellate.core import jobruns, names

#: The jobs with a time of their own, named as Background jobs names them.
_SCHEDULED = ", ".join(names.lowered(jobruns.KINDS[kind]) for kind in ("embeddings-backfill", "backup", "night-shift", "learned-audit", "autonomous", "resurface", "maintenance"))

FRONT_TOPICS: list[dict] = [
    {
        "id": "graph-categories",
        "keywords": (
            "graph category", "category on the graph", "select a category", "select a whole category",
            "category header", "category name on the graph", "treemap category", "tessellation category",
            "frame a category", "category menu graph", "select all notes in a category",
        ),
        "body": (
            "On the Graph, in the Treemap and Tessellation layouts, each category's name bar is a control. Point at it and it lights with a rim and a pointing hand.\n"
            "## With the mouse\n- Click it to select every note in that category. Shift adds, and the selection bar acts on them all.\n"
            "- Double-click it to zoom to that category.\n"
            "- Right-click it, or hold it on a phone, for Select its notes, Frame it, Rename, Colour and Merge into.\n"
            "- The menu also has Split, Delete and Manage categories, the same as the Notes sidebar.\n"
            "## Keyboard\n- Click the map and press C to step through categories (Shift and C goes back). Enter selects, Esc lets go.\n"
            "- In Tree and Radial, the category's own dot does the same."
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
            "The corner companion is a small character with a place of its own, like a house cat. It perches on a panel or toolbar and rides with it as the page scrolls.\n"
            "## Choose and size\n- Choose who it is in Settings, Appearance, Atlas and faces, Corner companion: Off, You or The chat's persona.\n"
            "- Atlas or Your own character, with a name and parts of its own, are the other choices; its menu can edit it.\n"
            "- Your own character follows you to other browsers. Saved ones and the size do not.\n"
            "- Companion size is Small, Medium or Large, or drag its corner handle. Double-click the handle for Medium.\n"
            "## Where it stays\n- Switching pages does not move it; it stays with its page, out of sight while you are elsewhere.\n"
            "- After a few minutes apart it may walk over.\n"
            "- Stay here on every page in its menu keeps it in view on all of them.\n"
            "- Drag it onto a panel and that page keeps it there on this device. Throw it and it flies and stays put.\n"
            "- Tab to it and an arrow key moves it 16 pixels (Shift 64).\n"
            "- If it is ever out of reach, Call back (in the setting, its menu or the palette) brings it back.\n"
            "- Behaviour is Calm (it rests, and moves when you touch it or something happens), Lively or Still.\n"
        "- Lively also waves, strolls and goes out for a while. Still only blinks and looks.\n"
            "## Play with it\n- It keeps quiet company while you type and naps when you are away.\n"
            "- Rub it and it leans in. Tickle its belly, click its nose or shake it and it giggles, sneezes or turns dizzy.\n"
            "- Hover anything it wears for what and why.\n"
            "- Double-click for the large view and ask it to wave, cheer, hop, stretch, shrug or wiggle.\n"
            "- Atlas also juggles stars, reads its map, meditates, bows, listens and basks.\n"
            "## Its menu\n- Right-click it, or press Shift+F10: Say hello, Enlarge, Stay here on every page and Let it choose its spot here.\n"
            "- The menu also has a size, Behaviour, Call back and reset its place, and Hide.\n"
            "- {keys:toggleCompanion}, the command palette and Find anything show or hide it. Focus companion puts the keyboard on it."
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
            "On its own, Atlas does what the desktop companion does, and your companion does most of it.\n"
            "## Things it does\n- Push-ups, dumbbells, tea, a biscuit, fishing, a journal, the stars, a blanket nap and watering a plant.\n"
            "- A puzzle, dinner, bubbles from a wand, knitting starlight, a nod, a dance, a proud pose and tiptoeing.\n"
            "- A daydream, pacing, a made-up game, a gear, dusting off, a sneeze, a hiccup, a hug and a foot tap.\n"
            "- A firefly chase, counting stars, a nap on a note card, a wave, a cloud pillow and a paper plane.\n"
            "- Conducting, sketching, kneeling to a sprout, leaning on the edge, a tail chase, a balance and a back float.\n"
            "- A shake or a pout leaves it miffed for a moment, and a shrug a smirk.\n"
            "- To take hold of a panel's edge it leaps up from its feet and grabs.\n"
            "## Its own trick\n- A companion made from a name has a trick of its own: Thor calls lightning, a ghost fades, a cloud rains.\n"
            "- Right-click it to ask for it.\n"
            "- Between acts it glances, tilts its head, breathes out, blinks slowly and flicks its tail, by mood and kind.\n"
            "## When\n- The loud ones (push-ups, dumbbells) wait for a lull.\n"
            "- Tea and stretches lean to morning, bubbles, dancing and snacks to afternoon, dinner and knitting to evening.\n"
            "- The loud ones hold off at night.\n"
            "- The long quiet ones keep to their hours, last a few minutes and come likelier in a mood that suits them.\n"
            "- None of it with Motion off.\n"
            "## Play with it\n- Slow dabs on its head please it, and a fast swipe across makes it twirl once.\n"
            "- Their switches are Lean into a rub or a pat and Turn upside down when shaken, twirl at a fast swipe.\n"
            "- A hard throw into the top bar bonks it. When you throw it holding something, that lies tipped beside it.\n"
            "- A long way across the page is sometimes a ride on a cloud, bubble or gust of motes.\n"
            "## Turn off\n- These are one group, \"Atlas and your companion do the desk companion's routines\", in Corner companion's What it does on its own.\n"
            "- It is under Settings, Appearance. Only Lively plays them unasked."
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
            "Now and then, at most three times a day, the corner companion says something from your notes.\n"
            "## What it says\n- It may name a reminder due within the hour or overdue, or a note you may want back.\n"
            "- Also a note from this day in an earlier year, or a checklist item unticked for over a month.\n"
            "- Or two notes that disagree, or a note that answers a question you asked.\n"
            "- A dated plan in the next week with no reminder comes with a Set a reminder button.\n"
            "- It uses no model, never a private note, and never repeats a thing in a week (a disagreement only once).\n"
            "- Poke it and each press says the next thing due, with its button, and a mood line only when nothing is.\n"
            "- After you save and it is filed, the companion says Filed under and the category.\n"
            "- Its Move button opens the category list, and the same switch silences it.\n"
            "## Quiet it\n- It stays quiet for 20 seconds after you type, with Motion off, while you carry it, or while it sleeps.\n"
            "- To stop it, turn off Say something from your notes under What it does on its own.\n"
            "- That is in Settings, Appearance, Atlas and faces, Corner companion.\n"
            "## Lock screen\n- While the app is locked, the companion at home is the screensaver.\n"
            "- Settings, Appearance, Screensaver changes it."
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
            "stop the companion reacting", "companion cheers a reminder", "companion after a backup",
        ),
        "body": (
            "Now and then the corner companion reacts to what you do.\n"
            "## Reactions\n- A search that finds nothing gets a puzzled tilt, and the next hit a nod. A rushing pointer gets a double take.\n"
            "- It shakes after a long carry, nods on the hour, stretches at dusk and waves sleepily at your first morning key.\n"
            "- It waves when you return after ten minutes, shivers on low battery and glances at window resizes.\n"
            "- A nod follows a long run of typing or a chat message, and a wince a binned note.\n"
            "- The desktop companion does the same on your desk.\n"
            "- It looks at a popup landing on it before moving, and cheers each round note count, such as 100.\n"
            "- Catch it in the air with a click while it falls and it clutches, then relaxes once it lands.\n"
            "## Your work\n- It cheers a reminder you tick, and waves at a note brought back from the bin.\n"
            "- A link, a backup, a new board and a new document each get their own face and sign.\n"
            "- After a long wait for an answer it stretches.\n"
            "## Atlas and mood\n- Atlas breathes quicker after a walk or carry and blinks slower when sleepy.\n"
            "- Its eyes step as it looks, and its tail and wisps swing after a landing.\n"
            "- Atlas looks around, hums, takes a settling breath and a second look, each at most once in three minutes.\n"
            "- Its moods follow the part of the day, brighter in the morning and quieter in the evening.\n"
            "## Turn off\n- None of it happens while you type, with Motion reduced, or over something else it is doing.\n"
            "- To stop it, turn off Little habits and reactions under What it does on its own.\n"
            "- That is in Settings, Appearance, Atlas and faces, Corner companion."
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
            "companion broom", "companion skateboard", "companion rides", "flying carpet", "companion rides a book", "companion walks funny",
        ),
        "body": (
            "The corner companion travels rarely and never while you type or carry it.\n"
            "## Where it will not go\n- It never sits on a menu, popup, your typing box or cursor line, and steps aside for the pointer by a control.\n"
            "- Drop it on a board shape or a mind map topic and it sits on its top edge, moving with the pan and zoom.\n"
            "- Atlas keeps more room and plays less. A cat or owl keeps its distance, a dog or fox wanders more.\n"
            "## Getting about\n- It takes a calm way: a portal for a long way or after a hard throw.\n"
            "- Or it vanishes in smoke or sparkles, rides a cloud, floats in a bubble or walks round the window's edges.\n"
            "## Rides and walks\n- It may ride: a broom for a wizard, a wave for a sea god, a board, a carpet or balloons. Atlas takes an open book or a paper plane.\n"
            "- A rabbit hops along, a penguin waddles, a robot rolls and a turtle plods.\n"
            "- Right-click it for Go for a ride; it comes home after a while.\n"
            "- On your desk it rides, does its trick and keeps its habits too.\n"
            "## Arriving\n- Never the same way twice in a row.\n"
            "- On a new page it fades in or takes a few steps, and glances at the page.\n"
            "- Arriving it dips at the knees, waking it rises, and after a reaction it breathes out.\n"
            "- To have it glide, walk on, tumble or drop in instead, turn on Showy entrances in Settings, Appearance, Atlas and faces.\n"
            "- The rest of the time it sits, looks around, stretches, yawns, grooms, sniffs, sighs or shakes itself off.\n"
            "## Stillness and power\n- With Motion off, or Interface animations off, it only fades or stays put.\n"
            "- Two seconds after your last move it can go still to save power; a move wakes it.\n"
            "- Motion at rest is still when idle (the default), alive on mains power only (still the moment you unplug), or always alive.\n"
            "- Alive, it moves more lightly after 30 seconds without a press.\n"
            "- Always alive still goes quiet on a computer too slow for it.\n"
            "- To stop the rides, turn off Ride something to get somewhere far under What it does on its own.\n"
            "- To keep it still, set Corner companion to Off in Settings, Appearance, Atlas and faces."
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
            "Throw the corner companion by letting go of it while it is still moving fast.\n"
            "## In the air\n- It flies, bounces off the window's edges and stays where it lands.\n"
            "- It may hang from the top bar, climb a panel, slide off one and pull itself up, or splat and slide down a side.\n"
            "- Sometimes it goes off one side and comes back on the other.\n"
            "- A soft toss lands near, a hard sideways one goes far, and a hard upward one can leave the top and fall back.\n"
            "- A panel only catches it when it comes down slowly, and it may land, slide off or tumble and get up.\n"
            "- A side of the window squashes it flat for a moment as it bounces off, and holds it flat while it slides.\n"
            "- A long drop makes it flail.\n"
            "## Landing\n- It lands as it was turned, on its feet or flat, skidding a little before getting up to shake it off.\n"
            "- On its feet it is soft after a short fall and stumbles after a longer one.\n"
            "- Carry its panel, or scroll a list under it, fast and it is shaken off (not with Motion off).\n"
            "- Then it looks worried or miffed. When you throw it, it can also tumble and get up.\n"
            "- Once down it settles in its own way: sitting with its legs dangling or kicking, lying down, stretching, or swinging from the bar.\n"
            "- Wherever it ends, it never covers a button: come down on one and it moves only to the nearest clear place.\n"
            "- With Motion off, it simply appears where it lands."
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
            "Atlas is the assistant inside Tessellate.\n"
            "## What it does\n- It answers from your notes with citations, files new notes and sets reminders.\n"
            "- With a model it answers general questions too, and says when no note is behind an answer.\n"
            "- It finds, tags, moves and links notes, and opens the part of the app you name.\n"
            "- A change that cannot be taken back waits for your Confirm.\n"
            "- With no model connected it answers from your notes and this help by itself.\n"
            "## Where to find it\n- Ask lives in Notes, Chat has its own tab, and {keys:askAgent} opens it over any tab.\n"
            "- There its paperclip, a drop or a paste adds files as chips, saved only when you send.\n"
            "- An empty Chat greets you with what is due today or your newest note.\n"
            "- Its starters, some from your tags, ask in Chat.\n"
            "- The Guide says when it is not sure of an answer."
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
            "Atlas is drawn as a small character of starlight with rings round its head, or, if you prefer, as the classic glowing globe: Settings, Appearance, Atlas and faces, Atlas style.\n"
            "## Choose the look\n- Settings, Appearance, Atlas and faces, Atlas style picks the starlight character or the classic glowing globe.\n"
            "- Atlas look picks Masculine, Feminine or Auto, everywhere Atlas appears.\n"
            "- Auto follows Face looks when that is one look, else your own face's look.\n"
            "- Assistant avatar swaps the face on chat replies, the popup agent and Guide: Atlas or the animated emblem.\n"
            "- The emblem holds still under Motion off or Interface animations off. Other personas keep their faces.\n"
            "## In use\n- Atlas's face and pose follow the app: thinking while an answer runs, happy when it lands, worried at an error, sleepy late at night.\n"
            "- Concentrating while you write a while, grateful when you say thanks, amazed at a big import, cosy of an evening, playful after a throw.\n"
            "- Enlarge, in the companion's menu or on any face, shows the full drawing.\n"
            "- Right-click the companion there to change who it is, its look or its size."
        ),
        "badge": {"label": "Atlas look", "section": "appearance", "target": "atlas-look-row"},
    },
    {
        "id": "faces",
        "keywords": (
            "avatar", "avatars", "generated face", "profile picture", "face looks",
            "costume", "costumes", "describe yourself", "anime avatar", "avatar builder",
            "avatar animation", "faces follow", "follow the pointer", "persona face",
            "dashboard mark", "faces", "blinking", "my face",
        ),
        "body": (
            "Every person, persona and chat gets a generated face, drawn from its name.\n"
            "- A name with a mood (\"sleepy wizard\") or an animal gets that face. Each name keeps the same one.\n"
            "## Your own face\n- Settings, Profile, Your look. The companion has the same builder when it is a face of its own.\n"
            "- Describe yourself takes plain words: \"a fox samurai with a lantern\", \"Thor with pink hair\". No model is needed.\n"
            "- Costumes holds heroes of myth, story and work. Naming a film, show or game picks one in its spirit, not a copy.\n"
            "- Shuffle dresses it in things that go together and keeps what you picked. In a costume it changes only the face, hair and build.\n"
            "- \"A cat with a scarf\" starts a new one; \"add a scarf\" or \"make it blue\" changes yours. Undo goes back a step at a time.\n"
            "- The dice beside a companion's name gives it a random one that suits what it is.\n"
            "- Choose parts yourself sets each part, from kind of figure to shoes, and its colour; skin and hair take any colour (More colours).\n"
            "- Parts the figure cannot wear, such as hair on a fox, are left out. Your pick is kept for when it can.\n"
            "## Settings\n- In Settings, Appearance, Atlas and faces, Avatar animation (Always, On hover, Off) sets blinking and moods.\n"
            "- Faces follow the pointer turns eyes and heads toward your mouse or finger.\n"
            "- Face looks sets hair, brows and jaw: Neutral, Masculine or Feminine, never read from a name.\n"
            "- Dashboard mark swaps the dashboard's logo for a face.\n"
            "- Motion off stops the animation."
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
            "Settings, Profile is you, kept here.\n"
            "- Your name shows in the greeting and on your mark. The dice picks a random one.\n"
            "- Your look is a figure drawn from your name. Describe it, pick a costume, Shuffle it, or choose its parts.\n"
            "- Back to my name's own undoes that.\n"
            "- Atlas reads About me while \"Let Atlas read your name and About me\" is on.\n"
            "- Delete my profile data clears it; answers just get less personal.\n"
            "- Telling Atlas \"call me Sam\" sets Your name for you."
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
            "Use these tools from another app, at the end of this section, is its own topic.\n"
            "## What Atlas may do\n- Settings, Tools it can use lists the actions Atlas may take in Agent mode.\n"
            "- A row of buttons at the top jumps to Offered, Budget, Allowed or Other apps.\n"
            "- Groups are Reads your notebook, Asks you first and Reaches the web.\n"
            "- Turn one off and it is never offered, or a whole group with Turn all off.\n"
            "- How many are offered at once: Only what the message needs, or Always send all of them.\n"
            "- Each tool is described again every round, about three quarters of what a small model reads.\n"
            "## Asking you\n- Every change asks in chat what and why: Allow, Allow always for this chat or Decline.\n"
            "- Allow always is never for a removal, a web request, an unasked change or after outside text.\n"
            "- Decline asks what to do instead.\n"
            "- An edit marks each change to keep or skip.\n"
            "- After Atlas reads a web page, a file, or a clipped or imported note, every web request asks.\n"
            "## Numbers and dates\n- Calculate does sums, percentages, conversions and day counts, and Read text reads dates.\n"
            "- So a small model computes nothing itself; Check answer finds numbers your notes do not hold.\n"
            "- Propose act shows a change as a card you confirm.\n"
            "- In Agent mode a model below 8B (by name) gets a short toolbox and shorter steps; below 1B it gets none and answers plainly."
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
            "Settings, Models, {name:readsAtOnce} is how much the model can hold at once.\n"
            "## Auto or a number\n- Empty means auto: the model's own window, held back only by free memory.\n"
            "- The line under the box says the number in use and why.\n"
            "- A number you type for a model always wins.\n"
            "- Set one when you know better than the model file, such as a larger llama.cpp window.\n"
            "- A smaller window makes a big model load faster and use less memory.\n"
            "- The number is remembered per model, and the window is counted in tokens.\n"
            "## With llama.cpp\n- With llama.cpp the server sets the window when it loads the model, and Tessellate follows it.\n"
            "- Start the server with a larger -c for more."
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
            "Settings, What it knows about you, Learned from your notes lists what Atlas worked out.\n"
            "## What is listed\n- A claim a note makes, a question it leaves open, two notes that disagree or a later answer.\n"
            "- What it remembers, at the top of that page, is what you told it.\n"
            "- The Dashboard's While you were away card counts each kind from the last read.\n"
            "- Its buttons open the other note, link a disagreement, remind you, or merge a repeated note.\n"
            "- Every row says which note it came from, which model decided it and how sure it was.\n"
            "- Learned: manage, on Atlas's own cards, opens this list.\n"
            "## Change or stop it\n- Edit a row and no later run overwrites it; forget one and it is never worked out again.\n"
            "- Learn about me, under Stop learning, stops all of it; the switches under it stop one kind. Read my notes now runs it.\n"
            "- Clear answers marked not right forgets those marks from Chat; they are kept only on this device.\n"
            "- Export what it learned and Forget what it learned act on it all, never on your notes.\n"
            "- Forget everything takes what it remembers too.\n"
            "## Check what it learned\n- Check what it learned re-reads every row against its note as it is now.\n"
            "- It retires what no longer holds, with reason and Undo: an edited or deleted note, or a repeat.\n"
            "- Also a joke, quote, fiction, test or draft, or a sentence you marked wrong.\n"
            "- It flags disagreements and passed dates with Check this line; Keep it clears a flag for good.\n"
            "- It runs after each background pass unless Check what it learned each night is off.\n"
            "- It is a job in Settings, Background tasks, and a skill of that name.\n"
            "- Learned from you counts corrections and filing accuracy, the share of filed notes left in place.\n"
            "- Accuracy compares the older half of the last 200 with the newer."
        ),
        "badge": {"label": "Learned from your notes", "section": "memory", "target": "settings-learned"},
    },
    {
        "id": "make-a-diagram",
        "keywords": (
            "make a diagram", "draw a diagram", "diagram of", "a diagram", "create a diagram",
            "diagram without a model", "flowchart", "draw a flowchart", "chart of my plan",
            "plan as a diagram", "map out", "visualise my notes", "visualize my notes", "kanban in chat", "quadrant chart in chat", "chart by week in chat", "sequence diagram in chat",
        ),
        "body": (
            "You can make diagrams with no model.\n"
            "## Without a model\n- Library tab, Create, New mind map opens a map you type into (Tab adds a child, Enter a sibling).\n"
            "- Its templates, Trip plan among them, start you with branches in place.\n"
            "- Insert, Diagram, Mermaid diagram on a board takes a few lines of text and draws a flowchart, sequence, state, Gantt or pie chart live.\n"
            "- A note's menu, under Atlas, Make a mind map, builds a map from that note's headings and lists.\n"
            "- Chat and Ask draw from your notes with no model too: a kanban of checklist tasks or a chart of runs by week.\n"
            "- Also a quadrant of projects by effort and value, or a sequence diagram of a note's steps.\n"
            "## More\n- The Writing room's diagram needs a model for anything beyond a rule-made flowchart, timeline or mind map.\n"
            "- A diagram on a board can follow a Library diagram: it redraws from it, and if that diagram is deleted the board keeps its last picture and says so."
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
            "Notes, Questions lists the questions your own notes ask in passing.\n"
            "## Find them\n- Read notes now finds them and says how many, or background tasks do.\n"
            "- Quotes, prompt lists, script lines and jokes answered on the next line are left out.\n"
            "- They group by note, newest first; the bar picks Open, Answered or Dropped, with counts.\n"
            "- A note's card shows (2 open questions); press it to see only its questions.\n"
            "- Each row says when it was asked; a later answer shows as a sentence you press to open.\n"
            "- Mark answered asks which note answers and links the two notes; Drop sets aside; Reopen returns it.\n"
            "## How it reads\n- With no model, a sentence ending in a question mark counts.\n"
            "- So does I wonder, not sure if, need to find out, should I or how do I.\n"
            "- A later note on the same thing that states it marks it answered.\n"
            "- Ask about these opens Ask on open questions only; Ask all notes under the box goes back.\n"
            "- The Dashboard's While you were away card counts the open ones and names the oldest."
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
            "Notes, Goals and lists holds them.\n"
            "## Make and tick\n- A goal has steps and a progress bar; a list holds things to cross off.\n"
            "- New goal takes a name, term, day, space and steps; New list takes a name.\n"
            "- The add line adds a step, the box ticks it, the cross removes it.\n"
            "- A card's menu renames, dates, finishes or deletes it.\n"
            "## Across the app\n- The bar filters goals and lists.\n"
            "- One in no space shows everywhere; a card's menu has Move to space….\n"
            "- A private space seals its own.\n"
            "- Remind me in a step's menu sets a reminder; its chip changes it.\n"
            "- Ticking either ticks both; a removed step takes its reminder, a finished goal quiets them all.\n"
            "- A date written in a goal or step shows as a chip that sets the target day or a reminder.\n"
            "## In Chat\n- With no model, say make a goal called Learn Spanish with steps vocab and verbs.\n"
            "- Say add grammar to the Learn Spanish goal, or tick vocab on the Learn Spanish goal.\n"
            "- Say finish the Learn Spanish goal, delete the Learn Spanish goal or delete the list \"Groceries\".\n"
            "- Say make the Learn Spanish goal long term, or repeat the Groceries list weekly.\n"
            "- Say rename the goal Learn Spanish to Learn Italian, or add milk to the shopping list.\n"
            "- How far am I on my goals? Changes wait for Confirm and have Undo.\n"
            "- what goals do I have shows X of Y done; what's left on a goal names open steps.\n"
            "## Links, repeats and terms\n- Link to… in a card's menu, or a step's, points it at a note, a document or anything else.\n"
            "- Each link is a chip that opens it; its cross unlinks. Referenced by on the thing names the goal.\n"
            "- In Chat: link the Harbor report note to the Learn Spanish goal (or to vocab on the goal); unlink removes.\n"
            "- what notes are on the Learn Spanish goal lists them.\n"
            "- Repeat in a list's menu rolls it daily, weekly or monthly: ticks clear, past periods go to History.\n"
            "- Term in a goal's menu is short, medium, long or someday (No term clears); the Term bar filters.\n"
            "- The Dashboard's Goals widget shows open goals' progress; target days reach the agenda and due count."
        ),
        "badge": {"label": "Notes", "tab": "notes"},
    },
    {
        "id": "general-settings",
        "keywords": (
            "smart quotes", "link offers", "offer links", "auto clear",
            "empty the bin", "delete old chats", "chat history", "mute notifications", "quiet hours", "snooze length", "do not disturb", "default reminder time",
            "general settings", "seasons", "hemisphere", "southern hemisphere", "summer", "winter", "state or region",
            "my birthday", "on my birthday", "date order", "day first", "month first", "12 hour", "24 hour", "clock", "before:", "first run preferences",
        ),
        "body": (
            "Settings, General sets how the calendar and dates read. It has First day of the week, Seasons, State or region, date order, Clock and My birthday.\n"
            "## Calendar and dates\n- Seasons sets summer, winter, spring and autumn by northern or southern hemisphere.\n"
            "- Automatic follows your region, so en-AU, en-NZ and en-ZA read summer as December to February.\n"
            "- State or region picks whose public holidays the Timeline calendar and Labour Day use.\n"
            "- Most states, the default, picks the day most keep.\n"
            "- Dates like 3/4 mean day or month first; answers say a day the same way.\n"
            "- Clock is a 12 or 24 hour clock everywhere; \"on my birthday\" in a reminder uses My birthday.\n"
            "## Search and clean-up\n- “Count the day itself in before: searches” is off, so before:2026-03-10 stops at the 9th.\n"
            "- Bin: auto-clear binned notes, documents, reminders and OCR readings after a number of days.\n"
            "- Chat history deletes saved chats after some days; 0 keeps every chat, and pinned ones stay.\n"
            "- Notifications: mute everything except reminders.\n"
            "## When reminders ring\n- Notifications and briefing sets the time a reminder with only a day rings (9:00) and how long Snooze waits.\n"
            "- Quiet hours hold reminders until a time you pick. Alarms still ring.\n"
            "## Writing\n- “New starts with” short notes (default) or long documents, a blank one in serif.\n"
            "- The Notes tab's New note button still makes a note.\n"
            "- Smart quotes and dashes apply in documents; Check link text also spell checks link words.\n"
            "- Kinds of suggestion can switch off style, punctuation, capitals or word choice.\n"
            "- Offers to link a named note or document can be turned off, or Never offer a link to this name.\n"
            "- Offer them again brings every name back.\n"
            "- Answer style is in Settings, Personas, and Search relevance in Settings, Search and index."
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
            "Settings, Search and index chooses how search by meaning works.\n"
            "## The engine\n- Search engine: the built-in one (recommended) or an Ollama model such as nomic-embed-text.\n"
            "- Built in, it uses about {limit:engine_memory_mb} MB of memory while open; with Ollama the app stays near {limit:app_memory_mb} MB.\n"
            "- Chat models cannot do this.\n"
            "## Download and changes\n- It comes with the installed app; a source copy fetches fastembed and a model, {limit:search_download}.\n"
            "- It asks once, with Download and No thanks; search uses keywords until you say yes.\n"
            "- Download search by meaning turns it on or off. Once downloaded, it reads Repair search by meaning by itself.\n"
            "- Settings, Packages keeps a manual Install.\n"
            "- Changing the engine re-reads every note in the background, with Stop in Background tasks.\n"
            "- Search uses the current model until then.\n"
            "## {name:searchModels}\n- Choices run from MiniLM (smallest, fastest) and BGE Small (default) to Multilingual E5, BGE M3, Qwen3.\n"
            "## Model details\n- Each shows size, languages, context, licence and state: Comes with the app, Downloaded, Not downloaded, Files missing.\n- Your search model says In use once its files are here, and Chosen until then.\n"
            "- Use switches in one press. Other terms (EmbeddingGemma) mean a link instead.\n"
            "- Each row's ⋯ has Use, Install or Reinstall, and Uninstall, not on the one in use.\n"
            "## Found on this computer\n- Found on this computer lists models already here (Hugging Face cache, Ollama, LM Studio).\n"
            "- Use appears where Tessellate can load one, and otherwise why not.\n"
            "## Fix weak results\n- Search index: Rebuild search index after an update or restore, or if search misses notes."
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
            "After an upgrade from a version that ran search by meaning on PyTorch, the question about downloading it says the engine moved.\n"
            "## The one download\n- The old model files do not work with the new engine, so one download replaces them.\n"
            "- It is {limit:search_download} for BGE Small, asked first, with keyword search working meanwhile.\n"
            "- Notes made with BGE Small or Multilingual E5 Small keep their search data; notes made with any other model are read again in the background.\n"
            "## Old files\n- Once ready, Settings, Search and index, Old search files lists old model folders with sizes.\n"
            "- Remove deletes one; in the packaged app it also removes PyTorch and sentence-transformers.\n"
            "- Nothing else changes."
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
            "Settings, Personas, Answer style sets how Atlas words its answers, whichever persona is active.\n"
            "## Style and length\n- Friendly (the default), Concise or Detailed.\n"
            "- With no model, Concise answers with the first note alone and Detailed names more of your notes.\n"
            "- Length is Short (one or two sentences), Normal (the default) or Detailed.\n"
            "- Normal is a short paragraph or two; Detailed adds a supporting sentence for each source.\n"
            "- It is the persona and length pill in the chat's composer bar, also beside the Ask box.\n"
            "- After \"keep answers short\", an answer from your notes says what it left out: Show the whole answer.\n"
            "## Voice with no model\n- How Atlas sounds with no model: Warm and concise (the default), Neutral, Playful or Plain.\n"
            "- A sample sits under it.\n"
            "- Neutral reads like a record, Playful is lighter and Plain says only what it must.\n"
            "- Facts, order and sources stay the same, and your notes' sentences are never changed.\n"
            "- What Atlas adds of its own sets a closing pattern: Nothing, One line (the default) or Everything it finds.\n"
            "- A recurring subject, an unfinished plan or a change of mind has Confirm and Not right.\n"
            "- Each Not right raises the bar, so fewer and closer lines are added.\n"
            "## Turn off your own wording\n- Personas off makes every answer drop persona voice, model or not, and keeps your personas.\n"
            "- Lines written from your notes (on by default) covers the greeting, the line under it and the companion.\n"
            "- On, they can name your streak, what is due, a recent note or a note from this day.\n"
            "- Off, the greeting is a plain hello and the line shows your counts.\n"
            "- Chat and Ask answers are not changed."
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
            "A wide table or a code block in an answer (and in a note's Read view) scrolls sideways.\n"
            "- The Wrap lines button in the card's top bar, beside Copy, breaks long lines instead.\n"
            "- Don't wrap (the same button, pressed) restores scrolling, which you want for code to paste.\n"
            "- Tables and code remember their own choice for the next one."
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
            "Settings, Background tasks shows what the app is doing right now.\n"
            "## Running jobs\n- {name:rebuildSearch}, downloads, installs and search setup each show a progress bar.\n"
            "- A bar moves when steps cannot be counted; rows say how long and who started them.\n"
            "- Stop appears on jobs that can stop safely; finished jobs keep how long they took.\n"
            "- Every run, a chat answer or an Agent turn too, has its lines in a fold: what it searched, each tool it called, done; live while it runs.\n"
            "- Stop is also in Activity, opened from the status bar's job slot.\n"
            "## Background jobs\n- Background jobs lists every job, never-run ones too, with when it ran and how it went.\n"
            "- That record survives a restart.\n"
            f"- The scheduled ones ({_SCHEDULED}) say when and have Run now.\n"
            "- Controls like Back up now, Rebuild search index and importers show \"Last run 2h ago, succeeded, 412 notes indexed\".\n"
            "- Hover for the exact time; a failure says why.\n"
            "- Ask \"what ran overnight\" or \"when did I last back up\" and the answer comes from these records, with times.\n"
            "## Power and quitting\n- Autonomous background AI is here too.\n"
            "- Battery-efficient mode pauses background AI, heavy graph work and moving artwork.\n"
            "- Chat then answers from your notes with no model, saying so.\n"
            "- Low power lets you choose what runs on battery or plugged in.\n"
            "- Quit Tessellate stops the app and its server properly, so the next start finds its port free."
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
            "Settings, About, Health says how the notebook is, each line dated.\n"
            "## What it shows\n- Last backup, data folder size, and Files on disk (notebook, attachments, pictures, backups, features).\n"
            "- Files nothing uses are uploads nothing points at; Delete them asks first.\n"
            "- What is running, the log's last error, and Integrity's Check now of database and search index.\n"
            "- Speed's Check now times this notebook's searches, lists, boards and documents against the limits the app is held to, with this page's first paint.\n"
            "## Speed\n- Speed times first paint, first click, notes list, search, opening a board and a document.\n"
            "- Each limit is half again the time measured on a test notebook of 500 notes.\n"
            "- It times the server's part here, this page's first paint, and sends nothing out.\n"
            "- The palette's Health goes straight there.\n"
            "## The start check\n- Each start the app quick-checks the notebook file.\n"
            "- A damaged search index is made again from your notes, and one line says so.\n"
            "- Any other failure points to the newest backup in Settings, Import & export."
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
            "Each start checks the data folder, and Settings, About, Health, Data folder check, Check and repair runs it again.\n"
            "## What it repairs\n- A missing uploads, media or backups folder is made again, empty, and a missing backups folder gets a fresh backup.\n"
            "- A settings file the app cannot read is kept beside itself and the defaults are used.\n"
            "## Lost or damaged\n- A deleted or damaged notebook file is never replaced on its own.\n"
            "- The lock screen offers the newest backup that holds notes, Restore backup or Start a new notebook.\n"
            "- A damaged file is kept aside.\n"
            "- Attached files that are gone are listed with their notes; the backups hold them, and Restore puts them back.\n"
            "- Check and repair removes recording audio no recording names, and attached files no note names.\n"
            "- Restoring a backup within {limit:undo_keep_days} days still finds them, and files older than this notebook stay."
        ),
        "badge": {"label": "About", "section": "about"},
    },
    {
        "id": "maintenance",
        "keywords": (
            "maintenance", "check this computer", "doctor", "doctor.sh", "doctor.bat", "start --doctor",
            "reinstall", "rebuild", "venv", "reinstall.sh", "tools.sh",
            "launcher logs", "desktop shortcut", "make a desktop shortcut",
            "start with this computer", "start with windows", "start at login", "open at startup", "startup", "launch at boot", "run in the background",
            "uninstall", "remove the app", "how do i uninstall",
        ),
        "body": (
            "Settings, About, Maintenance runs the launcher's own actions from the app.\n"
            "## Check this computer\n- Check this computer runs the doctor.sh and doctor.bat checks: Python, free disk, port, model server, notes folder.\n"
            "- Also last launch, search model, web search (SearXNG) and other devices.\n"
            "- Each row has a tick, warning or cross, what to do, and a repair button where there is one.\n"
            "- Repair buttons include Start SearXNG, Open Models and Rebuild search index.\n"
            "## Reinstall and uninstall\n- Reinstall on next start rebuilds the app's Python environment, the same as reinstall.sh.\n"
            "- Notes, settings and models are not touched, and Cancel takes it back.\n"
            "- A copy from the installer has no environment to rebuild: its Repair shortcut is the way.\n"
            "- Open the launcher logs opens the folder the launcher writes to, and Make a desktop shortcut makes the one start --shortcut makes.\n"
            "- Start with this computer is a switch, off until you turn it on. It starts Tessellate in the background when you sign in, with no window, so reminders ring.\n"
            "- It writes your system's own start-up entry (the Startup folder, a launch agent or autostart), which your system's settings list too. Open Tessellate as usual to see it.\n"
            "- Uninstall… never removes anything itself: it shows the steps and the command for this computer with Copy, and Export my notes first.\n"
            "- These work only on the computer the app runs on; on a phone they are off.\n"
            "## Copies left running\n- Closing the window can leave a copy running, and a second start takes the next port.\n"
            "- Running copies lists them, with Shut down, which saves and stops work like Quit.\n"
            "- This copy has no Shut down (use Quit); a crashed copy's leftover is removed."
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
            "Activity has three tabs in one panel that keeps its size; only the list scrolls.\n"
            "## Running\n- Running lists every job now, with progress and Stop where it can stop part way.\n"
            "- Model calls are listed too, alone or inside their job.\n"
            "- Finished jobs from the last half hour are under it.\n"
            "- Open a row for why it ran and its lines.\n"
            "- The arrow opens what it worked on; a failed run says why, with Try again.\n"
            "## Open and move\n- While anything runs, the status bar's job slot says how many and names the newest.\n"
            "- Open Activity from it, an agent run count, the chat's ⋯ menu or the palette.\n"
            "- Drag its head to move the panel; it remembers where, and a double-click puts it back.\n"
            "## Agent and History\n- Each run on the Agent tab opens to its facts; its own menu stops, copies, opens the log or removes it.\n"
            "- A filter and Clear failed trim the list, and ended runs stay after a reload.\n"
            "- History lists runs by day, newest first; upkeep is one line.\n"
            "- Filter by what you asked for, the app's own work or failed runs.\n"
            "- Stop the model, in this menu or Settings, Models, stops any answer and unloads the model.\n"
            "- Ollama drops it at once; a server this app did not start keeps its model."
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
            "Settings, Packages lists what Tessellate can do with one more package installed.\n"
            "## What it is for\n- It also lists what comes with the app. None is needed to write, search, tag or organise.\n"
            "- Each switches on a feature that is otherwise off, downloaded from PyPI to this computer.\n"
            "- Bundles (Documents, Vision, AI, Voice, Desktop, Code, Languages) group what one kind of work needs.\n"
            "- A bundle's Install fetches what is missing; its ⋯ reinstalls or removes them all.\n"
            "- The Built-in model bundle runs a small model inside the app, with no model server to set up.\n"
            "- Dictation, {name:searchModels|low} and LanguageTool are under Models in Packages.\n"
            "## Install\n- Tick packages to install, reinstall or remove several, one after another; a failure stops no others.\n"
            "- Known sizes show a bar with a percentage; others show a moving bar.\n"
            "- Install pressed while another is running waits its turn and says Waiting.\n"
            "- Closing the notice does not stop it: Activity keeps showing it.\n"
            "- A feature lacking a package shows a notice with Install, which turns to Undo once pressed.\n"
            "- Its x hides it until that package changes.\n"
            "- A notice naming Settings, Packages (a feature is not installed) has an Open packages button.\n"
            "## A package's row\n- An installed package's ⋯ has Reinstall and Remove; the row shows version and size.\n"
            "- Reinstall is for a feature that is on but broken; the packaged Desktop window has Reinstall only.\n"
            "- How an install went (and its log) is shown under the package it was about.\n"
            "- A package with no build for your computer says Not for this computer and has no tick."
        ),
        "badge": {"label": "Packages", "section": "extras"},
    },
]
