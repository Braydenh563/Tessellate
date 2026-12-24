"""Source text: the nudge, menu and run functions are page JS, so the test extracts their source from skills.js and chat-nudge.js and runs it in node without a browser.

L-chat-184: skills do not activate or get suggested with no model; one test per state.

The owner: "I can still activate skills and the suggested skill popup still
appears when I have no model running". Runs the real nudge, menu and run
functions of skills.js under node with stubbed page globals.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_functions import function_spans

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
#: The nudge itself loads on demand from chat-nudge.js (drawChatNudge, behind skills.js's
#: renderChatNudge stand-in); the menu and run functions stay in skills.js.
SRC = "\n".join((JS / name).read_text(encoding="utf-8") for name in ("skills-boot.js", "skills.js", "chat-nudge.js"))
WANTED = ("skillMatchingDraft", "drawChatNudge", "fillSkillList", "runSkill", "allSkills", "looksLikeAnAgentRequest")

SKILLS = [
    {"name": "Weekly review", "description": "summarise recent notes", "composer": True, "builtin": True},
    {"name": "Tidy categories", "description": "reorganise categories", "builtin": True},
]


def _fn(name: str) -> str:
    for start, end, n in function_spans(SRC):
        if n == name:
            head = SRC.rfind("\nfunction ", 0, start) + 1
            return SRC[head : end + 1]
    raise AssertionError(name)


def run(off: bool, tools: bool, draft: str, pick: str | None = None) -> dict:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    consts = "\n".join(
        SRC[SRC.index(name) : SRC.index(";\n", SRC.index(name)) + 1]
        for name in ("const AGENT_INTENT_RE", "const AGENT_WEB_RE", "const AGENT_OBJECT_RE")
    )
    script = f"""
const off = {json.dumps(off)}, tools = {json.dumps(tools)};
const els = {{ "chat-nudge": {{ classList: {{ toggle(c, v) {{ this.hidden = v; }} }}, replaceChildren() {{ this.kids = []; }}, append(...k) {{ this.kids = k; }} }},
  "chat-input": {{ value: {json.dumps(draft)} }}, "tools-toggle": {{ checked: tools }} }};
const $ = (id) => els[id];
const aiIsOff = () => off;
const toasts = []; const toast = (m, k) => toasts.push([m, k]);
const mk = () => ({{ kids: [], dataset: {{}}, classList: {{ add() {{}}, toggle() {{}} }}, append(...k) {{ this.kids.push(...k); }},
  replaceChildren(...k) {{ this.kids = k; }}, setAttribute(k, v) {{ this[k] = v; }}, addEventListener() {{}}, closest: () => null }});
const document = {{ createElement: mk }};
const setLabel = () => {{}}; const smallButton = (l) => ({{ classList: {{ add() {{}} }}, label: l }});
const skillsCache = {json.dumps(SKILLS)};
const skillSummary = (s) => s.name; const started = [];
const askSkillInputs = () => {{}}; const startSkill = (s) => started.push(s.name);
{consts}
const chatNudgeDismissed = new Set();
{"".join(_fn(n) + chr(10) for n in WANTED)}
drawChatNudge();
const nudge = els["chat-nudge"];
runSkill.why = "why";
const list = document.createElement("div"); fillSkillList(list);
const rows = list.kids.flatMap((group) => group.kids).filter((row) => row.dataset.skill);
runSkill(skillsCache.find((s) => s.name === {json.dumps(pick)}) || skillsCache[0]);
console.log(JSON.stringify({{ offered: (nudge.kids || []).some((k) => /You have a skill/.test(k.textContent || "")), started, toasts: toasts.map((t) => t[1]),
  disabled: rows.filter((row) => row["aria-disabled"]).map((row) => row.dataset.skill), rows: rows.length }}));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


DRAFT = "please run the weekly review summarise recent notes"


def test_no_model_tools_on_offers_no_skill_and_runs_no_model_skill_never():
    got = run(off=True, tools=True, draft=DRAFT, pick="Tidy categories")
    assert got["offered"] is False
    assert got["started"] == [] and got["toasts"] == ["info"]
    assert got["disabled"] == ["Tidy categories"] and got["rows"] == 2


def test_no_model_tools_off_offers_no_skill():
    assert run(off=True, tools=False, draft=DRAFT)["offered"] is False


def test_model_up_tools_off_offers_no_skill():
    assert run(off=False, tools=False, draft=DRAFT)["offered"] is False


def test_model_up_tools_on_offers_the_skill_and_runs_any_skill():
    got = run(off=False, tools=True, draft=DRAFT, pick="Tidy categories")
    assert got["offered"] is True
    assert got["started"] == ["Tidy categories"] and got["toasts"] == [] and got["disabled"] == []


def test_no_model_still_runs_a_skill_the_composer_can_read_off_the_notes():
    got = run(off=True, tools=True, draft="", pick="Weekly review")
    assert got["started"] == ["Weekly review"] and got["toasts"] == []


def test_research_skill_is_hidden_and_refused_with_the_web_off(client):
    from tessellate.ai import skills

    names = [s["name"] for s in client.get("/skills").json()["skills"]]
    assert "Research a question" not in names
    reason = client.post("/chat", json={"question": "x", "skill": "Research a question", "skill_inputs": {"question": "tides"}})
    assert reason.status_code == 409 and reason.json()["detail"] == skills.WEB_OFF_REASON
    client.put("/preferences", json={"web_search_enabled": True})
    names = [s["name"] for s in client.get("/skills").json()["skills"]]
    assert "Research a question" in names


def test_research_caps_are_three_searches_and_five_pages():
    from tessellate.ai import budget, skills

    spend = budget.RunBudget(searches=3, pages=5)
    assert [spend.refusal("web_search") for _ in range(3)] == ["", "", ""]
    assert "cap of 3 web searches" in spend.refusal("web_search")
    assert [spend.refusal("read_url") for _ in range(5)] == [""] * 5
    assert "cap of 5 pages" in spend.refusal("read_url")
    assert spend.refusal("count_notes") == ""
    shipped = next(s for s in skills.builtins() if s["name"] == "Research a question")
    assert shipped["budget"] == {"searches": 3, "pages": 5}


def test_pointing_at_a_skill_says_what_it_does_and_not_its_whole_prompt():
    """The tooltip was the skill's steps and tool names, a dozen lines (the owner: tooltips are walls of text)."""
    skill = {"name": "Archive", "description": "Lists old notes.", "changes": True, "steps": ["Call find_stale_notes"], "tools": ["archive_note"], "inputs": [{"name": "span"}]}
    out = subprocess.run([shutil.which("node") or "node", "-e", f"{_fn('skillSummary')}; console.log(skillSummary({json.dumps(skill)}))"], capture_output=True, text=True, check=True)
    assert out.stdout.strip().split("\n") == ["Lists old notes.", "Changes your notes; a delete still asks first.", "Asks you for: span."]
