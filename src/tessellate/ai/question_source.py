"""Where a question is answered from: the notes, the app's own help, or neither (L-general-3110).

Chat and the Guide look alike, and each used to refuse the other's question
("what is on Friday", "which model are you using"). The owner said yes to one
box that says which it used. So every box that takes a question asks this
module first, and a reply says afterwards what it drew on (`api/onebox.py`).

**Read from the words, then from whether the notes hold them.** "How do I
bake the sourdough" and "how do I back up my notes" have one shape; what
tells them apart is that the first one's words are in a note and the second
one's are in the help. The notes are asked only whether they hold a word: no
sentence of a note is read here, so nothing of one can reach an answer about
the app. A private note's words are sealed and never match.

**A follow-on keeps to what the last answer was about** (`used` on the last
turn), unless its own words plainly name the other. A choice that is not sure
says so, and the reply offers the other source rather than refusing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import app_howto, composer_guide, guide_lead, guide_outside, help_chat, intent, personal, question_noise, setting_asks
from tessellate.core.lazyre import lazy_compile

NOTES, APP, BOTH, NEITHER = "notes", "app", "both", "neither"
#: What a reply may say it used, on the wire and in a turn echoed back.
USED = (NOTES, APP, BOTH, NEITHER)

#: The offer's own words, and a way to say it outright: "..., in my notes", "..., in the app".
IN_NOTES, IN_APP = "in my notes", "in the app"
_SAID = lazy_compile(r"[\s,]+(?:in|from|using) (?:(?P<notes>my notes|my notebook)|(?:the |this )?(?P<app>app|app's help|help))\s*[?.!]*$", re.I)
#: The app named outright. Not "atlas" or "help" alone: both are words of a note.
_THE_APP = lazy_compile(r"\b(?:(?:the|this) app|tessellate|memorymap|the guide)\b", re.I)
#: A question of the asker's own things, whatever words of the app's it borrows.
_OF_MINE = lazy_compile(r"\b(?:what|when|where|who|which|how (?:much|many|long|far|old|often))\b.*\b(?:my|our|i|we|i've|i'm)\b", re.I)
_HOW_I = lazy_compile(r"^\W*how (?:do|can) i\b", re.I)
#: A follow-on that leans on the answer before it.
_LEANS = lazy_compile(r"^\W*(?:and|also|what about|how about|but|so|then|or)\b|\b(?:it|its|that|this|they|them|their|those|these|one|ones|there|too|instead|else)\b", re.I)


#: A request that names no part of the app is for the notes: "summarise everything".
_DO = lazy_compile(r"^\W*(?:please )?(?:summari[sz]e|list|find|show|tell|give|write|draft|rewrite|translate|compare|explain)\b", re.I)


@dataclass(frozen=True)
class Choice:
    """`used` is where to look; `sure` is False when the other source might be what was meant."""

    used: str
    sure: bool = True
    #: The question with "in my notes" or "in the app" taken off.
    question: str = ""
    #: The question before, when this one leans on it and both are about the app.
    before: str = ""

    @property
    def other(self) -> str:
        """The question that asks the other source, for the chip under a reply that was not sure."""
        if self.sure or self.used not in (NOTES, APP):
            return ""
        said = re.sub(r"[\s?.!]+$", "", self.question)
        return f"{said[:1].upper()}{said[1:]}, {IN_APP if self.used == NOTES else IN_NOTES}?"


def read_as(question: str) -> str:
    """The question with its slips put right, for choosing only; the reply still says what it took it to mean."""
    text = re.sub(r"\bu\b", "you", " ".join(question_noise.tidy(question or "").split()), flags=re.I)
    text = re.sub(r"\br (?=you\b)", "are ", text, flags=re.I)
    return help_chat._read_as(text)[0] if text else ""  # noqa: SLF001


def _held(session: Session, words: list[str]) -> tuple[int, bool]:
    """(how many of `words` some note holds, whether one note holds them all). A private note is not looked in: which
    source a reply names would say what it holds."""
    from tessellate.core.database import LIKE_ESCAPE, Entry, like_escape

    def says(word: str):  # noqa: ANN202
        stem = word[:-1] if len(word) > 4 and word.endswith("s") else word
        return Entry.content.ilike(f"%{like_escape(stem)}%", escape=LIKE_ESCAPE)

    def found(*tests) -> bool:  # noqa: ANN002
        return session.scalar(select(Entry.id).where(Entry.is_deleted == False, Entry.is_private == False, *tests).limit(1)) is not None  # noqa: E712

    each = [says(word) for word in dict.fromkeys(words)][:8]
    return sum(found(test) for test in each), bool(each) and found(*each)


def _of_the_app(text: str) -> bool:
    """The question names the app, its model, a setting or a shortcut: nothing in a note answers it."""
    return bool(
        setting_asks.names_one(text) or guide_lead.yes_no(text) or _THE_APP.search(text)
        or intent.classify(text) == intent.ABOUT_APP or re.search(r"\b(?:keyboard )?(?:shortcut|hotkey)s?\b", text, re.I)
    )


def _by_words(session: Session, text: str, lean: str) -> Choice:
    """The choice from the question alone; `lean` is the box's own source, taken where the words fit either."""
    if _of_the_app(text):
        return Choice(APP)
    #: "How do I chat with my notes" asks how, whatever it is about.
    if guide_lead.asks_notes(text) or (personal.about_own_notes(text) and not _HOW_I.match(text)):
        return Choice(NOTES)
    if lean == NOTES and _DO.match(text) and not help_chat.names_app(text):
        return Choice(NOTES)
    words = composer_guide._content(text)  # noqa: SLF001
    held, together = _held(session, words)
    asks_how = bool(guide_outside.HOW_TO_APP.match(text)) and not (_OF_MINE.search(text) and not re.match(r"^\W*(?:how|where) (?:do|does|can) (?:i|my)\b", text, re.I))
    topics = help_chat.topics_for(text)
    fits = bool(topics) and (help_chat.names_app(text) or not words or app_howto.holds(" ".join(words), topics[0]))
    if fits and asks_how:
        return Choice(lean, sure=False) if together and words and not help_chat.names_app(text) else Choice(APP, sure=not together or not words)
    if fits and not held and (lean == APP or not _OF_MINE.search(text)):
        return Choice(APP, sure=personal.general(text))
    if held or personal.about_own_record(text):
        return Choice(NOTES, sure=together or not fits)
    if guide_outside.about_the_world(text):
        return Choice(NEITHER)
    return Choice(APP if lean == APP else NOTES, sure=lean == APP or not topics)


