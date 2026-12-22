"""The design contract as one text: `docs/DESIGN.md` (the rules) and `docs/DESIGN_RECIPES.md` (the recipe index).

A test that asks whether a recipe is written down reads this, so a row can move between the two files."""
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"


def design_text() -> str:
    return "\n".join((DOCS / name).read_text(encoding="utf-8") for name in ("DESIGN.md", "DESIGN_RECIPES.md"))
