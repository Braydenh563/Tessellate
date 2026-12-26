"""Numbers you keep: a number a person writes down again and again ("Dad BP 142/88", "Ran 5k 31:55", "Boiler pressure
0.9 again"), read out of ordinary notes as one series. No model, and nothing to set up: three notes on two days with
the same few words before a number are a series.

Precision before reach. A clause is a reading only when it *opens* with its name (at most `LABEL_WORDS` words that mean
something) and the number comes straight after; advice ("should sit at 1.2"), questions, clocks, dates, phone numbers and
counters ("Year 4", "Room 12") are not readings. A number a rule cannot place is left alone.

Times are read by `recognise_units.stopwatch_times`, amounts with a unit by `recognise.measures` and date phrases by
`recognise_windows.find` (`tests/test_one_reader.py`): this module reads names and joins readings, never a date or unit.

What is said about a series is arithmetic on what was written (count, first, latest, lowest, highest) and never a
judgement: no reading is called good, bad, normal or high.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from statistics import median

from tessellate.ai import kept_numbers_words, realise, recognise, recognise_figure_days, recognise_units, recognise_windows
from tessellate.core import task_line
from tessellate.core import text_memo
from tessellate.core.lazyre import lazy_compile
from tessellate.core.sentence_end import SENTENCE_END

#: A series needs this many notes, on at least two days, with at least two values.
MIN_NOTES = 3
#: The words before the number that carry meaning; more is a sentence, not a name.
LABEL_WORDS = 4
#: The start of a note that is read: a longer note is a document, and its readings are its own table's.
SCAN_CHARS = 8_000
#: A latest reading is called a record only among this many.
RECORD_OF = 4

_FILLER = frozenset(
    "s a an the my our his her their your is was are were be been am i we he she it its now again today tonight this that morning evening "
    "afternoon night yesterday back to at of in on by up down only just about around roughly approx approximately circa nearly almost currently still reading readings "
    "me for from and so also well badly terribly poorly ok okay great got had have has did done do came come took take hit reached new latest "
    "measured recorded checked check all day after before not went".split()
)
#: Alone before an amount, these say money moved, not whose number it is ("Paid £90").
_SPENT = frozenset("paid pay spent spend spending cost costs worth bought bill price total owe owes owed lent sold tip fee deposit".split())
#: What can be under nought: anything else with a minus before it is a change.
_HOLDS = frozenset("balance account bank overdraft overdrawn profit loss net worth position total".split())
_MEASURED_COLD = frozenset("temperature freezer".split())
#: A bare number after one of these is a name for a thing ("Year 4", "Room 12", "Order 42151").
_COUNTER = frozenset(
    "year years week weeks day days month months chapter chapters page pages room number no version size sizes plot grade class unit lesson step part "
    "level episode series season route bus train platform gate flat house floor table question exercise section appendix item act scene "
    "track figure term phase stage sprint ticket issue pr order ref invoice pin code password phone tel call ring rang text bin door seat row set round game match woke "
    "born since age aged key verse book volume edition model meeting address line lane street road highway motorway junction option point rule psalm "
    "decision lecture ledger audit note port review brief slide draft worker build run revision sweep module topic problem job task test "
    "group team dentist doctor clinic appointment party people".split()
)
_SYNONYM = {"bp": "blood pressure", "slept": "sleep", "sleeping": "sleep", "weigh": "weight", "weighed": "weight", "weighs": "weight", "ran": "run",
            "running": "run", "walk": "walked", "hr": "heart rate", "temp": "temperature"}
_NAMED = {("sleep",): "Sleep", ("weight",): "Weight"}
RUN_WORDS = frozenset(("run", "runs"))
#: Every way a kilometre is written; a distance is named by the first ("5 km" is 5k).
KILOMETRES = ("k", "km", "kms", "kilometre", "kilometer", "kilometres", "kilometers")
_ACTIVITY = frozenset("swim swam row rowed cycle cycled ride rode bike biked walk walked hike hiked ski skied".split())
#: What besides a distance makes "1:45" a stopwatch time and not a clock.
_TIMED = frozenset("plank parkrun lap laps marathon mile hold sit crossword sprint erg sudoku cube hang wordle".split())
_FASTER = frozenset("parkrun lap laps marathon mile sprint erg crossword sudoku cube".split())
_SCORED = frozenset("pain mood energy score test quiz mark marks spelling spellings rating rated stress anxiety itch headache nausea fatigue tiredness".split())
_OUT_OF = frozenset((5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100))
#: Words that may follow a bare number and leave it a reading; any other word makes the number that word's.
_AFTER = frozenset("again today now this after before with and but then when since tonight yesterday so because as while at on first fasting up down needs need is was".split())
#: Dropped from the name of a stopwatch time: "5k time 31:20", "parkrun PB 27:02" are the 5k's and the parkrun's.
_CLOCKED = frozenset(("time", "times", "pb"))
_UPS = frozenset("press push pull sit chin step".split())
#: Counted things that are a number kept with no name before them ("8,412 steps"); "3 things to do" is not.
_ALONE = frozenset(("steps", "reps", "press ups", "push ups", "pull ups", "sit ups", "chin ups", "step ups", "lengths", "laps", "pages", "words", "eggs", "glasses",
                    "units", "calories", "cigarettes", "coffees", "drinks", "feeds"))
_EXACT = frozenset("to at by until till from before after of number no".split())

_WORD = lazy_compile(r"(?<![^\W_])[^\W\d_]\w*(?:['’][^\W\d_]+)?")
POSSESSIVE = lazy_compile(r"['’]s?$")
_SENTENCES = lazy_compile(SENTENCE_END + r"\s+")
_PARTS = lazy_compile(r",(?!\d{3}\b)\s*|;\s*|\s+[-–]\s+|\s*\(")
_BULLET = lazy_compile(r"^\s*(?:#{1,6}\s+|[-*+•]\s+(?!\[)|[-*+]\s+\[[xX]\]\s+|\d{1,3}[.)]\s+)")
_SKIPPED = lazy_compile(rf"^[ \t]*{task_line.BULLET}[ \t]+\[ \]|^\s*[|>]")
_PAIR = lazy_compile(r"(?<![\d/.])(\d{1,3})\s?(?:/|\bover\b)\s?(\d{1,3})(?![\d/]|\.\d)")
_BARE = lazy_compile(r"(?<![\w.,:/£$€#])(?<![^\s(:][+-])(\d{1,3}(?:,\d{3})+|\d{1,7})(\.\d+)?(\s?(?:°\s?[CF]\b|mmol/[lL]\b)|(?<=\d)[CF]\b)?(?![\w:/%+]|-\d|[.,]\d)")
_FIGURES = lazy_compile(r"\d+(?:[.,]\d+)*")
_SPACED = lazy_compile(r"\d\s+[^\W\d_]")
_TYPED = lazy_compile(r"-?[£$€]?\d[\d.,:/ ]*\s?[^\W\d_]{0,8}(?:\s?\d{1,2}\s?[^\W\d_]{0,8})?%?")
#: A bare number after a stone or a foot is the rest of it: "12 stone 4", "5ft 11".
_REST = lazy_compile(r"\s?(\d{1,2})(?![\w.,:/])")
_SMALLER = {"stone": ("lb", 14), "feet": ("in", 12)}
#: After a bare number, what says nothing of it: a tag, a word in quotes.
_ASIDE = lazy_compile(r"#\w[\w-]*|[\"“][^\"”]*[\"”]")


@dataclass(frozen=True)
class Reading:
    note_id: int
    at: datetime
    #: In the dimension's base unit (seconds, kilograms, metres); two for a blood pressure.
    values: tuple[float, ...]
    #: The number and its unit, exactly as written.
    said: str
    #: The clause it was read from, as written.
    words: str = ""


@dataclass(frozen=True)
class _Found:
    """One reading before it is joined to a series."""

    tokens: tuple[str, ...]
    dimension: str
    surface: str
    values: tuple[float, ...]
    unit: str
    said: str
    words: str
    #: Days before the note was written that the clause puts it: "yesterday" is 1.
    back: int = 0


@dataclass
class Series:
    key: str
    label: str
    #: "pair", "time", "number", "score/10", "count:pages", "money", or a unit table's dimension.
    dimension: str
    unit: str
    #: How the person last opened such a line ("Ran 5k"): what a new reading is written with.
    write_as: str
    readings: list[Reading] = field(default_factory=list)
    joiner: str = ""

    @property
    def ordinary(self) -> tuple[str, ...]:
        return tuple(self.key.split("|", 1)[0].split())

    def size(self) -> float:
        """One display unit in the base unit."""
        return recognise_units.UNITS[self.unit][1] if self.unit in recognise_units.UNITS else 1.0

    def clocked(self) -> bool:
        return self.dimension == "time" and self.unit == ":"

    def of(self, readings: list[Reading]) -> Series:
        """This series over some of its readings (a month's)."""
        return replace(self, readings=readings)

    def shown(self, reading: Reading) -> str:
        """A reading as it was written, its unit added when the person left it out ("81.2" is 81.2kg)."""
        whole = self.unit in ("", ":") or self.dimension in ("pair", "money") or any(not (c.isdigit() or c in " .,") for c in reading.said)
        return reading.said if whole else self.say(reading.values)

    def say(self, values: tuple[float, ...]) -> str:
        """A value as this person writes it: "130/80", "33:10", "82.4kg"."""
        if self.dimension == "pair":
            return "/".join(str(round(v)) for v in values)
        if self.clocked():
            return clock(values[0])
        if parts := self._in_parts(values[0]):
            return parts
        figure = plain(values[0] / self.size())
        if self.dimension == "money":
            size = abs(values[0])
            return ("-" if values[0] < 0 else "") + self.unit + (f"{size:,.2f}" if size % 1 else f"{size:,.0f}")
        if self.dimension.startswith("score/"):
            return f"{figure}/{self.dimension[6:]}"
        return f"{figure}{self.joiner}{self.unit}"

    def _in_parts(self, value: float) -> str:
        """"12st 4lb" for a person who writes a weight in two parts, else ""."""
        small, per = _smaller(self.unit)
        if not small or not any(len(_FIGURES.findall(r.said)) > 1 for r in self.readings):
            return ""
        whole, left = divmod(round(value / recognise_units.UNITS[small][1]), per)
        return f"{whole}{self.joiner}{self.unit} {left}{small}"


def plain(value: float) -> str:
    """At most two decimals, no trailing zeros, thousands marked."""
    text = f"{round(value, 2):,.2f}".rstrip("0").rstrip(".")
    return text or "0"


def clock(seconds: float) -> str:
    whole = round(seconds)
    hours, minutes, left = whole // 3600, whole % 3600 // 60, whole % 60
    return f"{hours}:{minutes:02d}:{left:02d}" if hours else f"{minutes}:{left:02d}"


# --- one note ---------------------------------------------------------------------------


def _lines(content: str) -> Iterable[str | None]:
    """Each line with words in it, without its list mark; None where a fence, a task, a table or a quote breaks in."""
    fenced = False
    lines = content[:SCAN_CHARS].splitlines()
    if lines and lines[0].strip() == "---":
        end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() in ("---", "...")), 0)
        lines = lines[end + 1:] if end else lines
    for line in lines:
        fence = line.lstrip().startswith(("```", "~~~"))
        fenced ^= fence
        if fence or fenced or _SKIPPED.match(line):
            yield None
        elif line.strip():
            yield _BULLET.sub("", line)


