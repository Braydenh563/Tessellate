"""A question about Atlas is answered about Atlas (CHAT_PLAN decision 65).

INBOX 810, the owner: "I asked if it could web search and then searched the
web for the word "web" and then didnt even output the results". "Can you
search the web?" is a question about the assistant, not a search: it is
answered here, from what the app can do and the switch that turns each on,
and it never reaches retrieval, the web or a tool.

A request is not a capability question: "can you search the web for
gaming mice" names what to do, and "can you remind me to call mum" is an
act. `asks` reads the difference by what follows the verb: a request
carries its object ("for ...", "my ...", "to <verb> ..."); a capability
question stops at the thing ("the web", "maths", "reminders").
"""

from __future__ import annotations

import re

from tessellate.ai import guide_intent, persona_voices, personal
from tessellate.core.lazyre import lazy_compile
from dataclasses import dataclass

_LEAD = lazy_compile(
    r"^(?:hey |so |ok |okay )?(?:atlas,? )?"
    r"(?:can|could|will|would|do|does) (?:you|u|atlas|it|the app|this app)(?: (?:actually|even|also|ever|still))?"
    r"(?: be able to)? (?P<rest>\S.*)$"
    r"|^(?:are|r) (?:you|u) (?:able|allowed|capable of|good at) (?:to )?(?P<rest2>.+)$"
    r"|^is (?:it|there a way) (?:possible )?(?:to |for (?:you|me) to )?(?P<rest3>.+)$"
    r"|^(?:do you (?:know how to|have|support)|have you got) (?P<rest4>.+)$",
    re.I,
)
_OVERVIEW = lazy_compile(
    #: "help" on its own asks what there is, whatever note holds the word.
    r"^(?:please |pls )?help(?: please| pls)?$|"
    r"^(?:what|which things?) (?:else )?(?:can|could|do) (?:you|u|atlas|i)(?: (?:even|actually|really|also|else))? (?:do|help (?:me )?with)(?: (?:here|for me|in (?:this|the) app|on (?:this|the) app|with (?:you|this|it)))?$"
    #: "what can you show me?" was answered with whichever note held "show" (owner, 2026-12-24).
    r"|^what (?:else )?(?:can|could) (?:you|u|atlas) (?:show|tell|give|offer)(?: me)?$"
    r"|^what (?:are|r) (?:you|u) (?:able to do|capable of|good at|for)$"
    r"|^what (?:are )?(?:your|atlas'?s?) (?:abilities|capabilities|features|skills|powers|tools)$"
    r"|^(?:what can i (?:ask|say|do)(?: (?:you|here|in (?:this|the) app|on (?:this|the) app))?)$"
    r"|^how can you help(?: me)?$|^what do you do$"
    #: What it cannot do is the same tour, never the newest notes (L-chat-740).
    r"|^what (?:can't|cannot|can not|couldn't|don't) (?:you|u|atlas) do(?: (?:here|for me))?$"
    #: "what can you do without a model", "are you a model": about Atlas, never the notes' "service models" (L-chat-480).
    r"|^what (?:can|could) (?:you|u) do (?:without|with no|offline)(?: (?:a|an|the|any))? ?(?:model|ai|llm|internet|wifi|connection)?$"
    r"|^(?:are|r) (?:you|u) (?:a |an )?(?:model|ai|llm|bot|robot|chatbot|language model|real person|human|person)$",
    re.I,
)
_BARE_HELP = lazy_compile(r"^(?:please |pls )?help(?: please| pls)?$", re.I)


def bare_help(question: str) -> bool:
    """"help" and nothing else: what there is, before the act that would open the Help page and the notes that hold the word."""
    return bool(_BARE_HELP.match(_clean(question)))


_TOPIC_WORDS = frozenset({"subjects", "topics", "things", "thing", "information", "questions", "commands", "stuff"})
_SKILL_WORDS = frozenset({"ask", "know", "help", "familiar", "aware", "versed", "allowed", "answer", "able", "commands", "do"})
_OVERVIEW_OPENERS = ("what", "what's", "which", "tell", "are", "r", "list", "name", "how", "i")


