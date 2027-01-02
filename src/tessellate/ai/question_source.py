"""Where a question is answered from: the notes, the app's own help, or neither (L-general-3110).

Chat and the Guide look alike, and each used to refuse the other's question
("what is on Friday", "which model are you using"). The owner said yes to one
box that says which it used. So every box that takes a question asks this
module first, and a reply says afterwards what it drew on (`api/onebox.py`, `api/onebox_guide.py`).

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

from tessellate.ai import act_registry, activity_new, app_howto, general_ask, guide_lead, guide_outside, help_chat, intent, notebook_stats
from tessellate.ai import personal, question_noise, setting_asks, utilities
from tessellate.core.lazyre import lazy_compile

NOTES, APP, BOTH, NEITHER = "notes", "app", "both", "neither"
#: What a reply may say it used, on the wire and in a turn echoed back.
USED = (NOTES, APP, BOTH, NEITHER)

#: The offer's own words, and a way to say it outright: "..., in my notes", "..., in the app".
IN_NOTES, IN_APP = "in my notes", "in the app"
_SAID = lazy_compile(r"[\s,]+(?:in|from|using) (?:(?P<notes>my notes|my notebook)|(?:the |this )?(?P<app>app|app's help|help))\s*[?.!]*$", re.I)
#: The app named outright, its shortcuts, or where a setting is. Not "atlas" or "help" alone: both are words of a note.
_APP_BY_NAME = lazy_compile(r"\b(?:(?:the|this) app|tessellate|memorymap|the guide|(?:shortcut|hotkey)s?|where(?:'s| is| are) the settings? (?:for|to))\b", re.I)
#: A question of the asker's own things, whatever words of the app's it borrows.
_OF_MINE = lazy_compile(r"\b(?:what|when|where|who|which|how (?:much|many|long|far|old|often))\b.*\b(?:my|our|i|we|i've|i'm)\b", re.I)
_HOW_I = lazy_compile(r"^\W*how (?:do|can) i\b", re.I)
#: A follow-on that leans on the answer before it.
_LEANS = lazy_compile(r"^\W*(?:and|also|what about|how about|but|so|then|or)\b|\b(?:it|its|that|this|they|them|their|those|these|one|ones|there|too|instead|else)\b", re.I)


#: "What about running?" is the last question again, of another thing.
_WHAT_ABOUT = lazy_compile(r"^\W*(?:(?:and|or|but|so|then|ok|okay) )*(?:what|how) about\b", re.I)
#: "Does it work offline", asked first, is asked of the app.
_IT_THE_APP = lazy_compile(r"^\W*(?:does|do|can|will) (?:it|this) (?:work|run|need|cost|sync|support|use)\b"
                           r"|^\W*can (?:i|we) (?:use|run|install) (?:it|this) (?:on|with|without|offline)\b", re.I)
#: Words for what was shown last: "why are they linked", "what does the second one say".
_POINTS = lazy_compile(r"\b(?:it|its|they|them|their|those|these|ones?)\b|\b(?:this|that)\b(?! (?:day|week|weekend|month|year|morning|afternoon|evening)\b)", re.I)
_SHOW_ME = lazy_compile(r"^\W*(?:can|could|may) (?:i|you) (?:see|show me|have|get)\s+", re.I)
#: "A function that reverses a list": the "that" of its own words, not of an answer before it.
_OF_ITS_OWN = lazy_compile(r"\b(?:an?|the) (?:\w+ ){1,4}that\b", re.I)
#: "What's related", with no thing named: to what was shown last.
_RELATED = lazy_compile(r"^\W*what(?:'s| is| else is)? (?:related|linked|connected)\W*$", re.I)
#: What the notebook holds now, whatever part of the app its words name: "what is overdue", "what boards are there",
#: "how many reminders this week", "latest notes", "when did the backup run", "which notes are linked", "do I know a Sam".
#: "Which file types can I import" asks what the app can do.
_STATE = lazy_compile(
    r"\b(?:over)?due\b|\b(?:today|tonight|tomorrow|yesterday)\b|\b(?:this|next|last) (?:week|weekend|month|year)\b|\bmy (?:day|week|month)\b"
    r"|^\W*(?:the )?(?:latest|newest|recent|open|pinned|overdue|unfinished|upcoming)\b"
    r"|^\W*(?:what|which)\b.*\b(?:is|are|'s) (?:there|left|new|open|pinned|done|unfinished|important|happening)\b"
    r"|^\W*(?:(?:and|so|but) )?which\b(?! (?:key|button|menu|tab|page)\b)(?!.*\b(?:can|could|does|do) (?:i|you|it|we|atlas)\b)|^\W*do (?:i|we) (?:know|have)\b(?! to\b)"
    r"|^\W*what(?:'s| is| are) (?:on|in|left|new)\b|^\W*how many\b(?!.*\bcan\b)|^\W*how much (?:did|was|were)\b|^\W*when (?:did|was|were|is|are|will)\b",
    re.I)
#: "Where is the key": the person's own thing, unless it is the app's own name for a part ("where is the timeline").
_WHERE_THE = lazy_compile(r"^\W*where(?:'s| is| are) the (?P<what>[\w -]+?)\W*$", re.I)
#: What opens a question of a thing: "when", "where are", "how much was".
_ASKS_OF_A_THING = lazy_compile(r"^\W*(?:when|where|what|which|who|how (?:much|many|old|long|big|tall|far|often))\b", re.I)
#: Before "'s" these own nothing of a person's: "today's notes", "what's new"; after an article it is a part of the app.
_NOBODY = frozenset("what where when who which how that there here it let today yesterday tomorrow tonight week month year tessellate atlas".split())
_ARTICLES = frozenset(("a", "an", "the", "this", "each", "every"))
#: A question, or a follow-on said as one. Anything else ("quiz me", "summarise everything", "create a table with a
#: price column") is a request, which Chat's own readers do.
ASKS = lazy_compile(
    r"^\W*(?:and |so |but |also |then |ok |okay |hey |please )*(?:tell me |explain |show me )?"
    r"(?:how|what|where|when|why|which|who|whose|can|could|do|does|did|is|are|am|will|should|would|has|have)\b", re.I)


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
        said = self.question.rstrip("?.! \t\r\n")
        return f"{said[:1].upper()}{said[1:]}, {IN_APP if self.used == NOTES else IN_NOTES}?"


#: "What's a tag", "what is a mind map".
_DEFINED = lazy_compile(r"^\W*what(?:'s| is| are|s) (?:an? |the )?(?P<word>[\w -]+?)\W*$", re.I)
#: "Explain agent mode", "teach me the quadratic equation": the thing to be told of.
_TOLD_OF = lazy_compile(r"^\W*(?:what(?:'s| is| are|s)|(?:please )?(?:explain|describe|define|teach me|tell me)(?: about)?) "
                        r"(?!(?:the )?differences? between|(?:this|that|these|those)\b)(?:an? |the )?(?P<thing>[\w -]+?)(?: for)?\W*$", re.I)
#: The utilities that work a figure out.
_SUMS = frozenset({"sum", "list", "root", "factorial", "percent", "units", "currency"})


def read_as(question: str) -> str:
    """The question with its slips put right, for choosing only; the reply still says what it took it to mean."""
    text = re.sub(r"\bu\b", "you", " ".join(question_noise.tidy(question or "").split()), flags=re.I)
    text = re.sub(r"\br (?=you\b)", "are ", text, flags=re.I)
    text = re.sub(r"^\W*(?:please )?(?:teach|show|tell) me how to\b", "how do I", text, flags=re.I)
    return help_chat._read_as(text)[0] if text else ""  # noqa: SLF001


def _held(session: Session, words: list[str]) -> tuple[int, bool]:
    """(how many of `words` some note holds, whether one note holds them all). A private note is not looked in: which
    source a reply names would say what it holds."""
    from tessellate.core.database import LIKE_ESCAPE, Entry, like_escape

    stems = [word[:-1] if len(word) > 4 and word.endswith("s") else word for word in dict.fromkeys(words)][:8]

    def found(*said: str) -> bool:
        tests = [Entry.content.ilike(f"%{like_escape(stem)}%", escape=LIKE_ESCAPE) for stem in said]
        #: As a word: "mode" is not in a note about a model railway.
        whole = [re.compile(rf"\b{re.escape(stem)}(?:e?s|ing|e?d)?\b", re.I) for stem in said]
        notes = session.scalars(select(Entry.content).where(Entry.is_deleted == False, Entry.is_private == False, *tests).limit(50))  # noqa: E712
        return any(all(one.search(text or "") for one in whole) for text in notes)

    held = sum(found(stem) for stem in stems)
    #: A word no note holds settles it, and one word was just looked for: no second reading of the notes.
    return held, bool(stems) and held == len(stems) and (held == 1 or found(*stems))


def _names_a_part(what: str) -> bool:
    """Whether `what` is the app's own name for one of its parts, not only a word its help uses."""
    said = set(re.findall(r"\w+", what.lower()))
    return any(said <= set(re.findall(r"\w+", f"{topic['id'].replace('_', ' ')} {(topic.get('badge') or {}).get('label', '')}".lower())) for topic in help_chat.topics_for(what))


