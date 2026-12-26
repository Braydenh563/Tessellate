"""L-chat-1382: the desk companion's remark bubble.

The day's one remark, two wrapped lines, inside the work area at 100% and 150%, clicks pass round it, gone after its
time, never words from a private note."""

from __future__ import annotations

import datetime as dt

import pytest

from tessellate.core import desk_remark, vault
from tessellate.core.overlay import bubble

WORK = (0, 0, 1920, 1040)
LONG = "“Ring the dentist about the crown before the insurance year ends and ask what it costs” is due today, from your note on teeth."


@pytest.fixture(autouse=True)
def _pillow():
    pytest.importorskip("PIL")


@pytest.mark.parametrize("dpi", [96, 144])
def test_two_wrapped_lines_at_most_and_the_rest_is_cut_with_a_mark(dpi):
    lines = bubble.wrap(LONG, dpi)
    assert len(lines) == 2
    assert lines[-1].endswith("…")
    assert bubble.wrap("Due today.", dpi) == ["Due today."]


@pytest.mark.parametrize("dpi", [96, 144])
def test_the_picture_is_premultiplied_bgra_with_text_in_it_and_scales(dpi):
    bgra, width, height = bubble.render(LONG, dpi)
    assert len(bgra) == width * height * 4
    assert width <= bubble.MAX_WIDTH * dpi / 96 + 1
    alpha = bgra[3::4]
    assert alpha[0] == 0, "the corner is clear"
    assert max(alpha) == 255
    assert all(max(bgra[i:i + 3]) <= bgra[i + 3] for i in range(0, len(bgra), 4)), "premultiplied"
    assert len({bytes(bgra[i:i + 3]) for i in range(0, len(bgra), 4) if bgra[i + 3] == 255}) > 2, "words, not a blank box"


def test_it_is_bigger_at_150_percent():
    assert bubble.render(LONG, 144)[1] > bubble.render(LONG, 96)[1]
    assert bubble.render(LONG, 144)[2] > bubble.render(LONG, 96)[2]


@pytest.mark.parametrize("dpi", [96, 144])
@pytest.mark.parametrize("figure", [(0, 900, 96, 138), (1824, 900, 96, 138), (900, 0, 96, 138), (900, 500, 96, 138)])
def test_it_stays_inside_the_work_area_and_off_the_figure(dpi, figure):
    _bgra, width, height = bubble.render(LONG, dpi)
    x, y = bubble.place(figure, (width, height), WORK)
    assert WORK[0] <= x and x + width <= WORK[2]
    assert WORK[1] <= y and y + height <= WORK[3]
    fx, fy, fw, fh = figure
    assert y + height <= fy or y >= fy + fh, "over or under the figure, never across it"


# --- which words ---------------------------------------------------------------------------------


def _note(client, text, **more):
    body = {"content": text, **more}
    made = client.post("/entries", json=body)
    assert made.status_code in (200, 201), made.text
    return made.json()["id"]


#: A fixed clock ten minutes past the reminder (far ahead: a reminder cannot be set in the past).
NOW = dt.datetime(2099, 1, 5, 9, 10)


def _due(client, text, entry_id=None):
    made = client.post("/reminders", json={"text": text, "due_at": "2099-01-05T09:00:00", "entry_id": entry_id})
    assert made.status_code in (200, 201), made.text


def test_the_day_gives_one_line_and_not_a_second(client):
    from tessellate.core import deps

    _due(client, "Ring the dentist")
    now = NOW
    with deps.get_db().session() as session:
        first = desk_remark.pick(session, deps.get_config(), now)
        assert first and "Ring the dentist" in first and "**" not in first
        desk_remark.said(deps.get_config(), now)
        assert desk_remark.pick(session, deps.get_config(), now) is None
        assert desk_remark.pick(session, deps.get_config(), now + dt.timedelta(days=1)) is not None


@pytest.fixture
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def test_nothing_from_a_private_note_is_ever_said(client, open_vault):
    from tessellate.core import deps

    hidden = _note(client, "Zanzibar is the safe word")
    done = client.post(f"/entries/{hidden}/privacy", json={"private": True})
    assert done.status_code == 200, done.text
    _due(client, "Use the word Zanzibar", entry_id=hidden)
    with deps.get_db().session() as session:
        line = desk_remark.pick(session, deps.get_config(), NOW)
    assert line is None or "Zanzibar" not in line


