"""Whether an upload's first bytes are the picture it says it is (split from `routes_settings_transfer.py`)."""

from __future__ import annotations

import re

#: What may come before an SVG's `<svg`: an XML declaration, comments and a
#: DOCTYPE (review of #222: an editor's file with a BOM, its "Generator"
#: comment or the SVG 1.1 DOCTYPE was refused). Skipped, never trusted: what
#: follows must still be `<svg`.
_SVG_PROLOGUE = re.compile(rb"\s*(?:<\?xml[^>]{0,400}\?>|<!--.{0,4000}?-->|<!DOCTYPE[^>\[]{0,400}(?:\[[^\]]{0,4000}\])?\s*>)", re.S | re.I)
#: As much of a file as these need.
HEAD_BYTES = 16 * 1024


def is_svg(head: bytes) -> bool:
    head = head.removeprefix(b"\xef\xbb\xbf")
    at = 0
    while match := _SVG_PROLOGUE.match(head, at):
        at = match.end()
    return head[at:].lstrip().startswith(b"<svg")


def is_png(head: bytes) -> bool:
    return head.startswith(b"\x89PNG")
