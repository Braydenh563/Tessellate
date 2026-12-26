"""Source text: the page's sentence is cut from search.js and run in node, a classic script with nothing to import.

A search held to a date that finds nothing says the date is why, and offers the words without it.

Found by using the app: "last week" and "before:2026-12-20 larkspur" both said "Nothing matched", though
the notebook held three notes on Larkspur, so the words looked wrong rather than the date."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.search import query


def _note(client, text: str, **more) -> int:
    made = client.post("/entries", json={"content": text, **more})
    assert made.status_code in (200, 201), made.text
    return made.json()["id"]


def _undated(client, q: str, **more):
    return client.get("/search", params={"q": q, **more}).json()["undated"]


@pytest.mark.parametrize(
    ("typed", "left"),
    [
        ("before:2020-01-01 larkspur wall", "larkspur wall"),
        ("larkspur after:2020-01-01 tag:garden", "larkspur tag:garden"),
        ("larkspur", ""),
        ("before:2020-01-01", ""),
    ],
)
def test_the_date_comes_out_and_the_rest_stays(typed, left):
    assert query.undated(typed, query.understand(typed)) == left


def test_words_with_a_date_that_holds_nothing_offer_the_words(client):
    _note(client, "Larkspur wall needs forty stones")
    assert _undated(client, "before:2020-01-01 larkspur") == {"when": "", "query": "larkspur", "only": False}
    assert _undated(client, "larkspur") is None, "found: nothing to offer"


def test_a_date_alone_says_the_date_and_words_held_nowhere_offer_nothing(client):
    _note(client, "Larkspur wall needs forty stones")
    assert _undated(client, "before:2020-01-01")["only"] is True
    assert _undated(client, "before:2020-01-01 zebrawood") == {"when": "", "query": "", "only": False}


def test_only_the_words_as_typed_are_said_to_be_here(client):
    """A related word or a mended spelling finds a note, but "insurance" is still not in it."""
    _note(client, "Budget for the larkspur wall", tags=["garden"])
    assert _undated(client, "before:2020-01-01 insurance")["query"] == ""
    assert _undated(client, "before:2020-01-01 larkspor")["query"] == ""
    assert _undated(client, "before:2020-01-01 budgets")["query"] == "budgets", "another form of a word is the word"
    assert _undated(client, "before:2020-01-01 tag:garden")["query"] == "tag:garden"


def test_a_private_note_and_another_space_are_never_hinted_at(client):
    """The offer is itself an answer ("it is in here"), so it keeps to what the search may show."""
    token = client.post("/auth/setup", json={"password": "correct-horse"}).json()["token"]
    client.headers["X-Auth-Token"] = token
    made = client.post("/entries", json={"content": "Zebrawood order for Marcus", "private": True})
    assert made.status_code == 201 and made.json()["is_private"], made.text
    assert _undated(client, "before:2020-01-01 zebrawood")["query"] == ""
    space = client.post("/spaces", json={"name": "Choir"}).json()["id"]
    other = client.post("/entries", json={"content": "Magnificat rehearsal"}, headers={"X-Workspace-ID": space})
    assert other.status_code == 201, other.text
    assert _undated(client, "before:2020-01-01 magnificat", space=space)["query"] == "magnificat"
    assert _undated(client, "before:2020-01-01 magnificat", space="default")["query"] == ""


@pytest.mark.parametrize(
    ("undated", "said"),
    [
        ({"when": "last week", "query": "wall", "only": False}, "“wall” is in here, but not from last week."),
        ({"when": "", "query": "", "only": True}, "Nothing here is in the dates asked for."),
        ({"when": "last week", "query": "", "only": False}, "holds “q”"),
        (None, "holds “q”"),
    ],
)
def test_the_page_says_which(undated, said):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    source = (Path(__file__).resolve().parents[1] / "frontend/js/search.js").read_text(encoding="utf-8")
    start = source.index("function finderWhyNothing(")
    body = source[start : source.index("\n}\n", start) + 3]
    script = (
        f"const FINDER_KINDS = [], finderKind = '', finderSealed = () => '', finderState = {{ undated: {json.dumps(undated)} }};\n"
        f"{body}\nconsole.log(finderWhyNothing('q'));"
    )
    assert said in subprocess.run([node, "-"], input=script, capture_output=True, text=True, check=True).stdout
