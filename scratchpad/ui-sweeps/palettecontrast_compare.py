"""The largest gap between the contrast model and palettecontrast.js's reading of the running app."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tests._colour_model import measure, tokens  # noqa: E402

app = json.loads(Path(sys.argv[1]).read_text())
gaps = []
for key, pairs in app.items():
    palette, mode = key.split()
    model = measure(tokens(palette, mode), mode)
    gaps += [(abs(model[name] - value) / value, key, name, round(model[name], 2), round(value, 2)) for name, value in pairs.items()]
gaps.sort(reverse=True)
print(f"{len(gaps)} pairs over {len(app)} looks; largest gaps (share, look, pair, model, app):")
for gap in gaps[:6]:
    print(f"  {gap[0]:.1%}", *gap[1:])
