"""Source text: several of these fixes are client-side guards (a double click, an undo toast, a count label) in scripts the test client cannot run, so their wiring is read from the scripts; the server fixes are driven.

Shell audit 2026-12-06: small fixes, one test each (LEDGER L-general-141 and 142, L-ui-modernisation-354 on)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from tests._app_js import frontend_text

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _node(script: str) -> str:
    return subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout.strip()


def test_typed_folder_path_is_sent_as_json_and_a_422_never_names_an_index():
    text = (JS / "settings-data.js").read_text(encoding="utf-8")
    assert "body: JSON.stringify({ path: pathInput })" in text
    status = frontend_text("status.js")
    head = status[status.index("const GENERIC_HTTP_DETAIL"):]
    func = head[: head.index("\n}\n") + 3]
    detail = json.dumps([{"type": "missing", "loc": ["body", 1], "msg": "x"}])
    said = _node(func + f"console.log(plainHttpError(422, {detail}))")
    assert "Check the 1" not in said


def test_first_run_refuses_a_password_of_only_spaces(client: TestClient):
    reply = client.post("/auth/setup", json={"password": " " * 8})
    assert reply.status_code == 400
    assert "only spaces" in reply.json()["detail"]
    short = client.post("/auth/setup", json={"password": "abcde"})
    assert short.status_code == 400


def test_reminder_add_ignores_a_second_click_while_the_first_runs():
    text = (JS / "quickadd.js").read_text(encoding="utf-8")
    start = text.index("  let reminderComposeBusy")
    end = text.index("  //: The palette's first row when the reading is an act")
    body = text[start:end]
    script = (
        "const calls=[];const reminderComposeSheetClose=null;"
        "const $=()=>({value:'tomorrow',checked:false,dataset:{}});const quickAddAttach={};"
        "const lazyScript=async()=>{};"
        "const snoozeReminderTo={event:{detail:()=>({}),fields:()=>null,reset:()=>{}}};"
        "const reminderFormClear=()=>{};const toLocalInputValue=()=>'';const quickAddClear=()=>{};"
        "const setDue=()=>{};const defaultDueValue=()=>'';const reminderFormError=()=>{};"
        "const quickAddSlots=async()=>null;const qaAssume=async(s)=>s;const loadReminders={assumed:{mark(){}}};"
        "const addReminder=async()=>{calls.push(1);await new Promise(r=>setTimeout(r,5));};"
        + body
        + "(async()=>{const a=reminderComposeAdd();const b=reminderComposeAdd();await a;await b;"
        "await reminderComposeAdd();console.log(calls.length);})();"
    )
    assert _node(script) == "2"


def test_notification_done_and_clear_all_offer_undo_and_place_focus():
    notif = (JS / "notifications.js").read_text(encoding="utf-8")
    done = notif[notif.index("function reminderDoneButton"):]
    assert 'toastAction(`${said}: ${item.title}.`, "Undo"' in done and "settleUndoFromToast(action)" in done
    assert "meta.focus()" not in done
    clear = frontend_text("gesture-kit.js")
    clear = clear[clear.index("function clearNotifications"):][:1500]
    assert 'toastAction("Notifications cleared."' in clear and "pushUndo(" in clear
    assert '$("notif-clear").addEventListener("click", clearNotifications)' in (JS / "phone-shell.js").read_text(encoding="utf-8")
    assert '$("notif-close")?.focus()' in clear


def test_library_count_says_n_of_m_while_a_search_filters():
    assert "libraryDockCount(items.length, query);" in (JS / "library-render.js").read_text(encoding="utf-8")
    types = (JS / "library-doc-types.js").read_text(encoding="utf-8")
    # Moved 2026-12-22: the chosen chip is named too, and every Library tab counts through the one writer.
    # Since L-ui-modernisation-10650 the two numbers are drawn and the noun is for a reader.
    assert "if (n >= of) return;\n  title.textContent = `${now} of ${whole}`;" in types
    # Moved 2026-12-27 (L-general-10653): N is the search's own count, not the newest page of it that the cards are.
    assert "query ? Math.max(shown, libraryDockCount.of(kind.key, renderLibrary.found(query))) : whole, one, many, whole);" in types
    assert 'const whole = libraryDockCount.of(kind.key);' in types


def test_finder_names_the_chosen_row_in_aria_activedescendant():
    text = (JS / "find-box.js").read_text(encoding="utf-8")
    assert "el.id = `finder-option-${index}`" in text
    assert 'setAttribute("aria-activedescendant", row.id)' in text
    assert 'removeAttribute("aria-activedescendant")' in text


def test_focus_is_kept_by_row_key_after_a_reminder_redraw_and_edit_layout():
    text = (JS / "shell-reminders.js").read_text(encoding="utf-8")
    start = text.index("function reminderFocusHeld")
    end = text.index("\n}\n", text.index("function reminderFocusBack")) + 3
    script = (
        "const mk=(id)=>({dataset:{id},focused:false,querySelector(){return this.box;},focus(){this.focused=true;},box:null});"
        "const rows=[mk('1'),mk('2'),mk('3')];rows.forEach(r=>{r.box={focus(){r.focused=true;}};});"
        "const box={contains:(n)=>rows.includes(n)||n===box,querySelectorAll:()=>rows};"
        "const document={body:{},activeElement:null};"
        + text[start:end]
        + "rows[1].closest=()=>rows[1];"
        "document.activeElement={closest:()=>rows[1],matches:()=>true};"
        "const held=reminderFocusHeld(box);"
        "document.activeElement=document.body;rows.splice(1,1);"
        "reminderFocusBack(box,held);console.log(held.id,rows[1].focused);"
    )
    assert _node(script) == "2 true"
    focus = (JS / "dashboard-focus.js").read_text(encoding="utf-8")
    assert '$("dash-edit")?.focus({ preventScroll: true });' in focus


def test_focus_never_lands_on_a_reminder_that_is_leaving_the_list():
    # A deleted row stays 200ms as a fading copy; focus restored to it fell to <body> when it went.
    text = (JS / "shell-reminders.js").read_text(encoding="utf-8")
    start = text.index("function reminderFocusHeld")
    end = text.index("\n}\n", text.index("function reminderFocusBack")) + 3
    script = (
        "const mk=(id,gone)=>{const r={dataset:{id},gone,focused:false};r.focus=()=>{r.focused=true;};"
        "r.querySelector=()=>r;r.closest=(s)=>s==='.row-leave'?(r.gone?r:null):r;r.matches=()=>false;r.isConnected=true;return r;};"
        "const rows=[mk('1'),mk('2')];let all=rows;"
        "const box={contains:(n)=>all.includes(n),querySelectorAll:(s)=>all.filter(r=>!(s.includes('row-leave')&&r.gone))};"
        "const add={focused:false,focus(){add.focused=true;}};const $=()=>add;"
        "const document={body:{},activeElement:rows[1]};"
        + text[start:end]
        + "const held=reminderFocusHeld(box);rows[1].gone=true;document.activeElement=document.body;"
        "reminderFocusBack(box,held);console.log(rows[0].focused,rows[1].focused);"
        "rows[0].focused=false;rows[0].gone=true;reminderFocusBack(box,held);console.log(add.focused,rows[0].focused);"
    )
    assert _node(script) == "true false\ntrue false"
    assert "e.node.inert = true;" in (JS / "row-window.js").read_text(encoding="utf-8")


def test_backup_retention_out_of_range_is_said_and_never_sent():
    text = (JS / "settings-controls.js").read_text(encoding="utf-8")
    start = text.index('wire("backup-retention")')
    end = text.index("renderBackups();\n    } catch", start)
    body = text[start:end]
    prefs_js = frontend_text("settings-prefs.js")
    helper = prefs_js[prefs_js.index("function numberFieldFine"):]
    helper = helper[: helper.index("\n}\n") + 3]
    script = (
        helper
        + "const nounCount=(n,w)=>n+' '+w;const out=[];const status={textContent:''};"
        "const $=()=>status;const apiJson=async()=>{out.push('sent');return {removed:0};};"
        "const renderBackupRetention=()=>{};const renderBackups=()=>{};const pushRequestUndo=()=>{};"
        "const wire=()=>({addEventListener:(n,f)=>{globalThis.h=f;}});"
        + body
        + "renderBackups();} catch(e){} });"
        "(async()=>{for(const v of ['0','','-5','101','7']){const attrs={};"
        "await h({target:{value:v,min:'1',max:'100',dataset:{},setAttribute:(k,x)=>{attrs[k]=x;}}});"
        "out.push(v+':'+attrs['aria-invalid']+':'+status.textContent);}console.log(out.join('|'));})();"
    )
    said = _node(script)
    assert said.startswith("0:true:Keep a whole number from 1 to 100.|:true:")
    assert said.count("sent") == 1 and said.endswith("sent|7:false:Saved.")


def test_copy_slips_history_label_one_reminder_date_and_palette_remind_line():
    nav = (JS / "navigation.js").read_text(encoding="utf-8")
    body = nav[nav.index("function tabLabel"):]
    body = body[: body.index("\n}\n") + 3]
    script = (
        "const document={querySelector:()=>({querySelector:()=>({textContent:'Reminders'}),textContent:'Reminders 1'})};"
        + body
        + "console.log(tabLabel('reminders'));"
    )
    assert _node(script) == "Reminders"
    reminders = (JS / "shell-reminders.js").read_text(encoding="utf-8")
    assert "function reminderDueText" in reminders and "whenText(rolled" not in reminders
    assert "whenText(" not in (JS / "reminder-edit.js").read_text(encoding="utf-8")
    quick = (JS / "quickadd.js").read_text(encoding="utf-8")
    assert "what time?" in quick


def test_packages_unavailable_cards_are_not_dimmed_by_opacity_and_small_text_is_ink_leaning():
    # L-ui-modernisation-362: opacity put the text at 2.4:1; the chip and blurb sat under 4.5:1.
    shell = (JS.parent / "css/00-tokens-shell.css").read_text()
    rule = re.search(r"\.extras-row:has\(\.extras-soon\)\s*\{([^}]*)\}", shell).group(1)
    assert "opacity" not in rule
    assert "dashed" in rule
    dock = (JS.parent / "css/04-chat-dock-appearance.css").read_text()
    blurb = re.search(r"\.tour-row-blurb\s*\{([^}]*)\}", dock).group(1)
    assert "var(--ink)" in blurb
    assert re.search(r"#searxng-host-state\.chip\s*\{[^}]*color:\s*var\(--ink\)", dock)


def test_palette_bare_prompt_lists_commands_chord_toggles_and_midword_hits_yield():
    # L-ui-modernisation-364 (source-level: the palette was not driven in a browser).
    text = (JS / "app-palette.js").read_text()
    assert "if (open && opts.toggle) return closeFinder();" in (JS / "search.js").read_text()
    assert 'if (!needle) return paletteBase("");' in text
    assert "const wordStart = scored.some((s) => s.score >= 4);" in text
    assert "s.score !== 3" in text
