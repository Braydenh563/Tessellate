"""App tools and how-to in Chat and the Agent, no model (the owner, 2026-12-07).

"Run the skill" in the Agent was answered from two notes that hold "run" and
"skill", then "The app has a tool for that too. Open its Help topic for the
steps." The owner: "if the app has a tool for smth can it offer it to me or
help walk me through app processes?? thats what the chat is for".

A request that names one of the app's tools or processes is read here: a use
("run the skill", "try the timer"), a how-to ("how do I run a skill", "walk me
through backing up my notes", "show me how to make flashcards") or a vague ask
("help me with the app"). The answer is the Guide's own for it
(`help_chat.offline_answer`, so Atlas and Chat say the same steps) and a
button on its own line that opens the place or, for a skill, runs it (the
answer's one acting offer, `find_it`'s shape). A vague ask names the closest
tools, a button each. A request whose words the topic does not hold ("how do
I make banana bread") is None: the notes answer it.
"""

from __future__ import annotations

import re

from tessellate.ai import act_registry
from tessellate.core.lazyre import lazy_compile

_LEAD = r"^\s*(?:(?:please|ok|okay|so|hey|hi|atlas)\W+)*(?:(?:can|could|would) you\s+)?"
#: How a person asks to be shown a process; the rest of the sentence is the process. "Teach me the quadratic equation" names a subject.
_HOW = lazy_compile(
    _LEAD + r"(?:how (?:do|can|would|should|might) (?:i|we)|how to|(?:walk|guide|talk|take) me through(?: how to)?"
    r"|show me how(?: to| do i| i)?|teach me (?:how(?: to)?|to)|help me(?: to)?|what are the steps (?:to|for)|(?:the )?steps (?:to|for))\s+",
    re.I,
)
#: A tool asked for by a verb of using it ("run the skill").
_USE = lazy_compile(_LEAD + r"(?:i want to\s+|let'?s\s+)?(?:run|use|try|launch)\s+(?:the|a|an|my|some)?\s*", re.I)
#: A bare "new chat" is the same ask (L-chat-625).
_NEW_CHAT = lazy_compile(_LEAD + r"(?:(?:start|open|begin|make)\s+)?(?:a\s+)?(?:new|fresh)\s+(?:chat|conversation)(?:\W+please)?[?.!\s]*$", re.I)
#: An ask about the app as a whole, which names no tool.
_VAGUE = lazy_compile(
    _LEAD + r"(?:help me (?:with|use|around|out with|get started with) (?:the|this) app|help me get started"
    r"|what (?:tools|features) (?:are there|does (?:the|this) app have|do you have|can i use)"
    r"|what can (?:the|this) app do|how does (?:the|this) app work|show me (?:around|the app|the tools)"
    r"|where do i (?:start|begin))\W*$",
    re.I,
)
#: The longest tool name a use names ("the daily review skill" is the act's own).
_USE_WORDS = 3
#: Verbs of doing and small words: what is asked is the thing, not these.
_DOING = frozenset("make create start begin open find work do does get set build write add use using run".split())
_SMALL = frozenset("the a an my some this that it its me with for to of in on and up out from all".split())
#: Three-letter words that name no thing, for the readings where a short word may be the thing ("eye contact").
_SHORT_SMALL = _SMALL | frozenset("app see old new now any one two you your our put fix let ask who why how was are did has had can not off way".split())

#: The app's keys, asked for by name: "what keyboard shortcuts are there", "whats the shortcut for a new note".
_KEYS = lazy_compile(
    _LEAD + r"(?:(?:what|which)(?:'?s| is| are)?|show me|list|is there)\s+(?:me\s+)?(?:all\s+)?(?:the |a |an |my |any )?(?:keyboard\s+|key\s+)?(?:short ?cuts?|hot ?keys?|keys)"
    r"(?:\s+(?:are there|can i use|do you have|does (?:the|this) app have|exist))?(?:\s+(?:for|to)\s+[^?.!]+?)?\W*$", re.I)

