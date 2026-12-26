"""L-general-181: the person's own vocabulary is safe from every typo fold.

The anything eval (2026-12-07) measured 3 of 10 of the notebook's own words
rewritten: "rest" read as "reset" (the app's words), "bunnings" as
"binnings" (the speller), "signup" as "sign". And "recipt" was corrected to
"recipe" (a note's word) while the till receipt's own caption says "receipt".
A word the notebook holds in a title, a tag, a file's reading, a category or
an entity is the person's, never a slip; a word of the language is never
folded into an app word; and a typo is read towards the nearest word the
notebook holds, files included."""

from __future__ import annotations

import pytest

from tessellate.ai import meaning, own_words, question_noise, spelling
from tests._clock import SUITE_NOW, pin_clock

#: The anything eval's ten own words: a title word, a shop's name in a
#: receipt's reading, a product word, place names, a novel, a person.
OWN = ["rest", "bunnings", "signup", "harbor", "kyoto", "piranesi", "fushimi", "inari", "gion", "priya"]


@pytest.fixture()
def notebook(session, monkeypatch):
    from tessellate.core.database import Category, Entity, MediaUpload
    from tessellate.entry import manager

    pin_clock(monkeypatch, SUITE_NOW)
    manager.create_entry(session, "Signup flow: three screens, then the welcome mail", tags=["harbor"])
    manager.create_entry(session, "Kyoto ideas: Fushimi Inari at first light, Gion after dark", tags=["japan"])
    manager.create_entry(session, "Banana bread recipe with walnuts", tags=[])
    manager.create_entry(session, "Rest days matter", tags=[])
    session.add(MediaUpload(filename="r-01.jpg", original_name="receipt.jpg", caption="a till receipt", ocr_text="BUNNINGS total 84.50"))
    session.add(Category(name="Piranesi"))
    session.add(Entity(name="Priya"))
    session.commit()
    own_words.clear()
    yield
    own_words.clear()


def test_the_notebook_words_are_protected(session, notebook):
    from tessellate.search import own_vocabulary

    held = own_vocabulary.protected(session)
    assert {"signup", "harbor", "kyoto", "fushimi", "inari", "gion", "bunnings", "receipt", "piranesi", "priya"} <= held


def test_a_private_note_lends_no_word_to_the_corrector(session, notebook):
    from tessellate.entry import manager
    from tessellate.search import own_vocabulary

    entry = manager.create_entry(session, "Zanzibarquest secret plan", tags=[])
    entry.is_private = True
    session.commit()
    assert "zanzibarquest" not in own_vocabulary.indexed(session)


def test_no_own_word_is_rewritten(session, notebook):
    from tessellate.search import own_vocabulary, search_manager

    own_vocabulary.protected(session)
    rewritten = []
    for word in OWN:
        folded = meaning.alts(word)
        if folded and folded[0][0] != word:
            rewritten.append(("meaning", word, folded[0][0]))
        if spelling.fix(word, distance=question_noise.distance) is not None:
            rewritten.append(("spelling", word))
        if search_manager._corrected_terms(session, [word]) != [word]:
            rewritten.append(("search", word))
    assert rewritten == []


def test_a_word_of_the_language_is_never_folded_into_an_app_word():
    assert meaning.fold_typo("rest", {"reset", "forget"}) is None
    #: A slip still folds.
    assert meaning.fold_typo("resett", {"reset", "forget"}) == "reset"


def test_a_typo_reads_towards_the_nearest_word_the_notebook_holds(session, notebook):
    from tessellate.search import search_manager

    assert search_manager._corrected_terms(session, ["recipt"]) == ["receipt"]


def test_the_protected_list_is_read_once_per_change(session, notebook):
    from tessellate.entry import manager
    from tessellate.search import own_vocabulary

    first = own_vocabulary.protected(session)
    assert own_vocabulary.protected(session) is first
    manager.create_entry(session, "Quokka sighting on the island", tags=[])
    session.commit()
    assert "quokka" in own_vocabulary.protected(session)


def test_a_renamed_category_is_read_again(session, notebook):
    from tessellate.core.database import Category
    from tessellate.search import own_vocabulary

    row = Category(name="Birdlife")
    session.add(row)
    session.commit()
    assert "birdlife" in own_vocabulary.protected(session)
    row.name = "Wombats"
    session.commit()
    assert "wombats" in own_vocabulary.protected(session)
    assert "birdlife" not in own_vocabulary.protected(session)
