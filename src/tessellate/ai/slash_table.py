"""The slash commands' words (name, usage, summary, example), in the order `/help` lists them.

A leaf module: `ai/slash.py` pairs each row with the function that runs it, and the
two Guide topics are built here from the same rows (`help_topics_more` lists them), so
neither needs the other and the composer is not reached through a topic.
"""

from __future__ import annotations

TABLE: tuple[tuple[str, str, str, str], ...] = (
    ('recent', '/recent [n]', 'your newest notes, five unless you say how many.', '/recent 10'),
    ('count', '/count [tag, category or word]', 'how many notes, or how many carry a tag, sit in a category or mention a word.', '/count golf'),
    ('made', '/made [day or span]', 'the notes written on a day or over a span.', '/made last week'),
    ('untagged', '/untagged', 'the notes with no tags yet.', '/untagged'),
    ('today', '/today', 'the notes you wrote today.', '/today'),
    ('yesterday', '/yesterday', 'the notes you wrote yesterday.', '/yesterday'),
    ('find', '/find <words>', 'the notes that hold every word you give, newest first.', '/find dentist tuesday'),
    ('pinned', '/pinned', 'the notes you have pinned.', '/pinned'),
    ('oldest', '/oldest [n]', 'your oldest notes, five unless you say how many.', '/oldest 3'),
    ('random', '/random', 'one of your notes, picked at random.', '/random'),
    ('tags', '/tags', 'the tags you use, most used first, with how many notes each.', '/tags'),
    ('categories', '/categories', 'your categories and how many notes sit in each.', '/categories'),
    ('todo', '/todo', 'the open checkboxes in your notes.', '/todo'),
    ('due', '/due [week]', 'the reminders due today or overdue, or due this week.', '/due week'),
    ('calc', '/calc <sum>', 'a sum worked out exactly, with + - * / % ^ and brackets.', '/calc 15 * 80 / 100'),
    ('stats', '/stats', 'how many notes, words, tags and days of writing you have.', '/stats'),
    ('orphans', '/orphans', 'the notes that link to no other note.', '/orphans'),
    ('edited', '/edited [day or span]', 'the notes you changed on a day or over a span.', '/edited last week'),
    ('with', '/with <word or "phrase">', 'the notes that hold a word or a phrase, with the line it sits on.', '/with "night guard"'),
    ('starred', '/starred', 'the notes you have pinned, under the other name for them.', '/starred'),
    ('thisweek', '/thisweek', 'the notes you wrote this week.', '/thisweek'),
    ('onthisday', '/onthisday', 'the notes you wrote on this date in earlier years.', '/onthisday'),
    ('questions', '/questions', 'the lines in your notes that end in a question mark.', '/questions'),
    ('list', '/list <kinds>', 'your notes, documents, boards, mind maps, reminders, files or meetings, one or several, narrowed by edited and a span, or with a phrase.', '/list notes documents edited last week'),
    ('time', '/time [place]', 'the time here, or in a place you name.', '/time perth'),
    ('open', '/open <note>', 'the note a name fits best, ready to open.', '/open dentist'),
    ('new', '/new <text>', 'a new note from your words, made once you confirm.', '/new buy milk and eggs'),
    ('note', '/note <title>: <words>', 'a new note with a title, made once you confirm.', '/note Pack list: socks, shirts'),
    ('quick', '/quick <words>', 'a quick note from your words, made once you confirm.', '/quick buy stamps'),
    ('checklist', '/checklist <title>: <items>', 'a note of checkboxes from a list of items.', '/checklist Packing: socks, shirts'),
    ('meeting', '/meeting <title>', 'a meeting note, started once you confirm.', '/meeting Standup'),
    ('remind', '/remind <what and when>', 'a reminder, set once you confirm.', '/remind call mum tomorrow at 9am'),
    ('board', '/board <name>', 'a new board.', '/board Trip'),
    ('map', '/map <name>', 'a new mind map.', '/map Trip'),
    ('doc', '/doc <title>', 'a new document, which needs a model to write.', '/doc Budget'),
    ('sheet', '/sheet [title]', 'a new document holding one blank three-column table, made once you confirm.', '/sheet Budget'),
    ('goal', '/goal <words>', 'a new goal.', '/goal Run 5k'),
    ('category', '/category <name>', 'a new category.', '/category Errands'),
    ('tag', '/tag <note> <tag>', 'a tag put on the note a name fits.', '/tag dentist health'),
    ('link', '/link <note> to <note>', 'a link between two notes.', '/link dentist to haircut'),
    ('idea', '/idea <words>', 'a note of your idea, tagged idea.', '/idea a garden by the shed'),
    ('template', '/template <name>', 'a note template, with sections if you name them.', '/template Weekly with sections Wins, Misses'),
    ('event', '/event <what and when>', 'an event on the timeline.', '/event gym Friday at 3pm'),
    ('skill', '/skill <name>: <what it does>', 'a saved skill for Atlas.', '/skill Tidy: sort my notes into categories'),
    ('folder', '/folder <name>', 'a new folder, which is a category.', '/folder Errands'),
    ('clip', '/clip <address>', 'a web page kept as a note, once you say so.', '/clip https://example.com'),
    ('journal', '/journal', 'today\'s note, started if the day has none.', '/journal'),
    ('daily', '/daily', 'today\'s note, the same as /journal.', '/daily'),
    ('dictate', '/dictate', 'the chat box listening to your voice.', '/dictate'),
    ('undo', '/undo', 'the last change taken back.', '/undo'),
    ('copy', '/copy', 'this chat, copied with its thinking and sources.', '/copy'),
    ('save', '/save', 'this chat, saved as a Markdown or text file.', '/save'),
    ('tools', '/tools [n]', 'the assistant\'s last tool calls and what came back.', '/tools 5'),
    ('help', '/help [command]', 'these commands, or how to type one.', '/help made'),
)