def _overview_in_other_words(text: str) -> bool:
    """"what subjects are you familiar with", "what questions am I allowed to ask", "tell me the
    subjects you're aware of": the overview put as which subjects, kinds of things or questions
    the assistant takes (CLINC150 phrasings, `tests/fixtures/composer/phrasing_1111.json`). Read
    by its words, not a pattern: a notes question names a note or says "my" (the list of commands is the exception)."""
    words = re.findall(r"[a-z']+", text.lower())
    if not 3 <= len(words) <= 13 or words[0] not in _OVERVIEW_OPENERS:
        return False
    named = set(words)
    if named & {"did", "wrote", "write", "have", "had", "was", "were", "has"} or ("my" in named and "commands" not in named):
        return False
    if "get" in named and "you" in named and "help" in named:
        return True
    to_you = bool(named & {"you", "u", "you're"}) or ("ask" in named and "i" in named) or "commands" in named
    return to_you and (bool(named & _TOPIC_WORDS) or {"able", "help"} <= named) and bool(named & _SKILL_WORDS)

#: What turns a capability question into a request: an object of its own.
_REQUEST = lazy_compile(
    r"\b(?:for|about|abt|regarding|mentioned|wrote|written|called|named|that says|me to|remind me (?:what|when|where|who|whose|which|why|how (?:much|many|long|far|old|often))|this note|these|those)\b|\bthe (?:\w+ )?note\b"
    r"|\bmy (?!notes?\b|history\b|files?\b|reminders\b|stuff\b|things\b)|\"|“",
    re.I,
)


@dataclass(frozen=True)
class Capability:
    key: str
    words: re.Pattern
    can: str
    how: str
    #: The preference that turns it on, and where it lives; None is always on.
    switch: str | None = None
    where: str = ""
    #: Needs a model running (translation, writing a draft).
    model: bool = False


