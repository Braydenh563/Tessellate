"""An answer sits in one box (the owner, 2026-12-22, L-chat-3248): a tone, no line, a little narrower than the column,
the same in Chat, the agent, Ask and the Guide, and nothing in it draws a second frame."""

import re

import pytest

from tests._app_js import FRONTEND_DIR as FRONTEND

CSS = {p.name: re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S) for p in (FRONTEND / "css").glob("*.css")}
HTML = (FRONTEND / "surfaces" / "notes.html").read_text(encoding="utf-8")


def _rules(selector: str) -> list[str]:
    """The body of every rule whose list names exactly `selector`."""
    found = []
    for text in CSS.values():
        for heads, body in re.findall(r"(?:^|(?<=[{}]))([^{}]+)\{([^{}]*)\}", text):
            if selector in [part.strip() for part in heads.split(",")]:
                found.append(body)
    return found


BOXES = (".msg.assistant", ".help-chat-msg.is-assistant", ".answer-half")


@pytest.mark.parametrize("box", BOXES)
def test_every_answer_has_the_one_ground(box):
    grounds = [b for b in _rules(box) if re.search(r"\bbackground:", b)]
    assert len(grounds) == 1 and "background: var(--surface-2)" in grounds[0], grounds
    assert not [b for b in _rules(box) if re.search(r"\bborder(-\w+)?: 1px", b)]


def test_the_ground_is_one_rule():
    shared = [h for h, _ in re.findall(r"(?:^|(?<=[{}]))([^{}]+)\{([^{}]*)\}", CSS["03-dashboard-widgets.css"]) if all(b in [p.strip() for p in h.split(",")] for b in BOXES)]
    assert len(shared) == 1


def test_the_box_is_narrower_than_the_column_and_whole_on_a_phone():
    size = next(b for b in _rules(".msg.assistant") if "max-width" in b)
    assert "width: 100%" in size and "max-width: 48rem" in size


def test_ask_draws_its_answer_in_the_box():
    assert 'class="chat-half answer-half"' in HTML
    assert not [b for b in _rules(".answer") if re.search(r"\b(background|border|box-shadow|padding)", b)]


@pytest.mark.parametrize("part", [".chat-source-card", ".answer-grounding-chip", ".thinking-fold[open]", ".answer-support"])
def test_nothing_in_the_box_draws_a_frame(part):
    """Measured with nest.js at 1440, 1024 and 390, light and dark: no part had a line on three sides or an inset ring."""
    for body in _rules(part):
        assert not re.search(r"border: 1px solid (?!transparent)", body), (part, body)
        assert "inset 0 0 0 1px" not in body, (part, body)


def test_a_source_is_a_row_not_a_card():
    grid = _rules(".chat-sources-grid")[0]
    assert "grid-template-columns" not in grid and "flex-direction: column" in grid
