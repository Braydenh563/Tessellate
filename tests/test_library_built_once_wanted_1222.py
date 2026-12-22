"""Source text: which script builds a page as it loads is one line in any of the bundle's files, so all of them are read.

The Library's page is built by a visit, never by its scripts arriving.

The bundle is warmed while the reader is on another tab. Two `onDomReady` blocks in it looked up a Library id with `$`,
and `$` builds the surface an unbuilt id lives in: the whole page went in, in the task that ran the bundle (94 of its
100 ms at 4x CPU, while a chat question was being typed). Their siblings wait with `onSurface("library", ...)`.
"""

import re

from tests._surface_assets import FRONTEND_DIR, surface_text

LOOKUP = re.compile(r'\$\("([^"]+)"\)|getElementById\("([^"]+)"\)')


def _library_ids() -> set[str]:
    return set(re.findall(r'\sid="([^"]+)"', surface_text("library")))


def _ready_blocks(source: str):
    """Each `onDomReady(() => {` body, to the line closing it at the same indent; a wrapped `onSurface` one is skipped."""
    for start in re.finditer(r"^( *)onDomReady\(\(\) => \{\n", source, re.M):
        end = re.search(rf"^{start.group(1)}\}}\);", source[start.end() :], re.M)
        yield source[start.end() : start.end() + end.start()]


def test_no_library_script_builds_the_page_as_it_arrives():
    ids = _library_ids()
    assert "library-subtab-contacts" in ids and "bookmark-view" in ids
    found = []
    for path in sorted((FRONTEND_DIR / "js").glob("library*.js")):
        for body in _ready_blocks(path.read_text(encoding="utf-8")):
            found += [f"{path.name}: {a or b}" for a, b in LOOKUP.findall(body) if (a or b) in ids]
    assert found == []
