"""Whether an answer about the person was made up.

Asked for a fact of theirs that no note holds, a small model gives one anyway: with a real 1.5B model on 2026-12-26,
"when is my passport due for renewal" came back as the day it was asked, and in Agent as "June 26, 2027". The figure
check under an answer (`source_check`) let the first pass, since the prompt's clock holds today's date, and a warning
under a made-up fact still leaves the fact on the page.

It errs towards leaving an answer alone: nothing read may hold any word of the thing asked about ("passport"), and the
answer must state a figure or a name nothing read holds, say something of that thing with no figure or name that was
read ("your passport is due in the near future"), or share no word with what was read. A note that says it in other words
("Rex: clinic, 5 January", asked about the vet) backs its own figures, so its answer stands. One more is caught: asked
when, an answer with no time in it that never names the thing either ("you've noted your trip to Snowdon")."""

from __future__ import annotations

import json
import re
from datetime import date, datetime, time

from tessellate.ai import fact_check, general_ask, meaning, recognise, relevance, source_check
from tessellate.core.lazyre import lazy_compile
from tessellate.core.sentence_end import SENTENCE_GAP

#: A question for a fact, not for advice or a thing to make: "what is my", "when is", "how much did I".
_FACT = lazy_compile(
    r"^(?:(?:so|and|ok|okay|hey|please|remind me|tell me|do you know|can you tell me),? )*"
    r"(?:when|where|who|whose|which|what)(?:'s| is| are| was| were| did| does| do| time| day| date| colou?r| size| number)\b"
    r"|^how (?:much|many|old|long|far|often|tall|big|heavy) (?!should|can|could|would|to\b)",
    re.IGNORECASE,
)
_FIGURE_OR_NAME = lazy_compile(r"\b\d[\w:.,]*|(?<=[\w,] )[A-Z][\w'-]+")
_WHEN = lazy_compile(r"\b(?:when|what (?:time|day|date))\b", re.IGNORECASE)
#: A time said by what comes before or after it, which the span reader does not read.
_TIED_TO = lazy_compile(r"\b(?:once|after|before|until|when|while|during|soon|early|late|always|every)\b", re.IGNORECASE)
_NO_TIME = frozenset({"place", "person", "email", "url", "phone", "tag"})
_SIDE_NOT = lazy_compile(r"\b(?:that|which|who)(?:'s| is| are| was| were| has| have)? (?:not|never|no)\b", re.IGNORECASE)
#: The day a note was written, as the prompt says it (`librarian`): the day of the note, not a fact in it.
_WRITTEN = lazy_compile(r"\(written [^)\n]*\)")
#: What a tool's reply says of itself: the asker's own words back, and the app's labels. Not a thing it read.
_ECHOED = frozenset({"query", "label", "what_to_do", "message", "hint", "note", "error"})


#: A web address behind the words of a link, and one alone: with its scheme, or a site by its name ("plumber.co.uk").
_WEB_LINK = lazy_compile(r"\[([^\]\n]{1,200})\]\(https?://([^\s)]{1,500})\)", re.IGNORECASE)
_WEB_PAGE = lazy_compile(
    r"https?://([^\s<>)\]*]{1,500})|(?<![\w@./-])((?:[a-z0-9-]{1,63}\.){1,4}(?:com|org|net|info|co\.uk|org\.uk|io|app)\b(?:/[^\s<>)\]*]{0,300})?)",
    re.IGNORECASE,
)


def without_made_up_links(answer: str, read: list[str]) -> str:
    """The answer without the web addresses nothing read holds: the words of a link stay, and a sentence goes with an
    address of its own unless it gives a figure too, or is all there is. A real 2B model ended "how much have I paid Sam"
    with a page of the plumber's that does not exist, and told them to visit it."""
    known = " ".join(read).lower()

    def made_up(address: str) -> bool:
        return address.rstrip("/.,;:!?").lower() not in known

    def page(m) -> str:  # noqa: ANN001
        return "" if made_up(m[1] or m[2]) else m[0]

    def line(text: str) -> str:
        kept = []
        for sentence in SENTENCE_GAP.split(text):
            left = _WEB_PAGE.sub(page, sentence)
            if left == sentence:
                kept.append(sentence)
            elif any(ch.isdigit() for ch in left):
                kept.append(re.sub(r"<>|\*{4}|(?<= ) +", "", left).rstrip())
        return " ".join(kept)

    linked = _WEB_LINK.sub(lambda m: m[1] if made_up(m[2]) else m[0], answer)
    if linked == answer and not any(made_up(m[1] or m[2]) for m in _WEB_PAGE.finditer(answer)):
        return answer
    said = re.sub(r"\n{3,}", "\n\n", "\n".join(line(text) if _WEB_PAGE.search(text) else text for text in linked.split("\n"))).strip()
    return said or answer


