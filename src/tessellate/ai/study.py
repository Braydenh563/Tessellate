"""Study material read out of a note, with no model (INBOX 1351: "just as good
and extremely smart" without Ollama, for lectures on battery).

Pure functions over a note's text, so each is testable with a string:

- `sections` splits a note at its headings;
- `cards` reads question and answer pairs out of it: a definition ("X is Y",
  "**X** means Y", "X: Y"), the points under a heading, a bold term in a
  sentence as a gap to fill, a `Q:` and `A:` pair a flashcard note already
  holds, and the definition turned round ("which term means ...");
- `key_terms` and `summary` are the same reading shown another way;
- `grade` checks a typed answer loosely, by the content words it shares with
  the note's own, so "a program running" still matches "a program in execution".

Every question and every answer is the note's own words (the composer's rule);
only the question frames ("What is ...?") are ours, and several are offered so
a quiz does not read as a template. Nothing is kept: a quiz is rebuilt from
the note on each turn in the same order (`ordered` hashes the topic), so the
dialogue's own text is its state (`composer_study`).
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from tessellate.core import task_line, text_memo
from tessellate.ai import realise
from tessellate.core.calendar_words import MONTH_ANY
from tessellate.core.sentence_end import SENTENCE_END
from tessellate.entry import manager_text, properties

#: One way through a line of tabs (CodeQL 2340s): the closing "#"s come off in `_heading_text`.
_HEADING = re.compile(r"^(#{1,6})[ \t]++(\S.*+)$")
_BULLET = re.compile(r"^\s*(?:[-*+]|\d{1,2}[.)])\s+(?!\[[ xX]\])(.+)$")
#: Every ticked or open box of a text, whatever its list mark, for counting (`notebook_tasks`, `composer_checklist`).
BOX = task_line.TASK
_CHECK = re.compile(task_line.named())
#: One space after a stop: the prose is folded to single spaces before the split, so no `\s+` run is left for
#: CodeQL to read as polynomial (it ignores the lookbehind; composer_brief has the same fix).
_SENTENCE_END = re.compile(SENTENCE_END + r" (?=[A-Z0-9*\"“(\[])")
_MARKUP = re.compile(r"(\*\*|__|\*|`)")
_FOOTNOTE = re.compile(r"\[\^[^\]\n]{0,300}\]|<sup>[^<]{0,6}</sup>")
#: A list marker with nothing after it ("-", "* ", "3."): an empty bullet.
_MARKER_ONLY = re.compile(r"^\s*(?:[-*+•]+|\d{1,2}[.)])\s*$")
_FOOTNOTE_LINE = re.compile(r"^\s*\[\^[^\]]{1,300}\]:")
#: No "[" inside a link's text, so a run of "[[" is read once, not from every bracket (CodeQL).
_LINK = re.compile(r"!?\[\[([^\[\]|]{1,300})(?:\|([^\[\]]{1,300}))?\]\]|\[([^\[\]]{1,300})\]\([^()]{0,1000}\)")
_BOLD = re.compile(r"\*\*([^*\n]{2,60})\*\*|__([^_\n]{2,60})__")
_PRONOUNS = frozenset({
    "it", "this", "that", "these", "those", "there", "he", "she", "they", "we", "i", "you", "which", "what", "who", "here",
    "its", "his", "her", "their", "our", "my", "your", "one", "each", "some", "all", "both", "when", "where", "how", "why",
})
_NOT_TERMS = frozenset({
    "note", "tip", "todo", "example", "warning", "remember", "important", "summary", "due", "date", "time", "when", "where",
    "who", "what", "why", "how", "q", "a", "answer", "question", "link", "source", "see", "ps", "nb", "idea", "reminder", "idea",
})
_DEF = re.compile(
    r"^(?P<term>[A-Za-z0-9][\w'’/&()-]*(?: [\w'’/&()-]+){0,4}?)\s+"
    r"(?P<verb>is defined as|is known as|is called|refers to|is when|is the|is a|is an|is|are|means|stands for)\s+(?P<body>.{10,})$"
)
_COLON = re.compile(r"^(?:[-*+]\s+)?\**(?P<term>[A-Za-z0-9][^:*\n]{1,40}?)\**\s*[:–-]\s+(?P<body>\S.{7,})$")
#: Each side starts and ends on a non-space, so trailing tabs have one reading (CodeQL).
#: Possessive runs, so no two repeats can share a character (CodeQL py/polynomial-redos on
#: "Q.!" and a long run of "**"); each side's trailing blanks are stripped where it is read.
_QA = re.compile(r"^\**+Q\**+[:.]\**+[ \t]*+(?P<q>\S[^\n]*+)\n+\**+A\**+[:.]\**+[ \t]*+(?P<a>\S[^\n]*+)$", re.M)

STOP = frozenset(
    "a an the of and or to in on at for with by from as is are was were be been being it its this that these those there their them "
    "they he she we you your our my i me not no but if then so than too very can could will would should may might must do does did "
    "have has had having into onto over under about up down out off per via also just only each every any some more most other such "
    "which what when where who whom whose how why".split()
)


def _heading_text(found: re.Match) -> str:
    """A heading's words without its closing marks ("## Plan ##" is "Plan")."""
    return found.group(2).rstrip().rstrip("#").rstrip() or found.group(2).strip()