def _heading(line: str) -> str:
    """The name a line gives the dated figures under it ("## Weight:"), or "": a few words, no figure but a distance."""
    name = line.strip().rstrip(":").strip()
    if not name or name[-1] in ".?!" or len(name.split()) > LABEL_WORDS + 1:
        return ""
    spans = _spans(name)
    if any(s.dimension != "length" for s in spans) or _days(name, None):
        return ""
    return name if spans or _is_name(_tokens(name)[0], "") else ""


def _under(name: str, line: str, on: date | None) -> str:
    """`line` with the name above it, when the line is a day and a figure and nothing else ("Tue - 82.1kg"), or ""."""
    if not name or not any(c.isdigit() for c in line):
        return ""
    text = kept_numbers_words.figures_only(line)
    phrases = _days(text, on)
    blanked = _blank(text, phrases)
    spans = _spans(blanked)
    if not phrases or len(spans) != 1 or (blanked[:spans[0].start] + blanked[spans[0].end:]).strip(" :,.()-–\t"):
        return ""
    at = spans[0].start
    return f"{name} {line[:at].rstrip(' :,-–')} {line[at:]}"


def _opens(part: str) -> bool:
    """Whether a figure stands near enough the part's start to have a name before it (a cheap look ahead of the date reader)."""
    at = next((i for i, c in enumerate(part) if c.isdigit()), -1)
    return at >= 0 and part.count(" ", 0, at) <= LABEL_WORDS * 2 + 2