def _stems(text: str) -> set[str]:
    return {meaning.stem(w) for w in meaning.words_of(text)}


def _states_today(text: str, today: date) -> bool:
    low = text.lower()
    month = today.strftime("%B").lower()
    #: The same day of another year is not today: "in a year" goes to the model as the day it comes to.
    said = rf"\b(?:{today.day} {month}|{month} {today.day}\b)(?!,? (?!{today.year})\d{{4}})"
    return today.isoformat() in low or bool(re.search(said, low))


def _denies(sentence: str) -> bool:
    """Whether the sentence itself says no, not only a "that is not" inside it."""
    return fact_check.is_negative(_SIDE_NOT.sub(" ", sentence))


def _says_of(sentence: str, about: set[str], held: set[str]) -> bool:
    """Whether a sentence says something of the thing asked about, with no figure or name in it that was read."""
    if _denies(sentence) or not about & _stems(sentence):
        return False
    return not any(_stems(word) & held for word in _FIGURE_OR_NAME.findall(sentence))


def _asked_for(question: str) -> set[str]:
    """What a question for a fact about the person is about; nothing for any other question, nor for one on what the
    notes say, whose answer is about the notes and not the fact."""
    if not _FACT.search(question.strip()) or relevance.is_open(question) or general_ask.is_on_notes(question):
        return set()
    return general_ask.the_subject(question)


def _from_nowhere(question: str, answer: str, read: list[str], held: set[str], today: date) -> bool:
    """Whether the answer states what was not read: today's date, a figure or a name, or nothing in common with it."""
    if _states_today(answer, today) and not _states_today(" ".join(read), today):
        return True
    clock = f"the current date and time is {today}"
    if source_check.unbacked_claims(answer, source_check.Sources([*read, question, clock], question)):
        return True
    return not ({s for s in _stems(answer) if len(s) > 1} - _stems(question)) & held


def _tells_no_time(question: str, answer: str, about: set[str], today: date) -> bool:
    """Whether a question of when got neither a time nor a word of the thing asked about."""
    if not _WHEN.search(question) or about & _stems(answer) or _TIED_TO.search(answer):
        return False
    read = recognise.recognise(answer, now=datetime.combine(today, time()))
    return not any(ch.isdigit() for ch in answer) and all(span.kind in _NO_TIME for span in read)


def made_up(question: str, answer: str, read: list[str], today: date) -> bool:
    """Whether `answer` gives a fact about the person that nothing in `read` (the notes and rows, never the question or
    the date) could have given it."""
    about = _asked_for(question)
    held = _stems(" ".join(read))
    sentences = [s.strip() for s in SENTENCE_GAP.split(answer) if s.strip()]
    if not about or about & held or not sentences or _denies(sentences[0]):
        return False
    if _tells_no_time(question, answer, about, today):
        return True
    return any(_says_of(s, about, held) for s in sentences) or _from_nowhere(question, answer, read, held, today)


def from_messages(messages: list[dict], question: str) -> list[str]:
    """What an agent turn read: the rows its tools gave, and the notes handed to it with the question."""
    read = []
    for message in messages[1:]:
        text = str(message.get("content") or "")
        if message.get("role") == "tool":
            read.append(_said_by(text))
        elif message.get("role") == "user":
            read.append(_WRITTEN.sub(" ", text.replace(question, " ")))
    return read


def _said_by(text: str) -> str:
    try:
        value = json.loads(text)
    except ValueError:
        return text
    return json.dumps({k: v for k, v in value.items() if k not in _ECHOED}) if isinstance(value, dict) else text


def day_of(messages: list[dict]) -> date:
    """The day the turn was asked, as its own prompt says it."""
    clock = source_check.prompt_clock(messages)
    return date.fromisoformat(clock[0].split()[-1]) if clock else date.min
