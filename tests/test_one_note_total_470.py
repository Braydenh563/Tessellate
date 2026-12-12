"""Source text: L-general-470, five note totals were on screen at once (status
bar 204, dashboard 200, chat 199, ...). The status bar and the dashboard's
totals now say `/entries/count` (`count_notes`, the one definition); the stats
route keeps its body-free count (test_insights_api), so it is only the
fallback before that answers. The route's own meaning is checked first."""

from __future__ import annotations

from pathlib import Path

from tessellate.core import deps
from tessellate.core.database import Entry

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_the_notebook_count_keeps_archived_and_leaves_out_blanks(client):
    for text in ("first", "second", "third"):
        made = client.post("/entries", json={"content": text})
        assert made.status_code == 201
    archived = client.post("/entries", json={"content": "old"}).json()["id"]
    put_away = client.post(f"/entries/{archived}/archive")
    assert put_away.status_code == 200
    session = deps.get_db().session()
    try:  # a blank row, as an abandoned editor leaves one: no note anywhere else
        session.add(Entry(content="   "))
        session.commit()
    finally:
        session.close()
    counted = client.get("/entries/count").json()["count"]
    assert counted == 4


def test_the_status_bar_and_dashboard_say_the_notebook_count():
    bar = (JS / "status-bar.js").read_text(encoding="utf-8")
    assert 'apiJson("/entries/count")' in bar and "value: entriesEverLoaded ? noteEngine.notebookTotal()" in bar
    assert "noteEngine.shownTotal(stats.total_entries)" in (JS / "dashboard.js").read_text(encoding="utf-8")
    assert "noteEngine.shownTotal(stats.total_entries)" in (JS / "dashboard-cards.js").read_text(encoding="utf-8")
    assert "noteEngine.refreshTotal()" in (JS / "notes-list-load.js").read_text(encoding="utf-8")
