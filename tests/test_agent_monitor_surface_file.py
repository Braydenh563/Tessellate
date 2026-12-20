"""Source text: the rule is where the Activity panel's markup lives (a fetched surface file, not index.html), a fact about files.

The Activity panel's markup is a fetched surface (`frontend/surfaces/agent-monitor.html`), as the OCR workspace's is.

The inert surface templates in index.html are capped in total (tests/test_surface_template_budget.py) and the
panel opens only when a run lands in it, so its 7 KB is read on that first open instead of shipped with every boot.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._surface_assets import surface_text

RAW = (Path(__file__).resolve().parents[1] / "frontend" / "index.html").read_bytes().decode("utf-8")
STUB = re.search(r'<script type="text/x-surface" data-surface="agentMonitor"([^>]*)></script>', RAW)


def test_the_page_holds_a_stub_that_names_the_file():
    assert STUB and 'data-src="/surfaces/agent-monitor.html?v=' in STUB.group(1)
    assert 'id="agent-monitor-logs"' not in RAW
    assert 'id="agent-monitor-logs"' in surface_text("agent-monitor")


def test_the_listed_ids_are_the_ids_of_the_file():
    listed = re.search(r'data-ids="([^"]*)"', STUB.group(1)).group(1).split(" ")
    assert listed == list(dict.fromkeys(re.findall(r'\sid="([^"]+)"', surface_text("agent-monitor"))))


def test_the_file_is_served_stamped(client):
    url = re.search(r'data-surface="agentMonitor"[^>]*data-src="([^"]+)"', client.get("/").text).group(1)
    assert re.fullmatch(r"/surfaces/agent-monitor\.html\?v=[\w.]+-[0-9a-f]+", url)
    response = client.get(url)
    assert response.status_code == 200 and "<!--" not in response.text