def _blank(text: str, phrases: list[tuple[int, int, str]]) -> str:
    """`text` with each date phrase blanked at its own length, so an offset still points at the words as written."""
    for start, end, _phrase in phrases:
        text = text[:start] + " " * (end - start) + text[end:]
    return text


def _tokens(text: str) -> tuple[list[str], str]:
    """The words that mean something, one spelling each, and the name as written, from the first of them to the last."""
    meaning: list[str] = []
    start = end = 0
    for match in _WORD.finditer(text):
        low = POSSESSIVE.sub("", match.group(0)).lower()
        if not low or low in _FILLER:
            continue
        start, end = (match.start() if not meaning else start), match.end()
        meaning += _SYNONYM.get(low, low).split()
    return meaning, " ".join(POSSESSIVE.sub("", text[start:end]).replace(":", " ").split())


def names(text: str, words: Iterable[str]) -> bool:
    """Whether a note could hold a reading named by all of `words`, by their letters alone: no reading is missed,
    and a note of prose costs a search and not a parse."""
    low = text.lower()
    return all(any(said in low for said in (w[:-1] if len(w) > 3 and w.endswith("s") else w, *_written(w))) for w in words)


def _written(word: str) -> tuple[str, ...] | list[str]:
    """How else a word of a name stands in a note: "5k" as "5 km" too."""
    return (f"{word[:-1]} k",) if word[:1].isdigit() and word.endswith("k") else _WRITTEN.get(word, ())


