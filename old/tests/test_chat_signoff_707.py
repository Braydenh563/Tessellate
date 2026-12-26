"""A thanks or sign-off is answered as one (L-chat-707, the owner 2026-12-16).

"ok cool ty" after "when did I run into that uni friendf of a friend?" got
"There's likely more on “run into that uni friendf of a friend” in your
notes.": the thanks was read as a prompt for more, with the typo quoted back.
"""

from __future__ import annotations

import pytest

from tessellate.ai import composer_smalltalk, intent

ASKED = "when did I run into that uni friendf of a friend?"


@pytest.mark.parametrize("message", ["ok cool ty", "ty", "thx", "cheers", "thanks", "cool thanks", "nice one cheers", "ok thx", "nice ty"])
@pytest.mark.parametrize("voice", ["natural", "professional"])
def test_a_thanks_is_a_sign_off_and_never_offers_the_last_subject_back(message, voice):
    assert intent.classify(message) == intent.SMALLTALK
    assert composer_smalltalk.social_kind(message) == "thanks"
    reply = composer_smalltalk.social(message, last_question=ASKED, voice=voice, seed="s")
    assert "“" not in reply and "friendf" not in reply
    assert reply in composer_smalltalk.social_surfaces("thanks", voice == "professional")


@pytest.mark.parametrize("message", ["ok", "cool", "nice", "ok cool", "ok nice", "cool nice"])
def test_an_acknowledgement_never_quotes_a_misspelt_subject_back(message):
    assert intent.classify(message) == intent.SMALLTALK
    reply = composer_smalltalk.social(message, last_question=ASKED, seed="s")
    assert "friendf" not in reply and "“" not in reply


def test_an_acknowledgement_still_offers_a_cleanly_spelt_subject():
    assert "“sync rewrite”" in composer_smalltalk.social("ok", last_question="What is the latest on the sync rewrite?")
