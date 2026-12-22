"""Source text: the chip, its menu and the graph popup are drawn by classic page scripts with no Python seam,
so those tests read them; the rule, the offer and the measurement run.

One rule for "Check this" (L-general-3201): a sure filing says nothing, an unsure one is asked about.

The line is `manager.REVIEW_CONFIDENCE`, held once and read everywhere; no page file holds a number. The
measurement behind it is `test_the_line_catches_more_wrong_than_the_old_one`, on the repository's own filing
sets (a words filing only: the model's calls are the evals')."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from tessellate.ai import filing_first, lexical_filing
from tessellate.entry import filing_check, filing_choices, manager, service
from tessellate.search import derived_is
from tests._app_js import app_js_text

FILING = Path(__file__).parent / "fixtures" / "filing"


def _note(session, text, category, confidence, state=manager.WORDS_FILED, **more):
    entry = manager.create_entry(session, text, category_name=category, ai_confidence=confidence)
    entry.filing_state = state
    for key, value in more.items():
        setattr(entry, key, value)
    session.commit()
    return entry


def _kitchen_and_money(session):
    lexical_filing.forget_corpus()
    for text in ("Soup recipe with lentils and garlic", "Bake the sourdough loaf with rye flour", "Garlic bread recipe with butter"):
        manager.create_entry(session, text, category_name="Cooking", ai_confidence=100)
    for text in ("Rent is due on the first", "Move savings to the joint account", "Rent went up by forty pounds"):
        manager.create_entry(session, text, category_name="Money", ai_confidence=100)
    session.commit()


def test_one_line_is_read_by_every_reader(session):
    line = manager.REVIEW_CONFIDENCE
    under = _note(session, "Rent and garlic", "Cooking", line - 1)
    at = _note(session, "Garlic soup again", "Cooking", line)
    mine = _note(session, "Garlic and rent, mine", "Cooking", line - 1, user_filed=True)
    reading = _note(session, "Still being filed", "Cooking", line - 1, state="pending")
    ids = [e.id for e in (under, at, mine, reading)]
    assert [manager.needs_check(e) for e in (under, at, mine, reading)] == [True, False, False, False]
    assert derived_is.review_ids(session, ids) == {under.id}
    assert manager.review_queue_count(session) == 1


def test_no_other_file_types_the_line_again():
    source = Path(manager.__file__).parents[1]
    typed = [
        str(path.relative_to(source))
        for path in source.rglob("*.py")
        if re.search(r"^REVIEW_(?:CONFIDENCE|THRESHOLD|BELOW|LINE)\s*=\s*\d", path.read_text(encoding="utf-8"), re.M)
    ]
    assert typed == ["entry/filing_check.py"]
    assert "REVIEW_THRESHOLD" not in app_js_text()


def test_a_reply_carries_the_verdict_only_when_there_is_one(client, session):
    unsure = _note(session, "Rent and garlic", "Cooking", manager.REVIEW_CONFIDENCE - 1)
    sure = _note(session, "Garlic soup again", "Cooking", manager.REVIEW_CONFIDENCE)
    rows = {row["id"]: row for row in client.get("/entries").json()}
    assert rows[unsure.id]["filing_check"] is True
    #: Left out of a sure row: `/entries` has a byte budget.
    assert "filing_check" not in rows[sure.id]


def test_an_unsure_filing_names_its_reason_and_its_runner_up(session):
    _kitchen_and_money(session)
    entry = _note(session, "Rent for the garlic stall, savings account", "Cooking", manager.REVIEW_CONFIDENCE - 1)
    offered = filing_choices.card_choices(session, entry)
    assert [c["name"] for c in offered["categories"]] == ["Money"]
    assert offered["check"] == "It also reads like your Money notes."
    assert service.filing_status(session, entry)["why"] == offered["check"]
    assert service.filing_status(session, entry)["filing_check"] is True


def test_an_unsure_filing_with_no_runner_up_still_says_why(session):
    lexical_filing.forget_corpus()
    entry = _note(session, "Zorblax quarnifies", "Cooking", manager.REVIEW_CONFIDENCE - 1, state=manager.AUTO_FILED)
    offered = filing_choices.card_choices(session, entry)
    assert offered["categories"] == []
    assert offered["check"] == filing_check.LITTLE_WHY


def test_a_sure_or_settled_filing_is_offered_nothing(session):
    _kitchen_and_money(session)
    sure = _note(session, "Rent for the garlic stall", "Cooking", manager.REVIEW_CONFIDENCE)
    mine = _note(session, "Rent for the garlic stall too", "Cooking", 10, user_filed=True)
    assert filing_choices.card_choices(session, sure) is None
    assert filing_choices.card_choices(session, mine) is None


def test_a_kind_the_words_contradict_is_filed_but_asked_about(session):
    """ "It reads as a checklist" files at a fixed number, however plainly the note's words name another category."""
    _kitchen_and_money(session)
    manager.create_entry(session, "Call the plumber", category_name="Tasks", ai_confidence=100)
    session.commit()
    text = "- [ ] garlic bread recipe\n- [ ] lentil soup recipe with garlic\n- [ ] sourdough loaf"
    assert lexical_filing._decide_by_vote(session, text).filed.name == "Cooking"  # noqa: SLF001
    decision = lexical_filing.decide(session, text)
    assert decision.filed.name == "Tasks"
    assert 0 < decision.confidence < manager.REVIEW_CONFIDENCE
    assert decision.ranked[1].name == "Cooking"


