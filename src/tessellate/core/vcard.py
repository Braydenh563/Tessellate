"""Read and write vCard files (L-general-4687).

A .vcf file is somebody else's text: it is size and count capped, only the fields a contact keeps are read,
and a picture, logo, sound or key is skipped unread, so nothing it points at is ever fetched."""

from __future__ import annotations

import quopri
import re

from tessellate.core import birthday

MAX_BYTES = 5 * 1024 * 1024
MAX_CARDS = 2000
_SKIPPED = {"PHOTO", "LOGO", "SOUND", "KEY"}
_KINDS = {"TEL": "phone", "EMAIL": "email", "ADR": "address", "URL": "link"}
_LABELS = {"HOME": "Home", "WORK": "Work", "CELL": "Mobile", "FAX": "Fax"}
#: A free field's name and the property it is written as, both ways.
_FIELDS = {"ORG": "Organisation", "TITLE": "Job title", "NICKNAME": "Nickname"}


def _unfold(text: str) -> list[str]:
    """Logical lines: a continuation starts with a space or tab, and a quoted-printable line ending "=" runs on."""
    lines: list[list[str]] = []
    soft = False
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if soft:
            lines[-1].append(raw)
        elif raw[:1] in (" ", "\t") and lines:
            lines[-1].append(raw[1:])
        else:
            lines.append([raw])
        head = lines[-1][0]
        soft = "QUOTED-PRINTABLE" in head.split(":", 1)[0].upper() and raw.endswith("=")
        if soft:
            lines[-1][-1] = lines[-1][-1][:-1]
    return ["".join(parts) for parts in lines]


def _split(value: str, mark: str) -> list[str]:
    """`value` cut at each unescaped `mark`, with the escapes read."""
    parts = [""]
    for token in re.findall(r"\\.|[^\\]|\\$", value, flags=re.S):
        if token == mark:
            parts.append("")
        elif token[0] == "\\" and len(token) == 2:
            parts[-1] += "\n" if token[1] in "nN" else token[1]
        else:
            parts[-1] += token
    return parts


def _text(value: str) -> str:
    return _split(value, "")[0].strip()


def _property(line: str) -> tuple[str, list[str], str] | None:
    head, colon, value = line.partition(":")
    if not colon:
        return None
    name, *params = head.split(";")
    name = name.rsplit(".", 1)[-1].strip().upper()
    words = [p.upper() for p in params]
    if name in _SKIPPED:
        return None
    if any(w.endswith("QUOTED-PRINTABLE") for w in words):
        charset = next((w.split("=", 1)[1] for w in words if w.startswith("CHARSET=")), "utf-8")
        data = quopri.decodestring(value.encode("utf-8", "replace"))
        try:
            value = data.decode(charset, "replace")
        except LookupError:
            value = data.decode("utf-8", "replace")
    return name, words, value


def _label(params: list[str]) -> str:
    said = ",".join(p.removeprefix("TYPE=") for p in params)
    return next((label for word, label in _LABELS.items() if word in said.split(",")), "")


def _joined(value: str) -> str:
    return ", ".join(p.strip() for p in _split(value, ";") if p.strip())


def _detail(card: dict, name: str, params: list[str], value: str) -> None:
    said = _joined(value) if name == "ADR" else _text(value)
    said = re.sub(r"^(tel|mailto):", "", said, flags=re.I)
    if said:
        card["details"].append({"kind": _KINDS[name], "label": _label(params), "value": said[:500]})


def _field(card: dict, name: str, value: str) -> None:
    if name in _FIELDS:
        label, said = _FIELDS[name], _joined(value)
        if not said:
            return
    elif name.startswith("X-TESSELLATE-FIELD"):
        label, said = (p.strip() for p in (_split(value, ";") + [""])[:2])
        if not label:
            return
    else:
        return
    card["fields"].append({"label": label[:80], "value": said[:2000]})


