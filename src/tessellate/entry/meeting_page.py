"""The parts of a meeting note the meeting page shows and writes back (L-general-8509).

The note stays ordinary markdown. An agenda point is a numbered line, its time
and state in brackets (`1. Cabinet (10 min)`, done `(10 min, done)`, timed
`(10 min, took 12)`), never a task line, which would list it as an outstanding
task everywhere. A point's notes are a `### <point>` block under Notes. A write
touches only the parts that changed, and every line the page does not read
(a sub-bullet, a paragraph, another heading) stays where it was.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import datetime

from tessellate.entry import meetings as shape
from tessellate.entry.meetings import one_line, read_point, write_point

_POINT_HEADING = re.compile(r"^###[ \t](.+)$")
_NUMBERED = re.compile(r"(\d{1,3})[.)][ \t]")


def _trimmed(lines: list[str]) -> list[str]:
    first, last = 0, len(lines)
    while first < last and not lines[first].strip():
        first += 1
    while last > first and not lines[last - 1].strip():
        last -= 1
    return lines[first:last]


def _item_words(line: str) -> str | None:
    """A top-level bullet's words: not indented, not a task, not an empty placeholder."""
    if line[:1] in (" ", "\t") or shape._task_words(line) is not None:
        return None
    words = shape._bullet_words(line)
    return words.strip() if words and words.strip() else None


def _list(body: list[str]) -> tuple[list[str], list[dict]]:
    """A section's list: the lines before its first item, and each item with the indented lines under it (`sub`,
    which travel with it) and the unindented ones after (`loose`, which stay whatever happens to it)."""
    head: list[str] = []
    items: list[dict] = []
    for line in _trimmed(body):
        words = _item_words(line)
        if words is not None:
            items.append({"raw": line, "words": words, "sub": [], "loose": []})
        elif shape._is_placeholder(line.rstrip()):
            continue
        elif not items:
            head.append(line)
        elif not items[-1]["loose"] and (not line.strip() or line[0] in " \t"):
            items[-1]["sub"].append(line)
        else:
            items[-1]["loose"].append(line)
    return head, items


def _body(content: str, section: str) -> list[str]:
    span = shape._sections(content).get(section)
    return content.split("\n")[span[0] : span[1]] if span else []


def _set_body(content: str, section: str, body: list[str]) -> str:
    """The text with `section`'s lines replaced; a missing section goes in before the first later one, or at the end."""
    lines = content.split("\n")
    spans = shape._sections(content)
    body = _trimmed(body)
    inner = ["", *body, ""] if body else [""]
    span = spans.get(section)
    if span:
        return "\n".join([*lines[: span[0]], *inner, *lines[span[1] :]])
    if not body:
        return content
    later = [spans[name][0] - 1 for name in shape.SECTIONS[shape.SECTIONS.index(section) + 1 :] if name in spans]
    if later:
        at = min(later)
        return "\n".join([*lines[:at], f"## {section}", *inner, *lines[at:]])
    return f"{content.rstrip()}\n\n## {section}\n\n" + "\n".join(body) + "\n"


def _note_blocks(body: list[str]) -> tuple[list[str], list[dict]]:
    """The general notes, and each `###` block: its name, its heading line and the lines under it."""
    general: list[str] = []
    blocks: list[dict] = []
    for line in body:
        heading = _POINT_HEADING.match(line)
        name = shape.heading_words(heading[1]).strip(" \t") if heading else ""
        if name:
            blocks.append({"name": name, "head": line, "lines": []})
        elif blocks:
            blocks[-1]["lines"].append(line)
        else:
            general.append(line)
    return general, blocks


def _shown(lines: list[str]) -> str:
    """Note lines as the page edits them: a heading the page escaped is shown as typed."""
    return "\n".join(re.sub(r"^\\(?=#{1,3}[ \t])", "", line) for line in _trimmed(lines))


def _stored(text: str) -> list[str]:
    """Typed notes as lines: a heading of level 3 or above would end the block or the section, so it is escaped."""
    typed = str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return _trimmed([re.sub(r"^(?=#{1,3}[ \t])", r"\\", line) for line in typed])


def _key(name: str) -> str:
    return one_line(name).casefold()