def clean(text: str) -> str:
    """Plain words: links to their text, markup off, spaces folded."""
    text = _FOOTNOTE.sub("", manager_text.unpictured(text or ""))
    text = _LINK.sub(lambda m: m.group(2) or m.group(1) or m.group(3) or "", text or "")
    return " ".join(_MARKUP.sub("", text).split())


@text_memo.lru(16384)
def stem(word: str) -> str:
    """A crude stem, enough to match "processes" to "process" and "running" to "run"."""
    w = re.sub(r"[^a-z0-9]", "", word.lower())
    for suffix in ("ing", "ies", "es", "ed", "ly", "s"):
        if len(w) > len(suffix) + 3 and w.endswith(suffix):
            w = w[: -len(suffix)] + ("y" if suffix == "ies" else "")
            break
    return w[:6]


def content_stems(text: str) -> list[str]:
    seen: list[str] = []
    for word in re.findall(r"[A-Za-z0-9][A-Za-z0-9'’-]*", clean(text)):
        if word.lower() in STOP:
            continue
        s = stem(word)
        if s and s not in seen:
            seen.append(s)
    return seen


@dataclass
class Section:
    level: int
    title: str
    lines: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(self.lines).strip()


#: A line that is code whatever its fence: an assignment or a call. Alone it
#: could be an equation in a maths note, so only a run of two is dropped.
_CODEY = re.compile(r"^\s*(?:[A-Za-z_][\w.]*(?:\[[^\]]*\])?\s*(?:[-+*/%]?=|\+\+|--)\s*\S.*|[A-Za-z_][\w.]*\(.*\)\s*;?|(?:def|class|import|from|return|for|while|if|elif|else|print|const|let|var|function|#include)\b[^.]*[:;{(]\s*)$")
_FENCE = re.compile(r"^\s*(?:>\s*)*(?:```|~~~)")
_LIST_LINE = re.compile(r"^\s*(?:[-*+]|\d{1,2}[.)])\s")


def _drop_code(lines: list[str]) -> list[str]:
    """`lines` without code: fenced (``` or ~~~), indented after a blank line,
    or a run of two lines that read as statements."""
    kept: list[str] = []
    fenced = False
    prev_blank, prev_list, in_indent = True, False, False
    for line in lines:
        if _FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        blank = not line.strip()
        indented = line.startswith(("    ", "\t")) and not blank
        in_indent = indented and (in_indent or (prev_blank and not prev_list))
        if in_indent:
            continue
        if not blank:
            prev_list = bool(_LIST_LINE.match(line)) or (prev_list and line.startswith((" ", "\t")))
        prev_blank = blank
        kept.append(line)
    return _drop_statement_runs(kept)


def _drop_statement_runs(lines: list[str]) -> list[str]:
    """Two or more adjacent lines that each read as a statement are code
    pasted without a fence; one alone is left (an equation)."""
    out: list[str] = []
    run: list[str] = []
    for line in [*lines, ""]:
        if line.strip() and _CODEY.match(line) and not line.rstrip().endswith((".", "?", "!")):
            run.append(line)
            continue
        if len(run) == 1:
            out += run
        run = []
        out.append(line)
    return out[:-1]


def sections(content: str) -> list[Section]:
    """The note split at its headings; text before the first is level 0.
    Code is not prose: a fence, an indented block or a pasted run of
    statements is never a sentence to quiz or summarise."""
    out = [Section(0, "")]
    #: A properties block is the note's settings, never its prose ("tags:
    #: [meeting] date: ..." was the summary of a note, audit 1029 X19).
    for line in _drop_code(properties.strip(content or "").splitlines()):
        found = _HEADING.match(line)
        if found:
            out.append(Section(len(found.group(1)), clean(_heading_text(found))))
        else:
            out[-1].lines.append(line)
    return [s for s in out if s.title or s.text]


#: A list marker before a line's words: "- ", "* ", "3. ", "[ ] ", "- [x] ".
_TITLE_MARK = re.compile(r"^(?:[-*+]\s+|\d{1,3}[.)]\s+)?(?:\[[ xX]\]\s+)?")
_FIRST_END = re.compile(SENTENCE_END + r"\s")


def note_title(content: object, *, size: int = 80) -> str:
    """`title_of` for the text or a note dict, without a label's colon
    ("Ice Breakers:" over its list is named "Ice Breakers", L-chat-481). ""
    for a note with no words; a caller that wants "Untitled" says so itself."""
    return title_of(content.get("content") if isinstance(content, dict) else content, size=size).rstrip(":").rstrip()


