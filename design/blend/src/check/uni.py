import sys

sys.path.insert(0, ".")
from tests.test_css_rule_buckets import universal_selectors

found = universal_selectors(open("frontend/css/blend.css").read())
print(len(found))
[print(s) for s in found]
