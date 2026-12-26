"""The one door XML from a file comes through (OPML, FreeMind, a rates table).
"""

from __future__ import annotations
import logging
from fastapi import HTTPException


def parse_xml_document(content: str, label: str):
    """The XML door, for both formats that come through it.

    **A document type declaration is refused outright**, before the parser
    ever sees the string. `xml.etree` does not resolve *external* entities,
    but it does expand internal ones, which is the billion-laughs shape: a
    dozen nested entity definitions turn a 1KB file into gigabytes of memory
    inside the parse call, where no size cap on the way in can see it coming.
    Nothing else in this app parses XML from anywhere, and no real OPML or
    FreeMind file needs a DTD: so the door refuses one, which is a check that
    stays correct even if the parser behind it is swapped later.

    The parser behind it is `defusedxml`, not the stdlib: the string check
    above is belt, this is braces. defusedxml refuses entity declarations at
    the parser level, and it is also the only shape CodeQL's `py/xml-bomb`
    query accepts as safe, the stdlib call was flagged as a high-severity
    alert on this PR even with the guard in front of it.

    One function rather than one per format because a second copy of a
    security check is a second copy that can drift: the FreeMind import
    arrived after the OPML one and is exactly where the DOCTYPE guard would
    otherwise have been quietly left out.
    """
    try:
        from defusedxml import ElementTree as ET
        from defusedxml.common import DefusedXmlException
    except ImportError as exc:  # a hand-rolled install that skipped requirements.txt
        raise HTTPException(
            status_code=503,
            detail=(
                f"{label} import needs a safe XML reader (the defusedxml package), "
                "which is missing from this install. Install it, then restart Tessellate."
            ),
        ) from exc

    lowered = content.lower()
    if "<!doctype" in lowered or "<!entity" in lowered:
        raise HTTPException(
            status_code=422,
            detail=(
                f"That {label} file declares a document type, which is not allowed. "
                "Remove that line and try again."
            ),
        )
    try:
        return ET.fromstring(content)
    except (ET.ParseError, DefusedXmlException) as exc:
        # The parser's own text names a line and column of the file, which is
        # for the log; the person needs to know the file is the problem.
        logging.getLogger("tessellate.whiteboard").warning("couldn't parse a %s file", label, exc_info=True)
        raise HTTPException(
            status_code=422,
            detail=f"That isn't valid {label}. Check that the file is complete and try again.",
        ) from exc
