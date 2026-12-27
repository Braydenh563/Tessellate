"""What a source says of itself, read from its web address or its DOI, to fill in a citation (L-documents-9601).

A DOI answers with its own record (CSL JSON, which Crossref and DataCite both send for the doi.org address), a page with
the tags in its head. Only the address is sent, by the clipper's own checked and pinned walk; the route
(`routes_webclip.source`) asks the web switch first.
"""

from __future__ import annotations

import re

from tessellate.core import webclip
from tessellate.core.jsontext import json_dict

#: Case is nothing to a DOI, and the full stop or bracket a sentence puts after one is not part of it.
_DOI = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>{}|\\^\[\]`]+)", re.IGNORECASE)
_RECORD = "application/vnd.citationstyles.csl+json"
_RESOLVER = "https://doi.org/"
#: The kinds of work whose place is a publisher, not something they stand inside.
_WHOLE = {"book", "monograph", "report", "thesis", "dissertation", "dataset", "software", "standard"}


def doi_in(said: str) -> str:
    """The DOI in what was typed or pasted (`doi:10.1000/x`, its address, or bare), "" for none."""
    found = _DOI.search(said or "")
    if not found:
        return ""
    doi = found.group(1).rstrip(".,;:'")
    while doi.endswith(")") and doi.count(")") > doi.count("("):
        doi = doi[:-1].rstrip(".,;:'")
    return doi


def _words(value: object) -> str:
    """One line of a record's field: some name it alone, some in a list; titles carry `<i>`."""
    if isinstance(value, list):
        value = value[0] if value else ""
    return " ".join(re.sub(r"</?[a-zA-Z]+[^<>]*>", "", str(value or "")).split())


def _name(person: object) -> str:
    if not isinstance(person, dict):
        return ""
    family = " ".join(_words(person.get(k)) for k in ("non-dropping-particle", "family") if person.get(k))
    given = _words(person.get("given"))
    return f"{family}, {given}" if family and given else family or _words(person.get("literal") or person.get("name")) or given


def _day(record: dict) -> str:
    for field in ("issued", "published-print", "published-online", "created"):
        parts = (record.get(field) or {}).get("date-parts") if isinstance(record.get(field), dict) else None
        day = parts[0] if isinstance(parts, list) and parts and isinstance(parts[0], list) else []
        if day and str(day[0]).isdigit():
            return "-".join(str(n).zfill(2) for n in day[:3] if str(n).isdigit())
    return ""


def of_record(record: dict, doi: str) -> dict[str, str]:
    """A CSL record in the names a clipped page's properties have (`webclip.FACTS`), with its title and address."""
    journal = "" if record.get("type") in _WHOLE else _words(record.get("container-title"))
    first, _, last = _words(record.get("page")).partition("-")
    said = {
        "title": _words(record.get("title")),
        "author": "; ".join(filter(None, map(_name, record.get("author") or record.get("editor") or []))),
        "published": _day(record),
        "site": _words(record.get("publisher")),
        "journal": journal,
        "volume": webclip.place_in(_words(record.get("volume")), _words(record.get("issue")), first, last) if journal else "",
        "source": f"{_RESOLVER}{doi}",
    }
    return {k: v for k, v in said.items() if v}


def look_up(said: str) -> dict[str, str]:
    """The facts of the source at a DOI or a web address (raises `webclip.ClipRefused`, in words for a person)."""
    if doi := doi_in(said):
        try:
            record = json_dict(webclip.fetch_record(f"{_RESOLVER}{doi}", _RECORD))
        except webclip.ClipRefused as why:
            if why.__cause__ is not None and getattr(getattr(why.__cause__, "response", None), "status_code", 0) == 404:
                raise webclip.ClipRefused(f"Nothing is published under {doi}. Check it for a missing letter or number.", 404) from why
            raise
        if found := of_record(record, doi):
            return found
    fetched = webclip.fetch_page(said)
    extracted = webclip.extract(fetched["html"], fetched["url"])
    return {"title": extracted["title"], **extracted["facts"], "source": fetched["url"]}
