"""Re-evaluate with no model says what the notebook's words found, and never
moves a note on a weaker call than the one that filed it (L-general-607)."""

from __future__ import annotations

from tessellate.ai import janitor, model_errors


def _save(client, content, **extra):
    response = client.post("/entries", json={"content": content, **extra})
    assert response.status_code == 201
    return response.json()


def _reeval(client, entry_id):
    response = client.post(f"/entries/{entry_id}/reevaluate")
    assert response.status_code == 200
    return response.json()


def test_an_abstaining_words_filer_is_not_blamed_on_the_model(client):
    entry = _save(client, "zxqv plorb wend")
    body = _reeval(client, entry["id"])
    assert body["line"] != model_errors.NO_MODEL_LINE
    assert body["line"].startswith("Not sure enough to file it")
    assert body["outcome"] == "nothing"


def test_the_line_names_the_closest_categories_when_there_are_some(client, monkeypatch):
    from tessellate.ai import lexical_filing

    entry = _save(client, "golf practice after the office meeting")
    call = lexical_filing.FilingCall(None, "A close call.", [("Work", "It says Work."), ("Hobbies", "golf")])
    monkeypatch.setattr(lexical_filing, "filing_call", lambda *a, **k: call)
    body = _reeval(client, entry["id"])
    assert body["line"] == "Not sure enough to file it. Closest: Work and Hobbies."


def test_a_filing_step_that_failed_still_says_no_model(client, monkeypatch):
    def boom(*a, **k):
        raise ConnectionError("down")

    entry = _save(client, "zxqv plorb wend")
    monkeypatch.setattr(janitor, "categorise", boom)
    body = _reeval(client, entry["id"])
    assert body["line"] == model_errors.NO_MODEL_LINE
    assert body["outcome"] == "no_model"


def _filed(entry_id, category, confidence, state):
    from tessellate.core import deps
    from tessellate.core.database import Entry
    from tessellate.entry import manager

    with deps.get_db().session() as session:
        entry = session.get(Entry, entry_id)
        manager.record_filing(session, entry, category, by="test")
        entry.ai_confidence = confidence
        entry.filing_state = state
        entry.user_filed = False
        session.commit()


def test_a_weaker_words_call_does_not_move_a_filed_note(client, app_state, monkeypatch):
    entry = _save(client, "Putting drill: gate drill from 3 feet")
    _filed(entry["id"], "Hobbies", 82, "words")
    monkeypatch.setattr(janitor, "categorise", lambda *a, **k: ("Home", 77, "words"))
    body = _reeval(client, entry["id"])
    assert body["recategorised_to"] is None
    assert body["entry"]["category"] == "Hobbies"
    assert body["entry"]["ai_confidence"] == 82


def test_a_stronger_words_call_moves_it(client, app_state, monkeypatch):
    entry = _save(client, "Putting drill: gate drill from 3 feet")
    _filed(entry["id"], "Home", 60, "words")
    monkeypatch.setattr(janitor, "categorise", lambda *a, **k: ("Hobbies", 77, "words"))
    body = _reeval(client, entry["id"])
    assert body["recategorised_to"] == "Hobbies"


def test_the_model_still_overrules_a_words_filing(client, app_state, monkeypatch):
    entry = _save(client, "Putting drill: gate drill from 3 feet")
    _filed(entry["id"], "Home", 90, "words")
    monkeypatch.setattr(janitor, "categorise", lambda *a, **k: ("Hobbies", 70, "llm"))
    body = _reeval(client, entry["id"])
    assert body["recategorised_to"] == "Hobbies"


def test_an_unfiled_note_is_filed_whatever_its_old_score(client, app_state, monkeypatch):
    entry = _save(client, "zxqv plorb wend")
    monkeypatch.setattr(janitor, "categorise", lambda *a, **k: ("Hobbies", 40, "words"))
    body = _reeval(client, entry["id"])
    assert body["recategorised_to"] == "Hobbies"