CAPABILITIES: tuple[Capability, ...] = (
    #: "do you send my notes anywhere" was answered "Yes. Say make a note"
    #: (item 8 of the composer brief, 2026-10-11): privacy first.
    Capability("privacy", re.compile(
        r"\b(send|sends|sending|share|sharing|upload\w*|sell|leak\w*|cloud|servers?|track\w*|spy\w*|private|privacy|"
        r"(?:go|goes|leave|leaves|sent) (?:anywhere|to the internet|this (?:computer|device|laptop|pc))|safe|secure|stored|kept)\b", re.I),
        "No.", "Your notes stay on this computer, and nothing is sent anywhere on its own. Web search sends only the words "
        "you search for, and only when it is on; a model you connect gets the notes a question needs, so one running on "
        "this computer keeps everything here."),
    Capability("access", re.compile(r"\b(see|read|access|look at|view|know)\b(?: \w+){0,2} (?:notes?|stuff|files|data)\b", re.I),
               "Yes, here on this computer.", "I read your notes to answer you, and they never leave it."),
    Capability("web", re.compile(r"\b(web|internet|online|google|browse|websites?|pages?|look (?:it )?up)\b", re.I),
               "Yes, when web search is on.",
               "Ask \"search the web for ...\" and I answer from the pages I read, with their links under the answer.",
               switch="web_search_enabled", where="Settings, Web search"),
    Capability("reminders", re.compile(r"\b(remind(?:ers?)?|alarms?|alerts?|nudge)\b", re.I),
               "Yes.", "Say \"remind me to call Sam on Friday\" and I set it, with Undo."),
    Capability("maths", re.compile(r"\b(maths?|sums?|calculat\w*|add (?:up|numbers)|arithmetic|percent\w*|multiply|divide)\b", re.I),
               "Yes, with no model.", "Type the sum, \"15% of 80\" or \"12 * 7\", and I work it out."),
    Capability("time", re.compile(r"\b(time ?zones?|the time|clocks?|what time)\b", re.I),
               "Yes, with no model.", "Ask \"what's the time in Perth\" or \"9am London in Tokyo\"."),
    Capability("dates", re.compile(r"\b(dates?|days until|how long until|calendar|countdown)\b", re.I),
               "Yes, with no model.", "Ask \"days until 25 December\" or \"what day is 3 March\"."),
    Capability("stats", re.compile(r"\b(stat(?:istic)?s|averages?|mean|median|count(?:s|ing)?)\b", re.I),
               "Yes, with no model.", "Ask \"average of 3, 8, 10\", or \"notebook stats\" for your notes in numbers."),
    Capability("convert", re.compile(r"\b(convert\w*|units?|currenc\w*|exchange rates?)\b", re.I),
               "Yes, with no model.", "Ask \"5 miles in km\" or \"20 USD in AUD\"."),
    Capability("notes", re.compile(r"\b(notes?|write (?:things )?down|save (?:things|stuff)|capture|remember (?:things|stuff))\b", re.I),
               "Yes.", "Say \"make a note: ...\" and I save it; ask \"what have I saved about uni?\" and I answer from your notes."),
    Capability("search", re.compile(r"\b(search|find|look through)\b", re.I),
               "Yes, your notes always.", "Ask \"what is there about the gaming mouse?\" and I answer from the notes that match."),
    Capability("organise", re.compile(r"\b(tags?|tagging|file|filing|organi[sz]\w*|categor\w*|sort)\b", re.I),
               "Yes.", "New notes are filed for you; say \"tag the gym note strength\" or open Tidy for the rest."),
    Capability("translate", re.compile(r"\b(translat\w*|languages?|french|spanish|german)\b", re.I),
               "Only with a model running.", "Connect a model in Settings, Models, then ask \"translate this into French\".", model=True),
    Capability("write", re.compile(r"\b(write (?:an? |me )?(?:essay|email|story|poem|draft)|draft\w*|essays?|emails?)\b", re.I),
               "Only with a model running.", "Connect a model in Settings, Models; with none I answer from your notes.", model=True),
    Capability("pictures", re.compile(r"\b(pictures?|images?|photos?|screenshots?|ocr|scan\w*)\b", re.I),
               "Yes.", "Attach a picture to a note and I read the words in it, so search finds them."),
    Capability("voice", re.compile(r"\b(voice|speak|talk|read (?:it )?(?:aloud|out)|dictat\w*|microphone|listen)\b", re.I),
               "Yes.", "Press the microphone to dictate, or the speaker under an answer to hear it."),
    Capability("history", re.compile(r"\b(history|records?|what i searched|log)\b", re.I),
               "Yes.", "Ask \"what did I search yesterday\", \"what ran overnight\" or \"when did I last back up\"; History beside the Ask box keeps every answer."),
)

#: The overview is composed, not stored (owner, 2026-10-17: "this should be
#: composed and not a set response, with variations, longer or shorter based
#: on response style and user request"). An opening that says who is speaking,
#: the groups the request and its length call for, what a model adds, and one
#: thing to try; each part has several phrasings and `phrasing.choose` picks
#: the one unlike the last replies.
_SHORT = lazy_compile(r"\b(?:briefly|brief|quick(?:ly)?|short(?:ly)?|tl;?dr|in a word|one line|summary|nutshell)\b", re.I)
_LONG = lazy_compile(
    r"\b(?:everything|all (?:of )?(?:it|your|the)|in detail|detailed|full|complete|list|every|properly|fully|explain)\b", re.I
)

