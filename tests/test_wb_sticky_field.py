"""A board sticky note is `data.sticky: true`; a map topic's sticky note is `data.sticky: "words"`.

L-mindmap-46 added the topic's string field under the same name later in `WhiteboardObjectData`, which
replaced the object's bool one, so every new sticky (click, Enter, paste) was refused with a 422 on
`data.sticky` (w34-whiteboard-place sweep, L-ui-modernisation-643). Both shapes must validate.
"""
import pytest
from pydantic import ValidationError

from tessellate.core.board_model import WhiteboardObjectData


def test_a_boards_sticky_flag_is_accepted():
    assert WhiteboardObjectData(sticky=True).sticky is True


def test_a_topics_sticky_words_are_accepted_and_kept():
    assert WhiteboardObjectData(sticky="ask Sam first").sticky == "ask Sam first"


def test_a_topics_sticky_words_stay_bounded():
    with pytest.raises(ValidationError):
        WhiteboardObjectData(sticky="x" * 201)
