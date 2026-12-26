"""Source text: a restyle's cost is a browser measure (companionlag.js, 4x CPU), not one a unit test can take.

L-ui-modernisation-388: the companion's ResizeObserver read (`nmb.afterLayout`) paid a whole-figure restyle.

The owner's lag log: `ResizeObserverCallback 190ms (forced layout 180ms)` on Chat. A placement wrote
`--nmb-edge` and `--nmb-scale` inline on `#nm-buddy`; as inherited custom properties each write restyled all
952 descendants (65 and 62ms at 4x CPU), read back by the walk's hand-over. Both are registered as not
inheriting: the edge follows `data-pose` in the CSS, the scale passes down by `inherit` to its readers."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = re.sub(r"/\*.*?\*/", "", (ROOT / "frontend" / "css" / "characters-lazy.css").read_text(encoding="utf-8"), flags=re.S)
TRAVEL = (ROOT / "frontend" / "js" / "avatars-travel.js").read_text(encoding="utf-8")


def test_edge_and_scale_do_not_inherit():
    assert re.search(r'@property --nmb-edge \{ syntax: "<length>"; inherits: false; initial-value: 72px; \}', CSS)
    assert re.search(r'@property --nmb-scale \{ syntax: "<number>"; inherits: false; initial-value: 1; \}', CSS)


def test_edge_follows_the_pose_on_its_readers():
    rule = re.search(r"(?:(?<=[{}])|\A)([^{}]+)\{ --nmb-edge: 89px; \}", CSS)
    assert rule, "the standing edge rule"
    sel = rule.group(1)
    for reader in ['#nm-buddy[data-pose]:not([data-pose="sit"]),', "::before", "::after", ".nm-buddy-char", ".nm-buddy-face", ".nm-say"]:
        assert reader in sel, reader
    # The JS keeps the same numbers (NMB_SEAT 72, NMB_FEET - 1 = 89) and no longer writes the property.
    assert 'nmb.edgeLine = spot.pose === "sit" ? NMB_SEAT : NMB_FEET - 1;' in TRAVEL
    assert 'setProperty("--nmb-edge"' not in TRAVEL
    assert "--nmb-edge: 72px" not in CSS


def test_scale_reaches_every_reader_by_inherit():
    rule = re.search(r"(?:(?<=[{}])|\A)([^{}]+)\{ --nmb-scale: inherit; \}", CSS)
    assert rule
    for reader in ["#nm-buddy::before", "#nm-buddy::after", "#nm-buddy > .nm-buddy-face", ".nm-buddy-face > .nmb-size-grip"]:
        assert reader in rule.group(1), reader
    # Every reader of the variable is on that path (a new one needs its own link).
    readers = set(re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{[^{}]*var\(--nmb-scale", CSS))
    assert len(readers) == 4, readers