def test_a_kind_the_words_do_not_contradict_keeps_its_number(session):
    lexical_filing.forget_corpus()
    manager.create_entry(session, "Call the plumber", category_name="Tasks", ai_confidence=100)
    session.commit()
    decision = lexical_filing.decide(session, "- [ ] zorblax\n- [ ] quarnify")
    assert (decision.filed.name, decision.confidence) == ("Tasks", filing_first.KIND_CONFIDENCE)


def _filed(session, content, want, exclude=None):
    decision = lexical_filing.decide(session, content, exclude_entry_id=exclude)
    return (decision.confidence, decision.filed.name in want) if decision.filed else None


def test_the_line_catches_more_wrong_than_the_old_one(session):
    """How many wrong filings the chip catches against the right ones it bothers, on the filing sets."""
    lexical_filing.forget_corpus()
    base = json.loads((FILING / "notes.json").read_text(encoding="utf-8"))
    ids = [manager.create_entry(session, n["content"], category_name=n["category"]).id for n in base]
    session.commit()
    rows = [_filed(session, n["content"], [n["category"]], i) for i, n in zip(ids, base, strict=True)]
    for name in ("notes_b.json", "notes_c.json", "notes_kinds.json", "notes_owner.json"):
        for note in json.loads((FILING / name).read_text(encoding="utf-8")):
            if "category" in note:
                rows.append(_filed(session, note["content"], note["category"].split("|")))
    rows = [row for row in rows if row]
    caught = sum(1 for sure, right in rows if sure < manager.REVIEW_CONFIDENCE and not right)
    bothered = sum(1 for sure, right in rows if sure < manager.REVIEW_CONFIDENCE and right)
    right = sum(1 for _sure, ok in rows if ok)
    print(f"caught {caught} of {len(rows) - right}, bothered {bothered} of {right}")
    assert caught >= 7
    assert bothered <= 0.08 * right


@pytest.mark.parametrize("name", ["entry-card.js", "graph-popup.js", "tag-suggest.js", "capture-save.js"])
def test_no_surface_says_the_number(name):
    """The number is the note's details' (the category's menu, History), never a card's, a line's or a panel's."""
    source = (Path(__file__).parents[1] / "frontend" / "js" / name).read_text(encoding="utf-8")
    assert "% sure" not in source
    assert "ai_confidence}%" not in source
    assert "confidence}%" not in source
