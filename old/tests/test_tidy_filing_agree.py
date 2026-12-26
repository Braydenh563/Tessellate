"""Tidy and a note's own filing status read one function, so they offer the same categories (L-general-618)."""

from __future__ import annotations

from tessellate.entry import manager, service, tidy


def _notebook(session):
    for text in ("Sprint planning with the team", "Quarterly review at the office", "Work deadline for the report"):
        manager.create_entry(session, text, category_name="Work")
    for text in ("Golf swing drills", "Nine holes on Sunday", "Golf clubs need new grips"):
        manager.create_entry(session, text, category_name="Hobbies")
    session.commit()


def test_tidy_offers_what_the_filing_status_offers(session, app_state):
    _notebook(session)
    note = manager.create_entry(session, "Played nine holes after work with the team", category_name=manager.UNCATEGORISED)
    session.commit()
    status = service.filing_status(session, note)
    assert status["category"] == manager.UNCATEGORISED and status["suggestions"], status
    row = next(r for r in tidy.rows(session, "uncategorised") if r["id"] == f"note:{note.id}")
    assert "No clear match" not in row["detail"]
    if row["selectable"]:
        assert row["change"] == f"Move to {status['suggestions'][0]}"


def test_a_close_call_lists_the_status_choices_unticked(session, app_state, monkeypatch):
    from tessellate.ai import filing_decision, lexical_filing

    _notebook(session)
    note = manager.create_entry(session, "Played nine holes after work with the team", category_name=manager.UNCATEGORISED)
    session.commit()
    close = [filing_decision.Candidate("Work", 1.0, ["work"], {}, 3, False), filing_decision.Candidate("Hobbies", 0.95, ["holes"], {}, 3, False)]
    monkeypatch.setattr(lexical_filing, "decide", lambda *a, **k: filing_decision.Decision(close, None))
    status = service.filing_status(session, note)
    assert status["suggestions"][:2] == ["Work", "Hobbies"]
    row = next(r for r in tidy.rows(session, "uncategorised") if r["id"] == f"note:{note.id}")
    assert row["selectable"] is False
    assert row["change"] == "File it by hand: Work or Hobbies"
    assert row["detail"] == status["waits_why"] == "A close call between Work and Hobbies, so it waits for you to choose."


def test_a_note_with_no_matching_words_still_says_so(session, app_state):
    _notebook(session)
    note = manager.create_entry(session, "zzz qqq", category_name=manager.UNCATEGORISED)
    session.commit()
    row = next(r for r in tidy.rows(session, "uncategorised") if r["id"] == f"note:{note.id}")
    assert row["detail"] == "No clear match in your other notes" and row["change"] == "File it by hand"
    assert row["selectable"] is False