@text_memo.by_text(8192)
def title_of(content: str, *, size: int = 80) -> str:
    """**The one reader of a note's name from its text** (second eye F13: eight
    readers named one note eight ways; `composer_frame.note_title` is its
    public door): its heading, else its first line with a list or checkbox
    marker, emphasis and links off, cut at a sentence when the line has two and
    at a word with an ellipsis past `size` (`realise.cut_title`, audit 1029 C9)."""
    #: Every picture written in, `![alt](url)` too: the alt read "!Fern|360|left" as a name (the Unfinished widget).
    for line in manager_text.unpictured(properties.strip(str(content or "")), manager_text.PICTURE).splitlines():
        if not line.strip():
            continue
        heading = _HEADING.match(line)
        text = clean(_TITLE_MARK.sub("", _heading_text(heading) if heading else line.strip(), count=1))
        if heading:
            return realise.cut_title(text, size)
        #: Only the first end is wanted, and only where the cut below can still see it: a line can be a whole pasted file.
        text = text[: size * 40]
        end = _FIRST_END.search(text)
        first = text[: end.start()] if end else text
        return realise.cut_title(first.rstrip(".") if len(first.split()) >= 3 else text, size)
    return ""


def _prose(para: str) -> str:
    """The prose lines of a paragraph, or "" when it is a list or a table."""
    #: A label line ("Schedule:") leads the lines under it and is no sentence: never joined into one (L-chat-685, 688).
    lines = [_FOOTNOTE.sub("", ln.strip()) for ln in para.splitlines()
             if ln.strip() and not _FOOTNOTE_LINE.match(ln) and not _MARKER_ONLY.match(ln) and not _LABEL_ONLY.match(clean(ln).strip(" -*+"))]
    if not lines or all(_BULLET.match(ln) or _CHECK.match(ln) or ln.startswith("|") for ln in lines):
        return ""
    return " ".join(ln for ln in lines if not (_BULLET.match(ln) or _CHECK.match(ln) or ln.startswith(("|", ">", "```"))))


def sentences(text: str) -> list[str]:
    """Sentences of the prose in `text`, markup kept (bold is a signal), list
    bullets and tables left out."""
    out: list[str] = []
    for para in re.split(r"\n\s*\n", text or ""):
        out += [s.strip() for s in _SENTENCE_END.split(" ".join(_prose(para).split())) if len(s.strip()) > 3]
    return out


def bullets(text: str) -> list[str]:
    return [clean(m.group(1)) for ln in (text or "").splitlines() if (m := _BULLET.match(ln))]


def open_tasks(content: str) -> list[str]:
    ticked = [clean(m.group(2)) for ln in (content or "").splitlines() if (m := _CHECK.match(ln)) and m.group(1) == " "]
    if ticked or not realise.todo_titled(title_of(content)):
        return ticked
    return bullets(content)


# --- cards ---------------------------------------------------------------------

@dataclass(frozen=True)
class Card:
    q: str
    a: str
    kind: str  # define | term | list | gap | about | pair
    where: str = ""
    items: tuple = ()


def card_key(card: Card) -> str:
    """A short stable name for a card's question, so a schedule can find its card again (L-chat-828)."""
    return hashlib.sha1(" ".join(card.q.lower().split()).encode()).hexdigest()[:16]


def _pick(seed: str, options: tuple) -> str:
    return options[int.from_bytes(hashlib.sha1(seed.encode()).digest()[:2], "big") % len(options)]


_DEFINE_Q = ("What is {t}?", "Define {t}.", "What does {t} mean?", "How would you explain {t}?")
_DEFINE_Q_PLURAL = ("What are {t}?", "Define {t}.", "What do we mean by {t}?")
_TERM_Q = ("Which term means: “{b}”?", "What is the word for: “{b}”?", "Name the term described as: “{b}”.")


def _trim_term(term: str) -> str:
    term = clean(term).strip(" ,;:")
    term = re.sub(r"^(?:the|a|an)\s+", "", term, flags=re.I)
    return term


def _term_ok(term: str) -> bool:
    words = term.split()
    if not words or len(words) > 5 or term.lower() in _NOT_TERMS or words[0].lower() in _PRONOUNS:
        return False
    if re.search(r"\b(?:that|which|because|when|while|if|then)\b", term, re.I):
        return False
    return not term[0].isdigit() or len(words) > 1


#: What a sentence says of a thing when it is not what the thing is: where,
#: when, how much, what state ("The exam is on 12 November", "The deadline is
#: 6 November", "Revision is going well"). Turned round, such a body is a
#: question with its subject cut off (audit 1028 E23).
_NOT_A_KIND = frozenset("""
on in at by for from to with about of until till since during after before around near under over between across within
without into onto through towards upon off up out per via next last this today tomorrow tonight yesterday now soon
due worth not very so quite still already also early late open closed done finished ready important essential useful
easy hard difficult good bad great likely possible necessary different similar available complete incomplete confirmed
cancelled canceled booked moved scheduled planned allowed permitted required forbidden banned optional mandatory
included excluded free
""".split())
#: A label that names a slot of a fact ("Lecturer: Dr Helen Marsh", "Room: B104"), never a term to define.
_FACT_LABELS = frozenset("""
lecturer tutor teacher professor instructor coordinator room venue location campus address phone email due date time
deadline price cost fee weighting weight grade mark format duration length day days
""".split())
_WHEN_WORDS = re.compile(
    r"^(?:\d|(?:mon|tues?|wed(?:nes)?|thu(?:rs?)?|fri|sat(?:ur)?|sun)(?:day)?s?\b|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\b)", re.I)


