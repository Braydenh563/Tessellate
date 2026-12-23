"""L-general-4805: the Statistics box counts "how often do I write about" the way Chat does."""

from __future__ import annotations

from tessellate.ai import stats_say
from tessellate.entry import manager
from tests import _seed_r9_1109 as sd


def test_how_often_counts_the_notes_titled_or_tagged(client, session, monkeypatch):
    sd.fix_clock(monkeypatch)
    for body in ["# Baking log\n\nBread.", "# Week\n\nDid some baking.", "# Rye\n\nA loaf.\n\n#baking"]:
        manager.create_entry(session, body)
    manager.create_entry(session, "# Loaf\n\nRye.", tags=["baking"])
    session.commit()
    _, said = stats_say.reply("how often do I write about baking", session, sd.NOW, 0)
    assert "titled or tagged baking" in said.text and "2" in said.text, said.text
    _, mentions = stats_say.reply("how many notes mention baking", session, sd.NOW, 0)
    assert "mention" in mentions.text and "titled" not in mentions.text, mentions.text
