"""L-documents-7910: the code panel's question box has a way on to the app's help, without taking over a code question."""

from __future__ import annotations


def _ask(client, question: str, code: str = "def total(xs):\n    return sum(xs)\n") -> dict:
    doc = client.post("/documents", json={"title": "sums.py", "content": code, "file_type": "py"}).json()
    body = {"action": "ask", "code": code, "question": question}
    return client.post(f"/documents/{doc['id']}/code-assist", json=body).json()


def test_a_question_about_the_app_carries_the_apps_help_and_a_way_there(client) -> None:
    app = _ask(client, "how do I change the theme")["app"]
    assert app["offer"]["surface"].startswith("settings:")
    #: Chat's shape: the label is a line of the text, which the page turns into the button.
    assert app["offer"]["label"] in app["text"].split("\n\n")


def test_a_question_about_the_code_is_left_alone(client) -> None:
    assert "app" not in _ask(client, "how do I reverse a list")
    assert "app" not in _ask(client, "how do I export this")
    assert "app" not in _ask(client, "how do I change the theme", code="def change(theme):\n    return theme\n")
