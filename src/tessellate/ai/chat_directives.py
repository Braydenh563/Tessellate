"""Held directives: "talk like a pirate" or "24 hour time" kept for the
conversation until it is cancelled (the owner, 2026-12-07, INBOX):

    "if im in a chat conversation and I say, speak to me like a pirate. then
    it will do so within that chat until i say otherwise ... maybe it can ask
    if it wants that to be permanent or temporary, if permanent it might be in
    the what it learned"

One module for every conversational surface (Chat, the popup agent, Ask, the
Guide, the documents assistant), each with one hook: `begin` reads the turn,
`chat_directives_render` shapes the answer, `prompt_line` tells a model.

**Where it is held.** In the conversation itself: every answer carries the
chat's held list back to the page (`held`), the page sends it with the next
turn's history and saves it with the turn, so a reopened chat still talks like
a pirate. A page that does not echo it still works for as long as the
directive is in the history it sends (`held_from` replays the questions).

**Always** is the store that already holds what the AI was taught: Settings,
What it remembers (`UserPreference`, the memory stream the model reads every
turn). Never a second store: the composer reads the same rows here, so the
owner's saved "use British spelling" now shapes answers with no model too, and
"stop using British spelling" can turn it off there.

**Tokens.** A held list is short strings: a key ("pirate", "uk"), a name
("name=Sam"), or a key with a minus ("-uk"), which turns a saved preference off
in this conversation only.
"""

from __future__ import annotations

import logging
import re
from contextlib import contextmanager
from dataclasses import dataclass, field

from tessellate.core.listing import listed
from tessellate.ai import answer_brevity, directive_scope, meaning, style_asks, variants
from tessellate.ai.chat_directives_render import clock_pairs, local, short, whole
from tessellate.core.lazyre import lazy_compile

log = logging.getLogger(__name__)

__all__ = ["Spec", "SPECS", "Turn", "begin", "local", "whole", "prompt_line", "scope", "stepped"]


@dataclass(frozen=True)
class Spec:
    key: str
    label: str  # "British spelling", in a sentence
    said: str  # the acknowledgement, "I'll use British spelling"
    keep: str  # the saved preference's words
    prompt: str  # the model's instruction
    opposite: str = ""


SPECS: dict[str, Spec] = {s.key: s for s in (
    Spec("pirate", "pirate talk", "Arr, I'll talk like a pirate", "Talk like a pirate.", "talk like a pirate (ahoy, aye, ye, matey)"),
    Spec("brief", "short answers", "I'll keep my answers short", "Keep answers short.", "keep every answer to one or two sentences", "detailed normal"),
    Spec("formal", "a formal tone", "I'll keep a formal tone", "Use a formal tone.", "use a formal tone with no contractions", "friendly"),
    Spec("clock24", "the 24 hour clock", "I'll give times on the 24 hour clock", "Use 24 hour time.", "write every clock time on the 24 hour clock, as 19:30", "clock12"),
    Spec("clock12", "the 12 hour clock", "I'll give times on the 12 hour clock", "Use 12 hour time.", "write every clock time on the 12 hour clock, as 7:30pm", "clock24"),
    Spec("uk", "British spelling", "I'll use British spelling", "Use British spelling.", "use British spelling (colour, organise, centre)", "us"),
    Spec("us", "American spelling", "I'll use American spelling", "Use American spelling.", "use American spelling (color, organize, center)", "uk"),
    Spec("metric", "metric units", "I'll give measurements in metric units", "Use metric units.", "give measurements in metric units (km, kg, °C)", "imperial"),
    Spec("imperial", "imperial units", "I'll give measurements in imperial units", "Use imperial units.", "give measurements in imperial units (miles, lb, °F)", "metric"),
    *(Spec(*row) for row in style_asks.SPECS),
    Spec("dayfirst", "dates day first", "I'll write dates day first", "Write dates day first.", "write dates day first, as 7 December", "monthfirst"),
    Spec("monthfirst", "dates month first", "I'll write dates month first", "Write dates month first.", "write dates month first, as December 7", "dayfirst"),
)}


def spec(key: str) -> Spec:
    """The spec of a key, a name ("name=Sam") made on the spot."""
    if key.startswith("name="):
        name = key.split("=", 1)[1]
        return Spec(key, f"calling you {name}", f"I'll call you {name}", f"Call me {name}.", f"address the user as {name}")
    return SPECS[key]


# Reading -----------------------------------------------------------------

