import ipaddress
import json
import subprocess
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
NETWORK = yaml.safe_load((ROOT / "network.yml").read_text())
LAB = f"clab-{NETWORK['lab_name']}"


# ---------- talking to the lab ----------

def run(node, *cmd):
    """Run a command inside a lab container."""
    return subprocess.run(
        ["docker", "exec", f"{LAB}-{node}", *cmd],
        capture_output=True, text=True,
    )


def vtysh_json(node, command):
    """Run a vtysh command and return the parsed JSON, or {} on any failure."""
    result = run(node, "vtysh", "-c", command)
    if result.returncode != 0:
        return {}
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {}


def wait_until(condition, timeout=90, interval=3):
    """Poll a condition until it is True or the timeout expires."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if condition():
                return True
        except Exception:
            pass
        time.sleep(interval)
    return False


def ping(src, dst_ip):
    return run(src, "ping", "-c", "2", "-W", "2", dst_ip).returncode == 0


def ospf_neighbor_full(node, neighbor_id):
    data = vtysh_json(node, "show ip ospf neighbor json")
    entries = data.get("neighbors", {}).get(neighbor_id, [])
    return any(e.get("converged") == "Full" for e in entries)


def has_ospf_route(node, prefix, nexthops):
    """True if `prefix` is installed, learned via OSPF, through one of `nexthops`
    (a single IP string or a collection of IP strings)."""
    if isinstance(nexthops, str):
        nexthops = {nexthops}
    data = vtysh_json(node, "show ip route ospf json")
    for entry in data.get(prefix, []):
        if entry.get("protocol") == "ospf" and entry.get("installed"):
            if any(nh.get("ip") in nexthops for nh in entry.get("nexthops", [])):
                return True
    return False


# ---------- expectations derived from network.yml ----------

def _split(endpoint):
    node, iface = endpoint.split(":")
    return node, iface


def wan_links():
    """One dict per router-to-router link, describing both ends."""
    routers = NETWORK["routers"]
    out = []
    for a, b in NETWORK["links"]:
        (ra, ia), (rb, ib) = _split(a), _split(b)
        if ra in routers and rb in routers:
            out.append({
                "a": ra, "a_if": ia, "a_id": routers[ra]["router_id"],
                "a_ip": routers[ra]["interfaces"][ia]["ip"].split("/")[0],
                "b": rb, "b_if": ib, "b_id": routers[rb]["router_id"],
                "b_ip": routers[rb]["interfaces"][ib]["ip"].split("/")[0],
            })
    return out


def wan_adjacencies():
    """[(router, neighbor_router_id, neighbor_ip)]: one entry per end of each router-to-router link."""
    result = []
    for link in wan_links():
        result.append((link["a"], link["b_id"], link["b_ip"]))
        result.append((link["b"], link["a_id"], link["a_ip"]))
    return result


def lan_prefixes():
    """{router: [LAN network strings]}"""
    out = {}
    for rname, r in NETWORK["routers"].items():
        out[rname] = [
            str(ipaddress.ip_interface(p["ip"]).network)
            for p in r["interfaces"].values() if p["role"] == "lan"
        ]
    return out


def neighbor_ips(router):
    return {ip for r, _, ip in wan_adjacencies() if r == router}


def expected_routes():
    """[(router, prefix, allowed_nexthops)]: every router must learn every LAN owned by another router."""
    out = []
    for r in NETWORK["routers"]:
        nexthops = neighbor_ips(r)
        for owner, prefixes in lan_prefixes().items():
            if owner != r:
                out.extend((r, p, nexthops) for p in prefixes)
    return out


def host_pairs():
    """[(source_host, destination_host, destination_ip)] for every ordered pair of hosts."""
    ips = {name: h["ip"].split("/")[0] for name, h in NETWORK["hosts"].items()}
    return [(s, d, ip) for s in ips for d, ip in ips.items() if s != d]


def all_hosts_reach_each_other():
    return all(ping(s, ip) for s, _, ip in host_pairs())


def lab_converged():
    """Every adjacency is Full and every remote LAN has been learned."""
    return (
        all(ospf_neighbor_full(r, nid) for r, nid, _ in wan_adjacencies())
        and all(has_ospf_route(r, p, nh) for r, p, nh in expected_routes())
    )


def router_interfaces():
    """[(router, interface, 'ip/prefix')] for every router interface in network.yml."""
    return [
        (r, ifname, props["ip"])
        for r, spec in NETWORK["routers"].items()
        for ifname, props in spec["interfaces"].items()
    ]


def has_address(node, ifname, ip_cidr):
    """True if the router's interface really carries this address."""
    out = run(node, "ip", "-4", "addr", "show", "dev", ifname)
    return out.returncode == 0 and f"inet {ip_cidr}" in out.stdout
