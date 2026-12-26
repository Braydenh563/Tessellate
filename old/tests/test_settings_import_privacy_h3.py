"""A settings file cannot drop the Offline lock or open an outside connection (audit 2026-12-21, H3)."""

from __future__ import annotations


def _file(prefs):
    return {"kind": "memorymap-settings", "version": 1, "preferences": prefs}


def test_import_skips_loosening_privacy_keys(client):
    client.put("/preferences", json={"offline_lock": True, "web_search_enabled": False})
    r = client.post(
        "/preferences/import",
        json=_file({"offline_lock": False, "web_search_enabled": True, "searxng_url": "http://192.168.1.5:8080", "theme": "dark"}),
    ).json()
    skipped = {row["key"] for row in r["skipped"]}
    assert {"offline_lock", "web_search_enabled", "searxng_url"} <= skipped
    now = client.get("/preferences").json()
    assert now["offline_lock"] is True and now["web_search_enabled"] is False


def test_import_may_tighten(client):
    client.put("/preferences", json={"web_search_enabled": True})
    r = client.post("/preferences/import", json=_file({"web_search_enabled": False})).json()
    assert "web_search_enabled" in r["applied"]
