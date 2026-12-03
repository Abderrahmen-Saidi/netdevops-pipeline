import pytest
from helpers import wait_until, ospf_neighbor_full, has_ospf_route, wan_adjacencies, expected_routes


def lab_converged():
    return (
        all(ospf_neighbor_full(r, nid) for r, nid, _ in wan_adjacencies())
        and all(has_ospf_route(r, p, nh) for r, p, nh in expected_routes())
    )


@pytest.fixture(scope="session", autouse=True)
def lab_ready():
    if not wait_until(lab_converged, timeout=120):
        pytest.exit("Lab did not converge in 120s. Is it deployed? Try: make up", returncode=2)


def pytest_collection_modifyitems(items):
    # Stable sort: tests marked "destructive" move to the end, others keep their order
    items.sort(key=lambda item: item.get_closest_marker("destructive") is not None)
