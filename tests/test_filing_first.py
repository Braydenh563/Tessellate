"""A note's opening and its kind are read before the vote (L-general-872, 874), and filler is not evidence (873)."""

import pytest

from tessellate.ai import filing_first, filing_noise, lexical_filing
from tessellate.entry import manager


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("- [ ] buy milk\n- [ ] post the card", "checklist"),
        ("0412 555 198 Raj mobile", "contact"),
        ("Coffee 5. Lunch 13.50. Petrol 58.", "spending"),
        ("Felt flat today. Skipped the gym.", "journal"),
        ("Tired after the shift.", "journal"),
        ('"The best time to plant a tree was 20 years ago."', "quote"),
        ("Shot 91 at Riverside, new best.", None),
        ("Just one list item [ ] here", None),
    ],
)
def test_the_kind_is_read_from_the_shape(text, kind):
    assert filing_first.kind_of(text) == kind


def test_filler_is_not_a_word_of_the_note():
    words = lexical_filing.tokens("KPMG interview Tuesday 10am, level 12. Bring ID. That works, best time 3rd")
    assert words == ["kpmg", "interview", "bring"]
    assert filing_noise.is_noise("4pm") and not filing_noise.is_noise("5x5")


def _notebook(session):
    lexical_filing.forget_corpus()
    for category, text in [
        ("Decisions", "Decided to switch phone plan."), ("Decisions", "Decided against the second car."),
        ("Ideas", "Idea: a recipe app."), ("Ideas", "Idea for a side project."),
        ("Personal", "Journal: anxious about exams."), ("Personal", "Goals for the year."),
        ("People", "Sarah likes tea."), ("People", "Dad called."),
        ("Money", "Groceries 84.20."), ("Money", "Savings goal 5000."),
    ]:
        manager.create_entry(session, text, category_name=category)
    session.commit()


def test_an_opening_that_names_a_category_or_that_its_notes_share_files_there(app_state, session):
    _notebook(session)
    idea = filing_first.read_first(session, "Idea: an alarm clock that makes you solve a sum")
    decided = filing_first.read_first(session, "Decided to buy the Corolla. Dad is right.")
    assert (idea.name, decided.name) == ("Ideas", "Decisions")
    assert lexical_filing.decide(session, "Decided to buy the Corolla.").filed.name == "Decisions"
    # A plain word that two notes open with is not a category's opening.
    assert filing_first.read_first(session, "Dad is coming on Sunday") is None


def test_a_kind_files_in_the_category_the_notebook_keeps_it_in_and_never_makes_one(app_state, session):
    _notebook(session)
    assert filing_first.read_first(session, "Coffee 5. Lunch 13.50. Petrol 58.").name == "Money"
    assert filing_first.read_first(session, "0412 555 198 Raj mobile").name == "People"
    assert filing_first.read_first(session, "Felt flat today and skipped the gym").name == "Personal"
    assert filing_first.read_first(session, "- [ ] buy milk\n- [ ] post the card").name == "Personal"
    assert filing_first.read_first(session, '"A line worth keeping."') is None  # no Quotes category: left to the vote


@pytest.mark.parametrize("text", ["\t- [ ] milk\n  * [x] eggs", "[] one\n[X] two", " -\t[ ] a\n-[ ] b"])
def test_a_checklist_is_read_whatever_its_indent_or_marker(text):
    assert filing_first.kind_of(text) == "checklist"


def test_a_long_run_of_tabs_is_read_in_linear_time():
    # CodeQL flagged the old leading-space regex as polynomial on tab runs.
    text = ("\t" * 50_000 + "x\n") * 20
    assert filing_first.kind_of(text) is None
