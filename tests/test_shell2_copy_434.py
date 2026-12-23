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


def test_settings_count_counts_the_settings_found_not_the_pages_that_name_them():
    """Reworded with w-dsgn-settings-1222: the line gives the matches themselves ("First 8 of 36 matches"), no sections."""
    src = _read("frontend/js/settings-pane-tools.js")
    assert 'nounCount(matches, "section")}`' not in src
    assert "renderSettingResults.words(settingsFound)" in src


def test_onboarding_does_not_claim_fully_offline():
    assert "A 100% offline notebook" not in _read("frontend/js/onboarding.js")


def test_a_week_across_two_months_names_both():
    assert "to.getMonth() !== from.getMonth()" in _read("frontend/js/timeline-calendar.js")


def test_standalone_settings_links_take_the_target_floor_426():
    css = _read("frontend/css/settings-controls-lazy.css")
    #: f3521c9b2 split the one :is() list into a selector per argument (CSS bucket caps); the same four links.
    block = css[css.index("#settings-modal #help-topics .linklike,"):][:560]
    for part in (".tool-group-fold", "#help-topics .linklike", "#privacy-verdict .linklike", "[data-goto-section].linklike"):
        assert part in block
    assert "min-height: var(--target-min)" in block


def test_a_disabled_row_dims_its_controls_not_its_words_453():
    css = _read("frontend/css/settings-controls-lazy.css")
    block = css[css.index("\n.disabled-row {"):].split("}")[0]
    assert "opacity" not in block
    assert "color: var(--muted)" in block


def test_the_not_ready_chip_takes_the_ink_427():
    assert "color: var(--ink)" in _read("frontend/css/settings-controls-lazy.css").split(".extras-row .chip.extras-soon")[1][:40]


def test_a_weak_password_is_rated_before_it_is_chosen_417(client):
    weak = client.post("/auth/password-check", json={"password": "password"}).json()
    assert weak["problem"] is None and weak["warning"]
    short = client.post("/auth/password-check", json={"password": "abcd"}).json()
    assert short["problem"]
    strong = client.post("/auth/password-check", json={"password": "river lamp orchard sky"}).json()
    assert strong == {"problem": None, "warning": None}


def test_the_lock_form_asks_once_before_a_weak_password_and_a_wait_keeps_enter_430():
    wiring = _read("frontend/js/settings-wiring.js")
    assert "password-check" in wiring and "Use it anyway" in wiring
    assert '._queued = true' in wiring
    assert 'id="lock-weak"' in _read("frontend/index.html")


def test_the_tour_has_a_dashboard_section_435():
    tour = _read("frontend/js/tour-sections.js")
    assert 'id: "dashboard"' in tour and 'tab: "dashboard"' in tour


def test_a_reminder_jump_waits_for_its_row_and_focuses_it_429():
    src = _read("frontend/js/capture-ask-more.js")
    block = src[src.index("async function flashReminder"):][:2400]
    assert "item.focus(" in block and "tries < 12" in block


def test_back_and_forward_do_not_leave_focus_on_the_body_425():
    assert "tab-btn-${entry.tab}" in _read("frontend/js/navigation.js")


def test_a_failed_surface_retries_when_the_server_is_back_420():
    assert "_failedRetry" in _read("frontend/js/load-failed.js")
    assert "el._failedRetry()" in _read("frontend/js/status-banners.js")


def test_the_pager_says_when_the_server_cut_the_list_431():
    assert ", newest only" in _read("frontend/js/library-render.js")


def test_the_graph_legend_says_what_it_folds_444():
    """It faded where its second row scrolled; one row since 2026-12-22, and a button counts what is folded."""
    js = _read("frontend/js/graph-canvas-key.js")
    assert "${folded} more" in js and 'id="graph-legend-more"' in _read("frontend/surfaces/graph.html")


def test_a_burst_of_keys_is_one_suggestion_rebuild_419():
    js = _read("frontend/js/search-suggest.js")
    assert "state.timer = setTimeout(run, 60)" in js and "clearTimeout(searchSuggest.timer)" in js
