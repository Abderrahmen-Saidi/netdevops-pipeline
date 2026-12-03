import pytest
from helpers import ping, host_pairs

PAIRS = host_pairs()


@pytest.mark.parametrize(
    "src, dst, dst_ip", PAIRS, ids=[f"{s}->{d}" for s, d, _ in PAIRS]
)
def test_host_reaches_host(src, dst, dst_ip):
    assert ping(src, dst_ip)
