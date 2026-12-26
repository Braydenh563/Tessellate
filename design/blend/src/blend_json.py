"""Write design/blend/blend.json: every screen now and blended, and the order to build them in. Run from the repo root."""

import json
from pathlib import Path

HERE = Path("design/blend")


def pic(name: str, design: str) -> str:
    return f"{name}-{design}-{{theme}}-{{width}}.webp"


SCREENS = [
    {
        "screen": "The frame",
        "pic": "frame",
        "widths": [1366],
        "changed": "Three stacked bars and a foot become one rail with every place named and one line that holds this page's name, "
        "its controls, Find and the one thing it makes. Library keeps 203 px of bars today and 56 now; Notes 163 and 56.",
        "kept": "The seven places in their order and by their names, the emblem, spaces, Alt and a letter, themes and palettes.",
        "costs": "92 px of width, always. A page's rarer controls are one press further away, by name, in one menu.",
        "lost": "The Local badge, the theme switch, focus mode, the lock and shut down leave the bar for More, by name.",
        "ideas": ["shell", "keys", "small-bar"],
    },
    {
        "screen": "Dashboard",
        "pic": "dash",
        "changed": "One sentence made from your own notes, each part a link, says what you wrote and what is next. One box writes a note, "
        "asks or reminds. Beside it every note is a tile, in its subject's colour, bright when new and settling with age.",
        "kept": "The greeting and its menu, every widget and Customise, the constellation (press Sky), Quick access (press New).",
        "costs": "It reads up to 500 notes when Dashboard opens. A large notebook needs a light route with names, subjects and dates only.",
        "lost": "The boxed shortcuts and the reminder count in the greeting; New and the sentence say both.",
        "ideas": ["today", "C14-brief", "C06-whisper", "week"],
    },
    {
        "screen": "Notes with a note open",
        "pic": "note",
        "changed": "The list is dense rows, the open note is a page in a reading face, and what you already know stands level with the "
        "line it bears on, in your own words, with the reason. Point at either and both light.",
        "kept": "Every filter, sort, view, selection and menu row; cards and gallery; the editor and all its tools.",
        "costs": "Categories are one press away (All notes) instead of always on screen.",
        "lost": "Nothing removed.",
        "ideas": ["C06-whisper", "new-letter", "small-notes", "P29-type"],
    },
    {
        "screen": "A subject's room",
        "pic": "room",
        "now": False,
        "changed": "New. Press a subject anywhere and get everything about it: its notes as a strip of tiles, what is still open, "
        "pictures, people, boards, files and chats, and where to start.",
        "kept": "Filtering the list by a category does what it did; the room is what stands beside it.",
        "costs": "It reads notes, tasks, contacts and Library once each when first opened.",
        "lost": "Nothing.",
        "ideas": ["C05-room", "loops", "new-lines"],
    },
    {
        "screen": "Chat, ready to ask",
        "pic": "chat",
        "changed": "It opens with whole questions made from your own subjects, not a slogan and three cards.",
        "kept": "Every chat, folder, persona, skill, attachment and switch; Atlas by name.",
        "costs": "None at start: the questions come from notes already read.",
        "lost": "Nothing removed.",
        "ideas": ["ask", "small-chat"],
    },
    {
        "screen": "Chat with an answer",
        "pic": "answer",
        "changed": "The question is a heading, the answer is text in a reading measure, and each claim's source stands beside it.",
        "kept": "Evidence, copying, editing, branches, reminders you can tick from the answer.",
        "costs": "None.",
        "lost": "The bubbles.",
        "ideas": ["ask", "small-chat"],
    },
    {
        "screen": "Library",
        "pic": "lib",
        "changed": "One column of kinds instead of a strip of tabs and a row of pills. Rows of one height start with a picture or a kind.",
        "kept": "Every kind, both views, filters, selection, the bin.",
        "costs": "The column takes 216 px at 820 and up.",
        "lost": "The numbers beside some kinds; each kind says how many at its own head.",
        "ideas": ["P03-find", "small-notes"],
    },
    {
        "screen": "A document",
        "pic": "doc",
        "changed": "Your words in the serif on the page's own ground, one line of tools, the list of documents beside it.",
        "kept": "Every tool, mode, export, check and side panel.",
        "costs": "None.",
        "lost": "Nothing removed.",
        "ideas": ["finished", "small-selected"],
    },
    {
        "screen": "Timeline",
        "pic": "time",
        "changed": "Each subject is a line through time, dotted ahead of now and solid behind it, with a ring where something happened.",
        "kept": "Feed, Table and Calendar, day pages, kinds, options, the scrubber.",
        "costs": "The lanes are drawn with the rows in view, so a long feed costs no more.",
        "lost": "The boxes round each row.",
        "ideas": ["new-lines", "week"],
    },
    {
        "screen": "Reminders",
        "pic": "rem",
        "changed": "Rows with a tick, the words, when, and the note it came from. Nothing boxed, nothing said twice.",
        "kept": "The quick box, the calendar, repeats, priorities, snooze, selection, every menu row.",
        "costs": "None.",
        "lost": "Nothing removed.",
        "ideas": ["loops", "today"],
    },
    {
        "screen": "Tasks",
        "pic": "tasks",
        "changed": "Each project is a heading with its progress; adding is a line like the lines above it.",
        "kept": "Every filter, project and menu row.",
        "costs": "None.",
        "lost": "Nothing removed.",
        "ideas": ["loops"],
    },
    {
        "screen": "Capture",
        "pic": "capture",
        "changed": "A page you start typing on, with its tools under it by name.",
        "kept": "Every tool, template, tag, space, privacy and draft.",
        "costs": "None.",
        "lost": "Nothing removed.",
        "ideas": ["C06-whisper"],
    },
    {
        "screen": "Graph",
        "pic": "graph",
        "changed": "The picture runs to the window's edge; its controls stand on one line and the subjects are its legend.",
        "kept": "The scene as it is, and every setting.",
        "costs": "None.",
        "lost": "The boxes round the controls.",
        "ideas": ["finished"],
    },
    {
        "screen": "Settings",
        "pic": "set",
        "changed": "A page in the same frame, not a box over it: sections, settings, and this page's parts.",
        "kept": "Every setting, search, back and forward, docking and popping out.",
        "costs": "None.",
        "lost": "Nothing removed.",
        "ideas": ["finished"],
    },
    {
        "screen": "People",
        "pic": "contacts",
        "now": False,
        "changed": "A person is a page: who they are, how to reach them, what happened, where they are named. A field is a line you press.",
        "kept": "Every field, link, merge and export.",
        "costs": "None.",
        "lost": "The form.",
        "ideas": ["contact", "small-phone"],
    },
    {
        "screen": "Find",
        "pic": "find",
        "now": False,
        "changed": "One box for everything: your notebook first, with the words that matched, then the commands.",
        "kept": "Every command and shortcut; each page's own search.",
        "costs": "None.",
        "lost": "Nothing.",
        "ideas": ["P03-find"],
    },
]

