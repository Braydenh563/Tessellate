"""One empty read of this computer's addresses does not shut a serving LAN port (L-general-93).

CI reset a phone's TLS handshake after two good LAN requests (#320, test_lan.py's on and off
test) and an IPv6 request ended in an SSL EOF (job 142414308642). Both have one trigger in
common: a moment when the address list reads empty. The gate then read "no network at all" and
closed the port (the kernel resets every connection still in its backlog), and the accept loop's
own-address set went empty, so a connection from this computer's global IPv6 address was
accepted and closed unread. Neither reproduced on demand (0 empty reads in 1,308), so each is
simulated here. With no address at all no other device can reach the port, so a second look
before shutting costs nothing; a real loss of the network still shuts it on that second look.
"""
from __future__ import annotations

import pytest

from tessellate.core import lanserve, lantrust, netid

NET = netid.Network("192.168.1.1", "aa:bb:cc:dd:ee:ff", "192.168.1.0/24", address="192.168.1.20")


@pytest.fixture
def serving(tmp_path, monkeypatch):
    monkeypatch.setattr(lantrust, "_gate", dict(lantrust._gate))
    monkeypatch.setattr(lantrust, "_run", dict(lantrust._run))
    monkeypatch.setattr(lantrust, "_missed", {"since": None})
    monkeypatch.setattr(lantrust, "OFFLINE_RECHECK_SECONDS", 0.0)
    monkeypatch.setattr(netid, "gateway", lambda: "")
    state = lantrust.load(tmp_path)
    lantrust._remember(state, NET)
    lantrust.save(tmp_path, state)
    assert lantrust.refresh(tmp_path, NET, online=True)["open"] is True
    return tmp_path


def _reads(monkeypatch, *addresses):
    """Each live look reads the router (None while no address) and the address list once."""
    seq = iter(addresses)
    now = {"list": []}

    def next_list():
        now["list"] = next(seq)
        return now["list"]

    monkeypatch.setattr(netid, "read", lambda: NET if next_list() else None)
    monkeypatch.setattr(lantrust, "addresses_probe", lambda: now["list"])
    monkeypatch.setattr(lantrust, "online_probe", lambda: bool(now["list"]))


def test_one_empty_address_read_does_not_shut_a_serving_gate(serving, monkeypatch):
    _reads(monkeypatch, [], ["192.168.1.20"])
    assert lantrust.refresh(serving)["reason"] == "allowed"
    assert lantrust.is_open()


def test_one_empty_read_keeps_it_open_on_any_network_too(serving, monkeypatch):
    lantrust.set_flag(serving, "any_network", True)
    lantrust._gate["network"] = None  # opened by "Allow on any network", the router never read
    monkeypatch.setattr(netid, "read", lambda: None)
    lists = iter([[], ["10.0.0.5"]])
    now = {"list": []}
    monkeypatch.setattr(lantrust, "online_probe", lambda: bool(now.update(list=next(lists)) or now["list"]))
    monkeypatch.setattr(lantrust, "addresses_probe", lambda: now["list"])
    assert lantrust.refresh(serving)["reason"] == "any_network"


def test_a_real_loss_of_every_address_still_shuts_it(serving, monkeypatch):
    _reads(monkeypatch, [], [])
    assert lantrust.refresh(serving)["reason"] == "no_network"
    assert not lantrust.is_open()


def test_a_gate_already_shut_takes_no_second_look(tmp_path, monkeypatch):
    monkeypatch.setattr(lantrust, "_gate", dict(lantrust._gate, open=False, network=None))
    looks = []
    monkeypatch.setattr(netid, "read", lambda: looks.append(1))
    monkeypatch.setattr(lantrust, "online_probe", lambda: False)
    assert lantrust.refresh(tmp_path)["reason"] == "no_network"
    assert len(looks) == 1


def test_an_empty_address_read_keeps_this_computers_own_addresses(monkeypatch):
    lists = iter([["192.0.2.2", "2001:db8:1:2::7"], []])
    monkeypatch.setattr(lanserve.netbind, "lan_addresses", lambda include_v6=None: next(lists))
    try:
        lanserve.refresh_own_prefixes()
        lanserve.refresh_own_prefixes()
        assert lanserve.client_allowed("192.0.2.2")
        assert lanserve.client_allowed("2001:db8:1:2::9", None) is False  # documentation range: not global
        assert "2001:db8:1:2::7" in lanserve._own_addresses
    finally:
        monkeypatch.undo()
        lanserve.refresh_own_prefixes()
