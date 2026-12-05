"""Diff two computed-style dumps (props, out) by property: counts and one example each."""

import collections
import json
import sys

a = json.load(open(sys.argv[1]))
b = json.load(open(sys.argv[2]))
props = a["props"]
A = a["out"]
B = b["out"]
common = set(A) & set(B)
diff = [k for k in common if A[k] != B[k]]
print("common", len(common), "only-a", len(set(A) - set(B)), "only-b", len(set(B) - set(A)), "diff", len(diff))
cnt = collections.Counter()
ex = {}
for k in diff:
    for p, x, y in zip(props, A[k].split("|"), B[k].split("|")):
        if x != y:
            cnt[p] += 1
            ex.setdefault(p, (k, x, y))
for p, n in cnt.most_common(12):
    print(p, n, ex[p])
