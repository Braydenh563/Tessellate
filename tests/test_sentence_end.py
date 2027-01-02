"""Source text: the lint at the end reads the readers' patterns, because a forty-first copy of the old split changes no
answer a test would think to ask for. The rest asserts behaviour.

One rule for where a sentence ends (audit 1222: "GP: Dr." was the whole answer to "who is my GP"): the readers of a
note's prose build their split from `core/sentence_end.py`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tessellate.ai import chunks, composer_chips, composer_read, composer_tidy, facts, supersede
from tessellate.core.sentence_end import ends_at, sentences
from tests._clock import least_cpu

WHOLE = [
    "GP: Dr. Imani Hughes at Riverside Practice.",
    "Ring Mrs. Adeyemi about the piano.",
    "Lunch near St. Pancras at noon.",
    "The spare key is at no. 47 across the road.",
    "Took approx. 5 hours door to door.",
    "Bring layers, e.g. Merino or fleece.",
    "The paper by J. R. Hartley is on the shelf.",
    "See p. 112 for the diagram.",
    "The lease ends Jan. 31 this time.",
    "Home by 6 p.m. on weekdays.",
    "Milk, eggs, etc. from the market.",
    "Spurs vs. Arsenal on the big screen.",
]
SPLIT = [
    ("I asked and they said no. Then we left.", 2),
    ("We land at 6 p.m. Sam collects us.", 2),
    ("Go with plan B. We tell Mina tomorrow.", 2),
    ("Low on vitamin D. Take one a day.", 2),
    ("It took 50 ms. The old one took 90.", 2),
    ("So did I. Then it rained.", 2),
    ("Nice walk! Was it 5 km? Maybe.", 3),
    ("Bought milk, eggs, etc. Then went home.", 2),
    ("Saw Dr. Lund. She said rest.\nBack in May.", 3),
    ("went home. ate dinner.", 2),
]


@pytest.mark.parametrize("text", WHOLE)
def test_an_abbreviation_ends_no_sentence(text):
    assert sentences(text) == [text]


@pytest.mark.parametrize(("text", "count"), SPLIT)
def test_a_real_end_still_ends_one(text, count):
    assert len(sentences(text)) == count


@pytest.mark.parametrize("text", WHOLE)
def test_the_readers_share_the_rule(text):
    more = f"{text} Another line follows here."
    assert composer_tidy.sentences(more)[0] == text
    assert composer_chips._sentences(more)[0] == text  # noqa: SLF001
    assert supersede.SENTENCE_GAP.split(more)[0] == text  # noqa: SLF001
    assert composer_read._SPLIT.search(text) is None  # noqa: SLF001
    assert chunks._SENTENCE_END.search(text) is None  # noqa: SLF001
    assert [text] == [text[a:b].strip() for a, b in facts._sentence_spans(text)]  # noqa: SLF001


def test_ends_at_reads_the_text_before():
    assert not ends_at("See Dr. Lund.", 7)
    assert ends_at("See Dr. Lund.", 13)


def test_a_long_run_is_read_in_one_pass():
    text = "A. " * 40_000 + " " * 40_000
    cpu, _ = least_cpu(lambda: sentences(text), under=2)
    assert cpu.took < 2, f"{cpu.took:.3f}s; {cpu.why}"


def test_no_reader_splits_at_every_stop():
    root = Path(__file__).resolve().parents[1] / "src" / "tessellate"
    old = re.compile(r"\(\?<=\[\.!\?[^\]]*\]\)")
    found = [
        f"{path.relative_to(root)}:{n}"
        for path in sorted(root.rglob("*.py")) if path.name != "sentence_end.py"
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if old.search(line) and "NOT_ABBREVIATED" not in line
    ]
    assert not found, "build the split from core/sentence_end.py's SENTENCE_END: " + ", ".join(found)
