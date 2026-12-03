import copy
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from validate import validate  # noqa: E402

BASE = {
    "lab_name": "multisite",
    "images": {"router": "frrouting/frr:v8.4.1", "host": "alpine:latest"},
    "routers": {
        "r1": {"router_id": "1.1.1.1", "interfaces": {
            "eth1": {"ip": "10.1.1.1/24", "role": "lan"},
            "eth2": {"ip": "10.0.0.1/30", "role": "wan"}}},
        "r2": {"router_id": "2.2.2.2", "interfaces": {
            "eth1": {"ip": "10.2.2.1/24", "role": "lan"},
            "eth2": {"ip": "10.0.0.2/30", "role": "wan"}}},
    },
    "hosts": {
        "pc1": {"iface": "eth1", "ip": "10.1.1.10/24", "gateway": "10.1.1.1"},
        "pc2": {"iface": "eth1", "ip": "10.2.2.10/24", "gateway": "10.2.2.1"},
    },
    "links": [["pc1:eth1", "r1:eth1"], ["r1:eth2", "r2:eth2"], ["r2:eth1", "pc2:eth1"]],
}


@pytest.fixture
def net():
    return copy.deepcopy(BASE)


def has_error(errors, text):
    return any(text in e for e in errors)


def test_real_network_file_is_valid():
    data = yaml.safe_load((ROOT / "network.yml").read_text())
    assert validate(data) == []


def test_base_network_is_valid(net):
    assert validate(net) == []


def test_subnet_mismatch_is_detected(net):
    net["routers"]["r2"]["interfaces"]["eth2"]["ip"] = "10.0.9.2/30"
    assert has_error(validate(net), "subnet mismatch")


def test_wrong_gateway_is_detected(net):
    net["hosts"]["pc2"]["gateway"] = "10.2.2.99"
    assert has_error(validate(net), "gateway")


def test_duplicate_ip_is_detected(net):
    net["hosts"]["pc1"]["ip"] = "10.1.1.1/24"
    assert has_error(validate(net), "duplicate IP")


def test_duplicate_router_id_is_detected(net):
    net["routers"]["r2"]["router_id"] = "1.1.1.1"
    assert has_error(validate(net), "duplicate router_id")


def test_undefined_link_endpoint_is_detected(net):
    net["links"].append(["pc9:eth1", "r1:eth1"])
    assert has_error(validate(net), "not defined")


def test_uncabled_router_interface_is_detected(net):
    net["links"].remove(["r1:eth2", "r2:eth2"])
    assert has_error(validate(net), "not connected")


def test_uncabled_host_is_detected(net):
    net["links"].remove(["pc1:eth1", "r1:eth1"])
    assert has_error(validate(net), "pc1:eth1 is defined but not connected")


def test_overlapping_subnets_are_detected(net):
    net["routers"]["r2"]["interfaces"]["eth1"]["ip"] = "10.0.0.9/24"
    net["hosts"]["pc2"]["ip"] = "10.0.0.10/24"
    net["hosts"]["pc2"]["gateway"] = "10.0.0.9"
    assert has_error(validate(net), "overlapping subnets")


def test_network_address_as_host_is_detected(net):
    net["routers"]["r1"]["interfaces"]["eth1"]["ip"] = "10.1.1.0/24"
    assert has_error(validate(net), "network address")


def test_broadcast_address_as_host_is_detected(net):
    net["routers"]["r1"]["interfaces"]["eth1"]["ip"] = "10.1.1.255/24"
    assert has_error(validate(net), "broadcast address")


def test_invalid_role_is_detected(net):
    net["routers"]["r1"]["interfaces"]["eth1"]["role"] = "foo"
    assert has_error(validate(net), "role")


def test_missing_field_gives_error_not_crash(net):
    del net["routers"]["r1"]["interfaces"]["eth1"]["role"]
    assert has_error(validate(net), "missing 'role'")


def test_missing_prefix_length_is_detected(net):
    net["routers"]["r1"]["interfaces"]["eth1"]["ip"] = "10.1.1.1"
    assert has_error(validate(net), "prefix length")
