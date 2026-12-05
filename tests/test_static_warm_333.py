"""The first board after an update fetched about 190 scripts, each stripped and gzipped on its first
request (PR 333: 1.3 s cold against 0.47 s warm locally, 6 to 10 s on a CI runner). The startup
warm-up does that work behind the lock screen, and the boards pack may only shrink.

Reads source text because the boards pack's request count is its file list in
lazy-entries.js; the browser that fetches them is not run by pytest."""
import os
import re

from tessellate.api import app as app_mod
from tests.test_carve_load_order_333 import _pack

BOARDS_PACK_FILES = 186  # ratchet: lower it as the pack shrinks, never raise it


def test_warm_static_fills_the_cache_the_static_route_reads(tmp_path, monkeypatch):
    cache = {}
    monkeypatch.setattr(app_mod.RevalidatedStatic, "_gzip_cache", cache)
    calls = []
    monkeypatch.setattr(app_mod, "_static_gzip", lambda p, m, s, strip: calls.append(strip) or b"gz")
    app_mod.warm_static()
    js = os.path.realpath(app_mod.FRONTEND_DIR / "js" / "app.js")
    assert cache[js][2] == b"gz" and set(calls) == {True}
    assert any(k.endswith(".css") for k in cache)
    calls.clear()
    app_mod.warm_static()
    assert calls == []  # an unchanged file is not compressed twice


def test_boards_pack_request_count_only_goes_down():
    # One request per file, the packs the boards pack spreads in (`...LAZY_MODULES.library`) included.
    source = (app_mod.FRONTEND_DIR / "js" / "lazy-entries.js").read_text(encoding="utf-8")
    spreads = re.findall(r"\.\.\.LAZY_MODULES\.(\w+)", re.search(r"\bboards: \[([^\]]*)\]", source).group(1))
    files = set(_pack("boards")).union(*(_pack(name) for name in spreads))
    assert spreads == ["library"] and len(files) <= BOARDS_PACK_FILES, len(files)
