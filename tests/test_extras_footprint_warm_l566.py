"""L-general-566: the first `GET /extras` (Settings, first open) took 5,058 ms of server time walking every
installed package's files for its version and size. The walk is now done once at launch on a thread, so the
request finds it cached."""

from __future__ import annotations

from tessellate.core import extras


def test_a_warmed_footprint_is_not_read_again_by_the_request(monkeypatch) -> None:
    reads: list[str] = []
    monkeypatch.setattr(extras, "_footprints", {})
    monkeypatch.setattr(extras, "is_installed", lambda extra: True)
    monkeypatch.setattr(extras, "_read_footprint", lambda extra: (reads.append(extra.id), ("1.0", 10))[1])
    extras.warm_footprints()
    warmed = len(reads)
    assert warmed == len(extras.EXTRAS), "every installed extra is read by the warm-up"
    rows = extras.status()
    assert len(reads) == warmed, "the request read nothing"
    assert all(row["version"] == "1.0" and row["disk_bytes"] == 10 for row in rows)


def test_one_extra_failing_to_read_does_not_stop_the_warm_up(monkeypatch) -> None:
    seen: list[str] = []
    monkeypatch.setattr(extras, "_footprints", {})
    monkeypatch.setattr(extras, "is_installed", lambda extra: True)

    def read(extra):
        seen.append(extra.id)
        if len(seen) == 1:
            raise OSError("locked file")
        return ("2.0", 5)

    monkeypatch.setattr(extras, "_read_footprint", read)
    extras.warm_footprints()
    assert len(seen) == len(extras.EXTRAS)


def test_launch_starts_the_warm_up_on_a_thread(monkeypatch) -> None:
    """The lifespan skips it under pytest, so the helper it calls is pinned directly: a NameError here
    (a missing import) once stopped the server from starting."""
    from tessellate.api import app as app_module

    started: list[str] = []
    monkeypatch.setattr(app_module.jobs, "thread", lambda name, target, stop=None: started.append(name))
    app_module._warm_extras_footprints()
    assert started == ["extras-footprints"]


def test_a_notice_never_waits_for_the_walk(monkeypatch) -> None:
    """The owner's log, 2026-12-22: `GET /extras` 3.1 s of server time ten seconds after launch, for a notice that
    only asks whether a package is here."""
    monkeypatch.setattr(extras, "_footprints", {})
    monkeypatch.setattr(extras, "is_installed", lambda extra: True)
    monkeypatch.setattr(extras, "_read_footprint", lambda extra: (_ for _ in ()).throw(AssertionError("walked")))
    rows = extras.status(sizes=False)
    assert all(row["installed"] and row["version"] == "" for row in rows)
    assert extras._footprints == {}, "nothing half-read is kept"


def test_the_screens_that_only_ask_what_is_here_leave_the_sizes_out() -> None:
    from tests._app_js import JS_DIR

    whole = [path.name for path in JS_DIR.glob("*.js") if 'apiJson("/extras"' in path.read_text(encoding="utf-8")]
    assert whole == ["settings-packages.js"], "only the Packages screen shows a version and a size"


def test_two_askers_walk_a_package_once(monkeypatch) -> None:
    import threading

    reads: list[str] = []
    inside, go = threading.Event(), threading.Event()

    def read(extra):
        reads.append(extra.id)
        inside.set()
        go.wait(5)
        return ("1.0", 1)

    monkeypatch.setattr(extras, "_footprints", {})
    monkeypatch.setattr(extras, "_read_footprint", read)
    first = threading.Thread(target=extras.footprint, args=(extras.EXTRAS[0],))
    second = threading.Thread(target=extras.footprint, args=(extras.EXTRAS[0],))
    first.start()
    inside.wait(5)
    second.start()
    go.set()
    first.join(5)
    second.join(5)
    assert reads == [extras.EXTRAS[0].id]
