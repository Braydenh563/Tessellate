"""Which written asking a question is a rewording of, by how its words are used and not by their letters (L-chat-8402).

`data/likeness.bin` is a table: 64 small numbers for each common English word, near each other for words used alike
("aeroplane" and "plane", "nicked" and "stolen"). Nothing is run or learned here; a question is compared with every asking
by adding up its words' rows, then word by word, so "how do aeroplanes stay up" finds "how does a plane stay in the air".

What the table cannot tell apart is told apart here: opposites ("hottest", "coldest"), names, figures and what is asked
(when, who, how many) must be the same in both.
"""

from __future__ import annotations

import bisect
import functools
import math
import re
import struct
import zlib
from array import array
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from tessellate.ai import common_words
from tessellate.core import text_memo
from tessellate.data import DATA_DIR, table
from tessellate.core.lazyre import kept_rx

if TYPE_CHECKING:
    import numpy as np  # the annotations only: each function that needs it loads it, so start-up does not

MAGIC = b"ALIKE1"
#: Askings looked at word by word, the nearest first.
_CLOSER_LOOK = 48
#: Words that say nothing of the subject, and words of asking, which say little.
_SMALL = frozenset("cant cannot dont wont doesnt isnt arent the a an is are was were be been s of for to do does did done there it its my me i im id ive you your u that this some any please so and just really actually us we our am been being like about if has have had quite very in at by they them their he she him her his with without through going go goes went theres help mostly one ones when can i'm walk talk show teach give take put keep keeps kept because while still also too then than into onto as if just thing things stuff something anything bit lot lots kind sort time times people someone im hows roughly basically mainly thats even still keeps saying says".split())
_ASKING = frozenset("what whats how why when where which who whos can could should would will tell explain get getting got long much many year mean means way best".split())
#: Words the table does not hold, or holds for something else, as the everyday word they stand for.
_ALSO = {"js": "javascript", "aeroplane": "plane", "aeroplanes": "planes", "airplane": "plane", "airplanes": "planes", "houseplant": "plant", "houseplants": "plants", "nicked": "stolen", "pinched": "stolen", "journalling": "journaling",
         "quid": "pounds", "loo": "toilet", "telly": "television", "hob": "stove", "cooker": "stove", "tricep": "arm", "hubby": "husband", "grandad": "grandfather", "gran": "grandmother", "nan": "grandmother"}
#: What a question wants to know: an asking that wants something else is not it, however alike the rest.
_WANTS = (("safe", r"\b(?:is|are) (?:it|they) (?:safe|dangerous)\b"), ("name", r"\bnames? (?:for|of)\b"), ("normal", r"\bis it (?:normal|bad|legal|illegal|rude|weird|wrong|true)\b"), ("when", r"\bwhen\b|\bwhat (?:year|date|day)\b"), ("who", r"\bwho(?:'?s)?\b"), ("number", r"\bhow (?:many|much|long|far|tall|old|big|high|deep|heavy|fast)\b"), ("why", r"\bwhy\b|\bhow come\b"), ("where", r"\bwhere\b"), ("how to", r"\bhow (?:do|can|should|to)(?: (?:i|you|we))?\b|\btips\b"), ("apart", r"\bdifference\b|\bvs\b|\bversus\b|\bor\b"))
#: Words used alike that mean different things: directions, and any two "-est" words.
_FIXED = frozenset("north south east west northern southern eastern western left right before after first last more less most least more fewer hot cold high low big small male female boy girl man woman husband wife son daughter buy sell win lose lost won pass fail passed failed start stop begin end without open close".split())


#: What is made once from the table and takes a moment: made after the unlock (`warm_reads`), so no first question waits for it.
WARMED: list = []


def warm_table() -> None:
    for make in WARMED:
        make()