#: No opening names a speaker: the voice that says it is the active persona's (L-chat-769, 790), so none says "Atlas here" under Coach.
_OPENING = {
    "natural": (
        "I work without a model: I answer from your notes, do sums, times and dates, and act on the app for you.",
        "On my own I read your notes, work things out and do small jobs in the app.",
        "Without a model I can still answer from your notes, do the maths and dates, and run the app for you.",
        "With no model connected I still cover your notes, quick sums and dates, and jobs in the app.",
    ),
    "professional": (
        "Without a model I answer from your notes, calculate times and dates, and carry out tasks in the app.",
        "On my own I search your notes, perform calculations and act on the app on request.",
        "I answer from your notes, work out sums and dates, and perform small tasks in the app.",
    ),
}
#: With a model connected no opening speaks of being without one: "With no model connected I still cover your notes"
#: stood two lines above "A model is connected" (2026-12-26).
_OPENING_MODEL = (
    "I answer from your notes and from general knowledge, work out sums and dates, and act on the app for you.",
    "Ask me about your notes or about anything else, and I can do jobs in the app too.",
    "I read your notes, explain and write things, do sums and dates, and carry out tasks in the app.",
)
_GROUPS = (
    ("Ask", (
        "what you saved about a topic, what you did on a day, how a habit is going.",
        "when something is, who said what, what you decided and what is still open.",
        "anything you wrote down: a date, a list, how a project is going.",
    )),
    ("Work things out", (
        "maths, time zones, days until a date, averages.",
        "sums, conversions, how long until a date, a quick average.",
        "dates and numbers, such as days until an event or a total.",
    )),
    ("Act", (
        "make a note, set a reminder, file or tag notes, open any page.",
        "add a note, set a reminder, tag, pin or move notes, jump to any page.",
        "create and organise notes, set reminders and open any part of the app.",
    )),
    ("Look around", (
        "the graph, the timeline, boards, mind maps and documents are all open to me.",
        "I can open the graph, the timeline, your boards, maps and documents.",
        "the graph, timeline, boards, maps and documents are one request away.",
    )),
    ("Private", (
        "everything stays on this computer; nothing leaves unless you turn web search on.",
        "your notes never leave this computer unless you switch web search on.",
    )),
    ("Remember", (
        "your reminders, your habits and what changed since last week.",
        "reminders, habits, and what you wrote this week compared with last.",
    )),
)
_SHORT_LINE = (
    "I answer from your notes, do sums and dates, and act on the app.",
    "Notes, quick maths and dates, and jobs in the app: that is what I do.",
    "In short: I search your notes, work things out and run the app for you.",
)
_MODEL = {
    False: (
        "Connect a model in Settings, Models and I can also write and translate.",
        "Connect a model in Settings, Models and I can write, translate and use tools too.",
        "Connect a model in Settings, Models and I add writing and translating.",
    ),
    True: (
        "With the model you connected I can also write and translate.",
        "A model is connected, so I can write and translate as well.",
        "With your model running I can also write drafts and translate.",
    ),
}
_TRY = (
    "Try \"what have I saved about uni?\"",
    "Try \"what did I do last week?\"",
    "Try \"remind me to call the dentist on Friday\".",
    "Try \"how many days until my birthday?\"",
    "Say \"what's on today?\" to start.",
)


def overview(
    question: str = "", *, model_running: bool = False, voice: str = "natural", recent=(), seed: str = "", subject: str = "", speaker: str = ""  # noqa: ANN001
) -> str:
    """The composed rundown of what the assistant can do: shorter for "briefly",
    longer for "everything", the same words never twice in a row. `speaker` is
    who says it: the chat's default voice is Atlas (L-chat-862, the owner's "the
    Atlas voice stays"), so the chat names it; a persona's reply and the text a
    model is handed name no one (L-chat-769, 790), which is the default here."""
    from tessellate.ai import phrasing

    pick = lambda key, options: phrasing.choose(options, f"capability:{key}", recent, seed)  # noqa: E731
    professional = voice == "professional"
    model = pick("model", _MODEL[model_running])
    asked = question or ""
    named = f"I'm {speaker}. " if speaker else ""
    if _SHORT.search(asked):
        return named + " ".join([pick("short", _SHORT_LINE), model])
    count = 6 if _LONG.search(asked) else 3
    lines = [named + pick("open", _OPENING_MODEL if model_running else _OPENING["professional" if professional else "natural"])]
    for label, options in _GROUPS[:count]:
        lines.append(f"**{label}:** {pick(label, options)}")
    lines.append(model)
    #: The example is the notebook's own subject when it has one (the owner, 2026-12-13): "uni" is no one's notebook but a sample.
    lines.append(f'Try "what have I saved about {subject}?"' if subject else pick("try", _TRY))
    return "\n\n".join(lines)