def test_the_lines_switch_silences_it(client):
    from tessellate.core import deps

    _due(client, "Ring the dentist")
    deps.get_config().set_preference("personal_wording", False)
    with deps.get_db().session() as session:
        assert desk_remark.pick(session, deps.get_config(), NOW) is None


# --- in the running overlay (X11 host on the fake connection) ----------------------------------------


def _runner(monkeypatch):
    from tests._x11_fake import FakeX
    from tests.test_overlay_x11 import FRAMES  # noqa: PLC2701

    from tessellate.core.overlay import runner as runner_mod
    from tessellate.core.overlay import x11

    fake, speech = FakeX(), FakeX()
    clock = [100.0]
    r = runner_mod.OverlayRunner(backend=x11, w=fake, clock=lambda: clock[0], frames=FRAMES, dispatch=lambda n, f: f(), home=(800, 920), reduced=False)
    r.bubble_load = lambda: speech
    assert r.start()
    r.show()
    return r, fake, speech, clock


def _wait(check):
    import time

    for _ in range(200):
        if check():
            return True
        time.sleep(0.01)
    return False


def test_a_line_shows_in_a_window_no_click_reaches_and_goes_after_its_time(monkeypatch):
    r, _fake, speech, clock = _runner(monkeypatch)
    try:
        r.say(LONG)
        assert _wait(lambda: speech.presented), "drawn"
        assert any(c[0] == "through" for c in speech.calls)
        assert _wait(lambda: any(c[0] == "map" for c in speech.calls))
        clock[0] += bubble.seconds(LONG) + 1
        r.host.wake(1)
        assert _wait(lambda: any(c[0] == "unmap" for c in speech.calls)), "gone after its time"
    finally:
        r.stop()


def test_it_goes_with_the_figure(monkeypatch):
    r, _fake, speech, _clock = _runner(monkeypatch)
    try:
        r.say("Due today.")
        assert _wait(lambda: speech.presented)
        r.hide()
        assert _wait(lambda: any(c[0] == "unmap" for c in speech.calls))
    finally:
        r.stop()


# --- when it is offered ----------------------------------------------------------------------------


@pytest.mark.parametrize(("locked", "switch", "offered"), [(False, True, True), (True, True, False), (False, False, False)])
def test_it_is_offered_only_unlocked_with_the_switch_on(client, monkeypatch, locked, switch, offered):
    import threading

    from tessellate.core import desk_companion, deps

    started = []
    monkeypatch.setattr(desk_companion.jobs, "thread", lambda name, target, stop=None: started.append(name))
    deps.get_config().set_preference(desk_companion.REMARKS_PREF, switch)
    one = desk_companion.DeskCompanion.__new__(desk_companion.DeskCompanion)
    one._remark_stop, one._locked = threading.Event(), locked
    one.runner = type("R", (), {"say": lambda self, text: None})()
    one._offer_remark()
    assert bool(started) is offered


def test_the_thread_says_the_line_once_and_stops_when_told(client, monkeypatch):
    import threading

    _due(client, "Ring the dentist")
    monkeypatch.setattr(desk_remark, "SETTLE", 0.0)
    monkeypatch.setattr(desk_remark, "AGAIN", 0.0)
    monkeypatch.setattr("tessellate.core.config.user_now", lambda _config: NOW)
    stop, lines = threading.Event(), []
    looks = []
    real = desk_remark.pick

    def pick(session, config, now):
        looks.append(1)
        if len(looks) == 3:
            stop.set()
        return real(session, config, now)

    monkeypatch.setattr(desk_remark, "pick", pick)
    desk_remark.offer(stop, lines.append)
    assert len(lines) == 1 and "Ring the dentist" in lines[0]


def test_a_private_reminder_is_not_quoted_beside_an_open_one(client, open_vault):
    """An "overdue" line quotes several reminders and names only the first."""
    from tessellate.core import deps

    _due(client, "Ring the dentist")
    hidden = _note(client, "Zanzibar is the safe word")
    _due(client, "Use the word Zanzibar", entry_id=hidden)
    done = client.post(f"/entries/{hidden}/privacy", json={"private": True})
    assert done.status_code == 200, done.text
    later = NOW + dt.timedelta(days=3)
    with deps.get_db().session() as session:
        line = desk_remark.pick(session, deps.get_config(), later)
    assert line is None or "Zanzibar" not in line
