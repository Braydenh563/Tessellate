"""Source text: the check is which scripts the desk page can see, a fact about script text and load order.

Every app global the Quick note card's files call is defined on the desktop companion's page (ledger L-chat-803).

Found by the deep audit: `desktop-companion.html` loads none of capture-ask.js, so `captureNeedsWords.overLimit` threw
"captureNeedsWords is not defined" on every Save and the companion's Quick note never sent a request.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONT = ROOT / "frontend"
#: Reached only when `createNoteSafely` answers `queued` (an offline hold); the desk page's own `createNote` never does.
UNREACHED = {"toast"}


def _strip(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"(?m)^\s*//.*$", "", text)
    return re.sub(r"[^\S\n]//[^\n]*", "", text)


def _top_level(text: str) -> set[str]:
    names = set(re.findall(r"(?m)^(?:async\s+)?function\s*\*?\s*(\w+)", text))
    names |= set(re.findall(r"(?m)^(?:const|let|var|class)\s+(\w+)", text))
    return names


def _window_names(text: str) -> set[str]:
    names = set(re.findall(r"window\.(\w+)\s*=", text))
    for body in re.findall(r"Object\.assign\(window,\s*\{([^}]*)\}", text):
        names |= set(re.findall(r"(\w+)\s*[:,]", body + ","))
    return names


def _page_files() -> list[Path]:
    html = (FRONT / "desktop-companion.html").read_text(encoding="utf-8")
    files = [FRONT / m.split("?")[0].lstrip("/") for m in re.findall(r'<script src="([^"]+)"', html)]
    env = (FRONT / "js/desk-env.js").read_text(encoding="utf-8")
    block = re.search(r"const files = \{ captureCard: \[(.*?)\]", env, re.S)
    assert block, "desk-env.js no longer lists the card's files"
    files += [FRONT / f.lstrip("/") for f in re.findall(r'"(/js/[^"]+)"', block.group(1))]
    return files


def test_the_desk_page_defines_every_app_global_the_note_card_calls() -> None:
    page = _page_files()
    available: set[str] = set()
    for f in page:
        text = _strip(f.read_text(encoding="utf-8"))
        available |= _top_level(text) | _window_names(text)
    app = {f.name for f in page}
    defined_elsewhere: set[str] = set()
    for f in (FRONT / "js").glob("*.js"):
        if f.name not in app:
            defined_elsewhere |= _top_level(_strip(f.read_text(encoding="utf-8")))
    card = _strip((FRONT / "js/capture-card.js").read_text(encoding="utf-8"))
    card = re.sub(r"(?s)(['\"`])(?:\\.|(?!\1)[^\\])*?\1", "''", card)
    used = {n for n in defined_elsewhere - available if re.search(rf"(?<![\w.$]){re.escape(n)}\b(?!\s*:)", card)}
    # a name the card declares or ensures itself, or a lazy call behind `typeof`, is not a missing global
    used -= UNREACHED
    used = {n for n in used if not re.search(rf"typeof {re.escape(n)}\b", card)}
    assert not used, f"capture-card.js calls app globals the desk page never loads: {sorted(used)}"