#: Said after or before a rundown request: it sets the length (`overview`)
#: and does not change what is asked. Stripped with `endswith`, not a regex:
#: an end-anchored run is polynomial on a long input (CodeQL).
_TAILS = ("briefly", "in short", "in brief", "quickly", "please", "pls", "in detail", "in full", "thanks")
_RUNDOWN = lazy_compile(
    r"^(?:please |pls )?(?:tell me|show me|list|give me|explain|describe)(?: me)? (?:everything|all|a list of everything|what)"
    r"(?: that)?(?: you (?:can|could|are able to) do| you do)$",
    re.I,
)


#: Words that praise or pad a question about Atlas itself ("anything interesting
#: you can do", "what cool stuff can you do"): read past, never asked about
#: (INBOX 1561). Whole-word, so "what can you do" is untouched.
_PRAISE = r"(?:(?:really |very |pretty |that(?: is|'s) )?(?:interesting|cool|fun|neat|useful|good|great|nice|awesome|amazing|impressive|special|best|fancy|clever|handy|helpful|exciting|different|new|else|other|more|all|any) ?)"
_SELF_FORMS = lazy_compile(
    r"^(?:(?:is|are) there |have you got |got )?(?:any ?thing|some ?thing|some|any|one thing|a few things|a thing) " + _PRAISE + r"*(?:(?:that )?(?:you|u) (?:can|could|are able to|do))(?: do)?(?: for me| here)?$"
    r"|^(?:tell|show|give|name|list)(?: me)? (?:one |a few |any ?thing |some ?thing |some |a )?" + _PRAISE + r"*(?:things?|stuff|tricks?|features?|ways)?(?: that)? (?:you|u) (?:can|could|are able to) do(?: for me| here)?$"
    r"|^(?:what|which)(?: are| is)? " + _PRAISE + r"*(?:things|stuff|tricks|features|abilities|functions|capabilities|skills|tools|options)(?: that)? (?:can|could|do|are|will)? ?(?:you|u)(?: do| have| offer| able to do)?(?: for me| here)?$"
    r"|^what (?:can|could|do) (?:you|u) do (?:that(?:'s| is) )?" + _PRAISE + r"+$"
    r"|^what (?:are|r) (?:the|your|atlas'?s?) " + _PRAISE + r"*(?:features|abilities|capabilities|skills|tricks|functions|options)$"
    r"|^(?:do|have) (?:you|u) (?:have |got )?(?:any |some )?" + _PRAISE + r"*(?:features|abilities|capabilities|skills|tricks|functions|options)$"
    r"|^what (?:are|r) (?:you|u) (?:good|useful|there) for$"
    #: "list your abilities", "what can the coach do": the persona is the one asked (L-chat-802).
    r"|^(?:list|show|name|give|tell)(?: me)? (?:all )?(?:of )?(?:your|the) " + _PRAISE + r"*(?:features|abilities|capabilities|skills|tricks|functions|options)$"
    rf"|^what (?:can|could|does) (?:the |this |my )?(?:atlas|assistant|bot|app|ai|persona|{'|'.join(persona_voices.NAMES)}) (?:do|offer)(?: for me| here)?$",
    re.I,
)


