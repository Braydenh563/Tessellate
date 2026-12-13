"""L-chat-345 (composer audit 2026-12-06, #29): a chip's subject is a phrase the
notes hold, never the question's leftover words glued together."""

from __future__ import annotations

from types import SimpleNamespace

from tessellate.ai import composer_chip_subject


def _view(content: str, title: str = ""):
    return SimpleNamespace(note={"content": content}, title=title, titled=bool(title), title_words=set(title.lower().split()), filed_words=set())


VIEWS = [_view("# Priya\n\nPriya Raman studies maths.", "Priya"), _view("# Study plan\n\nTwo past papers a week.", "Study plan")]


def test_a_glued_leftover_is_no_subject():
    assert composer_chip_subject.fix_chip("What is the latest on Priya study?", VIEWS, "when does Priya study") == ""


def test_a_name_the_notes_hold_stays():
    assert composer_chip_subject.fix_chip("What is the latest on Study plan?", VIEWS, "what is in the Study plan") == "What is the latest on the Study plan?"
