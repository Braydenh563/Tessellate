"""The Offline lock past the interpreter's connect hook (L-general-2200, 2211, 2214, 2216, 2217):
child processes and native clients are refused before they start."""

from __future__ import annotations

import pytest

from tessellate.core import egress, extras, security
from tessellate.search import browser_reads, searxng_docker, searxng_install, searxng_manager


@pytest.fixture(autouse=True)
def _unlock():
    egress.install()
    yield
    egress.set_offline_lock(False)


def test_refuse_if_locked_only_while_locked():
    egress.refuse_if_locked("x")
    egress.set_offline_lock(True)
    with pytest.raises(egress.OfflineLockError, match="Offline lock"):
        egress.refuse_if_locked("x")


def test_searxng_install_refused_before_any_state(tmp_path):
    egress.set_offline_lock(True)
    with pytest.raises(searxng_manager.SearxngError, match="Offline lock"):
        searxng_install.install_source(tmp_path)
    assert not searxng_install._install_state["running"]


def test_docker_create_refused_when_locked(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(searxng_docker, "ensure_settings", lambda d: tmp_path / "s.yml")
    monkeypatch.setattr(searxng_docker, "_docker_state", lambda: "absent")
    monkeypatch.setattr(searxng_manager, "_run", lambda *a, **k: calls.append(a))
    egress.set_offline_lock(True)
    with pytest.raises(egress.OfflineLockError):
        searxng_docker._start_docker(tmp_path)
    assert not [c for c in calls if "run" in c[0]]


def test_image_is_pinned_by_digest():
    assert "@sha256:" in searxng_docker.IMAGE and ":latest" not in searxng_docker.IMAGE


def test_pip_extra_install_refused_when_locked():
    egress.set_offline_lock(True)
    ok, message = extras.start(next(iter(extras.EXTRAS_BY_ID)))
    assert not ok and "Offline lock" in message
    ok, message = extras.start_bulk("install", [next(iter(extras.EXTRAS_BY_ID))])
    assert not ok and "Offline lock" in message
    assert not extras._busy()


def test_uninstall_bulk_not_refused_by_lock():
    egress.set_offline_lock(True)
    assert extras._locked_refusal("x")  # the helper refuses; start_bulk skips it for uninstall
    ok, message = extras.start_bulk("uninstall", ["no-such-extra"])
    assert message == "No such extra."


def test_browser_read_refused_when_locked():
    egress.set_offline_lock(True)
    with pytest.raises(egress.OfflineLockError):
        browser_reads.get("https://example.com/", [])


def test_lookup_failure_names_the_lock(monkeypatch):
    monkeypatch.setattr(security, "_resolve", lambda host: [])
    with pytest.raises(security.UnsafeUrl, match="Couldn't look up"):
        security.public_addresses("https://example.com/")
    egress.set_offline_lock(True)
    with pytest.raises(security.UnsafeUrl, match="Offline lock"):
        security.public_addresses("https://example.com/")


def test_manual_update_check_from_another_device_follows_the_switch(monkeypatch, app_state):
    from tessellate.api import routes_update

    app_state.set_preference("update_check_enabled", False)
    monkeypatch.setattr(routes_update, "is_another_device", lambda request: True)
    assert routes_update.check_for_update(manual=True, request=object()) == {"checked": False, "reason": "disabled"}