@functools.lru_cache(maxsize=1)
def _table() -> tuple[list[str], array, np.ndarray]:
    """The words and their rows; none when the file is missing or damaged, and then nothing is alike."""
    import numpy as np

    try:
        held = (DATA_DIR / "likeness.bin").read_bytes()
        if not held.startswith(MAGIC):
            return [], array("I"), np.zeros((0, 64), np.int8)
        size = struct.unpack(">I", held[6:10])[0]
        words = zlib.decompress(held[10 : 10 + size]).decode().split("\n")
        order = array("I", sorted(range(len(words)), key=words.__getitem__))
        return [words[at] for at in order], order, np.frombuffer(held, np.int8, offset=10 + size).reshape(len(words), -1)
    except (OSError, ValueError, struct.error, zlib.error):
        return [], array("I"), np.zeros((0, 64), np.int8)


def _place(word: str) -> int:
    """The word's row, or -1 when the table does not hold it."""
    words, rows, _ = _table()
    at = bisect.bisect_left(words, word)
    return rows[at] if at < len(words) and words[at] == word else -1


@functools.lru_cache(maxsize=1)
def _longest() -> int:
    return max(map(len, _table()[0]), default=0)


def _pieces(word: str) -> list[int]:
    """The rows a word is made of: its own, or those of the parts it falls into. A part is never longer than the
    table's longest, so a pasted run of one letter costs its length and not its square."""
    out, at = [], 0
    while at < len(word):
        for end in range(min(len(word), at + _longest()), at, -1):
            if (found := _place(("##" if at else "") + word[at:end])) >= 0:
                break
        else:
            return out
        out.append(found)
        at = end
    return out


def _made_row(word: str) -> np.ndarray:
    import numpy as np

    rows = _table()[2]
    made = rows[_pieces(word)].astype(np.float32).sum(0)
    size = float(np.linalg.norm(made))
    return made / size if size else made


#: Memoised for the words of questions; the askings' rows are built once from `_made_row` and keep none.
_row = text_memo.lru(2048)(_made_row)


def split(text: str) -> tuple[str, ...]:
    return tuple(_ALSO.get(w, w) for w in re.findall(r"[a-z]+(?:\+\+|#)?|\d+(?:\.\d+)?", text.lower().replace("’", "").replace("'", "")))



@text_memo.lru(16384)
def _stem(word: str) -> str:
    for tail in ("ies", "ing", "ed", "es", "s", "e"):
        if word.endswith(tail) and len(word) - len(tail) > 2 and not word.endswith("ss"):
            cut = word[: -len(tail)] + ("y" if tail == "ies" else "")
            return cut[:-1] if tail in ("ing", "ed") and len(cut) > 3 and cut[-1] == cut[-2] and cut[-1] not in "ls" else cut
    return word


def names() -> frozenset[str]:
    return frozenset(table("word_pairs.json")["names"].split())


def is_fixed(word: str) -> bool:
    """A word only itself stands for: a figure, a name, a direction, "longest"."""
    return word[0].isdigit() or word in _FIXED or len(word) > 5 and word.endswith("est") or word in names() and word not in common_words.WORDS


def is_small(word: str) -> bool:
    return word in _SMALL or word in _ASKING


def wants(text: str) -> str:
    return next((name for name, said in _WANTS if kept_rx(said).search(text.lower())), "")


@dataclass(frozen=True)
class Fit:
    score: float
    said: float  #: how much of the question the asking holds
    held: float  #: how much of the asking the question holds
    at: int  #: which of the askings
    missing: tuple[str, ...] = ()  #: telling words of the question the asking has nothing like


