"""Source text: the notices are markup and frontend JS, and pytest has no browser or Notification permission.

The line about system notifications (Reminders tab; Settings, General), LEDGER L914 b and c.

The stated intent moved (owner, 2026-12-22: "can there be a popup allow button or button to open the
notifications panel and highlight the correct toggle button?"): the help used to list every browser's
steps in the markup, under a line shown only when `denied`. Now "not asked yet" shows an Allow button
that raises the browser's own prompt, "denied" opens this browser's steps alone, and on this computer
a button opens the system's notification page. The words and the logic are reminder-notify.js's (lazy),
so these run that file in node against a small fake page.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR
from tests._app_js import frontend_text
from tests._surface_assets import surface_text

STATUS = frontend_text("status.js")
LAZY = (JS_DIR / "reminder-notify.js").read_text(encoding="utf-8")
SYNC = re.search(r"^function syncNotifBlocked\(.*?^\}", STATUS, re.S | re.M).group(0)
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

CHROME = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"
UAS = {
    "chrome": CHROME,
    "edge": CHROME + " Edg/140.0",
    "firefox": "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0",
    "safari": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15",
    "phone": "Mozilla/5.0 (Linux; Android 15) AppleWebKit/537.36 Chrome/140.0 Mobile Safari/537.36",
}


def test_the_line_is_synced_when_the_reminders_tab_and_settings_are_built():
    assert 'onSurface("settings-general", syncNotifBlocked);' in STATUS
    assert 'onSurface("reminders", syncNotifBlocked);' in STATUS


def test_adding_the_first_reminder_brings_the_line_without_waiting_for_the_minute():
    badge = frontend_text("shell-reminders.js")
    body = badge[badge.index("reminderCounts = { open: open.length, due };") :]
    assert "syncNotifBlocked();" in body[: body.index("let badge")]


@pytest.mark.parametrize("surface", ["reminders", "settings"])
def test_both_surfaces_carry_the_same_parts_and_no_list_of_browsers(surface):
    html = surface_text(surface)
    for part in ('class="small notif-allow hidden">Allow</button>', "notif-say", "notif-how",
                 'class="notif-steps"', "<b>Still works</b> Reminders ring and show"):
        assert part in html, part
    #: The launcher's line, which only Settings shows.
    assert ("notif-system hidden" in html) is (surface == "settings")
    assert "Chrome and Edge:" not in html


def _run(permission: str | None, *, ua: str = CHROME, reminders_open: int = 1, off: bool = False,
         health: dict | None = None, then: str = "") -> dict:
    """Run the sync over a Reminders line (the one with the x) and a Settings line."""
    script = f"""
globalThis.window = globalThis;
globalThis.appState = {{ subscribe() {{}} }};
const listeners = {{}}, toasts = [], copied = [], posted = [];
let asked = 0;
function el(tag, extra = {{}}) {{
  const node = {{ tag, children: [], dataset: {{}}, textContent: "", hidden: false, on: {{}},
    classList: {{ toggle(c, v) {{ if (c === "hidden") node.hidden = v; }}, contains: (c) => c === "hidden" && node.hidden }},
    append(...c) {{ node.children.push(...c); }}, appendChild(c) {{ node.children.push(c); return c; }},
    replaceChildren(...c) {{ node.children = c; }},
    addEventListener(k, f) {{ node.on[k] = f; }}, setAttribute() {{}}, ...extra }};
  return node;
}}
function line(mine) {{
  const parts = {{ ".notif-say": el("span"), ".notif-allow": el("button"), ".notif-how": el("button"), ".notif-system": el("button") }};
  return el("div", {{ hidden: true, parts, checkVisibility() {{ return !this.hidden; }}, querySelector: (s) => s === "#notif-x" ? (mine ? {{}} : null) : parts[s] }});
}}
const lines = [line(true), line(false)];
const steps = el("div");
globalThis.document = {{
  hidden: false, createElement: (t) => el(t),
  querySelector: () => lines[0],
  querySelectorAll: (s) => s === ".notif-blocked" ? lines : s === ".notif-steps" ? [steps] : [],
  addEventListener: (k, f) => (listeners[k] ||= []).push(f),
}};
globalThis.addEventListener = (k, f) => (listeners["window:" + k] ||= []).push(f);
const status = {{}};
if ({json.dumps(permission)} !== null) {{
  globalThis.Notification = {{ permission: {json.dumps(permission)},
    requestPermission: async () => {{ asked++; Notification.permission = "granted"; }} }};
}}
Object.defineProperty(globalThis, "navigator", {{ configurable: true, value: {{ userAgent: {json.dumps(ua)},
  permissions: {{ query: async () => status }} }} }});
