"""Source text: deep audit 1212 AI row 1 (L-chat-524). A one-word question
that is a name the app does not know ("Zotero", "Tesco") was read as the
person calling the assistant by name, and answered "That's me"."""

import pytest

from tessellate.ai import vocative


@pytest.mark.parametrize("text", ["Zotero", "Tesco", "Spotify please", "Murakami", "XSSOUT please"])
def test_a_capitalised_word_standing_bare_is_the_question(text):
    got = vocative.split(text)
    assert got.question == text and not got.names and not got.call


@pytest.mark.parametrize("text", ["brotato", "Bro", "Composer", "hey Zotero", "brotato what is on today"])
def test_a_call_is_still_a_call(text):
    assert vocative.split(text).names
