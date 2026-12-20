"""Source text: the field's confirm step needs a browser click; the server half is test_backups_api (L-general-644)."""

from __future__ import annotations

from pathlib import Path


def test_the_retention_field_asks_before_deleting_backups():
    text = (Path(__file__).resolve().parents[1] / "frontend/js/settings-controls.js").read_text(encoding="utf-8")
    start = text.index('wire("backup-retention")')
    body = text[start : text.index("renderBackups();\n    } catch", start)]
    assert "result.would_remove" in body and "confirmDialog(" in body and "confirm: true" in body
    assert body.index("confirmDialog(") < body.index("confirm: true")
