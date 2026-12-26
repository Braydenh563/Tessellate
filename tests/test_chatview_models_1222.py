"""Source text: most of this is browser script and CSS that pytest cannot run; node runs what it can.

A model that only makes search numbers cannot be picked to answer (audit b1, 2026-12-22).

`nomic-embed-text` was accepted as the chat model ("switched instantly") and offered in every picker.
Fake transport: the refusal is read off the installed list, no real model server.
"""

from __future__ import annotations


import pytest
from tests._app_js import app_js_text
from tests._js_run import function, run

EMBED = "nomic-embed-text:latest"


@pytest.fixture
def installed(fake_ollama):
    fake_ollama.installed = [{"name": "llama3.2:latest", "size": 1}, {"name": EMBED, "size": 1}]
    return fake_ollama


@pytest.mark.parametrize(
    ("route", "body"),
    [
        ("/models/chat-model", {"name": EMBED}),
        ("/models/utility-model", {"name": EMBED}),
        ("/models/vision-model", {"name": EMBED}),
        ("/models/ocr-model", {"name": "nomic-embed-text"}),
        ("/models/feature-model", {"feature": "ask", "name": EMBED}),
    ],
)
def test_a_search_only_model_is_refused_where_an_answer_is_needed(ai_client, installed, route, body):
    refused = ai_client.post(route, json=body)
    assert refused.status_code == 400, refused.text
    assert "only makes search numbers" in refused.json()["detail"]


def test_a_model_that_answers_is_still_taken(ai_client, installed):
    chat = ai_client.post("/models/chat-model", json={"name": "llama3.2"})
    assert chat.status_code == 200
    utility = ai_client.post("/models/utility-model", json={"name": ""})
    assert utility.status_code == 200


def test_no_answering_picker_lists_every_installed_name():
    """Source text: the lists are built from `installed_models`, and each leaves search-only ones out
    (measured in the app at 1440: the composer's picker offered three models, one of them nomic)."""
    js = app_js_text()
    unfiltered = js.count("(status.installed_models || []).map((m) => m.name)") + js.count(
        "status.installed_models.map((m) => m.name)"
    )
    # Left: the search model's own picker and the "installed?" signature of the list.
    assert unfiltered == 2, unfiltered
    assert "(modelStatus.installed_models || []).map((m) => m.name)" not in js
    assert "!/embed/i.test(n)" not in js


def test_with_no_model_the_feature_picker_offers_to_connect_one():
    """A list holding only "Model: off" led nowhere (audit c1). The row is drawn by the lazy menu: no boot bytes."""
    source = "\n".join(function("model-menu.js", name) for name in ("modelMenuConnect", "decorateModelMenu"))
    stands = """
    const did = [];
    let modelStatus = { ollama_running: false };
    const make = (tag) => ({ tag, dataset: {}, className: "", on: {}, addEventListener(type, hear) { this.on[type] = hear; } });
    const document = { createElement: make };
    const setLabel = (el, label) => (el.label = label), closeActionMenus = () => did.push("closed");
    const openSettingsModal = (pane) => did.push(pane);
    const menuOf = () => ({ added: [], flags: {}, rows: [{ dataset: { value: "" } }, { dataset: { value: "__off" } }],
      querySelectorAll() { return this.rows; }, append(el) { this.added.push(el); },
      classList: { toggle: (name, on) => (menu.flags[name] = on), contains: (name) => !!menu.flags[name] } });
    let menu;
    """
    body = """
    menu = menuOf(); decorateModelMenu(menu, {}, {});
    const [connect] = menu.added;
    connect.on.click({ stopPropagation: () => {} });
    const got = { model: menu.flags["model-menu"], label: connect.label, value: connect.dataset.value ?? null, cls: connect.className, did };
    modelStatus = { ollama_running: true }; menu = menuOf(); decorateModelMenu(menu, {}, {});
    got.served = menu.added.length;
    return got;
    """
    got = run(source, stands, body)
    assert got["model"] is False, "no search box over no models"
    assert "Connect a model" in got["label"] and got["did"] == ["closed", "models"] and got["served"] == 0
    #: L-chat-3652: a copy of the chosen row looked chosen itself.
    assert got["value"] is None and "selected" not in got["cls"] and "select-option" not in got["cls"]
