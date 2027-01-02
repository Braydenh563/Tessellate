import sys
from pathlib import Path

sys.path.insert(0, ".")
from tests.test_css_rule_buckets import universal_selectors

found = universal_selectors(Path("frontend/css/blend.css").read_text())
print(len(found))
[print(s) for s in found]