_TARGETS = {
    "pirate": r"\b(?:like|as) an? pirate\b|\bpirate (?:mode|talk|speak|voice|style|accent|lingo)\b|\bbe a pirate\b|\bin pirate\b",
    "brief": r"\b(?:be|keep it|stay|answer|reply|talk|write) (?:more |very )?(?:brief|briefer|briefly|concise|terse|succinct)\b|\b(?:brief|briefer|concise|terse|succinct|short(?:er)?) (?:answers|replies|responses)\b|\bkeep (?:it|things|them|answers|replies|your answers) (?:short|brief)\b|\bless wordy\b|\bin fewer words\b" + style_asks.BRIEF_MORE,
    "formal": r"\b(?:be|sound|stay|talk|speak|write|answer|reply|keep it) (?:more |very )?formal(?:ly)?\b|\bformal (?:tone|voice|style|register|english|language)\b|\bmore formal(?:ly)?\b" + style_asks.FORMAL_MORE,
    "clock24": r"\b(?:24|twenty[ -]?four)[ -]?(?:hour|hr|h)s?[ -]?(?:time|times|clock|format|notation)\b|\bmilitary time\b|\b(?:use|switch to|in) (?:the )?(?:24|twenty[ -]?four)[ -]?(?:hour|hr|h)\b(?!s)(?:[ -]?(?:time|times|clock|format|notation)\b)?",
    "clock12": r"\b(?:12|twelve)[ -]?(?:hour|hr|h)s?[ -]?(?:time|times|clock|format|notation)\b|\bam (?:and |or |/ ?)pm\b",
    "uk": r"\b(?:british|uk|english|proper|aussie|australian) (?:spelling|spellings|english)\b|\bspell(?:ing|s)? (?:it |things |words |everything )?(?:the )?british(?: way)?\b|\bbritish english\b",
    "us": r"\b(?:american|us) (?:spelling|spellings|english)\b|\bspell(?:ing|s)? (?:it |things |words |everything )?(?:the )?american(?: way)?\b",
    "metric": r"\bmetric (?:system|units?|measurements?)\b|(?<!\bthe )(?<!\ba )(?<!\bmy )(?<!\bthis )(?<!\bthat )(?<!\byour )\bmetric\b(?! tons?\b)",
    "imperial": r"\bimperial (?:units|measurements|system)\b|\b(?:use|in|switch to) imperial\b",
    **style_asks.TARGETS,
    "dayfirst": r"\b(?:dates? )?day first\b|\bday before (?:the )?month\b|\b(?:british|uk) dates?\b",
    "monthfirst": r"\b(?:dates? )?month first\b|\bmonth before (?:the )?day\b|\b(?:american|us) dates?\b",
}
_TARGET_RE = {k: lazy_compile(v) for k, v in _TARGETS.items()}
_CALL_ME = lazy_compile(r"\bcall me ([a-z][a-z']{0,19}(?: [a-z][a-z']{0,19})?)(?= (?:from now on|please|instead|in this chat|for now|always)\b|[\s.]*$)")
#: A name held for this chat only; a plain "call me Sam" is the Settings name (`ai/address.py`).
_HERE = lazy_compile(r"\b(?:in|for) (?:this|the rest of (?:this|the)) (?:chat|conversation|session)\b|\bfor now\b|\bjust here\b")
_NOT_NAMES = frozenset("back later tomorrow when if at on in after before sometime anytime now soon maybe a an the that this it what please".split())

