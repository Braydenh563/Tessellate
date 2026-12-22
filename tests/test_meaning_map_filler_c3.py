"""Audit c3: notes that share a sentence gave the Map of meaning three groups all named
"attention, need, thinking": words most of the notebook says set no group apart."""

from tessellate.api.meaning_map import _name


def test_words_the_whole_notebook_says_do_not_name_a_group() -> None:
    shared = {"attention", "weekend"}
    bags = [shared | {"tomato"} for _ in range(4)] + [shared | {"billing"} for _ in range(4)]
    df = {"attention": 8, "weekend": 8, "tomato": 4, "billing": 4}
    assert _name([0, 1, 2, 3], bags, df) == "tomato"
    assert _name([4, 5, 6, 7], bags, df) == "billing"


def test_a_common_word_one_group_holds_still_names_it() -> None:
    bags = [{"garden"}] * 6 + [{"code"}] * 4
    assert _name([0, 1, 2, 3, 4, 5], bags, {"garden": 6, "code": 4}) == "garden"
