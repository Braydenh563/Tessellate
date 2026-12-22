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
from datetime import date, datetime
from statistics import median

from tessellate.ai import realise, recognise, recognise_units, recognise_windows
from tessellate.core.lazyre import lazy_compile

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
    "afternoon night yesterday back to at of in on by up down only just about around roughly nearly almost currently still reading readings "
    "me for from and so also well badly terribly poorly ok okay great got had have has did done do came come took take hit reached new latest "
    "measured recorded checked check all day after before not".split()
)
#: Words that make the clause advice, a plan, a limit or an old value, never today's reading.
_ADVICE = frozenset(
    "should must would could might may shall will target aim aims goal limit max maximum min minimum under below above over if when until unless need "
    "needs needed want wants wanted ideal normal usual usually average budget estimate estimated quote quoted keep supposed recommended "
    "next last previous previously every each per never no nor than says said "
    #: Asking, telling and instructions: "what is 15% of", "remind me in 20 minutes", "bake 50 minutes".
    "you what who how there then else between many another remind convert translate make find found add bake cook simmer roast grill fry prove preheat oven boil "
    "chill mix stir buy".split()
)
#: Alone before an amount, these say money moved, not whose number it is ("Paid £90").
_SPENT = frozenset("paid pay spent spend spending cost costs worth bought bill price total owe owes owed lent sold tip fee deposit".split())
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
_ACTIVITY = frozenset("swim swam row rowed cycle cycled ride rode bike biked walk walked hike hiked ski skied".split())
#: What besides a distance makes "1:45" a stopwatch time and not a clock.
_TIMED = frozenset("plank parkrun lap laps marathon mile hold sit crossword sprint erg sudoku cube hang wordle".split())
_FASTER = frozenset("parkrun lap laps marathon mile sprint erg crossword sudoku cube".split())
_SCORED = frozenset("pain mood energy score test quiz mark marks spelling spellings rating rated stress anxiety itch headache nausea fatigue tiredness".split())
_OUT_OF = frozenset((5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100))
#: Words that may follow a bare number and leave it a reading; any other word makes the number that word's.
_AFTER = frozenset("again today now this after before with and but then when since tonight yesterday so because as while at on first fasting".split())
#: Dropped from the name of a stopwatch time: "5k time 31:20", "parkrun PB 27:02" are the 5k's and the parkrun's.
_CLOCKED = frozenset(("time", "times", "pb"))
_UPS = frozenset("press push pull sit chin step".split())
#: Counted things that are a number kept with no name before them ("8,412 steps"); "3 things to do" is not.
_ALONE = frozenset(("steps", "reps", "press ups", "push ups", "pull ups", "sit ups", "chin ups", "step ups", "lengths", "laps", "pages", "words", "eggs", "glasses",
                    "units", "calories", "cigarettes", "coffees", "drinks", "feeds"))
_EXACT = frozenset("to at by until till from before after of number no".split())

_WORD = lazy_compile(r"(?<!\d)[^\W\d_]\w*(?:['’][^\W\d_]+)?")
_POSSESSIVE = lazy_compile(r"['’]s?$")
_SENTENCES = lazy_compile(r"(?<=[.!?])\s+")
_PARTS = lazy_compile(r",(?!\d{3}\b)\s*|;\s*|\s+[-–]\s+|\s*\(")
_BULLET = lazy_compile(r"^\s*(?:#{1,6}\s+|[-*+•]\s+(?!\[)|[-*+]\s+\[[xX]\]\s+|\d{1,3}[.)]\s+)")
_SKIPPED = lazy_compile(r"^\s*(?:[-*+]\s+\[ \]|\||>)")
_PAIR = lazy_compile(r"(?<![\d/.])(\d{1,3})\s?(?:/|\bover\b)\s?(\d{1,3})(?![\d/]|\.\d)")
_BARE = lazy_compile(r"(?<![\w.,:/£$€#+-])(\d{1,3}(?:,\d{3})+|\d{1,7})(\.\d+)?(\s?(?:°\s?[CF]\b|mmol/[lL]\b)|(?<=\d)[CF]\b)?(?![\w:/%+]|-\d|[.,]\d)")
_TYPED = lazy_compile(r"[£$€]?\d[\d.,:/ ]*\s?[^\W\d_]{0,8}%?")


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
        figure = plain(values[0] / self.size())
        if self.dimension == "money":
            return self.unit + (f"{values[0]:,.2f}" if values[0] % 1 else f"{values[0]:,.0f}")
        if self.dimension.startswith("score/"):
            return f"{figure}/{self.dimension[6:]}"
        return f"{figure}{self.joiner}{self.unit}"


def plain(value: float) -> str:
    """At most two decimals, no trailing zeros, thousands marked."""
    text = f"{round(value, 2):,.2f}".rstrip("0").rstrip(".")
    return text or "0"


def clock(seconds: float) -> str:
    whole = round(seconds)
    hours, minutes, left = whole // 3600, whole % 3600 // 60, whole % 60
    return f"{hours}:{minutes:02d}:{left:02d}" if hours else f"{minutes}:{left:02d}"