def _matched(points: list[str], blocks: list[dict]) -> list[dict | None]:
    """Each point's `###` block: the nth point of a name takes the nth block of it."""
    free: dict[str, list[dict]] = {}
    for block in blocks:
        free.setdefault(_key(block["name"]), []).append(block)
    return [free[_key(name)].pop(0) if free.get(_key(name)) else None for name in points]


def _inline_decisions(content: str) -> list[str]:
    """"Decisions: a; b" lines outside the section: shown, and edited only as text."""
    start, lines = shape._body_offset(content)
    span = shape._sections(content).get(shape.DECISIONS, (0, 0))
    return shape._inline([line if not span[0] <= at < span[1] else "" for at, line in enumerate(lines)], start, shape.DECISIONS)


def read_page(content: str) -> dict:
    """`{"agenda", "notes", "extra", "decisions"}`. An item's `key` is its place in the text, which a write names."""
    content = str(content or "")
    agenda = _list(_body(content, shape.AGENDA))[1]
    general, blocks = _note_blocks(_body(content, shape.NOTES))
    points = [read_point(item["words"]) for item in agenda]
    matched = _matched([p["text"] for p in points], blocks)
    used = {id(block) for block in matched if block}
    return {
        "agenda": [
            {"key": key, **point, "notes": _shown(block["lines"]) if block else "", "sub": "\n".join(_trimmed(item["sub"]))}
            for key, (item, point, block) in enumerate(zip(agenda, points, matched))
        ],
        "notes": _shown(general),
        "extra": [{"name": b["name"], "text": _shown(b["lines"])} for b in blocks if id(b) not in used],
        "decisions": [
            {"key": key, "text": item["words"], "fixed": False}
            for key, item in enumerate(_list(_body(content, shape.DECISIONS))[1])
        ]
        + [{"key": None, "text": text, "fixed": True} for text in _inline_decisions(content)],
    }


def _old(items: list, key: object) -> object:
    return items[key] if isinstance(key, int) and 0 <= key < len(items) else None


def _agenda_lines(head: list[str], old: list[dict], points: list[dict]) -> list[str]:
    out = list(head)
    kept = {id(_old(old, p.get("key"))) for p in points}
    #: A removed point's own lines go with it; a paragraph that happened to follow it stays.
    out += [line for item in old if id(item) not in kept for line in item["loose"]]
    for number, point in enumerate(points, 1):
        item = _old(old, point.get("key"))
        sub = item["sub"] if item and point.get("sub") is None else str(point.get("sub") or "").split("\n")
        if item and read_point(item["words"]) == _values(point):
            marker = _NUMBERED.match(item["raw"])
            raw = item["raw"] if not marker or int(marker[1]) == number else f"{number}. {item['words']}"
        else:
            raw = f"{number}. {write_point(point)}"
        out += [raw, *_trimmed(sub), *(item["loose"] if item else [])]
    return out


def _values(point: dict) -> dict:
    return {"text": one_line(point["text"]), "minutes": point.get("minutes"), "done": bool(point.get("done") or point.get("took") is not None), "took": point.get("took")}


def _edit_block(block: dict, item: dict | None, name: str, notes: str | None, dropped: set[int]) -> bool:
    """A point's `###` block brought up to its name and notes; whether anything changed."""
    changed = False
    if item and item["text"] != name:
        block["head"], block["name"], changed = f"### {name}", name, True
    if notes is not None and notes != _shown(block["lines"]):
        changed = True
        block["lines"] = ["", *_stored(notes), ""]
        if not _stored(notes):
            dropped.add(id(block))
    return changed


def _block_of(point: dict, item: dict | None, matched: list, blocks: list[dict]) -> dict | None:
    """The point's block. A new point takes a left-over one of its name, so undoing a removal finds its notes again."""
    if item:
        return matched[point["key"]]
    name = _key(one_line(point["text"]))
    return next((b for b in blocks if _key(b["name"]) == name and all(b is not m for m in matched)), None)


