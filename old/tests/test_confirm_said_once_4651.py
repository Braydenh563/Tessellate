"""A card that waits for Confirm says once that nothing has changed yet (L-general-4651): its notice does, so no line
above it may. One of the six ways to end the sentence said it again, and so did the line for `propose_act`."""

from __future__ import annotations

from tessellate.ai import commands, tool_say
from tessellate.ai import persona_vary_parts as parts


def test_no_line_above_the_card_says_what_its_notice_says():
    assert commands.CONFIRM_NOTICE.startswith("Nothing changes until")
    said = [line for line in (*parts.CONFIRM_HEADS, *parts.CONFIRM_TAILS) if "nothing changes" in line.lower()]
    said += [part for part in tool_say._propose({"line": "Turn off the screensaver"}, {}) if "nothing changes" in part.lower()]
    assert said == []
