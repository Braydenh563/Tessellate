"""Lane CF: "what is on my <list note>" gives the list's gist (L-chat-658), and a verb-led note line is a note to
self, never "Your back up ..." or "“Photos: …” has back up ..." (L-chat-660)."""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import composer_digest

TODAY = date(2026, 12, 13)
SHOPPING = {"id": 2, "title": "Shopping list", "content": "Shopping list\n\n- milk\n- eggs\n- bread\n- butter\n- jam",
            "created_at": "2026-12-02T10:00:00", "tags": [], "category": ""}


@pytest.mark.parametrize("question", ["what's on my shopping list", "what is on my shopping list", "what is on the shopping list"])
def test_what_is_on_a_list_note_is_its_gist(question):
    said = composer_digest.answer(question, [SHOPPING], today=TODAY)["text"]
    assert said.startswith("Your Shopping list note lists five items: milk, eggs, bread"), said
    assert "**Also:**" not in said and not said.startswith("Milk, from"), said


@pytest.mark.parametrize("titled", [True, False])
def test_a_verb_led_line_is_a_note_to_self(titled):
    def note(i, title, content):
        return {"id": i, "title": title if titled else "", "content": content, "created_at": f"2026-12-0{i}T10:00:00", "tags": [], "category": ""}

    notes = [note(1, "Checklist", "Checklist\n\n- [ ] Sort the files\n- [ ] Call the bank\n- [ ] Renew passport"),
             note(2, "Tax files", "Tax files\n\nThe tax files are in the blue folder in the study."),
             note(3, "Photos", "Photos: Back up the photo files to the external drive monthly.")]
    said = composer_digest.answer("files", notes, today=TODAY)["text"]
    assert "you reminded yourself to back up the photo files" in said.lower(), said
    assert "Your back up" not in said and "has back up" not in said, said