def _names_the_app(text: str) -> bool:
    """The question names the app, its model, a setting or a shortcut: nothing in a note answers it."""
    if setting_asks.names_one(text) or _APP_BY_NAME.search(text):
        return True
    #: "How do I export goods to Canada" has the help's verb and nothing of its own.
    return intent.classify(text) == intent.ABOUT_APP and not (general_ask.is_general(text) and _is_foreign(text))


#: What a request to be taught opens with: no word of the thing itself.
_ASKING = frozenset(("explain", "describe", "define", "teach", "tell", "difference"))


def _thing_words(text: str) -> list[str]:
    return [word for word in help_chat.content_words(text) if word not in _ASKING]


def _is_foreign(text: str) -> bool:
    """Whether it names a thing the help never does, whatever verb of the help's stands before it."""
    return any(not guide_outside.names_part_of_help(word) for word in _thing_words(text))


def _has_a_line(text: str) -> bool:
    """The help has one line for it (a price, a yes or no). Its words are plain ones, so a note that holds them comes
    first: "which subscription costs most", "is the pricing page done"."""
    return bool(guide_lead.yes_no(text)) and not _STATE.search(text)


def _of_the_app(text: str) -> bool:
    return _names_the_app(text) or _has_a_line(text)


def _a_line_for_chat(text: str) -> bool:
    """Not question-shaped and naming nothing of the app's: Chat's own readers take it ("notebook stats")."""
    return not (ASKS.match(text) or setting_asks.names_one(text) or _APP_BY_NAME.search(text))


