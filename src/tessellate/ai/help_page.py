"""A Guide topic's two texts, from one source.

The owner, 2026-12-22, of the app's help: "just walls of text I cant be bothered to read". A topic's
`body` is written as a page: a sentence or two saying what the thing is for, then `## Heading` lines
(the common job first) over `- ` lines. The manual and Settings, Help draw that page
(`frontend/js/help-page.js`), and the answer's Markdown lays it out the same way.

Everything that reads a topic as prose (retrieval, the composer, a model's prompt) quotes it a sentence
at a time, so `apply` leaves the same sentences in `body` as running text: no heading, no list mark. The
page is under `page`. One source, so the two cannot drift."""

from __future__ import annotations

HEADING = "## "
LINE = "- "


def flat(page: str) -> str:
    """The page as one paragraph: its headings dropped, each line's sentences kept as written."""
    lines = (line.removeprefix(LINE).strip() for line in page.split("\n") if not line.startswith(HEADING))
    return " ".join(line for line in lines if line)


def apply(topics: list[dict]) -> None:
    for topic in topics:
        topic["page"] = topic["body"]
        topic["body"] = flat(topic["page"])


def headings(page: str) -> list[str]:
    return [line.removeprefix(HEADING) for line in page.split("\n") if line.startswith(HEADING)]


def as_markdown(page: str) -> str:
    """The page under an answer's own `###` title: its headings one level down, a blank line round each list."""
    out: list[str] = []
    for line in page.split("\n"):
        if line.startswith(HEADING):
            out.append("\n#### " + line.removeprefix(HEADING) + "\n")
        else:
            out.append(line)
    return "\n".join(out).strip()