# --- one note ---------------------------------------------------------------------------


def _lines(content: str) -> Iterable[str]:
    fenced = False
    lines = content[:SCAN_CHARS].splitlines()
    if lines and lines[0].strip() == "---":
        end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() in ("---", "...")), 0)
        lines = lines[end + 1:] if end else lines
    for line in lines:
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced and not _SKIPPED.match(line) and any(c.isdigit() for c in line):
            yield _BULLET.sub("", line)


def _opens(part: str) -> bool:
    """Whether a figure stands near enough the part's start to have a name before it (a cheap look ahead of the date reader)."""
    at = next((i for i, c in enumerate(part) if c.isdigit()), -1)
    return at >= 0 and part.count(" ", 0, at) <= LABEL_WORDS * 2 + 2


def _blank_dates(text: str) -> str:
    """`text` with each date phrase blanked at its own length, so an offset still points at the words as written."""
    for start, end, _phrase in recognise_windows.find(text):
        text = text[:start] + " " * (end - start) + text[end:]
    return text


def _tokens(text: str) -> tuple[list[str], str]:
    """The words that mean something, one spelling each, and the name as written, from the first of them to the last."""
    meaning: list[str] = []
    start = end = 0
    for match in _WORD.finditer(text):
        low = _POSSESSIVE.sub("", match.group(0)).lower()
        if not low or low in _FILLER:
            continue
        start, end = (match.start() if not meaning else start), match.end()
        meaning += _SYNONYM.get(low, low).split()
    return meaning, " ".join(_POSSESSIVE.sub("", text[start:end]).replace(":", " ").split())


def name_words(text: str) -> list[str]:
    """The words of a name in one spelling, a distance kept whole: "Ran 5k" is run and 5k, "BP" blood and pressure."""
    out: list[str] = []
    for word in text.split():
        out += [word.lower()] if word[:1].isdigit() else _tokens(word)[0]
    return out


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
            out.append(_Span(m.start(), m.end(), "number", (float((m.group(1) + (m.group(2) or "")).replace(",", "")),), (m.group(3) or "").strip()))
    return sorted(out, key=lambda s: s.start)


def _with_measures(out: list[_Span], part: str) -> list[_Span]:
    for measure in recognise.measures(part):
        dimension, value, unit, at = measure
        before = out[-1] if out else None
        joins = before is not None and before.dimension == "time" and before.unit != ":" and 0 <= at - before.end <= 1
        if joins and (dimension == "time" or unit == "m"):
            minutes = value if dimension == "time" else value * 60  # "7h 30m": the m after an hour is minutes
            before.end, before.values = measure.end, (before.values[0] + minutes,)
        else:
            out.append(_Span(at, measure.end, dimension, (value,), unit))
    return out


def _distance(span: _Span) -> str:
    """The distance as a name: "5k", "3 miles"."""
    if span.unit in ("k", "km", "kms", "kilometres", "kilometers"):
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
    if _COUNTER.intersection(meaning) or "." not in part[span.start:span.end] and _names_something(part[span.start:span.end], span.values[0], before):
        return None
    rest = part[span.end:].strip(" .!:)")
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


def _placed(span: _Span, meaning: list[str], distance: str, noun: str) -> str | None:
    """The dimension a figure has beside this name, or None when the two do not go together."""
    if span.dimension == "pair":
        return _placed_pair(*span.values, meaning)
    if span.unit == ":":
        return "time" if distance or _TIMED.intersection(meaning) else None
    if span.dimension in ("number", "money") and meaning and _SPENT.issuperset(meaning):
        return None
    if span.dimension == "number" and noun:
        return f"count:{noun}"
    if span.dimension in ("number", "money"):
        return f"{span.dimension}:{span.unit}" if span.unit else span.dimension
    if span.dimension == "time" and span.unit in recognise_units.UNITS and recognise_units.UNITS[span.unit][1] >= 86_400:
        return None  # "Dentist in 23 days" counts down, it is not kept
    return span.dimension


