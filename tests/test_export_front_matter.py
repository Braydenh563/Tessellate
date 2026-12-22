"""A category with a colon and a quote in it is quoted in the front matter,
and both exports' files read it back (audit 1222)."""

from __future__ import annotations

import pytest

from tessellate.api.routes_settings_transfer import _parse_frontmatter
from tessellate.entry import export_folder, properties

NAMES = ['Home: "odd"', "a, b", "[x]", "C: \\ drive", "Work/Home", "it's"]


@pytest.mark.parametrize("name", NAMES)
def test_the_notebook_folders_front_matter_reads_back(name):
    record = {"category": name, "created_at": "2026-01-01T00:00:00", "tags": [name, "plain"],
              "content": "Words.", "sealed": False, "attachments": []}
    text = export_folder.note_markdown(record, "1-words")
    meta, body = _parse_frontmatter(text)
    assert (meta["category"], meta["tags"], body.strip()) == (name, [name, "plain"], "Words.")


def test_the_category_is_written_as_yaml_reads_it():
    assert properties._line("category", 'Home: "odd"') == 'category: "Home: \\"odd\\""'  # noqa: SLF001


def test_one_notes_download_quotes_its_category(client):
    made = client.post("/entries", json={"content": "Words.", "category": 'Home: "odd"'})
    assert made.status_code == 201, made.text
    got = client.get(f"/entries/{made.json()['id']}/export.md")
    assert _parse_frontmatter(got.text)[0]["category"] == 'Home: "odd"', got.text