#: How else each word of a name is written: "blood" as "bp", "sleep" as "slept".
_WRITTEN: dict[str, list[str]] = {}
for _short, _full in _SYNONYM.items():
    for _word in _full.split():
        _WRITTEN.setdefault(_word, []).append(_short)


def name_words(text: str) -> list[str]:
    """The words of a name in one spelling, a distance kept whole: "Ran 5k" is run and 5k, "BP" blood and pressure."""
    out: list[str] = []
    for word in text.split():
        out += [_in_k(word.lower())] if word[:1].isdigit() else _tokens(word)[0]
    return out


def _in_k(word: str) -> str:
    """ "5km" and "5kms" as "5k"; any other figure as it is."""
    figure = word.rstrip("abcdefghijklmnopqrstuvwxyz")
    return f"{figure}k" if word[len(figure):] in KILOMETRES else word


@dataclass
class _Span:
    start: int
    end: int
    dimension: str
    values: tuple[float, ...]
    unit: str


def _spans(part: str) -> list[_Span]:
    """Every figure in a part, left to right, the most said about it first ("7h 30m" is one)."""
    out = [_Span(m.start(), m.end(), "pair", (float(m.group(1)), float(m.group(2))), "") for m in _PAIR.finditer(part)]
    out += [_Span(start, end, "time", (float(seconds),), ":") for seconds, start, end in recognise_units.stopwatch_times(part)]
    out = _with_measures(out, part)
    taken = [(s.start, s.end) for s in out]
    for m in _BARE.finditer(part):
        if not any(m.start() < end and start < m.end() for start, end in taken):
            out.append(_Span(m.start(), m.end(), "number", (float((m.group(1) + (m.group(2) or "")).replace(",", "")),), _degrees(m.group(3) or "")))
    return [_signed(s, part) for s in sorted(out, key=lambda s: s.start)]


def _degrees(unit: str) -> str:
    """One spelling for "18C", "18 °C" and "18° C"."""
    return f"°{unit[-1]}" if unit[-1:] in ("C", "F") else unit.strip()


def _signed(span: _Span, part: str) -> _Span:
    """A figure with a sign written against it: a temperature or a balance below nought, and of anything else how far it
    moved ("Weight -0.4kg"), which `_placed` keeps for nobody. "Weight-82kg" and "Weight - 82kg" are no signs."""
    sign = part[span.start - 1:span.start]
    if not sign or sign not in "-+" or part[span.start - 2:span.start - 1].strip(" (:"):
        return span
    below = sign == "-" and span.dimension in ("number", "money")
    return replace(span, start=span.start - 1, values=tuple(-v for v in span.values) if below else span.values, dimension=span.dimension if below else "moved")


def _with_measures(out: list[_Span], part: str) -> list[_Span]:
    for measure in recognise.measures(part):
        dimension, value, unit, at = measure
        before = out[-1] if out else None
        beside = before is not None and before.unit in recognise_units.UNITS and at >= before.end and part[before.end:at].strip() in ("", "and")
        if beside and (more := _rest_of(before, dimension, value, unit)) is not None:
            before.end, before.values = measure.end, (before.values[0] + more,)
        else:
            out.append(_Span(at, measure.end, dimension, (value,), unit))
    for span in out:
        small, _ = _smaller(span.unit)
        if small and (rest := _REST.match(part, span.end)):
            span.end, span.values = rest.end(), (span.values[0] + int(rest.group(1)) * recognise_units.UNITS[small][1],)
    return out


def _rest_of(before: _Span, dimension: str, value: float, unit: str) -> float | None:
    """What a figure adds to the one it follows when the two are one value: "7h 30m", "12st 4lb", "5ft 11in"."""
    if before.dimension == "time" and (dimension == "time" or unit == "m"):
        return value if dimension == "time" else value * 60  # the m after an hour is minutes
    if before.dimension == dimension and recognise_units.UNITS[unit][1] < recognise_units.UNITS[before.unit][1]:
        return value
    return None


def _smaller(unit: str) -> tuple[str, int]:
    """The unit a bare number after this one is in, and how many make one: ("lb", 14) after a stone."""
    return _SMALLER.get(recognise_units.UNITS[unit][2], ("", 0)) if unit in recognise_units.UNITS else ("", 0)


def _distance(span: _Span) -> str:
    """The distance as a name: "5k", "3 miles"."""
    if span.unit in KILOMETRES:
        return f"{plain(span.values[0] / 1000)}k"
    name = recognise_units.UNITS[span.unit][2]
    return f"{plain(span.values[0] / recognise_units.UNITS[span.unit][1])}{'m' if name == 'metres' else ' ' + name}"