def _of_the_notebook_itself(text: str) -> bool:
    """Chat's own readers count it: "what is new" is this notebook's news there, and the app's in the Guide."""
    shown = _SHOW_ME.sub("", text)
    return activity_new.read(text) is not None or (shown != text and notebook_stats.stats_is_subject(shown))


def _of_their_state(text: str, lean: str) -> bool:
    """Words that settle on the notes: what is left or done, a figure of the notebook, a look back."""
    return bool(_STATE.search(text) or _A_LEADER.search(text)) or lean == NOTES and _points_back(text)


def asks_how_i(text: str) -> bool:
    return bool(_HOW_I.match(text))


def how_to(text: str) -> str:
    """"How do I boil an egg" as the thing asked for: "How to boil an egg"; "" for one that speaks of the person."""
    said = _HOW_I.sub("How to", text.strip().rstrip("?!. "), count=1) if asks_how_i(text) else ""
    return "" if re.search(r"\b(?:i|me|my|mine|we|us|our)\b", said, re.I) else said


def _by_its_shape(text: str, lean: str) -> Choice | None:
    """The choice the question's own shape settles, before any note or help topic is looked at."""
    if intent.asks_the_kind(text):
        return Choice(APP)
    #: "What is the table number" is a booking's, not the help's line on numbered tables.
    if act_registry.numbered_ask(text) and not (guide_outside.HOW_TO_APP.match(text) or help_chat.names_app(text)):
        return Choice(NOTES)
    if lean == NOTES and (_a_line_for_chat(text) and not general_ask.is_general(text) or _of_the_notebook_itself(text)):
        return Choice(NOTES)
    if utilities.kind_of(text) in _SUMS:
        return Choice(NOTES)  # a sum is Chat's to work out: "the square root of 144" met the board's help by its words
    if _names_the_app(text):
        return Choice(APP)
    if asks_how_i(text):
        #: "How do I chat with my notes" asks how, whatever it is about.
        return Choice(NOTES) if guide_lead.asks_notes(text) else None
    if _of_neither(text):
        return Choice(NEITHER)
    return _by_whose_it_is(text, lean)


