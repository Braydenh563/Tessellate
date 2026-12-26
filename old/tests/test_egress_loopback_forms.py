"""Loopback spelled oddly is still this computer (L-general-122)."""

import pytest

from tessellate.core import egress


@pytest.mark.parametrize("host", ["localhost.", "LOCALHOST", "foo.localhost", "app.localhost."])
def test_loopback_names_are_this_computer(host):
    assert egress.scope_of(host) == "this_computer"


def test_lookalike_is_still_internet():
    assert egress.scope_of("notlocalhost.com") == "internet"


def test_numeric_spellings_of_loopback_are_this_computer():
    from tessellate.core import egress

    for host in ("0x7f000001", "2130706433", "127.1", "0177.0.0.1"):
        assert egress.scope_of(host) == "this_computer", host
    assert egress.scope_of("1.example.com") == "internet"
    assert egress.scope_of("8.8.8.8") == "internet"
