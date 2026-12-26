"""The sensitive hold has a way out the person owns (L-general-599): whole categories never filed
themselves, the status said the topic in one field and null in another, and a birthday was held."""

from __future__ import annotations

import pytest

from tessellate.ai import lexical_filing, sensitive_rules
from tessellate.core import deps
from tessellate.entry import manager, service


@pytest.fixture
def notebook(session):
    for text in ("Gym session legs", "Physio exercises for the knee", "Run 5k in the park"):
        manager.create_entry(session, text, category_name="Health & Fitness")
    for text in ("Budget for March", "Bank statement check"):
        manager.create_entry(session, text, category_name="Money")
    session.commit()
    return session


def _by_hand(session, text, category):
    entry = manager.create_entry(session, text, category_name=category)
    entry.user_filed = True
    session.commit()
    return entry


def _waiting(session, text):
    entry = manager.create_entry(session, text)
    entry.filing_state = "done"
    session.commit()
    return entry


def test_a_held_note_names_its_topic_and_the_setting(notebook):
    status = service.filing_status(notebook, _waiting(notebook, "Dentist appointment 3 March"))
    assert status["held_sensitive"]["topic"] == "Health"
    assert status["held_sensitive"]["offer"] is None
    assert sensitive_rules.SETTING in status["waits_why"]


def test_two_hand_filings_of_a_topic_earn_the_offer(notebook):
    _by_hand(notebook, "Dentist check up booked", "Health & Fitness")
    status = service.filing_status(notebook, _waiting(notebook, "Dentist appointment 3 March"))
    assert status["held_sensitive"]["offer"] is None, "one hand filing is not yet a habit"
    _by_hand(notebook, "GP appointment Tuesday", "Health & Fitness")
    status = service.filing_status(notebook, _waiting(notebook, "Dentist appointment 9 June"))
    assert status["held_sensitive"]["offer"] == "Health & Fitness"


def test_a_standing_rule_lets_that_topic_file_itself_and_no_other(notebook, monkeypatch):
    text = "Dentist appointment 3 March"
    assert lexical_filing.filing_call(notebook, text).held == "Health"
    kept = {sensitive_rules.PREF: {"Health": "Health & Fitness"}}
    config = deps.get_config()
    monkeypatch.setattr(config, "get_preference", lambda key, default=None: kept.get(key, default))
    call = lexical_filing.filing_call(notebook, text)
    assert call.category == "Health & Fitness" and call.held is None
    assert lexical_filing.holds_sensitive(text, "Health & Fitness") is None
    assert lexical_filing.holds_sensitive(text, "Money") == "Health", "the rule names one category"
    assert lexical_filing.filing_call(notebook, "Tax return: gather the P60").held, "money still waits"
    assert sensitive_rules.offer(notebook, "Health") is None, "a topic with a rule is not offered again"


def test_a_birthday_is_not_a_sensitive_note(notebook):
    assert lexical_filing.sensitive_subject("Mum's birthday 12 May, she wants the blue scarf") is None
    assert lexical_filing.sensitive_subject("Dentist appointment 3 March") == "Health"


def test_the_rule_round_trips_through_preferences(client):
    saved = client.put("/preferences", json={"sensitive_filing": {"Health": "Health & Fitness"}})
    assert saved.status_code == 200, saved.text
    read = client.get("/preferences").json()
    assert read["sensitive_filing"] == {"Health": "Health & Fitness"}
