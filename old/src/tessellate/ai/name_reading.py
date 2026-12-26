"""Whether a note says a category's name, the note's words read once.

The filer asks this of every category for every save. It used to walk all the note's words again for each name, and
read the whole note for its topics again for each of those words: a 20 KB note took 11.9 s to save and a 5 KB one 1 s
(audit 1222 a3). The words are indexed once here, so a name meets only the few words that could say it.
"""

from __future__ import annotations

from functools import cached_property

from tessellate.ai import related_terms
from tessellate.ai.tag_stem import stem
from tessellate.core import text_memo


class NoteWords:
    """One note's words, indexed for the questions a category's name asks of them."""

    def __init__(self, words: tuple[str, ...]) -> None:
        self.words = words
        self._other_topics: dict[str, bool] = {}

    @cached_property
    def stems(self) -> frozenset[str]:
        return frozenset(stem(word) for word in dict.fromkeys(self.words))

    @cached_property
    def _by_letter(self) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for word in dict.fromkeys(self.words):
            if len(word) >= 4:
                out.setdefault(word[0], []).append(word)
        return out

    @cached_property
    def _by_near_form(self) -> dict[str, list[str]]:
        """The note's words by the forms of what each one names."""
        out: dict[str, list[str]] = {}
        for word in dict.fromkeys(self.words):
            if len(word) >= 4:
                for form in related_terms.nearest_forms(word):
                    out.setdefault(form, []).append(word)
        return out

    @cached_property
    def _phrases(self) -> list[set[str]]:
        """Each pack phrase the note says, as the words in it."""
        from tessellate.ai import taxonomy

        return [set(phrase.split()) for said in taxonomy.topic_hits(" ".join(self.words)).values() for phrase in said]

    def _about_else(self, word: str) -> bool:
        """The note's words without `word` name a pack topic: "holiday fund" and "standing order" are Money's,
        so "holiday" there is not the Travel category's word. A phrase without the word settles it; the note is
        read again only when every phrase holds the word or it says none."""
        from tessellate.ai import taxonomy

        if word not in self._other_topics:
            own = set(related_terms.forms(word))
            found = any(not own & phrase for phrase in self._phrases)
            self._other_topics[word] = found or any(taxonomy.topic_hits(" ".join(w for w in self.words if w != word)).values())
        return self._other_topics[word]

    def slips_to(self, name_word: str) -> bool:
        """A word of the note is a slip of this name word ("runing" is "running", the app-words fold), L-general-187.
        So is a word that names what the name names, only its two nearest and never a topic's term (L-general-431):
        the held-out notes filed 31 of 48 before."""
        from tessellate.ai import meaning

        own = {stem(name_word), name_word}
        #: A fold keeps the first letter or swaps the first two (`meaning.fold_typo`).
        alike = [w for letter in dict.fromkeys(name_word[:2]) for w in self._by_letter.get(letter, ())]
        if any(w not in own and meaning.fold_typo(w, {name_word}) == name_word for w in alike):
            return True
        near = dict.fromkeys(w for form in own for w in self._by_near_form.get(form, ()))
        return any(w not in own and not self._about_else(w) for w in near)


@text_memo.lru(4)
def _note(words: tuple[str, ...]) -> NoteWords:
    return NoteWords(words)


def said(name_words: tuple[str, ...], wanted) -> bool:  # noqa: ANN001
    """Every word of a category's name is in the note, as written or folded the
    way tags fold ("running" for Run, "stats" for Statistics, "uni" for University)."""
    if not name_words:
        return False
    note = _note(tuple(wanted))
    if all(stem(word) in note.stems for word in name_words):
        return True
    #: A one-word name also reads a slip; a longer name needs every word said ("garden shed" is not "garden party").
    return len(name_words) == 1 and note.slips_to(name_words[0])
