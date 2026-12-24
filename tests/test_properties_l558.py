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


# --- search ranking (L-general-558) ------------------------------------------------------------
from tessellate.search import rerank  # noqa: E402
from tessellate.search.scored import normalised_bm25  # noqa: E402


@FIXED
@given(st.floats(-50, 0), st.floats(-50, 0), st.floats(-50, 0))
def test_normalised_bm25_is_a_score_and_keeps_fts_order(a, b, best):
    """FTS5's bm25 is negative, lower is better. Dividing by the best of the set lands every score in [0, 1], and the
    better raw row never scores below the worse one (the order FTS5 ranked is the order shown)."""
    got_a, got_b = normalised_bm25(a, best), normalised_bm25(b, best)
    assert 0.0 <= got_a <= 1.0 and 0.0 <= got_b <= 1.0
    lo, hi = sorted((a, b))
    if best < 0:
        assert normalised_bm25(lo, best) >= normalised_bm25(hi, best) - 1e-9


@FIXED
@given(st.integers(0, 30), st.lists(st.integers(-3, 40), max_size=40))
def test_the_rerank_blend_is_a_permutation_and_the_model_cannot_drop_a_hit(count, model_order):
    """However the helper model replies, every fused hit appears exactly once after the blend."""
    order = rerank.parse_order(str(model_order), count) or []
    placed = rerank.blend(count, order)
    assert sorted(placed) == list(range(count))
    assert len(set(order)) == len(order) and all(0 <= i < count for i in order)


@FIXED
@given(st.integers(1, 30))
def test_a_reply_that_agrees_with_the_fused_order_leaves_it_alone(count):
    """The defining note leads: a model that only repeats the fused order cannot move the first hit."""
    assert rerank.blend(count, list(range(count))) == list(range(count))


@FIXED
@given(st.integers(2, 30), st.lists(st.integers(0, 29), max_size=30))
def test_a_model_that_leaves_the_top_hit_unranked_cannot_demote_it_below_second_place_alone(count, picks):
    """The fused order's first hit stays within the top two places unless the model names it low and others high."""
    order = [i for i in dict.fromkeys(picks) if 0 < i < count]
    placed = rerank.blend(count, order)
    assert placed.index(0) <= len(order)


# --- diagram layout (L-general-558) ------------------------------------------------------------
from tessellate.ai.tools.whiteboard import _diagram_tree_positions  # noqa: E402


@st.composite
def _trees(draw):
    size = draw(st.integers(1, 25))
    children: dict[str, list[str]] = {}
    for i in range(1, size):
        children.setdefault(f"n{draw(st.integers(0, i - 1))}", []).append(f"n{i}")
    return size, children


@FIXED
@given(_trees(), st.sampled_from(["tree", "radial"]))
def test_a_laid_out_diagram_places_every_node_once_and_no_two_on_one_spot(tree, layout):
    size, children = tree
    got = _diagram_tree_positions("n0", children, layout)
    assert set(got) == {f"n{i}" for i in range(size)}
    spots = {(round(x, 6), round(y, 6)) for x, y in got.values()}
    assert len(spots) == size, "two nodes share a spot"


@FIXED
@given(_trees())
def test_a_tree_layout_puts_each_child_one_column_right_of_its_parent(tree):
    _size, children = tree
    got = _diagram_tree_positions("n0", children, "tree")
    for parent, kids in children.items():
        for kid in kids:
            assert got[kid][0] > got[parent][0]


# --- migrations (L-general-558) ----------------------------------------------------------------
def test_the_migration_chain_is_one_line_from_the_baseline_to_one_head():
    """Hub 9 found two heads once (a merge left a fork). The invariant: one head, one baseline, every parent exists, and walking down from the head reaches every revision (lossless:
    no migration is orphaned, so `upgrade head` runs them all; a merge revision has two parents)."""
    from pathlib import Path

    from alembic.config import Config
    from alembic.script import ScriptDirectory

    root = Path(__file__).resolve().parents[1]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    script = ScriptDirectory.from_config(config)
    revisions = {r.revision: r for r in script.walk_revisions()}
    assert len(script.get_heads()) == 1
    assert len(script.get_bases()) == 1
    for rev in revisions.values():
        parents = rev.down_revision if isinstance(rev.down_revision, tuple) else ((rev.down_revision,) if rev.down_revision else ())
        assert all(p in revisions for p in parents), f"{rev.revision} has a parent that does not exist"
    reached = {r.revision for r in script.iterate_revisions(script.get_heads()[0], "base")}
    assert reached == set(revisions), "a migration is not under the head"


# Markdown and link parsers, and the undo bin's round trip (L-general-558, w-general9).
from datetime import datetime  # noqa: E402

from tessellate.core import undo_bin  # noqa: E402
from tessellate.entry.link_offers import _already_linked, _link  # noqa: E402
from tessellate.entry.manager_text import WIKI_LINK, strip_inline_markdown, wiki_shown, wiki_target  # noqa: E402

PLAIN = st.text(alphabet=st.characters(blacklist_characters="*_~`[]!(){}|\n", blacklist_categories=("Cs",)), max_size=40)
WORD = st.from_regex(r"[A-Za-z][A-Za-z0-9 ]{0,20}[A-Za-z0-9]", fullmatch=True)


