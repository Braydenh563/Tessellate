"""Source text: a browser's worker taking over cannot be staged here; no script may listen for it.

The app never goes back to its loading screen by itself (the owner, 2026-12-26: "sometimes the app just randomly goes
to a loading screen then goes back to normal"): a service worker taking over used to load the page again."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_a_new_worker_does_not_load_the_page_again():
    for path in sorted((ROOT / "frontend/js").glob("*.js")):
        assert "controllerchange" not in path.read_text(encoding="utf-8"), path.name


def test_what_made_the_reload_needless_still_holds():
    """The page itself is never cached, and a script or stylesheet only under an address that holds its hash."""
    worker = (ROOT / "frontend/sw.js").read_text(encoding="utf-8")
    kept = worker[worker.index("const FIXED_PATHS") : worker.index("]);", worker.index("const FIXED_PATHS"))]
    assert not re.search(r'"/(?:index\.html)?"', kept)
    allowed = worker[worker.index("function cacheable(url) {") :]
    assert 'return url.searchParams.has("v")' in allowed[: allowed.index("\n}\n")]
