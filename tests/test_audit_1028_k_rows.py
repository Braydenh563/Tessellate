"""Audit 1028 K rows settled 2026-10-31: K28 one loopback list, K38 the once ticket kept out of the log."""

from __future__ import annotations

import re
from pathlib import Path

from tessellate.core import logbuffer, security

SRC = Path(__file__).resolve().parents[1] / "src" / "tessellate"


def test_one_loopback_host_list():
    """K28: routes_auth kept its own copy of the list; a fix to one would miss the other."""
    defined = [p for p in SRC.rglob("*.py") if re.search(r"^_?LOOPBACK_HOSTS\s*=", p.read_text(encoding="utf-8"), re.M)]
    assert [p.name for p in defined] == ["security.py"]
    assert {"localhost", "127.0.0.1", "::1"} <= security.LOOPBACK_HOSTS


def test_a_media_link_ticket_never_reaches_the_log():
    """K38: the `once` ticket rides in the query; the access line shows the key, not the ticket."""
    line = '127.0.0.1:5000 - "GET /media/a.pdf?once=Zk3s9QxY HTTP/1.1" 200'
    scrubbed = logbuffer.scrub_query_strings(line)
    assert "Zk3s9QxY" not in scrubbed and "once=[redacted]" in scrubbed


def test_words_looked_up_never_reach_the_log_through_an_address_object():
    """httpx2 logs its URL object, and an error's trace names the address asked for: neither is a `str` argument."""
    import logging

    import httpx2

    url = httpx2.URL("http://127.0.0.1:8888/search?q=my+diagnosis&limit=5")
    log = logging.getLogger("tessellate.test_address_objects")
    handler = logbuffer.BufferHandler()
    log.addHandler(handler)
    seen = logbuffer.latest_seq()
    try:
        log.warning("HTTP Request: %s %s", "GET", url)
        try:
            raise ValueError(f"no answer from {url}")
        except ValueError as error:
            log.exception("The search failed: %s", error)
    finally:
        log.removeHandler(handler)
    kept = "\n".join(r["message"] + r["trace"] for r in logbuffer.since(seen) if r["logger"] == log.name)
    assert "diagnosis" not in kept and kept.count("q=[redacted]&limit=5") >= 3, kept
