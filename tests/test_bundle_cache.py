"""L-general-642: /bundle.js keeps a few lists, not one, and compresses only when a client asks for gzip."""

from tessellate.api import routes_bundle

A = "account-recovery.js,activity-drag.js"
B = "activity-drag.js,account-recovery.js"


def _count(monkeypatch):
    calls = []
    real = routes_bundle.gzip.compress
    monkeypatch.setattr(routes_bundle.gzip, "compress", lambda *a, **k: calls.append(a[1:] or k) or real(*a, **k))
    return calls


def test_two_alternating_lists_are_each_compressed_once(client, monkeypatch):
    routes_bundle._cache.clear()
    calls = _count(monkeypatch)
    for names in (A, B, A, B, A):
        assert client.get("/bundle.js", params={"f": names}, headers={"accept-encoding": "gzip"}).status_code == 200
    assert len(calls) == 2


def test_a_client_that_does_not_ask_for_gzip_costs_no_compression(client, monkeypatch):
    routes_bundle._cache.clear()
    calls = _count(monkeypatch)
    plain = client.get("/bundle.js", params={"f": A}, headers={"accept-encoding": "identity"})
    assert plain.status_code == 200 and "content-encoding" not in plain.headers
    assert calls == []


def test_the_cache_is_bounded(client):
    routes_bundle._cache.clear()
    names = sorted(p.name for p in (routes_bundle.FRONTEND_DIR / "js").glob("*.js"))[: routes_bundle.CACHE_LISTS + 3]
    for name in names:
        assert client.get("/bundle.js", params={"f": name}).status_code == 200
    assert len(routes_bundle._cache) == routes_bundle.CACHE_LISTS
