"""Source text: a rule asked of every element costs time on the slowest machine, and no behaviour differs to assert.

No rule asks the whole page a question with `:has()`.

`body:has(#ask:not(.hidden)) ...` is asked again at every element added anywhere: opening a 500 topic map restyled
48,350 elements with three such rules and 11,650 without. A class on the body, set where the page changes, says the same.
"""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"
#: `html:has(> body.x)` looks at one child only, which is cheap.
WIDE = re.compile(r"(?:^|[\s,(])(?:body|html|:root)(?:\[[^\]]*\]|[.#][\w-]+|:(?:not|is|where)\([^)]*\))*:has\((?!\s*>)")


def test_no_rule_asks_the_whole_page():
    found = []
    for sheet in sorted(CSS.glob("*.css")):
        text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group().count("\n"), sheet.read_text(encoding="utf-8"), flags=re.S)
        found += [f"{sheet.name}:{n}: {line.strip()}" for n, line in enumerate(text.split("\n"), 1) if WIDE.search(line)]
    assert not found, "set a class on the body where the page changes instead:\n" + "\n".join(found)


def test_the_guard_sees_one():
    assert WIDE.search(':root[data-design="blend"] body[data-tab="notes"]:has(#ask:not(.hidden)) .scroll-top {')
    assert not WIDE.search("html:has(> body.printing-pages),")


def test_a_highlight_says_where_its_words_stand():
    """`:where(div)::highlight(x)` is carried by every div: each restyle then goes on to its children."""
    text = re.sub(r"/\*.*?\*/", "", (CSS / "blend.css").read_text(encoding="utf-8"), flags=re.S)
    wide = [line.strip() for line in text.split("\n") if "::highlight(" in line and not line.startswith((".", "#"))]
    assert not wide, wide