def _clean(question: str) -> str:
    #: Read as the typo repair reads it (C15): "Wat cna u do??" is the question
    #: "what can you do", and gets its answer, not a search of the notes.
    from tessellate.ai import question_noise

    question = question_noise.repair(question_noise.tidy(question or ""))
    #: A greeting before it ("hey! what can you do??") is read past, still the same ask.
    text = re.sub(r"^(?:(?:hey|hi|hello|hiya|yo|alright|ok|okay|so|um+|uh+|right)\b[\s,.!:]*)+", "", " ".join((question or "").split()), flags=re.I)
    #: str.strip, not a regex: an end-anchored character run is polynomial
    #: on a long run of the same mark (CodeQL).
    text = text.lstrip("\\/'\"` ").rstrip("\\/'\"`?.! ")
    low, trimmed = text.lower(), False
    while True:
        tail = next((t for t in _TAILS if low.endswith(" " + t) or low.endswith("," + t)), None)
        if tail is None:
            break
        low, trimmed = low[: -len(tail)].rstrip(" ,"), True
    if _RUNDOWN.match(low) or _SELF_FORMS.match(low):
        return "what can you do"
    return low if trimmed and _OVERVIEW.match(low) else text


#: "do my notes go online", "is my data private", "where are my notes
#: stored": a question about where the notes go, answered by "privacy".
_PRIVACY = lazy_compile(
    r"^(?:do|does|will|would|are|is|can|could) (?:my|your|the|all my) (?:notes?|data|stuff|files|information|info|entries|backups?|passwords?|notebook)\b.*"
    r"\b(?:go|leave|sent|send|online|cloud|private|safe|secure|shared|uploaded|stored|seen)\b"
    r"|^how (?:safe|secure|private) (?:is|are) (?:my|the|this) (?:notes?|data|stuff|files|information|info|entries|backups?|passwords?|notebook|app)\b"
    r"|^(?:is|are) (?:this|it|the app|this app|atlas|memorymap) (?:private|safe|secure|online|offline|local)\b"
    r"|^where (?:are|is|do|does) (?:my|the) (?:notes?|data|stuff|files) (?:stored|kept|go|saved|live)\b",
    re.I,
)


#: "what can you change?": the chip on Chat's empty page, typed. Never "what did you change?" (that lists changes).
_CHANGES = lazy_compile(
    r"^what (?:can|could) (?:you|u|atlas|the assistant|the ai) (?:change|edit|modify)(?: (?:in|on) (?:my |the |this )?(?:notebook|notes|app))?$",
    re.I,
)


def asks_changes(question: str) -> bool:
    """"what can you change?", which the activity reader would otherwise take for what changed."""
    return bool(_CHANGES.match(_clean(question)))


#: "Is it safe to eat raw dough": the safety of a doing, not of the notes, unless it is keeping something here.
_SAFE_DOING = lazy_compile(r"^(?:is|are) (?:it|this) (?:\w+ )?(?:safe|secure|private)\b(?= (?:to|for|if|while|when|on|in|after)\b)"
                           r"(?!.*\b(?:notes?|notebook|data|passwords?|files?|here|app|computer|information|documents?|you|atlas|tessellate|private(?:ly)?|online|offline|cloud|syncs?|backups?)\b)", re.I)


#: "Is it legal to record a phone call" is about the law, and the word "record" in it is not the app's history.
_OF_THE_LAW = lazy_compile(r"\b(?:il)?legal(?:ly)?\b|\b(?:against|by) the law\b|\ba crime\b|\ballowed by law\b", re.I)


def safe_doing(question: str) -> bool:
    """"Is it safe to fly while pregnant": about the doing, never about where the notes are kept."""
    return bool(_SAFE_DOING.match(_clean(question)))


#: "tag Harbor project as work", "file the soup note under Cooking": the thing and what it gets are both said, so
#: "could you ..." asks for it to be done ("can you tag my notes as work" is still a question of what the app can do).
_GIVEN = lazy_compile(
    r"^(?:please |just )*(?:tag|label|file|put|move) (?!(?:my |the |all )*(?:notes?|things?|stuff|everything)\b)\S.* (?:as|with|under|to|into|in) \S", re.I)