def _write_agenda(content: str, points: list[dict]) -> str:
    """The agenda and each point's notes: a renamed point renames its heading, and a removed point's notes stay."""
    head, old = _list(_body(content, shape.AGENDA))
    points = [p for p in points if one_line(p.get("text", ""))]
    was = read_page(content)["agenda"]
    notes = _point_notes(content, was, points)
    same_order = [p.get("key") for p in points] == [p["key"] for p in was]
    if not same_order or [_values(p) for p in points] != [_values(p) for p in was]:
        content = _set_body(content, shape.AGENDA, _agenda_lines(head, old, points))
    return content if notes is None else _set_body(content, shape.NOTES, notes)


def _point_notes(content: str, was: list[dict], points: list[dict]) -> list[str] | None:
    """The Notes section's lines with each point's `###` block brought up to date, or None when nothing changed."""
    general, blocks = _note_blocks(_body(content, shape.NOTES))
    matched = _matched([p["text"] for p in was], blocks)
    added: list[list[str]] = []
    dropped: set[int] = set()
    changed = False
    for point in points:
        name = one_line(point["text"])
        item = _old(was, point.get("key"))
        block = _block_of(point, item, matched, blocks)
        notes = point.get("notes")
        if block is not None:
            changed = _edit_block(block, item, name, notes, dropped) or changed
        elif notes and _stored(notes):
            changed = True
            added.append([f"### {name}", "", *_stored(notes), ""])
    if not changed:
        return None
    body = list(general)
    for block in blocks:
        if id(block) not in dropped:
            body += [block["head"], *block["lines"]]
    for lines in added:
        body += ["", *lines]
    return body


def _write_notes(content: str, text: str) -> str:
    general, blocks = _note_blocks(_body(content, shape.NOTES))
    if text == _shown(general):
        return content
    body = _stored(text)
    for block in blocks:
        body += ["", block["head"], *block["lines"]]
    return _set_body(content, shape.NOTES, body)


def _write_decisions(content: str, decisions: list[dict]) -> str:
    head, old = _list(_body(content, shape.DECISIONS))
    wanted = [d for d in decisions if not d.get("fixed") and one_line(d.get("text", ""), 2_000)]
    if [(d.get("key"), one_line(d["text"], 2_000)) for d in wanted] == [(k, one_line(i["words"], 2_000)) for k, i in enumerate(old)]:
        return content
    kept = {id(_old(old, d.get("key"))) for d in wanted}
    out = list(head) + [line for item in old if id(item) not in kept for line in item["loose"]]
    for decision in wanted:
        item = _old(old, decision.get("key"))
        words = one_line(decision["text"], 2_000)
        raw = item["raw"] if item and one_line(item["words"], 2_000) == words else f"- {words}"
        out += [raw, *(item["sub"] + item["loose"] if item else [])]
    return _set_body(content, shape.DECISIONS, out)


def _task_line(line: str, text: str, done: bool) -> str:
    """A task line with new words or a new tick, its indent and bullet kept."""
    at = line.index("[")
    words = shape._task_words(line) or ""
    words = words if shape.strip_cite(words) == text else text
    return f"{line[:at]}[{'x' if done else ' '}] {words}"


def _rewritten(line: str, action: dict) -> str:
    """A task line as the page now has it: itself when neither its words nor its tick changed."""
    head = shape._TASK_HEAD.match(line.lstrip(" \t"))
    text = one_line(action["text"], 2_000)
    was = shape.strip_cite((shape._task_words(line) or "").strip())
    same = one_line(was, 2_000) == text and (head[1] in "xX") == bool(action.get("done"))
    return line if same or not text else _task_line(line, text, bool(action.get("done")))


def _write_actions(content: str, actions: list[dict]) -> str:
    """Tasks by their line: changed ones rewritten, missing ones removed, new ones under Action items."""
    start, lines = shape._body_offset(content)
    present = {i for i in range(start, len(lines)) if shape.strip_cite((shape._task_words(lines[i]) or "").strip())}
    wanted = {a["line"]: a for a in actions if a.get("line") in present}
    out: list[str] = []
    for index, line in enumerate(lines):
        if index not in present:
            out.append(line)
        elif index in wanted:
            out.append(_rewritten(line, wanted[index]))
    content = "\n".join(out)
    new = [a for a in actions if a.get("line") is None and one_line(a.get("text", ""), 2_000)]
    lines_new = [f"- [{'x' if a.get('done') else ' '}] {one_line(a['text'], 2_000)}" for a in new]
    return shape.append_to_section(content, shape.ACTIONS, lines_new)


