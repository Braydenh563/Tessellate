"""Reading a note back as it was written (composer audit 2026-12-12 row 17,
L-chat-486).

"read me the chickpea curry recipe" and "show me my project sync note" name
one titled note: its own structure is said in order, each heading over its
own lines, every item, numbered steps kept numbered, capped by length (never
by an item count) with "Say more for the rest". "what was decided in the
project sync" is that note's Decisions section whole, and "what does Lena
need to do" every line that opens on "Lena:". No model; the same lines reach
a model through `composer_digest.exact`.
"""

from __future__ import annotations

import re

from tessellate.ai import composer_frame, realise
from tessellate.core import task_line
from tessellate.core.lazyre import lazy_compile

#: "read me the chickpea curry recipe", "show me my goals". "what is in the Sara note" keeps its own reading: it asks what
#: the note holds, not for it back whole.
_READ = lazy_compile(r"^(?:can you |please )?(?:read|show)(?: me| out| back)? (?:my |the )?(.+?)$")
#: Words that name the kind of note, not which one ("recipe", "note").
_KIND = frozenset({"note", "notes", "recipe", "list", "page", "again", "please", "back", "out"})
#: "what was decided in the project sync", "what did we decide at the project sync".
_DECIDED = lazy_compile(r"^what (?:(?:was|got) decided|did (?:we|i|you) decide) (?:in|at|during) (?:my |the )?(.+?)(?: note| meeting)?$")
#: "what does Lena need to do", "what does Sam have to do".
_TO_DO = lazy_compile(r"^what (?:does|do|did|should) ([a-z][\w'-]+) (?:need to|have to|has to|must|need) do$")
#: Past this many characters the rest waits for "say more".
_ROOM = 1400


def answer(out, question: str, views: list) -> bool:  # noqa: ANN001
    """Say the note, the section or the person's lines asked for; False when
    `question` asks none of these or no note matches."""
    q = " ".join(re.sub(r"[?!.]+$", "", (question or "").strip().lower()).split())
    if m := _TO_DO.match(q):
        return _actions(out, m.group(1), views)
    if m := _DECIDED.match(q):
        return _section(out, m.group(1), "decision", views)
    if m := _READ.match(q):
        return _read(out, m.group(1), views, said_read=not q.startswith("what"))
    return False


def _named(subject: str, views: list):  # noqa: ANN001, ANN202
    """The one titled note whose title holds every word of `subject`, the
    closest title first; None when none does or two tie."""
    wanted = [w for w in re.findall(r"[a-z0-9']+", subject) if w not in _KIND]
    if not wanted:
        return None
    found = []
    for view in views:
        content = str(view.note.get("content") or "")
        if composer_frame.name_of({"content": content}).startswith("“"):
            continue  # a title-less note is not one a title names
        title = composer_frame.note_title(content)
        words = re.findall(r"[a-z0-9']+", title.lower())
        if all(any(t == w or t.rstrip("s") == w.rstrip("s") for t in words) for w in wanted):
            found.append((len(words) - len(wanted), view, title))
    found.sort(key=lambda f: f[0])
    if not found or (len(found) > 1 and found[0][0] == found[1][0]):
        return None
    return found[0][1], found[0][2]


def _blocks(content: str) -> list[list[str]]:
    """The note's body below its title as blocks: a heading opens one, and a
    block keeps its own lines in order, markup said plainly."""
    lines = content.strip().splitlines()[1:]
    blocks: list[list[str]] = [[]]
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if heading := re.match(r"^#{1,6}\s+(.+)$", line):
            blocks.append([f"**{heading.group(1).strip()}**"])
            continue
        box = task_line.read(line)
        line = f"- [{box[2].lower()}] {box[3]}" if box and box[3] else re.sub(r"^[*]\s+", "- ", line)
        blocks[-1].append(line)
    return [b for b in blocks if b]


#: A note in the first person ("Sara is my sister"): retold as "your sister", never read back as "my".
_FIRST_PERSON = lazy_compile(r"\b(?:I|I'm|I've|my|me|mine)\b")


def _retold(blocks: list[list[str]], said_read: bool) -> bool:
    """One line of prose is the digest's to retell (L-chat-620): "what is in my running plan" gives
    its days outside the quote, and "read the Sara note" says "your sister". Only a note with its own
    structure, or plain third-person prose asked to be read, is read back whole."""
    if len(blocks) > 1 or len(blocks[0]) > 1 or re.match(r"^(?:\*\*|- |\d+\. )", blocks[0][0]):
        return False
    return not said_read or bool(_FIRST_PERSON.search(blocks[0][0]))


def _read(out, subject: str, views: list, said_read: bool = True) -> bool:  # noqa: ANN001
    if subject.split()[-1] == "note":
        return False  # "read the Sara note" is a note named by its word, said in its own voice (L-chat-481 keeps it)
    got = _named(subject, views)
    if got is None:
        return False
    view, title = got
    blocks = _blocks(str(view.note.get("content") or ""))
    if not blocks or _retold(blocks, said_read):
        return False
    said, size = [], 0
    for block in blocks:
        text = "\n".join(block)
        if said and size + len(text) > _ROOM:
            said.append("Say more for the rest.")
            break
        said.append(text)
        size += len(text)
    lead = f"**{title}**, as you wrote it:"
    out.lines.append(lead + "\n\n" + "\n\n".join(said))
    _cite(out, view, lead)
    return True


def _section(out, subject: str, kind: str, views: list) -> bool:  # noqa: ANN001
    got = _named(subject, views)
    if got is None:
        return False
    view, title = got
    for block in _blocks(str(view.note.get("content") or "")):
        if block[0].startswith("**") and kind in block[0].lower() and len(block) > 1:
            items = block[1:]
            noun = f"{kind}{'s' if len(items) != 1 else ''}"
            lead = f"{realise.count_word(len(items)).capitalize()} {noun} in your {title} note:"
            out.lines.append(lead + "\n\n" + "\n".join(i if i.startswith("- ") else f"- {i}" for i in items))
            _cite(out, view, lead)
            return True
    return False


def _actions(out, name: str, views: list) -> bool:  # noqa: ANN001
    """"Lena needs to update the roadmap and email the beta testers." from the
    lines that open on "Lena:", in every note found."""
    said, first = [], None
    label = re.compile(rf"^[^\S\n]*(?:[-*]\s+(?:\[[ xX]\]\s+)?)?{re.escape(name)}\s*:\s*(.+?)\.?\s*$", re.I | re.M)
    for view in views:
        for found in label.finditer(str(view.note.get("content") or "")):
            what = found.group(1)
            said.append(what[:1].lower() + what[1:] if what[1:2].islower() else what)
            first, name = first or view, found.group(0).strip().lstrip("-* ").split(":")[0].strip()
    if not said or first is None:
        return False
    line = f"{name} needs to {realise.join_items(said)}."
    out.lines.append(line)
    _cite(out, first, line)
    return True


def _cite(out, view, line: str) -> None:  # noqa: ANN001
    from tessellate.ai import composer_lists

    sentence = next((s for s in view.sentences if s.kind in ("prose", "item", "task")), None) or (view.sentences[0] if view.sentences else None)
    if sentence is not None:
        composer_lists._cite(out, view, sentence, line)  # noqa: SLF001
