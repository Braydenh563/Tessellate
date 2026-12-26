"""B72 / CHAT_PLAN 1691: a background call to the utility model does not think.

Measured on Qwen3-0.6B (B72, 2026-11-11, seed 7): four short utility jobs
(tags, entities, title, one sentence) spent 925 tokens in the default mode and
56 with thinking off, 16 times fewer. Ollama honours `think: false`
(`OllamaClient.request_extras`); this pins that every short background job asks
for it, and that the preset is not on the picker.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tessellate.ai import presets

AI = Path(__file__).resolve().parents[1] / "src" / "tessellate" / "ai"

#: How many short-output utility-model calls each file makes in the preset.
#: Every one-shot call of `drafter.py` and `captioning.py` asks for it: a caption or a draft under the route's clock
#: spent the clock thinking (L-chat-3656, 2026-12-26). The draft written as a stream keeps the mode it had.
#: `meeting_summary.py` asks for the preset too (L-chat-237). `facts.py` (the night pass's
#: numbers, the tension judge) and `margin.py` (one judging word) answer in a
#: word or a list of numbers, so they ask for it too (L-chat-237).
SITES = {
    "captioning.py": 3,
    "drafter.py": 4,
    "entities.py": 1,
    "facts.py": 2,
    "margin.py": 1,
    "meeting_summary.py": 1,
    "passive_capture.py": 1,
    "reminder_parser.py": 1,
    "skill_runner.py": 1,
    "speakers.py": 1,
    "tensions.py": 1,
}


def test_the_background_preset_turns_thinking_off_and_keeps_the_normal_cap():
    mode = presets.resolve(presets.BACKGROUND_MODE)
    assert mode.id == presets.BACKGROUND_MODE
    assert mode.think is False
    assert mode.max_output_tokens == presets.MODES["normal"].max_output_tokens
    assert mode.temperature is None
    assert mode.length_hint == ""


def test_the_background_preset_is_not_on_the_picker():
    assert presets.BACKGROUND_MODE not in presets.MODES


@pytest.mark.parametrize("name, count", sorted(SITES.items()))
def test_every_short_background_call_asks_for_the_background_preset(name, count):
    source = (AI / name).read_text()
    assert source.count("mode=presets.BACKGROUND_MODE") == count, name
    assert "from tessellate.ai import presets" in source or "import presets" in source, name


def test_the_bench_runs_at_temperature_zero_so_a_rerun_matches():
    """B74, measured on Qwen2.5-1.5B (llama-cpp-python, server sampling): two
    runs of the same 29 tasks scored 0.667 and 0.611, against the plan's two
    points. The bench's three calls ask for the preset; it is not on the picker."""
    mode = presets.resolve(presets.BENCH_MODE)
    assert mode.id == presets.BENCH_MODE and mode.temperature == 0.0
    assert presets.BENCH_MODE not in presets.MODES
    assert (AI / "bench.py").read_text().count("mode=presets.BENCH_MODE") == 3