def _names_a_kind(body: str, verb: str = "is") -> bool:
    """Whether the words after "is" say what the thing is, a noun phrase
    ("the process by which ...", "a type of diffusion", "how plants ..."),
    rather than when, where, how much or in what state."""
    words = clean(body).split()
    if not words:
        return False
    first = words[0].lower().strip(",;:")
    if verb in ("is the", "is a", "is an", "is defined as", "is known as", "is called", "refers to", "means", "stands for", "is when"):
        return True
    if first in _NOT_A_KIND or _WHEN_WORDS.match(first):
        return False
    #: "going well", "running late": a gerund and almost nothing after it is a state.
    return not (first.endswith("ing") and len(first) > 4 and len(words) <= 3)


def _describes(term: str, body: str, words: int = 4) -> bool:
    """A card needs a term of one to four words and a description of `words` or more that does not contain the
    term; "Lecturer: Dr Helen Marsh" is a fact, not a definition (L-chat-950). The turned-round card (a
    description guessed back to its term) asks five: "a program in execution" defines, but is too short to guess."""
    said = clean(body).split()
    #: "the middle value" names a kind with its article, so three words describe; a bare "Dr Helen Marsh" does not.
    enough = len(said) >= words or (words == 4 and len(said) == 3 and said[0].lower() in ("the", "a", "an"))
    return term.lower() not in _FACT_LABELS and 1 <= len(term.split()) <= 4 and enough and term.lower() not in clean(body).lower()


def _answer_text(body: str) -> str:
    body = clean(body).strip(" ")
    return body[0].upper() + body[1:] if body else body


def _definition(sentence: str) -> tuple[str, str, str] | None:
    """(term, verb, body) when a sentence defines something; the term is the
    bold one if the sentence has one up front, else the words before the verb."""
    plain = clean(sentence).rstrip(".")
    found = _DEF.match(plain)
    if not found:
        return None
    term = _trim_term(found.group("term"))
    bold = [b[0] or b[1] for b in _BOLD.findall(sentence)]
    if bold and term.lower() != bold[0].lower() and bold[0].lower() in term.lower():
        term = bold[0]
    if not _term_ok(term):
        return None
    verb = found.group("verb")
    body = found.group("body")
    if not _names_a_kind(body, verb):
        return None
    if verb in ("is the", "is a", "is an"):
        body = verb.split(" ", 1)[1] + " " + body
    if not _describes(term, body):
        return None
    return term, ("are" if verb == "are" else "is"), body


def _define_cards(sentence: str, where: str) -> list[Card]:
    found = _definition(sentence)
    if not found:
        return []
    term, verb, body = found
    answer = _answer_text(body)
    frame = _define_frame(term, verb)
    cards = [Card(frame, answer, "define", where)]
    if len(content_stems(body)) >= 3 and len(body.split()) <= 24 and _describes(term, body, 5):
        cards.append(Card(_pick(term, _TERM_Q).format(b=body.rstrip(".")), term, "term", where))
    return cards


def _define_frame(term: str, verb: str) -> str:
    options = _DEFINE_Q_PLURAL if verb == "are" else _DEFINE_Q
    return _pick(term.lower(), options).format(t=term)


def _gap_card(sentence: str, where: str) -> Card | None:
    """A sentence with a bold term, the term blanked: "Round robin gives each
    process a fixed ____." The term, not a random word, is what the note stressed."""
    bold = _BOLD.search(sentence)
    if not bold:
        return None
    term = clean(bold.group(1) or bold.group(2))
    plain = clean(sentence)
    if len(plain.split()) < 6 or len(plain.split()) > 32 or not _term_ok(term):
        return None
    blanked = re.sub(re.escape(term), "____", plain, count=1, flags=re.I)
    return Card(f"Fill the gap: {blanked}", term, "gap", where)


def _list_card(heading: str, items: list[str], where: str) -> Card | None:
    items = [i for i in items if 2 <= len(i.split()) <= 20 or len(i) >= 3][:8]
    if len(items) < 2 or not heading:
        return None
    n = len(items)
    q = _pick(heading.lower(), (
        f"Name the {n} points your notes list under “{heading}”.",
        f"What are the {n} items under “{heading}”?",
        f"List the {n} things noted under “{heading}”.",
    ))
    return Card(q, "; ".join(items), "list", where, tuple(items))