def _names_something(raw: str, value: float, before: list[str]) -> bool:
    """A whole number that is a code, a year, an hour or a place in a list: "007", "2024", "at 5", "moved to 3"."""
    if raw.startswith("0") and len(raw) > 1 or 1900 <= value <= 2100:
        return True
    return bool(before) and before[-1] in _EXACT and before[-2:-1] not in (["back"], ["down"], ["up"])


def _bare_ok(part: str, span: _Span, meaning: list[str]) -> str | None:
    """The noun a bare number counts ("steps"), "" when it is the name's own value, None when it is neither."""
    before = [w.lower() for w in _WORD.findall(part[:span.start])]
    if _COUNTER.intersection((*meaning, *before[-1:])) or "." not in part[span.start:span.end] and _names_something(part[span.start:span.end], span.values[0], before):
        return None
    if part[span.end:span.end + 1] in ('"', "'", "”", "′"):
        return None  # 6" is a length
    rest = _ASIDE.sub(" ", part[span.end:]).strip()
    while rest and not rest[0].isalnum():
        rest = rest[1:].lstrip()  # an emoji, a mark
    return _counted(rest, bool(span.unit), before) if rest else ""


def _counted(rest: str, has_unit: bool, before: list[str]) -> str | None:
    """The noun right after a bare number, "" for a word that only follows it ("48 today")."""
    words = [w.lower() for w in _WORD.findall(rest[:40])] if rest[:1].isalpha() else [""]
    word = words[0]
    if word in _AFTER or has_unit:
        return ""
    if word in _UPS and words[1:2] == ["ups"]:
        return f"{word} ups"
    if word and recognise_units.counted_noun(word) and not (before and before[-1] in ("the", "these", "those", "other")):
        return word
    return None


def _placed_pair(first: float, second: float, meaning: list[str]) -> str | None:
    """ "118/76" beside blood pressure, "7/10" beside a thing people score."""
    if "pressure" in meaning and "blood" in meaning:
        return "pair" if 60 <= first <= 270 and 30 <= second <= 160 and first > second else None
    return f"score/{int(second)}" if second in _OUT_OF and first <= second and _SCORED.intersection(meaning) else None


def _is_a_value(span: _Span, meaning: list[str]) -> bool:
    """Whether a figure is a state of this name: not how far it moved, what was spent, or the days until something."""
    if span.dimension == "moved" or span.values[0] < 0 and not _goes_below(span, meaning):
        return False
    if span.dimension in ("number", "money"):
        return not (meaning and _SPENT.issuperset(meaning))
    #: "Dentist in 23 days" counts down, it is not kept.
    return not (span.dimension == "time" and span.unit in recognise_units.UNITS and recognise_units.UNITS[span.unit][1] >= 86_400)


def _goes_below(span: _Span, meaning: list[str]) -> bool:
    """Whether a minus is part of this number's value: degrees, or what an account holds."""
    if span.dimension == "money":
        return bool(_HOLDS.intersection(meaning))
    return span.unit.startswith("°") or bool(_MEASURED_COLD.intersection(meaning))


def _placed(span: _Span, meaning: list[str], distance: str, noun: str) -> str | None:
    """The dimension a figure has beside this name, or None when the two do not go together."""
    if span.dimension == "pair":
        return _placed_pair(*span.values, meaning)
    if not _is_a_value(span, meaning):
        return None
    if span.unit == ":":
        return "time" if distance or _TIMED.intersection(meaning) else None
    if span.dimension == "number" and noun:
        return f"count:{noun}"
    if span.dimension in ("number", "money"):
        return f"{span.dimension}:{span.unit}" if span.unit else span.dimension
    return span.dimension


def _reading(part: str, shown: str, carried: str) -> tuple[_Found | None, str, tuple[int, int]]:
    """One part of a sentence read: the reading, and the name a next part may still belong to ("Ran 5k at Roundhay, 33:10")."""
    spans = _spans(part)
    if not spans:
        return None, part if not carried else "", (0, 0)
    follow = part if spans[0].dimension == "length" else ""
    named = _named(part, spans, carried)
    if named is None:
        return None, "", (0, 0)
    span, before, distance = named
    if span is not spans[0]:
        follow = ""
    meaning, written = _tokens(before)
    noun = _noun(part, span, before, meaning)
    if noun is None:
        return None, "", (0, 0)
    alone = bool(noun) and not meaning
    unit = noun or span.unit
    if alone:
        meaning, written, noun = noun.split(), "", ""  # "8,412 steps": the noun is the name
    dimension = _placed(span, meaning, distance, noun) if _is_name(meaning, distance) else None
    if dimension is None:
        return None, follow, (0, 0)
    #: "~steps" is written after its number: "8,412 steps".
    surface = f"{written} {distance}".strip() or f"~{unit}"
    return _Found(_key(meaning, distance, span.unit == ":"), dimension, surface, span.values, unit, shown[span.start:_said_end(part, span, noun)].strip(), shown.strip()), follow, (span.start, span.end)