#: Each is better on its own than what it replaces, and can be taken back without touching the rest.
ORDER = [
    ("Type and grounds", "Two faces, nothing under 14 px, one ground, quiet lines. No layout moves.", "Remove one section of blend.css."),
    ("The frame", "Rail, line, one main button in one corner, More by name.", "blend.shell gives every borrowed control back."),
    ("Rows", "Notes, Library, Reminders and Tasks as rows without boxes.", "One section each in blend.css."),
    ("The page", "An open note and an open document as a page in your own voice.", "One section."),
    ("What you already know", "Past notes level with the line they bear on.", "blend.reached is not called."),
    ("The sentence, the box and the tiles", "Dashboard.", "The widgets are untouched beneath it."),
    ("Ask", "Questions from your own subjects, sources beside the answer.", "One section and one function."),
    ("Rooms", "A subject's name opens its room.", "The name filters the list again."),
    ("Lanes", "Subjects as lines on Timeline.", "One function."),
    ("Keys on Alt", "Hold Alt and every key shows itself.", "One listener."),
]


def main() -> None:
    screens = []
    for s in SCREENS:
        s = dict(s)
        name, has_now = s.pop("pic"), s.pop("now", True)
        s["now"] = pic(name, "now") if has_now else None
        s["blend"] = pic(name, "blend")
        s.setdefault("widths", [1366, 390])
        for design in ["blend", *(["now"] if has_now else [])]:
            for theme in ("dark", "light"):
                for width in s["widths"]:
                    f = HERE / "pics" / f"{name}-{design}-{theme}-{width}.webp"
                    assert f.exists(), f
        screens.append(s)
    order = [{"step": i, "name": n, "what": w, "undo": u} for i, (n, w, u) in enumerate(ORDER, 1)]
    out = {"themes": ["dark", "light"], "screens": screens, "order": order}
    (HERE / "blend.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


main()
