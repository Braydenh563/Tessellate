"""Turns the raw pictures into webp and writes proposals.json. Run from design/."""
import json, os
from PIL import Image
P=[]
def a(id,screen,kind,title,gain,cost,loses,now,new,width=1366,theme='light',also=()):
    P.append(dict(id=id,screen=screen,kind=kind,title=title,gain=gain,cost=cost,loses=loses,now=now,proposed=new,width=width,theme=theme,also=[dict(now=n,proposed=p,width=w,theme=t) for n,p,w,t in also]))
F,S,U,A,T='full redesign','smaller redesign','UX','accessibility','style'
D='-1366-light';K='-1366-dark';M='-390-light'
a('shell','Whole app',F,'One rail and one line instead of three bars','The page starts at the top of the window: about 170 of 768 pixels go to bars now, 58 after. There are six places to know, and Find reaches everything else.','L','Library, Chat and the rest move from the top to the side, so the hand has to learn them again. The status bar goes; its busy signs move to the foot of the rail.','notes'+D,'notes',also=[('notes'+K,'notes-dark',1366,'dark')])
a('today','Dashboard',F,'Today: one sentence, one box, one floor of tiles','Opening the app answers what is next and lets you type straight away. The notebook itself is the picture, and it grows by a tile with each note.','L','The movable widgets are no longer the first thing. They stay behind Customise, off by default.','dash'+D,'today',also=[('dash'+K,'today-dark',1366,'dark'),('dash'+M,'today-phone',390,'light')])
a('tiles','Whole app',T,'Each category is a tile with its own colour and its own cut','A note is known at a glance in a list, on the map or in an answer. The cut mark tells categories apart for people who do not see the colours apart.','M','The free choice of any small icon becomes a choice of cut; icons already chosen stay in the category list.','cats'+D,'tiles')
a('notes-phone','Notes on a phone',S,'Rows, not cards, and one button to write','Nine notes on a screen where there was one and a half. Writing is under the thumb on every page.','M','Links, reminder and tags are read in the note, not in the list.','notes'+M,'notes-phone',390,also=[('note'+M,'note-phone',390,'light')])
a('capture','Capture',S,'Writing a note is a blank page','Nothing to fill in before the first word. Where the note will go is told at the foot, with the reason, and can be changed there.','M','Category, tags and date fields are no longer in view; they open from the foot.','capture'+D,'capture')
a('days','Reminders and Timeline',F,'Days: one river for what is coming and what was written','What is ahead sits above the now line and what you wrote sits below it, so there is one place to look for anything with a date. A reminder is still typed in plain words.','L','Reminders and Timeline stop being two tabs. The table view moves into the menu.','rem'+D,'days',also=[('rem'+M,'days-phone',390,'light'),('time'+D,'days',1366,'light')])
a('week','Timeline calendar',S,'A week with hours, and what was written under it','You see the gaps in a day, which a month of cut-off titles cannot show.','M','Month is one press away and not the first view.','cal'+D,'week')
a('loops','Tasks, promises, questions, goals',F,'Still open: every loose end in one list','Four sub-tabs become one page: yours to do, waiting on somebody, not answered yet. Each line keeps the tile of the note it came from.','L','Four separate pages with their own filters. The filters move to the side list.','tasks'+D,'loops')
a('map','Graph',F,'The map: every note a tile, joined notes side by side','Titles can be read without zooming, and the same note is in the same place tomorrow. Picking a tile lights the ones it is joined to.','L','The floating web is no longer the first view. It stays in the view menu, because it shows long joins better.','graph'+D,'map',also=[('graph'+K,'map-dark',1366,'dark'),('graph'+M,'map-phone',390,'light')])
a('maplist','Graph',A,'The map as a list, for keys and screen readers','Everything the picture says can be read in words and walked with the arrow keys.','M','Nothing; it is one more view.','graph'+D,'maplist')
a('ask','Chat and Ask',F,'Ask: an answer you can check, with its sources beside it','The words the answer came from stand next to the sentence that used them. There is one place to ask, not one in Notes and one in Chat.','L','Speech bubbles, and the row of modes under the box: they fold into one menu that says what each may change.','chat'+D,'ask',also=[('chat'+K,'ask-dark',1366,'dark'),('chat'+M,'ask-phone',390,'light')])
a('library','Library',S,'Shelves that look like what they hold','A document shows its page and a board shows its drawing, so you find things by sight. Ten sub-tabs become one side list with counts.','M','The even grid of mixed cards; it stays as a view.','library'+D,'library',also=[('library'+M,'library-phone',390,'light')])
a('doc','Documents',S,'The page first, the tools when words are picked','The page gets the whole window at a comfortable line length. A note that says the same thing shows in the margin beside the line it bears on.','M','The standing row of formatting buttons. Tools opens it and can keep it open.','doc'+D,'doc',also=[('doc'+K,'doc-dark',1366,'dark'),('doc'+M,'doc-phone',390,'light')])
a('code','Code editor',S,'Run, and see what happened beside the line','The last result, a line to try and the problems found share one side panel. Nothing has to be opened to know whether the file works.','M','Some width for code; the panel folds away.','code'+D,'code')
a('board','Boards',S,'A board with one short tool rail and your notes at hand','Tools have names under them, and any note can be dragged on and stays a live note.','M','Less used tools move under More.','board'+D,'board')
a('mind','Mind maps',S,'Branches in tile colours, and the keys written down','Each branch is easy to follow, and the few keys that make a map fast are in view until you know them.','S','The row of layout tools, which moves into the menu.','mind'+D,'mind')
a('contact','Contacts',F,'A person, not a form','The page says when you meet next and what you meant to ask, then shows what you wrote about them. Empty fields are not shown; one link adds a detail.','M','Seeing every possible field at once.','contact'+D,'contact',also=[('contact'+M,'contact-phone',390,'light')])
a('meeting','Meetings',F,'A meeting has a page of its own while it happens','The points are at the left, your words in the middle, and decisions and jobs gather at the right as you type them. No bare headings or empty boxes are left in the note after.','L','The meeting as one plain note to edit; it is still kept as one when finished.','meeting'+D,'meeting')
a('stats','Statistics',S,'Your year in tiles, as a page','One sentence says what the figures mean, and every day is a tile you can open. It gets the full page and the back button.','M','Some small charts, which move under the question box.','stats'+D,'stats')
a('find','Search and command palette',S,'Find or do: one box with a preview','You can tell the right note before opening it. Things to do sit under things to open, so nobody has to know a command exists.','M','The filter chips; the Tab key steps through kinds.','find'+D,'find')
a('settings','Settings',S,'Settings as a page, showing the change as you make it','A note beside the controls changes with them, so there is no guessing. Few choices first, and the other 24 behind one line.','M','The wall of theme cards on opening.','set'+D,'settings',also=[('set'+M,'settings-phone',390,'light')])
a('lock','Sign-in',T,'The notebook, shut','The door looks like the place behind it. It says plainly that nothing leaves the computer.','S','The soft gradient and the badge.','lock'+D,'lock',also=[('lock'+K,'lock-dark',1366,'dark')])
a('first','First run',F,'Your first tile, before any set-up','A new person writes a real note in the first half minute and sees where it went. The password comes straight after, with something worth keeping behind it.','M','The welcome card and the three-step list. The note waits in memory until a password is set.','first0','first')
a('keys','Whole app',A,'Hold Alt to see every key','Every control shows its letter on the page itself, so the keyboard is learned in place and not from a list.','M','Alt is taken inside the app; it must give way to the browser and to screen readers.','notes'+D,'keys')
a('small-dash','Dashboard, present look',U,'Quick access on one line, set-up steps gone once used','The widgets start about 200 pixels higher, so the reader sees their notebook and not five large buttons.','S','The hint under each button; it moves to the tooltip. The steps stay in Help.','dash'+D,'s-dash'+D)
a('small-notes','Notes, present look',T,'Notes as writing: a book face, a category edge, fewer boxes','Your words look different from the app\'s words, and the boxes round every link and tag are gone. Joined notes become a count, as the side panel already lists them.','S','Following a link straight from the list; the side panel does it.','notes'+D,'s-notes'+D)
a('small-chat','Chat, present look',U,'No model is a fact, not a warning','One quiet line says where answers come from and offers a model, so the box reads as ready to use.','S','The menu that hides the notice; Settings keeps that switch.','chat0'+D,'s-chat'+D)
a('small-selected','Whole app, present look',A,'The chosen tab is solid, and focus has a strong ring','The chosen tab differs from the bar at 1.3 to 1 now; solid it is 5.9 to 1. People with low sight, or a phone in the sun, can tell where they are.','S','A little of the softness.','notes'+D,'s-sel'+D)
a('small-phone','Notes on a phone, present look',U,'Eight sub-tabs fold into the title','About 50 pixels go back to the notes, and the five sub-tabs that ran off the edge can all be seen in one menu.','S','One more press to change sub-tab.','notes'+M,'s-phone'+M,390)
a('small-bar','Library, present look',U,'The bottom bar folds into the top','Every page is 37 pixels taller. Back, forward and find are where a browser has them.','S','The open count leaves the corner, and undo stays on its keys and in the menu.','library'+D,'s-bar'+D)
if __name__=='__main__':
    os.makedirs('now',exist_ok=True);os.makedirs('proposed',exist_ok=True);done={}
    def conv(n,new):
        k=(n,new)
        if k not in done:
            src=f"{('rawnew' if n.startswith('s-') else 'raw') if new else 'rawnow'}/{n}.png";out=f"{'proposed' if new else 'now'}/{n}.webp"
            im=Image.open(src).convert('RGB');q=88
            while True:
                im.save(out,'WEBP',quality=q,method=4)
                if os.path.getsize(out)<395000:break
                q-=6
            done[k]=out;sizes[out]=im.size
        return done[k]
    sizes={}
    for p in P:
        for q in [p]+p['also']:
            q['now']=conv(q['now'],False);q['proposed']=conv(q['proposed'],True)
            assert sizes[q['now']]==sizes[q['proposed']],(p['id'],sizes[q['now']],sizes[q['proposed']])
        if not p['also']:del p['also']
    json.dump(P,open('proposals.json','w'),indent=1,ensure_ascii=False)
    used={os.path.basename(k[0]) for k in done if k[1]}
    print(len(P),'proposals',len(done),'pictures',sum(os.path.getsize(f) for f in done.values())//1024,'KB max',max(os.path.getsize(f) for f in done.values()));print('unused',[f for f in os.listdir('raw') if f[:-4] not in used],[f for f in os.listdir('rawnow') if (f[:-4],False) not in done])