#: The person telling, not asking: "use", "talk", "I'd like you to", "from now on".
_CUE = lazy_compile(
    r"^(?:(?:please|ok|okay|hey|and|also|now|so|right|oh|actually|atlas)\s+)*"
    r"(?:(?:can|could|would|will) you (?:please )?|i (?:want|need|would like|prefer|like|wish) (?:you to |it )?|i'?d (?:like|prefer|rather) (?:you to |it )?|let'?s |you (?:should|must|can|will) |please )?"
    r"(?:use|speak|talk|answer|reply|respond|write|give|show|tell|say|be|keep|switch|stick|call|put|do|spell|start|go|act|pretend|make|always|only|stay|from now on)\b"
)
#: "Pirate mode on", "turn on pirate mode": told with no leading verb.
_MODE_ON = lazy_compile(r"\bmode on\b|\b(?:turn|switch) on\b")
#: Show, tell, give and say ask for something: a target after them is a
#: directive only in a manner shape ("give me the time in 24 hour time"),
#: never as the thing asked for ("give me the metric for churn", L-world-class-932).
_ASKS = lazy_compile(r"\b(?:show|tell|give|say)\b")
_SHAPE_BEFORE = lazy_compile(r"\b(?:in|using|with|like|as|on|use|switch to|be|keep it|stay|talk|speak|answer|reply|write|go)\s+(?:more\s+|very\s+)?$")
_SHAPE_AT = lazy_compile(r"(?:in|like|as|be|keep|stay|talk|speak|answer|reply|write|less|military)\b")
#: A notes noun straight after a target makes it part of a name: "metric
#: conversions", "formal tone guidelines note", "keep it short notes".
_OBJECT = lazy_compile(
    r"\s*(?:notes?|notebook|essays?|docs?|documents?|guidelines?|guides?|plans?|meetings?|conversions?|classe?s?|homework"
    r"|files?|lists?|pages?|entry|entries|articles?|reports?|projects?|ideas?|party|tours?|recipes?|lessons?|worksheets?"
    r"|charts?|tables?|letters?|emails?|dinners?|templates?|membership|number|chats? (?:log|history))\b"
)
_TOLD = lazy_compile(style_asks.TOLD)
_ANYWHERE = lazy_compile(r"\bfrom now on\b|\bgoing forward\b|\bfor the rest of (?:this|the) (?:chat|conversation|session)\b|\bin this (?:chat|conversation|session)\b|\buntil i say\b|\bfrom here on\b")
_ALWAYS = lazy_compile(r"\b(?:always|every (?:chat|conversation|time)|all (?:my )?chats|permanently|for good|forever|everywhere|by default)\b")
_REMEMBER = lazy_compile(r"^(?:please )?(?:remember|note|save|keep in mind)(?: that)?\b")
_FORGET = lazy_compile(r"^(?:please )?(?:forget|unlearn)(?: that)?\b")
_STOP = lazy_compile(r"\b(?:stop|quit|drop|cancel|no more|enough|cut out|don'?t|do not|no longer|no need to|turn off|switch off)\b")
_NAMES = {
    "pirate": r"pirat\w*|\barr+\b", "brief": r"\bbrief\w*|\bshort\w*|\bconcise|\bterse", "formal": r"\bformal\w*",
    **style_asks.NAMES,
    "clock24": r"\b24\b|twenty[ -]?four|military", "clock12": r"\b12\b|twelve", "uk": r"british|\buk\b|english spelling",
    "us": r"american|\bus spelling", "metric": r"metric|celsius|kilomet\w*", "imperial": r"imperial|fahrenheit",
    "dayfirst": r"day first", "monthfirst": r"month first", "name": r"call(?:ing)? me|my name|nickname",
}
_NAMES_RE = {k: lazy_compile(v) for k, v in _NAMES.items()}
_ALL = lazy_compile(
    r"^(?:(?:ok|okay|please|now|alright|right|and|atlas|actually)\s+)*"
    r"(?:stop (?:that|it|this|all (?:of )?that|doing that)|(?:talk|speak|answer|reply|write) normal(?:ly)?(?: again)?|(?:go |get )?back to normal|be normal(?: again)?|normal (?:mode|voice)|drop (?:the act|it|that)|enough(?: of that)?|cut it out|knock it off|reset (?:that|your (?:voice|style|tone))|you can stop(?: now| that)?|that'?s enough)"
    r"(?:\s+(?:please|now|thanks|thank you))*$"
)
#: The one question asked of a new directive, and the two one-tap answers.
_HELD_END = " in this chat until you say stop."
ASK_LINE = "Just this chat, or always?"
CHOICES = ["Just this chat", "Always"]
_JUST = lazy_compile(r"^(?:just |only )?(?:(?:for |in )?(?:this|the) (?:chat|conversation|session|one)|here|for now|temporar(?:y|ily))(?: please| only)?$")
_KEEP = lazy_compile(r"^(?:yes,? )?(?:always|permanent(?:ly)?|forever|every (?:chat|time)|remember (?:it|that)|keep it|save it|for good|all chats)(?: please)?$")
#: "Make it shorter", "say that like a pirate": the last answer again, reshaped (topic carry).
_AGAIN = lazy_compile(r"^(?:(?:can|could) you |please )?(?:make (?:it|that|this) (?:shorter|briefer|more concise|short)|shorter|(?:say|put|give|write|do) (?:it|that|this)(?: again)? (?:shorter|more briefly|in fewer words|(?P<how>.+))|tl;?dr|too long)(?: please)?$")
_ONCE = lazy_compile(r"\b(?:in|using|with|on) (?:the )?$")

