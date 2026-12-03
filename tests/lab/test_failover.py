import pytest
from helpers import (
    run, wait_until, ospf_neighbor_full, has_ospf_route,
    all_hosts_reach_each_other, lab_converged,
    wan_links, lan_prefixes, neighbor_ips,
)

LINKS = wan_links()


@pytest.mark.destructive
@pytest.mark.parametrize("link", LINKS, ids=[f"{l['a']}-{l['b']}" for l in LINKS])
def test_single_link_failure_reroutes_and_recovers(link):
    a, b = link["a"], link["b"]
    b_lans = lan_prefixes()[b]
    other_nexthops = neighbor_ips(a) - {link["b_ip"]}

    try:
        # 1. Break the link
        run(a, "ip", "link", "set", link["a_if"], "down")

        # 2. The failure must be detected
        assert wait_until(lambda: not ospf_neighbor_full(a, link["b_id"]), timeout=60), \
            f"{a} still sees {b} as a Full neighbor after the link went down"

        # 3. Traffic must be rerouted through the other neighbor
        for prefix in b_lans:
            assert wait_until(lambda p=prefix: has_ospf_route(a, p, other_nexthops), timeout=60), \
                f"{a} did not learn an alternate route to {prefix}"
            assert not has_ospf_route(a, prefix, {link["b_ip"]}), \
                f"{a} still routes {prefix} through the failed link"
        assert wait_until(all_hosts_reach_each_other, timeout=75), \
            "some hosts lost connectivity: the failure was not absorbed by the ring"
    finally:
        # Always repair the link and let the lab settle, even if an assertion failed
        run(a, "ip", "link", "set", link["a_if"], "up")
        wait_until(lab_converged, timeout=90)

    # 4. Recovery: the direct path must return
    assert wait_until(lambda: ospf_neighbor_full(a, link["b_id"]), timeout=90), \
        "adjacency did not recover"
    for prefix in b_lans:
        assert wait_until(lambda p=prefix: has_ospf_route(a, p, {link["b_ip"]}), timeout=60), \
            f"direct route to {prefix} did not return"
    assert wait_until(all_hosts_reach_each_other, timeout=60), \
        "connectivity did not fully recover"