def _by_whose_it_is(text: str, lean: str) -> Choice | None:
    """The notes, where the question is of what the notebook holds or of what somebody owns."""
    #: "Which tag is biggest" is a figure of the notebook, not how tags work.
    if _of_their_state(text, lean) or _of_someones(text):
        return Choice(NOTES)
    if (where := _WHERE_THE.match(text)) and not _names_a_part(where["what"]):
        return Choice(NOTES, sure=False)
    return Choice(NOTES) if guide_lead.asks_notes(text) or personal.about_own_notes(text) else None


def _of_someones(text: str) -> bool:
    """A thing somebody owns is the person's own, whatever word of the help's it borrows: "when does Jo's passport
    expire", "where are my sister's keys", and not "a note's history"."""
    words = text.lower().replace("\u2019", "'").split()
    owned = (w[:-2] not in _NOBODY and before not in _ARTICLES for before, w in zip(["", *words], words[:-1], strict=False) if w.endswith("'s"))
    return bool(_ASKS_OF_A_THING.match(text)) and any(owned)


def _of_neither(text: str) -> bool:
    """The weather, or work the message carries: "help me with my maths homework: factorise ..." opened Settings, Help."""
    return guide_outside.asks_the_weather(text) or general_ask.brings_its_work(text)


def _points_back(text: str) -> bool:
    return bool(_POINTS.search(_OF_ITS_OWN.sub(" ", text)) or _RELATED.match(text)) and not _IT_THE_APP.match(text)


_A_LEADER = re.compile(r"\b(?:which|what) (?:tag|category|space)\b.*\b(?:biggest|largest|smallest|fullest|most|fewest|least)\b", re.I)


def _by_words(session: Session, text: str, lean: str) -> Choice:
    """The choice from the question alone; `lean` is the box's own source, taken where the words fit either."""
    if (settled := _help_with_work(session, text) or _by_its_shape(text, lean)) is not None:
        return settled
    words = _thing_words(text)
    held, together = _held(session, words)
    #: "Create a table for groceries with columns item, price": something to make, whatever word of the help's it holds.
    to_make = lean == NOTES and general_ask.is_made(text) and _a_line_for_chat(text)
    if not held and not to_make and _has_a_line(text):
        return Choice(APP)
    fits = not to_make and _help_fits(text, words)
    #: "What is this toggle" is of what is on the screen or was just said.
    if not fits and not together and general_ask.is_general(text) and not _points_back(text):
        return Choice(NEITHER)
    if fits and (helped := _by_the_help(text, lean, held, together)) is not None:
        return helped
    return _by_the_notes(text, lean, held, together, fits)


def _help_with_work(session: Session, text: str) -> Choice | None:
    """"Can you help me with my homework" opened the app's help on its Help; a note that names the work comes first."""
    if not general_ask.asks_help_with_work(text) or _held(session, [word for word in _thing_words(text) if word != "help"])[0]:
        return None
    return Choice(NEITHER)


def _by_the_notes(text: str, lean: str, held: int, together: bool, fits: bool) -> Choice:
    """The choice for a question the help does not settle."""
    if held or personal.about_own_record(text):
        return Choice(NOTES, sure=together or not fits)
    return Choice(APP if lean == APP else NOTES, sure=lean == APP or not fits)


def _help_fits(text: str, words: list[str]) -> bool:
    topics = help_chat.topics_for(text)
    return bool(topics) and _help_has(text, words, topics[0])


def _help_has(text: str, words: list[str], topic: dict) -> bool:
    #: "What's a tag": one of the topic's own words, too short for `holds`, and the notes were asked for it.
    if (named := _DEFINED.match(text)) and {named["word"].lower(), text.rstrip("?.! ").lower()} & set(topic["keywords"]):
        return True
    if (told := _TOLD_OF.match(text)) and len(told["thing"].split()) > 1:
        return _says_it(told["thing"].lower(), topic)
    return help_chat.names_app(text) or not words or app_howto.holds(" ".join(words), topic)


def _says_it(thing: str, topic: dict) -> bool:
    """A name of several words is the help's own when it names a part by them ("agent mode"): not the "import" and the
    "tax" of two sentences, nor a thing its prose gives as an example ("the quadratic formula")."""
    named = [topic["id"].replace("-", " "), *topic["keywords"], str((topic.get("badge") or {}).get("label", "")), *re.findall(r"\*\*(.+?)\*\*", str(topic["body"]))]
    return bool(re.search(rf"\b{re.escape(thing.removesuffix('s'))}", " | ".join(named).lower()))


