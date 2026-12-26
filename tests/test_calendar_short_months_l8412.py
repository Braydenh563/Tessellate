"""L-general-8412: a calendar file read without the app's own line (another program kept only the standard ones) still
gives back the same monthly, yearly or ended repeat. The days another calendar walks are `test_ics_both_l8412.py`."""

import pytest


@pytest.mark.parametrize("stored, due, back", [
    ("monthly", "2090-01-31T09:00:00Z", "FREQ=MONTHLY;BYMONTHDAY=31"),
    ("FREQ=MONTHLY;BYMONTHDAY=30", "2090-01-30T09:00:00Z", "FREQ=MONTHLY;BYMONTHDAY=30"),
    ("FREQ=YEARLY", "2088-02-29T09:00:00Z", "FREQ=YEARLY"),
    ("FREQ=WEEKLY;BYDAY=MO;UNTIL=20900301", "2090-01-02T09:00:00Z", "FREQ=WEEKLY;BYDAY=MO;UNTIL=20900301"),
])
def test_read_back_without_our_own_line_it_is_the_same_repeat(client, stored, due, back):
    made = client.post("/reminders", json={"text": "Rent", "due_at": due, "recurring": stored})
    assert made.status_code in (200, 201), made.text
    body = client.get(f"/reminders/{made.json()['id']}/export.ics").text.replace("\r\n ", "")
    theirs = "\r\n".join(line for line in body.split("\r\n") if not line.startswith("X-TESSELLATE"))
    client.delete(f"/reminders/{made.json()['id']}")
    got = client.post("/reminders/import.ics", files={"file": ("r.ics", theirs.encode(), "text/calendar")}, data={"tz_offset_minutes": "0"})
    assert got.status_code == 200 and got.json()["added"] + got.json()["updated"], got.text
    assert client.get("/reminders").json()[0]["recurring"] == back
