import pytest
from helpers import run, wait_until, ping, ospf_neighbor_full, has_ospf_route


@pytest.fixture
def restore_wan():
    """Safety net: even if the test fails halfway, always bring the link back up."""
    yield
    run("r1", "ip", "link", "set", "eth2", "up")
    wait_until(lambda: ospf_neighbor_full("r1", "2.2.2.2"), timeout=90)


@pytest.mark.destructive
def test_wan_failure_and_recovery(restore_wan):
    # 1. Break the WAN link
    run("r1", "ip", "link", "set", "eth2", "down")

    # 2. The failure must be detected: the route disappears, traffic stops
    assert wait_until(lambda: not has_ospf_route("r1", "10.2.2.0/24", "10.0.0.2"), timeout=60), \
        "route to Site B still present after link failure"
    assert wait_until(lambda: not ping("pc1", "10.2.2.10"), timeout=30), \
        "pc1 can still reach pc2 although the WAN is down"

    # 3. Repair the link
    run("r1", "ip", "link", "set", "eth2", "up")

    # 4. Everything must recover automatically
    assert wait_until(lambda: ospf_neighbor_full("r1", "2.2.2.2"), timeout=90), "adjacency did not recover"
    assert wait_until(lambda: has_ospf_route("r1", "10.2.2.0/24", "10.0.0.2"), timeout=60), "route did not return"
    assert wait_until(lambda: ping("pc1", "10.2.2.10"), timeout=30), "connectivity did not recover"