def _colon_cards(sec: Section, where: str) -> list[Card]:
    out: list[Card] = []
    for line in sec.text.splitlines():
        colon = _COLON.match(line.strip())
        if not colon or _QA.match(line):
            continue
        term, body = _trim_term(colon.group("term")), colon.group("body")
        stressed = line.lstrip().startswith(("-", "*", "+")) or "**" in line
        if _term_ok(term) and (stressed or body[0].islower()) and not re.match(r"^\d", body) and _names_a_kind(body) and _describes(term, body):
            out.append(Card(_define_frame(term, "is"), _answer_text(body), "define", where))
    return out


def _section_cards(sec: Section, where: str) -> list[Card]:
    out = _colon_cards(sec, where)
    sents = sentences(sec.text)
    defined = 0
    for sentence in sents:
        made = _define_cards(sentence, where)
        out += made
        defined += bool(made)
        gap = None if made else _gap_card(sentence, where)
        out += [gap] if gap else []
    out += [c for c in [_list_card(sec.title, bullets(sec.text), where)] if c]
    if sec.level >= 2 and sents and not defined and len(clean(sents[0])) >= 24 and not generic_head(sec.title):
        out.append(Card(_pick(sec.title.lower(), (
            f"What do your notes say about {sec.title}?", f"Explain {sec.title} in your own words.",
        )), _answer_text(sents[0]), "about", where))
    return out


#: What a plain fact turns on: a date, a sum, a time, a count with its unit, in the order a sentence leans on them.
_FACT_VALUE = re.compile(
    rf"\b\d{{1,2}}\s+{MONTH_ANY}(?:\s+\d{{4}})?\b|\b{MONTH_ANY}\s+\d{{1,2}}(?:,?\s+\d{{4}})?\b|[$£€]\s?\d[\d,]*(?:\.\d+)?|\b\d{{1,2}}(?::\d\d)?\s?(?:am|pm)\b"
    r"|\b\d[\d,.]*(?:\s?[-–]\s?\d[\d,.]*)?\s?(?:km|kg|g|ml|l|minutes?|hours?|days?|weeks?|degrees|%|percent)\b|\b\d[\d,]*(?:\.\d+)?(?:\s?[-–]\s?\d[\d,]*(?:\.\d+)?)?\b", re.I)
_FACT_NAME = re.compile(r"(?<=\s)(?:[A-Z][a-z]+(?:\s[A-Z][a-z]+)*|(?<=and )[A-Z][A-Z0-9]{2,6}$)")
#: "Photosynthesis happens in the chloroplast": where, or by what, a named thing happens is what the sentence tells.
_FACT_PLACE = re.compile(r"^(?:The |An? )?[A-Z][\w-]{4,}(?: [a-z]+){0,3} (?:is|are|was|were|\w+s|\w+ed) (?:\w+ed )?(?:in|inside|by|from|into|through) (?:the |an? )(?P<what>[a-z][a-z-]{4,}(?: [a-z][a-z-]{4,})?)$")
#: Fewer real cards than this and a note (or a set of notes) is asked from its plain facts.
_FACT_BELOW = 2


def _fact_gap(sentence: str, where: str) -> Card | None:
    """A plain sentence ("Ship the Harbor app on 14 December.") with the fact it turns on blanked: its date or
    number, else a name inside it; a sentence with neither makes no card. The answer is that fact, graded like a gap card."""
    plain = clean(sentence).rstrip(".!")
    words = plain.split()
    if len(words) < 3 or len(words) > 24 or plain.endswith("?") or len(content_stems(plain)) < 2:
        return None
    found = _FACT_VALUE.search(plain)
    if found is None:
        #: A number, a date or a name, never a sentence's last word: "Felt good ____." asked nothing (L-chat-757).
        found = next(iter(reversed(list(_FACT_NAME.finditer(plain)))), None)
    start, end = found.span() if found else (told.span("what") if (told := _FACT_PLACE.match(plain)) else (0, len(plain)))
    if start == 0 and end == len(plain):
        return None
    return Card(f"Fill the gap: {plain[:start]}____{plain[end:]}.", plain[start:end].strip(" ,;:"), "gap", where)


def _fact_cards(content: str, title: str) -> list[Card]:
    out: list[Card] = []
    for sec in sections(content or ""):
        out += [c for sentence in sentences(sec.text) if (c := _fact_gap(sentence, sec.title or title))]
    return out[:6]


def cards(content: str, *, facts: bool = False) -> list[Card]:
    """Every question and answer the note holds, in the note's order. With `facts`, a note with fewer than
    two real cards is asked from its plain facts too (`_fact_cards`): a request for that note, or for notes
    that hold nothing else (`pool_needs_facts`), never padding a set that has real cards."""
    out: list[Card] = []
    seen: set[str] = set()
    found = [Card(clean(m.group("q").rstrip()), _answer_text(m.group("a").rstrip()), "pair") for m in _QA.finditer(content or "")]
    title = title_of(content)
    for sec in sections(content or ""):
        found += _section_cards(sec, sec.title or title)
    for card in found:
        if card.q not in seen and card.a.strip():
            seen.add(card.q)
            out.append(card)
    #: One fact is no quiz: a note needs two to be asked from.
    more = _fact_cards(content, title) if facts and len(out) < _FACT_BELOW else []
    return [c for c in (out + more if len(more) >= 2 else out) if answerable(c)]