def _by_the_help(text: str, lean: str, held: int, together: bool) -> Choice | None:
    """The choice for a question the help has words on, which a note may hold too."""
    if _asks_how(text):
        return Choice(lean, sure=False) if together and not help_chat.names_app(text) else Choice(APP, sure=not together)
    if not held and (lean == APP or not _OF_MINE.search(text)):
        return Choice(APP, sure=personal.general(text))
    return None


def _asks_how(text: str) -> bool:
    """A how-to, not a question of the asker's own things in the same words ("where did I put my keys")."""
    mine = _OF_MINE.search(text) and not re.match(r"^\W*(?:how|where) (?:do|does|can) (?:i|my)\b", text, re.I)
    return bool(guide_outside.HOW_TO_APP.match(text)) and not mine


def _leans(text: str) -> bool:
    return bool(_LEANS.search(text)) or len(help_chat.content_words(text)) < 2


def _said_outright(question: str) -> Choice | None:
    """The source the question names at its end: "..., in my notes", "..., in the app"."""
    said = _SAID.search(question)
    bare = question[: said.start()].strip() if said else ""
    if len(bare.split()) < 2:
        return None
    #: With no comma the words are the question's own: "any conflicts in my notes" is read whole.
    whole = said["notes"] and not bare.endswith(",") and "," not in said[0]
    return Choice(NOTES if said["notes"] else APP, question=question.strip() if whole else bare)


def _keeps_to_the_app(session: Session, text: str) -> bool:
    """Whether words that lean on an answer about the app are still about it, though they read as the notes'."""
    if _STATE.search(text) or guide_lead.asks_notes(text):
        return False
    return bool(_POINTS.search(text)) or not _held(session, help_chat.content_words(text))[0]


def choose(session: Session, question: str, used: str | None = None, before: str = "", lean: str = NOTES) -> Choice:
    """Where `question` is answered from. `used` is what the last reply said it used, `before` the question it answered."""
    question = question or ""
    if (named := _said_outright(question)) is not None:
        return named
    text, asked = read_as(question), " ".join(question.split())
    talk = used if used in (NOTES, APP) else None
    if _WHAT_ABOUT.match(text) and not _of_the_app(text):
        choice = Choice(talk or lean, sure=(talk or lean) == NOTES)
    else:
        choice = _by_words(session, text, lean)
        if talk and _leans(text):
            choice = _in_the_talk(session, text, choice, talk)
    leans = choice.used == APP and (talk == APP or _WHAT_ABOUT.match(text)) and _leans(text)
    return replace(choice, question=asked, before=before if leans else "")


def _a_slot(text: str) -> bool:
    """"What temperature", "what room": two or three words that ask the last answer's note for one more fact."""
    return len(text.split()) < 4 and not _of_the_app(text)


def _in_the_talk(session: Session, text: str, choice: Choice, talk: str) -> Choice:
    """The choice for words that lean on the last answer: where they say one thing and the talk another, the talk wins."""
    if talk == NOTES and _a_slot(text):
        return Choice(NOTES)
    if choice.used == talk or (choice.sure and not (talk == APP and _keeps_to_the_app(session, text))):
        return choice
    return Choice(talk, sure=False)


def about_the_app(choice: Choice, tab: str | None = None) -> str:
    """The question as the help is asked it: "it" said as what the last answer about the app was about ("can I export
    it" after a mind map), where the help has something on that."""
    about = _subject(choice.before) if choice.before else ""
    named = re.sub(r"\b(?:it|one|them|that|this|those|these)\b", about, choice.question, count=1, flags=re.I) if about else choice.question
    return named if named != choice.question and help_chat.topics_for(named, tab) else choice.question


def _subject(before: str) -> str:
    """"a mind map" of "how do I make a mind map", "a backup" of "how do I back up my notes"."""
    if re.search(r"\bback(?:ing)?[ -]?up\b", read_as(before), re.I):
        return "a backup"
    read = app_howto.asked(read_as(before))
    rest = re.sub(r"^\s*\w+\s+(?:(?:up|down|on|off|out|in)\s+)?", "", read[1]) if read and read[1] else ""
    return rest if 0 < len(rest.split()) <= 4 else ""