#: The second wave (L-chat-851). The Guide keeps a topic under its reply budget, so these have a topic
#: of their own (`help_topics_more`), and the first topic names them.
MORE = ("edited", "with", "starred", "thisweek", "onthisday", "questions", "list", "time", "open", "new",
        "copy", "save")


#: The commands that make things (L-chat-856), each a sentence in disguise (`slash_make`).
MAKE = ("note", "quick", "checklist", "meeting", "remind", "board", "map", "doc", "goal", "category", "tag", "link",
        "idea", "template", "event", "skill", "folder", "clip")
#: The ones that open a place with no words needed (L-chat-1112, `slash_make.PLACED`).
PLACES = ("journal", "daily", "dictate", "undo", "sheet")


#: The Guide pages' headings (docs/DESIGN.md, "Words"), the everyday ones first: every command but the ones `MAKE` lists.
FIRST_HEADS = (
    ("Find notes", ("recent", "find", "today", "yesterday", "made", "pinned", "oldest", "random")),
    ("Count and check", ("due", "todo", "count", "tags", "categories", "untagged", "orphans")),
    ("Work something out", ("calc", "stats", "tools", "help")),
)
MORE_HEADS = (
    ("Look something up", ("list", "with", "edited", "thisweek", "onthisday", "starred", "questions", "time")),
    ("Open or start a note", ("open", "new")),
)
MAKE_HEADS = (
    ("Notes and reminders", ("note", "quick", "checklist", "idea", "meeting", "remind", "event", "clip")),
    ("Documents, boards and goals", ("doc", "sheet", "board", "map", "goal", "template", "skill")),
    ("Filing", ("category", "folder", "tag", "link")),
    ("Open a place", ("journal", "daily", "dictate", "undo")),
)


def _page(lead: str, heads: tuple, *after: tuple[str, tuple[str, ...]]) -> str:
    """The lead, each heading's commands off `TABLE`, then the headed lines that say how they behave."""
    rows = {name: f"{usage}: {summary}" for name, usage, summary, _ in TABLE}
    listed = [(head, tuple(rows[name] for name in names)) for head, names in heads]
    return lead + "".join(f"\n## {head}" + "".join(f"\n- {line}" for line in lines) for head, lines in (*listed, *after))


def topic() -> dict:
    """The Guide topic for the first wave, written from the registry; it names the second."""
    return {
        "id": "slash-commands",
        "keywords": ("slash commands", "slash command", "commands", "exact answers", "chat commands", "type a command", "agent popup commands",
                     "link preview", "hover a link", "find my board", "random board"),
        "body": _page(
            "Type a command in the chat box or the Agent popup's box for an exact answer from your notes, with no AI.",
            FIRST_HEADS,
            ("Type one", (
                "Typing / opens a menu of them. One that takes words fills the box and shows chips for its values.",
                "Asking in plain words (\"which notes have no tags\") runs the same command.",
            )),
            ("What comes back", (
                "/categories and /tags draw a bar each.",
                "/recent, /today and /made draw a small timeline, or where your notes run on an empty day.",
                "A link in a reply previews on hover, focus or a press. One to three notes also show as cards.",
            )),
            ("More commands", (
                "To look things up: " + ", ".join(f"/{name}" for name in MORE) + ".",
                "To make things: " + ", ".join(f"/{name}" for name in MAKE[:6]) + " and more, under Commands that make things.",
            )),
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    }


def more_topic() -> dict:
    """The second wave of commands (L-chat-851), from the same registry."""
    return {
        "id": "slash-commands-more",
        "keywords": ("more slash commands", "edited command", "questions command", "on this day command", "starred command",
                     "list command", "mistyped command", "command typo", "time command", "open command", "new command", "this week command", "with command"),
        "body": _page(
            "More commands for the chat box, each with no AI.",
            MORE_HEADS,
            ("Type one", (
                "/time, /open, /new and /list are read as the plain sentence they stand for.",
                "So \"/new buy milk\" and \"create a note: buy milk\" are one thing, and a note is made only once you confirm.",
                "A command typed without the words it needs says how to type it and offers examples to tap.",
                "Typing /made, /edited or /list on its own opens a stepped panel above the box: which kinds, which period, which word.",
                "The panel fills the line as you tap, with Back and Cancel.",
            )),
            ("A slip, or two at once", (
                "A mistyped command with one clear reading is run and said (\"Read as /recent 5.\").",
                "Otherwise the nearest commands are offered to tap.",
                "With no model, a sentence that could be two commands says which it ran and offers the other.",
                "One that asks for several lists (\"show my open todos and my pinned notes\") runs each in order.",
            )),
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    }


def make_topic() -> dict:
    """The commands that make things (L-chat-856), from the same registry."""
    return {
        "id": "slash-commands-make",
        "keywords": ("commands that make things", "creation commands", "note command", "remind command", "board command", "map command",
                     "checklist command", "meeting command", "tag command", "link command", "category command", "goal command", "doc command"),
        "body": _page(
            "Commands that make things, typed in the chat box.",
            MAKE_HEADS,
            ("How they behave", (
                "Atlas shows what it would do as a card. Nothing is made until you press Confirm, and Cancel drops it.",
                "Each is read as the plain sentence it stands for: \"/board Trip\" and \"create a board called Trip\" are one thing.",
                "A command typed without its words says how to type it.",
                "\"tagged idea\" at the end of a new note tags it, and \"in Travel\" files it there when that category exists.",
                "/doc, a board with no name, /clip and /journal open the page where the thing is made, and you press there to make it.",
            )),
        ),
        "badge": {"label": "Chat", "tab": "chat"},
    }