def _leans(text: str) -> bool:
    return bool(_LEANS.search(text)) or len(composer_guide._content(text)) < 2  # noqa: SLF001


def choose(session: Session, question: str, used: str | None = None, before: str = "", lean: str = NOTES) -> Choice:
    """Where `question` is answered from. `used` is what the last reply said it used, `before` the question it answered."""
    if said := _SAID.search(question or ""):
        bare = (question or "")[: said.start()].strip()
        if len(bare.split()) > 1:
            #: With no comma the words are the question's own: "any conflicts in my notes" is read whole.
            whole = said["notes"] and not bare.endswith(",") and "," not in said[0]
            return Choice(NOTES if said["notes"] else APP, question=question.strip() if whole else bare)
    text = read_as(question)
    choice = replace(_by_words(session, text, lean), question=" ".join((question or "").split()))
    if used not in (NOTES, APP) or choice.used == used:
        return replace(choice, before=before) if used == APP and choice.used == APP and _leans(text) else choice
    #: The words say one thing and the talk another: the talk wins only where the words lean on it.
    if _leans(text) and (not choice.sure or (used == APP and _held(session, composer_guide._content(text))[0] == 0 and not guide_lead.asks_notes(text))):  # noqa: SLF001
        return Choice(used, sure=False, question=choice.question, before=before if used == APP else "")
    return choice


def parts(question: str) -> list[str]:
    """The questions one message asks, each answered from its own source."""
    from tessellate.ai.composer import asked_parts

    return asked_parts(question or "")


def about_the_app(choice: Choice, tab: str | None = None) -> str:
    """The question as the help is asked it: "it" said as what the last answer about the app was about ("can I export
    it" after a mind map), where the help has something on that."""
    about = _subject(choice.before) if choice.before else ""
    named = re.sub(r"\b(?:it|one|them)\b", about, choice.question, count=1, flags=re.I) if about else choice.question
    return named if named != choice.question and help_chat.topics_for(named, tab) else choice.question


def _subject(before: str) -> str:
    """"a mind map" of "how do I make a mind map", "a backup" of "how do I back up my notes"."""
    if re.search(r"\bback(?:ing)?[ -]?up\b", read_as(before), re.I):
        return "a backup"
    read = app_howto.asked(read_as(before))
    rest = re.sub(r"^\s*\w+\s+(?:(?:up|down|on|off|out|in)\s+)?", "", read[1]) if read and read[1] else ""
    return rest if 0 < len(rest.split()) <= 4 else ""
