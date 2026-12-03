import pytest
from helpers import ospf_neighbor_full, has_ospf_route


@pytest.mark.parametrize("node, neighbor", [("r1", "2.2.2.2"), ("r2", "1.1.1.1")])
def test_ospf_adjacency_full(node, neighbor):
    assert ospf_neighbor_full(node, neighbor)


@pytest.mark.parametrize("node, prefix, nexthop", [
    ("r1", "10.2.2.0/24", "10.0.0.2"),
    ("r2", "10.1.1.0/24", "10.0.0.1"),
])
def test_remote_lan_learned_via_ospf(node, prefix, nexthop):
    assert has_ospf_route(node, prefix, nexthop)
