"""A how-to's first topic does not depend on what an earlier test imported.

`help_chat._act_of` reads a how-to through the act registry's reader, which is set only once `ai.reading` is imported
(the app always has it). "how do I download a model" then read as Export a note and led with its act topic; alone, with
no reader, it led with Downloading a model. Each test loads the reader first, as the app does."""

import importlib

import pytest

from tessellate.ai import help_chat

importlib.import_module("tessellate.ai.composer")
reading = importlib.import_module("tessellate.ai.reading")


@pytest.mark.parametrize("question", ["how do I download a model", "how can I download a model"])
def test_a_model_download_is_the_models_pane_with_the_act_reader_loaded(question):
    from tessellate.ai import act_registry

    assert act_registry.reader is not None
    assert help_chat.topics_for(question)[0]["id"] == "model-downloads"
