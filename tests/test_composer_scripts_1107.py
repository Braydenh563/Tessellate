"""L-chat-1107 slice 1: scripted multi-turn conversations on the seeded notebook, model off.

Each script is a list of (ask, spans): every span must appear in the answer's first line
(or, for "none", the answer is one short line). A turn sees the turns before it as history.
"""

from __future__ import annotations

import json

import pytest

from tests import _ask_set
from tests._clock import pin_clock

SCRIPTS = {
    "follow-ups on rent": [("how much is my rent", ["320"]), ("who do I pay", ["Ray White"]), ("when does the lease end", ["30 June"])],
    "follow-ups on the concert": [("when is the concert", ["27 March"]), ("where is it", ["Enmore"]), ("who am I going with", ["Tom"])],
    "vague ask then slot": [("what is the wifi password", ["plumtree42"]), ("and the bike lock code", ["4821"])],
    "sign-off": [("when is the concert", ["27 March"]), ("thanks", []), ("where is it", ["Enmore"])],
    "correction": [("which is cheaper, netflix or icloud", ["iCloud"]), ("no, I meant netflix or spotify", ["Spotify"])],
}


@pytest.mark.parametrize("name", sorted(SCRIPTS))
def test_script(client, session, monkeypatch, name):
    from tessellate.entry import manager

    pin_clock(monkeypatch, _ask_set.NOW)
    for note in _ask_set.NOTES:
        manager.create_entry(session, note)
    session.commit()
    history: list[dict] = []
    for ask, spans in SCRIPTS[name]:
        got = _ask_set._ask(client, ask, history[-4:])  # noqa: SLF001
        history.append({"question": ask, "answer": got["text"], **({"frame": got["frame"]} if got["frame"] else {})})
        lead = _ask_set.lead(got["text"]).lower()
        assert got["text"].strip(), f"{ask!r} got no answer"
        for span in spans:
            assert span.lower() in lead, f"{name}: {ask!r} -> {lead!r}, wanted {span!r}"
