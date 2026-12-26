"""Named-route tests: the blind vote, llama-server start, and review restore (each with its refusal)."""

from __future__ import annotations

from tessellate.ai import llama_server
from tests.test_llama_server_873 import _pin, served  # noqa: F401  (a local release server and a scratch engine folder)


def test_a_vote_reveals_the_models_and_a_bad_token_is_refused(ai_client, fake_ollama):
    fake_ollama.installed = [{"name": "alpha", "size": 1}, {"name": "beta", "size": 1}]
    made = ai_client.get("/models/blind/round", params={"prompt": "Name a river.", "a": "alpha", "b": "beta"}).json()
    token = made["round"]
    voted = ai_client.post(f"/models/blind/round/{token}/vote", json={"choice": "tie"})
    assert voted.status_code == 200 and {voted.json()["a_model"], voted.json()["b_model"]} == {"alpha", "beta"}
    stale = "not-a-round"
    reply = ai_client.post(f"/models/blind/round/{stale}/vote", json={"choice": "a"})
    assert reply.status_code == 404


def test_start_refuses_until_downloaded_then_runs_a_model_file(ai_client, served, tmp_path):  # noqa: F811
    blob, url, _ = served
    early = ai_client.post("/models/llama-server/start", json={"model_path": str(tmp_path / "m.gguf")})
    assert early.status_code == 409 and "not downloaded" in early.json()["detail"]
    _pin(url, blob)
    reply = ai_client.post("/models/llama-server/download")
    assert reply.json()["downloaded"] is True
    relative = ai_client.post("/models/llama-server/start", json={"model_path": "m.gguf"})
    assert relative.status_code == 409 and ".gguf" in relative.json()["detail"]
    model = tmp_path / "m.gguf"
    model.write_bytes(b"GGUF")
    up = ai_client.post("/models/llama-server/start", json={"model_path": str(model)})
    assert up.status_code == 200 and up.json()["running"] is True
    again = ai_client.post("/models/llama-server/start", json={"model_path": str(model)})
    assert again.status_code == 409 and "already running" in again.json()["detail"]
    ai_client.post("/models/llama-server/stop")
    assert llama_server.status()["running"] is False


def test_restore_puts_a_graded_card_back_and_an_unknown_card_is_refused(client):
    nid = client.post("/entries", json={"content": "# Cells\n\nMitosis is the division of a cell into two identical cells.\n"}).json()["id"]
    client.post("/review/notes", json={"note_ids": [nid]})
    cards = {c["id"] for c in client.get("/review/queue").json()["cards"]}
    card = min(cards)
    done = client.post(f"/review/{card}/grade", json={"grade": "good"}).json()
    assert card not in {c["id"] for c in client.get("/review/queue").json()["cards"]}
    back = client.post(f"/review/{card}/restore", json=done["before"])
    assert back.status_code == 200 and back.json()["due"].startswith(done["before"]["due"][:19])
    assert {c["id"] for c in client.get("/review/queue").json()["cards"]} == cards
    reply = client.post("/review/999999/restore", json=done["before"])
    assert reply.status_code == 404
