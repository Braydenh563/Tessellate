"""A tool result's own timestamps do not make a typed number look taken from the notes (L-general-4881)."""

import json
from types import SimpleNamespace

from tessellate.ai import agent_outbound


def test_a_stamps_digits_are_not_the_notes_words():
    result = {"note": {"content": "train tickets", "created_at": "2027-03-27T09:30:27", "made": "2027-03-27"}}
    state = SimpleNamespace(asked="search the web for cheap train tickets", earlier=[], messages=[{"role": "tool", "content": json.dumps(result)}])
    assert agent_outbound.carried(state, "cheap train tickets, 2026/27, from 9:30") == []
    #: The note's own words still wait for a card.
    state.messages = [{"role": "tool", "content": json.dumps({"content": "part X4929183", "created_at": "2027-03-27"})}]
    assert agent_outbound.carried(state, "X4929183") == ["x4929183"]
