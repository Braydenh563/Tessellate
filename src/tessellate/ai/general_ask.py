"""What a question asks for when a model runs: the person's own notes, or something anyone could teach.

"Teach me the quadratic equation" was sent with six unrelated notes and the rule "ONLY the notes", so the
model refused to teach (INBOX 1997, L-chat-3653). A question about the person ("my", "I wrote", a day they
lived) is still the notes' alone; a general one that no note answers goes to the model with no notes at
all, and the app says so in one plain line (`NOT_FROM_NOTES`).
"""

from __future__ import annotations

import re

from tessellate.ai import meaning, particular
from tessellate.core.calendar_words import WEEKDAY_ALT_LOWER

#: Under a taught answer, said by the app and never left to the model.
NOT_FROM_NOTES = "This is general knowledge from the model, not from your notes."

#: "Teach me", "can you show me", "I want to learn": the asking, whose "me" and "I" are nobody's notes.
_FRAME = re.compile(
    r"^(?:(?:hey|hi|ok|okay|so|and|please|atlas|well|now|then)[, ]+)*"
    r"(?:(?:can|could|would|will) you (?:please )?|please )?"
    r"(?:(?:teach|tell|show|give|help|remind|walk|talk|write|make|draft|suggest|recommend|draw) (?:me|us)\b(?: through)?|explain (?:to )?(?:me|us)\b"
    r"|i(?:'d| would)? (?:want|need|like|have) to (?:learn|know|understand|see)|i (?:do not|don't|dont|can't|cannot) (?:understand|get|remember)"
    r"|(?:how|where)(?: long| much| many| often)? (?:do|can|could|should|would) (?:i|we)\b|when should (?:i|we)\b|(?:can|could|should) (?:i|we)\b|do you know)",
    re.IGNORECASE,
)
_PERSONAL = re.compile(r"\b(?:i|i'm|im|i've|ive|i'd|i'll|me|my|mine|myself|we|we're|our|ours|us)\b", re.IGNORECASE)
_NOTEBOOK = re.compile(
    r"\b(?:notes?|notebook|entr(?:y|ies)|journals?|diary|saved|wrote|written|jotted|captured|categor(?:y|ies)|tag(?:s|ged)?|reminders?|to-?dos?|tasks?)\b",
    re.IGNORECASE,
)
#: A day or a stretch of days near now: what was done in it is the notebook's.
_NEAR_NOW = re.compile(
    r"\b(?:today|tonight|yesterday|tomorrow|lately|recently|(?:this|last|next|past) (?:week|weekend|month|year|night|few)"
    r"|" + WEEKDAY_ALT_LOWER + r")\b",
    re.IGNORECASE,
)
#: How a question or a request for a thing to be made opens. Anything else ("the boiler is broken") keeps the notes' path.
_ASKS = re.compile(
    r"^(?:teach|explain|define|describe|compare|contrast|write|compose|draft|invent|suggest|recommend|solve|prove|derive|convert|outline|translate|(?:the )?differences? between|(?:the )?(?:definition|meaning) of|(?:some )?(?:tips|ideas|advice) (?:for|on)"
    r"|what|what's|whats|which|who|who's|whom|whose|why|when|where|how|is|are|was|were|does|do|did|can|could|should|would|will"
    r"|(?:give|tell|help|walk|talk) (?:me|us)|show (?:me|us) (?:how|why|what|an?|the (?:steps|way|difference))|i (?:want|need|like|do not|don't|dont|can't|cannot)|i'd like"
    r"|(?:list|name|give) (?:the )?(?:\d+|two|three|four|five|ten|some|a few))\b",
    re.IGNORECASE,
)
#: "Who is Dana": one name nobody famous needs, asked as a person in the notes would be.
_WHO_IS = re.compile(r"^(?:who(?:'s| is| was)|when(?:'s| is)|where(?:'s| is)) [a-z][a-z'-]*\??$", re.IGNORECASE)
#: What comes before the asking. "Can you" goes too: "can you explain tides" asks, "can you delete the old ones" does not.
_LEAD = re.compile(r"^(?:(?:hey|hi|ok|okay|so|and|please|atlas|well|now|then|(?:can|could|would|will) you)[, ]+)+", re.IGNORECASE)

#: Words that ask and name no subject, so a note that holds one is not a match on it.
_ASKING = frozenset(
    "a an the of to in on at for from by with and or but if so as is are was were be been am do does did done can could should would will shall may might must "
    "has have had having what which who whom whose why when where how that this these those there here it its they them their he she his her you your "
    "i me my mine we us our im ive id ill whats teach explain define describe compare contrast write compose draft suggest recommend give tell show help "
    "walk talk through name list outline please some any about between into than then not no yes more most much many work works working example examples "
    "instance mean means meaning thing things way ways like want need know learn understand get got make made use used using good best difference note notes "
    "find say said says saying long often just also really very bit simple simply basics basic idea ideas "
    "simply simple simpler again detail details further go on continue keep going shorter longer elaborate expand clarify rephrase reword another one it else exactly needed".split()
)

