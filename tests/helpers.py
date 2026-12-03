import json
import subprocess
import time

LAB = "clab-multisite"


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
    """Poll a condition until it is True or the timeout expires.
    Needed because OSPF takes time to converge."""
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


def has_ospf_route(node, prefix, nexthop):
    """True if `prefix` is installed, learned via OSPF, with the given next hop."""
    data = vtysh_json(node, "show ip route ospf json")
    for entry in data.get(prefix, []):
        if entry.get("protocol") == "ospf" and entry.get("installed"):
            if any(nh.get("ip") == nexthop for nh in entry.get("nexthops", [])):
                return True
    return False
