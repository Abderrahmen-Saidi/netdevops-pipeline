import pytest
from helpers import ospf_neighbor_full, has_ospf_route, wan_adjacencies, expected_routes

ADJACENCIES = [(r, nid) for r, nid, _ in wan_adjacencies()]
ROUTES = expected_routes()


@pytest.mark.parametrize(
    "node, neighbor_id", ADJACENCIES, ids=[f"{n}-sees-{i}" for n, i in ADJACENCIES]
)
def test_ospf_adjacency_full(node, neighbor_id):
    assert ospf_neighbor_full(node, neighbor_id)


@pytest.mark.parametrize(
    "node, prefix, nexthops", ROUTES, ids=[f"{n}->{p}" for n, p, _ in ROUTES]
)
def test_remote_lan_learned_via_ospf(node, prefix, nexthops):
    assert has_ospf_route(node, prefix, nexthops)