#: The tools a vague ask is pointed to: the Guide's topics, in its own order.
STARTER_TOPICS = ("capture", "ask-chat", "skills", "reminders")
#: What ends a question. Stripped, not matched: `[?.!\s]+$` retries from every space of a long run (CodeQL).
_END = "?.! \t\r\n\u00a0"
#: Skills: the answer offers to run the ones that need no model.
_SKILL_TOPICS = ("skills", "library-skills")
_RUN_FIRST = ("Daily review", "Summarise my week", "Find loose ends")
#: Running a skill, step by step. Here, not in the Guide's `TOPIC_META`: there the steps would
#: answer every how-to on the topic, "how do I make my own skill" among them.
RUN_STEPS = (
    "Press Skills under the chat box, then a skill; or type “run the Daily review skill” in Chat.",
    "Read what it will do on its card, then press Run the skill.",
    "Undo any change from the run's What changed list.",
)


def asked(question: str) -> tuple[str, str] | None:
    """("use" | "how" | "vague", what is asked) for a request about the app, else None."""
    #: Runs of spaces are one space first: a pattern looking for the end of a long run reads it again from each place in it.
    text = " ".join((question or "").split())
    if _VAGUE.match(text):
        return "vague", ""
    #: "start a new chat" is the Chat tool, not notes that say "start" (L-chat-480).
    if _NEW_CHAT.match(text):
        return "how", "start a new chat"
    if _KEYS.match(text):
        return "how", "keyboard shortcuts"
    for kind, frame in (("how", _HOW), ("use", _USE)):
        if m := frame.match(text):
            rest = text[m.end():].rstrip(_END).strip()
            if rest and (kind == "how" or len(rest.split()) <= _USE_WORDS):
                return kind, rest
    return None


def holds(rest: str, topic: dict) -> bool:
    """Every word asked about is said in the topic ("backing" in "backup"):
    "how do I make banana bread" is a recipe, not the topic a search found."""
    return _says_all(rest, [str(topic.get("id", "")).replace("-", " "), *topic.get("keywords", ()), str(topic.get("body", ""))])


def _says_all(rest: str, texts: list[str], short: bool = False) -> bool:
    said = " ".join(texts).lower()
    least, small = (3, _SHORT_SMALL) if short else (4, _SMALL)
    wanted = [w for w in re.findall(r"[a-z]+", rest.lower()) if len(w) >= least and w not in _DOING and w not in small]
    return bool(wanted) and all(re.search(rf"\b{re.escape(w[:4])}", said) for w in wanted)


#: "how do I search it": the process is the earlier turn's, so the follow-on reading keeps it.
#: "A reminder that repeats" and "due this week" point at nothing said before.
_POINTS_BACK = lazy_compile(r"\b(?:it|that|this(?! (?:week|month|year|morning|evening|afternoon)\b)|them|those|these|one|there|again|instead)\b", re.I)

_ITS_OWN_THAT = lazy_compile(r"\b(?P<of>an? (?:\w+ ){1,2})that (?=\w)", re.I)


def standalone(question: str) -> bool:
    """A how-to that names its own process, so an earlier turn's subject is not part of it (L-chat-1907)."""
    read = asked(question)
    return bool(read and read[0] == "how" and read[1] and not _POINTS_BACK.search(_ITS_OWN_THAT.sub(r"\g<of>", read[1])))


act_registry.standalone_howto = standalone  # for the composer (act_registry.standalone_howto)


def notes_say(question: str, texts: list[str]) -> bool:
    """The found notes say every word asked: "how do I start a conversation"
    with a social skills guide on it, or "try physics" with physics notes, is
    the notes' answer, not the Guide's (L-chat-480). Short words count: "eye contact" in the notes is not the
    Contacts page (L-chat-2423)."""
    read = asked(question)
    #: "back up" is one verb: a library book due "back" does not say it.
    if read and (phrase := re.search(r"\b\w+ (?:up|out|off)\b", read[1].lower())) and not any(phrase[0] in t.lower() for t in texts):
        return False
    return bool(read and read[1]) and not _names_tool(read[1]) and _says_all(read[1], texts, short=True)


