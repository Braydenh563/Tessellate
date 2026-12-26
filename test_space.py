from tests._life_notes import ROUND,chat,keep
from tessellate.core import deps
from tessellate.core.database import Entry
M="what was going on when we moved house?"
def test_space(client,monkeypatch):
    r=client.post("/spaces",json={"name":"Other"}); print(r.status_code,r.text[:200]); sid=r.json()["id"]
    ids=keep(client,monkeypatch,[*ROUND,("We moved house today.","2026-06-03","Journal",None),("Zebra. We moved house.","2026-06-05","Journal",None)])
    with next(deps.get_session()) as s:
        for i in ids[-2:]: s.get(Entry,i).workspace_id=sid
        s.commit()
    for h in ("default",sid,"all"):
        for q in (M,"how did I feel when we moved house?"):
            t=client.post("/chat/stream",json={"question":q},headers={"X-Workspace-ID":h}).text; print(h,"LEAK" if h=="default" and ("Zebra" in t or "We moved house today" in t) else "ok")
    with next(deps.get_session()) as s:
        for i in ids[-2:]: s.get(Entry,i).workspace_id="default"
        s.commit()
    r=client.post(f"/entries/{ids[-1]}/privacy",json={"private":True}); print("priv",r.status_code,r.text[:200])
    for q in (M,"what was going on when we got a dog?"): print("after sealing:", "LEAK" if "Zebra" in client.post("/chat/stream",json={"question":q}).text else "ok")
