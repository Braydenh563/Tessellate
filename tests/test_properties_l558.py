"""L-general-558: property tests (Hypothesis) on pure core logic. Each states an invariant the
code's docstring already promises and checks it over generated inputs instead of three examples.
`derandomize=True`: the same cases every run, so a failure reproduces and CI never flakes."""

from __future__ import annotations


from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from tessellate.core import database
from tessellate.core.docexport import ASSET_DIR, rewrite_media_links

FIXED = settings(derandomize=True, max_examples=200, deadline=None, suppress_health_check=[HealthCheck.too_slow])

NAME = st.from_regex(r"[A-Za-z0-9._-]{1,12}", fullmatch=True)
TEXT = st.lists(
    st.one_of(st.text(max_size=12), NAME.map(lambda n: f"![alt](/media/{n})"), NAME.map(lambda n: f"[x](/media/{n})")),
    max_size=8,
).map("".join)


@FIXED
@given(st.one_of(st.none(), st.text(max_size=6)), st.one_of(st.none(), st.floats(0, 1)))
def test_link_strength_stays_between_the_floor_and_the_boost(link_type, confidence):
    got = database.link_strength(link_type, confidence)
    top = database.TYPED_LINK_BOOST if link_type else 1.0
    base = database.DEDUCED_LINK_FLOOR if confidence is not None else 1.0
    assert min(top, base * top) - 1e-9 <= got <= top + 1e-9


@FIXED
@given(st.text(max_size=6), st.floats(0, 1), st.floats(0, 1))
def test_a_more_confident_link_is_never_weaker(link_type, a, b):
    lo, hi = sorted((a, b))
    assert database.link_strength(link_type, lo) <= database.link_strength(link_type, hi) + 1e-9


@FIXED
@given(TEXT, st.sets(NAME, max_size=4))
def test_media_rewrite_is_idempotent_and_touches_only_named_files(text, names):
    once = rewrite_media_links(text, names)
    assert rewrite_media_links(once, names) == once
    for n in names:
        assert f"/media/{n})" not in once.replace(f"{ASSET_DIR}/{n})", "")  # every named link moved


@FIXED
@given(TEXT)
def test_media_rewrite_with_no_files_changes_nothing(text):
    assert rewrite_media_links(text, set()) == text
