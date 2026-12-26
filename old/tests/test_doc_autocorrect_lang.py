"""Source text: document autocorrect follows the document's language (L-documents-301).

A document whose front matter says `lang: de` used the English table and the
English dictionary, so German "wich" became "which". Measured on a running app
(2026-12-21): before, De "Ich wich aus" became "Ich which aus" and "vieleicht"
stayed; after, "wich" is kept and "vieleicht" becomes "vielleicht".
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "frontend/js/documents-prose-check.js").read_text(encoding="utf-8")


def _block(name: str) -> str:
    start = SRC.index(name)
    return SRC[start:SRC.index("\n  };\n", start)]


def test_each_language_has_its_own_table():
    table = _block("const DOC_AUTOCORRECT_LANG")
    for lang in ("fr", "de", "es"):
        assert re.search(rf"\n\s+{lang}: \{{", table), lang
    keys = re.findall(r"(\w+): \"", table)
    assert len(keys) >= 20
    assert all(k == k.lower() and k.isascii() for k in keys)


def test_english_table_and_dictionary_only_for_english():
    body = SRC[SRC.index("function docAutocorrectAt"):]
    body = body[:body.index("\n  }\n")]
    assert "docAutocorrectLang(box)" in body
    assert 'lang === "en" ? DOC_AUTOCORRECT[lower]' in body
    assert 'if (!better && lang === "en")' in body


def test_language_read_from_front_matter():
    fn = SRC[SRC.index("function docAutocorrectLang"):]
    fn = fn[:fn.index("\n  }\n")]
    assert '"---"' in fn and "docProse.langOf" in fn and 'return "en"' in fn


def test_guide_says_so():
    from tessellate.ai.help_topics_more import MORE_TOPICS

    body = next(t for t in MORE_TOPICS if t["id"] == "autocorrect")["body"]
    assert "fr, de or es" in body
