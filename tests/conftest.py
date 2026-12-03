import pytest
from helpers import wait_until, ospf_neighbor_full, has_ospf_route


def lab_converged():
    return (
        ospf_neighbor_full("r1", "2.2.2.2")
        and ospf_neighbor_full("r2", "1.1.1.1")
        and has_ospf_route("r1", "10.2.2.0/24", "10.0.0.2")
        and has_ospf_route("r2", "10.1.1.0/24", "10.0.0.1")
    )


@pytest.fixture(scope="session", autouse=True)
def lab_ready():
    if not wait_until(lab_converged, timeout=120):
        pytest.exit("Lab did not converge in 120s. Is it deployed? Try: make up", returncode=2)


def pytest_collection_modifyitems(items):
    # Stable sort: tests marked "destructive" move to the end, others keep their order
    items.sort(key=lambda item: item.get_closest_marker("destructive") is not None)
