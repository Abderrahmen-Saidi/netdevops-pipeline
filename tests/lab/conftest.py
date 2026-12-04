import time

import pytest
from helpers import wait_until, lab_converged

CONVERGENCE = {}


@pytest.fixture(scope="session", autouse=True)
def lab_ready():
    start = time.time()
    if not wait_until(lab_converged, timeout=120):
        pytest.exit("Lab did not converge in 120s. Is it deployed? Try: make up", returncode=2)
    CONVERGENCE["seconds"] = time.time() - start


def pytest_collection_modifyitems(items):
    # Stable sort: tests marked "destructive" move to the end, others keep their order
    items.sort(key=lambda item: item.get_closest_marker("destructive") is not None)


def pytest_terminal_summary(terminalreporter):
    if "seconds" in CONVERGENCE:
        terminalreporter.write_line(
            f"lab convergence wait before tests: {CONVERGENCE['seconds']:.0f}s (polled every 3s)"
        )
