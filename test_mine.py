import json,sys,os,pytest
sys.path.insert(0,os.path.dirname(__file__))
import cases
from tests._life_notes import ROUND,chat,claims,keep
D="2026-06-03"
@pytest.mark.parametrize("part",range(6))
def test_x(client,monkeypatch,part):
    rows=(cases.X+cases.Q2)
    with open(os.environ.get("OUT",os.path.dirname(__file__)+"/out.txt"),"a") as f:
        for i,(q,true,*notes) in list(enumerate(rows))[part::6]:
            full=[(n,D,"Journal",None) if isinstance(n,str) else (*n,*("",D,"Journal",None)[len(n):]) for n in notes]
            keep(client,monkeypatch,[*ROUND,*full])
            s=chat(client,q)
            f.write(json.dumps([i,q,true,[n if isinstance(n,str) else [str(x) for x in n] for n in notes],claims(s),s],ensure_ascii=False)+"\n")