def _is_name(meaning: list[str], distance: str) -> bool:
    return bool(meaning or distance) and len(meaning) <= LABEL_WORDS + (2 if "blood" in meaning else 0)


def _key(meaning: list[str], distance: str, clocked: bool) -> tuple[str, ...]:
    """What a reading is of, whatever the order: "Ran 5k" and "5k time" are both the 5k."""
    dropped = (RUN_WORDS if distance else frozenset()) | (_CLOCKED if clocked else frozenset())
    return tuple(sorted(t for t in (*meaning, distance) if t and t not in dropped))


def _said_end(part: str, span: _Span, noun: str) -> int:
    return part.index(noun, span.end) + len(noun) if noun and part[span.end:].lstrip().startswith(noun) else span.end


def _noun(part: str, span: _Span, before: str, meaning: list[str]) -> str | None:
    """The noun a figure counts, or "", or None for one kept by nobody: "3 things to do"; "Long day at work, 5 calls"."""
    noun = _bare_ok(part, span, meaning) if span.dimension == "number" else ""
    if noun and (not meaning and noun not in _ALONE or part[:span.start].strip() != before.strip()):
        return None
    return noun


def _named(part: str, spans: list[_Span], carried: str) -> tuple[_Span, str, str] | None:
    """The figure a part is about, the words before it that name it, and its distance ("Ran 5k in 33:10"). None when
    the words round it are a wish, a change or a denial, or the name carried from the last part is another number's."""
    span, before, distance = spans[0], part[:spans[0].start], ""
    said = before
    timed = next((s for s in spans[1:2] if s.dimension == "time"), None)
    if span.dimension == "length" and timed is not None:
        distance, span, said = _distance(span), timed, part[:timed.start]
        between = " ".join(w for w in _WORD.findall(part[spans[0].end:timed.start]) if w.lower() in _ACTIVITY)
        before = f"{before} {between}"
    elif carried and not _tokens(before)[0]:
        said = f"{carried} {before}"
        if (held := _held(carried, span)) is None:
            return None
        before, distance = held
    settled = span.dimension == "pair" or span.unit == ":"
    if kept_numbers_words.no_name(said, pair=settled) or kept_numbers_words.no_value(part[span.end:], settled=settled):
        return None
    return span, before, distance


def _held(carried: str, span: _Span) -> tuple[str, str] | None:
    """The name and the distance the last part left for this figure, or None when it holds another number's."""
    held = _spans(carried)
    if not held:
        return carried + " ", ""
    if held[0].dimension != "length" or span.dimension != "time":
        return None
    return carried[:held[0].start], _distance(held[0])


def readings_in(content: str, on: date | None = None) -> list[_Found]:
    """The readings in one note's text, in the order written, the first of each name, kind and day. `on` is the day the
    note was written: what "yesterday" and "last year" beside a figure are counted from."""
    out: dict[tuple, _Found] = {}
    name = ""
    for line in _lines(content or ""):
        headed = _under(name, line, on) if line else ""
        if not headed:
            name = _heading(line) if line else ""
        read = headed or line or ""
        at, text = 0, kept_numbers_words.figures_only(read)
        for cut in [*_SENTENCES.finditer(text), None]:
            end = cut.start() if cut else len(text)
            for found in _in_sentence(text[at:end], read[at:end], on):
                #: The words kept are the line as written, which a click has to find in the note.
                found = replace(found, words=" ".join(line.split())[:160]) if headed else found
                out.setdefault((found.tokens, found.dimension, found.back), found)
            at = cut.end() if cut else end
    return list(out.values())


def _worth_reading(sentence: str) -> bool:
    return not sentence.rstrip().endswith("?") and any(c.isdigit() for c in sentence) and any(_opens(part) for part in _PARTS.split(sentence))


