"""Loopback spelled oddly is still this computer (L-general-122)."""

import pytest

from tessellate.core import egress


@pytest.mark.parametrize("host", ["localhost.", "LOCALHOST", "foo.localhost", "app.localhost."])
def test_loopback_names_are_this_computer(host):
    assert egress.scope_of(host) == "this_computer"


def test_lookalike_is_still_internet():
    assert egress.scope_of("notlocalhost.com") == "internet"
