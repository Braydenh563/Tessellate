import time,json
from datetime import datetime,timedelta
from tests._life_notes import ROUND,chat,claims,keep
from tessellate.core import deps
from tessellate.core.database import Entry
from tessellate.ai import life_events as E, life_times as T
from tessellate.api import chat_life
M="what was going on when we moved house?"
QS=[M,"how did I feel after my surgery?","what was I doing while I was in Lisbon?","how long after we moved house did Mum die?","what was going on when we got a dog?","where was I when I passed my driving test?"]
def test_private(client,monkeypatch):
    for flag in ("is_private","is_deleted","is_draft","archived"):
        ids=keep(client,monkeypatch,[*ROUND,("We moved house today.","2026-06-03","Journal",None)])
        if flag=="is_private":
            r=client.post("/entries/%d/privacy"%ids[-1],json={"is_private":True}); print("privacy route",r.status_code,r.text[:120])
        with next(deps.get_session()) as s:
            e=s.get(Entry,ids[-1])
            if flag=="archived": e.archived_at=datetime(2026,7,1)
            else: setattr(e,flag,True)
            s.commit()
        for q in (M,"when did we move house?"): print(flag,q,"=>",chat(client,q)[:140])
def test_space(client,monkeypatch):
    ids=keep(client,monkeypatch,[*ROUND,("We moved house today.","2026-06-03","Journal",None),("We moved house. Sort of Zebra.","2026-06-05","Journal",None)])
    with next(deps.get_session()) as s:
        for i in ids[-2:]: s.get(Entry,i).workspace_id="other"
        s.commit()
    print("default:",chat(client,M)[:200])
    r=client.post("/chat/stream",json={"question":M},headers={"X-Workspace-ID":"other"}); print("other:",r.text[:400])
def test_regex():
    lines={"plain":"we moved house "*3400,"the":"we moved "+"the my our new "*3400,"rains":"we moved house today"+", rain"*8300,"spaces":"we moved"+" "*50000+"house","digits":"1 "*25000,"months":"3 may "*8300,"stops":"we. "*12500,"ands":"we moved house today "+"and "*12500,"finally":"we "+"finally "*6200+"moved house","so":"so well "*6200+"we moved house","cap":"We went to "+"A"*50000,"hash":"#"*50000,"dots":"we moved house today "+"."*50000,"sp2":" "*50000+"x","comma":","*50000,"stars":"We moved house today "+"*_"*25000,"quote":"we moved house today "+"' "*25000,"nl":"we moved house today.\n"*2300,"dates":"1 June\n"*7100+"we moved house today","dash":"- "*25000}
    now=datetime(2026,12,26,20)
    worst=[]
    for k,l in lines.items():
        for q in QS:
            for suffix in ("","\n\nWe moved house today. we landed in lisbon today. we got a dog today"):
              n=[{"id":1,"content":l+suffix,"created_at":datetime(2026,6,3,12),"category":"Journal","tags":[],"archived":False,"draft":False,"edited_at":None}]
              t=time.perf_counter(); T.answer(n,q,now); worst.append((time.perf_counter()-t,k,q))
    print("REGEX",sorted(worst,reverse=True)[:6])
    w=[]
    for q in ("when "+"we moved "*5500,"what was going on when "+"a "*25000,"how long between "+"and "*12500,"how long after "+"did "*12500,"around "*7000):
        t=time.perf_counter(); T.asks(q); w.append((time.perf_counter()-t,q[:25]))
    print("Q",sorted(w,reverse=True))
def test_big(client,monkeypatch):
    from tests._clock import pin_clock
    from tests._life_notes import PINNED
    pin_clock(monkeypatch,PINNED)
    with next(deps.get_session()) as s:
        for i in range(2000):
            s.add(Entry(content=f"# Day {i}\n\nWe walked to the house by the river and moved the table. Item {i} in Lisbon street. "+"Rain and soup, a book on the sofa. "*12+("We moved house, more or less." if i%10==0 else ""),created_at=datetime(2020,1,1)+timedelta(days=i,hours=12)))
        s.commit()
        for q in QS:
            T0=[]
            for _ in range(3):
                t=time.perf_counter(); chat_life.answer(s,q,now=datetime(2026,12,26,20)); T0.append(round(time.perf_counter()-t,3))
            print("BIG",q,T0)
    for q in QS[:3]:
        t=time.perf_counter(); chat(client,q); print("ROUTE",q,round(time.perf_counter()-t,2))