def _in_sentence(sentence: str, shown: str, on: date | None) -> list[_Found]:
    if not _worth_reading(sentence):
        return []
    phrases = _days(sentence, on)
    text = kept_numbers_words.one_value(_blank(sentence, phrases), phrases)
    out: list[_Found] = []
    carried, days = "", 0
    for start, end in _cuts(text, phrases):
        found, carried_on, figure = _reading(text[start:end], shown[start:end], carried)
        inside = _within(phrases, start, end) if on is not None else []
        if inside and not text[start:end].strip(" ().:!"):
            #: "Last year, BP was 150/95": a time on its own is the time of what follows, or of the reading before it.
            named = kept_numbers_words.day_named(sentence[start:end], (end - start, end - start), inside, on)
            if out:
                out[-1:] = [] if named is None else [replace(out[-1], back=named)]
            else:
                days = named
            continue
        carried = carried_on
        back = kept_numbers_words.day_named(sentence[start:end], figure, inside, on) if inside else days
        if found is None and inside and carried and text[end:].lstrip(" -–(")[:1].isdigit():
            days = _day_of_name(sentence[start:end], inside, on, days)
        if found is not None and back is not None:
            out.append(replace(found, back=back, words=" ".join(shown.split())[:160]))
    return out


def _day_of_name(part: str, inside: list[tuple[int, int, str]], on: date, days: int) -> int:
    """"Weight 12 July - 82.4": the day stands with the name, and is the day of the figure after the dash."""
    named = kept_numbers_words.day_named(part, (len(part), len(part)), inside, on)
    return days if named is None else named


def _days(sentence: str, on: date | None) -> list[tuple[int, int, str]]:
    """Every time a sentence names, in words and in figures, left to right."""
    said = recognise_windows.find(sentence)
    figures = recognise_figure_days.days_in_figures(sentence, on) if on is not None else []
    return sorted([*said, *(f for f in figures if not any(f[0] < end and start < f[1] for start, end, _ in said))]) if figures else said


def _within(phrases: list[tuple[int, int, str]], start: int, end: int) -> list[tuple[int, int, str]]:
    return [(a - start, b - start, phrase) for a, b, phrase in phrases if start <= a and b <= end]


def _cuts(text: str, phrases: list[tuple[int, int, str]]) -> Iterable[tuple[int, int]]:
    """Where each part of a sentence starts and ends. A break runs over the spaces beside it and a blanked time is
    spaces, so the time is given back to its own side."""
    at = 0
    for cut in _PARTS.finditer(text):
        end = max([cut.start(), *(b for a, b, _ in phrases if a < cut.end() and cut.start() < b < cut.end())])
        yield at, end
        at = min([cut.end(), *(a for a, _, _ in phrases if end <= a < cut.end())])
    yield at, len(text)


# --- the notebook -------------------------------------------------------------------------

#: note id -> (its text's hash, its readings): a write re-reads the one note it changed. A note deleted or made private
#: is dropped by `forget` (`kept_numbers_store._forget_gone`).
_READ: dict[int, tuple[int, list[_Found]]] = {}
text_memo.register(lambda: _READ.clear())  # a sealed note leaves no line of itself here


def known() -> set[int]:
    """The notes whose readings are remembered."""
    return set(_READ.copy())


def forget(ids: Iterable[int]) -> None:
    for note_id in list(ids):
        _READ.pop(note_id, None)


def read(notes: list[dict]) -> list[Series]:
    """Every series in `notes` (`{"id", "content", "created_at"}`), the one written most first."""
    groups: dict[tuple, dict[str, list[tuple[_Found, dict]]]] = {}
    order = recognise_figure_days.date_order()
    for note in sorted(notes, key=lambda n: (n["created_at"], n["id"])):
        content, day = str(note.get("content") or ""), note["created_at"].date()
        mark = hash((content, day, order))
        before = _READ.get(note["id"])
        found = before[1] if before is not None and before[0] == mark else readings_in(content, day)
        _READ[note["id"]] = (mark, found)
        for item in found:
            groups.setdefault(item.tokens, {}).setdefault(item.dimension, []).append((item, note))
    made = [s for tokens, kinds in groups.items() for s in _series(tokens, kinds)]
    return sorted(made, key=lambda s: (-len(s.readings), s.label))


def _series(tokens: tuple, kinds: dict[str, list[tuple[_Found, dict]]]) -> list[Series]:
    _adopt_bare(kinds)
    return [_one_series(tokens, dimension, sorted(rows, key=lambda r: (_when(*r), r[1]["id"]))) for dimension, rows in kinds.items() if _kept(rows)]


def _when(found: _Found, note: dict) -> datetime:
    """The moment a reading is dated: its note's, or the same hour of the day the note gives it."""
    return note["created_at"] - timedelta(days=found.back)


def _kept(rows: list[tuple[_Found, dict]]) -> bool:
    """Written down often enough, on more than one day, and not one number repeated. A week put in one note is seven."""
    return len({(note["id"], f.back) for f, note in rows}) >= MIN_NOTES and len({_when(f, note).date() for f, note in rows}) > 1 and len({f.values for f, _ in rows}) > 1


