"""Source text: the rule is about the words on the buttons.

L-ui-modernisation-3241: the way on with no model has one name, "Connect a model"."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_no_second_wording() -> None:
    files = [*ROOT.glob("frontend/**/*.html"), *ROOT.glob("frontend/js/*.js"), *ROOT.glob("src/tessellate/ai/help_topics*.py")]
    offenders = [str(f.relative_to(ROOT)) for f in files if "set up a model" in f.read_text(encoding="utf-8").lower()]
    assert not offenders, offenders
