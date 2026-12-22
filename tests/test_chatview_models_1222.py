"""A model that only makes search numbers cannot be picked to answer (audit b1, 2026-12-22).

`nomic-embed-text` was accepted as the chat model ("switched instantly") and offered in every picker.
Fake transport: the refusal is read off the installed list, no real model server.
"""

from __future__ import annotations

import pytest
from tests._app_js import app_js_text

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
    assert ai_client.post("/models/chat-model", json={"name": "llama3.2"}).status_code == 200
    assert ai_client.post("/models/utility-model", json={"name": ""}).status_code == 200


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
    """A list holding only "Model: off" led nowhere (audit c1)."""
    js = app_js_text()
    assert '{ value: "__connect__", label: "Connect a model" }' in js
    change = js[js.index("function wireFeatureModelSelects") :]
    change = change[: change.index("\n}\n")]
    assert 'select.value === "__connect__"' in change
    assert 'openSettingsModal("models")' in change
    from pathlib import Path

    menu = Path(__file__).resolve().parents[1] / "frontend/js/model-menu.js"
    assert 'row.dataset.value && !row.dataset.value.startsWith("__")' in menu.read_text()  # no search box over no models
