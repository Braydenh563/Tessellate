import sys;sys.path.insert(0,'.')
from tests.test_css_rule_buckets import universal_selectors
l=universal_selectors(open('frontend/css/blend.css').read())
print(len(l));[print(s) for s in l]