globalThis.location = {{ origin: "http://127.0.0.1:8798" }};
globalThis.prefs = {{ get: () => {json.dumps(off)}, set() {{}} }};
globalThis.reminderCounts = {{ open: {reminders_open} }};
globalThis.healthFacts = async () => ({json.dumps(health or {})});
globalThis.toast = (t) => toasts.push(t);
globalThis.copyToClipboard = async (t) => copied.push(t);
globalThis.apiJson = async (url, o) => posted.push([url, o && o.method]);
{LAZY}
{SYNC}
globalThis.lazyScript = async () => true;
const tick = () => new Promise((r) => setTimeout(r, 5));
const walk = (n) => [n, ...(n.children || []).flatMap(walk)];
const view = (l) => ({{ shown: !l.hidden, say: l.parts[".notif-say"].textContent,
  allow: !l.parts[".notif-allow"].hidden, how: !l.parts[".notif-how"].hidden, system: !l.parts[".notif-system"].hidden }});
(async () => {{
  await announceReminders.notice();
  await tick();
  {then}
  const all = walk(steps);
  process.stdout.write(JSON.stringify({{ reminders: view(lines[0]), settings: view(lines[1]), toasts, asked, copied, posted,
    steps: all.filter((n) => n.tag === "li").map((n) => n.textContent),
    text: all.map((n) => n.textContent).join(" | "),
    buttons: all.filter((n) => n.tag === "button").map((n) => n.textContent) }}));
}})();
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@needs_node
def test_not_asked_yet_offers_allow():
    out = _run("default")
    for line in (out["reminders"], out["settings"]):
        assert line == {"shown": True, "say": "Notifications are off.", "allow": True, "how": False, "system": False}


@needs_node
def test_with_no_open_reminder_only_settings_says_so():
    out = _run("default", reminders_open=0)
    assert not out["reminders"]["shown"] and out["settings"]["shown"]


@needs_node
def test_the_x_holds_for_the_reminders_line_alone():
    for permission in ("default", "denied"):
        out = _run(permission, off=True)
        assert not out["reminders"]["shown"] and out["settings"]["shown"]


@needs_node
@pytest.mark.parametrize("permission", ["granted", None])
def test_granted_or_no_notification_api_shows_nothing(permission):
    out = _run(permission)
    assert not out["reminders"]["shown"] and not out["settings"]["shown"]


@needs_node
def test_allow_asks_from_the_press_then_the_line_goes_and_says_so():
    press = """const target = { closest: (s) => s === ".notif-allow" ? {} : null };
  listeners.click.forEach((f) => f({ target })); await tick();"""
    out = _run("default", then=press)
    assert out["asked"] == 1
    assert not out["reminders"]["shown"] and not out["settings"]["shown"]
    assert out["toasts"] == ["Notifications are on."]


@needs_node
@pytest.mark.parametrize("event", ['status.onchange()', 'listeners["window:focus"].forEach((f) => f())',
                                   'listeners.visibilitychange.forEach((f) => f())'])
def test_a_permission_changed_elsewhere_is_noticed_and_said_once(event):
    out = _run("denied", then=f'Notification.permission = "granted"; {event}; await tick(); {event}; await tick();')
    assert not out["reminders"]["shown"] and out["toasts"] == ["Notifications are on."]


