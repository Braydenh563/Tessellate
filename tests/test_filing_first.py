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
        ("The car rego is due 3 March, 890 dollars.", "bill"),
        ("Rent due Friday, $420", "bill"),
        ("Tutorial sheet due Friday.", None),
        ("Banana bread: 3 ripe bananas, 2 cups flour, 1 egg, 1 tsp baking soda. 180 for 50 minutes.", "recipe"),
        ("Dressing: 2 tbsp olive oil, 1 tsp mustard, pinch of salt", "recipe"),
        ("Ran 5 km, then 2 cups of coffee", None),
        ("https://www.bom.gov.au/vic/forecasts check before the weekend", "link"),
        ("https://example.org/a", "link"),
        ("Notes from the lecture. The slides are at https://uni.example/slides and cover depreciation in full.", None),
        ("Shot 91 at Riverside, new best.", None),
        ("Just one list item [ ] here", None),
        ("Dentist Thursday 3pm", "event"),
        ("Lunch with Sam on 14 March at 12:30", "event"),
        ("Dinner at Sam's on Friday", None),
        ("Finished chapter 4 at 3pm and the exercises took until Tuesday evening when I gave up", None),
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
    assert filing_first.read_first(session, "The car rego is due 3 March, 890 dollars.").name == "Money"
    assert filing_first.read_first(session, '"A line worth keeping."') is None  # no Quotes category: left to the vote


@pytest.mark.parametrize("text", ["\t- [ ] milk\n  * [x] eggs", "[] one\n[X] two", " -\t[ ] a\n-[ ] b"])
def test_a_checklist_is_read_whatever_its_indent_or_marker(text):
    assert filing_first.kind_of(text) == "checklist"


def test_a_long_run_of_tabs_is_read_in_linear_time():
    # CodeQL flagged the old leading-space regex as polynomial on tab runs.
    text = ("\t" * 50_000 + "x\n") * 20
    assert filing_first.kind_of(text) is None


def test_one_shared_name_alone_does_not_file_and_is_offered(app_state, session):
    """L-general-873: "0412 555 198 Raj mobile" filed under Courses & Study at 65% on "raj"."""
    lexical_filing.forget_corpus()
    for category, text in [
        ("Courses & Study", "Raj has the accounting tutorial answers."), ("Courses & Study", "Exam revision with past papers."),
        ("Home", "Fix the leaking tap in the bathroom."), ("Home", "Bin night, mop the floors."),
    ]:
        manager.create_entry(session, text, category_name=category)
    session.commit()
    assert filing_noise.proper_names("Golf with Raj on Sunday. The Plumber came, Mum said so") == {"raj", "mum"}
    assert filing_noise.proper_names("Finished Piranesi in two sittings. Shot 91 at Riverside with Monday off") == set()
    lone = lexical_filing.decide(session, "Dinner with Raj on Sunday")
    assert lone.filed is None and [c.name for c in lone.ranked][:1] == ["Courses & Study"]
    call = lexical_filing.filing_call(session, "Dinner with Raj on Sunday")
    assert call.category is None and call.choices and call.choices[0][0] == "Courses & Study"
    # L-general-875: an abstention says so in plain words, with its chips.
    assert call.why == "Not sure where this goes, so it waits for you to choose."
    # A name beside the category's own word still files.
    assert lexical_filing.decide(session, "Raj and the accounting tutorial").filed.name == "Courses & Study"


def test_a_link_files_where_the_notebook_keeps_that_site_and_its_address_is_not_words(app_state, session):
    """L-general-874: a bare link fell through unfiled, and "http", "www" and "au" voted."""
    _notebook(session)
    for text in ("https://www.taste.com.au/recipes/pasta-bake dinner", "Tried https://taste.com.au/recipes/curry tonight"):
        manager.create_entry(session, text, category_name="Cooking")
    session.commit()
    lexical_filing.forget_corpus()
    first = filing_first.read_first(session, "https://www.taste.com.au/recipes/lemon-slice")
    assert (first.name, first.why) == ("Cooking", "It links to taste.com.au, as your Cooking notes do.")
    assert filing_first.read_first(session, "https://www.bom.gov.au/vic/forecasts") is None  # a site the notebook has not kept
    assert lexical_filing.tokens("https://www.ato.gov.au/calculators tax return") == ["ato", "calculator", "tax", "return"]


def test_a_recipe_files_in_the_category_kept_for_recipes(app_state, session):
    _notebook(session)
    manager.create_entry(session, "Pancakes for breakfast.", category_name="Cooking")
    session.commit()
    first = filing_first.read_first(session, "Dressing: 2 tbsp olive oil, 1 tsp mustard, pinch of salt")
    assert (first.name, first.confidence) == ("Cooking", filing_first.KIND_CONFIDENCE)


def test_a_quotation_files_in_quotes_and_a_dated_line_in_the_calendar_when_the_notebook_has_them(app_state, session):
    """L-general-874: a quotation is kept out of a stray category, a dated line goes where events live."""
    _notebook(session)
    manager.create_entry(session, "Be the change.", category_name="Quotes")
    manager.create_entry(session, "Dentist Monday 9am", category_name="Calendar")
    session.commit()
    quote = filing_first.read_first(session, '"The best time to plant a tree was 20 years ago."')
    event = filing_first.read_first(session, "Dentist Thursday 3pm")
    assert (quote.name, event.name) == ("Quotes", "Calendar")
    assert event.why == "It reads as an event note, which you keep in Calendar."


def test_a_verb_and_a_price_a_night_are_not_words_of_the_note():
    """L-general-1001: "book the ryokan" is booking, "250 a night" is a price; neither says what the note is about."""
    assert lexical_filing.tokens("Kyoto: book the ryokan before March. Budget 250 a night.") == ["kyoto", "ryokan", "budget"]
    assert lexical_filing.tokens("Book a table for six") == ["table"]
    assert "book" in lexical_filing.tokens("Finished the book of poems") and "book" in lexical_filing.tokens("Book club on Thursday")
    assert "night" in lexical_filing.tokens("Slept badly last night") and "night" in lexical_filing.tokens("Night shift rostered")
