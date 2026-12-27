"""A notebook written by an older release, then opened by this build: what must still be there (packaging/device_check.py).

`fill` uses only routes the last release has. On any computer, against an app already served:

    python packaging/device_upgrade.py fill http://127.0.0.1:8801 kept.json
    python packaging/device_upgrade.py compare http://127.0.0.1:8802 kept.json <data folder>
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

SECRET = "The gate code is 7741, said Marguerite"


def fill(ask) -> dict:  # noqa: ANN001
    """One of each kind of thing a person keeps, a few with a link between them: how each reads now."""
    ask("/spaces", {"name": "Allotment"})
    man = ask("/entries", {"content": "Idris Vale is the boiler man, his van is green", "tags": ["house"]})["id"]
    ask("/entries", {"content": "Ring [[Idris Vale is the boiler man, his van is green]] about the valve\n\nBefore the frost", "tags": ["house", "calls"]})
    ask("/entries", {"content": SECRET, "private": True})
    ask("/documents", {"title": "Boiler history", "content": "# Boiler\n\nFitted in 2019.\n\n- [ ] ask about the flue\n", "file_type": "md"})
    due = (dt.datetime.now(dt.UTC) + dt.timedelta(days=40)).replace(microsecond=0)
    ask("/reminders", {"text": "Service the boiler", "due_at": due.isoformat(), "entry_id": man, "recurring": "monthly"})
    ask("/whiteboard/boards", {"name": "Kitchen plan"})
    ask("/conversations", {"question": "Who is the boiler man?", "answer": "Idris Vale."})
    ask("/preferences", {"recycle_bin_days": 45, "week_start": "monday"}, "PUT")
    return state(ask)


def rows(ask, path: str) -> list[dict]:  # noqa: ANN001
    got = ask(path)
    return got if isinstance(got, list) else next(v for v in got.values() if isinstance(v, list))


def state(ask) -> dict:  # noqa: ANN001
    """What a person would look for, in the words they wrote."""
    talk = rows(ask, "/conversations")[0]["id"]
    return {
        "notes": sorted([e["content"], sorted(e["tags"]), bool(e["is_private"]), e["created_at"][:19]] for e in rows(ask, "/entries?limit=100")),
        "documents": sorted([d["title"], ask(f"/documents/{d['id']}")["content"]] for d in rows(ask, "/documents")),
        "reminders": sorted([r["text"], r["due_at"][:19], r["recurring"], r["entry_id"]] for r in rows(ask, "/reminders?include_done=true")),
        "boards": sorted(b["title"] for b in rows(ask, "/whiteboard/boards")),
        "spaces": sorted(s["name"] for s in rows(ask, "/spaces")),
        "chat": [m["content"] for m in ask(f"/conversations/{talk}")["messages"]],
        "settings": [ask("/preferences")[k] for k in ("recycle_bin_days", "week_start")],
    }


def compare(ask, kept: dict, data: Path) -> str:  # noqa: ANN001
    """This build opened the older notebook: every kind reads as it did, the database is at the newest step, Logs has no error."""
    import device_day
    import frozen_smoke

    now = json.loads(json.dumps(state(ask)))
    changed = {k: {"was": kept[k], "is": now[k]} for k in kept if kept[k] != now[k]}
    assert not changed, f"changed by the upgrade: {json.dumps(changed)[:1500]}"
    said: list[str] = []
    frozen_smoke.check_alembic(data, said.append)
    assert not said, "; ".join(said)
    assert ask("/entries", {"content": "Written after the upgrade"})["id"], "no new note could be written"
    errors = device_day.wrong(ask)
    assert not errors, f"errors in Logs after the upgrade: {errors}"
    return ", ".join(f"{len(v)} {k}" for k, v in kept.items() if isinstance(v, list)) + " as they were"


def main() -> None:
    import device_check

    what, base, file = sys.argv[1:4]
    ask = device_check.signed_in(int(base.rsplit(":", 1)[1]))
    if what == "fill":
        Path(file).write_text(json.dumps(fill(ask), indent=1), encoding="utf-8")
    else:
        print(compare(ask, json.loads(Path(file).read_text(encoding="utf-8")), Path(sys.argv[4])))


if __name__ == "__main__":
    main()