def _related(card: dict, params: list[str], value: str) -> None:
    """Who else they are linked to, by name, as `write` says it; a link to another card by its id says no name."""
    kind = next((p.removeprefix("TYPE=").lower() for p in params if p.startswith("TYPE=")), "")
    other = " ".join(_text(value).split())
    if kind and other and "VALUE=TEXT" in params:
        card.setdefault("related", []).append((kind, other[:200]))


def _spelled(value: str) -> str:
    """A name from `N`'s family, given and middle parts."""
    family, given, middle = (_split(value, ";") + ["", "", ""])[:3]
    return " ".join(" ".join((given, middle, family)).split())


def _card(lines: list[tuple[str, list[str], str]]) -> dict:
    card: dict = {"name": "", "details": [], "fields": [], "birthday": "", "description": ""}
    spelled = ""
    for name, params, value in lines:
        if name == "FN":
            card["name"] = card["name"] or " ".join(_text(value).split())
        elif name == "N":
            spelled = _spelled(value)
        elif name in _KINDS:
            _detail(card, name, params, value)
        elif name == "BDAY":
            card["birthday"] = birthday.parse(_text(value))
        elif name == "RELATED":
            _related(card, params, value)
        elif name == "NOTE":
            card["description"] = _text(value)[:20_000]
        else:
            _field(card, name, value)
    card["name"] = (card["name"] or spelled)[:200]
    card["details"] = card["details"][:30]
    card["fields"] = card["fields"][:40]
    return card


def read(text: str) -> tuple[list[dict], int]:
    """`(cards, skipped)`: each card with a name; skipped counts those without one and those past `MAX_CARDS`."""
    cards: list[dict] = []
    skipped = 0
    inside: list | None = None
    for line in _unfold(text):
        mark = line.strip().upper()
        if mark == "BEGIN:VCARD":
            inside = []
        elif mark == "END:VCARD" and inside is not None:
            card = _card(inside)
            if card["name"] and len(cards) < MAX_CARDS:
                cards.append(card)
            else:
                skipped += 1
            inside = None
        elif inside is not None and (found := _property(line)):
            inside.append(found)
    return cards, skipped


def _escape(value: str) -> str:
    return str(value).replace("\\", "\\\\").replace("\r", "").replace("\n", "\\n").replace(";", "\\;").replace(",", "\\,")


def _fold(line: str) -> str:
    """At 75 octets, never through a character."""
    out, size = [""], 0
    for char in line:
        width = len(char.encode())
        if size + width > 75:
            out.append(" ")
            size = 1
        out[-1] += char
        size += width
    return "\r\n".join(out)


def write(cards: list[dict]) -> str:
    """vCard 3.0, which phones and mail programs read."""
    names = {label: prop for prop, label in _FIELDS.items()}
    kinds = {kind: prop for prop, kind in _KINDS.items()}
    types = {label: word for word, label in _LABELS.items()}
    lines: list[str] = []
    for card in cards:
        name = _escape(card["name"])
        lines += ["BEGIN:VCARD", "VERSION:3.0", f"FN:{name}", f"N:{name};;;;"]
        for row in card["details"]:
            prop = kinds[row["kind"]]
            kind = f";TYPE={types[row['label']]}" if row.get("label") in types else ""
            value = f";;{_escape(row['value'])};;;;" if prop == "ADR" else _escape(row["value"])
            lines.append(f"{prop}{kind}:{value}")
        if card.get("birthday"):
            lines.append(f"BDAY:{card['birthday']}")
        for row in card["fields"]:
            if prop := names.get(row["label"]):
                lines.append(f"{prop}:{_escape(row['value'])}")
            else:
                lines.append(f"X-TESSELLATE-FIELD:{_escape(row['label'])};{_escape(row['value'])}")
        #: RELATED is vCard 4.0 (RFC 6350 6.6.6); a 3.0 reader ignores it. "partner" is not "spouse".
        for kind, other in card.get("related", []):
            lines.append(f"RELATED;TYPE={kind};VALUE=text:{_escape(other)}")
        if card.get("description"):
            lines.append(f"NOTE:{_escape(card['description'])}")
        lines.append("END:VCARD")
    return "".join(f"{_fold(line)}\r\n" for line in lines)