def _one_series(tokens: tuple, dimension: str, rows: list[tuple[_Found, dict]]) -> Series:
    units = Counter(f.unit for f, _ in rows if f.unit)
    unit = ":" if ":" in units else units.most_common(1)[0][0] if units else ""
    spaced = Counter(bool(_SPACED.search(f.said)) for f, _ in rows if f.unit == unit and unit in f.said)
    noun = bool(unit) and unit not in recognise_units.UNITS and unit.isalpha()  # "3 coffees", never "3coffees"
    label = _label(tokens, [f.surface for f, _ in rows])
    return Series(key=f"{' '.join(tokens)}|{dimension}", label=label[:1].upper() + label[1:],
                  dimension=dimension.split(":")[0] if dimension.startswith(("money", "number", "count")) else dimension,
                  unit=unit, write_as=rows[-1][0].surface, joiner=" " if (spaced.most_common(1)[0][0] if spaced else noun) else "",
                  readings=[Reading(n["id"], _when(f, n), f.values, f.said, f.words) for f, n in rows])


def _label(tokens: tuple, surfaces: list[str]) -> str:
    """The name as the person most often writes it, the newer of two written as often."""
    if tokens in _NAMED or len(tokens) == 1 and tokens[0][0].isdigit():
        return _NAMED.get(tokens) or tokens[0]
    counts = Counter(surfaces)
    return max(counts, key=lambda s: (counts[s], surfaces.index(s))).lstrip("~")


def _adopt_bare(kinds: dict[str, list[tuple[_Found, dict]]]) -> None:
    """ "Weight 81.2" beside "Weight 82.4kg" is the same number with its unit left out, when it is the size of the rest."""
    held = [d for d in kinds if d != "number"]
    if "number" not in kinds or len(held) != 1 or held[0] == "pair" or held[0].startswith("score"):
        return
    rows = kinds[held[0]]
    unit = Counter(f.unit for f, _ in rows).most_common(1)[0][0]
    size = recognise_units.UNITS[unit][1] if unit in recognise_units.UNITS else 1.0
    middle = median(f.values[0] for f, _ in rows)
    bare = kinds["number"]
    low, high = sorted((middle * 0.4, middle * 2.5))
    if unit != ":" and all(low <= f.values[0] * size <= high for f, _ in bare):
        rows += [(replace(f, values=(f.values[0] * size,), unit=""), note) for f, note in bare]
        del kinds["number"]


# --- what is said about one ------------------------------------------------------------------


def facts(series: Series) -> dict:
    rows = series.readings
    return {"count": len(rows), "first": rows[0], "latest": rows[-1], "low": min(reversed(rows), key=lambda r: r.values), "high": max(reversed(rows), key=lambda r: r.values)}


def ends(series: Series) -> tuple[str, str]:
    """The words for the two ends of a series: ("lowest", "highest"), ("fastest", "slowest")."""
    names = series.ordinary
    if series.dimension == "time":
        return ("fastest", "slowest") if series.clocked() and (_FASTER.intersection(names) or any(n[0].isdigit() for n in names)) else ("shortest", "longest")
    if series.dimension == "length":
        return "shortest", "longest"
    return ("fewest", "most") if series.dimension == "count" else ("lowest", "highest")


def record(series: Series) -> str:
    """The end the latest reading set, beyond every one before it, or "" (too few, equalled, or neither)."""
    if len(series.readings) < RECORD_OF:
        return ""
    *before, latest = [r.values for r in series.readings]
    low, high = ends(series)
    if all(all(a < b for a, b in zip(latest, v, strict=True)) for v in before):
        return low
    return high if all(all(a > b for a, b in zip(latest, v, strict=True)) for v in before) else ""


def line_for(series: Series, typed: str) -> str | None:
    """A new reading as the person writes them ("Dad BP 131/80"), or None when what was typed would not read back into
    this series: a line the app writes is one it can read."""
    typed = " ".join((typed or "").split())
    if len(typed) > 24 or not _TYPED.fullmatch(typed):
        return None
    name = "" if series.write_as.startswith("~") else series.write_as
    if series.dimension == "money":
        tries = [f"{name} {typed}", f"{name} {series.unit}{typed}"]
    elif series.dimension.startswith("score/"):
        tries = [f"{name} {typed}", f"{name} {typed}/{series.dimension[6:]}"]
    else:
        tries = [f"{name} {typed}", f"{name} {typed}{series.joiner}{series.unit}" if series.unit and not series.clocked() else "", f"{typed} {series.unit}" if not name else ""]
    for line in filter(None, (t.strip() for t in tries)):
        for found in readings_in(line):
            if f"{' '.join(found.tokens)}|{found.dimension}" == series.key:
                return line
    return None


def as_list(series: Series, today: date) -> str:
    """The readings as lines to paste into a message: a day and the number as written."""
    return "\n".join([series.label, *(f"{realise.say_day(r.at.date(), today, weekday=False)}: {r.said}" for r in series.readings)])
