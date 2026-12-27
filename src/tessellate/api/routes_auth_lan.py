"""The sign-in routes for the local network: LAN access, trusted networks and devices, the address names and the watch stream.

The routes keep their paths (`routes_auth.router` includes this module's router, whose paths take the `/auth` prefix there). Names tests patch on `routes_auth` are read through it (`_base`).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from tessellate.core.passwords import NEW_PASSWORD_MIN_CHARS, password_matches
from tessellate.core import (
    afterunlock,
    lanlive,
    lanserve,
    lantrust,
    netbind,
    vault,
)
from tessellate.core.config import ConfigManager
from tessellate.core.deps import get_config, get_session
from tessellate.core.database import User
from tessellate.api.this_computer import this_computer_only
from tessellate.api import routes_auth as _base  # patched on the original by tests: read late
from tessellate.api.routes_auth import (
    MAX_PASSWORD_CHARS,
    _client_key,
    _device_tokens,
    _end_network_sessions,
    _forget_dead_tickets,
    _from_this_computer,
    _get_user,
    _refuse_if_throttled,
    _unlock_failed,
    _unlock_succeeded,
    require_unlock,
)

router = APIRouter(prefix="/auth", tags=["auth"])


class LanAccessBody(BaseModel):
    enabled: bool
    current_password: str | None = Field(default=None, max_length=MAX_PASSWORD_CHARS)


def _lan_state(config: ConfigManager, request: Request) -> dict:
    """The switch, who can reach the app, and the certificate's fingerprint
    (core/lancert.py), which a phone user compares with the warning."""
    from tessellate.core import lancert

    info = lancert.read(config.data_dir)
    trust = lantrust.load(config.data_dir)
    here = _from_this_computer(request)
    here_key = _current_network_key(config)
    return {
        "allow_lan": netbind.lan_enabled(config),
        **netbind.describe(config, request.url.port),
        "certificate": info.public() if info else None,
        #: INBOX 867: the overrides, the remembered networks and devices, and
        #: who is waiting. Devices and requests are this computer's to see.
        "any_network": trust["any_network"],
        "ask_new_devices": trust["ask_new_devices"],
        #: Brief 40: the app over plain http (off), the plain address a phone's
        #: camera opens for the trust page, and the handshakes refused so far.
        "plain_http": trust["plain_http"],
        "trust_urls": netbind.trust_urls(config, request.url.port),
        "failed_handshakes": lanserve.handshake_failures(),
        #: One row per network (`lantrust.listed`): a Wi-Fi name over its
        #: subnet, whichever of its records were read more or less fully.
        "networks": lantrust.listed(trust["networks"], here_key),
        "devices": lantrust.devices(config.data_dir) if here else [],
        "pending": lantrust.pending() if here else [],
        #: INBOX 896: networks the port stayed closed on, and those the
        #: person stopped trusting (`blocked`), to trust or forget.
        "untrusted": [
            {**n, "blocked": bool(n.get("blocked"))}
            for n in lantrust.listed([{**n, "blocked": bool(n.get("blocked"))} for n in trust["untrusted"]], here_key)
        ],
        "current_network": here_key,
        #: INBOX 900: the switch applies while the app runs.
        "live": lanlive.attached(),
        #: When LAN mode last switched itself off for lack of use (a date).
        "switched_off": trust["switched_off"],
        "unused_days": lantrust.UNUSED_DAYS,
        #: The short name and the proxy's domain names (WORLD_CLASS_PLAN design requests).
        "names": netbind.saved_address_names(config),
    }


def _current_network_key(config: ConfigManager) -> str:
    network = lantrust.current_network() if not netbind.is_loopback_bind() else None
    if network is None and netbind.lan_enabled(config):
        network = lantrust.network_for_display()
    return network.key if network is not None else ""


@router.get("/lan-access", dependencies=[Depends(require_unlock)])
def lan_access(request: Request, config: ConfigManager = Depends(get_config)) -> dict:
    """What Settings says about "Allow other devices on this network"."""
    return _lan_state(config, request)


@router.post("/lan-trust-page", dependencies=[Depends(require_unlock)])
def open_lan_trust_page(request: Request) -> dict:
    """Open the plain-http `/lan/trust` page for a quarter of an hour (the QR
    code's window, core/lanserve.py). This computer's call: it is the one
    that hands the certificate to a phone."""
    _base._require_this_computer(request)
    return {"open_seconds": int(lanserve.open_trust_page())}


@router.get("/lan-certificate.pem")
def download_lan_certificate(config: ConfigManager = Depends(get_config)) -> Response:
    """The authority's certificate, for a phone to install and trust (never a key).

    No unlock (INBOX 866): Settings' button is a plain navigation, because
    iOS installs a profile only from one, and a navigation carries no
    X-Auth-Token, so behind the lock it was a 401 every time. Nothing here is
    secret: every TLS handshake on the LAN port already sends this certificate.
    """
    from tessellate.core import lancert

    pem = lancert.authority_pem(config.data_dir)
    if pem is None:
        raise HTTPException(status_code=404, detail="No certificate yet. Turn on other devices first.")
    return Response(
        pem,
        media_type="application/x-x509-ca-cert",
        headers={"Content-Disposition": 'attachment; filename="memorymap-lan.crt"'},
    )


@router.post("/lan-certificate", dependencies=[Depends(require_unlock), Depends(this_computer_only)])
def regenerate_lan_certificate(
    request: Request,
    session: Session = Depends(get_session),
    config: ConfigManager = Depends(get_config),
) -> dict:
    """Settings, Other devices, "Regenerate certificate": a new key and
    certificate (core/lancert.py), handed to the running HTTPS listener so
    the next connection uses it. Every device that trusted the old one sees
    the warning once more, with the new fingerprint to compare."""
    from tessellate.core import lancert

    info = lancert.generate(config.data_dir)
    lancert.reload(info)
    _base.log_action(session, "edited", "user", None, "made a new certificate for other devices")
    session.commit()
    return _lan_state(config, request)


def _check_password_for_lan(request: Request, session: Session, password: str | None) -> User:
    """Every loosening of LAN mode asks for the password, like the switch."""
    user = _get_user(session)
    if user is None:
        raise HTTPException(status_code=400, detail="Set a password first.")
    client = _client_key(request)
    _refuse_if_throttled(client)
    if not password or not password_matches(password, user.password_hash):
        if password:
            _unlock_failed(client)
        raise HTTPException(status_code=401, detail="That isn't your current password.")
    _unlock_succeeded(client)
    return user


class LanPasswordBody(BaseModel):
    current_password: str | None = Field(default=None, max_length=MAX_PASSWORD_CHARS)


class LanOptionBody(BaseModel):
    name: str = Field(pattern="^(any_network|ask_new_devices|plain_http)$")
    enabled: bool
    current_password: str | None = Field(default=None, max_length=MAX_PASSWORD_CHARS)


@router.post("/lan-networks/allow", dependencies=[Depends(require_unlock)])
def allow_this_network(
    body: LanPasswordBody,
    request: Request,
    session: Session = Depends(get_session),
    config: ConfigManager = Depends(get_config),
) -> dict:
    """"Allow on this network": remembered, and the LAN port opens now.
    Only ever a loosening, so only from this computer (secscan-1011): a
    phone with the password must not open the port on a network the person
    at the computer never chose."""
    _base._require_this_computer(request)
    user = _check_password_for_lan(request, session, body.current_password)
    trust = lantrust.allow_current(config.data_dir)
    label = (trust.get("network") or {}).get("label") or "an unknown network"
    _base.log_action(session, "edited", "user", user.id, f"allowed other devices on {label}")
    session.commit()
    return _lan_state(config, request)


@router.delete("/lan-networks/{key}", dependencies=[Depends(require_unlock)])
def forget_network(key: str, request: Request, config: ConfigManager = Depends(get_config)) -> dict:
    """Forget a network, trusted or not: only ever lets fewer in, so no
    password, but the lists are this computer's to manage (INBOX 896), as
    Stop trusting is: a phone never edits them."""
    _base._require_this_computer(request)
    if not lantrust.forget_network(config.data_dir, key):
        raise HTTPException(status_code=404, detail="That network is not on the list.")
    return _lan_state(config, request)


@router.post("/lan-networks/{key}/trust", dependencies=[Depends(require_unlock)])
def trust_network(
    key: str,
    body: LanPasswordBody,
    request: Request,
    session: Session = Depends(get_session),
    config: ConfigManager = Depends(get_config),
) -> dict:
    """Trust a network from the untrusted list (INBOX 896): a loosening, so
    this computer only and with the password, like "Allow on this network"."""
    _base._require_this_computer(request)
    user = _check_password_for_lan(request, session, body.current_password)
    if not lantrust.trust_network(config.data_dir, key):
        raise HTTPException(status_code=404, detail="That network is not on the list.")
    _base.log_action(session, "edited", "user", user.id, "trusted a network for other devices")
    session.commit()
    return _lan_state(config, request)


@router.post("/lan-networks/{key}/untrust", dependencies=[Depends(require_unlock)])
def untrust_network(key: str, request: Request, config: ConfigManager = Depends(get_config)) -> dict:
    """"Stop trusting" (INBOX 896): only ever lets fewer in, so no password,
    but this computer's list is managed from this computer."""
    _base._require_this_computer(request)
    if not lantrust.untrust_network(config.data_dir, key):
        raise HTTPException(status_code=404, detail="That network is not on the list.")
    return _lan_state(config, request)


@router.post("/lan-notice/dismiss", dependencies=[Depends(require_unlock)])
def dismiss_lan_notice(request: Request, config: ConfigManager = Depends(get_config)) -> dict:
    """The "switched itself off after 14 days" notice was read."""
    _base._require_this_computer(request)
    lantrust.clear_switched_off(config.data_dir)
    return _lan_state(config, request)


@router.post("/lan-options", dependencies=[Depends(require_unlock)])
def set_lan_option(
    body: LanOptionBody,
    request: Request,
    session: Session = Depends(get_session),
    config: ConfigManager = Depends(get_config),
) -> dict:
    """"Allow on any network" and "Ask before a new device signs in". The
    looser setting of each asks for the password; the safer needs nothing."""
    looser = body.enabled if body.name in ("any_network", "plain_http") else not body.enabled
    if looser:
        # The looser direction is this computer's call (secscan-1011), as
        # `answer_device` is; the safer one is open to any signed-in device.
        _base._require_this_computer(request)
        user = _check_password_for_lan(request, session, body.current_password)
        _base.log_action(session, "edited", "user", user.id, f"other devices: {body.name.replace('_', ' ')} {'on' if body.enabled else 'off'}")
        session.commit()
    lantrust.set_flag(config.data_dir, body.name, body.enabled)
    return _lan_state(config, request)


class AddressNamesBody(BaseModel):
    local_name: str = Field(default="", max_length=63)
    allowed_hosts: list[str] = Field(default_factory=list, max_length=netbind.MAX_ALLOWED_HOSTS * 2)
    current_password: str | None = Field(default=None, max_length=MAX_PASSWORD_CHARS)


@router.post("/address-names", dependencies=[Depends(require_unlock)])
def set_address_names(
    body: AddressNamesBody,
    request: Request,
    session: Session = Depends(get_session),
    config: ConfigManager = Depends(get_config),
) -> dict:
    """**A name instead of localhost, and a domain behind a proxy** (the owner,
    "customise the domain name"): the short name the window opens
    (`<name>.localhost`, loopback only) and the host names a reverse proxy
    forwards (`TESSELLATE_ALLOWED_HOSTS` from Settings). This computer's call,
    like the rest of the network pane. A new domain loosens the rebinding
    guard, so it asks for the password; removing one, or the short name, does not.
    """
    _base._require_this_computer(request)
    raw_label = body.local_name.strip()
    label = netbind.clean_label(raw_label)
    if raw_label and not label:
        raise HTTPException(status_code=400, detail="Use letters, digits and hyphens for the short name, up to 63.")
    hosts = netbind.parse_hosts(body.allowed_hosts)
    typed = [t for t in body.allowed_hosts if str(t).strip()]
    for token in typed:
        if not netbind.parse_host(token):
            raise HTTPException(status_code=400, detail=f"“{str(token).strip()[:60]}” isn't a domain name. Use a name like notes.example.com.")
    if len(hosts) > netbind.MAX_ALLOWED_HOSTS:
        raise HTTPException(status_code=400, detail=f"At most {netbind.MAX_ALLOWED_HOSTS} domain names.")
    added = [h for h in hosts if h not in netbind.extra_allowed_hosts()]
    user = None
    if added:
        user = _check_password_for_lan(request, session, body.current_password)
    config.set_preference(netbind.LOCAL_NAME_PREF, label)
    config.set_preference(netbind.ALLOWED_HOSTS_PREF, hosts)
    netbind.apply_address_prefs(config)
    user = user or _get_user(session)
    if user is not None:
        _base.log_action(
            session, "edited", "user", user.id,
            f"address names: short name {label or 'none'}, domains {', '.join(hosts) or 'none'}",
        )
        session.commit()
    return _lan_state(config, request)


@router.post("/lan-devices/{device_id}/{verdict}", dependencies=[Depends(require_unlock)])
def answer_device(
    device_id: str,
    verdict: str,
    request: Request,
    session: Session = Depends(get_session),
    config: ConfigManager = Depends(get_config),
) -> dict:
    """Allow or Deny a device waiting to sign in: this computer only, since
    the point is that someone here says yes."""
    _base._require_this_computer(request)
    if verdict not in ("allow", "deny"):
        raise HTTPException(status_code=404, detail="Allow or deny.")
    held = {p["id"]: p for p in lantrust.pending()}.get(device_id)
    if held is None or not lantrust.decide(config.data_dir, device_id, verdict == "allow"):
        raise HTTPException(status_code=404, detail="That device is no longer waiting.")
    _base.log_action(session, "edited", "user", None, f"{'allowed' if verdict == 'allow' else 'refused'} {held['name']} at {held['address']}")
    session.commit()
    return _lan_state(config, request)


@router.delete("/lan-devices/{device_id}", dependencies=[Depends(require_unlock)])
def forget_device(device_id: str, request: Request, config: ConfigManager = Depends(get_config)) -> dict:
    """Remove an allowed device: it asks again next time, and its open
    sessions end now."""
    if not lantrust.forget_device(config.data_dir, device_id):
        raise HTTPException(status_code=404, detail="That device is not on the list.")
    for token in [t for t, owner in list(_device_tokens.items()) if owner == device_id]:
        _device_tokens.pop(token, None)
        _base._active_tokens.pop(token, None)
        vault.revoke([token])
    _forget_dead_tickets()
    return _lan_state(config, request)


WATCH_SLICE_SECONDS = 5.0


@router.get("/lan-watch", dependencies=[Depends(require_unlock)])
async def lan_watch(request: Request, since: int = -1, config: ConfigManager = Depends(get_config)) -> dict:
    """This computer's window waits here for a device to ask, or the network
    to change, so its notice comes at once rather than at the next poll. No
    thread is held while it waits."""
    _base._require_this_computer(request)
    deadline = _base.time.monotonic() + _base.WATCH_SECONDS
    #: Woken by the change itself; the slices only let a closed tab end the wait.
    with afterunlock.only_waiting():
        while _base.time.monotonic() < deadline and not await request.is_disconnected():
            if await lantrust.wait_version_change(since, min(WATCH_SLICE_SECONDS, deadline - _base.time.monotonic())):
                break
    trust = lantrust.status()
    serving = not netbind.is_loopback_bind() and trust["reason"] != "off"
    return {
        "version": lantrust.version(),
        "serving": serving,
        "held": None if trust["open"] or not serving else trust,
        "pending": lantrust.pending(),
        "in_use": serving and lanlive.in_use(),
        #: The status bar's LAN icon (INBOX 896): on, open, the reason it is
        #: closed, and a switched-off notice; the window waits here, so a
        #: network change reaches the icon within the watch's own beat.
        "allow_lan": netbind.lan_enabled(config),
        "live": lanlive.attached(),
        "error": lanlive.last_error(),
        "network": (trust["network"] or {}).get("label", "") if serving else "",
        "reason": trust["reason"] if serving else "",
        "switched_off": lantrust.load(config.data_dir)["switched_off"],
    }


@router.post("/lan-access", dependencies=[Depends(require_unlock)])
def set_lan_access(
    body: LanAccessBody,
    request: Request,
    session: Session = Depends(get_session),
    config: ConfigManager = Depends(get_config),
) -> dict:
    """Turn LAN mode on or off, for the next launch (WORLD_CLASS_PLAN §12).

    On needs the current password, checked and throttled like an unlock, for
    the reason `/auth/password-on-open` gives: an unlocked screen is not proof
    of knowing it, and this is the switch that puts the notebook on the
    network. Off needs nothing, since it only ever lets fewer in. The bind
    happens at launch (`__main__._run_server`), so the answer says whether a
    restart is still needed; nothing here opens a socket.
    """
    user = _get_user(session)
    if user is None:
        raise HTTPException(status_code=400, detail="Set a password first.")
    if body.enabled:
        this_computer_only(request)  # opening the network is this computer's call
        client = _client_key(request)
        _refuse_if_throttled(client)
        if not body.current_password or not password_matches(
            body.current_password, user.password_hash
        ):
            if body.current_password:
                _unlock_failed(client)
            raise HTTPException(status_code=401, detail="That isn't your current password.")
        _unlock_succeeded(client)
        # A password from before the eight-character floor can be a 4-digit
        # PIN, which the throttle slows but a network full of strangers (a
        # campus wifi) has all day to try. The password is in hand only here.
        if len(body.current_password) < NEW_PASSWORD_MIN_CHARS:
            raise HTTPException(
                status_code=400,
                detail=f"Change your password to at least {NEW_PASSWORD_MIN_CHARS} characters before letting other devices in.",
            )
    config.set_preference(netbind.LAN_PREF, body.enabled)
    ended = 0
    if body.enabled:
        # Made now, so Settings can show the fingerprint before a phone ever
        # connects (core/lancert.py).
        from tessellate.core import lancert

        lancert.ensure(config.data_dir)
        # INBOX 867: the network it was turned on in is the one it opens on.
        lantrust.remember_current(config.data_dir)
        lantrust.mark_turned_on(config.data_dir)
    else:
        # Off means off now: every other device is signed out, and the
        # listener below drops their connections (INBOX 900).
        ended = _end_network_sessions()
    #: INBOX 900: the launcher's supervisor opens or closes the LAN port now;
    #: the answer waits for it, so `restart_required` says what is true.
    live = lanlive.attached()
    if live:
        lanlive.wait_pass(lanlive.wake())
    _base.log_action(
        session, "edited", "user", user.id,
        f"allow other devices on this network: {'on' if body.enabled else 'off'}"
        + ("" if live else " (from the next launch)")
        + (f", {ended} other device{'' if ended == 1 else 's'} signed out" if ended else ""),
    )
    session.commit()
    return _lan_state(config, request)
