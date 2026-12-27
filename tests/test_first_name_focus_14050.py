"""Saving the first-steps name hands focus on, unless the person has moved on (ledger 14050).

The redraw came about 100 ms after Alt+N and pulled focus out of the quick note."""

from __future__ import annotations

from tests._js_run import function, run

STANDS = """
const made = [];
const el = (tag) => ({ tag, children: [], listeners: {}, value: '', isConnected: true, setAttribute() {}, append(...c) { this.children.push(...c); },
  addEventListener(t, f) { this.listeners[t] = f; }, focus() { document.activeElement = this; }, requestSubmit() {} });
const document = { body: el('body'), activeElement: null, createElement: (t) => { const e = el(t); made.push(e); return e; } };
const next = el('button'), elsewhere = el('textarea');
const host = { contains: (e) => e === next || made.includes(e), querySelector: () => next };
const firstStepMark = () => ({}), firstStepText = () => ({});
let prefsCache; const apiJson = async () => ({}); const renderDashboardGreeting = () => {}; const toast = () => {};
"""


def submit(during: str):
    body = f"""
    const form = firstStepName(host, {{ label: 'l', note: 'n' }});
    const input = made.find((e) => e.tag === 'input');
    input.value = 'Sam';
    document.activeElement = input;
    renderFirstSteps = async () => {{ made.length = 0; document.activeElement = document.body; {during} }};
    await form.listeners.submit({{ preventDefault() {{}} }});
    return document.activeElement === next ? 'next' : document.activeElement === elsewhere ? 'elsewhere' : 'other';
    """
    return run(function("first-run.js", "firstStepName"), STANDS + "let renderFirstSteps;", body)


def test_focus_goes_to_the_next_step_when_the_field_is_redrawn_away():
    assert submit("") == "next"


def test_focus_stays_where_the_person_has_gone_meanwhile():
    assert submit("document.activeElement = elsewhere;") == "elsewhere"
