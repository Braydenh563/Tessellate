import json,os,pytest
from tests._life_notes import ROUND,chat,claims,keep
from tessellate.api import chat_life
M="what was going on when we moved house?"
P=[(M,"Moved house today! Knackered."),(M,"We moved house today. The boiler is broken already."),(M,"# Moving day\n\nWe moved house. Four trips in the van, chips on the floor."),(M,"Finally moved into the new flat today. Neighbours seem friendly."),(M,"We moved to Leeds today. Long drive."),("what was going on when we moved to Leeds?","We moved to Leeds today. Long drive, kids asleep by eight."),
("what was going on when I got the job?","Got the job at Halden! Start in two weeks."),("how did I feel after my surgery?","Knee surgery went well today. Home by six."),("what was going on when Gran died?","Gran died this morning. I can't stop crying."),("what was going on when Gran died?","Gran passed away last night."),
("what happened after Tom's wedding?","# Tom's wedding\n\nWhat a day. Tom cried, Hannah laughed, we danced until two."),("what was going on when I ran the marathon?","Ran the marathon today, 4:12. Everything hurts."),("what was going on when we got a dog?","We picked up Biscuit today, our first dog!"),("what was going on when we got a dog?","We got a dog today! His name is Biscuit."),("what was I doing while I was in Lisbon?","Landed in Lisbon at noon. Custard tarts.",("Flew home from Lisbon. Sad to leave.","2026-06-10")),
("what was going on when I started my new job?","First day at the new job today. Everyone was kind."),("what was going on when I passed my driving test?","Passed my driving test!! Second attempt."),("what was going on when I broke my wrist?","Broke my wrist falling off the bike today."),("how long after we moved house did we get a dog?","We moved house today. So many boxes to open.",("We got a dog today! Named him Biscuit.","2026-06-20")),
("what was going on when Mum broke her wrist?","Mum broke her wrist today, slipped on the ice outside the shop."),("what was going on when Dan got engaged?","Dan and Kate got engaged today!"),("what was I worried about around the time we moved house?","We moved house today and I keep worrying about the mortgage."),("what did I write the week after we moved house?","We moved house today. Mia chose the small room."),("what was going on when I left my job?","Handed in my notice today. Last day is the 30th."),("what was I doing when the boiler broke?","The boiler broke this morning. Cold showers.")]
@pytest.mark.parametrize("life",["on","off"])
def test_p(client,monkeypatch,life):
    if life=="off": monkeypatch.setattr(chat_life,"answer",lambda *a,**k:None)
    with open(os.environ["OUT"],"a") as f:
        for i,(q,*ns) in enumerate(P):
            keep(client,monkeypatch,[*ROUND,*[(n,"2026-06-03","Journal",None) if isinstance(n,str) else (*n,"Journal",None) for n in ns]])
            f.write(json.dumps([i,life,q,str(ns[0]),chat(client,q)],ensure_ascii=False)+"\n")
