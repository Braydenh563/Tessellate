"""Source text: the palette rows and the top-bar markup are wired in browser script that no unit route renders.

Every top-bar control has a title and a palette row (ledger L465, INBOX 1813).

Measured 2026-12-05: 27 of 28 top-bar and status-bar doorways carried a title
or aria-label (`#ai-status` did not), and the per-control palette mapping was
not written. This holds both: each control in `CONTROLS` is named by the
palette row that does the same thing, and the page's own controls carry a name.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
FEATURES = (ROOT / "frontend" / "js" / "app-features.js").read_text(encoding="utf-8")

#: control id -> the palette row label fragment that reaches the same place.
CONTROLS = {
    "space-switcher-btn": "Switch space",
    "tab-btn-dashboard": "Go to Dashboard",
    "tab-btn-notes": "Go to Notes",
    "tab-btn-chat": "Go to Chat",
    "tab-btn-graph": "Go to Graph",
    "tab-btn-library": "Go to Library",
    "tab-btn-timeline": "Go to Timeline",
    "tab-btn-reminders": "Go to Reminders",
    "privacy-chip": "Privacy record",
    "notif-btn": "Open notifications",
    "theme-btn": "Toggle light/dark",
    "fullscreen-btn": "Toggle full screen",
    "settings-btn": "Open Settings",
    "lock-btn": "Lock Tessellate",
    "quit-btn": "Quit Tessellate",
    "ai-status": "What Atlas is doing",
}
#: The notifications panel's own buttons live inside the dialog, not the bar.
INSIDE_DIALOG = re.compile(r"^notif-(mute-toggle|close|mark-all-read|clear|activity-mode)$")


def _header() -> str:
    start = HTML.index('<header id="top-bar">')
    return HTML[start : HTML.index("</header>", start)]


def _tag(control_id: str) -> str:
    return re.search(rf'<(?:button|select)\b[^>]*\bid="{control_id}"[^>]*>', HTML, flags=re.S).group(0)


def test_every_top_bar_control_is_mapped():
    ids = re.findall(r'<(?:button|select)\b[^>]*\bid="([^"]+)"', _header())
    loose = [i for i in ids if i not in CONTROLS and not INSIDE_DIALOG.match(i)]
    assert not loose, f"top-bar control without a palette mapping: {loose}"


def test_every_mapped_control_has_a_name():
    unnamed = [i for i in CONTROLS if not re.search(r'\b(title|aria-label)="[^"]+"', _tag(i))]
    assert not unnamed, f"control without a title or aria-label: {unnamed}"


def test_every_mapped_control_has_a_palette_row():
    missing = [f"{i}: {frag}" for i, frag in CONTROLS.items() if not re.search(rf'label: "ph:[\w-]+ {re.escape(frag)}"', FEATURES)]
    assert not missing, f"no palette row in app-features.js: {missing}"