def answerable(card: Card) -> bool:
    """A question a person can answer: it has an answer that is not a label, and a gap has exactly one blank in a
    sentence that is not itself a label (L-chat-693: three gaps blanked "Frequency:", each marked wrong, and a retry
    of them was offered). Authored Q and A pairs are the note's own words and stay."""
    if card.kind == "pair":
        return True
    answer = card.a.strip()
    if not answer or answer.endswith(":"):
        return False
    if card.kind == "gap":
        said = card.q.split(":", 1)[1] if card.q.startswith("Fill the gap:") else card.q
        return said.count("____") == 1 and len(said.replace("____", " ").split()) >= 3 and not said.rstrip().endswith(":")
    return True


def pool_needs_facts(contents: list[str]) -> bool:
    """Whether a set of notes holds too few real cards between them to ask from, so each is asked from its facts."""
    return sum(len(cards(c)) for c in contents) < _FACT_BELOW


def ordered(deck: list[Card], topic: str, limit: int = 8) -> list[Card]:
    """A stable shuffle, one per kind first, so a quiz is varied but the same
    deck in the same order on every turn."""
    ranked = sorted(deck, key=lambda c: hashlib.sha1(f"{topic.lower()}|{c.q}".encode()).hexdigest())
    first: list[Card] = []
    seen_kinds: set[str] = set()
    for c in ranked:
        if c.kind not in seen_kinds:
            seen_kinds.add(c.kind)
            first.append(c)
    rest = [c for c in ranked if c not in first]
    mixed = sorted(first + rest, key=lambda c: hashlib.sha1(f"{topic.lower()}#{c.q}".encode()).hexdigest())
    return mixed[:limit]


# --- terms and summaries ---------------------------------------------------------

_GENERIC_HEADS = frozenset({"summary", "notes", "overview", "introduction", "intro", "todo", "tasks", "agenda", "links", "references", "questions"})
_GENERIC_SQUASHED = _GENERIC_HEADS | {"thingstodo", "checklist", "readinglist", "homework", "deadlines", "reminders", "ideas", "misc", "other", "later", "done", "inprogress", "backlog", "nextsteps", "actionitems", "resources"}


def generic_head(title: str) -> bool:
    """A heading that names a kind of list ("To do", "Next steps"), not a topic:
    no "Explain To do in your own words" question is made from it."""
    return re.sub(r"[^a-z]", "", (title or "").lower()) in _GENERIC_SQUASHED





def _terms_of(sec: Section) -> list[tuple[str, str]]:
    """(term, gloss) for each definition and each stressed "Term: meaning" line of a section."""
    out: list[tuple[str, str]] = []
    for sentence in sentences(sec.text):
        found = _definition(sentence)
        if found:
            out.append((found[0], _answer_text(re.split(r"[;:]|, (?:and|but|which|where)\b", found[2])[0])[:140].rstrip(" ,.")))
    for line in sec.text.splitlines():
        colon = _COLON.match(line.strip())
        term = _trim_term(colon.group("term")) if colon else ""
        if colon and _term_ok(term) and (line.lstrip().startswith(("-", "*", "+")) or "**" in line):
            out.append((term, _answer_text(colon.group("body"))[:140].rstrip(" ,.")))
    return out


def key_terms(content: str, limit: int = 12) -> list[tuple[str, str]]:
    """(term, gloss) pairs: bold terms first (most repeated, then first seen),
    defined terms, then the headings. A gloss is the note's own definition,
    cut to a clause, or empty."""
    glosses: dict[str, str] = {}
    order: list[str] = []
    counts: dict[str, int] = {}

    def see(term: str, gloss: str = "") -> None:
        key = term.lower()
        if key not in glosses:
            order.append(term)
        glosses[key] = glosses.get(key) or gloss
        counts[key] = counts.get(key, 0) + 1

    for b in _BOLD.findall(content or ""):
        if _term_ok(clean(b[0] or b[1])):
            see(clean(b[0] or b[1]))
    secs = sections(content or "")
    for sec in secs:
        for term, gloss in _terms_of(sec):
            see(term, gloss)
    title = title_of(content).lower()
    for sec in secs:
        if sec.level >= 2 and sec.title and not generic_head(sec.title) and sec.title.lower() != title:
            see(sec.title)
    ranked = sorted(order, key=lambda t: (-min(counts[t.lower()], 3), order.index(t)))
    return [(t, glosses[t.lower()]) for t in ranked[:limit]]