def _names_its_object(rest: str) -> bool:
    return bool(_GIVEN.match(rest))


def asks(question: str) -> bool:
    """Whether `question` asks what Atlas can do rather than asking it to."""
    text = _clean(question)
    if safe_doing(question) or _OF_THE_LAW.search(text):
        return False
    if _CHANGES.match(text) or _OVERVIEW.match(text) or _asks_if_private(text) or _overview_in_other_words(text):
        return True
    m = _LEAD.match(text)
    if not m:
        return False
    rest = next(g for g in (m.group("rest"), m.group("rest2"), m.group("rest3"), m.group("rest4")) if g)
    rest = re.sub(r" (?:about|of|for) (?:things|stuff|anything|something)$", "", rest, flags=re.I)  # names nothing: still whether, not do it
    if _REQUEST.search(rest) or len(rest.split()) > 6 or _names_its_object(rest):
        return False
    return any(c.words.search(rest) for c in CAPABILITIES) or bool(re.match(r"^(?:help|do (?:things|stuff|anything))\b", rest, re.I))


def _private(c, text: str) -> str:  # noqa: ANN001  # a capability row
    """"is my data private" is a yes; "do you send my notes" a no; "where are
    my notes stored" neither (the answer says where)."""
    if re.match(r"^where\b", text, re.I):
        return c.how
    sending = re.search(r"\b(send|sends|sent|sending|share|sharing|upload\w*|sell|leak\w*|cloud|servers?|track\w*|spy\w*|online|go|goes|leave|leaves)\b", text, re.I)
    return f"{'No.' if sending else 'Yes.'} {c.how}"


def _asks_if_private(text: str) -> bool:
    """"Is it safe" of what is written here, never of what is eaten."""
    return bool(_PRIVACY.match(text)) and not personal.never_the_apps(text)


def privacy_line(question: str) -> str | None:
    """The yes or no a privacy question gets ("is my data sent anywhere": No,
    and where it stays), or None for any other question: the Guide leads
    with it rather than with the Privacy topic's first sentence."""
    text = _clean(question)
    return answer(question) if _asks_if_private(text) else None


def _named(text: str) -> list[Capability]:
    """The capabilities a tidied question asks after; none for the whole tour."""
    if _asks_if_private(text):
        return [c for c in CAPABILITIES if c.key == "privacy"]
    return [] if _OVERVIEW.match(text) else [c for c in CAPABILITIES if c.words.search(text)]


def asks_overview(question: str) -> bool:
    """"What can you do?": the whole tour, which the app gives itself with a model up too (L-chat-3654). A question on one
    thing ("can you search the web?") still reaches a model with the app's line (CHAT_PLAN decision 75)."""
    return asks(question) and not _CHANGES.match(text := _clean(question)) and not _named(text)


def answer(
    question: str, *, prefs: dict | None = None, model_running: bool = False, voice: str = "natural", recent=(), seed: str = "", subject: str = "", speaker: str = ""  # noqa: ANN001
) -> str:
    """The capability line for `question`: whether, how, and the switch.
    `prefs` are the saved preferences (the switches' state)."""
    prefs = prefs or {}
    text = _clean(question)
    if _CHANGES.match(text):
        #: The list the chip's own answer gives, so typed and pressed agree.
        return guide_intent.changes_line(question)
    found = _named(text)
    if not found:
        return overview(question, model_running=model_running, voice=voice, recent=recent, seed=seed, subject=subject, speaker=speaker)
    c = found[0]
    if c.key == "privacy":
        return _private(c, text)
    lines = []
    if c.model and model_running:
        lines.append("Yes, with the model you have connected.")
    else:
        lines.append(c.can)
    lines.append(c.how)
    if c.switch:
        on = bool(prefs.get(c.switch, False))
        lines.append(f"It is {'on' if on else 'off'} now, in {c.where}.")
    return " ".join(lines)


# --- an ask with nothing to act on: "surprise me", "open", "make a note" ------------------------

