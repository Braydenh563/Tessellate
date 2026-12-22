"""Source text: the card menu, filter and viewer are only seen in a browser (numbers in CHANGELOG), so the Library tests read the markup; the reader, routes, timeline rows and migration are real runs.

EXIF date taken and GPS, and the rating and flag, on the Library's pictures and files (L-general-727)."""

from __future__ import annotations

import io
import re
from datetime import datetime

from PIL import Image

from tessellate.core import photometa


def _jpeg(taken: str | None = "2021:07:04 13:05:09", gps: bool = True) -> bytes:
    exif = Image.Exif()
    if taken:
        exif[0x8769] = {36867: taken}
    if gps:
        exif[0x8825] = {1: "N", 2: (51.0, 30.0, 0.0), 3: "W", 4: (0.0, 7.0, 30.0)}
    out = io.BytesIO()
    Image.new("RGB", (8, 8), "red").save(out, "JPEG", exif=exif)
    return out.getvalue()


def test_reads_the_date_and_signed_position():
    facts = photometa.read(_jpeg())
    assert facts.date_taken == datetime(2021, 7, 4, 13, 5, 9)
    assert (round(facts.lat, 4), round(facts.lon, 4)) == (51.5, -0.125)  # W is negative


def test_a_picture_without_exif_or_a_broken_one_is_just_empty():
    assert photometa.read(_jpeg(None, gps=False)) == photometa.PhotoFacts()
    assert photometa.read(b"not an image") == photometa.PhotoFacts()
    assert photometa.read(_jpeg()[:40]) == photometa.PhotoFacts()


def test_a_junk_date_or_out_of_range_position_is_dropped():
    assert photometa.read(_jpeg("0000:00:00 00:00:00", gps=False)).date_taken is None
    exif = Image.Exif()
    exif[0x8825] = {1: "N", 2: (95.0, 0.0, 0.0), 3: "E", 4: (1.0, 0.0, 0.0)}
    out = io.BytesIO()
    Image.new("RGB", (4, 4)).save(out, "JPEG", exif=exif)
    assert photometa.read(out.getvalue()).lat is None


def test_upload_stores_the_facts_and_the_gallery_returns_them(ai_client):
    posted = ai_client.post("/media/upload", data={"direct": "true"}, files={"file": ("a.jpg", _jpeg(), "image/jpeg")})
    assert posted.status_code == 200
    rows = ai_client.get("/media").json()
    row = next(r for r in rows if r["id"] == posted.json()["id"])
    assert row["date_taken"] == "2021-07-04T13:05:09"
    assert round(row["gps_lat"], 3) == 51.5 and row["rating"] == 0 and row["flagged"] is False


def test_an_attached_picture_carries_them_too(ai_client):
    note = ai_client.post("/entries", json={"content": "trip"}).json()
    ai_client.post(f"/entries/{note['id']}/files", files={"file": ("b.jpg", _jpeg(), "image/jpeg")})
    rows = ai_client.get("/files/gallery").json()
    assert rows and rows[0]["date_taken"] == "2021-07-04T13:05:09" and rows[0]["gps_lon"] < 0


def test_rating_and_flag_round_trip_and_are_bounded(ai_client):
    posted = ai_client.post("/media/upload", data={"direct": "true"}, files={"file": ("c.jpg", _jpeg(), "image/jpeg")}).json()
    first = ai_client.put(f"/media/{posted['id']}/mark", json={"rating": 4})
    assert first.status_code == 200 and first.json()["rating"] == 4 and first.json()["flagged"] is False
    second = ai_client.put(f"/media/{posted['id']}/mark", json={"flagged": True})
    assert second.json() == {**second.json(), "rating": 4, "flagged": True}  # a field left out is left alone
    too_high = ai_client.put(f"/media/{posted['id']}/mark", json={"rating": 6})
    assert too_high.status_code == 422
    row = next(r for r in ai_client.get("/media").json() if r["id"] == posted["id"])
    assert row["rating"] == 4 and row["flagged"] is True


def test_an_attachment_can_be_marked(ai_client):
    note = ai_client.post("/entries", json={"content": "n"}).json()
    ai_client.post(f"/entries/{note['id']}/files", files={"file": ("d.jpg", _jpeg(), "image/jpeg")})
    file_id = ai_client.get("/files/gallery").json()[0]["id"]
    marked = ai_client.put(f"/files/{file_id}/mark", json={"rating": 2, "flagged": True})
    assert marked.json()["rating"] == 2 and marked.json()["flagged"] is True
    missing = ai_client.put("/files/99999/mark", json={"rating": 1})
    assert missing.status_code == 404


# ---- the Timeline: a picture is a row on the day it was taken ----------------------------------

import pytest  # noqa: E402

from tests._clock import SUITE_NOW, pin_clock  # noqa: E402


@pytest.fixture
def _clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _post(client, name, taken, direct=True):
    return client.post("/media/upload", data={"direct": str(direct).lower()}, files={"file": (name, _jpeg(taken), "image/jpeg")}).json()


