"""L-general-2903: the hub review's Tasks, Promises and notification findings."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]




def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def _blocks(css: str, selector: str) -> str:
    return "\n".join(m[1] for m in re.finditer(re.escape(selector) + r"\s*\{([^}]*)\}", css))


# 2. A project is named by its words, not by its first line's marks.
def test_a_note_that_opens_on_a_box_names_its_project_in_words(client):
    made = client.post("/entries", json={"content": "- [ ] **Buy** milk\n- [ ] Ring the bank", "category": "Ideas"})
    assert made.status_code < 300, made.text
    assert [p["title"] for p in client.get("/note-tasks").json()["projects"]] == ["Buy milk"]


def test_an_empty_box_is_no_name():
    from tessellate.entry.manager_text import display_title

    assert display_title("- [ ]\nShopping") == "Shopping"
    assert display_title("* [x] Done thing") == "Done thing"
