"""JavaScript the desk companion runs in the app window (split from desk_companion.py,
L624): the click targets, the size and walk writes and the Companion panel's reads and
writes of the app's own prefs. Plain strings; `desk_companion` re-exports them."""

from __future__ import annotations


#: What a click on a reminder's card runs in the app window: the Reminders tab, behind
#: the same lock guard as the tray's items and a notification's own click.
REMINDERS_SCRIPT = (
    "if (document.getElementById('lock-overlay')?.classList.contains('hidden')"
    " && typeof switchTab === 'function') { switchTab('reminders'); }"
)

#: Appearance > Companion size, written as the app's own handle writes it (`nameMarkBuddySetSize`: the pref, the select
#: that shows "As you sized it", the in-app figure), from the desk figure's handle. `%s` is a number.
SIZE_SCRIPT = (
    "(function(){try{const v=%s;if(typeof nameMarkBuddySetSize==='function')nameMarkBuddySetSize(v,true);"
    "else prefs.set('avatar-buddy-size',String(v));return true}catch(e){return false}})()"
)
#: "Let it walk": the app's own setting set to Always, as its menu would, then the
#: setting's hint refreshed. True when the app window did it.
WALK_SCRIPT = (
    "(function(){try{prefs.set('avatar-buddy-motion','always');"
    "if(typeof nameMarkBuddyMotionApply==='function')nameMarkBuddyMotionApply();return true}catch(e){return false}})()"
)
#: What the right-click "Companion" panel needs of the app window: whether it is locked
#: and the choices the app's own menu and Appearance keep (`avatar-buddy`: off, me,
#: persona, atlas, custom; `atlas-look`; the saved companions in `avatar-buddy-presets`).
COMPANION_LOCK = (
    "const lk=document.getElementById('lock-overlay');"
    "if(lk&&!lk.classList.contains('hidden'))return 'locked';"
)
COMPANION_SCRIPT = (
    "(function(){try{const lk=document.getElementById('lock-overlay');"
    "const locked=!!(lk&&!lk.classList.contains('hidden'));let presets=[];"
    "try{const l=prefs.json('avatar-buddy-presets',[]);if(Array.isArray(l))presets=l.map(function(p){"
    "const v=(p&&p.values)||{};return {name:String((p&&p.name)||'').slice(0,30),who:String(v['avatar-buddy']||''),look:String(v['atlas-look']||'')}})}catch(e){}"
    "return JSON.stringify({locked:locked,who:prefs.get('avatar-buddy',null)||'off',"
    "look:typeof appearancePref==='function'?appearancePref('atlas-look'):'auto',presets:presets})}catch(e){return ''}})()"
)
#: Writes the app's own prefs for an Atlas choice, as its Companion menu does (the select's
#: change handlers: `avatar-buddy`, then the custom row, the corner companion and the size row
#: follow; `atlas-look` repaints), and says "ok". A locked app is refused.
COMPANION_ATLAS = (
    "(function(){try{" + COMPANION_LOCK + "prefs.set('avatar-buddy','atlas');prefs.set('atlas-look',%s);"
    "if(typeof mountBuddyCustom==='function')mountBuddyCustom();"
    "if(typeof atlasRepaint==='function')atlasRepaint();"
    "if(typeof syncNameMarkBuddy==='function')syncNameMarkBuddy();"
    "if(typeof nameMarkBuddySizeSelect==='function')nameMarkBuddySizeSelect();return 'ok'}catch(e){return 'error'}})()"
)
#: One of the person's own companions (`me`, `persona`, `custom`): the same writes, without an Atlas look.
COMPANION_KIND = (
    "(function(){try{" + COMPANION_LOCK + "prefs.set('avatar-buddy',%s);"
    "if(typeof mountBuddyCustom==='function')mountBuddyCustom();"
    "if(typeof syncNameMarkBuddy==='function')syncNameMarkBuddy();"
    "if(typeof nameMarkBuddySizeSelect==='function')nameMarkBuddySizeSelect();return 'ok'}catch(e){return 'error'}})()"
)
#: A saved companion applied by its own function when the app has loaded it; else its two
#: prefs the overlay shows are written at once and the rest follows when the module loads.
COMPANION_PRESET = (
    "(function(){try{" + COMPANION_LOCK + "const p=(prefs.json('avatar-buddy-presets',[])||[])[%d];"
    "if(!p||p.name!==%s)return 'gone';const v=p.values||{};"
    "if(typeof nameMarkBuddyApplyPreset==='function'){nameMarkBuddyApplyPreset(p);return 'ok'}"
    "prefs.set('avatar-buddy',v['avatar-buddy']||'off');"
    "if(v['atlas-look'])prefs.set('atlas-look',v['atlas-look']);else prefs.remove('atlas-look');"
    "if(typeof syncNameMarkBuddy==='function')syncNameMarkBuddy();"
    "if(typeof ensureModule==='function')ensureModule('companionMenu').then(function(){"
    "if(typeof nameMarkBuddyApplyPreset==='function')nameMarkBuddyApplyPreset(p)});return 'ok'}catch(e){return 'error'}})()"
)

#: Settings, only past the lock screen, as the tray's own items go.
SETTINGS_SCRIPT = (
    "if (document.getElementById('lock-overlay')?.classList.contains('hidden')"
    " && typeof openSettingsModal === 'function') { openSettingsModal('models', 'avatar-buddy'); }"
)


#: New reminder and Open today: the Reminders tab with its quick field focused, and the dashboard,
#: both only past the lock screen like Settings.
NEW_REMINDER_SCRIPT = (
    "if (document.getElementById('lock-overlay')?.classList.contains('hidden')"
    " && typeof switchTab === 'function') { switchTab('reminders');"
    " setTimeout(() => document.getElementById('reminder-magic')?.focus(), 400); }"
)
TODAY_SCRIPT = (
    "if (document.getElementById('lock-overlay')?.classList.contains('hidden')"
    " && typeof switchTab === 'function') { switchTab('dashboard'); }"
)