@needs_node
@pytest.mark.parametrize(("name", "words"), [
    ("chrome", "Notifications switch"), ("edge", "lock icon"), ("firefox", "beside Blocked"),
    ("safari", "Websites"), ("phone", "for this site"),
])
def test_denied_gives_this_browsers_steps_alone(name, words):
    out = _run("denied", ua=UAS[name])
    assert out["reminders"] == {"shown": True, "say": "Notifications are blocked.", "allow": False, "how": True, "system": False}
    own = out["text"].split("Other browsers")[0]
    assert words in own
    assert ("Copy settings address" in out["buttons"]) is (name in ("chrome", "edge"))


@needs_node
@pytest.mark.parametrize(("name", "scheme"), [("chrome", "chrome"), ("edge", "edge")])
def test_the_copy_button_copies_this_sites_settings_address(name, scheme):
    press = 'walk(steps).find((n) => n.textContent === "Copy settings address").on.click(); await tick();'
    out = _run("denied", ua=UAS[name], then=press)
    assert out["copied"] == [f"{scheme}://settings/content/siteDetails?site=http%3A%2F%2F127.0.0.1%3A8798"]
    assert "address bar" in out["text"]


@needs_node
def test_on_this_computer_the_steps_offer_the_systems_page():
    press = 'walk(steps).find((n) => n.textContent === "Open notification settings").on.click(); await tick();'
    out = _run("denied", health={"notification_settings": True}, then=press)
    assert out["posted"] == [["/system/open-notification-settings", "POST"]]
    assert "Open notification settings" not in _run("denied")["buttons"]


@needs_node
def test_where_the_launcher_posts_them_nothing_is_blocked():
    """The page's permission is not used then (`showReminderNotification` returns early)."""
    out = _run("denied", health={"os_notify": True, "desktop": True, "notification_settings": True})
    assert not out["reminders"]["shown"]
    assert out["settings"] == {"shown": True, "say": "This computer posts reminder notifications itself.",
                               "allow": False, "how": False, "system": True}
    assert not _run("denied", health={"os_notify": True})["settings"]["shown"]


@needs_node
def test_the_desktop_window_without_its_own_notifier_gets_its_own_steps():
    out = _run("denied", health={"desktop": True, "notification_settings": True})
    assert "Turn on notifications for Tessellate." in out["steps"]
    assert "Copy settings address" not in out["buttons"]


# --- the system's page -----------------------------------------------------------

PATH = "/system/open-notification-settings"


@pytest.mark.parametrize(("platform", "uri"), [
    ("win32", "ms-settings:notifications"),
    ("darwin", "x-apple.systempreferences:com.apple.preference.notifications"),
    ("linux", None),
])
def test_the_route_opens_a_fixed_address_per_system(client, monkeypatch, platform, uri):
    from tessellate.api import routes_maintenance

    opened = []
    monkeypatch.setattr(routes_maintenance.sys, "platform", platform)
    monkeypatch.setattr(routes_maintenance.os, "startfile", opened.append, raising=False)
    monkeypatch.setattr(routes_maintenance.subprocess, "Popen", lambda args, **kw: opened.append(args[1]))
    response = client.post(PATH, json={"uri": "file:///etc/passwd"})
    assert response.status_code == (200 if uri else 404)
    assert opened == ([uri] if uri else [])


def test_a_system_that_refuses_is_a_503(client, monkeypatch):
    from tessellate.api import routes_maintenance

    def refuse(*args, **kwargs):
        raise OSError("no handler")

    monkeypatch.setattr(routes_maintenance.sys, "platform", "darwin")
    monkeypatch.setattr(routes_maintenance.subprocess, "Popen", refuse)
    response = client.post(PATH)
    assert response.status_code == 503


def test_another_device_cannot_open_it_and_is_not_offered_it(client, monkeypatch):
    """The guard is `this_computer_only` (tests/test_this_computer_only.py lists
    the route); health is what keeps the button off a phone."""
    from tessellate.api import routes_maintenance

    #: A pretended Windows sends `shutil.which` to `_winapi`, which this machine has none of (Python 3.12 on).
    monkeypatch.setattr(shutil, "which", lambda *args, **kwargs: None)
    monkeypatch.setattr(routes_maintenance.sys, "platform", "win32")
    assert client.get("/health").json()["notification_settings"] is True
    theirs = client.get("/health", headers={"x-forwarded-for": "10.0.0.9"}).json()
    assert theirs["notification_settings"] is False
