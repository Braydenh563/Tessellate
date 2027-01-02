"""A counted answer over `/chat` with no model keeps the mode "stats" and no no-model lead.

CI 156593333863 (the frozen smoke): the ranked rows beside a count turned its mode to "named",
and the composed route put "The AI is not running" over an answer that needs no model."""


def test_a_counted_answer_is_stats_without_a_model_lead(client):
    client.post("/entries", json={"content": "Packaging smoke note about zebras", "tags": ["smoke"]})
    answer = client.post("/chat", json={"question": "what are my most common tags"}).json()
    assert answer["search_mode"] == "stats", answer
    #: One reader of the notebook's tables since L-chat-3660, which says it in a sentence.
    assert answer["ai_response"].startswith(("Your most used tag is [**smoke**]", "You have one tag: [**smoke**]")), answer["ai_response"]
