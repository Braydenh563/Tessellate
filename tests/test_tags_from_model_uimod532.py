"""Faults a real 3B's tags showed in Tidy's review (L-ui-modernisation-532)."""

from __future__ import annotations

from tessellate.ai import librarian
from tessellate.entry import link_wording, tidy


def test_a_tag_of_short_words_the_note_says_fits():
    words = link_wording.fit_words("Flu jab done at the pharmacy.")
    assert tidy.tag_fit("flu-jab", words, peers_with=0, peers=10) == 1.0
    assert tidy.tag_fit("vet", words, peers_with=0, peers=10) == 0.0


def test_a_short_word_the_note_lacks_still_counts_against_a_longer_tag():
    assert "pharmacy" in link_wording.tokens("Flu jab done at the pharmacy.")
    assert tidy.tag_fit("arm ache", link_wording.fit_words("Flu jab done."), peers_with=0, peers=10) == 0.0


class _Model:
    def utility_model(self):
        return "m"


class _Says:
    def __init__(self, reply):
        self.reply = reply

    def chat(self, model, messages, mode=None):
        return {"content": self.reply}


def test_a_sentence_is_not_a_tag():
    said = _Says("booked dentist ask night guard, dentist, new year plans")
    assert librarian.suggest_tags("Booked the dentist.", [], _Model(), said) == ["dentist", "new year plans"]


def test_a_long_tag_the_notebook_already_uses_is_kept():
    said = _Says("things to ask the vet")
    assert librarian.suggest_tags("Vet on Friday.", [], _Model(), said, vocabulary=["Things to ask the vet"]) == ["things to ask the vet"]