def _reading(part: str, shown: str, carried: str) -> tuple[_Found | None, str]:
    """One part of a sentence read: the reading, and the name a next part may still belong to ("Ran 5k at Roundhay, 33:10")."""
    spans = _spans(part)
    if not spans:
        return None, part if not carried else ""
    follow = part if spans[0].dimension == "length" else ""
    named = _named(part, spans, carried)
    if named is None:
        return None, ""
    span, before, distance = named
    if span is not spans[0]:
        follow = ""
    meaning, written = _tokens(before)
    noun = _noun(part, span, before, meaning)
    if noun is None:
        return None, ""
    alone = bool(noun) and not meaning
    unit = noun or span.unit
    if alone:
        meaning, written, noun = noun.split(), "", ""  # "8,412 steps": the noun is the name
    dimension = _placed(span, meaning, distance, noun) if _is_name(meaning, distance) else None
    if dimension is None:
        return None, follow
    #: "~steps" is written after its number: "8,412 steps".
    surface = f"{written} {distance}".strip() or f"~{unit}"
    return _Found(_key(meaning, distance, span.unit == ":"), dimension, surface, span.values, unit, shown[span.start:_said_end(part, span, noun)].strip(), shown.strip()), follow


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
    the words are advice or the name carried from the last part is another number's."""
    span, before, distance = spans[0], part[:spans[0].start], ""
    timed = next((s for s in spans[1:2] if s.dimension == "time"), None)
    if span.dimension == "length" and timed is not None:
        distance, span = _distance(span), timed
        between = " ".join(w for w in _WORD.findall(part[spans[0].end:timed.start]) if w.lower() in _ACTIVITY)
        before = f"{before} {between}"
    elif carried and not _tokens(before)[0]:
        held = _spans(carried)
        if held and held[0].dimension == "length" and span.dimension == "time":
            distance, before = _distance(held[0]), carried[:held[0].start]
        elif held:
            return None
        else:
            before = carried + " "
    return None if {w.lower() for w in _WORD.findall(before)} & _ADVICE else (span, before, distance)


def readings_in(content: str) -> list[_Found]:
    """The readings in one note's text, in the order written, the first of each name and kind."""
    out: dict[tuple, _Found] = {}
    for line in _lines(content or ""):
        for sentence in _SENTENCES.split(line):
            if sentence.rstrip().endswith("?") or not any(c.isdigit() for c in sentence):
                continue
            if not any(_opens(part) for part in _PARTS.split(sentence)):
                continue
            text = _blank_dates(sentence)
            carried, at = "", 0
            for cut in [*_PARTS.finditer(text), None]:
                end = cut.start() if cut else len(text)
                part, shown = text[at:end], sentence[at:end]
                found, carried = _reading(part, shown, carried)
                if found is not None:
                    out.setdefault((found.tokens, found.dimension), replace(found, words=" ".join(sentence.split())[:160]))
                at = cut.end() if cut else end
    return list(out.values())


# --- the notebook -------------------------------------------------------------------------

#: note id -> (its text's hash, its readings): a write re-reads the one note it changed. A note deleted or made private
#: is dropped by `forget` (`kept_numbers_store._forget_gone`).
_READ: dict[int, tuple[int, list[_Found]]] = {}


def known() -> set[int]:
    """The notes whose readings are remembered."""
    return set(_READ)


def forget(ids: Iterable[int]) -> None:
    for note_id in ids:
        _READ.pop(note_id, None)


def read(notes: list[dict]) -> list[Series]:
    """Every series in `notes` (`{"id", "content", "created_at"}`), the one written most first."""
    groups: dict[tuple, dict[str, list[tuple[_Found, dict]]]] = {}
    for note in sorted(notes, key=lambda n: (n["created_at"], n["id"])):
        content = str(note.get("content") or "")
        mark = hash(content)
        before = _READ.get(note["id"])
        found = before[1] if before is not None and before[0] == mark else readings_in(content)
        _READ[note["id"]] = (mark, found)
        for item in found:
            groups.setdefault(item.tokens, {}).setdefault(item.dimension, []).append((item, note))
    made = [s for tokens, kinds in groups.items() for s in _series(tokens, kinds)]
    return sorted(made, key=lambda s: (-len(s.readings), s.label))


def _series(tokens: tuple, kinds: dict[str, list[tuple[_Found, dict]]]) -> list[Series]:
    _adopt_bare(kinds)
    return [_one_series(tokens, dimension, sorted(rows, key=lambda r: (r[1]["created_at"], r[1]["id"]))) for dimension, rows in kinds.items() if _kept(rows)]


def _kept(rows: list[tuple[_Found, dict]]) -> bool:
    """Enough notes, on more than one day, and not one number repeated."""
    return len({note["id"] for _, note in rows}) >= MIN_NOTES and len({note["created_at"].date() for _, note in rows}) > 1 and len({f.values for f, _ in rows}) > 1


def _one_series(tokens: tuple, dimension: str, rows: list[tuple[_Found, dict]]) -> Series:
    units = Counter(f.unit for f, _ in rows if f.unit)
    unit = ":" if ":" in units else units.most_common(1)[0][0] if units else ""
    spaced = Counter(" " in f.said for f, _ in rows if f.unit == unit)
    label = _label(tokens, [f.surface for f, _ in rows])
    return Series(key=f"{' '.join(tokens)}|{dimension}", label=label[:1].upper() + label[1:],
                  dimension=dimension.split(":")[0] if dimension.startswith(("money", "number", "count")) else dimension,
                  unit=unit, write_as=rows[-1][0].surface, joiner=" " if spaced and spaced.most_common(1)[0][0] else "",
                  readings=[Reading(n["id"], n["created_at"], f.values, f.said, f.words) for f, n in rows])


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
    if unit != ":" and all(middle * 0.4 <= f.values[0] * size <= middle * 2.5 for f, _ in bare):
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