_EXAMPLE = re.compile(
    r"^(?:(?:ok|okay|and|so|please|cool|great|now|thanks)[, ]+)*(?:(?:can|could|would|will) you (?:please )?)?"
    r"(?:(?:show|give|tell|write|do|try)(?: (?:me|us))? )?(?:an?|another|one|one more|some|a few|more|two|three)?\s*(?:quick |simple |worked |real |concrete |easy |other |more )*"
    r"examples?(?: of (?:it|that|this|those|one))?(?: please| pls| then| now)?[.?! ]*$"
    r"|^(?:like what|such as|for (?:example|instance)|e\.?g\.?)[.?! ]*$",
    re.IGNORECASE,
)


#: "Like I'm ten" says how to teach it, and "who wrote" asks after a book, not a note.
_NOT_THEIRS = re.compile(r"\b(?:like|as if|as though) i(?:'m| am|m| were) .*$|^who (?:wrote|has written)\b", re.IGNORECASE)
#: "Tell me when the lease ends" asks what the rest asks.
_TELL = re.compile(r"^(?:tell|show|give|remind) (?:me|us) (?=(?:what|when|where|who|which|how|whose)\b)", re.IGNORECASE)


def _tidy(question: str) -> str:
    return " ".join((question or "").replace("\u2019", "'").split())


#: "How do I look after the fern": the asking in two words or more, so the fern alone is the subject.
_CARE = re.compile(r"\b(?:look(?:ing)? after|tak(?:e|ing) care of|car(?:e|ing) for|deal(?:ing)? with|go(?:ing)? about)\b", re.IGNORECASE)


def subject_stems(question: str) -> set[str]:
    """The stems of the words the question is about, without the words that only ask."""
    return {meaning.stem(w) for w in meaning.words_of(_CARE.sub(" ", _tidy(question))) if w not in _ASKING and (len(w) > 1 or w.isdigit())}


#: What joins two things asked about at once: "compare gym and running" asks about each.
_JOINED = re.compile(r",|\b(?:and|or|vs\.?|versus|with|against)\b", re.IGNORECASE)


def subjects(question: str) -> list[set[str]]:
    """The stems of each thing the question asks about."""
    return [stems for part in _JOINED.split(_tidy(question)) if (stems := subject_stems(part))]


def is_personal(question: str) -> bool:
    """Whether the question is about the person, their days or their notes."""
    text = _NOT_THEIRS.sub(" ", _tidy(question))
    if _NOTEBOOK.search(text) or _NEAR_NOW.search(text) or _WHO_IS.match(text):
        return True
    return bool(_PERSONAL.search(_FRAME.sub(" ", text, count=1)))


def is_general(question: str) -> bool:
    """Whether a model may answer this from what it knows when no note does. A turn that names no subject ("do the
    thing", "what's this?") is not one, and neither is one that asks after a thing of somebody's life."""
    text = _LEAD.sub("", _tidy(question))
    return bool(_ASKS.match(text)) and bool(subject_stems(text)) and not is_personal(text) and not particular.asks_one_thing(_TELL.sub("", text))


def asks_example(question: str) -> bool:
    """"Show me an example", "for example?": a turn that names no subject but the one before it."""
    return bool(_EXAMPLE.match(_tidy(question)))


#: A turn that only points at the answer before it ("explain it more simply", "why", "another one").
_POINTS_BACK = re.compile(
    r"\b(?:why|how so|how come|go on|continue|keep going|again|another|more|simpl\w+|shorter|longer|details?|elaborate|expand|explain|clarify|rephrase|reword|exactly|else|one|ones|needed)\b",
    re.IGNORECASE,
)


#: What a short follow-on asks of the thing just talked about ("and how much was that", "where do they live", "who is paying").
_SLOTS = frozenset(meaning.stem(w) for w in (
    "time day date place address price cost costs colour size number room conditions condition reason name phone email result next happens happen happened paying pay paid "
    "due back live lives staying start starts finish end ends open called old big far left else exactly needed though there coming long soon late early"
).split())
_FOLLOW_WORDS = 7
#: "What can you do" is about the app, not the last answer.
_YOU = re.compile(r"\byou\b", re.IGNORECASE)


def _asks_a_slot(text: str) -> bool:
    """Whether a short question names nothing of its own but the fact it wants."""
    if len(text.split()) > _FOLLOW_WORDS or not _ASKS_ON.match(text) or _PERSONAL.search(text) or _NOTEBOOK.search(text) or _NEAR_NOW.search(text):
        return False
    return not _YOU.search(text) and subject_stems(text) <= _SLOTS


_ASKS_ON = re.compile(r"^(?:(?:and|but|so|ok|okay)[, ]+)*(?:(?:for|with|at|by|from|to|in) )?(?:what|who|whom|whose|when|where|why|which|how|any|is|are|was|were|did|does|do)\b", re.IGNORECASE)


def _has_no_subject(text: str) -> bool:
    """"An example of that", "and how much was that", "why does it": nothing named, and nothing of the person's own."""
    return asks_example(text) or _asks_a_slot(text) or bool(_POINTS_BACK.search(text) and not subject_stems(text) and not is_personal(text))


def _stands_alone(question: str) -> bool:
    return not asks_example(question) and not _asks_a_slot(question) and bool(subject_stems(question) or not _POINTS_BACK.search(question))


def leans_on(question: str, history: list[dict] | None) -> str:
    """The question a turn with no subject of its own leans on: the last one asked that names one, or ""."""
    if not _has_no_subject(_tidy(question)):
        return ""
    asked = (str((t or {}).get("question") or "").strip() for t in reversed(history or []))
    return next((q for q in asked if q and _stands_alone(q)), "")