_VOCAB = frozenset(
    "pirate british spelling american formal formally brief briefly concise metric imperial celsius fahrenheit "
    "military normal normally speak talk answer always remember forget permanently temporary conversation "
    "stop hour twenty twelve clock english spell calling answers dates month".split()
)


def plain(text: str) -> str:
    """The message lower-cased, its punctuation and stretched spaces gone, and a
    slip in a directive's own words read as the word (`meaning.fold_typo`,
    read-only): "talk like a pirat", "britsh spelling", "talk normaly"."""
    low = re.sub(r"[^\w' /-]+", " ", str(text or "").lower().replace("’", "'"))
    words = []
    for word in low.split():
        if len(word) >= 4 and word.isalpha() and not variants.is_english(word):
            word = meaning.fold_typo(word, set(_VOCAB)) or word
        words.append(word)
    return " ".join(words)


def targets(text: str) -> list[str]:
    """Every key a sentence names, cue or none (a saved preference's words)."""
    low = plain(text)
    found = [k for k, pattern in _TARGET_RE.items() if pattern.search(low)]
    if called := _called(low, text):
        found.append(called)
    return found


def _called(low: str, original: str) -> str:
    m = _CALL_ME.search(low) if _HERE.search(low) else None
    if not m or m.group(1).split()[0] in _NOT_NAMES:
        return ""
    said = re.search(r"(?i)\bcall me ([A-Za-z][A-Za-z']*(?: [A-Za-z][A-Za-z']*)?)", original or "")
    words = (said.group(1) if said else m.group(1)).split()[: len(m.group(1).split())]
    return "name=" + " ".join(w[:1].upper() + w[1:] for w in words)


def _is_told(low: str) -> bool:
    return bool(_CUE.search(low) or _ANYWHERE.search(low) or _MODE_ON.search(low) or _TOLD.search(low))


def _shaped(low: str, key: str) -> bool:
    """The target stands where a directive puts it, not as a notes noun:
    "use metric" and "keep it formal" are told; "show my notes on metric
    conversions" and "use the metric notes" ask (L-world-class-932)."""
    found = _TARGET_RE[key].search(low) if key in _TARGET_RE else None
    if found is None:
        return True
    if _OBJECT.match(low, found.end()):
        return False
    manner = bool(_SHAPE_BEFORE.search(low, 0, found.start()) or _SHAPE_AT.match(low, found.start()))
    return manner or bool(_TOLD.search(low) or _ANYWHERE.search(low) or _MODE_ON.search(low) or not _ASKS.search(low, 0, found.start()) and _CUE.search(low))


def _rest(low: str) -> str:
    """What is left of a message once its directive words are taken out, when
    it also asks something ("give me the time in 24 hour time" asks the time)."""
    for pattern in (*_TARGET_RE.values(), _ANYWHERE, _ALWAYS, _CALL_ME):
        low = pattern.sub(" ", low)
    low = re.sub(r"\b(?:please|and|also|then|ok|okay|use|using|in|with|on|the|to|me|you|talk|speak|answer|reply|write|be|keep|always|from|now|like|a|i|want|would|could|can|it|switch|stick|tell)\b", " ", low)
    return " ".join(low.split())


# The held list -------------------------------------------------------------

_TOKEN = lazy_compile(r"^-?(?:[a-z0-9]{2,12}|name=[A-Za-z][A-Za-z' ]{0,40})$")
MAX_HELD = 12


def clean(held) -> list[str]:  # noqa: ANN001
    """A held list from the page, kept to the tokens this module makes."""
    out = []
    for token in held or []:
        token = str(token or "").strip()
        base = token.lstrip("-")
        if _TOKEN.match(token) and (base in SPECS or base.startswith("name=") or base == "name") and token not in out:
            out.append(token)
    return out[:MAX_HELD]


def _family(key: str) -> str:
    return "name" if key.startswith("name") else key


def _add(keys: list[str], key: str) -> list[str]:
    drop = {key, "-" + key, *(SPECS[key].opposite.split() if key in SPECS else ())}
    return [k for k in keys if k not in drop and not (key.startswith("name=") and _family(k.lstrip("-")) == "name")] + [key]


def effective(held, saved) -> list[str]:  # noqa: ANN001
    """The keys in force: the saved ones, then the chat's own on top (a chat's
    "American spelling" beats a saved British one; "-uk" switches it off)."""
    keys: list[str] = []
    for key in saved or []:
        keys = _add(keys, key)
    for token in held or []:
        if token.startswith("-"):
            keys = [k for k in keys if _family(k) != _family(token[1:])]
        else:
            keys = _add(keys, token)
    return keys