def write_page(
    content: str,
    agenda: list[dict] | None = None,
    notes: str | None = None,
    decisions: list[dict] | None = None,
    actions: list[dict] | None = None,
) -> str:
    """The text with the given parts written; a part left None, or unchanged, is not touched. Tasks go first, since
    they are named by line numbers of the text they were read from."""
    content = str(content or "")
    if actions is not None:
        content = _write_actions(content, actions)
    if agenda is not None:
        content = _write_agenda(content, agenda)
    if notes is not None:
        content = _write_notes(content, notes)
    if decisions is not None:
        content = _write_decisions(content, decisions)
    return content


def tidy(content: str) -> str:
    """Finish: no empty task or bare bullet in the meeting's four parts, and no heading with nothing under it."""
    content = str(content or "")
    for section in shape.SECTIONS:
        span = shape._sections(content).get(section)
        if not span:
            continue
        lines = content.split("\n")
        body = [line for line in lines[span[0] : span[1]] if not (line.strip() and shape._is_placeholder(line.rstrip()))]
        if section == shape.NOTES:
            general, blocks = _note_blocks(body)
            body = list(general)
            for block in blocks:
                if _trimmed(block["lines"]):
                    body += [block["head"], *block["lines"]]
        if body == lines[span[0] : span[1]]:
            continue
        if _trimmed(body):
            content = _set_body(content, section, body)
        else:
            content = "\n".join([*lines[: span[0] - 1], *lines[span[1] :]])
    for section in shape.SECTIONS:
        span = shape._sections(content).get(section)
        if span and not _trimmed(content.split("\n")[span[0] : span[1]]):
            lines = content.split("\n")
            content = "\n".join([*lines[: span[0] - 1], *lines[span[1] :]])
    return content.rstrip("\n") + "\n"


def as_read(text: str, now: datetime, known: Iterable[str] = ()) -> dict:
    """An action's words as a person reads them: `what`, the `owner` named and the `due` as written ("by Monday")."""
    from tessellate.ai.recognise import recognise

    known = list(dict.fromkeys(known))
    owner = shape._OWNER.search(text)
    name, mention = (_whole(owner[1], text[owner.start(1) :], known) if owner else (None, ""))
    due = next((s for s in recognise(text, now=now, tense="future") if s.kind in {"date", "datetime"} and s.rank == 0), None)
    what, said = text.strip(), ""
    if due:
        before = what[: due.start].rstrip()
        lead = before.rpartition(" ")[2].lower()
        start = len(before) - len(lead) if lead in ("by", "on", "before", "due", "at") else due.start
        said = what[start : due.end]
        what = f"{what[:start].rstrip()} {what[due.end:].lstrip()}".strip()
    if owner:
        what = what.removesuffix(mention).rstrip(" ,") if what.endswith(mention) else what
    return {"what": what.rstrip(" ,") or text, "owner": name or _starts_with(text, known), "due": said}


def _whole(name: str, rest: str, known: list[str]) -> tuple[str, str]:
    """Who `@name` is, by the whole name of somebody known, and the mention as written. "@Tom", "@Tom Okafor" and
    "Tom Okafor to ..." are one person; two Toms leave "@Tom" as it is."""
    for full in sorted(known, key=len, reverse=True):
        if found := re.match(rf"{re.escape(full)}(?![\w'-])", rest, re.IGNORECASE):
            return full, f"@{found[0]}"
    firsts = [full for full in known if full.split(" ")[0].casefold() == name.casefold()]
    return (firsts[0] if len(firsts) == 1 else name), f"@{name}"


def _starts_with(text: str, known: Iterable[str]) -> str | None:
    """"Tom to send it", of somebody kept in the contacts who was not marked as there: theirs, not yours. Only the name
    as written and a verb of intent, so "Mark tasks as done" is nobody's."""
    names = {n for person in known for n in (person, person.split(" ")[0]) if n}
    for name in sorted(names, key=len, reverse=True):
        if re.match(rf"{re.escape(name)} (?:to|will|can|should|must|has to|needs to|is going to)\b", text):
            return _whole(name, name, list(known))[0]
    return None