#: A day, a month or a clock time: what a note is usually kept for, so it outranks a bare number.
_MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec"
_WHEN = re.compile(rf"\b(?:january|february|march|april|june|july|august|september|october|november|december)\b|"
                   rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{_MONTHS})\b|\b(?:{_MONTHS})\.?\s+\d{{1,2}}\b|"
                   r"\b(?:mon|tues|wednes|thurs|fri|satur|sun)day\b|\b(?:today|tomorrow)\b|\b\d{1,2}(?::\d\d)?\s?(?:am|pm)\b", re.I)
#: A telephone number is digits that say nothing about the note's point.
_PHONE = re.compile(r"\+\d[\d ]{7,}|\b0\d{3,4}[ ]?\d{3}[ ]?\d{3,4}\b")


def _worth(rest: list[str], count: int, *, any_rest: bool = False) -> list[str]:
    """The sentences after the lead worth keeping, best first (a date or a
    time, bold, a figure, a definition, a phone number last), in the note's
    own order: "Work starts 16 November" outranks "phone 07700 900456"
    (W10 B30). `any_rest`: a short section gives its next sentence even
    when none of these marks it."""
    def rank(x: str) -> int | None:
        if _WHEN.search(x):
            return 0
        if _BOLD.search(x):
            return 1
        if re.search(r"\d", _PHONE.sub("", x)):
            return 2
        if _definition(x):
            return 3
        return 4 if _PHONE.search(x) else 5 if any_rest else None

    ranked = sorted((r, i) for i, x in enumerate(rest) if (r := rank(x)) is not None)
    return [rest[i] for i in sorted(i for _r, i in ranked[:count])]


def _ticks_said(text: str) -> list[str]:
    """A checklist as what is still open and what is done, never as points ("Points: Beta sign-off; Store listing; and
    2 more" left out the two that were open, audit b1 2026-12-22)."""
    found = [m for m in map(_CHECK.match, text.splitlines()) if m]
    left = [clean(m.group(2)) for m in found if m.group(1) == " "]
    done = [clean(m.group(2)) for m in found if m.group(1) != " "]
    return [f"{name}: {realise.join_items(items)}." for name, items in (("Still open", left), ("Done", done)) if items]


def _picks(sec: Section, level: int, said: set[str]) -> list[str]:
    sents = sentences(sec.text)
    #: The lead is the first sentence that says something: a note's name
    #: said again ("Recipe: lemon risotto.") leads nothing (W10 B30).
    #: A bare list note ("Reading list" over its items) keeps its title as the lead, which says nothing, so
    #: the list reader summarises it by its items (`composer_study._list_said`).
    listed = list_gist(sec.text) is not None
    lead = 0 if listed else next((i for i, x in enumerate(sents) if _says_something(x, said)), 0)
    picks = sents[lead : lead + 1]
    sents = sents[lead:]
    if level >= 0:
        picks += _worth(sents[1:], 1 if level == 0 else 4, any_rest=level == 0 and len(sents) <= 4 and not listed)
    if level >= 1:
        picks = list(dict.fromkeys(picks + sents[1:5]))
    #: A note that is only a checklist has no sentence to stand before its state: its points are the summary.
    return picks + _items_said(sec.text, level, bool(picks)) if level >= 0 else picks


def _items_said(text: str, level: int, led: bool) -> list[str]:
    """A section's list after its sentences: what is open and done where it is ticked, else its first points."""
    if led and (state := _ticks_said(text)):
        return state
    shown = 3 if level == 0 else 8
    items = bullets(text)
    if not items:
        return []
    return ["Points: " + "; ".join(i.rstrip(".;,") for i in items[:shown]) + ("" if len(items) <= shown else f"; and {len(items) - shown} more")]


_LABEL_ONLY = re.compile(r"^\W*[\w' -]{1,30}:\W*$")


def _says_something(pick: str, titles: set[str]) -> bool:
    """Not the note's own name said again, and not a bare label ("Actions:")
    left standing where its text was cut (audit 1029 C35)."""
    words = clean(pick).strip(" -*+")
    #: "Recipe: lemon risotto." under the note "Lemon risotto" is the name said again with a label (W10 B30).
    named = words.partition(":")[2].strip(" .").lower() if _LABEL_ONLY.match(words.partition(":")[0] + ":") else ""
    return bool(words) and words.rstrip(":. ").lower() not in titles and not (named and named in titles) and not _LABEL_ONLY.match(words)


def summary(content: str, level: int = 0) -> list[tuple[str, list[str]]]:
    """(heading, sentences) per section. level -1 is one sentence a section
    and at most four sections, 0 the lead and the best second, 1 everything
    worth saying. Sentences are the note's own, with the markup kept; a title
    is never the summary."""
    titles = {title_of(content or "").lower().rstrip("…")}
    out = []
    for sec in sections(content or ""):
        said = titles | {sec.title.lower()}
        if picks := [p for p in _picks(sec, level, said) if _says_something(p, said)]:
            out.append((sec.title, picks))
    return out[: 4 if level < 0 else 8 if level == 0 else 20]


