"""Source text: the copy fixes of L-ui-modernisation-434 are wording in code
that only a running browser renders, so they are pinned by reading the source."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_backup_zip_is_named_for_the_app():
    assert 'filename="tessellate_backup.zip"' in _read("src/tessellate/api/routes_settings_transfer.py")
    assert "memorymap_backup.zip" not in _read("src/tessellate/api/routes_settings_transfer.py")


def test_export_job_result_does_not_repeat_the_label():
    assert 'run.result = f"exported' not in _read("src/tessellate/api/routes_import.py")


def test_settings_count_counts_the_sections_of_the_settings_found():
    src = _read("frontend/js/settings-pane-tools.js")
    assert 'nounCount(matches, "section")}`' not in src
    assert "renderSettingResults.found.map((row) => row.section)" in src


def test_onboarding_does_not_claim_fully_offline():
    assert "A 100% offline notebook" not in _read("frontend/js/onboarding.js")


def test_a_week_across_two_months_names_both():
    assert "to.getMonth() !== from.getMonth()" in _read("frontend/js/timeline-calendar.js")


def test_standalone_settings_links_take_the_target_floor_426():
    css = _read("frontend/css/settings-controls-lazy.css")
    block = css[css.index("#settings-modal :is(.tool-group-fold"):][:420]
    for part in (".tool-group-fold", "#help-topics .linklike", "#privacy-verdict .linklike", "[data-goto-section].linklike"):
        assert part in block
    assert "min-height: var(--target-min)" in block


def test_a_disabled_row_dims_its_controls_not_its_words_453():
    css = _read("frontend/css/04-chat-dock-appearance.css")
    block = css[css.index("\n.disabled-row {"):].split("}")[0]
    assert "opacity" not in block
    assert "color: var(--muted)" in block


def test_the_not_ready_chip_takes_the_ink_427():
    assert "color: var(--ink)" in _read("frontend/css/settings-controls-lazy.css").split(".extras-row .chip.extras-soon")[1][:40]
