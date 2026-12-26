"""Source text: the dashboard's list rows and its pattern link are full targets (L-general-632).

A one-line row was 23px and the pattern's link 16px, on a phone as on a desk.
Both now reach `--target-min` (28px, 44px under touch). Measured in the
running app: rows 30px at 1440 and 44px at 390; the link 28px and 44px, and
the sentence it sits in keeps its 20px line.
"""
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    # A rule may list the selector first in a comma group (L-ui-modernisation-2133 joined the digest's link).
    return re.search(r"^" + re.escape(selector) + r"(?:,\n[^{\n]+)* \{(.*?)^\}", CSS, re.S | re.M).group(1)


def test_a_list_row_is_never_shorter_than_a_target():
    assert "padding-block: max(0.25rem, calc((var(--target-min) - 1lh) / 2));" in _rule(".dash-list li")


def test_the_pattern_link_has_a_targets_height_without_moving_its_line():
    rule = _rule(".dash-pattern-open")
    assert "display: inline-block;" in rule
    assert "padding-block: max(0px, calc((var(--target-min) - 1lh) / 2));" in rule
    assert "margin-block: min(0px, calc((1lh - var(--target-min)) / 2));" in rule
