"""A missing field reads as English, singular or plural (L-general-150).

`POST /models/bench` with no `models` said "The models is missing."."""

from tessellate.core.validation_copy import sentence


def test_the_bench_list_is_named_by_its_label():
    assert sentence("missing", "models") == "The model list is missing."


def test_a_plural_field_takes_are_and_a_singular_is():
    assert sentence("missing", "tags") == "The tags are missing."
    assert sentence("missing", "package") == "The package is missing."
    assert sentence("missing", "address") == "The address is missing."
