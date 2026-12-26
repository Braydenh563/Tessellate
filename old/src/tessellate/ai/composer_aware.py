"""The composer knows where you are (the owner, 2026-10-25): "Make composer
aware of your screen, recent actions and more ... 'I can see you have been
talking about this or doing this, here's how you might do that'".

The client sends a small, local context with a Guide, Chat or Ask request: the
tab on screen, the document open, the labels of the last three things done
(the undo stack's, "Moved a note to the bin"), and the server adds the recent
chat topic from the turns it already holds. This module turns that into three
things, all the app's own wording around values it was handed:

- `opening`: a short line that says what the app can see, for a greeting;
- `closing`: a "pick up where you left off" next step after an answer;
- `model_context`: the same facts as a labelled block for a model, which
  leads while one runs (CHAT_PLAN decision 75).

**Privacy.** Nothing leaves the machine, and a note is named only when the
server can read it as a plain note: a private, binned or board note never
is (`note_title`), and an action label that quotes a name is dropped. Which
wording is chosen comes from the seed (the chat's, the day and the Ask again
count), so a replayed answer says the same and a new one does not.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

#: What the client calls each tab, in the words a person uses for it.
TAB_NAMES: dict[str, str] = {
    "dashboard": "Home",
    "notes": "Notes",
    "ask": "Ask",
    "chat": "Chat",
    "graph": "the Graph",
    "library": "the Library",
    "documents": "Documents",
    "timeline": "the Timeline",
    "reminders": "Reminders",
    "settings": "Settings",
}

#: A question to ask next for where you are: the how-to the Guide answers.
TAB_HOWTO: dict[str, str] = {
    "dashboard": "how do I arrange my home page",
    "notes": "how do I tag a note",
    "ask": "how do I ask about one note",
    "chat": "how do I attach a note to a chat",
    "graph": "how do I link two notes",
    "library": "how do I add a file",
    "documents": "how do I find text in a document",
    "timeline": "how do I jump to a date",
    "reminders": "how do I add a reminder",
}

MAX_ACTIONS = 3
MAX_LABEL = 60
_QUOTES = re.compile(r"[\"'“”‘’`]")


@dataclass(frozen=True)
class Awareness:
    tab: str = ""  # a name from TAB_NAMES, or ""
    open_title: str = ""  # a plain note's or a document's title, never a private one's
    actions: tuple[str, ...] = ()  # newest first, at most MAX_ACTIONS
    topic: str = ""  # what the last chat turns were about
    space: str = ""  # the space the person is in; context only, never awareness by itself (L-chat-868)
    key: str = field(default="", compare=False)

    @property
    def known(self) -> bool:
        return bool(self.tab or self.open_title or self.actions or self.topic)


#: An undo label is said after "I can see you ...", so it has to be something the person did: "Renamed a speaker".
_DID = re.compile(r"^(?:\w{2,}ed|made|set|put|sent|took|wrote|kept|hid|brought|split|undid|cut|drew|ran|read|left|gave|chose|started)\b", re.I)
_CHANGED = re.compile(r"^(?P<name>[^:]+): (?P<was>.+) to (?P<now>.+)$")


def _said(label: str) -> str:
    """The label as something done, or "": a setting's "Status bar clock: off to on" was read out as it stands (owner, 2026-12-24)."""
    if change := _CHANGED.match(label):
        name, now = change["name"], change["now"]
        if now.lower() in ("on", "off"):
            return f"Turned {now.lower()} {name}"
        return f"Changed {name} from {change['was']} to {now}"
    return label if _DID.match(label) else ""


def clean_actions(labels: object) -> tuple[str, ...]:
    """The last three action labels, newest first. A label that carries a quote
    (it would be naming something) or is long is dropped, never trimmed."""
    if not isinstance(labels, (list, tuple)):
        return ()
    out: list[str] = []
    for label in reversed(labels):
        text = " ".join(str(label or "").split())
        if not text or len(text) > MAX_LABEL or _QUOTES.search(text):
            continue
        if not (text := _said(text)):
            continue
        out.append(text)
        if len(out) == MAX_ACTIONS:
            break
    return tuple(out)


def tab_name(tab: object) -> str:
    return TAB_NAMES.get(str(tab or "").strip().lower(), "")


