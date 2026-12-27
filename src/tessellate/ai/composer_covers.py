"""What do I need to study for accounting: what the notes say an assessment covers (L-chat-741, L-chat-1894).

Read before the open-items reader, which answered "No checklist in your notes
about accounting has anything left to tick" though the Mid sem note says it
covers weeks 1 to 6. The subject is matched by name or by the unit codes the
notes use for it (`glossary`)."""

from __future__ import annotations

import re

from tessellate.ai import composer_lists, glossary

_ASK = re.compile(
    r"^(?:so |and |ok |okay )?(?:what (?:do|should|will|must) i (?:still )?(?:need to |have to |got to )?"
    r"(?:study|revise|learn|prepare)|what(?:'s| is) on (?:the |my )?(?=[\w &'-]+ (?:exam|test|quiz)\b))\s*(?:for |about |on )?(?P<x>[\w &'-]+?)\s*[?.!]*$",
    re.I,
)
#: A sentence that says what to study: what an assessment covers, its topics, chapters or weeks.
_COVERS = re.compile(r"\b(?:covers?|covering|topics?|chapters?|syllabus|revise|study (?:the|weeks?|chapters?)|weeks? \d+ (?:to|-) \d+)\b", re.I)
_IT = re.compile(r"^(?:it|this|the exam)\s+(?=covers?\b)", re.I)
_TRAILING = re.compile(r"\s+(?:exam|exams|test|tests|unit|subject|course|class)$", re.I)


def _names(subject: str, views: list) -> tuple[str, list[str]]:
    """The subject's own word and every name it goes by in these notes."""
    units = glossary.learn_units(str(v.note.get("content") or "") for v in views)
    word, codes = glossary.named_unit(subject, units)
    return (word or subject), [subject, *codes]


def _names_any(view, names: list[str]) -> bool:  # noqa: ANN001
    content = str(view.note.get("content") or "").lower()
    return any(re.search(rf"\b{re.escape(n.lower())}\b", content) for n in names)


def _covering(view) -> list[tuple]:  # noqa: ANN001
    """The note's sentences that say what an assessment covers, each said with the note's name."""
    title = composer_lists._title(view) if view.titled else ""  # noqa: SLF001
    out, before = [], ""
    for s in view.sentences:
        if s.kind != "prose":
            continue
        text = s.text.strip().rstrip(".")
        if _COVERS.search(s.text):
            if title:
                said = _IT.sub(f"the {title.lower()} ", text) if _IT.match(text) else f"{title}: {text}"
            elif _IT.match(text):
                #: No title to name "it" by: the sentence before says what it is.
                said = f"{before}, and it {_IT.sub('', text)}" if before else _IT.sub("the exam ", text)
            else:
                said = text
            out.append((said, view, s))
        before = text
    return out


def answer(out, q: str, views: list) -> bool:  # noqa: ANN001
    """Each covering sentence of the notes on the subject, in one lead line; False when none."""
    found = _ASK.match(" ".join(q.split()))
    if not found:
        return False
    subject = _TRAILING.sub("", found.group("x").strip())
    subject = subject if re.search(r"\d", subject) else subject.lower()
    word, names = _names(subject, views)
    said = [line for view in sorted(views, key=lambda v: v.rank) if _names_any(view, names) for line in _covering(view)]
    if not said:
        return False
    codes = [n for n in names[1:] if n.lower() != subject]
    #: "ACC2100: need to study chapters 4 to 7" under "For ACC2100": the label is said once.
    own = re.compile(rf"^(?:{'|'.join(map(re.escape, names))}):\s*", re.I)
    said = [(own.sub("", text), view, s) for text, view, s in said]
    label = f"{', '.join(codes)} ({word})" if codes else word
    line = f"For {label}, {'; '.join(t for t, _, _ in said[:4])}."
    out.lines.append(line)
    for _, view, s in said[:4]:
        composer_lists._cite(out, view, s, line)  # noqa: SLF001
    return True
