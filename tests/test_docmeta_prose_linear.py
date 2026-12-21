"""N-1 (deep audit 2026-12-21): `prose` on a long unbroken run (base64, a data URL) was quadratic and froze the server."""
import random
import string
from tessellate.core import docmeta

from tests._clock import cpu_time


def _blob(n: int, alphabet: str) -> str:
    rng = random.Random(7)
    return "".join(rng.choice(alphabet) for _ in range(n))


def test_prose_is_fast_on_a_long_unbroken_run():
    for alphabet in (string.ascii_letters + string.digits + "+/", string.ascii_letters + "/", string.ascii_letters + "\\"):
        text = "intro " + _blob(100_000, alphabet) + " outro"
        with cpu_time() as cpu:
            out = docmeta.prose(text)
        assert cpu.took < 1.0, cpu.why
        assert out.startswith("intro") and out.endswith("outro")


def test_prose_still_blanks_paths():
    assert docmeta.prose("see C:\\Users\\me and src/app/main.py now").split() == ["see", "and", "now"]