def build(*, tab: object = None, open_title: str = "", actions: object = None, topic: str = "", space: str = "") -> Awareness:
    """Awareness from what the request carried; every part is optional."""
    title = " ".join(str(open_title or "").split())[:60]
    said = " ".join(str(topic or "").split())[:40]
    #: A bare month or weekday is a window word, not what the talk was about.
    return Awareness(tab=tab_name(tab), open_title=title, actions=clean_actions(actions), topic="" if is_date_word(said) else said, space=" ".join(str(space or "").split())[:40])


def _pick(options: tuple[str, ...], seed: str, salt: str) -> str:
    digest = hashlib.sha256(f"{seed}:{salt}".encode()).digest()
    return options[digest[0] % len(options)]


def _lower(action: str) -> str:
    return action[:1].lower() + action[1:]


#: The surfaces the chat itself is typed in: "you're in Chat", said in Chat,
#: tells the person nothing (INBOX 1459), so they are never said alone.
_TALKING_IN = frozenset({"Chat", "Ask"})


def _where(aw: Awareness) -> str:
    tab = "" if aw.tab in _TALKING_IN else aw.tab
    if aw.open_title and tab:
        return f"you're in {tab} with “{aw.open_title}” open"
    if aw.open_title:
        return f"“{aw.open_title}” is open"
    if tab:
        return f"you're in {tab}"
    return ""


_OPENINGS = (
    "I can see {where}.",
    "Looks like {where}.",
    "From here, {where}.",
    "I can tell {where}.",
)
_ACTION_OPENINGS = (
    "I can see you {did} a moment ago.",
    "You {did} just now, I noticed.",
    "I saw you {did} a moment ago.",
)


def opening(aw: Awareness, seed: str) -> str:
    """One short line of what the app can see, or "" when it sees nothing."""
    where = _where(aw)
    if where:
        return _pick(_OPENINGS, seed, "open").format(where=where)
    if aw.actions:
        return _pick(_ACTION_OPENINGS, seed, "act").format(did=_lower(aw.actions[0]))
    return ""


_PICK_UP_OPEN = (
    "Shall we carry on with “{title}”? I can go through what is left in it with you.",
    "You have “{title}” open. Ask me “what is left in {title}” or “what does {title} link to”.",
    "Want to pick up “{title}” where you left it? I can go through it with you.",
)
_TOPIC = (
    "You were talking about {topic}; ask me “what did I write about {topic}” if you want to go on.",
    "We were on the subject of {topic}. I can pull up the notes on it again.",
)
#: A topic that is a day or a span ("3 November", "last week") is said as one
#: (INBOX 1739: "We were on November. I can pull the notes on it up again.").
_DAY_TOPIC = (
    "You were asking about {topic}; ask me “what did I write around {topic}” to see the days either side.",
    "We were looking at {topic}. I can pull up the notes from around then.",
)
_DATE_WORDS = frozenset(
    "january february march april may june july august september october november december "
    "monday tuesday wednesday thursday friday saturday sunday today yesterday tomorrow week weekend month year "
    "fortnight morning evening night".split()
)


def is_date_word(word: str) -> bool:
    """A month, a weekday or a span noun: a window, never a subject."""
    return word.strip().lower() in _DATE_WORDS


def is_day_topic(topic: str) -> bool:
    """Whether the topic is a time phrase as a whole ("3 November", "last week")."""
    from tessellate.ai import when as when_words

    found = when_words.find(topic or "")
    return bool(found) and not (topic.replace(found[0][2], "").strip(" ,"))
_HOWTO = (
    "If it helps, ask me “{howto}” and I will show you.",
    "A good next question here: “{howto}”.",
    "To get going, ask me “{howto}”.",
)


def unfinished(aw: Awareness) -> bool:
    """Whether there is something to carry on with: a note or document still
    open, or a chat topic still being talked about. An action label (the undo
    stack's "Pinned a note") is a finished act, so it is never a resume
    (INBOX 1414: a pin was offered as "part-way through something")."""
    return bool(aw.open_title or aw.topic)


_THIS = re.compile(r"\b(?:this|it|that|the open)\b(?:\s+(?:note|doc|document|page|draft|one))?|\bwhat(?:'s| is) left\b", re.I)
_PRONOUN = re.compile(r"\b(?:she|he|her|him|his|they|them|their|there)\b", re.I)
_SMALL = frozenset("the a an of to in on and or for my your what about is are do does i me with".split())


def about_open(title: str, asked: str) -> bool:
    """Whether the question is about the open note: it names the note's
    words, or points at it ("this", "what is left"). An answer on cloud
    computing does not end on "You have “test draft” open" (INBOX 1420)."""
    if not asked:
        return True
    named = {w for w in re.findall(r"[a-z0-9]+", title.lower()) if w not in _SMALL}
    words = set(re.findall(r"[a-z0-9]+", asked.lower()))
    return bool(named & words) or bool(_THIS.search(asked))