class Askings:
    """Many askings, ready to be compared with a question. `group[i]` says whose asking the i-th is."""

    def __init__(self, texts: Iterable[str], group: Iterable[int]) -> None:
        self.texts = list(texts)
        self.group = list(group)
        self.wants = [wants(text) for text in self.texts]
        #: Each asking is split as it is needed and not kept: a list of them all cost more room than everything built from it.
        of: dict[int, set[str]] = {}
        for at, text in zip(self.group, self.texts):
            of.setdefault(at, set()).update(map(_stem, split(text)))
        self.count = Counter(word for words in of.values() for word in words)
        self.size = len(of)
        del of
        self.rows = self._all_rows()

    def words(self, at: int) -> tuple[str, ...]:
        return split(self.texts[at])

    def _all_rows(self) -> np.ndarray:
        """Every asking's row, a few hundred added up at a time: the whole lot at once took many times its own room."""
        import numpy as np

        if not self.texts or not _table()[0]:
            return np.zeros((0, 64), np.float16)
        place: dict[str, int] = {}
        for text in self.texts:
            for word in split(text):
                place.setdefault(word, len(place))
        table_ = np.empty((len(place), 64), np.float32)
        for word, at in place.items():
            table_[at] = self.weight(word) * _made_row(word)
        #: Half precision: the order of the near ones holds to the fourth place, at half the room.
        out = np.empty((len(self.texts), 64), np.float16)
        for start in range(0, len(self.texts), 512):
            said = [split(text) for text in self.texts[start : start + 512]]
            made = np.zeros((len(said), 64), np.float32)
            np.add.at(made, [at for at, words in enumerate(said) for _ in words], table_[[place[w] for words in said for w in words]])
            out[start : start + len(said)] = made / np.maximum(np.linalg.norm(made, axis=1, keepdims=True), 1e-6)
        return out

    def weight(self, word: str) -> float:
        """A word that few askings use says more."""
        if word in _SMALL:
            return 0.1
        return (0.35 if word in _ASKING else 1.0) * math.log((self.size + 1) / (self.count.get(_stem(word), 0) + 0.5))

    def _row_of(self, words: tuple[str, ...]) -> np.ndarray:
        import numpy as np

        made = sum((self.weight(w) * _row(w) for w in words), np.zeros(64, np.float32))
        size = float(np.linalg.norm(made))
        return made / size if size else made

    def _held(self, words: tuple[str, ...], other: tuple[str, ...]) -> tuple[float, tuple[str, ...]]:
        """How much of what `words` say `other` says too, and the telling words it says nothing like."""
        import numpy as np

        theirs = [w for w in other if w not in _SMALL]
        if not theirs:
            return 0.0, words
        stems, rows = {_stem(w) for w in theirs}, np.stack([_row(w) for w in theirs])
        whole = got = 0.0
        missing = []
        for word in (w for w in words if w not in _SMALL):
            weight = self.weight(word)
            whole += weight
            alike = 1.0
            if _stem(word) not in stems:
                near = rows @ _row(word)
                at = int(near.argmax())
                alike = 0.0 if is_fixed(word) or is_fixed(theirs[at]) else max(0.0, (float(near[at]) - 0.45) / 0.55)
            got += weight * alike
            if alike < 0.3 and word not in _ASKING:
                missing.append(word)
        return got / whole if whole else 0.0, tuple(missing)

    def says(self, words: Iterable[str], word: str) -> bool:
        """Whether any of the words is this one or near it."""
        return not self._held((word,), tuple(words))[1]

    def widened(self, question: str, fit: Fit) -> Fit:
        """A fit read against every asking of its group together: one names the noise, another the night."""
        together = tuple(word for at, group in enumerate(self.group) if group == self.group[fit.at] for word in self.words(at))
        said, missing = self._held(split(question), together)
        return replace(fit, score=fit.score + 0.35 * (said - fit.said), said=said, missing=missing)

    def rank(self, question: str, without: int = -1) -> list[Fit]:
        """The best asking of each group, the likest first."""
        import numpy as np

        words = split(question)
        if not len(self.rows) or not any(w not in _SMALL for w in words):
            return []
        near = self.rows @ self._row_of(words)
        if without >= 0:
            near[without] = -1.0
        wanted = wants(question)
        best: dict[int, Fit] = {}
        for at in np.argpartition(-near, min(_CLOSER_LOOK, len(near) - 1))[:_CLOSER_LOOK]:
            theirs = self.words(at)
            said, missing = self._held(words, theirs)
            held, _ = self._held(theirs, words)
            other = bool(wanted and self.wants[at] and wanted != self.wants[at])
            score = 0.45 * float(near[at]) + 0.35 * said + 0.2 * held - 0.12 * other
            if score > (best[self.group[at]].score if self.group[at] in best else -1.0):
                best[self.group[at]] = Fit(score, said, held, int(at), missing)
        return sorted(best.values(), key=lambda fit: -fit.score)
