"""The board's sidebar, layers and shape picker load on first use (L-whiteboard-2500).

Their readers that run without them are in `whiteboard-library-state.js`, which the board bundle does carry; the rest
are stand-ins that fetch `boardSide`."""

from __future__ import annotations

from tests import test_lazy_bundle_calls as bundles
from tests._app_js import frontend_text

SIDE = ["whiteboard-library.js", "whiteboard-library-layers.js", "whiteboard-library-more.js"]
SYNC = [
    "wbSideState", "wbCloseSidebar", "wbSyncSidebarKind", "wbLibInk", "wbLibRefBody",
    "wbKeepOwnLayer", "wbLibGripPress", "wbLibCopiesWarm",
]
DOORS = [
    "wbOpenSidebar", "wbLoadLibrary", "wbLoadIcons", "wbOpenStickerPicker", "wbPlaceSticker", "wbLibPlace",
    "wbLibCreate", "wbSaveSelectionToLibrary", "wbSaveShapeToLibrary", "wbSaveStyleToLibrary",
    "wbSavePaletteToLibrary", "wbSavePresetToLibrary", "wbSaveBranchToLibrary", "wbSaveBoardAsTemplate",
    "wbLibImportFile", "wbPageGo", "wbSaveNamedLayers", "wbMoveSelectionToLayer",
]


def test_the_three_files_are_not_in_the_board_bundle():
    lazy = bundles._lazy_files()
    assert not set(SIDE) & set(lazy["boards"]), "a file in both bundles is fetched twice"
    assert lazy["boardSide"] == lazy["boards"] + SIDE
    assert "whiteboard-library-state.js" in lazy["boards"]


def test_readers_without_the_bundle_are_in_the_state_file():
    state = frontend_text("whiteboard-library-state.js")
    side = "".join(frontend_text(name) for name in SIDE)
    for name in SYNC:
        assert f"function {name}(" in state, name
        assert f"function {name}(" not in side, f"{name} defined twice"


def test_every_other_reader_has_a_stand_in():
    entries = frontend_text("whiteboard-library-state.js")
    table = entries[entries.index('boardSide: ["wb') :]
    table = table[: table.index("]")]
    for name in DOORS:
        assert f'"{name}"' in table, name


def test_no_outside_file_calls_the_shape_picker_without_fetching_it():
    commands = frontend_text("whiteboard-commands.js")
    assert "run: () => wbFmtState.libraryMore" not in commands
    assert "libraryMore?.gripPress" not in frontend_text("whiteboard-place.js")
    assert "wbLibCopiesWarm()" in frontend_text("whiteboard.js")