def _plain_lines(text: str, lines: list[str]) -> list[str]:
    """The lines of a note that is nothing but short lines, the title line
    aside, or []: a single sentence among them makes it prose."""
    first = (text.lstrip().splitlines() or [""])[0]
    body = lines if _HEADING.match(first) else lines[1:]
    plain = [clean(ln) for ln in body if len(ln.split()) <= 8 and not re.search(r"[.!?:]\s*$", ln)]
    return plain if len(plain) >= 2 and len(plain) == len(body) else []


def _marked_items(lines: list[str]) -> tuple[str, list[str], int] | None:
    """A checklist or a bullet list among the lines: (kind, items, ticked)."""
    checks = [m for m in map(_CHECK.match, lines) if m]
    if checks:
        return "checklist", [clean(m.group(2)) for m in checks], sum(1 for m in checks if m.group(1) in "xX")
    bullets = [m.group(1) for m in map(_BULLET.match, lines) if m]
    return ("list", [clean(b) for b in bullets], 0) if len(bullets) >= 2 else None


def list_gist(content: str) -> tuple[str, list[str], int] | None:
    """What a note that is only a list holds, for a summary that has no
    sentence to give: ("checklist" or "list", its items, how many are ticked),
    or None. A bare line list counts when it has two or more short lines
    that are not sentences ("Reading list" over two titles)."""
    text = properties.strip(content or "")
    lines = [ln for ln in text.splitlines() if ln.strip() and not _HEADING.match(ln)]
    marked = _marked_items(lines)
    if marked:
        return marked
    plain = _plain_lines(text, lines)
    return ("list", plain, 0) if plain else None


# --- grading ---------------------------------------------------------------------

def _word_forms(text: str) -> set[str]:
    return {stem(w) for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9'’-]*", clean(text)) if w.lower() not in STOP}


def _grade_list(said: set[str], card: Card) -> str:
    hit = sum(1 for item in card.items if _share(item, said) >= 0.5)
    return "right" if hit >= max(1, round(len(card.items) * 0.6)) else "close" if hit else "wrong"


def _names_subject(card: Card, said: set[str]) -> bool:
    """A gap answer that names the sentence's subject ("gym" for "Go to the gym ____ a week") is a near miss (L-chat-689)."""
    return card.kind == "gap" and bool(set(content_stems(card.q.split(":", 1)[-1])) & said)


def grade(reply: str, card: Card) -> str:
    """"right", "close" or "wrong": how many of the answer's own content words
    (less the question's) the reply uses. Loose on purpose: a student's own
    phrasing, a plural, a missing article, still counts."""
    said = _word_forms(reply)
    if not said:
        return "wrong"
    if card.kind == "list":
        return _grade_list(said, card)
    asked = _word_forms(card.q)
    want = [s for s in content_stems(card.a) if s not in asked] or content_stems(card.a)
    if not want:
        return "right" if clean(reply).lower() == card.a.lower() else "wrong"
    if card.kind in ("term", "gap") or len(want) <= 2:
        share = len(set(want) & said) / len(want)
        return "right" if share >= 1 else "close" if share >= 0.5 or _names_subject(card, said) else "wrong"
    return _grade_long(want, asked, said, card)


def _grade_long(want: list[str], asked: set[str], said: set[str], card: Card) -> str:
    """A long answer is marked on its key terms, or on any one clause the reply covers (L-chat-757)."""
    key = sorted(want, key=lambda s: -len(s))[:6]
    share = max([len(set(key) & said) / len(key), *(_clause_share(part, asked, said) for part in _CLAUSE.split(card.a))])
    return "right" if share >= 0.6 else "close" if share >= 0.3 else "wrong"


#: An answer's clauses: "The process of organising tables: First, second and third normal form. A table is in 3NF ..."
_CLAUSE = re.compile(r"(?<=[.;:])\s+")


def _clause_share(part: str, asked: set[str], said: set[str]) -> float:
    """How much of one clause of the answer the reply names: "third normal form" names the clause that lists
    the normal forms, though not the sentence after it (L-chat-757: marked on its key terms, not every word)."""
    want = [s for s in content_stems(part) if s not in asked]
    return len(set(want) & said) / len(want) if len(want) >= 2 else 0.0


def _share(item: str, said: set[str]) -> float:
    want = content_stems(item)
    return len(set(want) & said) / len(want) if want else 0.0


def hint(card: Card) -> str:
    """A nudge that gives away the start, not the answer."""
    words = card.a.split()
    if card.kind == "list":
        return f"it starts with “{card.items[0].split()[0]}”."
    if len(words) <= 3:
        return f"it starts with “{card.a[0]}” and is {len(words)} word{'s' if len(words) != 1 else ''} long."
    return "it begins “" + " ".join(words[:3]) + " ...”."


def whole(card: Card) -> str:
    """A gap card's sentence with its answer put back ("Go to the gym 4-5 days a week."), "" for any other card."""
    if card.kind != "gap" or "____" not in card.q:
        return ""
    return card.q.split(":", 1)[-1].strip().replace("____", card.a, 1)
