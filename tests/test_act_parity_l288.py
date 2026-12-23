"""Source text: the open gaps are rows in LEDGER.md and HISTORY.md, so the check is that each unmapped write tool is named there.

Chat acts over the notebook, the audit (L-chat-288, CHAT_PLAN decision 75).

`act_registry.TOOL_ACTS` names, for every agent tool that writes, the acts
that do the same from words (the composer's, which the agent's
`propose_act` runs too), or the LEDGER row that builds the missing one. A
new write tool, or an act renamed, fails here until the map says how Chat
reaches it."""
from __future__ import annotations

import re
from pathlib import Path

from scripts import by_month
from tessellate.ai import act_registry
from tessellate.ai.tools import WRITE_TOOLS

LEDGER = Path(__file__).resolve().parents[1] / "docs" / "roadmap" / "LEDGER.md"


def test_every_write_tool_is_mapped():
    assert set(WRITE_TOOLS) == set(act_registry.TOOL_ACTS), set(WRITE_TOOLS) ^ set(act_registry.TOOL_ACTS)


def test_every_mapped_act_exists():
    named = {i for v in act_registry.TOOL_ACTS.values() if isinstance(v, tuple) for i in v}
    assert named <= set(act_registry.ACTS), named - set(act_registry.ACTS)


def test_every_gap_has_an_open_row():
    """Reads the LEDGER because a gap is only owned while its row exists."""
    text = LEDGER.read_text(encoding="utf-8") + by_month.whole(by_month.HISTORY)
    gaps = [v for v in [*act_registry.TOOL_ACTS.values(), *act_registry.FEATURE_GAPS.values()] if isinstance(v, str) and v != "agent"]
    # The audit's last gaps (L-chat-298, L-chat-290) are built: no gap is left to name, so the guard
    # against a vacuous pass is that every write tool then maps to acts or the agent, nothing else.
    if not gaps:
        assert all(isinstance(v, tuple) or v == "agent" for v in act_registry.TOOL_ACTS.values())
    for row in gaps:
        assert re.search(rf"\*\*{re.escape(row)}\*\*", text), row