#: A greeting or "what's next": the turns an offer to pick up the open note belongs on (L-chat-700).
_RESUME_TURN = re.compile(
    r"^\W*(?:(?:hi|hello|hey|hiya|good (?:morning|afternoon|evening))\b.{0,20}|what(?:'s|’s| is| should i do)? (?:next|now)|what now|where was i|where did i leave off|carry on|continue)\W*$", re.I
)


def _belongs(title: str, asked: str, cited: tuple[str, ...] | list[str]) -> bool:
    """Whether the offer to pick up the open note belongs on this turn: the answer drew on it, or the
    turn is a greeting or "what's next". An answer that cited other notes is about them, whatever a "that"
    or "it" in the question points at (the owner, 2026-12-16: a friend question closed on an unrelated note)."""
    if title in cited or bool(_RESUME_TURN.match(asked or "")):
        return True
    return not cited and about_open(title, asked)


def resumes(aw: Awareness, line: str) -> bool:
    """Whether `line` is the offer to pick up the open note, the one `api/chat_service_walk` answers."""
    return bool(aw.open_title) and f"“{aw.open_title}”" in line


def _asked_already(howto: str, asked: str) -> bool:
    """The suggested how-to is the question just answered."""
    words = set(re.findall(r"[a-z]+", howto.lower()))
    return bool(asked) and words <= set(re.findall(r"[a-z]+", asked.lower()))


def closing(
    aw: Awareness,
    seed: str,
    avoid: tuple[str, ...] | list[str] = (),
    *,
    related: bool = True,
    asked: str = "",
    cited: tuple[str, ...] | list[str] = (),
) -> str:
    """The "here's how you might do that" step: a resume line only when
    something is unfinished, then one thing to ask. The thing to ask is the
    tab's how-to, offered only when it follows from the question just
    answered (`related`) and is not that question. "" when there is nothing
    to build on, or when every wording has been said in the last replies
    (`avoid`)."""
    if not aw.known:
        return ""
    said = "\n".join(avoid)
    howto = _closing_howto(aw, related, asked)
    open_said = bool(aw.open_title) and _belongs(aw.open_title, asked, cited)
    #: The topic carries over only to a question with no subject of its own
    #: (audit 1030 Z52): after Sara, "what is on 4 November" is not about her.
    topic_said = bool(aw.topic) and (about_open(aw.topic, asked) or bool(_PRONOUN.search(asked)))
    for step in range(4):
        line = _closing_line(aw, f"{seed}:{step}", open_said, howto, topic_said)
        if line and line not in said:
            return line
    return ""


def _closing_howto(aw: Awareness, related: bool, asked: str) -> str:
    """The tab's how-to, when it follows from the question and is not it."""
    tab_key = next((k for k, v in TAB_NAMES.items() if v == aw.tab), "")
    howto = TAB_HOWTO.get(tab_key, "") if related else ""
    return "" if howto and _asked_already(howto, asked) else howto


def _closing_line(aw: Awareness, salted: str, open_said: bool, howto: str, topic_said: bool = True) -> str:
    """One wording of the closing for one salt."""
    lines: list[str] = []
    if open_said:
        lines.append(_pick(_PICK_UP_OPEN, salted, "title").format(title=aw.open_title))
    elif aw.topic and topic_said:
        lines.append(_pick(_DAY_TOPIC if is_day_topic(aw.topic) else _TOPIC, salted, "topic").format(topic=aw.topic))
    if howto and not aw.open_title:
        lines.append(_pick(_HOWTO, salted, "howto").format(howto=howto))
    return " ".join(lines)


def model_context(aw: Awareness) -> str:
    """The same facts as a labelled block for a model. Facts only: the model
    decides whether any of it matters to the question."""
    if not aw.known:
        return ""
    parts = []
    if aw.tab:
        parts.append(f"on {aw.tab}")
    if aw.open_title:
        parts.append(f"open: {aw.open_title}")
    if aw.actions:
        parts.append("last actions: " + "; ".join(aw.actions))
    if aw.topic:
        parts.append(f"recent chat topic: {aw.topic}")
    if aw.space:
        parts.append(f"space: {aw.space}")
    return "[On screen now, from this device only, may be stale: " + ", ".join(parts) + "]"
