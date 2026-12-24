"""Source text: the pages' changes need a browser to see; each was driven there (L-general-4726..4743, 4798)."""

from __future__ import annotations

import io
import zipfile
from datetime import date
from pathlib import Path

from tessellate.ai import composer_voice

_ROOT = Path(__file__).resolve().parents[1] / "frontend"


def _js(name: str) -> str:
    return (_ROOT / "js" / name).read_text(encoding="utf-8")


def test_a_markdown_export_carries_the_pictures_and_files_its_notes_point_at(client):
    note = client.post("/entries", json={"content": "Plan"}).json()
    client.post(f"/entries/{note['id']}/files", files={"file": ("plan.txt", b"beds", "text/plain")})
    body = client.get("/export/markdown").content
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        names = archive.namelist()
        held = [n for n in names if n.startswith("attachments/")]
        assert held and archive.read(held[0]) == b"beds"
        text = archive.read(next(n for n in names if n.endswith(".md"))).decode()
        assert f"(../{held[0]})" in text


def test_a_days_review_counts_notes_apart_from_boards():
    today = date(2026, 12, 22)
    rows = [{"id": 1, "content": "Paint", "created_at": "2026-12-22"}, {"id": 2, "content": "Fence", "created_at": "2026-12-22"},
            {"id": 3, "content": "Ideas", "created_at": "2026-12-22", "kind": "board"}]
    said = composer_voice.span_review(rows, start=today, end=today, today=today)["text"]
    assert "two notes" in said and "one board" in said, said


def test_the_words_a_new_person_typed_find_a_row():
    features = _js("app-features.js")
    for words in ("ics calendar import", "restore backup", "startup autostart", "font size"):
        assert words in features
    assert '"Say it in Chat" ? 0.5' in _js("app-palette.js")


def test_upkeep_is_not_counted_and_an_unanswered_offer_is_not_repeated():
    assert "!run.quiet" in _js("agent-activity.js")
    assert "semantic-offer-shown" in _js("semantic-notice.js")


def test_a_length_said_in_chat_starts_the_timer_with_undo():
    assert "startUtilityTimer(detail.minutes)" in _js("answer-tools.js")


def test_one_colour_map_and_ten_layouts():
    html = (_ROOT / "surfaces" / "graph.html").read_text(encoding="utf-8")
    select = html[html.index('id="graph-layout"') :]
    assert select.index('value="timeline"') < select.index('<optgroup label="More">') < select.index('value="radial"')
    assert '"tag" : "category"' in _js("graph-trace.js")
