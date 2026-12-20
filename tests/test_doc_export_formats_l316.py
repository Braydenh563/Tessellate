"""L-documents-316: the plain-text export on the server (the dialog is pinned in test_doc_export_dialog_l316.py)."""

from tessellate.core import docexport

MD = "# Sleep\n\nI **slept** badly, _again_, see [the log](https://x.test/a) and [[Plan]].\n\n- [ ] call\n> a quote\n\n```py\nx = **2**\n```\n![pic](/media/a.png)\n"


def test_plain_text_drops_the_marks_and_keeps_the_words():
    out = docexport.to_plain_text(MD)
    assert "Sleep\n" in out and "#" not in out
    assert "I slept badly, again, see the log (https://x.test/a) and Plan." in out
    assert "[ ] call" in out and "a quote" in out and ">" not in out
    assert "x = **2**" in out  # code is left as typed
    assert "pic" in out and "/media" not in out


def test_plain_text_is_linear_on_hostile_input():
    docexport.to_plain_text("*" * 50000 + "_" * 50000 + "[" * 50000)


def test_the_route_downloads_text_with_the_title_on_top(client):
    made = client.post("/documents", json={"title": "Sleep log", "content": "Some **bold** words.\n"}).json()
    r = client.get(f"/documents/{made['id']}/export.txt")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    assert 'filename="Sleep-log.txt"' in r.headers["content-disposition"]
    assert r.text.startswith("Sleep log\n") and "Some bold words." in r.text


def test_a_code_file_downloads_as_itself(client):
    made = client.post("/documents", json={"title": "a.py", "content": "x = **2**\n", "file_type": "py"}).json()
    assert client.get(f"/documents/{made['id']}/export.txt").text == "x = **2**\n"
