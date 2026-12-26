"""Blind A and B model comparison (L-chat-822): two models answer one prompt, names hidden until a vote."""

from __future__ import annotations


def _two(fake_ollama):
    fake_ollama.installed = [{"name": "alpha", "size": 1}, {"name": "beta", "size": 1}]


def test_a_round_hides_the_names_until_the_vote_reveals_them(ai_client, fake_ollama):
    _two(fake_ollama)
    made = ai_client.get("/models/blind/round", params={"prompt": "Name a river.", "a": "alpha", "b": "beta"})
    assert made.status_code == 200, made.text
    body = made.json()
    assert set(body) == {"round", "a", "b"} and "alpha" not in str(body) and "beta" not in str(body)
    assert sorted(fake_ollama.chat_models[-2:]) == ["alpha", "beta"]
    voted = ai_client.post(f"/models/blind/round/{body['round']}/vote", json={"choice": "a"})
    assert voted.status_code == 200
    assert {voted.json()["a_model"], voted.json()["b_model"]} == {"alpha", "beta"}


def test_the_votes_add_up_per_model_and_a_round_votes_once(ai_client, fake_ollama):
    _two(fake_ollama)
    made = ai_client.get("/models/blind/round", params={"prompt": "Hello", "a": "alpha", "b": "beta"}).json()
    first = ai_client.post(f"/models/blind/round/{made['round']}/vote", json={"choice": "a"}).json()
    again = ai_client.post(f"/models/blind/round/{made['round']}/vote", json={"choice": "b"})
    tally = ai_client.get("/models/blind/tally").json()["models"]
    rows = {row["model"]: row for row in tally}
    assert again.status_code == 404
    assert rows[first["a_model"]]["wins"] == 1 and rows[first["b_model"]]["losses"] == 1


def test_a_tie_counts_for_both_and_a_bad_choice_is_refused(ai_client, fake_ollama):
    _two(fake_ollama)
    made = ai_client.get("/models/blind/round", params={"prompt": "Hello", "a": "alpha", "b": "beta"}).json()
    bad = ai_client.post(f"/models/blind/round/{made['round']}/vote", json={"choice": "c"})
    ai_client.post(f"/models/blind/round/{made['round']}/vote", json={"choice": "tie"})
    rows = {row["model"]: row for row in ai_client.get("/models/blind/tally").json()["models"]}
    assert bad.status_code == 422 and rows["alpha"]["ties"] == 1 and rows["beta"]["ties"] == 1


def test_each_column_has_its_own_note_to_the_model(ai_client, fake_ollama):
    _two(fake_ollama)
    ai_client.get("/models/blind/round", params={"prompt": "Hi", "a": "alpha", "b": "beta", "note_a": "Answer in one word."})
    systems = [m[0]["content"] for m in fake_ollama.chat_calls[-2:] if m and m[0]["role"] == "system"]
    assert any("one word" in s for s in systems) and len(systems) == 1


def test_an_unknown_model_or_a_stopped_server_is_refused(ai_client, fake_ollama):
    _two(fake_ollama)
    missing = ai_client.get("/models/blind/round", params={"prompt": "Hi", "a": "alpha", "b": "nope"})
    assert missing.status_code == 400


def test_sample_prompts_come_in_groups(ai_client):
    groups = ai_client.get("/models/blind/prompts").json()["groups"]
    assert len(groups) >= 3 and all(g["name"] and g["prompts"] for g in groups)


def test_a_vote_can_be_taken_back_and_put_back(ai_client, fake_ollama):
    _two(fake_ollama)
    made = ai_client.get("/models/blind/round", params={"prompt": "Hello", "a": "alpha", "b": "beta"}).json()
    cast = ai_client.post(f"/models/blind/round/{made['round']}/vote", json={"choice": "a"}).json()
    gone = ai_client.delete(f"/models/blind/votes/{cast['id']}").json()
    empty = ai_client.get("/models/blind/tally").json()["votes"]
    ai_client.post("/models/blind/votes", json=cast)
    ai_client.post("/models/blind/votes", json=cast)
    back = ai_client.get("/models/blind/tally").json()["votes"]
    assert gone["removed"] == 1 and empty == 0 and back == 1


def test_each_column_answers_at_its_own_length(ai_client, fake_ollama, monkeypatch):
    """L-chat-3669: the app's own length choices, one per column."""
    from tessellate.ai import presets

    _two(fake_ollama)
    modes, real = {}, fake_ollama.chat
    monkeypatch.setattr(fake_ollama, "chat", lambda model, messages, mode=None: (modes.update({model: mode}), real(model, messages, mode=mode))[1])
    made = ai_client.get("/models/blind/round", params={"prompt": "Hi", "a": "alpha", "b": "beta", "mode_a": "quick", "mode_b": "detailed"})
    assert made.status_code == 200, made.text
    assert modes == {"alpha": "quick", "beta": "detailed"}
    offered = ai_client.get("/models/blind/prompts").json()
    assert offered["modes"] == [{"id": m.id, "label": m.label} for m in presets.MODES.values()]
    assert offered["mode"] == presets.DEFAULT_MODE