@FIXED
@given(PLAIN)
def test_text_with_no_markers_is_left_as_it_is(text):
    assert strip_inline_markdown(text) == text


@FIXED
@given(WORD, st.sampled_from(["**{}**", "*{}*", "__{}__", "_{}_", "~~{}~~", "`{}`", "[{}](https://x.y/z)", "{{{{ink=red|{}}}}}"]))
def test_one_marker_strips_to_its_words(word, shape):
    assert strip_inline_markdown(shape.format(word)) == word


@FIXED
@given(WORD, WORD)
def test_a_written_link_names_its_target_and_shows_its_words(name, written):
    text = f"see {_link(name, written)} here"
    inner = WIKI_LINK.search(text).group(1)
    assert wiki_target(inner) == name.strip()
    assert wiki_shown(inner) == written.strip()
    assert _already_linked(text) == {name.strip().lower()}


@FIXED
@given(st.dictionaries(st.text(max_size=8), st.one_of(st.none(), st.integers(), st.text(max_size=20), st.booleans()), max_size=6))
def test_the_undo_bin_gives_back_what_it_kept(payload):
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "f.bin").write_bytes(b"\x00bytes")
        token = undo_bin.stash(root, "kind", payload, {"pic": root / "f.bin", "gone": root / "missing"})
        got, files = undo_bin.take(root, "kind", token)
        assert got == payload
        assert list(files) == ["pic"] and files["pic"].stat().st_size == len(b"\x00bytes")
        undo_bin.finish(root, token)
        assert not undo_bin._folder(root, token).exists()


@FIXED
@given(st.one_of(st.datetimes(min_value=datetime(1900, 1, 1)), st.binary(max_size=40), st.integers(), st.text(max_size=20), st.none()))
def test_a_row_value_survives_the_bin_s_json(value):
    import json

    assert undo_bin._back(json.loads(json.dumps(undo_bin._plain(value)))) == value


# Export then import: a note's markdown file comes back as the same words, category, tags and pin.
from tessellate.api.routes_settings_transfer import _parse_frontmatter  # noqa: E402
from tessellate.entry.export_folder import note_markdown  # noqa: E402

TAG = st.from_regex(r"[a-z][a-z0-9-]{0,10}", fullmatch=True)
BODY = st.text(alphabet=st.characters(blacklist_categories=("Cs", "Cc")) | st.just("\n"), min_size=1, max_size=80).filter(
    lambda t: t.strip() and not t.lstrip().startswith("-")
)


@FIXED
@given(BODY, st.from_regex(r"[A-Z][a-z]{1,10}", fullmatch=True), st.lists(TAG, max_size=4, unique=True), st.booleans())
def test_a_note_exported_as_markdown_imports_as_itself(content, category, tags, pinned):
    record = {"id": 1, "category": category, "created_at": "2026-01-02T03:04:05", "tags": tags, "pinned": pinned,
              "content": content, "sealed": False, "attachments": []}
    meta, body = _parse_frontmatter(note_markdown(record, "notes"))
    assert body.strip() == content.strip()
    assert meta.get("category") == category
    assert meta.get("tags", []) == tags
    assert bool(meta.get("pinned")) == pinned


# Search ranking (the defining note leads) and snippet clipping (L-general-558, w-general11).
from tessellate.search import snippet, title_rank  # noqa: E402

TITLE = st.text(alphabet=st.characters(whitelist_categories=("L", "N", "Zs")), max_size=20)


@FIXED
@given(TITLE)
def test_a_title_is_always_an_exact_match_for_its_own_words(title):
    if title_rank.plain(title):
        assert title_rank.tier(title, title) == title_rank.EXACT
        assert title_rank.tier(title, title.lower()) == title_rank.EXACT


@FIXED
@given(TITLE, TITLE)
def test_an_exact_title_never_ranks_below_a_prefix_title(typed, other):
    items = [("prefix", f"{typed} {other}x"), ("none", "zzzqqq"), ("exact", typed)]
    if not title_rank.plain(typed):
        return
    out = title_rank.title_first(items, typed, lambda item: item[1])
    tiers = [title_rank.tier(item[1], typed) for item in out]
    assert tiers == sorted(tiers, reverse=True)
    assert out[0][1] == typed or title_rank.tier(out[0][1], typed) == title_rank.EXACT


@FIXED
@given(st.floats(-50, -0.001), st.floats(-50, -0.001), st.sampled_from([title_rank.NONE, title_rank.PREFIX, title_rank.EXACT]))
def test_a_title_lift_never_makes_a_score_worse(raw, best, level):
    best = min(best, raw)
    assert title_rank.lifted(raw, best, level) <= raw


@FIXED
@given(st.text(max_size=80), st.integers(1, 40))
def test_clip_words_fits_the_limit_on_one_line_and_is_never_empty_for_text(text, limit):
    out = snippet.clip_words(text, limit)
    assert "\n" not in out and len(out) <= limit
    if text.strip():
        assert out


@FIXED
@given(st.text(max_size=80), st.integers(0, 100), st.integers(1, 40))
def test_window_words_is_a_slice_of_the_flattened_text(text, start, width):
    out = snippet.window_words(text, start, width).replace(snippet.ELLIPSIS, "").strip()
    assert out in " ".join(text.split())
