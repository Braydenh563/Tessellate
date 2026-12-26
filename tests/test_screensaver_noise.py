"""The sky's noise picture: made in the first frame, so its loop is written for speed; the pixels must not move."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

SCRIPT = """
const src = require('fs').readFileSync(process.argv[1], 'utf8');
const part = src.slice(src.indexOf('  function noisePicture'), src.indexOf('  class GlStage'));
const paint = { dice: (s) => () => { s = (s * 1103515245 + 12345) >>> 0; return (s % 100000) / 100000; } };
const make = new Function('screensaverPaint', 'let noisePixels;\\n' + part + '\\nreturn noisePicture;')(paint);
process.stdout.write(require('crypto').createHash('sha256').update(make()).digest('hex').slice(0, 16));
"""


def test_the_noise_picture_is_the_same_pixels():
    path = ROOT / "frontend" / "js" / "screensaver-stage.js"
    out = subprocess.run(["node", "-e", SCRIPT, str(path)], capture_output=True, text=True, timeout=60, check=True).stdout
    assert out == "559f69af596b92f3"