def held_from(history) -> list[str] | None:  # noqa: ANN001
    """The chat's held list as its history carries it: the newest turn's
    `held`, then any later question that set or cancelled one replayed on
    top (a page that does not echo `held` keeps what its history shows).
    None when the conversation never held anything."""
    turns = [t for t in (history or []) if isinstance(t, dict)]
    held, start = None, 0
    for at in range(len(turns) - 1, -1, -1):
        if isinstance(turns[at].get("held"), list):
            held, start = clean(turns[at]["held"]), at + 1
            break
    for turn in turns[start:]:
        held = _replayed(held, str(turn.get("question") or ""))
    return held


def _replayed(held, question: str):  # noqa: ANN001, ANN202
    low = plain(question)
    if _ALL.match(low) and held:
        return []
    if _is_told(low) and not _STOP.search(low):
        for key in targets(question):
            held = _add(list(held or []), key)
    return held


# What it remembers (the one store) ------------------------------------------


def _saved(session) -> list[tuple[object, list[str]]]:  # noqa: ANN001
    """The saved preferences that read as directives, with their keys. Nothing
    in a private chat, which reads nothing it was taught (INBOX 1481)."""
    from tessellate.core import private_turn
    from tessellate.repo import preferences

    from tessellate.ai import adapt

    if session is None or private_turn.active() or adapt.ignoring():
        return []
    try:
        rows = preferences.active(session)
    except Exception:  # noqa: BLE001  # a notebook before the table: no saved keys, never a failed turn
        log.debug("saved preferences unreadable; no directives this turn", exc_info=True)
        return []
    out = []
    for row in rows:
        content = str(row.content or "")
        keys = [] if _STOP.search(plain(content)) else targets(content)
        if keys:
            out.append((row, keys))
    return out


def _save(session, keys: list[str]) -> str:  # noqa: ANN001
    """Each key kept in What it remembers, on and accepted (the person said so,
    so it is no proposal); a saved opposite goes off. The words it saved, or
    "" when the list is full (the cap the AI's own saving keeps, `tool_learn`)."""
    from sqlalchemy import select

    from tessellate.ai.tools.tool_learn import MAX_ACTIVE_PREFERENCES
    from tessellate.core.database import UserPreference
    from tessellate.repo import preferences

    rows = list(session.scalars(select(UserPreference)))
    _unsave(session, [o for k in keys if k in SPECS for o in SPECS[k].opposite.split()])
    room = MAX_ACTIVE_PREFERENCES - len(preferences.active(session))
    saved = []
    for key in keys:
        words = spec(key).keep
        row = next((r for r in rows if (r.content or "").strip().lower() == words.lower()), None)
        if row is None and room <= 0:
            continue
        if row is None:
            row, room = preferences.add(session, words), room - 1
        elif not row.active:
            room -= 1
        row.active, row.proposed = True, False
        saved.append(words)
    session.commit()
    return " ".join(saved)


def _unsave(session, keys: list[str]) -> list[str]:  # noqa: ANN001
    """The saved rows that hold these keys switched off (kept in the list, as
    Settings' own switch does). Their words."""
    families = {_family(k) for k in keys}
    gone = []
    for row, row_keys in _saved(session):
        if families & {_family(k) for k in row_keys}:
            row.active = False
            gone.append(str(row.content).strip())
    if gone:
        session.commit()
    return gone


# One turn ------------------------------------------------------------------


@dataclass
class Turn:
    """What a message did to the conversation's held list, and how to answer it."""

    held: list[str] | None = None  # the list after this turn; None: nothing ever held
    keys: list[str] = field(default_factory=list)  # in force for this answer
    reply: str | None = None  # the app's own answer, when the message was a directive
    asks: list[str] = field(default_factory=list)  # one-tap answers under it
    question: str | None = None  # what is left to answer, when it also asked something
    tail: str = ""  # said after that answer
    once: list[str] = field(default_factory=list)  # for this answer only ("in 24 hour time")
    asked: str = ""  # the message as typed, for the clock example the model is shown (`_line`)
    learned: list[str] = field(default_factory=list)  # in force from the learned default, told to the model
    again: bool = False  # the turn before asked again: its own answer is not history to it


@dataclass
class _Read:
    low: str
    text: str
    last_q: str
    last_a: str
    saved: list
    session: object
    private: bool
    acts: bool = False
    own_shorter: bool = False

    @property
    def saved_keys(self) -> list[str]:
        return [k for _row, keys in self.saved for k in keys]


