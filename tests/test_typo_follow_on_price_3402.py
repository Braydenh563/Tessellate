"""L-chat-3402: a price asked as a follow-on was denied though the note reads "It costs 320"."""

import pytest

from tests import _typo_lines as typo


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    made, _, close = typo.notebook(tmp_path_factory.mktemp("price"))
    yield made
    close()


@pytest.mark.parametrize("then", ["how much does it cost", "what does it cost", "what did it cost"])
def test_a_price_written_with_no_currency_is_found(client, then):
    assert "320" in typo.ask(client, then, "when is the car service")["text"]
