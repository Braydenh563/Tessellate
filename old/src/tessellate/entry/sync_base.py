"""Documents, boards and files three ways: their manifest against this notebook's rows and what both had at the last sync.

The hash the other computer had then tells who changed an item since. A removed row (a drawing rubbed out) changes no
time, so the times alone would let the other side's older copy bring it back.

`held` is what this copy said then, in short hashes (`sync_extras.core`): a card on a note that never came, or that
left since, makes the two copies differ for good, and is no change made here. By it a change that writes no line in
the log is known when the other computer shuts the item away (`sync_here`); `ours` stays once there was one, for the
other computer may have taken it since and both be the same again.
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from sqlalchemy.orm import Session

from tessellate.core import sync_state
from tessellate.core.database import Entry
from tessellate.entry import sync_extras, sync_facts
from tessellate.entry.sync_segments import _find, note_sid


def key_of(kind: str, sid: str) -> str:
    return f"{kind}|{sid}"


class Base:
    """What both computers had, for one pull; `now` is what the next one compares with."""

    def __init__(self, session: Session, data_dir: Path, me: str, peer: str) -> None:
        self.session, self.data_dir, self.me, self.peer = session, data_dir, me, peer
        self.names = sync_extras.names_for(session, data_dir, me)
        self.was = sync_state.agreed(data_dir, peer)
        self.now: dict[str, dict] = {}
        self.listed: dict[str, dict] = {}

    # --- which to ask for ------------------------------------------------------

    def wanted(self, lines: list[dict]) -> tuple[dict[str, list[str]], set[str]]:
        """The sids to fetch by kind, and those changed only there (taken whatever the times)."""
        again = sync_state.behind(self.data_dir, self.peer)
        here = {key_of(x["kind"], x["sid"]): x for x in sync_extras.lines(self.session, self.data_dir, self.me)}
        self.listed = {key_of(x["kind"], x["sid"]): x for x in lines}
        out: dict[str, list[str]] = {kind: [] for kind in sync_extras.KINDS}
        force = set()
        for key, line in self.listed.items():
            mine, was = here.get(key), self.was.get(key)
            if line["hash"] and mine and mine["hash"] == line["hash"]:
                self._same(key, line, mine, was)
            elif _nothing_to_take(line, mine):
                continue
            elif _only_here(line, mine, was) and not self._closing_unseen(line):
                self.now[key] = was  # kept, or the next sync would bring theirs back
            elif mine is not None or self._may_return(line, again):
                out[line["kind"]].append(line["sid"])
                if _only_there(line, mine, was) or self._as_it_was(line, mine, was):
                    force.add(line["sid"])
        return out, force

    def _same(self, key: str, line: dict, mine: dict, was: dict | None) -> None:
        if line["kind"] == "file":
            self.now[key] = _agreed(line, mine.get("at"))
        elif was is not None and was["hash"] == line["hash"] and "held" in was:
            self.now[key] = {**_agreed(line, mine.get("at")), "held": was["held"], "ours": bool(was.get("ours"))}
        else:
            core = sync_extras.core(self._state(line["kind"], line["sid"]) or {})
            # Kept by an older version: taken there since, with nothing fetched here, it was changed here.
            ours = _ours(was, core) or (was is not None and "held" not in was and was["hash"] != line["hash"])
            self.now[key] = {**_agreed(line, mine.get("at")), "held": core, "ours": ours}

    def _closing_unseen(self, line: dict) -> bool:
        """Private there since a closing nobody here had seen when this copy was opened: nothing changed there, and it
        is read all the same (`sync_facts.privacy`)."""
        row = sync_extras.find_row(self.session, self.names, line["kind"], line["sid"]) if line.get("privacy_at") else None
        if row is None or row.is_private:
            return False
        kind = "document" if line["kind"] == "document" else "entry"
        opened = sync_facts.switches(row, sync_facts.marks(self.session, [row.id], kind)[row.id])
        return not sync_facts.knew(opened, line["privacy_at"])

    def _as_it_was(self, line: dict, mine: dict, was: dict | None) -> bool:
        """This copy differs from theirs of the last sync, and from its own of that time only by notes that are gone."""
        held = was.get("held") if was is not None and not was.get("shut") and was.get("mine") in (None, mine.get("at")) else None
        state = self._state(line["kind"], line["sid"]) if held else None
        if state is None:
            return False
        core, held = set(sync_extras.core(state)), set(held)
        return core <= held and all((sid := part.partition("@")[2]) and _find(self.session, self.me, sid) is None for part in held - core)

    def _may_return(self, line: dict, again: bool) -> bool:
        """One of this notebook's own is not fetched back, but after a backup was put back, where the log does not say
        it was deleted."""
        if line["sid"].partition(":")[0] != self.me:
            return True
        number, kind = sync_facts.own_id(line["sid"], self.me), "entry" if line["kind"] == "board" else line["kind"]
        return again and number is not None and number not in sync_facts.gone_here(self.session, kind)

    # --- what was taken ----------------------------------------------------------

    def _state(self, kind: str, sid: str) -> dict | None:
        row = sync_extras.find_row(self.session, self.names, kind, sid)
        return sync_extras.state_of(self.session, row, self.names, sid) if row is not None else None

    def changed(self, kind: str, sid: str) -> bool:
        """Whether this copy says anything it did not when both were last the same; unknown counts as changed."""
        was, state = self.was.get(key_of(kind, sid)), self._state(kind, sid)
        if was is None or state is None:
            return state is not None
        if "held" not in was:  # kept by an older version
            return was["hash"] != sync_extras.item_hash(state)
        return _ours(was, sync_extras.core(state))

    @staticmethod
    def told(kind: str, item: dict) -> list[str] | None:
        """What a readable document from there says (`sync_extras.core`), to compare this copy with; None for one that
        cannot be. Read while the item can still be left out, for one not in order raises here."""
        if kind == "board" or item.get("is_private") or item.get("withheld") is True:
            return None
        return sync_extras.core(item)

    def settle(self, kind: str, item: dict, outcome: str, ours: bool, row: Any, said: list[str] | None) -> None:  # noqa: PLR0913
        """What both have now that `item` was applied. `ours`: `changed` before that; `row`: this copy, None once gone;
        `said`: `told` of the item."""
        key = key_of(kind, item["sid"])
        line, was = self.listed[key], self.was.get(key)
        if item.get("withheld") is True:
            if was is not None and row is not None and was["hash"] != sync_extras.WITHHELD:
                # What it was in the clear tells the next sync who changed it. `shut`: it is sealed here now, so the
                # other one opening again is a change there, even where it then reads as it did.
                self.now[key] = {**was, "ours": ours, "shut": outcome != "waiting" or bool(was.get("shut"))}
        elif outcome == "waiting" and was is not None:
            self.now[key] = was  # nothing was taken: the next sync asks the same
        elif outcome in ("applied", "same") and row is not None:
            state = sync_extras.state_of(self.session, row, self.names, item["sid"])
            core = sync_extras.core(state)
            theirs = said is None or core == said
            self.now[key] = {**_agreed(line, taken=outcome == "applied"), "held": core if theirs else [],
                             "ours": ours and was is not None}

    @contextmanager
    def unmoved(self, board: Entry) -> Iterator[None]:
        """What is written to the board in here is no change made on this computer."""
        sid = note_sid(board, self.me)
        before = sync_extras.core(self._state("board", sid) or {})
        yield
        after, kept = sync_extras.core(self._state("board", sid) or {}), self.now.get(key_of("board", sid))
        if kept is not None and kept.get("held"):
            self.now[key_of("board", sid)] = {**kept, "held": sorted((set(kept["held"]) - (set(before) - set(after))) | (set(after) - set(before)))}

    def save(self) -> None:
        """Kept as the pull goes: one cut off here must not take what it took for a change made on this computer, and
        keep a second copy of each board the next time (review, 2026-12-22)."""
        sync_state.save_peer(self.data_dir, self.peer, synced={**self.was, **self.now})

    def done(self) -> None:
        """The whole pull went through: what neither lists any more is forgotten."""
        self.was = {}
        self.save()


def _ours(was: dict | None, core: list[str]) -> bool:
    if was is None or not isinstance(was.get("held"), list):
        return False
    return bool(was.get("ours")) or not set(core) <= set(was["held"])


def _nothing_to_take(line: dict, mine: dict | None) -> bool:
    """The other computer has nothing to send, this one has the file, or there is nothing here to give up."""
    if not line["hash"] or (line["kind"] == "file" and mine is not None):
        return True
    return line["hash"] == sync_extras.WITHHELD and not (mine and mine["hash"])


def _agreed(line: dict, mine: str | None = None, taken: bool = True) -> dict:
    return {"hash": line["hash"], "at": line.get("at"), "had": line.get("had", []), "mine": mine, "taken": taken}


def _only_here(line: dict, mine: dict | None, was: dict | None) -> bool:
    """Changed or removed here, and unchanged there since the last sync. One that reads as it did then may have been
    changed and put back: its time moved, or it took this very one in between (the bin moves no time). One shut away
    there is always read: whether this copy may stay open is for `sync_here.close` to say."""
    if was is None or was["hash"] != line["hash"] or was.get("shut") or line["hash"] == sync_extras.WITHHELD:
        return False
    if mine is None:
        return True
    ours = sync_extras.version(mine)
    return line.get("at") == was.get("at") and (ours not in line.get("had", []) or ours in was.get("had", []))


def _only_there(line: dict, mine: dict | None, was: dict | None) -> bool:
    """Not here, or unchanged here since the last sync, or theirs is made from this very one."""
    if mine is None:
        return True
    unchanged = was is not None and mine["hash"] == was["hash"] and was.get("mine") in (None, mine.get("at"))
    return unchanged or sync_extras.version(mine) in line.get("had", [])