def _last(history) -> tuple[str, str]:  # noqa: ANN001
    turns = [t for t in (history or []) if isinstance(t, dict)]
    return (str(turns[-1].get("question") or ""), str(turns[-1].get("answer") or "")) if turns else ("", "")


def _labels(keys: list[str]) -> str:
    names = [spec(k).label for k in keys]
    return listed(names)


def _saved_line(words: str) -> str:
    if not words:
        return "What it remembers is full, so it stays for this chat. Switch one off in Settings to make room."
    return f"Saved to What it remembers: {words} It applies in every chat."


def _choice(turn: Turn, r: _Read) -> bool:
    """"Just this chat" or "Always", answering the question the last turn asked."""
    if ASK_LINE not in r.last_a or not (_JUST.match(r.low) or _KEEP.match(r.low)):
        return False
    if _JUST.match(r.low):
        turn.reply = "Kept for this chat only."
        return True
    asked = targets(r.last_q)
    if r.private or r.session is None:
        turn.reply = "Nothing is saved from a private chat. It stays for this chat."
    elif _STOP.search(plain(r.last_q)):
        gone = _unsave(r.session, asked)
        turn.held = [t for t in (turn.held or []) if t.lstrip("-") not in asked]
        turn.reply = f"Turned off in What it remembers: {' '.join(gone)}" if gone else "Nothing was saved for that."
    else:
        turn.reply = _saved_line(_save(r.session, asked))
    return True


def reshapes(question: str) -> bool:
    """True for "make it shorter", "tl;dr": the last answer cut, not asked again (`api/chat_service._brief`)."""
    return bool(_AGAIN.match(plain(question)))


def _again(turn: Turn, r: _Read) -> bool:
    """"Make it shorter", "say that in 24 hour time": the last answer again."""
    m = _AGAIN.match(r.low)
    if not m or not r.last_a.strip():
        return False
    #: With nothing held, Chat's composer says its own "shorter" (a list in one sentence, every item kept,
    #: L-329); the cut here kept three rows of four.
    if r.own_shorter and not m.group("how") and not effective(turn.held, r.saved_keys):
        return False
    extra = targets(m.group("how")) if m.group("how") else ["brief"]
    if not extra:
        return False
    last = r.last_a.replace(ASK_LINE, "").strip()
    if "brief" in extra and short(last)[1] == 0:
        #: A list keeps every row under the rule, so asked to be shorter it is said in one line.
        last = answer_brevity.shape_text(last, frozenset({answer_brevity.SHORT}))
    turn.reply = whole(last, [*effective(turn.held, r.saved_keys), *extra], r.last_q)
    return True


#: The one tap under an answer the short-answers rule cut: the question again, the rule off for that answer.
WHOLE_ASK = "Show the whole answer"


def _uncut(turn: Turn, r: _Read) -> bool:
    if r.low != WHOLE_ASK.lower() or not r.last_q.strip() or plain(r.last_q) == r.low:
        return False
    turn.question, turn.once, turn.again = r.last_q, ["-brief"], True
    return True


def cut_line(left: int) -> str:
    """Said under an answer the rule cut: a short answer never passes for the whole one."""
    return f"Kept short: {left} more {'paragraph' if left == 1 else 'paragraphs'} left out."


def _cancel_all(turn: Turn, r: _Read) -> bool:
    if not _ALL.match(r.low) or not (turn.held or r.saved_keys):
        return False
    kept = effective([], r.saved_keys)
    turn.held = []
    turn.reply = "Back to normal." + (f" Saved in What it remembers, and still on: {_labels(kept)}." if kept else "")
    return True


def _named(turn: Turn, r: _Read) -> list[str]:
    """The directives in force that a "stop ..." message names."""
    if not _STOP.search(r.low):
        return []
    return [k for k in effective(turn.held, r.saved_keys) if _NAMES_RE[_family(k)].search(r.low)]


def _still_saved(named: list[str], r: _Read) -> list[str]:
    """The named ones that stay saved (switched off for this chat only);
    "... for good" switches them off in What it remembers instead."""
    saved = [k for k in named if k in r.saved_keys]
    if saved and _ALWAYS.search(r.low) and not r.private:
        _unsave(r.session, saved)
        return []
    return saved


def _cancel_named(turn: Turn, r: _Read) -> bool:
    named = _named(turn, r)
    if not named:
        return False
    saved = _still_saved(named, r)
    held = [t for t in (turn.held or []) if t not in named]
    turn.held = held + [f"-{k}" for k in saved if f"-{k}" not in held]
    turn.reply = f"Stopped {_labels(named)}."
    if saved:
        turn.reply += f" It's still saved in What it remembers. {ASK_LINE}"
        turn.asks = list(CHOICES)
    return True


