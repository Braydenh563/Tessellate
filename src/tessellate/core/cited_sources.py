"""The sources one text defines (`[@key]: ...`) and how often each is cited, for the sources manager.

`documents-refs.js` `sourcesIn` reads the same lines the same way (`tests/test_doc_sources.py`).
"""

from __future__ import annotations

import re
from collections import Counter

from tessellate.core import citations

#: A list of chosen sources names them too, so one listed there is in use.
_LISTED = re.compile(r"^ {0,3}\[bibliography:([^\]\n]*)\][ \t]*$", re.I | re.M)


def sources_in(text: str) -> list[dict]:
    """`{key, said, uses}` for each defining line, in order: `said` is the line's words after the key."""
    body = text or ""
    #: Only the lines and marks are wanted, which every style finds alike.
    planned = citations.plan(body, "apa")
    if planned is None:
        return []
    uses = Counter(key for *_, keys in planned.marks for key in keys)
    for listed in _LISTED.findall(body):
        uses.update(key.strip() for key in listed.split(",") if key.strip())
    out = []
    for start, end in planned.lines:
        head, _, said = body[start:end].partition("]:")
        key = head[2:]
        out.append({"key": key, "said": said.strip(), "uses": uses[key]})
    return out
