import pytest
from helpers import router_interfaces, has_address

IFACES = router_interfaces()


@pytest.mark.parametrize(
    "node, ifname, ip", IFACES, ids=[f"{n}:{i}" for n, i, _ in IFACES]
)
def test_interface_has_configured_address(node, ifname, ip):
    assert has_address(node, ifname, ip)
