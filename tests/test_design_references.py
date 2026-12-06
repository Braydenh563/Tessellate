"""Source text: the design reference is prose in docs/DESIGN.md, so the only thing to assert is that it is written.

Decision 23 (UI_MODERNISATION_PLAN 13.3): six reference reads, each naming
the pattern taken and the number it sets, and every 13.2 row citing one."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = (ROOT / "docs" / "DESIGN.md").read_text(encoding="utf-8")
PLAN = (ROOT / "docs" / "roadmap" / "UI_MODERNISATION_PLAN.md").read_text(encoding="utf-8")
REFS = ("A notes app", "A task app", "A browser", "A code editor", "A whiteboard", "HIG and Material 3")


def _section():
    m = re.search(r"^## The references \(decision 23\)\n(.*?)(?=^## )", DESIGN, re.S | re.M)
    assert m, "DESIGN.md has no 'The references (decision 23)' section"
    return m.group(1)


def test_six_reference_paragraphs_each_set_a_number():
    body = _section()
    for name in REFS:
        m = re.search(rf"^\*\*{re.escape(name)}\b[^\n]*\n?(.*?)(?=^\*\*|\Z)", body, re.S | re.M)
        assert m, f"no paragraph for {name}"
        para = m.group(0)
        assert "Sets:" in para, f"{name} names no measurement it sets"
        assert re.search(r"\d", para.split("Sets:", 1)[1]), f"{name} sets no number"


def test_every_13_2_row_cites_a_reference():
    table = PLAN.split("### 13.2 Surface by surface", 1)[1].split("### 13.3", 1)[0]
    header = next(ln for ln in table.splitlines() if ln.startswith("| Surface"))
    assert header.rstrip().endswith("| Reference |"), header
    rows = [ln for ln in table.splitlines() if ln.startswith("| ") and not ln.startswith(("| Surface", "| ---"))]
    assert len(rows) >= 17
    for row in rows:
        cell = row.rstrip().rstrip("|").rsplit("|", 1)[1].strip()
        assert any(r.lower() in cell.lower() for r in ("notes app", "task app", "browser", "code editor", "whiteboard", "HIG", "Material")), row[:60]