def test_pictures_are_rows_on_the_day_taken_and_opt_in(ai_client, _clock):
    _post(ai_client, "old.jpg", "2019:03:02 10:00:00")
    _post(ai_client, "new.jpg", "2020:05:06 11:30:00")
    note = ai_client.post("/entries", json={"content": "trip"}).json()
    ai_client.post(f"/entries/{note['id']}/files", files={"file": ("att.jpg", _jpeg("2020:05:06 09:00:00"), "image/jpeg")})
    plain = ai_client.get("/timeline", params={"days": 0}).json()
    assert "photo" not in plain["kinds"] and not [r for r in plain["rows"] if r["kind"] == "photo"]  # opt-in
    got = ai_client.get("/timeline", params={"days": 0, "kind": "photo"}).json()
    rows = got["rows"]
    assert [r["title"] for r in rows] == ["new.jpg", "att.jpg", "old.jpg"]  # latest taken first
    assert rows[0]["bucket"] == "2020-05-06" and rows[0]["placed_by"] == "taken" and rows[0]["url"].startswith("/media/")
    assert rows[1]["id"] < 0 and rows[1]["url"].startswith("/files/") and rows[1]["entry_id"] == note["id"]
    assert rows[2]["preview"] == "51.5000, -0.1250"
    assert got["density"]["2020-05-06"] == 2


def test_pictures_page_without_a_gap_or_repeat(ai_client, _clock):
    for day in range(1, 6):
        _post(ai_client, f"p{day}.jpg", f"2020:05:0{day} 10:00:00")
    first = ai_client.get("/timeline", params={"days": 0, "kind": "photo", "limit": 2}).json()
    second = ai_client.get("/timeline", params={"days": 0, "kind": "photo", "limit": 2, "cursor": first["next_cursor"]}).json()
    third = ai_client.get("/timeline", params={"days": 0, "kind": "photo", "limit": 2, "cursor": second["next_cursor"]}).json()
    seen = [r["title"] for page in (first, second, third) for r in page["rows"]]
    assert seen == ["p5.jpg", "p4.jpg", "p3.jpg", "p2.jpg", "p1.jpg"] and third["has_more"] is False


def test_a_picture_only_on_a_board_or_without_a_date_is_left_out(ai_client, _clock):
    ai_client.post("/media/upload", data={"board": "true"}, files={"file": ("b.jpg", _jpeg(), "image/jpeg")})
    ai_client.post("/media/upload", data={"direct": "true"}, files={"file": ("n.jpg", _jpeg(None), "image/jpeg")})
    assert ai_client.get("/timeline", params={"days": 0, "kind": "photo"}).json()["rows"] == []


# ---- the Library: the card menu, the filter and the sorts (source text; the browser run is in CHANGELOG) ----

from pathlib import Path  # noqa: E402

_ROOT = Path(__file__).resolve().parents[1]
_LIB = (_ROOT / "frontend/js/library.js").read_text(encoding="utf-8")
_HTML = (_ROOT / "frontend/index.html").read_text(encoding="utf-8")
_LB = (_ROOT / "frontend/js/lightbox-doc.js").read_text(encoding="utf-8")


def test_the_card_menu_rates_and_flags_through_the_mark_routes():
    """The rows are in the card's kebabMenu and call the two PUT routes."""
    assert "rows.splice(1, 0, ...filterLibraryImagesGallery.marks(image))" in _LIB
    assert '`${image._isAttachment ? "/files" : "/media"}/${image.id}/mark`' in _LIB
    assert '"ph:flag Flag"' in _LIB and "Remove the flag" in _LIB


def test_the_filter_and_sorts_are_wired_and_not_stored():
    """A filter is part of the task in hand, like the read filter, so it is read from the select each time."""
    for value in ("flagged", "rated", "top", "unrated"):
        assert f'<option value="{value}"' in _HTML
    assert '<option value="rating">Highest rated</option>' in _HTML and '<option value="taken">Date taken</option>' in _HTML
    assert ".filter(filterLibraryImagesGallery.marked)" in _LIB and "LIBRARY_MEDIA_SORTS" in _LIB
    assert "prefs.set(\"library-media-marks\"" not in _LIB and "style=" not in _HTML.split('id="library-media-marks"')[1].split("</select>")[0]


def test_the_viewer_shows_the_date_taken_as_written_and_the_place():
    """The EXIF date has no zone, so it is built from its own digits and never passed through a Date parse of the string."""
    assert "new Date(+day[1], +day[2] - 1, +day[3])" in _LB
    #: One info panel, drawn by `renderInfo` when a file is shown and again when its row answers.
    assert _LB.count("facts.push(...window.openLightbox.photoFacts(item)") == 1
    assert len(re.findall(r"^\s+renderInfo\(item, ok\);", _LB, re.M)) == 2


def test_the_migration_adds_and_removes_the_five_columns_on_both_tables(tmp_path):
    """The revision runs up and down on a database without the columns; it guards each (the startup auto-migrator may have added them)."""
    import sqlite3
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine
    from tessellate.core.database import Base

    db = tmp_path / "m.db"
    engine = create_engine(f"sqlite:///{db}")
    Base.metadata.create_all(engine)
    engine.dispose()
    con = sqlite3.connect(db)
    for table in ("media_uploads", "attachments"):
        for name in ("date_taken", "gps_lat", "gps_lon", "rating", "flagged"):
            con.execute(f"ALTER TABLE {table} DROP COLUMN {name}")
    con.commit()
    con.close()
    config = Config(str(_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db}")
    command.stamp(config, "c3a8f1e5d290")
    command.upgrade(config, "d4b9c2e7a1f3")
    con = sqlite3.connect(db)
    for table in ("media_uploads", "attachments"):
        have = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        assert {"date_taken", "gps_lat", "gps_lon", "rating", "flagged"} <= have
    con.close()
    command.downgrade(config, "c3a8f1e5d290")
    con = sqlite3.connect(db)
    assert "rating" not in {r[1] for r in con.execute("PRAGMA table_info(attachments)")}
    con.close()
