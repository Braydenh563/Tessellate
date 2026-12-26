"""A reopened Ask turn says whether the app or the notes answered it (L-chat-7910)."""

from tessellate.entry import manager


def test_an_app_answer_is_saved_as_the_apps(client, session):
    manager.create_entry(session, "# Sourdough\n\nBake the sourdough at 230C.")
    session.commit()
    for question in ("how do I restore a deleted note?", "what temperature is the sourdough?"):
        with client.stream("POST", "/chat/stream", json={"question": question, "history": [], "notes_only": True}) as said:
            said.read()
    modes = {t["question"]: (t["search_mode"], t["result_count"]) for t in client.get("/ask-history").json()["turns"]}
    assert modes["how do I restore a deleted note?"] == ("app", 0)
    assert modes["what temperature is the sourdough?"][0] != "app"
