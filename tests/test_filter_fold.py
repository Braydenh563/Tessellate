"""The filter box folds plain text the short way and finds what the long way did (L-general-6366)."""

from __future__ import annotations

import random
import re
import unicodedata

from tessellate.search import literal

_AS_IT_WAS = re.compile(r"[\u0300-\u036f]|(?<=\d),(?=\d{3}(?!\d))")
PIECES = ["1", "18", "500", "0000", ",", ",,", " ", "A", "z", "-", ".", "é", "É", "e\u0301", "İ", "ß", "Å", "한", "٣", "\n", "3,000", "x,123", "\ud800"]


def test_every_text_folds_as_before():
    rng = random.Random(4)
    for _ in range(20_000):
        text = "".join(rng.choice(PIECES) for _ in range(rng.randint(0, 10)))
        was = unicodedata.normalize("NFC", _AS_IT_WAS.sub("", unicodedata.normalize("NFD", text))).lower()
        assert literal._fold(text) == was, repr(text)


def test_plain_text_is_not_decomposed(monkeypatch):
    calls: list[str] = []
    real = unicodedata.normalize
    monkeypatch.setattr(literal.unicodedata, "normalize", lambda form, text: (calls.append(text), real(form, text))[1])
    assert literal._fold("Rent is 1,500 A month") == "rent is 1500 a month"
    assert not calls