def _remember(turn: Turn, r: _Read) -> bool:
    #: Chat has the remember act, a card with confirm and undo (L114, `act_registry`), so "remember that ..." is its.
    told = _FORGET.match(r.low) or (_REMEMBER.match(r.low) and not r.acts)
    keys = targets(r.text) if told else []
    if not keys:
        return False
    if r.private or r.session is None:
        turn.reply = "Nothing is saved from a private chat."
    elif _FORGET.match(r.low):
        gone = _unsave(r.session, keys)
        turn.held = [t for t in (turn.held or []) if t.lstrip("-") not in keys] if turn.held is not None else None
        turn.reply = f"Turned off in What it remembers: {' '.join(gone)}" if gone else f"Nothing was saved for {_labels(keys)}."
    else:
        turn.reply = _saved_line(_save(r.session, keys))
    return True


def _hold(turn: Turn, r: _Read) -> bool:
    keys = targets(r.text)
    if not keys:
        return False
    if not _is_told(r.low):
        return _once(turn, r, keys)
    keys = [k for k in keys if _shaped(r.low, k)]
    if not keys:
        return False
    ack = _ack(turn, r, keys)
    if len(_rest(r.low).split()) >= 2:
        turn.question, turn.tail = _without(r.text), ack
    else:
        turn.reply = ack
    return True


def _ack(turn: Turn, r: _Read, keys: list[str]) -> str:
    """The app's line for a told directive: saved for good, or held in this chat and asked once."""
    said = "; ".join(spec(k).said for k in keys)
    words = _save(r.session, keys) if _ALWAYS.search(r.low) and not r.private and r.session is not None else None
    if words:
        return f"{said}. {_saved_line(words)}"
    for key in keys:
        turn.held = _add(list(turn.held or []), key)
    ack = f"{said}{_HELD_END}"
    if words == "":
        return f"{ack} {_saved_line('')}"
    #: A name kept for good is the Settings name ("call me Sam", `ai/address.py`), so it is not asked.
    if any(not k.startswith("name=") for k in keys):
        ack, turn.asks = f"{ack} {ASK_LINE}", list(CHOICES)
    return ack


def _once(turn: Turn, r: _Read, keys: list[str]) -> bool:
    """"What's on today in 24 hour time": this answer only, nothing held."""
    first = min((m.start() for k in keys if k in _TARGET_RE for m in [_TARGET_RE[k].search(r.low)] if m), default=-1)
    if first < 0 or not (_ONCE.search(r.low[:first]) or re.match(r"(?:in|using|with|on) ", r.low[first:])):
        return False
    turn.once, turn.question = keys, _without(r.text)
    return True


def _without(text: str) -> str:
    """The question with its directive words taken out, as typed otherwise."""
    out = text
    for pattern in (*_TARGET_RE.values(), _ANYWHERE, _ALWAYS):
        out = re.sub(pattern.pattern, " ", out, flags=re.I)
    out = re.sub(r"(?i)\b(?:in|using|with|on|and)\s*(?:the\s*)?([.?!]?)\s*$", r"\1", " ".join(out.split()))
    out = re.sub(r"(?i)^\W*(?:(?:please|can you|could you) )*(?:talk|speak|answer|reply|write)\s*(?:,|and|then)\s+(?=\w)", "", out)  # "talk like a pirate and tell me ..."
    return out.strip(" ,;") or text


def _asked_key(r: _Read) -> str | None:
    """The length or plainness this message asks for ("make it shorter", "more detail"), or None."""
    again = _AGAIN.match(r.low)
    if again:
        keys = targets(again.group("how")) if again.group("how") else ["brief"]
    elif _is_told(r.low) and not _STOP.search(r.low):
        keys = [k for k in targets(r.text) if _shaped(r.low, k)]
    else:
        return None
    return next((k for k in keys if k in ("brief", "detailed", "plain", "normal")), None)


def _learn(turn: Turn, r: _Read) -> None:
    """One ask counted toward the default (Chat, L-chat-2238): the third alike moves it, said once with its undo."""
    from tessellate.ai import adapt_answers_use as learned

    key = None if r.private else _asked_key(r)
    say = learned.asked(key) if key else None
    if not say:
        return
    #: The default just moved for good, so "until you say stop" and "just this chat, or always?" are answered already.
    kept = [line.replace(_HELD_END, ".").replace(ASK_LINE, "").strip() for line in (turn.reply or "", turn.tail)]
    if turn.reply is not None:
        turn.reply = f"{kept[0]} {say}"
    else:
        turn.tail = f"{kept[1]} {say}".strip()
    turn.asks = [*(a for a in turn.asks if a not in CHOICES), learned.UNDO_ASK]