def _names_tool(rest: str) -> bool:
    """"run the skill" names the Skills tool itself: the Guide answers it even
    when notes say "skill" (the owner, 2026-12-07); "start a conversation" and
    "physics" only share a topic's keywords."""
    from tessellate.ai import help_chat

    topics = help_chat.topics_for(f"how do I {rest}")
    return bool(topics) and _says_all(rest, [str(topics[0].get("id", "")).replace("-", " ")], short=True)


def _surface(badge: dict) -> str:
    if badge.get("section"):
        return f"settings:{badge['section']}"
    return f"tab:{badge['tab']}" if badge.get("tab") else ""


def _buttons(badges: list[dict]) -> list[dict]:
    out: dict[str, dict] = {}
    for badge in badges:
        if (surface := _surface(badge)) and surface not in out:
            out[surface] = {"kind": "open", "label": f"Show me {badge['label']}", "surface": surface}
    return list(out.values())


def _reply(lines: list[str], buttons: list[dict]) -> dict:
    """The text, each button's label a line of its own, and the one offer."""
    text = "\n\n".join([*(x for x in lines if x), *(b["label"] for b in buttons)])
    return {"text": text, "offer": {**buttons[0], "also": buttons[1:]} if buttons else None}


def shown(lines: list[str], badges: list[dict]) -> dict:
    """The Guide's text with the button that opens each place it names."""
    return _reply(lines, _buttons(badges))


def _guide(question: str) -> dict:
    from tessellate.ai import help_chat

    reply = help_chat.offline_answer(question)
    #: Chat has its own next questions under the answer; the Guide's Related line is the Guide's.
    content = "\n\n".join(p for p in str(reply.get("content") or "").split("\n\n") if not p.startswith("**Related:**"))
    return {"content": content, "badges": reply.get("badges") or []}


def _skills() -> dict:
    from tessellate.ai import skill_composer

    said = {"content": "\n".join(f"{n}. {step}" for n, step in enumerate(RUN_STEPS, 1))}
    runs = [{"kind": "open", "label": f"Run {name}", "surface": f"chat:run the {name} skill"} for name in _RUN_FIRST if name in skill_composer.RUNS]
    shown = {"kind": "open", "label": "Show me Skills", "surface": "reveal:library-skills"}
    return _reply([said["content"], "These run now, with no model:"], [*runs, shown])


def _starters() -> dict:
    from tessellate.ai import help_chat

    by_id = {t["id"]: t for t in help_chat.HELP_TOPICS}
    topics = [by_id[i] for i in STARTER_TOPICS if i in by_id]
    buttons = _buttons(help_chat.badges_for(topics))
    lead = "Here are the main tools to start with. Ask “how do I” about any of them and I'll walk you through the steps."
    return _reply([lead], buttons)


def answer(question: str) -> dict | None:
    """{"text", "offer"} for a request about an app tool or process, else None."""
    from tessellate.ai import help_chat

    read = asked(question)
    if read is None:
        return None
    kind, rest = read
    if kind == "vague":
        return _starters()
    how = f"how do I {rest}"
    topics = help_chat.topics_for(how)
    if not topics or not holds(rest, topics[0]):
        return None
    if topics[0]["id"] in _SKILL_TOPICS:
        return _skills()
    found = said(how)
    return found if found["text"] else None


def said(question: str) -> dict:
    """{"text", "offer"}: the help's own answer to `question`, with a button to each place it names."""
    found = _guide(question)
    return _reply([found["content"]], _buttons(found["badges"])) if found["content"] else {"text": "", "offer": None}


def offer(badges: list[dict]) -> dict | None:
    """The one offer that opens the places in `badges`."""
    return _reply([], _buttons(badges))["offer"]


def badge(one: dict) -> dict | None:
    """An offer to open a place as the Guide's own chip, else None."""
    kind, _, place = str(one.get("surface") or "").partition(":")
    if one.get("kind") != "open" or not place or kind not in ("settings", "tab"):
        return None
    label = re.sub(r"^(?:Show me|Open) ", "", str(one.get("label") or place))
    return {"label": label, "section" if kind == "settings" else "tab": place}
