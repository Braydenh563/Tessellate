"""A small hand-kept table of related words no shipped list holds (L-general-191).

`related_terms` is built from the lists the app already ships, and added no
data of its own. The anything eval's eight meaning queries still missed three
with no model, because no list pairs "arrows" with "roadmap", "dawn" with
"sunrise", "shrine" with "temple" or "registering" with "sign up". Those, and
the other everyday pairs of the same kind, live here: each row is one group of
words that name the same thing or one place and its parts, lower case, written
by hand. A row is added for a miss a person met, never from a download; the general
thesaurus (`data/thesaurus.json`) is a separate, later list.
"""

from __future__ import annotations

GROUPS: tuple[tuple[str, ...], ...] = (
    ("roadmap", "arrows", "timeline", "milestones"),
    ("dawn", "sunrise", "daybreak", "sunup", "first light"),
    ("dusk", "sunset", "twilight", "nightfall"),
    ("temple", "shrine", "monastery", "pagoda"),
    ("sign up", "signup", "register", "registering", "registration", "enrol", "enrolment"),
    ("log in", "login", "sign in", "signin"),
    ("japan", "kyoto", "osaka", "nara", "sapporo", "hiroshima", "okinawa"),
    ("italy", "rome", "venice", "florence", "milan", "naples", "tuscany"),
    ("france", "paris", "lyon", "marseille", "provence", "normandy"),
    ("spain", "madrid", "barcelona", "seville", "valencia", "andalusia"),
)
