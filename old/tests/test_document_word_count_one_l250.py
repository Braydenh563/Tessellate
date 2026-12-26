"""L-documents-250: the list's word count is the dock's (the editor's prose reading, not raw tokens)."""

from tessellate.core import cjk

BODY = (
    "---\ntitle: x\n---\n# Heading one\n\n- first item\n- [ ] second item\n\n---\n\n"
    "| a | b |\n|---|---|\n| cell | cell |\n\n```py\nprint(1)\n```\n\n"
    "A [link text](https://example.com/page) and ![pic](/media/1.png) and https://example.com/x.\n\n"
    "Some **bold** words %%a remark%% here.\n"
)


def test_prose_count_matches_the_editor_reading():
    # Counted in the browser by documents-prose.js docPlainText.counts on this text.
    assert cjk.prose_word_count(BODY) == 19
    assert cjk.word_count(BODY) > 19


def test_list_and_tools_use_the_prose_count(client):
    made = client.post("/documents", json={"title": "wc", "content": BODY}).json()
    row = next(d for d in client.get("/documents").json() if d["id"] == made["id"])
    assert row["words"] == cjk.prose_word_count(BODY)