def _undo_default(turn: Turn, r: _Read) -> bool:
    from tessellate.ai import adapt_answers_use as learned

    if r.private or r.low != learned.UNDO_ASK.lower():
        return False
    learned.undo_default()
    turn.reply = "Put back. Answers are a normal length again."
    return True


#: "make this less wordy: in order to be able to ...": work on the text that came with it, not how to answer from now on.
_TEXT_GIVEN = lazy_compile(r"^\s*(?:(?:please|can you|could you|pls) )*(?:make|rewrite|reword|rephrase|put|turn|say|shorten|write) (?:this|it|that)\b[^:\n]{0,40}:\s*\S+(?:\s+\S+){2}|^\s*(?:say|tell me) (?:something |anything )?(?:in|like) (?:a )?pirate(?: speak| talk| voice)?\W*$", re.I)


def begin(question: str, history, session=None, *, private: bool = False, acts: bool = False, own_shorter: bool = False, learns: bool = False) -> Turn:  # noqa: ANN001
    """One message read against its conversation: the held list after it, the
    keys in force, and the app's own reply when it was a directive, a cancel,
    a choice or a reshaping of the last answer. Any other message is answered
    as it would be, with the keys in force. `acts`: the surface has the
    composer's acts, so "remember that ..." is left to its remember card.
    `own_shorter`: the surface says a bare "shorter" itself when nothing is held (Chat)."""
    saved = [] if private else _saved(session)
    last_q, last_a = _last(history)
    r = _Read(plain(question), str(question or ""), last_q, last_a, saved, session, private, acts, own_shorter)
    turn = Turn(held=held_from(history), asked=str(question or ""))
    for step in () if _TEXT_GIVEN.match(str(question or "")) else (_undo_default, _choice, _uncut, _again, _cancel_all, _cancel_named, _remember, _hold):
        if step(turn, r):
            break
    if learns:
        _learn(turn, r)
    from tessellate.ai import adapt_answers_use, adapt

    learned = [] if private or adapt.ignoring() else adapt_answers_use.learned_keys()
    held = effective(turn.held, [*learned, *r.saved_keys])
    turn.learned = [k for k in learned if k in held and k not in (turn.held or [])]
    turn.keys = effective(turn.once, held)
    return turn


# The model -----------------------------------------------------------------

def _prompt(key: str, asked: str) -> str:
    """One directive's instruction; a clock's example is the asked time worked out (`clock_pairs`)."""
    pairs = clock_pairs(asked, key)
    if not pairs:
        return spec(key).prompt
    return f"{spec(key).prompt.split(', as ')[0]} ({'; '.join(pairs)})"


def _line(told: tuple, off: tuple, asked: str = "") -> str:
    """The model's line for the conversation's own directives (the saved ones
    already reach it as USER PREFERENCE lines, `memory.persona_with_memory`)."""
    if not told and not off:
        return ""
    said = [f"In this conversation, {'; '.join(_prompt(k, asked) for k in told)}." if told else ""]
    if off:
        said.append(f"Ignore the saved preference for {_labels(list(off))} here.")
    said.append("This shapes your replies only, never text you write into notes, documents or edits.")
    return " ".join(s for s in said if s)


prompt_line = directive_scope.prompt_line


@contextmanager
def scope(turn: Turn | None):
    """The turn's own directives in force for a model call made inside it."""
    said = [*turn.learned, *(turn.held or []), *turn.once] if turn else []
    off = tuple(k[1:] for k in said if k.startswith("-"))
    told = tuple(k for k in said if not k.startswith("-") and k not in off)
    with directive_scope.live(_line(told, off, turn.asked if turn else "")):
        yield


def stepped(lines, turn: Turn | None):  # noqa: ANN001, ANN201
    """`lines` with `scope` entered around each step, as `private_turn.stepped`
    does: a streamed turn is advanced one `next()` at a time in a copy of the
    caller's context, so a value set once would be gone on the second step."""
    source = iter(lines)
    try:
        while True:
            with scope(turn):
                try:
                    line = next(source)
                except StopIteration:
                    return
            yield line
    finally:
        close = getattr(source, "close", None)
        if close is not None:
            close()
