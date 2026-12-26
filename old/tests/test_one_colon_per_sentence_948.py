"""Source text: a sentence's punctuation is copy, read from the page files, not behaviour.

L-world-class-948: no sentence of the app's page copy carries two colons.

The em-dash sweep (tests/test_no_em_dashes.py) turned dashes into colons, and a
sentence that already had one then read "everything you've set: colours, font,
spacing, corners, background: as one look", which trips the reader. Read from
the pages as text (titles, labels, placeholders and visible words; scripts,
styles and code left out). A placeholder is read a line at a time, since a
template placeholder such as "Book: / Author:" is a form, not a sentence."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = [ROOT / "frontend" / "index.html", *sorted((ROOT / "frontend" / "surfaces").glob("*.html"))]
SKIP = {"script", "style", "pre", "code"}
SAID = ("title", "aria-label", "placeholder")


class _Copy(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.skip = 0
        self.buf: list[str] = []
        self.out: list[str] = []

    def handle_starttag(self, tag, attrs) -> None:  # noqa: ANN001
        self.skip += tag in SKIP
        self.flush()
        self.out += [line for key, value in attrs if key in SAID and value for line in value.splitlines()]

    def handle_endtag(self, tag) -> None:  # noqa: ANN001
        self.skip -= tag in SKIP
        self.flush()

    def handle_data(self, data) -> None:  # noqa: ANN001
        if not self.skip:
            self.buf.append(data)

    def flush(self) -> None:
        text = "".join(self.buf)
        self.buf = []
        if text.strip():
            self.out.append(" ".join(text.split()))


def two_colon_sentences(html: str) -> list[str]:
    reader = _Copy()
    reader.feed(html)
    reader.flush()
    return [
        sentence
        for text in reader.out
        for sentence in re.split(r"(?<=[.?])\s+", text)
        if len(re.findall(r":\s", sentence)) >= 2
    ]


def test_the_check_reads_the_reported_line() -> None:
    reported = "<small>Save everything you've set: colours, font, spacing, corners,\n background: as one look you can come back to.</small>"
    assert two_colon_sentences(reported)
    assert not two_colon_sentences('<textarea placeholder="Book: &#10;Author: &#10;Started:"></textarea>')


def test_no_page_sentence_has_two_colons() -> None:
    hits = [f"{page.name}: {s[:120]}" for page in PAGES for s in two_colon_sentences(page.read_text(encoding="utf-8"))]
    assert not hits, "two colons in one sentence; make one a parenthesis or a full stop:\n" + "\n".join(hits)
