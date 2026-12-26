"""A birthday is typed as it is said (L-general-8508): a calendar opens on this month and offered "Tomorrow" for one, and
a day with no year was shown with a year it does not have."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TYPED = {
    "4 March 1990": "1990-03-04", "4 march": "--03-04", "Mar 4": "--03-04", "March 4th, 1990": "1990-03-04", "4th of March": "--03-04",
    "1990-03-04": "1990-03-04", "--03-04": "--03-04", "29 Feb": "--02-29", " ": "",
    "4/5/1990": None, "31 Feb": None, "29 Feb 2023": None, "March": None, "May 1990": None, "hello": None,
}


def _run(tail: str):
    script = 'globalThis.window={};eval(require("fs").readFileSync("frontend/js/birthdays.js","utf8"));const b=window.birthdays;' + tail
    done = subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True, timeout=30, check=True)
    return json.loads(done.stdout)


def test_what_is_typed_is_the_day_it_says():
    read = _run(f"console.log(JSON.stringify({json.dumps(list(TYPED))}.map((t) => b.read(t))))")
    assert dict(zip(TYPED, read, strict=True)) == TYPED


def test_a_kept_one_reads_back_as_itself_with_no_year_it_does_not_have():
    kept = ["1990-03-04", "--03-04", "--02-29", "2001-12-31"]
    said = _run(f"console.log(JSON.stringify({json.dumps(kept)}.map((k) => [b.words(k), b.read(b.words(k))])))")
    assert [back for _words, back in said] == kept
    assert not any(ch in said[1][0] for ch in ("19", "20")), said


def test_neither_place_that_asks_uses_a_calendar():
    assert 'type: "date"' not in (ROOT / "frontend/js/birthdays.js").read_text(encoding="utf-8")
    assert "Year not known" not in "".join(p.read_text(encoding="utf-8") for p in (ROOT / "frontend/js").glob("*.js"))
