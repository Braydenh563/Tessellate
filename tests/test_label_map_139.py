"""Source text: the JS label map has no server-side behaviour to assert; field names and preference keys reach people through a label map (L-general-139)."""
import re
from pathlib import Path

from tessellate.api import routes_settings
from tessellate.core.validation_copy import LABELS, PREFERENCE_LABELS, preference_label, sentence

ROOT = Path(__file__).resolve().parents[1]


def test_preference_detail_reads_as_words():
    assert routes_settings._preference_detail("web_search_enabled", True) == "Web search: on"  # noqa: SLF001
    assert routes_settings._preference_detail("web_search_enabled", False) == "Web search: off"  # noqa: SLF001


def test_every_enabled_switch_in_settings_has_a_label():
    src = (ROOT / "src/tessellate/api/routes_settings.py").read_text()
    for key in re.findall(r"^    (\w+_enabled): bool", src, re.M):
        assert key in PREFERENCE_LABELS, key
    assert preference_label("odd_new_key") == "Odd new key"


def test_up_to_error_uses_label():
    assert "up to" not in sentence("missing", "up_to")


def test_js_field_labels_mirror_python():
    js = (ROOT / "frontend/js/status.js").read_text()
    block = re.search(r"const FIELD_LABELS = \{(.*?)\};", js, re.S).group(1)
    pairs = dict(re.findall(r'(\w+): "([^"]+)"', block))
    for key, text in pairs.items():
        assert LABELS[key] == text