ASK_FILLER = r"(?:please |pls |can you |could you |would you |go ahead and )*"
_VAGUE = re.compile(
    rf"^{ASK_FILLER}(?:"
    r"(?:do|show|give|tell|make|find|try|play|pick|get) (?:me )?(?:smth|something|somethin|sumthing|anything|stuff|a thing|one thing)(?: (?:cool|fun|nice|interesting|useful|good|awesome|neat|special|different|random|amazing|impressive))?(?: for me| now| please)?"
    r"|(?:surprise|impress|amaze|entertain) me"
    r"|(?:i'?m|im|i am) (?:so )?(?:bored|stuck|lost|unsure)"
    r"|(?:what|anything) (?:else )?(?:cool|fun|interesting)(?: can you do)?"
    r"|show off|do your thing|wow me"
    r")[?.! ]*$",
    re.I,
)
BARE_VERBS = {
    "open": "open", "find": "find", "search": "find", "show": "find", "delete": "delete", "remove": "delete", "pin": "pin",
    "unpin": "unpin", "summarise": "summarise", "summarize": "summarise", "tag": "tag", "rename": "rename", "link": "link",
    "remind": "reminder", "move": "move", "create": "new", "make": "new", "add": "new", "write": "new", "start": "new", "new": "new",
}
_BARE = re.compile(
    rf"^{ASK_FILLER}(?P<verb>{'|'.join(BARE_VERBS)})(?: me)?(?: (?:a|an|any|some|one|the|my))?(?: (?P<noun>note|notes|reminder|reminders|thing|file|one))?[?.! ]*$",
    re.I,
)
#: "add a task", "new goal": the thing is named and what it is is not, so it is asked for.
_BARE_PART = re.compile(
    rf"^{ASK_FILLER}(?:add|create|make|new|set|start)(?: me)?(?: (?:a|an|another|the|my))?(?: new)? (?P<part>task|to[- ]?do|goal)(?: (?:to|on) (?:my |the )?(?:to[- ]?do )?list)?[?.! ]*$",
    re.I,
)
#: The offered chips (`composer_suggest`) that name an act but no note: each asks which note, as the bare verb does (L-chat-337).
_CHIP_KIND = {"link two notes": "link", "unlink two notes": "unlink", "take a tag off": "untag", "add a line to a note": "append"}


def open_ended(question: str) -> str:
    """"vague" for a request with no direction, the act's name ("open",
    "find", "delete", "pin", ...) for a bare action with no object, else ""."""
    q = " ".join((question or "").split())
    #: "can you do anything fun" asks what Atlas can do; it is answered, not
    #: met with "Cool how?" (INBOX 1561).
    if _VAGUE.match(q):
        return "" if asks(q) else "vague"
    if (chip := _CHIP_KIND.get(q.lower().rstrip("?.! "))):
        return chip
    if (part := _BARE_PART.match(q)):
        return "goal" if part.group("part").lower() == "goal" else "task"
    m = _BARE.match(q)
    return _bare_kind(m) if m else ""


def _bare_kind(m: re.Match) -> str:
    """The act a bare verb (with or without its noun) starts, or "" when the
    words are a request already (`open_ended`)."""
    verb, noun = m.group("verb").lower(), (m.group("noun") or "").lower()
    kind = BARE_VERBS[verb]
    #: "show my reminders" names its object: the Reminders, read or
    #: opened, never "What should I look for?" (audit 1028 E28).
    if kind in ("find", "open") and noun.startswith("reminder"):
        return ""
    #: "make me a reminder" starts a reminder, not a note (INBOX 1668).
    if kind == "new" and noun.startswith("reminder"):
        return "reminder"
    #: "new notes" is the newest notes, not the start of making one
    #: (INBOX 1532); only the singular "new note" is unfinished.
    if verb == "new" and noun == "notes":
        return ""
    #: "make me a" and "add" alone are unfinished, not requests.
    return kind if (noun or verb in ("open", "find", "search")) else ""
